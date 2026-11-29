"""Recreate an absent E5 dataset and record the publication attempt.

Run only after checking the original seven-day dataset is absent:
    uv run --project services/ingestion python -m experiments.evaluation.publish_history
"""

import json
import shlex
import subprocess
from datetime import UTC, datetime

from experiments.evaluation.patterns import DATA, SOURCE
from experiments.evaluation.provenance import REPO, file_record, provenance

PUBLISH = ("make", "dataset-seven-day")


def main() -> int:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    started = datetime.now(UTC)
    env = provenance()
    stamp = started.strftime("%Y%m%dT%H%M%S%fZ")
    manifest = SOURCE.with_name(f"sim-e5-dataset-{stamp}.json")
    DATA.mkdir(exist_ok=True, parents=True)
    logfile = DATA / f"dataset-{stamp}.log"
    cert = REPO / "infrastructure/secrets" / f"node-{data['node_id']}.crt"
    key = cert.with_suffix(".key")
    commands = []
    if not (cert.is_file() and key.is_file()):
        commands.extend(
            [
                ("make", "dev-certs", f"CERT_NODES={data['node_id']}"),
                ("make", "infra-down"),
                ("make", "infra-up"),
            ]
        )
    commands.append(PUBLISH)
    steps = []
    summary = {}
    print(f"START {shlex.join(PUBLISH)} -> {manifest.relative_to(REPO)}", flush=True)
    with logfile.open("x", encoding="utf-8") as output:
        for command in commands:
            output.write(f"$ {shlex.join(command)}\n")
            output.flush()
            process = subprocess.run(  # noqa: S603 - fixed make targets
                command, cwd=REPO, stdout=output, stderr=subprocess.STDOUT, check=False
            )
            steps.append({"command": shlex.join(command), "exit_code": process.returncode})
            if process.returncode:
                break
    for line in logfile.read_text(encoding="utf-8").splitlines():
        if line.startswith('{"scenario": "history",'):
            summary = json.loads(line)
    passed = (
        steps[-1]["exit_code"] == 0
        and summary.get("seed") == data["seed"]
        and summary.get("published") == data["window_count"]
        and summary.get("acks") == data["window_count"]
    )
    document = {
        "experiment": "E5 dataset publication",
        "command": shlex.join(PUBLISH),
        "steps": steps,
        "seed": data["seed"],
        "simulated": True,
        "validation": "not_validated",
        "passed": passed,
        "utc_interval": {
            "start_inclusive": started.isoformat(),
            "stop_exclusive": datetime.now(UTC).isoformat(),
        },
        "dataset_utc_interval": data["utc_interval"],
        **env,
        "files": [
            file_record(path)
            for path in (
                SOURCE,
                logfile,
                REPO / "Makefile",
                REPO / "scripts/dev-certs.sh",
                REPO / "services/ingestion/src/energy_ingestion/cli/simulate.py",
                REPO / "experiments/evaluation/provenance.py",
                REPO / "experiments/evaluation/publish_history.py",
            )
        ],
        "metrics": summary,
    }
    with manifest.open("x", encoding="utf-8") as output:
        json.dump(document, output, indent=2)
        output.write("\n")
    print(f"{'PASS' if passed else 'FAIL'} {manifest.relative_to(REPO)}", flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
