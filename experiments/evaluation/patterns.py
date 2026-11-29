"""Compute E5 patterns from the published seven-day simulation.

Run from the repository root:
    uv run --project services/ingestion python -m experiments.evaluation.patterns
"""

import argparse
import csv
import gzip
import io
import json
import shlex
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from experiments.evaluation.provenance import REPO, file_record, provenance
from experiments.export.export_daily import docker_runner, measurement_query, parse_annotated_csv

LIMA = ZoneInfo("America/Lima")
HOUR = timedelta(hours=1)
MIN_COVERAGE = 0.95
DATA = REPO / "experiments/data/e5"
SOURCE = REPO / "experiments/manifests/seven-day.json"
MANIFEST = REPO / "experiments/manifests/sim-e5-patterns.json"
COMMAND = "uv run --project services/ingestion python -m experiments.evaluation.patterns"
FIELDS = ("hour_lima", "mean_power_W", "valid_seconds", "coverage_share")


def analyze(
    rows: list[dict[str, str]], start: datetime, stop: datetime, window_seconds: int
) -> tuple[dict, list[dict]]:
    """Summarize fixed-cadence windows by their Lima start time.

    Use valid samples for duration-weighted mean power and coverage. Energy follows
    the dashboard's nonnegative counter differences within a counter ID. Attribute
    each difference to the ending window and do not infer a delta at a new counter.
    """
    if start >= stop:
        raise ValueError("empty or reversed dataset interval")
    if any(t.astimezone(LIMA).time().isoformat() != "00:00:00" for t in (start, stop)):
        raise ValueError("dataset bounds must be Lima midnights")
    if window_seconds <= 0 or HOUR.total_seconds() % window_seconds:
        raise ValueError("window cadence must evenly divide an hour")
    step = timedelta(seconds=window_seconds)
    quality: Counter[str] = Counter()
    energy: dict[datetime, Decimal] = defaultdict(Decimal)
    power_seconds: dict[datetime, Decimal] = defaultdict(Decimal)
    valid_seconds: Counter[datetime] = Counter()
    previous_counter: dict[str, Decimal] = {}
    observed: set[datetime] = set()
    for row in sorted(rows, key=lambda r: datetime.fromisoformat(r["_time"])):
        end = datetime.fromisoformat(row["_time"]).astimezone(UTC)
        if not start < end <= stop:
            continue
        if (
            end in observed
            or (end - start) % step
            or int(row["duration_ms"]) != step // timedelta(milliseconds=1)
        ):
            raise ValueError(f"duplicate, misaligned, or unexpected window at {end.isoformat()}")
        observed.add(end)
        state = row["quality"]
        quality[state] += 1
        if row["validation"] != "not_validated":
            raise ValueError("E5 expects simulation data labeled not_validated")
        if state != "valid":
            continue
        hour = (end - step).astimezone(LIMA).replace(minute=0, second=0, microsecond=0)
        valid_seconds[hour] += window_seconds
        power_seconds[hour] += Decimal(row["active_power_W"]) * window_seconds
        counter = row["counter_id"]
        current = Decimal(row["active_energy_import_total_Wh"])
        previous = previous_counter.get(counter)
        if previous is not None and current >= previous:
            energy[hour] += current - previous
        previous_counter[counter] = current

    days: dict[str, Decimal] = defaultdict(Decimal)
    seconds_by_slot: Counter[int] = Counter()
    expected_by_slot: Counter[int] = Counter()
    power_by_slot: dict[int, Decimal] = defaultdict(Decimal)
    candidates = []
    hour = start.astimezone(LIMA)
    hour_seconds = int(HOUR.total_seconds())
    while hour < stop:
        seconds = valid_seconds[hour]
        coverage = seconds / hour_seconds
        datestr = hour.date().isoformat()
        days[datestr] += energy[hour]
        seconds_by_slot[hour.hour] += seconds
        expected_by_slot[hour.hour] += hour_seconds
        power_by_slot[hour.hour] += power_seconds[hour]
        if coverage >= MIN_COVERAGE:
            candidates.append((hour, energy[hour], coverage))
        hour += HOUR
    busiest = None
    if candidates:
        when, wh, coverage = max(candidates, key=lambda candidate: candidate[1])
        busiest = {
            "start_lima": when.isoformat(),
            "start_utc": when.astimezone(UTC).isoformat(),
            "energy_Wh": float(wh),
            "coverage_share": coverage,
        }
    profile = [
        {
            "hour_lima": slot,
            "mean_power_W": (
                float(power_by_slot[slot] / seconds_by_slot[slot])
                if seconds_by_slot[slot]
                else None
            ),
            "valid_seconds": seconds_by_slot[slot],
            "coverage_share": seconds_by_slot[slot] / expected_by_slot[slot],
        }
        for slot in sorted(expected_by_slot)
    ]
    return {
        "daily_energy_Wh": {day: float(wh) for day, wh in days.items()},
        "weekly_energy_Wh": float(sum(days.values())),
        "busiest_hour": busiest,
        "minimum_busiest_hour_coverage_share": MIN_COVERAGE,
        "eligible_hours": len(candidates),
        "stored_windows": len(observed),
        "quality_counts": dict(quality),
        "invalid_window_share": quality["invalid"] / len(observed) if observed else None,
    }, profile


def profile_csv(profile: list[dict]) -> str:
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(profile)
    return output.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-publication", type=Path)
    args = parser.parse_args()
    if MANIFEST.exists():
        raise FileExistsError(MANIFEST)
    started = datetime.now(UTC)
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    interval = source["utc_interval"]
    start = datetime.fromisoformat(interval["start_inclusive"])
    stop = datetime.fromisoformat(interval["stop_exclusive"])
    window_seconds = source["window_seconds"]

    # Influx uses window end as its timestamp. Include the last window ending at stop.
    query = measurement_query(source["node_id"], start, stop + timedelta(seconds=1))
    raw = docker_runner()(query)
    rows = parse_annotated_csv(raw)
    metrics, profile = analyze(rows, start, stop, window_seconds)
    passed = metrics["stored_windows"] == source["window_count"]
    attempt = started.strftime("%Y%m%dT%H%M%S%fZ")
    DATA.mkdir(parents=True, exist_ok=True)
    snapshot = DATA / f"raw-{attempt}.csv.gz"
    with snapshot.open("xb") as output:
        output.write(gzip.compress(raw.encode("utf-8"), mtime=0))
    sources = [
        SOURCE,
        Path(__file__),
        Path(__file__).with_name("provenance.py"),
        REPO / "experiments/export/export_daily.py",
        snapshot,
    ]
    command = COMMAND
    if args.dataset_publication:
        sources.append(args.dataset_publication)
        command += f" --dataset-publication {shlex.quote(str(args.dataset_publication))}"
    result = {
        "experiment": "E5",
        "command": command,
        "seed": source["seed"],
        "node_id": source["node_id"],
        "validation": "not_validated",
        "simulated": True,
        "passed": passed,
        "utc_interval": {
            "start_inclusive": started.isoformat(),
            "stop_exclusive": datetime.now(UTC).isoformat(),
        },
        "dataset_utc_interval": interval,
        "dataset_republished": args.dataset_publication is not None,
        "timezone": LIMA.key,
        "query": query,
        "window_seconds": window_seconds,
        "expected_windows": source["window_count"],
        "rules": {
            "mean_power": "Duration-weighted valid active power by Lima hour of day.",
            "energy": "Sum nonnegative differences between valid readings of the same counter ID.",
            "attribution": "Attribute a difference to the hour containing the ending window.",
            "coverage": "Valid stored window seconds divided by scheduled seconds in the hour.",
            "busiest_hour": "Highest eligible individual hour by energy; earliest hour wins a tie.",
            "invalid_share": "Invalid stored windows divided by all stored windows.",
        },
        "metrics": metrics,
        **provenance(),
    }
    if passed:
        csv_path = DATA / "patterns.csv"
        with csv_path.open("x", encoding="utf-8", newline="") as output:
            csv_content = profile_csv(profile)
            output.write(csv_content)
        result["hourly_profile_csv"] = csv_content
        sources.append(csv_path)
    result["files"] = [file_record(path) for path in sources]
    manifest = MANIFEST if passed else MANIFEST.with_stem(f"{MANIFEST.stem}-attempt-{attempt}")
    with manifest.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    print(f"{'PASS' if passed else 'FAIL'} {manifest.relative_to(REPO)}")
    return 0 if passed else 3


if __name__ == "__main__":
    raise SystemExit(main())
