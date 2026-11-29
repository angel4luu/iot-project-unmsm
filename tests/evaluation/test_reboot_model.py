"""Fixture checks for the reboot experiment's simulator-only state."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from tests.recovery.test_outage import CHECKPOINT_INTERVAL_S, WINDOW_S, RebootingNode


@pytest.fixture
def node_before_reboot():
    started = datetime(2026, 11, 29, tzinfo=UTC)
    node = RebootingNode(started, 30, seed=71)
    for _ in range(CHECKPOINT_INTERVAL_S // WINDOW_S + 1):
        node.produce()
    return node


def test_only_checkpointed_energy_survives(node_before_reboot):
    before = node_before_reboot
    saved = before.checkpoint
    boot_at = before.sim.start + timedelta(seconds=before.next_index * WINDOW_S)
    after = RebootingNode(boot_at, 30, seed=72, checkpoint=saved)
    assert saved["utc"] == (before.sim.start + timedelta(seconds=CHECKPOINT_INTERVAL_S)).isoformat()
    assert after.sim.energy_wh == saved["total_Wh"]
    assert after.sim.energy_wh < before.sim.energy_wh
    assert after.boot_id != before.boot_id
    assert not after.queue

    after.produce()
    after.produce()
    first, second = [json.loads(raw) for _, raw in after.queue]
    assert [first["sequence"], second["sequence"]] == [0, 1]
    assert first["quality"]["flags"] == ["energy_continuity_uncertain"]
    assert second["quality"]["flags"] == []
    assert first["measurements"]["active_energy_import_total"]["counter_id"] == saved["counter_id"]
    assert first["measurements"]["active_energy_import_total"]["value"] > saved["total_Wh"]
