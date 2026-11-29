"""T042: simulated acceptance of user story 1 (SC-002, SC-006 software part).

Publishes the simulator's `normal` scenario in real time through the live stack
for `ACCEPTANCE_DURATION_S` seconds (default 60; `make acceptance-simulated`
uses 3600, the SC-002 hour), then checks:

- SC-002: at least 95 % of the scheduled 5 s summaries are visible within 10 s
  of the end of their window. Visible = stored (server store time minus window
  end, `store_lag_ms`) plus the dashboard's 5 s refresh, so the bound applied
  is store lag <= 5 s. No accepted window is stored twice.
- SC-006 (stored data): every summary carries units (canonical field names),
  its timestamp, quality, calibration revision, and `validation=not_validated`.

A JSON summary of the run is written to the ignored `experiments/data/acceptance/`.
"""

import json
import os
import secrets
import time
from collections import Counter
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from threading import Event, Thread

import pytest
from tests import stack
from tests.simulation_evidence import latency_stats, simulation_seed, write_evidence

from energy_ingestion.cli.simulate import SimulatedNode

pytestmark = pytest.mark.integration
DURATION_S = int(os.environ.get("ACCEPTANCE_DURATION_S", "60"))
REFRESH_S = 5.0
VISIBLE_WITHIN_S = 10.0
EVIDENCE = stack.REPO / "experiments" / "data" / "acceptance"
UNIT_FIELDS = ("voltage_rms_V", "current_rms_A", "active_power_W", "active_energy_import_total_Wh")
PROBE_PERIOD_S = 1.0


@contextmanager
def dashboard_probe(node_id: str):
    """Poll the provisioned active-power card through Grafana; timestamp completed queries."""
    seen: dict[datetime, datetime] = {}
    counts: Counter[str] = Counter()
    if "SIMULATION_EVIDENCE_DIR" not in os.environ:
        yield seen, counts
        return

    dash = stack.grafana("/api/dashboards/uid/energy-overview")["dashboard"]
    (panel,) = [p for p in dash["panels"] if p["id"] == 2]
    (target,) = panel["targets"]
    query = {
        "from": "now-15m",
        "to": "now",
        "queries": [
            {
                "refId": "A",
                "datasource": {"type": "influxdb", "uid": "influxdb-energy"},
                "query": target["query"].replace("${node}", node_id),
            }
        ],
    }
    stop = Event()

    def observe() -> None:
        tick = time.monotonic()
        while not stop.is_set():
            try:
                result = stack.grafana("/api/ds/query", query)["results"]["A"]
                completed = datetime.now(UTC)
                if "error" in result:
                    raise RuntimeError("dashboard query error")
                for frame in result["frames"]:
                    names = [f["name"] for f in frame["schema"]["fields"]]
                    columns = dict(zip(names, frame["data"]["values"], strict=True))
                    for metric, quality, stamp in zip(
                        columns["metric"], columns["quality"], columns["reading_time"], strict=True
                    ):
                        if metric == "Active power" and quality == "valid":
                            seen.setdefault(datetime.fromisoformat(stamp), completed)
                counts["successful"] += 1
            except KeyError, OSError, RuntimeError, ValueError:
                counts["failed"] += 1
            tick = max(tick + PROBE_PERIOD_S, time.monotonic())
            stop.wait(max(0, tick - time.monotonic()))

    worker = Thread(target=observe, daemon=True)
    worker.start()
    try:
        yield seen, counts
    finally:
        stop.set()
        worker.join()


def test_us1_realtime_acceptance() -> None:
    stack.require_stack()
    run_id = f"us1-{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{secrets.token_hex(2)}"
    started = datetime.now(UTC)
    node = SimulatedNode("normal", started, seed=simulation_seed("e3"))
    sent: list[str] = []
    observed: dict[str, datetime] = {}
    store_time: dict[str, datetime] = {}
    acks: dict[str, str] = {}
    with dashboard_probe(node.node_id) as (seen, probes), stack.sim_link() as link:
        for msg in node.messages(timedelta(seconds=DURATION_S)):
            delay = (msg.at - datetime.now(UTC)).total_seconds()
            if delay > 0:
                time.sleep(delay)
            link.publish(msg.topic, msg.payload, retain=msg.retain)
            if msg.kind == "measurement":
                doc = json.loads(msg.payload)
                mid = doc["message_id"]
                sent.append(mid)
                observed[mid] = datetime.fromisoformat(doc["window"]["end"])
        for mid in sent:
            ack = link.wait_ack(mid, timeout_s=15)
            acks[mid] = ack["status"] if ack else "none"
            if ack and ack.get("stored_at"):
                store_time[mid] = datetime.fromisoformat(ack["stored_at"])
        if observed and "SIMULATION_EVIDENCE_DIR" in os.environ:
            time.sleep(
                max(
                    0,
                    (max(observed.values()) - datetime.now(UTC)).total_seconds() + VISIBLE_WITHIN_S,
                )
            )
        with link._cv:
            ack_counts = Counter()
            sent_ids = set(sent)
            for (mid, status), count in link.ack_counts.items():
                if mid in sent_ids:
                    ack_counts[status] += count

    rows = stack.flux(
        f'from(bucket: "energy_raw") |> range(start: {started.isoformat()}, stop: now())'
        ' |> filter(fn: (r) => r._measurement == "electrical_measurement")'
        f' |> filter(fn: (r) => r.node_id == "{node.node_id}")'
        ' |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")'
    )
    ours = [r for r in rows if r.get("message_id") in sent_ids]
    stored_ids = [r["message_id"] for r in ours]
    lags_s = sorted(float(r["store_lag_ms"]) / 1000 for r in ours)
    visible = [lag for lag in lags_s if lag + REFRESH_S <= VISIBLE_WITHIN_S]
    share = len(visible) / len(sent) if sent else 0.0
    samples = [
        {
            "message_id": mid,
            "observed_at": stamp.isoformat(),
            "stored_at": store_time[mid].isoformat() if mid in store_time else None,
            "dashboard_visible_at": seen[stamp].isoformat() if stamp in seen else None,
        }
        for mid, stamp in observed.items()
    ]
    dashboard_s = [(seen[t] - t).total_seconds() for t in observed.values() if t in seen]

    summary = {
        "run_id": run_id,
        "seed": node.seed,
        "boot_id": node.boot_id,
        "duration_s": DURATION_S,
        "scheduled_windows": len(sent),
        "published": len(sent),
        "stored_windows": len(ours),
        "lost": len(sent_ids - set(stored_ids)),
        "duplicates_stored": len(stored_ids) - len(set(stored_ids)),
        "duplicates_acknowledged": ack_counts["duplicate"],
        "application_acks": ack_counts.total(),
        "application_ack_statuses": dict(ack_counts),
        "acks": {s: list(acks.values()).count(s) for s in set(acks.values())},
        "visible_within_10s_share": (
            sum(lag <= VISIBLE_WITHIN_S for lag in dashboard_s) / len(sent)
            if sent and probes
            else None
        ),
        "acceptance_visibility_proxy_share": share,
        "event_to_stored_s": latency_stats(
            [(store_time[mid] - observed[mid]).total_seconds() for mid in store_time]
        ),
        "event_to_dashboard_visible_s": latency_stats(dashboard_s),
        "dashboard_probe_period_s": PROBE_PERIOD_S,
        "dashboard_probe_counts": dict(probes),
        "dashboard_probe": "first successful Grafana panel 2 response with valid active power"
        " and matching reading_time; completed response timestamp",
        "store_lag_s": latency_stats(lags_s),
        "visibility_rule": "store_lag + 5 s dashboard refresh <= 10 s",
        "validation_labels": sorted({r.get("validation", "") for r in ours}),
        "note": "simulated node; values are not validated",
    }
    write_evidence(EVIDENCE, "e3", run_id, {**summary, "samples": samples})
    print(json.dumps(summary))

    assert sent, "the run published no measurements"
    # SC-002
    assert share >= 0.95, summary
    assert summary["duplicates_stored"] == 0, summary
    assert set(acks.values()) == {"accepted"}, summary
    # SC-006 (stored data)
    for r in ours:
        for field in UNIT_FIELDS:
            assert r.get(field), f"{field} missing in {r['message_id']}"
        assert r["_time"]
        assert r["quality"] in ("valid", "degraded", "invalid")
        assert r["calibration_revision"]
        assert r["calibration_revision"] != "none"
        assert r["validation"] == "not_validated"
