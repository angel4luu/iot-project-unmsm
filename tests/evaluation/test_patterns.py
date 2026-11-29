"""E5 fixtures with known energy, coverage, timezone boundaries and reset behavior."""

from datetime import UTC, datetime, timedelta

import pytest
from experiments.evaluation.patterns import analyze, profile_csv

START = datetime(2026, 11, 16, 5, tzinfo=UTC)
STOP = START + timedelta(days=1)
WINDOW_SECONDS = 60


def row(
    minute: int, power: int, energy: int, counter: str = "first", quality: str = "valid"
) -> dict[str, str]:
    return {
        "_time": (START + timedelta(minutes=minute)).isoformat(),
        "duration_ms": str(WINDOW_SECONDS * 1000),
        "quality": quality,
        "validation": "not_validated",
        "active_power_W": str(power) if quality == "valid" else "",
        "active_energy_import_total_Wh": str(energy) if quality == "valid" else "",
        "counter_id": counter,
    }


@pytest.fixture
def history() -> list[dict[str, str]]:
    return [
        row(0, 10000, 10000, "previous-day"),
        *(row(m, 120, 2 * (m - 1)) for m in range(1, 57)),
        *(row(m, 0, 0, quality="invalid") for m in range(57, 61)),
        *(row(m, 60, 110 + m - 60) for m in range(61, 118)),
        *(row(m, 0, 0, quality="degraded") for m in range(118, 121)),
        row(121, 60, 0, "new-counter"),
        row(122, 60, 1, "new-counter"),
        row(1440, 60, 2, "new-counter"),
        row(1441, 120, 4, "new-counter"),
    ]


def test_patterns_use_eligible_hours_lima_dates_and_counter_deltas(history):
    metrics, profile = analyze(list(reversed(history)), START, STOP, WINDOW_SECONDS)
    assert metrics["stored_windows"] == 123
    assert metrics["quality_counts"] == {"valid": 116, "invalid": 4, "degraded": 3}
    assert metrics["invalid_window_share"] == pytest.approx(4 / 123)
    assert metrics["daily_energy_Wh"] == {"2026-11-16": 169}
    assert metrics["weekly_energy_Wh"] == 169
    assert metrics["eligible_hours"] == 1
    assert metrics["busiest_hour"] == {
        "start_lima": "2026-11-16T01:00:00-05:00",
        "start_utc": "2026-11-16T06:00:00+00:00",
        "energy_Wh": 57,
        "coverage_share": 0.95,
    }
    assert len(profile) == 24
    assert profile[0] == {
        "hour_lima": 0,
        "mean_power_W": 120,
        "valid_seconds": 3360,
        "coverage_share": pytest.approx(56 / 60),
    }
    assert profile[1]["mean_power_W"] == 60
    assert profile[2]["mean_power_W"] == 60
    assert profile[3]["mean_power_W"] is None
    assert profile[-1]["mean_power_W"] == 60
    assert "3,,0,0.0\n" in profile_csv(profile)


def test_patterns_reject_duplicate_end_times(history):
    with pytest.raises(ValueError, match="duplicate"):
        analyze([*history, history[1]], START, STOP, WINDOW_SECONDS)
