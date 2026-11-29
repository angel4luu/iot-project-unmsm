# Codex handoff: A5b extended simulated evidence (E2 bulb settings, network emulation, reboot, algorithm check)

Self-contained task for Codex. Claude keeps the verification of every number
against its manifest, the Spanish drafting of Section III, and the review
(article AD-18, AD-19).

## Context

Academic IoT prototype (UNMSM, Grupo 5): ESP32-S3 node monitoring a 12 V bulb,
MQTT 5 over mTLS to an ingestion service, InfluxDB/SQLite, Grafana, threshold
alerts. The physical prototype is not available, so the article's results come
from **simulated evidence only**, labeled "simulado, no validado". A first round
(handoff `A5-simulation-results.md`) produced `experiments/manifests/sim-e{2,3,4,5}-*.json`
and `make tables`. This round adds four simulated experiments that bring the
evidence closer to the Methodology. Hardware results (E1 plausibility, anything
"on the real node") are never produced, estimated, or approximated.

Read first: `CLAUDE.md`, `AGENTS.md`, `.specify/memory/constitution.md`
(II measurement integrity, IV security, VI reproducibility),
`specs/001-energy-monitoring-system/plan.md` › Experiment runs and Test Strategy,
`article/sections/02-methodology.tex` (E2–E4, Table II, metrics), the previous
handoff `article/handoff/A5-simulation-results.md` and its outputs
(`experiments/evaluation/run_simulated.py`, `tests/simulation_evidence.py`,
`experiments/evaluation/make_tables.py`, the existing `sim-*` manifests).

## Environment (this Mac, already working)

Docker through Colima (`colima start --cpu 4 --memory 6` if stopped), `uv`,
`mosquitto` client and `docker compose` from Homebrew: put `/opt/homebrew/bin`
first in `PATH`. `.env` binds to `127.0.0.1`. `make infra-health` passes. After
certificate changes run `make infra-down && make infra-up`. Keep the machine
awake during long runs (`caffeinate -i`).

## Hard rules

- Never type, estimate, or adjust a number. Every value comes from a run you
  executed; every manifest records command, seeds, code commit, `git_dirty`,
  environment, UTC interval, file hashes, `"simulated": true`,
  `"validation": "not_validated"`, and the exact emulation parameters.
- Keep failed runs and report them as failed; never rerun silently until it passes.
- Do not change pass/fail assertions of existing tests, the ingestion service's
  behavior, the contracts, or the firmware sources. New simulator options must
  default to the current behavior, so earlier manifests stay reproducible.
- No secrets or real endpoints in tracked files. Do not edit
  `article/sections/*.tex`, `article/README.md`, or `README.md`. Do not commit.
- Code comments and docs in English; table labels in Spanish with `siunitx`.

## Tasks

1. **E2 with the bulb parameters (SC-004).** Rerun the 60-episode simulated
   alert acceptance (20 sustained, 20 brief surges shorter than `confirm_ms`,
   20 below the limit, plus the server-down case) with the Methodology's
   values: `limit_W = 15`, `confirm_ms = 10000`, clear below 95 % of the limit,
   the bulb-level simulated power (about 20.4 W when on). Add parameters to the
   test/simulator rather than editing the defaults. Manifest:
   `experiments/manifests/sim-e2-bulbcfg-YYYYMMDD.json`, same shape as
   `sim-e2-20261129.json` (per-episode classification, confusion matrix,
   local and remote latency stats, server-down outcome, config).

2. **E3/E4 over an emulated Wi-Fi link.** Run the simulated node so that its
   traffic to the broker crosses a `tc netem` qdisc (for example, run the
   simulator in a container with `--cap-add NET_ADMIN` on the stack network and
   apply netem to its interface; any method is fine if the parameters are
   recorded and verified). Profile `wifi-lab`: delay 20 ms, jitter 10 ms
   (normal distribution), loss 1 %. Record the `tc qdisc show` output in the
   manifest as proof the qdisc was active. Runs:
   - E3: 3 × 1 h (`sim-e3-netem-YYYYMMDD-runN.json`), same metrics as the
     current E3 manifests (published, stored, ACKs, lost, duplicates, visibility
     share, event→stored and event→dashboard-query stats).
   - E4: 3 × 10 min outage with port 8883 blocked, as `make test-recovery`
     (`sim-e4-netem-YYYYMMDD-runN.json`), same metrics as the current E4 manifests.
   Note: clocks are still shared (same host), so no NTP error is represented;
   write that in each manifest's `note`.

3. **E4 reboot variant.** Add a simulator scenario/option where the node
   reboots during the outage: the RAM queue is lost (plan › Telemetry: the queue
   survives network outages, not node power loss), the node comes back with a
   new `boot_id`, sequence restarts, and the energy counter continues from the
   last NVS checkpoint as the firmware does (check `firmware/` and
   `data-model.md` for the exact rule; do not invent one). Run 1 × 10 min outage
   with the reboot in the middle, on the plain link. Manifest
   `sim-e4-reboot-YYYYMMDD.json`: windows generated before/after the reboot,
   windows lost with the queue, whether the server reports the gap (how:
   status/boot change, data-gap marker, health alert), duplicates, and the
   recovered share of windows generated after the reboot. Expected outcome per
   Methodology: a marked gap, not recovery; report whatever actually happens.

4. **Algorithm check on synthetic signals.** Run the firmware's computation
   (`make firmware-test`) on this PC. It needs Unity at
   `$IDF_PATH/components/unity/unity/src`: fetch only what is needed (for
   example the ThrowTheSwitch Unity release pinned by ESP-IDF 5.4) into a
   git-ignored directory under `.cache/` and point `IDF_PATH` at a directory
   with that layout; record the Unity version and source URL. Then add
   `experiments/evaluation/algorithm_check.py` that, for each fixture in
   `tests/fixtures/waveforms/` (sine_inphase, lag60, dc_offset, clipping,
   no_current, sample_gap), compares the firmware's V_rms, I_rms, P, energy and
   flags with the analytic reference (`expected.csv` / `reference.py`) and
   writes the absolute and relative differences plus the expected-flag check to
   `experiments/manifests/sim-alg-YYYYMMDD.json`. Get the firmware outputs from
   the host test run (add a host-test option to emit them as CSV/JSON if needed,
   without changing the computation code). Label it as synthetic signals,
   "no es una medición del hardware".

5. **Tables.** Extend `make_tables.py` (keep its aggregation rules: sums for
   counts, worst run for losses/duplicates/shares, pooled means, highest p95 and
   maximum) to also emit:
   - `article/tables/tab-alerts.tex` from the bulb-config E2 manifest (the
     22 W manifest stays on disk; state the config in the caption),
   - `article/tables/tab-performance.tex` with a column per link condition
     (local / Wi-Fi emulado) for E3 and E4, plus the reboot run's rows,
   - `article/tables/tab-algorithm.tex` (fixture, V/I/P relative error vs.
     analytic reference, flags as expected yes/no).
   Every file starts with its source manifests and sha256 and the generating
   command. Add fixture-based tests in `tests/evaluation/`; `make evaluation-test`
   and `make lint` must pass.

## Report back

- Every run: command, pass/fail, manifest path, the emulation parameters used.
- Key numbers per manifest, copied from the manifest.
- Anything not supported, skipped, or deviating from this prompt (especially
  the reboot energy rule and how the gap is reported).
- `git status --short` at the end.
