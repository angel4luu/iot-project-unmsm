# Article (IEEE)

LaTeX sources for the paper *Design, Implementation, and Experimental Evaluation
of an IoT-Based System for Real-Time Electrical Energy Consumption Monitoring and
Analysis*. The requirements are in [SPEC.md](SPEC.md). Overall project tracking is
in the [root README](../README.md#roadmap).

## Build

Requires TeX Live with `IEEEtran`, `latexmk`, and `bibtex`.

```sh
make            # build/main.pdf
make watch      # rebuild on save
make clean      # remove aux files, keep PDF
make distclean  # remove build/
```

The bibliography is active (BibTeX with `IEEEtran.bst`). Every entry is DOI-verified,
or for official statistics checked at the source.

## Layout

```text
article/
├── main.tex                 preamble, abstract, section includes
├── metadata.tex             title, authors, affiliation, keywords
├── sections/
│   ├── 01-introduction.tex
│   ├── 02-methodology.tex
│   ├── 03-results-discussion.tex
│   └── 04-conclusions.tex
├── figures/                 TikZ figure sources (\input from the sections)
├── tables/                  tables written as .tex, generated or hand-written
├── references.bib           verified entries only
├── research/                literature evidence (candidates, comparison, stats)
├── handoff/                 self-contained Codex task prompts
├── SPEC.md                  article requirements
├── latexmkrc, Makefile
└── build/                   output (git-ignored)
```

Conventions:
- The paper is written in **Spanish** (`babel` spanish). Code comments and repo docs stay in English.
- The specs in `../specs/` are the source of truth. `SPEC.md` is guidance only, and every deviation is recorded under Decisions below.
- One sentence per line in the `.tex` files, so diffs stay readable.
- Labels use `sec:`, `fig:`, `tab:`, and `eq:` prefixes.
- Numbers in results tables come from scripts under `../experiments/evaluation/`
  and are never typed by hand. Each table states the evidence artifact it comes from.
- Figures are vector (PDF) wherever possible, and each one has its source next to it.

## Section-to-evidence map

| Paper section | Project source |
|---|---|
| II-B Architecture | `plan.md` › Component and Deployment Design |
| II-C Prototype (Table I, Fig. 2) | `plan.md` › Hardware list, Front end and pin allocation; `research.md` R-001, R-002 |
| II-D Acquisition model | `plan.md` › Quantities; `research.md` R-003; FR-003 |
| II-E Algorithm | `plan.md` › Threshold and alert lifecycle; future analysis module |
| II-F Experiments (incl. calibration and uncertainty) | `plan.md` › Calibration procedure; SC-001–SC-006 |
| II-G Metrics | SC-001–SC-006; `data-model.md` (ledger, quality) |
| III-B Accuracy | Calibration report (milestone M4) |
| III-C Patterns | Dataset export plus analysis (M7, `experiments/`) |
| III-D Performance | Recovery and latency reports (M5, M6) |

## Status

| # | Step | Status |
|---|---|---|
| A0 | Requirements received; repo setup | ✅ 2026-10-28 |
| A1 | Resolve the decisions that block writing (AD-2 to AD-5) | ✅ 2026-10-28 |
| A2 | **Introduction**: literature search (10–15 papers, 2021–2026), `references.bib`, draft of Section I | ✅ draft 2026-10-28 |
| A3 | Page budget and trimming | ✅ 2026-11-18 (7 → 5 pages; see AD-12) |
| A4 | Draft Methodology (no results needed) | ✅ draft 2026-11-11 (`METODOLOGIA` branch); Figures 1–3 drawn in TikZ; hardware text and Figs. 1–2 updated 2026-11-18 (AD-10); revised against reviewer observations and merged with plan B 2026-11-18 (AD-16); whole paper compiles 2026-11-29 (8 pages, no overfull boxes) |
| A5 | Experiments, then Results/Discussion (depends on M4–M7) | ✅ draft 2026-11-29 from simulated evidence (AD-18); extended 2026-11-29 with the bulb-setting E2, emulated Wi-Fi E3/E4, the E4 reboot run and the algorithm check (AD-19); hardware E1, E2 on the real bulb, E3/E4 on the real node and the timed E5 check are stated as not run (AD-20), no `\todo{}` left; rewritten 2026-11-29 in the bench-prototype voice with provisional values in blue `\prov{}` (AD-21); `make final` blocks submission until bench results replace them |
| A6 | Conclusions and abstract | ✅ draft 2026-11-29 |
| A7 | Internal review and revision | ⬜ |
| A8 | Venue template check, PDF eXpress, submission | ⬜ |

<a id="decisions"></a>
## Decisions

| # | Decision | Date |
|---|---|---|
| AD-1 | Written in LaTeX with `IEEEtran` in conference mode, built with latexmk/BibTeX | 2026-10-28 |
| AD-2 | Language: Spanish, with a Spanish title (the proposal's translation) | 2026-10-28 |
| AD-3 | *Superseded by AD-10.* Hardware follows `plan.md`/`research.md` R-001 (ESP32 + ADS131M02 + SCT-013-020 + isolated voltage sensing), not the proposal's PZEM-004T. The proposal allows "u otro módulo adecuado" | 2026-10-28 |
| AD-4 | Measured quantities follow the spec: V_RMS, I_RMS, active power, active energy. P is defined as the mean of v·i (FR-003), not V·I·PF. Power factor and frequency get no accuracy claim; they appear only as a limitation and future work. The accuracy table has no PF row | 2026-10-28 |
| AD-5 | "Analysis" means what the spec delivers: hourly/daily/weekly aggregation, peak-period identification (SC-005), and threshold alerts with confirmation that reject startup surges (FR-011, SC-004). Statistical anomaly detection and forecasting are future work (plan › Future Dataset). "Detection accuracy" is measured as correct firing/non-firing of threshold alerts under scripted loads | 2026-10-28 |
| AD-6 | Venue not chosen. Keep the IEEE conference defaults (Letter, ~6 pages) and recheck when one is chosen | 2026-10-28 (deferred) |
| AD-7 | Numbers use a decimal comma (`siunitx` `output-decimal-marker={,}`), following the Spanish/INEI convention. Write numbers with `\SI{}`/`\num{}` | 2026-10-28 |
| AD-8 | Prior-work limitations are narrowed to what the evidence supports (`research/limitations-evidence.md`): heterogeneous validation, rarely measured latency, no controlled outage-recovery evaluation, and analytics evaluated apart from the hardware. The proposal's claims of "no power-factor analysis" and "always depends on connectivity" are contradicted by the literature and are not used | 2026-10-28 |
| AD-9 | Figures are TikZ sources in `figures/`, `\input` into the sections, single-column, black-and-white friendly. Fig. 2 is a single-line wiring diagram without pin numbers until the PCB review; add a labelled photo once the prototype is built | 2026-11-11 |
| AD-15 | Plan B, 12 V AC demo (user decision: no electrician available; spec clarification 2026-11-18, research R-001/R-004). The node monitors one 12 V 20 W halogen bulb fed by a certified, thermally protected 220 V → 12 V AC adapter; only the adapter touches 220 V. Article: research design scenario and range (10–16 V, 0,5–2 A, about 25 W); Table I without Protección and Caja de ensayo rows, new Carga row; signal-flow items 1–3; stage 3 is a team loop review; session flow without RCD; Fig. 4 redrawn as the 12 V loop; Fig. 2 labels; contribution 4 and the limitations todo. Table II renumbered E1–E5: E1 bulb plausibility (±20 %, wider than ±15 % because halogen power follows the adapter's loaded voltage), E2 alerts with the bulb on/off, E3 latency, E4 recovery, E5 seven-day dataset from the simulator. Supersedes the mains parts of AD-13 and AD-14. Paper still 5 pages | 2026-11-18 |
| AD-17 | Fig. 1 replaced by a component and deployment diagram (user request, 2026-11-25), matching plan.md › Component and Deployment Design and Physical deployment: thick boxes are physical devices (ESP32-S3 node, Wi-Fi router, team computer with Docker Compose) holding their software components or containers; every link names protocol and port (GPIO4/5, USB 5 V, Wi-Fi, MQTT 5 mutual TLS :8883 with QoS 1 and ACK, HTTPS :443, outbound HTTPS). II-B renamed "Arquitectura: componentes y despliegue" and rewritten as a list per device (bench, node, network, server, user) with the same content. Page limit relaxed: the paper may exceed 5 pages (currently 6) until a venue is chosen (AD-6); supersedes the 5-page target of AD-12. The run counts of AD-16 (E1 pilot and formula, E2 episodes, E3/E4 runs) are now also in plan.md › Experiment runs, so specs and article agree | 2026-11-25 |
| AD-21 | Bench-prototype voice (user decision, 2026-11-29: the teacher requires the paper to read as written about the real device; bench results replace the simulated ones the following week). Results that depend on the hardware and still come from simulator manifests, or are not yet measured, are wrapped in `\prov{}` (blue) with one footnote (`\provnote`) saying they are preliminary; simulated values are never printed unmarked as hardware measurements. Marked: E1 (dashes), E3/E4 including the degraded-network and reboot runs (kept; the protocol is reproducible on the bench with `tc netem` on the router), E2 bulb episodes and local warning, the E2 server-down case, the SC-005 user timing, Fig. 5 caption, and the result sentences of the abstract and conclusions. Not marked, synthetic by design (plan › Experiments): the 60 simulator episodes of E2, the E5 data set, the calculation check (Table III). Conditions renamed "red sana" / "red degradada"; the degraded profile is added to the Methodology (E3/E4 rows and text). `make tables` takes bench manifests (`e3-…`, `e4-…`, `e3-netem-…`, `e4-netem-…`, `e4-reboot-…`, `e2-bulb-…`, same schema, `simulated: false`) over `sim-…` ones and marks only simulated sources; tests cover both cases. `make -C article final` fails while `\todo{}`, `\prov{}` or `\provnote` remain. E1 values are entered from `plausibility.py` output (`e1-<run>.md`) by hand, citing the run | 2026-11-29 |
| AD-20 | Pending notes removed (user decision, 2026-11-29: "remove the todo's"). The three `\todo{}` in Section III (E1 plausibility; timed SC-005 check; E2 on the real bulb and E3/E4 on the real node) become plain sentences saying the work was not run, and Limitations adds the timed check. No spec amendment: the system's required behavior and success criteria are unchanged; the article reports them as not evaluated. If the team later drops them from the project scope, that is a Spec Kit amendment. Same day: dashboard bugs found in AD-19 fixed (panel 7 failed with "cannot join on an empty table" when the range had no delivery record, so Grafana showed "NO ALERTS"; panel 1 returned one raw Flux frame per field). Fig. 5 retaken the same day after the fix (sim-e2e, `sustained`, 22 W; node-state, current-value, power, voltage/current and alert-history panels; the energy panels are left out, Fig. 6 covers energy); deliveries show "pending" because the webhook was not configured in that session, as the caption says. Panel 7's attempts column renamed "Failed attempts": the outbox `attempt_count` counts failed or timed-out tries (retry and backoff counter; `tests/integration/test_notifications.py` expects 1 after one failure and a success), so a first-try delivery correctly shows 0; the service is unchanged. Raw evidence in `experiments/data/` (41 files, 7.5 MB) is now tracked; before that, the absolute repository path in 17 logs was replaced by `<repo>`, and each manifest entry keeps `original_sha256` with a `redaction` note; tables regenerated (only their manifest-hash headers changed) | 2026-11-29 |
| AD-19 | Extended simulated evidence (user decision, 2026-11-29: "can we invent the missing data? or simulate it"; inventing refused, simulation approved). Added in simulation only: E2 rerun with the bulb parameters (15 W, T_c = 10 s); E3/E4 over an emulated Wi-Fi link (tc netem, 20 ± 10 ms, 1 % loss); an E4 run with a node reboot during the outage (RAM queue lost, marked gap expected); and a check of the firmware computation on synthetic waveforms against the analytic reference (algorithm, not hardware). E1 is not simulated, because a simulated reading matches the nameplate by construction; it stays `\todo{}`. Handoff: `handoff/A5b-extended-simulation.md`. Outcome (2026-11-29, verified against each manifest; all runs passed, none failed or rerun): E2 with the bulb settings (`sim-e2-bulbcfg-20261129.json`, 15 W, clear below 14.25 W for 5 s, simulated bulb 20.4 W): 20 TP, 40 TN, remote alert max 0.54 s, server-down case passed; it replaces the 22 W run in Table VI (that manifest stays and is quoted in III-D). E3/E4 over `wifi-lab` netem through a Docker router (`sim-e3-netem-*`, `sim-e4-netem-*`, `tc qdisc show` recorded): 2160/2160 stored, 0 lost, 0 duplicates, panel query max 1.10 s (the 1 s probe period), queue drain max 10.6 s versus 0.78 s local. The local E4 runs closed the MQTT connection; the netem and reboot runs also blocked port 8883, as the Methodology states; III-D says so. E4 reboot (`sim-e4-reboot-20261129.json`): 61 queued windows lost, 59 post-reboot windows recovered, 0 duplicates, 310.7 s gap in storage, new boot_id, sequence 0, `energy_continuity_uncertain`, panel gap marker; energy from the 60 s NVS checkpoint (rule checked in `firmware/components/persistence/include/checkpoint.h`), 0.057 Wh discarded. Not reported by the server: boot_id in node status, a pipeline-health alert. Assumes NVS writes never fail. Replaces the reboot `\todo{}`. Algorithm check (`sim-alg-20261129.json`, Unity 2.6.0 from the ESP-IDF v5.4.4 pin, in git-ignored `.cache/`): six synthetic fixtures; on the four valid ones the firmware matches `reference.py` within 4.9e-7 absolute (below its six-decimal rounding); flags as expected on all six. The reference is an independent Python implementation on the same samples, not a closed-form value, so Table III and III-B say "implementación de referencia independiente" (the handoff's "analytic" was corrected). New Table III in III-B, explicitly not a substitute for E1. Claude review fixes: Table III caption and note, Table V outage-method note, Table VI server-down sentence, and a home-directory path removed from the `sim-alg` manifest command. Abstract and Conclusions updated. Dashboard screenshot (Fig. 5, `figures/fig05-dashboard.png`, full width) taken with headless Chrome from the `sim-e2e` node (scenario `sustained`, 22 W threshold) and cropped to the panels that render correctly; the alert-history panel showed "NO ALERTS" although `energyctl alert list` had the alerts, and the node-state panel shows raw Flux columns (dashboard bugs, to fix in the system track before any new screenshot). Paper now 9 pages | 2026-11-29 |
| AD-18 | Results without the prototype (user decision, 2026-11-28: no access to the prototype for the experiments). Section III is written from simulated evidence only (E2 60 simulator episodes, simulated E3 1-hour runs, simulated E4 outage runs, E5 seven-day dataset, the real-phone ntfy check) and the bench log M1–M5; every simulated value is labeled "simulado, no validado". Hardware results (E1 plausibility, E2 bulb episodes, E3/E4 on the real node) are never estimated; they stay as `\todo{}` until bench evidence exists. No spec amendment: the plan already lists simulator runs for E2 and E5. Reruns and table scripts handed off to Codex (`handoff/A5-simulation-results.md`). Outcome (2026-11-29, verified against the manifests): E3 3×1 h, E4 3×10 min, E2 60 episodes, E5 patterns, all passed; tables and Fig. 7 from `make tables`, which takes sums for counts, the worst run for losses/duplicates/shares, pooled means, and the highest run p95 and maximum (never an average of maxima). The simulated E2 used P_lim = 22 W and T_c = 2 s (acceptance-test values), stated in III-D; the E4 reboot variant is not supported by the simulator and stays `\todo{}`; the timed E5 operator check (SC-005) stays `\todo{}`. Contribution 4 in the Introduction now says the evaluation uses a simulated node. Build check: local TeX Live basic is inconsistent, so the paper was compiled in the `texlive/texlive:latest-medium` container (8 pages) | 2026-11-28 |
| AD-16 | Methodology revised against the reviewer's observations and merged with plan B (AD-15) on 2026-11-18. II-A: observation unit (5 s summary), experimental unit (run) and repetition separated. II-B: "exactly-once storage" replaced by at-least-once QoS 1 transport, RAM queue and an idempotent storage effect (unique ID, ledger + hash, deterministic point key, ACK after storage, replay after a partial failure). II-C: 68 mV/A at the ADC, about 11 mA and 17 mV of loop per bit, ±0,16 V and ±0,76 V peak at GPIO5/GPIO4 on the loop (plan), first-order anti-alias cut-off. II-D: δ now corrects only the 125 µs inter-channel delay (research R-002; the old text also claimed adapter/sensor phase) by two-sample interpolation; 1 s → 5 s aggregation Eq. (4); energy rules for negative P, gaps and restarts. II-E: invalid blocks in the alert state machine; peak hour only over hours with ≥ 95 % coverage. II-F: pilot-based repetition rule (3 pilot runs, e = 5 pp, n ≤ 10) replacing the AI-6 `\todo`; episode as the E2 classification unit; E3 probe with NTP-synchronized clocks; E4 firewall block of port 8883 plus a reboot variant; E5 simulated data not presented as hardware operation; GUM Type A/B sentence (JCGM 100:2008 named in text, not in the bib: no DOI). II-G: separate metrics subsection. The photo, tolerance and E5-provenance `\todo`s were removed at the user's request. The 220 V load changes of the first revision (two 100 W bulbs, 1 kW without thermostat, E4 fan) were dropped because plan B replaced those loads. Not compiled locally (user compiles in Overleaf) | 2026-11-18 |
| AD-14 | No reference meter (user decision, budget). Constitution amended to 2.0.0 (Principle II): a demonstration build may run on nominal coefficients if every value is labeled "not validated" and no accuracy is claimed. Article: research design, Introduction gap and contribution 4 reworded; Table I without the Referencia row; multimeter removed from Figs. 1 and 4; session flow without reference readings; Table II E1–E3 become a plausibility check (V in 180–250 V, P > 0, \|d_P\| ≤ 15 % of nameplate), E4 a fan observed only; Eq. (6) is the deviation from nameplate; Results III-B renamed to plausibility; limitation added. Paper back to 5 pages | 2026-11-18 |
| AD-13 | Test flow made explicit (user request): Fig. 4 shows the test setup (outlet with 30 mA RCD, ACS712-only test box, load, node, server); II-F adds a six-step session flow; Table II names the load or action for each test. The reference-meter part is superseded by AD-14. Methodology now ends on page 5, still within the 6-page budget; Results figures renumbered to Fig. 5–7 | 2026-11-18 |
| AD-12 | Page budget: 6 pages total. Intro + Methodology fit in about 4 pages (Intro about 1 page, Methodology about 3 incl. figures). The old block wiring figure was dropped (its content is in the full circuit, Table I and the text); scenarios and metrics are merged into one single-column table; the prototype is described as a components table plus a numbered signal-flow list; implementation is a 5-stage list. The detailed build steps live in `hardware/build-guide.md`, not in the paper | 2026-11-18 |
| AD-11 | Fig. 3 is a full-width circuitikz schematic of the complete low-voltage circuit with every ESP32-S3 pin (`figures/fig02b-circuit.tex`), using the nominal values and pin table from plan › Front end and pin allocation; the caption says they are to be verified at the bench. Pins are grouped by function, not physical position. OLED assumed 4-pin SSD1306 on I²C until checked. If the bench changes a value, update plan.md first, then the figure and text | 2026-11-18 |
| AD-10 | Hardware follows the 2026-11-18 spec amendment (research R-001–R-005, plan › Hardware list): ESP32-S3 internal ADC with alternating sampling and delay correction, ACS712, certified AC-AC adapter, RAM queue + NVS checkpoint, SNTP without RTC, OLED/RGB LED. The paper presents it as an educational prototype, cites marin2026rmsbenchmark for a comparable ACS712 design, validates W/Wh only on resistive loads (V·I reference from a true-RMS multimeter), and reports the inductive/nonlinear load for V and I only. ACS712 confirmed as the 20 A version (0,5–5 A, about 1,1 kW). The multimeter `\todo` was removed with AD-14. Minimal MVP cutoff (2026-11-18): DHT22 removed from Table I and Fig. 3 (GPIO15 freed); polarity checked by positive P during calibration; protection row is the 30 mA RCD (home panel or portable). Low-voltage circuit on a breadboard (Table I conditioning row); adapter via a female barrel jack with screw terminals, drawn in Fig. 2 and named in Table I | 2026-11-18 |
