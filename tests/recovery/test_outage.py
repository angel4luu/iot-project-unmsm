"""T068: outage recovery against the live stack (SC-003, plan > Telemetry and Delivery).

`RecoveringNode` behaves like the firmware's RAM queue (T048/T069): every 5 s
summary is queued before it is sent, the queue holds 256 records and drops the
oldest when full, sending is oldest first with at most 10 unacknowledged, a
record leaves the queue only on an `accepted`/`duplicate` ACK (a `rejected` one
goes to diagnostics), and a record without an ACK after `ack_timeout_s` is sent
again (the server deduplicates).

- `test_outage_recovery` (SC-003): live for 1 min, then the MQTT connection is
  really closed for OUTAGE (env, default 10m; `make test-recovery OUTAGE=10m`)
  while summaries keep being queued, then it reconnects and drains while new
  summaries keep arriving. Pass: >= 99 % of the records retained during the
  outage are stored within 5 min of reconnection, none twice, and InfluxDB
  returns them in observation order. Evidence goes to the ignored
  `experiments/data/recovery/`.
- `test_outage_reboot` exercises an unclean restart with a blocked MQTT port
  on the experiment router. It checks checkpoint restoration and the gap shown
  by the provisioned dashboard query.
- The other tests cover the listed edge cases quickly with recent timestamps:
  exact duplicates, conflicting IDs, out-of-order arrival, an ingestion restart,
  storage unavailable (InfluxDB paused), clock holdover, and a full queue.
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import time
from collections import deque
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta

import pytest
from experiments.evaluation.network_emulation import CLOCK_NOTE, block_mqtt_port
from experiments.evaluation.provenance import file_record
from tests import stack
from tests.simulation_evidence import simulation_seed, write_evidence

from energy_ingestion.cli.simulate import SimulatedNode, parse_duration

pytestmark = pytest.mark.integration
NODE = "sim-001"  # the simulator certificate's identity
OUTAGE_S = int(parse_duration(os.environ.get("OUTAGE", "10m")).total_seconds())
WINDOW_S = 5
QUEUE_CAPACITY = 256
MAX_IN_FLIGHT = 10
RECOVERY_LIMIT_S = 300  # SC-003: within 5 min of reconnection
EVIDENCE = stack.REPO / "experiments" / "data" / "recovery"
TOPIC = f"unmsm/energy/v1/nodes/{NODE}/measurements"
STATUS_TOPIC = f"unmsm/energy/v1/nodes/{NODE}/status"
CHECKPOINT_INTERVAL_S = 60  # firmware/components/persistence/include/checkpoint.h


# ---- a node-like publisher -------------------------------------------------------------


class RecoveringNode:
    def __init__(
        self, scenario: str, start: datetime, total_windows: int, seed: int | None = None
    ) -> None:
        self.sim = SimulatedNode(
            scenario, start, NODE, seed=secrets.randbits(32) if seed is None else seed
        )
        self.total_s = float(total_windows * WINDOW_S)
        self.next_index = 0
        self.queue: deque[tuple[str, bytes]] = deque()
        self.dropped = 0
        self.sent_at: dict[str, float] = {}  # in flight: message_id -> monotonic send time
        self.acked: dict[str, tuple[str, float]] = {}  # message_id -> (status, monotonic)
        self.rejected: list[str] = []
        self.ack_timeout_s = 30.0

    @property
    def boot_id(self) -> str:
        return self.sim.boot_id

    def produce(self) -> str:
        doc, _ = self.sim.window(self.next_index, self.total_s)
        self.next_index += 1
        return self.enqueue(doc["message_id"], json.dumps(doc).encode())

    def enqueue(self, mid: str, raw: bytes) -> str:
        if len(self.queue) == QUEUE_CAPACITY:  # firmware: drop the oldest, count it
            old, _ = self.queue.popleft()
            self.sent_at.pop(old, None)
            self.dropped += 1
        self.queue.append((mid, raw))
        return mid

    def pump(self, link: stack.SimLink) -> None:
        """One firmware pump step: apply ACKs, resend stale, send oldest first."""
        now = time.monotonic()
        with link._cv:
            answered = {m: link.acks[m]["status"] for m in self.sent_at if m in link.acks}
        for mid, status in answered.items():
            self.acked[mid] = (status, now)
            if status == "rejected":
                self.rejected.append(mid)
            del self.sent_at[mid]
        if answered:
            self.queue = deque((m, r) for m, r in self.queue if m not in answered)
        for mid in [m for m, t in self.sent_at.items() if now - t >= self.ack_timeout_s]:
            del self.sent_at[mid]  # no ACK in time: sendable again
            with link._cv:
                link.acks.pop(mid, None)
        for mid, raw in self.queue:
            if len(self.sent_at) >= MAX_IN_FLIGHT:
                break
            if mid not in self.sent_at:
                link.publish(TOPIC, raw)
                self.sent_at[mid] = time.monotonic()

    def drain(self, link: stack.SimLink, timeout_s: float) -> bool:
        deadline = time.monotonic() + timeout_s
        while self.queue and time.monotonic() < deadline:
            self.pump(link)
            time.sleep(0.05)
        return not self.queue

    def lose_connection_state(self) -> None:
        """After a disconnect nothing is in flight; everything queued is resent."""
        self.sent_at.clear()


class RebootingNode(RecoveringNode):
    """A normal simulated load with the firmware's successful NVS checkpoint path."""

    def __init__(
        self, start: datetime, total: int, seed: int, checkpoint: dict | None = None
    ) -> None:
        super().__init__("normal", start, total, seed)
        self.resumed = checkpoint is not None
        if checkpoint is not None:
            self.sim.counter_id = checkpoint["counter_id"]
            self.sim.energy_wh = checkpoint["total_Wh"]
        self.checkpoint = self.checkpoint_state(start)

    def checkpoint_state(self, at: datetime) -> dict:
        return {
            "utc": at.isoformat(),
            "counter_id": self.sim.counter_id,
            "total_Wh": self.sim.energy_wh,
        }

    def due(self) -> bool:
        end = self.sim.start + timedelta(seconds=WINDOW_S * (self.next_index + 1))
        return datetime.now(UTC) >= end

    def produce(self) -> str:
        doc, _ = self.sim.window(self.next_index, self.total_s)
        doc["measurements"]["active_energy_import_total"]["value"] = round(self.sim.energy_wh, 6)
        if self.resumed and self.next_index == 0:
            doc["quality"].update(state="degraded", flags=["energy_continuity_uncertain"])
        self.next_index += 1
        elapsed = self.next_index * WINDOW_S
        at = self.sim.start + timedelta(seconds=elapsed)
        previous = datetime.fromisoformat(self.checkpoint["utc"])
        if (at - previous).total_seconds() >= CHECKPOINT_INTERVAL_S:
            self.checkpoint = self.checkpoint_state(at)
        return self.enqueue(doc["message_id"], json.dumps(doc).encode())

    def publish_status(self, link: stack.SimLink) -> None:
        status = self.sim.status(datetime.now(UTC), pending=len(self.queue))
        link.publish(STATUS_TOPIC, json.dumps(status).encode(), retain=True)


# ---- stack helpers ---------------------------------------------------------------------


def stored(boot_id: str, since: datetime) -> list[dict[str, str]]:
    """This boot's stored windows, in observation order."""
    start = (since - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return stack.flux(
        f'from(bucket: "energy_raw") |> range(start: {start}, stop: now())'
        ' |> filter(fn: (r) => r._measurement == "electrical_measurement"'
        f' and r.node_id == "{NODE}")'
        ' |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")'
        f' |> filter(fn: (r) => r.boot_id == "{boot_id}")'
        ' |> group() |> sort(columns: ["_time"])'
    )


def assert_chronological_once(rows: list[dict[str, str]]) -> None:
    ids = [r["message_id"] for r in rows]
    assert len(ids) == len(set(ids)), "a window was stored twice"
    seqs = [int(float(r["sequence"])) for r in rows]
    assert seqs == sorted(seqs), "observation order differs from sequence order"
    times = [r["_time"] for r in rows]
    assert times == sorted(times)


def docker(*args: str) -> None:
    subprocess.run(["docker", *args], check=True, capture_output=True, text=True)


def wait_healthy(container: str, timeout_s: float = 120) -> None:
    assert stack.wait_until(lambda: stack.health(container) == "healthy", timeout_s), container


def past_start(windows: int) -> datetime:
    """A start such that all `windows` summaries already ended (recent past)."""
    now = datetime.now(UTC).replace(microsecond=0)
    return now - timedelta(seconds=WINDOW_S * (windows + 2))


@pytest.fixture(scope="module", autouse=True)
def _stack() -> None:
    stack.require_stack()


# ---- SC-003 ----------------------------------------------------------------------------


def test_outage_recovery() -> None:
    pre_s, post_live_s = 60, 60
    total = (pre_s + OUTAGE_S + RECOVERY_LIMIT_S) // WINDOW_S + 10
    t0 = datetime.now(UTC).replace(microsecond=0)
    node = RecoveringNode("normal", t0, total, seed=simulation_seed("e4"))
    run_id = f"outage-{t0:%Y%m%dT%H%M%SZ}-{secrets.token_hex(2)}"

    def due() -> bool:  # the next window has ended in wall time
        end = t0 + timedelta(seconds=WINDOW_S * (node.next_index + 1))
        return datetime.now(UTC) >= end

    # 1. live
    with stack.sim_link(NODE) as link:
        until = time.monotonic() + pre_s
        while time.monotonic() < until:
            if due():
                node.produce()
            node.pump(link)
            time.sleep(0.05)
        node.drain(link, 30)
    node.lose_connection_state()

    # 2. outage: close the link, and block the routed port for the emulated run.
    port_block: dict = {}
    route = block_mqtt_port(port_block) if "SIMULATION_MQTT_PORT" in os.environ else nullcontext()
    generated = set()
    with route:
        outage_started = datetime.now(UTC)
        until = time.monotonic() + OUTAGE_S
        while time.monotonic() < until:
            if due():
                generated.add(node.produce())
            time.sleep(0.2)
    retained = [m for m, _ in node.queue]

    # 3. reconnect and drain while new summaries keep arriving
    with stack.sim_link(NODE) as link:
        reconnected = time.monotonic()
        restored_at = datetime.now(UTC)
        recovered_at: float | None = None
        queue_drained_at: float | None = None
        live_until = reconnected + RECOVERY_LIMIT_S
        while time.monotonic() < live_until:
            if due():
                node.produce()
            node.pump(link)
            done = [m for m in retained if m in node.acked]
            if recovered_at is None and len(done) == len(retained):
                recovered_at = time.monotonic()
            if queue_drained_at is None and not node.queue:
                queue_drained_at = time.monotonic()
            if recovered_at is not None and time.monotonic() - recovered_at > post_live_s:
                break
            time.sleep(0.05)
        node.drain(link, 30)
        if queue_drained_at is None and not node.queue:
            queue_drained_at = time.monotonic()
        with link._cv:
            duplicates = sum(
                count
                for (mid, status), count in link.ack_counts.items()
                if mid in generated and status == "duplicate"
            )

    within = [
        m
        for m in retained
        if m in node.acked
        and node.acked[m][0] in ("accepted", "duplicate")
        and node.acked[m][1] - reconnected <= RECOVERY_LIMIT_S
    ]
    rows = stored(node.boot_id, t0)
    stored_ids = {r["message_id"] for r in rows}
    share = len([m for m in within if m in stored_ids]) / len(retained) if retained else 0.0
    drain_s = (recovered_at - reconnected) if recovered_at else None
    delivered = {
        mid
        for mid in generated & stored_ids
        if mid in node.acked and node.acked[mid][0] in ("accepted", "duplicate")
    }
    summary = {
        "run_id": run_id,
        "seed": node.sim.seed,
        "boot_id": node.boot_id,
        "outage_s": OUTAGE_S,
        "outage_started": outage_started.isoformat(),
        "outage_restored": restored_at.isoformat(),
        "windows_generated_during_outage": len(generated),
        "windows_queued_at_restore": len(generated.intersection(retained)),
        "windows_delivered_after_restore": len(delivered),
        "duplicates_rejected_from_storage": duplicates,
        "outage_windows_lost": len(generated - stored_ids),
        "restore_to_queue_drained_s": (
            queue_drained_at - reconnected if queue_drained_at is not None else None
        ),
        "retained_during_outage": len(retained),
        "stored_within_5_min_share": share,
        "all_retained_acked_after_s": drain_s,
        "drain_rate_records_per_s": len(retained) / drain_s if drain_s else None,
        "stored_windows_total": len(rows),
        "duplicates_stored": len(rows) - len(stored_ids),
        "rejected": len(node.rejected),
        "dropped_by_queue": node.dropped,
        "recovery_limit_s": RECOVERY_LIMIT_S,
        "note": "simulated node; values are not validated",
    }
    if port_block:
        summary["mqtt_port_block"] = port_block
    samples = [
        {
            "message_id": mid,
            "queued_at_restore": mid in retained,
            "stored": mid in stored_ids,
            "ack_status": node.acked[mid][0] if mid in node.acked else None,
            "restore_to_ack_s": node.acked[mid][1] - reconnected if mid in node.acked else None,
        }
        for mid in sorted(generated)
    ]
    write_evidence(EVIDENCE, "e4", run_id, {**summary, "samples": samples})
    print(json.dumps(summary))

    assert node.dropped == 0, "a 10 min outage must fit in the 256-record queue"
    assert len(retained) >= OUTAGE_S // WINDOW_S - 1
    assert share >= 0.99, summary
    assert_chronological_once(rows)
    assert drain_s is not None, summary
    assert len(retained) / max(drain_s, 1e-3) >= 2.0, summary


def gap_evidence(start: datetime, stop: datetime, gap_start: datetime, reboot: datetime) -> dict:
    status = stack.flux(
        f'from(bucket: "operations") |> range(start: {start.isoformat()}, stop: {stop.isoformat()})'
        ' |> filter(fn: (r) => r._measurement == "node_status"'
        f' and r.node_id == "{NODE}" and (r._field == "state" or r._field == "boot_id"))'
        ' |> group() |> sort(columns: ["_time"])'
    )
    transitions: list[dict] = []
    for row in status:
        if row["_field"] == "state" and (
            not transitions or transitions[-1]["state"] != row["_value"]
        ):
            transitions.append({"utc": row["_time"], "state": row["_value"]})

    dash = stack.grafana("/api/dashboards/uid/energy-overview")["dashboard"]
    (panel,) = [panel for panel in dash["panels"] if panel["id"] == 3]
    (target,) = panel["targets"]
    result = stack.grafana(
        "/api/ds/query",
        {
            "from": str(int(start.timestamp() * 1000)),
            "to": str(int(stop.timestamp() * 1000)),
            "queries": [
                {
                    "refId": "A",
                    "datasource": {"type": "influxdb", "uid": "influxdb-energy"},
                    "maxDataPoints": 2 * (1 + int((stop - start).total_seconds() / WINDOW_S)),
                    "query": target["query"].replace("${node}", NODE),
                }
            ],
        },
    )["results"]["A"]
    if "error" in result:
        raise RuntimeError(result["error"])
    markers = set()
    for frame in result["frames"]:
        fields = frame["schema"]["fields"]
        times = next(
            c for f, c in zip(fields, frame["data"]["values"], strict=True) if f["type"] == "time"
        )
        for field, values in zip(fields, frame["data"]["values"], strict=True):
            if field["type"] == "number":
                markers.update(
                    datetime.fromtimestamp(t / 1000, UTC).isoformat()
                    for t, v in zip(times, values, strict=True)
                    if (
                        v is None
                        and gap_start.timestamp() * 1000
                        < t
                        <= (reboot + timedelta(seconds=2 * WINDOW_S)).timestamp() * 1000
                    )
                )
    alerts = stack.energyctl("alert", "list")
    alerts.check_returncode()
    alert_rows = (json.loads(line) for line in alerts.stdout.splitlines())
    return {
        "server_status_transitions": transitions,
        "server_status_contains_boot_id": any(row["_field"] == "boot_id" for row in status),
        "dashboard_panel": panel["id"],
        "dashboard_gap_marker_utc": sorted(markers),
        "dashboard_source": file_record(stack.REPO / "dashboards/energy-overview.json"),
        "pipeline_health_alerts": [
            a
            for a in alert_rows
            if a["node_id"] == NODE
            and a["kind"] == "pipeline_health"
            and start <= datetime.fromisoformat(a["opened_at"]).replace(tzinfo=UTC) <= stop
        ],
    }


@pytest.mark.skipif("SIMULATION_MQTT_PORT" not in os.environ, reason="requires routed MQTT port")
def test_outage_reboot() -> None:
    # Leave time after the last scheduled checkpoint so the rollback is observable.
    pre_s = CHECKPOINT_INTERVAL_S + 2 * WINDOW_S
    total = (pre_s + OUTAGE_S + RECOVERY_LIMIT_S) // WINDOW_S + 10
    started = datetime.now(UTC).replace(microsecond=0)
    old = RebootingNode(started, total, simulation_seed("e4"))
    run_id = f"outage-reboot-{started:%Y%m%dT%H%M%SZ}-{secrets.token_hex(2)}"
    with stack.sim_link(NODE) as link:
        old.publish_status(link)
        until = started + timedelta(seconds=pre_s)
        while datetime.now(UTC) < until:
            if old.due():
                old.produce()
            old.pump(link)
            time.sleep(0.05)
        old.drain(link, 30)
    old.lose_connection_state()
    generated_live = old.next_index

    port_block: dict = {}
    with block_mqtt_port(port_block):
        outage_started = datetime.now(UTC)
        cut = time.monotonic()
        while time.monotonic() < cut + OUTAGE_S / 2:
            if old.due():
                old.produce()
            time.sleep(0.1)
        rebooted = datetime.now(UTC)
        discarded = {mid for mid, _ in old.queue}
        old.queue.clear()
        new = RebootingNode(rebooted, total, old.sim.rng.getrandbits(32), old.checkpoint)
        restored_energy = new.checkpoint
        while time.monotonic() < cut + OUTAGE_S:
            if new.due():
                new.produce()
            time.sleep(0.1)
        retained = {mid for mid, _ in new.queue}
        queued_after_reboot = new.next_index

    with stack.sim_link(NODE) as link:
        restored = datetime.now(UTC)
        restore_tick = time.monotonic()
        new.publish_status(link)
        while time.monotonic() < restore_tick + RECOVERY_LIMIT_S:
            if new.due():
                new.produce()
            new.pump(link)
            if time.monotonic() >= restore_tick + 60 and retained <= new.acked.keys():
                break
            time.sleep(0.05)
        new.drain(link, 30)
        with link._cv:
            duplicate_acks = sum(
                count for (_, status), count in link.ack_counts.items() if status == "duplicate"
            )

    before, after = stored(old.boot_id, started), stored(new.boot_id, started)
    all_ids = [row["message_id"] for row in (*before, *after)]
    missing = discarded - set(all_ids)
    recovered = {
        row["message_id"]
        for row in after
        if row["message_id"] in retained
        and (ack := new.acked.get(row["message_id"])) is not None
        and ack[0] in ("accepted", "duplicate")
        and ack[1] - restore_tick <= RECOVERY_LIMIT_S
    }
    first = after[0] if after else {}
    last_before = before[-1]["_time"] if before else started.isoformat()
    gap_start = datetime.fromisoformat(last_before)
    gap = {
        "last_window_before_utc": last_before,
        "first_window_after_utc": first.get("_time"),
        "elapsed_between_stored_windows_s": (
            (datetime.fromisoformat(first["_time"]) - gap_start).total_seconds() if first else None
        ),
        "boot_change_in_storage": bool(before and first and old.boot_id != new.boot_id),
        "first_stored_sequence_after_reboot": int(first["sequence"]) if first else None,
        "first_stored_quality_flags": first.get("quality_flags"),
        "first_stored_counter_id": first.get("counter_id"),
        "first_stored_energy_Wh": float(first["active_energy_import_total_Wh"]) if first else None,
    }
    try:
        gap.update(gap_evidence(started, datetime.now(UTC), gap_start, rebooted))
    except (
        RuntimeError,
        OSError,
        KeyError,
        ValueError,
        StopIteration,
        subprocess.CalledProcessError,
    ) as exc:
        gap["query_error"] = str(exc)
    summary = {
        "run_id": run_id,
        "seed": old.sim.seed,
        "reboot_seed": new.sim.seed,
        "outage_s": OUTAGE_S,
        "outage_started": outage_started.isoformat(),
        "outage_restored": restored.isoformat(),
        "reboot_utc": rebooted.isoformat(),
        "planned_reboot_offset_in_outage_s": OUTAGE_S / 2,
        "old_boot_id": old.boot_id,
        "new_boot_id": new.boot_id,
        "windows_generated_before_reboot": old.next_index,
        "windows_generated_after_reboot": new.next_index,
        "windows_generated_before_cut": generated_live,
        "windows_generated_during_cut_before_reboot": old.next_index - generated_live,
        "windows_generated_during_cut_after_reboot": queued_after_reboot,
        "windows_generated_after_restore": new.next_index - queued_after_reboot,
        "windows_erased_from_ram": len(discarded),
        "erased_windows_missing_from_storage": len(missing),
        "windows_recovered_after_reboot": len(recovered),
        "post_reboot_recovered_within_5_min_share": (
            len(recovered) / queued_after_reboot if queued_after_reboot else None
        ),
        "duplicates_stored": len(all_ids) - len(set(all_ids)),
        "duplicate_acks_after_restore": duplicate_acks,
        "energy_checkpoint": {
            "interval_s": CHECKPOINT_INTERVAL_S,
            "last_successful_before_reboot": old.checkpoint,
            "at_reboot": restored_energy,
            "uncheckpointed_total_before_reboot_Wh": old.sim.energy_wh,
            "rollback_Wh": old.sim.energy_wh - old.checkpoint["total_Wh"],
            "restored_counter_id": new.sim.counter_id,
            "rule": "latest successful checkpoint, same counter ID, first summary uncertain",
            "firmware_source": [
                file_record(stack.REPO / path)
                for path in (
                    "firmware/components/persistence/checkpoint.c",
                    "firmware/components/persistence/include/checkpoint.h",
                    "firmware/components/telemetry/serialize.c",
                    "firmware/main/main.c",
                )
            ],
        },
        "gap": gap,
        "mqtt_port_block": port_block,
        "note": f"{CLOCK_NOTE} Immediate simulated sync and successful NVS writes are assumed.",
    }
    write_evidence(
        EVIDENCE,
        "e4-reboot",
        run_id,
        {**summary, "samples": {"erased": sorted(discarded), "recovered": sorted(recovered)}},
    )
    print(json.dumps(summary))
    assert missing, summary
    assert missing == discarded, summary
    assert gap["boot_change_in_storage"]
    assert gap["first_stored_sequence_after_reboot"] == 0
    assert gap["first_stored_counter_id"] == old.checkpoint["counter_id"]
    assert gap["first_stored_quality_flags"] == "energy_continuity_uncertain"
    assert summary["duplicates_stored"] == 0, summary
    assert summary["post_reboot_recovered_within_5_min_share"] >= 0.99, summary
    assert gap.get("dashboard_gap_marker_utc"), summary


# ---- edge cases ------------------------------------------------------------------------


def test_exact_duplicate_is_stored_once() -> None:
    node = RecoveringNode("normal", past_start(1), 1)
    mid = node.produce()
    raw = node.queue[0][1]
    with stack.sim_link(NODE) as link:
        link.publish(TOPIC, raw)
        assert (link.wait_ack(mid) or {}).get("status") == "accepted"
        link.publish(TOPIC, raw)
        assert stack.wait_until(
            lambda: link.acks.get(mid + "#last", {}).get("status") == "duplicate", 15
        )
    assert len(stored(node.boot_id, node.sim.start)) == 1


def test_conflicting_id_is_rejected_and_original_kept() -> None:
    node = RecoveringNode("normal", past_start(1), 1)
    mid = node.produce()
    raw = node.queue[0][1]
    other = json.loads(raw)
    other["measurements"]["active_power"]["value"] = 99.0
    with stack.sim_link(NODE) as link:
        link.publish(TOPIC, raw)
        assert (link.wait_ack(mid) or {}).get("status") == "accepted"
        link.publish(TOPIC, json.dumps(other).encode())
        last = stack.wait_until(
            lambda: link.acks.get(mid + "#last", {}).get("status") == "rejected", 15
        )
        assert last
        assert link.acks[mid + "#last"]["reason_code"] == "identity_conflict"
    (row,) = stored(node.boot_id, node.sim.start)
    assert float(row["active_power_W"]) != 99.0


def test_out_of_order_arrival_is_stored_in_observation_order() -> None:
    node = RecoveringNode("normal", past_start(6), 6)
    for _ in range(6):
        node.produce()
    items = list(node.queue)
    with stack.sim_link(NODE) as link:
        for k in (3, 0, 5, 1, 4, 2):
            link.publish(TOPIC, items[k][1])
        for mid, _ in items:
            assert (link.wait_ack(mid) or {}).get("status") == "accepted"
    rows = stored(node.boot_id, node.sim.start)
    assert [int(float(r["sequence"])) for r in rows] == [0, 1, 2, 3, 4, 5]
    assert_chronological_once(rows)


def test_ingestion_restart_during_drain_loses_nothing() -> None:
    n = 40
    node = RecoveringNode("normal", past_start(n), n)
    for _ in range(n):
        node.produce()
    node.ack_timeout_s = 20
    with stack.sim_link(NODE) as link:
        for _ in range(20):  # get the drain going
            node.pump(link)
            time.sleep(0.05)
        docker("restart", stack.INGESTION)
        wait_healthy(stack.INGESTION)
        assert node.drain(link, 180), f"{len(node.queue)} records never acknowledged"
    rows = stored(node.boot_id, node.sim.start)
    assert len(rows) == n
    assert_chronological_once(rows)


def test_storage_unavailable_withholds_acks_then_recovers() -> None:
    n = 10
    node = RecoveringNode("normal", past_start(n), n)
    for _ in range(n):
        node.produce()
    node.ack_timeout_s = 20
    docker("pause", stack.INFLUXDB)
    try:
        with stack.sim_link(NODE) as link:
            node.pump(link)
            time.sleep(10)
            node.pump(link)
            assert not node.acked, "acknowledged while storage was down"
            docker("unpause", stack.INFLUXDB)
            assert node.drain(link, 180), f"{len(node.queue)} records never acknowledged"
    finally:
        subprocess.run(["docker", "unpause", stack.INFLUXDB], capture_output=True, check=False)
        wait_healthy(stack.INFLUXDB)
        wait_healthy(stack.INGESTION)
    rows = stored(node.boot_id, node.sim.start)
    assert len(rows) == n
    assert_chronological_once(rows)


def test_clock_holdover_windows_keep_their_clock_and_quality() -> None:
    n = 18  # sntp, then holdover, then unsynchronized thirds (simulator scenario)
    node = RecoveringNode("clock_holdover", past_start(n), n)
    for _ in range(n):
        node.produce()
    with stack.sim_link(NODE) as link:
        assert node.drain(link, 60)
    rows = stored(node.boot_id, node.sim.start)
    assert len(rows) == n
    assert_chronological_once(rows)
    by_clock: dict[str, set[str]] = {}
    for r in rows:
        by_clock.setdefault(r["clock_source"], set()).add(r["quality"])
    assert by_clock["sntp"] == {"valid"}
    assert by_clock["holdover"] == {"valid"}
    assert by_clock["unsynchronized"] == {"degraded"}
    assert all(
        "clock_unsynchronized" in r["quality_flags"] for r in rows if r["quality"] == "degraded"
    )


def test_full_queue_drops_oldest_and_the_gap_is_visible() -> None:
    n = QUEUE_CAPACITY + 44
    node = RecoveringNode("normal", past_start(n), n)
    for _ in range(n):
        node.produce()
    assert node.dropped == 44
    with stack.sim_link(NODE) as link:
        assert node.drain(link, 240), f"{len(node.queue)} records never acknowledged"
    rows = stored(node.boot_id, node.sim.start)
    seqs = [int(float(r["sequence"])) for r in rows]
    assert len(rows) == QUEUE_CAPACITY
    assert seqs == list(range(44, n))  # the 44 oldest are a visible sequence gap
    assert_chronological_once(rows)
