# Codex handoff: A5 simulated evidence, table and figure scripts

Self-contained task for Codex. Claude keeps the verification of every number,
the Spanish drafting of Section III/IV, and the review (article AD-18).

## Context

Academic IoT prototype (UNMSM, Grupo 5): ESP32-S3 node monitoring a 12 V bulb,
MQTT 5 over mTLS to an ingestion service, InfluxDB/SQLite, Grafana, threshold
alerts. The physical prototype is not available for the experiments, so the
article's Results are written **from simulated evidence only**, clearly labeled
as simulated and "not validated". Hardware runs (E1 plausibility, E2 bulb
episodes, E3/E4 on the real node) stay pending; do not produce or estimate them.

Read first: `CLAUDE.md`, `AGENTS.md`, `.specify/memory/constitution.md`
(principles II measurement integrity, IV security, VI reproducibility),
`specs/001-energy-monitoring-system/plan.md` › Experiment runs, Test Strategy and
Future Dataset, `experiments/manifests/seven-day.json`, `experiments/manifests/ntfy-20261126.json`,
and the `Makefile` targets `infra-up`, `acceptance-simulated`, `test-recovery`,
`dataset-seven-day`, `evidence-export`, `evaluation-test`, `test`.

## Hard rules

- Never type, estimate, or adjust a number. Every value comes from a run you
  executed or from an existing manifest, and every manifest records the command,
  seed, code commit, environment, UTC interval, file hashes and `"simulated": true`,
  `"validation": "not_validated"` (follow the shape of `seven-day.json`).
- A failed run is kept and reported as failed; do not rerun until it passes
  without saying so. Report every run.
- No secrets, tokens, real endpoints or certificate material in tracked files.
- Do not edit `article/sections/*.tex`, `article/README.md` or `README.md`.
  Do not commit or push.
- Code comments and docs in English; table/figure labels in Spanish with
  `siunitx` (`\num{}`, `\SI{}`; decimal comma is set in the preamble).

## Tasks

1. **Stack.** Already running on this Mac (2026-11-28): Docker through Colima
   (`colima start --cpu 4 --memory 6` if it stopped), `uv`, `mosquitto` client and
   `docker compose` from Homebrew (put `/opt/homebrew/bin` first in `PATH`), a local
   `.env` bound to `127.0.0.1`, and lab certificates reissued after a fix to
   `scripts/dev-certs.sh` (explicit SKI/AKI; OpenSSL 4 omits them and Python 3.13+
   rejects the leaf). `make infra-health` passes. If you change certificates, run
   `make infra-down && make infra-up` so the containers pick them up. Add node
   certificates with `make dev-certs CERT_NODES=<id>`; register the simulated nodes
   and nominal calibrations as the targets and `guides/operations/e2e-walkthrough.md`
   require. Keep the machine awake during the 1-hour runs (`caffeinate -i`).
2. **E3 simulated (SC-002, SC-006).** Run `make acceptance-simulated` (1 h) **3 times**.
   Write `experiments/manifests/sim-e3-YYYYMMDD-runN.json` per run with: published,
   stored, application ACKs, duplicates, lost; fraction visible on the dashboard
   within 10 s; latency node event → stored and node event → dashboard-visible
   (mean, p50, p95, max, in s). If the acceptance test does not already emit these,
   add the minimal recording to it (or use `make evidence-export`), keeping its
   pass/fail assertions unchanged.
3. **E2 simulated (SC-004).** Run the 60-episode simulated alert acceptance
   (`tests/acceptance/test_us3_alerts.py`: 20 sustained, 20 brief surges shorter
   than `confirm_ms`, 20 below the limit, plus the server-down case) **once**.
   Write `experiments/manifests/sim-e2-YYYYMMDD.json` with the per-episode
   classification (TP/FN/FP/TN), confusion-matrix totals, local warning latency and
   remote alert latency (mean, p95, max), and the server-down outcome.
4. **E4 simulated (SC-003).** `make test-recovery OUTAGE=10m` **3 times**, plus
   1 run with a simulated node reboot during the outage if the simulator supports
   it (if not, say so and skip it). Write
   `experiments/manifests/sim-e4-YYYYMMDD-runN.json` with: cut and restore UTC
   times, windows generated during the outage, queued, delivered after restore,
   duplicates rejected, lost, time from restore to queue drained, and for the
   reboot run the reported gap.
5. **E5 patterns (SC-005).** New `experiments/evaluation/patterns.py` reading the
   existing seven-day dataset (InfluxDB, through `docker exec` as `export_daily.py`
   does; or from daily Parquet exports produced with `export_daily.py`). Output:
   hourly mean power profile by hour of day (America/Lima), energy per day (Wh),
   weekly energy, busiest hour computed only over hours with ≥ 95 % coverage,
   invalid-window share. Write `experiments/data/e5/patterns.csv` (hourly) and
   `experiments/manifests/sim-e5-patterns.json`. If the dataset is no longer in
   InfluxDB, republish it with `make dataset-seven-day` (same seed 740251) and
   record that.
6. **Table and figure generators.** New `experiments/evaluation/make_tables.py`
   that reads only the manifests above and writes:
   - `article/tables/tab-performance.tex` (E3 + E4 simulated, one row per metric,
     columns: métrica, objetivo, resultado (media de corridas), corridas),
   - `article/tables/tab-alerts.tex` (E2 simulated confusion matrix + latencies),
   - `article/tables/tab-patterns.tex` (E5 daily energy, weekly total, busiest hour),
   - `article/figures/fig07-patterns.tex` (pgfplots, single column, black-and-white
     friendly, hourly profile from `patterns.csv`; add `pgfplots` and
     `\pgfplotsset{compat=1.18}` to `article/main.tex` only if absent).
   Each generated file starts with a comment naming its source manifests and their
   sha256, and the command that generated it. Captions say "datos simulados,
   no validados". Add a `make tables` target.
7. **Tests.** Fixture-based tests in `tests/evaluation/` for `patterns.py` and
   `make_tables.py` with known answers; `make test` must pass.

## Report back

- Every run executed: command, pass/fail, manifest path.
- The key numbers per manifest (copied from the manifest, not retyped by hand).
- Anything skipped or not supported, and any deviation from this prompt.
- `git status --short` at the end.
