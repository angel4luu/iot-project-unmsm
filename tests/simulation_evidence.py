"""Evidence helpers for the simulated acceptance and recovery tests."""

import json
import os
import secrets
import statistics
from pathlib import Path


def simulation_seed(case: str) -> int:
    value = os.environ.get(f"SIMULATION_SEED_{case.upper()}")
    return secrets.randbits(32) if value is None else int(value)


def latency_stats(values: list[float]) -> dict[str, float | int | None]:
    ordered = sorted(values)
    return {
        "count": len(ordered),
        "mean": statistics.fmean(ordered) if ordered else None,
        "p50": statistics.median(ordered) if ordered else None,
        "p95": ordered[int(0.95 * (len(ordered) - 1))] if ordered else None,
        "max": ordered[-1] if ordered else None,
    }


def write_evidence(folder: Path, case: str, run_id: str, result: dict) -> None:
    directory = Path(os.environ.get("SIMULATION_EVIDENCE_DIR", folder))
    directory.mkdir(parents=True, exist_ok=True)
    name = f"{case}.json" if "SIMULATION_EVIDENCE_DIR" in os.environ else f"{run_id}.json"
    with (directory / name).open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2)
        out.write("\n")
