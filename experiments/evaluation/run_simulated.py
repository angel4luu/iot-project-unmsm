"""Run a simulated acceptance experiment and retain every attempt, including failures."""

import argparse
import json
import os
import secrets
import shlex
import subprocess
from contextlib import nullcontext
from datetime import UTC, datetime

from network_emulation import CLOCK_NOTE, mqtt_route
from provenance import REPO, file_record, provenance

E2_TEST = "tests/acceptance/test_us3_alerts.py"
E3_TEST = "tests/acceptance/test_us1_realtime.py"
E4_TEST = "tests/recovery/test_outage.py"
RUNS = {
    "e2": (
        ["make", "acceptance-simulated", f"ACCEPTANCE_TESTS={E2_TEST}"],
        (E2_TEST,),
        ("e2", "e2-server-down", "e2-ntfy"),
    ),
    "e3": (
        ["make", "acceptance-simulated", f"ACCEPTANCE_TESTS={E3_TEST}"],
        (E3_TEST, "dashboards/energy-overview.json"),
        ("e3",),
    ),
    "e4": (
        ["make", "test-recovery", "OUTAGE=10m"],
        (E4_TEST,),
        ("e4",),
    ),
}


VARIANTS = {
    "e2-bulbcfg": "e2",
    "e3-netem": "e3",
    "e4-netem": "e4",
    "e4-reboot": "e4",
}


def run(variant: str, number: int | None) -> bool:
    case = VARIANTS.get(variant, variant)
    command, case_files, evidence_cases = RUNS[case]
    command = list(command)
    seeds = {
        name: secrets.randbits(32)
        for name in (("e2", "server_down", "ntfy") if case == "e2" else (case,))
    }
    variables = {f"SIMULATION_SEED_{name.upper()}": str(seed) for name, seed in seeds.items()}
    meta = provenance()
    sources = [
        "Makefile",
        "tests/stack.py",
        "tests/simulation_evidence.py",
        "experiments/evaluation/run_simulated.py",
        "experiments/evaluation/provenance.py",
        "services/ingestion/src/energy_ingestion/cli/simulate.py",
        "scripts/dev-certs.sh",
        "config/e2e/calibration-sim-e2e.yaml",
        *case_files,
    ]
    if variant in VARIANTS:
        sources.append("experiments/evaluation/network_emulation.py")
    if variant in {"e4-netem", "e4-reboot"}:
        selector = "test_outage_reboot" if variant == "e4-reboot" else "test_outage_recovery"
        command.append(f"RECOVERY_TESTS={E4_TEST}::{selector}")
        if variant == "e4-reboot":
            evidence_cases = ("e4-reboot",)
    if variant == "e2-bulbcfg":
        variables.update(
            SIMULATION_E2_PROFILE="bulb",
            US3_EPISODES="60",
        )
    if variant == "e3-netem":
        command.append("ACCEPTANCE_DURATION_S=3600")
    files = [file_record(REPO / source) for source in sources]
    started = datetime.now(UTC)
    stem = f"sim-{variant}-{started:%Y%m%d}" + (f"-run{number}" if number is not None else "")
    manifest = REPO / "experiments/manifests" / f"{stem}.json"
    if manifest.exists():
        stem += f"-attempt-{started:%Y%m%dT%H%M%S%fZ}"
        manifest = manifest.with_name(f"{stem}.json")
    folder = REPO / "experiments/data" / stem
    folder.mkdir(parents=True, exist_ok=False)
    variables["SIMULATION_EVIDENCE_DIR"] = str(folder.relative_to(REPO))
    if case == "e3" or variant in VARIANTS:
        command = ["caffeinate", "-i", *command]
    profile = "wifi-lab" if variant.endswith("-netem") else "local"
    emulation = {"profile": profile}
    route = (
        mqtt_route(profile, emulation)
        if variant.endswith("-netem") or variant == "e4-reboot"
        else nullcontext({})
    )
    log = folder / "pytest.log"
    print(f"START {shlex.join(command)} -> {manifest.relative_to(REPO)}", flush=True)
    with log.open("x", encoding="utf-8") as output:
        exit_code = 1
        try:
            with route as route_environment:
                completed = subprocess.run(  # noqa: S603 - fixed commands above
                    command,
                    cwd=REPO,
                    env={**os.environ, **variables, **route_environment},
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    check=False,
                )
                exit_code = completed.returncode
        except (RuntimeError, OSError) as exc:
            exit_code = 1
            print(f"Experiment setup or cleanup failed: {exc}", file=output)
    ended = datetime.now(UTC)
    summaries = {}
    for name in evidence_cases:
        evidence = folder / f"{name}.json"
        if evidence.exists():
            files.append(file_record(evidence))
            summary = json.loads(evidence.read_text(encoding="utf-8"))
            summary.pop("samples", None)
            summaries[name] = summary
    passed = exit_code == 0 and all(name in summaries for name in evidence_cases)
    primary = evidence_cases[0]
    result = {
        "experiment": case.upper(),
        "variant": variant,
        "run": number,
        "command": shlex.join(command),
        "command_environment": variables,
        "seed": seeds[case],
        "seeds": seeds,
        "simulated": True,
        "validation": "not_validated",
        "utc_interval": {
            "start_inclusive": started.isoformat(),
            "stop_exclusive": ended.isoformat(),
        },
        **meta,
        "passed": passed,
        "exit_code": exit_code,
        "files": [*files, file_record(log)],
        "metrics": summaries.get(primary),
        "additional_cases": {name: data for name, data in summaries.items() if name != primary},
        "emulation": emulation,
        "note": CLOCK_NOTE,
    }
    with manifest.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    print(f"{'PASS' if passed else 'FAIL'} {manifest.relative_to(REPO)}", flush=True)
    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=(*RUNS, *VARIANTS))
    parser.add_argument("--run", type=int, action="append")
    args = parser.parse_args()
    repeated = args.case in {"e3", "e4", "e3-netem", "e4-netem"}
    if repeated != bool(args.run):
        parser.error("supply --run for repeated E3 and E4 variants")
    outcomes = [run(args.case, number) for number in (args.run or [None])]
    return 0 if all(outcomes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
