"""Compare the host firmware test's synthetic waveform output with the reference."""

import argparse
import csv
import json
import math
import os
import platform
import re
import shlex
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from experiments.evaluation.provenance import REPO, command_output, file_record
from tests.fixtures.waveforms import reference

UNITY_SOURCE = (
    "https://github.com/ThrowTheSwitch/Unity/tree/bf560290f6020737eafaa8b5cbd2177c3956c03f/src"
)
IDF_SOURCE = "https://github.com/espressif/esp-idf/tree/v5.4.4/components/unity"
UNITY_FILES = ("unity.c", "unity.h", "unity_internals.h")
FIXTURES = REPO / "tests/fixtures/waveforms"


def compare(actual: Path, expected: Path) -> dict:
    with actual.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    oracle = json.loads(expected.read_text(encoding="utf-8"))
    expected_fixtures = oracle["fixtures"]
    if {row["fixture"] for row in rows} != expected_fixtures.keys() or len(rows) != len(
        expected_fixtures
    ):
        raise ValueError("the host CSV must contain exactly one row per reference fixture")
    results = {}
    for row in rows:
        name = row["fixture"]
        wanted = expected_fixtures[name]
        flags = sorted(filter(None, row["flags"].split("|")))
        quantities = {}
        for key in reference.QUANTITIES:
            got = float(row[key])
            measured = got if math.isfinite(got) else None
            ref = wanted[key]
            error = abs(measured - ref) if measured is not None and ref is not None else None
            rel = error / abs(ref) if error is not None and ref else None
            tol = oracle["tolerance"][key]
            quantities[key] = {
                "firmware": measured,
                "reference": ref,
                "absolute_difference": error,
                "relative_difference": rel,
                "within_tolerance": (
                    None
                    if ref is None
                    else error is not None and error <= max(tol["abs"], abs(ref) * tol["rel"])
                ),
            }
        results[name] = {
            "reference_valid": wanted["valid"],
            "firmware_flags": flags,
            "expected_flags": wanted["flags"],
            "flags_as_expected": flags == sorted(wanted["flags"]),
            "quantities": quantities,
        }
    return results


def run(idf: Path) -> bool:
    started = datetime.now(UTC)
    stem = f"sim-alg-{started:%Y%m%d}"
    manifests = REPO / "experiments/manifests"
    if (manifests / f"{stem}.json").exists():
        stem += f"-attempt-{started:%Y%m%dT%H%M%S%fZ}"
    folder = REPO / "experiments/data" / stem
    folder.mkdir(parents=True, exist_ok=False)
    manifest = manifests / f"{stem}.json"
    actual = folder / "host-fixtures.csv"
    log = folder / "firmware-test.log"
    env = {"FIRMWARE_FIXTURE_OUTPUT": str(actual)}
    command = ["make", "firmware-test", f"IDF_PATH={idf}"]
    code_commit = command_output("git", "rev-parse", "HEAD")
    git_dirty = bool(command_output("git", "status", "--porcelain"))
    metrics = {}
    unity_version = None
    version_commands = {
        "compiler": ("cc", "--version"),
        "cmake": ("cmake", "--version"),
        "ninja": ("ninja", "--version"),
    }
    environment = {"platform": platform.platform(), "python": platform.python_version()}
    fixture_parameters = {name: reference.load(name).header for name in reference.FIXTURES}
    sources = [
        REPO / "Makefile",
        REPO / "experiments/evaluation/algorithm_check.py",
        REPO / "experiments/evaluation/provenance.py",
        REPO / "services/ingestion/uv.lock",
        *sorted(FIXTURES.glob("*.csv")),
        *(FIXTURES / name for name in ("expected.json", "frontend.json", "reference.py")),
        REPO / "firmware/test/host/CMakeLists.txt",
    ]
    for directory in ("firmware/components", "firmware/test/host", "firmware/main"):
        sources.extend(
            sorted(
                path
                for path in (REPO / directory).rglob("*")
                if path.suffix in {".c", ".h"} and "build" not in path.parts
            )
        )
    unity_dir = idf / "components/unity/unity/src"
    sources.extend(unity_dir / name for name in UNITY_FILES)
    exit_code = 1
    error = None
    with log.open("x", encoding="utf-8") as output:
        try:
            for name, args in version_commands.items():
                environment[name] = command_output(*args).splitlines()[0]
            header = (unity_dir / "unity.h").read_text(encoding="utf-8")
            unity_version = ".".join(
                re.search(rf"^#define UNITY_VERSION_{part}\s+(\d+)", header, re.M)[1]
                for part in ("MAJOR", "MINOR", "BUILD")
            )
            test = subprocess.run(  # noqa: S603 - fixed make target
                command,
                cwd=REPO,
                env={**os.environ, **env},
                stdout=output,
                stderr=subprocess.STDOUT,
                check=False,
            )
            exit_code = test.returncode
            if actual.exists():
                metrics = compare(actual, FIXTURES / "expected.json")
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            error = str(exc)
    passed = (
        exit_code == 0
        and error is None
        and bool(metrics)
        and all(
            fixture["flags_as_expected"]
            and all(q["within_tolerance"] is not False for q in fixture["quantities"].values())
            for fixture in metrics.values()
        )
    )
    record = {
        "experiment": "ALG",
        "command": shlex.join(command),
        "command_environment": {"FIRMWARE_FIXTURE_OUTPUT": str(actual.relative_to(REPO))},
        "code_commit": code_commit,
        "git_dirty": git_dirty,
        "environment": environment,
        "utc_interval": {
            "start_inclusive": started.isoformat(),
            "stop_exclusive": datetime.now(UTC).isoformat(),
        },
        "seeds": {name: header["seed"] for name, header in fixture_parameters.items()},
        "simulated": True,
        "validation": "not_validated",
        "note": "Señales sintéticas: no es una medición del hardware.",
        "emulation": {
            "profile": "host replay of deterministic synthetic ADC fixtures",
            "fixture_parameters": fixture_parameters,
        },
        "unity": {"version": unity_version, "source_url": UNITY_SOURCE, "esp_idf_pin": IDF_SOURCE},
        "comparison": {
            "reference": "expected.json, generated by reference.py and shared with expected.csv",
            "flag_scope": "metering block sample_gap and adc_clipped fixture flags",
            "relative_difference": "absolute difference / abs(reference); null at zero",
            "invalid_reference": "no numerical comparison; raw finite block diagnostics retained",
        },
        "passed": passed,
        "exit_code": exit_code,
        "error": error,
        "metrics": {"fixtures": metrics},
        "files": [file_record(path) for path in (*sources, log, actual) if path.is_file()],
    }
    with manifest.open("x", encoding="utf-8") as output:
        json.dump(record, output, indent=2, allow_nan=False)
        output.write("\n")
    print(f"{'PASS' if passed else 'FAIL'} {shlex.join(command)} -> {manifest.relative_to(REPO)}")
    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--idf-path", type=Path, default=REPO / ".cache/a5b-esp-idf")
    return 0 if run(parser.parse_args().idf_path.resolve()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
