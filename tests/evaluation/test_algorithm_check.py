"""Verify comparisons use the magnitude of the reference and preserve missing values."""

import json

import pytest
from experiments.evaluation.algorithm_check import compare

from tests.fixtures.waveforms.reference import QUANTITIES


@pytest.fixture
def readings(tmp_path):
    actual, expected = tmp_path / "actual.csv", tmp_path / "expected.json"
    actual.write_text(
        "fixture,flags,v_rms_v,i_rms_a,active_power_w,energy_wh\n"
        "valid,,12,0.1,-3,0.25\n"
        "gap,sample_gap,12,1,2,0\n"
    )
    expected.write_text(
        json.dumps(
            {
                "fixtures": {
                    "valid": {
                        "valid": True,
                        "flags": [],
                        "v_rms_v": 12,
                        "i_rms_a": 0,
                        "active_power_w": -2,
                        "energy_wh": 0.2,
                    },
                    "gap": {"valid": False, "flags": ["sample_gap"], **dict.fromkeys(QUANTITIES)},
                },
                "tolerance": {name: {"rel": 0.01, "abs": 0.2} for name in QUANTITIES},
            }
        )
    )
    return actual, expected


def test_zero_negative_and_absent_reference_values(readings):
    fixtures = compare(*readings)
    valid = fixtures["valid"]
    assert valid["flags_as_expected"]
    assert valid["quantities"]["active_power_w"] == {
        "firmware": -3,
        "reference": -2,
        "absolute_difference": 1,
        "relative_difference": 0.5,
        "within_tolerance": False,
    }
    assert valid["quantities"]["i_rms_a"]["relative_difference"] is None
    assert valid["quantities"]["i_rms_a"]["within_tolerance"]
    assert fixtures["gap"]["flags_as_expected"]
    assert fixtures["gap"]["quantities"]["v_rms_v"] == {
        "firmware": 12,
        "reference": None,
        "absolute_difference": None,
        "relative_difference": None,
        "within_tolerance": None,
    }


def test_missing_fixture_is_rejected(readings):
    actual, expected = readings
    actual.write_text("\n".join(actual.read_text().splitlines()[:-1]))
    with pytest.raises(ValueError, match="exactly one row"):
        compare(actual, expected)
