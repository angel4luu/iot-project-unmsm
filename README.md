# Intelligent Energy Monitoring System — UNMSM IoT, Grupo 5

A small device measures the electricity used by a 12 V bulb powered by a safe plug-in adapter (no 220 V wiring by the team), sends the data
over Wi-Fi to a local server, and shows it on a dashboard with alerts when
consumption goes over a limit. We are also writing an IEEE article (in Spanish)
about it.

**Team**: Matias Vincula · Abigail Llana · Oscar Monzon · Angela Jara · Illary León

> Status: ✅ done · 🔄 in progress · ⏳ next · ⬜ not started · ⏸ on hold

## Where things are

| What | Where |
|---|---|
| System specification (the source of truth) | [specs/001-energy-monitoring-system/](specs/001-energy-monitoring-system/) |
| Prototype build guide, in Spanish (wiring, checks, safety) | [hardware/build-guide.md](hardware/build-guide.md) |
| Bench integration, step by step (M1–M9, full kit) | [hardware/integration-roadmap.md](hardware/integration-roadmap.md) |
| Bench integration without the OLED and the 12 V adapter (the guide we follow now; derived from the one above) | [hardware/integration-roadmap-no-oled-no-adapter.md](hardware/integration-roadmap-no-oled-no-adapter.md) |
| Bench results, one dated entry per session (source for the article) | [experiments/bench-log.md](experiments/bench-log.md) |
| Guided end-to-end walkthrough with the simulated node | [guides/operations/e2e-walkthrough.md](guides/operations/e2e-walkthrough.md) |
| Article (LaTeX) and its tracker | [article/](article/) · [article/README.md](article/README.md) |
| Rules for AI assistants | [CLAUDE.md](CLAUDE.md), [AGENTS.md](AGENTS.md) |

Build the article: `make -C article` → `article/build/main.pdf`

## Continue the bench work (for teammates)

We are at **M5-lite** of the reduced-kit guide
[integration-roadmap-no-oled-no-adapter.md](hardware/integration-roadmap-no-oled-no-adapter.md)
(we don't have the OLED or the 12 V AC adapter yet). That guide follows the full
[integration-roadmap.md](hardware/integration-roadmap.md) and says which steps to skip
and how to add the missing parts later (add-ons A, B, C). Every session's results,
including failures, are in [experiments/bench-log.md](experiments/bench-log.md); add a
new entry there each time you work at the bench.

| Milestone | State (2026-11-27) |
|---|---|
| M1 board alone | ✅ |
| M2-lite LED, buzzer | ✅ LED works · ⏸ buzzer seems broken, replacement to buy (add-on C) |
| M3-lite voltage channel | 🔄 circuit correct; reading only stable when the board is pressed down |
| M4 current channel | 🔄 fails: the current sensor's signal doesn't reach the board (check its power and wiring, see bench log E-005) |
| M5-lite full device software | 🔄 runs as expected (no screen, no server yet); current reading wrong until M4 passes |
| M6-lite device ↔ server, hybrid rehearsal, add-ons, final test | ⬜ |

Before testing again: re-seat the ESP32 on the breadboard (its power pins at the USB
end make contact only when pressed), and fix M4. The PC and the board must be on the
same phone hotspot for M6.

## Status at a glance

| Track | Where we are | Next |
|---|---|---|
| System | Real board on the breadboard: board, LED and full device software run; voltage channel wired; current channel being debugged; no screen or 12 V adapter yet, so we follow a reduced-kit guide (see "Continue the bench work"). Simulated version works end to end (a fake node's readings are checked, stored once, acknowledged, and shown on the dashboard with STALE/OFFLINE/NO DATA and a "not validated" label). The ESP32 software is now complete and builds: it measures volts, amps, watts and watt-hours, marks each reading valid/degraded/invalid, keeps unsent readings while offline, sends them over the encrypted link, and drives the screen, LED and buzzer; all of this passes its tests on the PC. The script that checks the bulb readings against the bulb's label is ready. History views work on a simulated week: energy per hour, day and week, and the busiest hour shown on the dashboard. Alerts work in simulation: a sustained excess turns on the red LED and buzzer and sends a remote alert; brief surges do not. Alerts reach a phone through ntfy in Spanish (checked on a real phone) | Fix the current channel (M4), re-seat the board, finish M5-lite, then connect the board to the server (M6-lite); buy the adapter, OLED and a new buzzer |
| Article | Full draft (9 pages), written as a report on the bench prototype, as the teacher asked. Results the prototype has not produced yet (the bulb readings, bulb alerts, real-node runs, the new-user timing and the dashboard screenshot) show the simulated value, or a dash where nothing was measured, in **blue** with a footnote saying they are preliminary. `make -C article final` refuses to build while any blue value remains. Compiles cleanly | Run the bench tests next week, record them, run `make tables` and replace the blue values; team review; pick a venue |

*Last updated: 2026-11-29*

## Roadmap

### System

| Step | What it means | Status |
|---|---|---|
| Design | Requirements, architecture, research, data formats | ✅ Oct 14 (hardware adapted Nov 18) |
| Task list | Turn the design into an ordered to-do list (106 tasks, hardware and software tracks in parallel) | ✅ Nov 18 (test tasks added Nov 25) |
| Setup and foundations | Repo tools and checks, data-format tests, server stack, fake node, firmware basics tested on the PC, board test apps (Phases 1–2) | ✅ Nov 25 (board test apps still to run on the board) |
| Simulated version | Server, database and dashboard working with fake data | ✅ Nov 25 (1-hour simulated run passed) |
| Device software | Measuring and calculating on the ESP32 | ✅ Nov 25 on the PC (tests and build pass; still to try on the board) |
| History views | Hourly, daily and weekly energy, busiest hour, daily data export (Phase 4) | 🔄 Nov 25: views, export, seven-day test data and the 10-minute outage test done; a timed check with a first-time user (sheet ready) and the outage run on the real board still to do |
| Bench integration | Board, LED, voltage and current channels, full device software on the breadboard (M1–M5, reduced kit) | 🔄 Nov 27: M1 done, LED done, M3–M5 in progress; screen, adapter and buzzer missing |
| Loop check and calibration | Team checks the 12 V bulb loop (adapter unplugged); nominal calibration and plausibility check against the bulb's label (no reference meter) | ⬜ |
| Full system tests | Real device end to end, network-outage recovery, security | ⬜ |
| Alerts | Local LED/buzzer and remote notifications | ✅ Nov 25 in simulation (60-episode run passed); ntfy phone alerts checked on a real phone (3.9 s); the bulb run on the real board (T087, bench sheet and scoring script ready) still to do |
| Final acceptance | Check all success criteria | ⬜ |

### Article

| Step | Status |
|---|---|
| Setup and requirements | ✅ Oct 28 |
| Introduction (with literature review) | ✅ draft Oct 28 |
| Methodology | ✅ draft Nov 11; revised Nov 18 after review; compiles (Nov 29) |
| Page budget and trimming | ✅ Nov 18 (7 → 5 pages; components table and signal-flow list added) |
| Figures 1–3 (component and deployment diagram, full circuit, flowchart) | ✅ Nov 25 (Fig. 1 redrawn; circuit values to check at the bench; add a prototype photo once built) |
| Results and Discussion | ✅ draft Nov 29 from simulated runs (bulb tests on the real board pending) |
| Conclusions and abstract | ✅ draft Nov 29 |
| Review and submission | ⬜ |

## Open decisions

| # | Question | Blocks |
|---|---|---|
| 0 | ~~Qualified person~~ Not needed for the 12 V demo (2026-11-18). Only needed if we ever test a 220 V appliance (future work) | — |
| 1 | ~~Reference meter~~ Resolved 2026-11-18: none; readings are shown as "not validated" (constitution 2.0.0). A True RMS meter lent by the electrician could be added later | — |
| 2 | ~~How many repetitions per test~~ Rule set 2026-11-18, now also in the plan (2026-11-25): 3 pilot runs of the bulb test, then a formula fixes the final number (max 10); 3 runs for the 1-hour and outage tests | — |
| 7 | ~~Seven-day dataset~~ Resolved 2026-11-18: the simulator produces it (test E5) | — |
| 9 | Tolerances of the resistors and the 12 V adapter we buy (needed for the uncertainty estimate) | Methodology text |
| 3 | Parts list and total cost | Comparison table in Results |
| 4 | Which conference or journal (page limit, deadline) | Final format |
| 5 | Faculty name and contact emails for the author block | Submission |
| 6 | ~~Which service sends remote alerts~~ Decided 2026-11-25: ntfy on the free ntfy.sh service. Its free tier cannot lock a topic, so the secret topic name (chosen by the team) is the only protection; the team accepted that for the lab (messages hold no private data). Adapter done; checked on a real phone (3.9 s) | — |
| 10 | Screen model: SSD1306 or SH1106 (the second needs a one-line setting change); check the module when the board is wired | Screen on the board |
| 12 | ~~Overload above the calibrated range (over 2.0 A) never sounds the buzzer~~ Decided 2026-11-25: a reading that is only "too high for the range" counts as above the limit (never toward clearing); spec, firmware and server updated (T107) | — |
| 13 | Buy the 12 V AC adapter, the OLED and a replacement buzzer (the first buzzer stayed silent; to retest once the board is re-seated) | Calibration and bulb tests (adapter); screen (OLED); buzzer results |
| 11 | Circuit name is fixed in the device software as `lab-load-001`; fine for one bulb loop, needs a setup field if we ever monitor more than one circuit | Nothing for the demo |

## Key decisions made

- Wi-Fi, not LoRa. No automatic power cut-off (safety).
- Educational prototype built from our own kit: ESP32-S3, ACS712 current sensor (20 A version), OLED, RGB LED, buzzer. All low-voltage wiring on a breadboard (no soldering). No reference multimeter: the dashboard labels every reading "not validated" and the article makes no accuracy claim.
- Demo on a 12 V AC loop (plan B): a certified, thermally protected 220 V → 12 V AC adapter (2 A) powers one 12 V 20 W halogen bulb through the ACS712. Only the adapter plugs into the wall, so no RCD, test box, fuse or electrician is needed. Purchases: the adapter, a barrel jack with screw terminals, resistors, capacitors, a transistor, the bulb, and a terminal strip only if we have no alligator leads. A 220 V appliance test is future work and would bring back the RCD, test box and electrician.
- The specs win over the article proposal; differences are listed in [article/README.md](article/README.md#decisions).
- Article in Spanish, IEEE conference format, decimal comma.
- No power-factor claims; anomaly detection and forecasting are future work.

## Recent updates

| Date | Update |
|---|---|
| 2026-11-29 | Article rewritten as a report on the bench prototype (teacher's requirement). Results still taken from the simulator, or not yet measured, are printed in blue with a "preliminary" footnote, and `make -C article final` refuses the paper until they are replaced. `make tables` now uses the bench run records automatically once they exist and then drops the blue marking. The simulator's alert episodes and the seven-day data set stay described as synthetic, since the test plan defines them that way (AD-21) |
| 2026-11-29 | Dashboard figure in the article (Fig. 5) retaken with the fixed panels: node state, current values, power, voltage and current, and the alert history. The alert panel's "Attempts" column is now "Failed attempts": the server counts failed tries, so a delivery that works the first time shows 0, which looked like a bug but is correct |
| 2026-11-29 | Article: the red pending notes were replaced by plain statements that the hardware tests and the timed user check were not done (decision AD-20). Dashboard: the alert history panel now lists alerts in any time range (it showed "NO ALERTS" when the range held no delivery record), and the node panel shows one readable row (state, last valid reading and its age, calibration, clock, firmware) instead of raw query columns; a test covers the alert case. The raw test data (7.5 MB) is now in the repository; a local folder path was removed from its logs first, and the run records keep both the old and new file checksums |
| 2026-11-29 | Article Results, Conclusions and abstract drafted. No prototype was available for the tests, so we reran the simulated tests on the real server and kept a record of each run: three 1-hour runs (all 2,160 readings stored once, shown on the dashboard well within 10 s), three 10-minute outages (all 360 held readings delivered, no duplicates, queue emptied in under 1 s), 60 alert episodes (all correct) and the seven-day history (busiest hour found). Tables are generated from those records by `make tables`. Every number is labelled simulated and not validated; the bulb plausibility test, the bulb alert test and the real-node runs stay as red pending items. Fixed: the certificate script now works with OpenSSL 4 (the server refused its certificates before). Decision in article/README.md (AD-18). Later the same day: dashboard screenshot added as Fig. 5 (simulated node; paper now 9 pages), and a second round of simulations handed to Codex (alerts with the bulb's 15 W / 10 s settings, imitation Wi-Fi delay and loss, a node restart during an outage, and a check of the device's calculations on test signals; AD-19). Two dashboard bugs found while taking the screenshot, not fixed yet: the alert history panel shows "NO ALERTS" although the server recorded the alerts, and the node state panel shows raw query columns instead of a status card. Second simulation round finished and checked: alerts with the bulb's settings all correct (remote alert within 0.54 s); with imitation Wi-Fi delay and 1 % loss still no readings lost or duplicated (dashboard within about 1.1 s, outage backlog cleared in about 11 s); a restart during an outage loses the queued readings, and the server marks the gap as designed; the device's calculations match an independent reference on test signals. Section III, abstract and conclusions updated |
| 2026-11-27 | Bench work started on the real board. M1: board, USB and Wi-Fi on the phone hotspot pass. LED works after fixing its placement; the buzzer stays silent and is set aside until a new one arrives. Voltage channel wired; it reads the expected rest value only while the board is pressed down, so the board must be re-seated. Current sensor wired but its signal doesn't reach the board yet. The full device software runs on the board without screen or server, as planned. New guides: full bench roadmap (M1–M9), a reduced-kit version for working without the OLED and adapter (with steps to add them later), a guided end-to-end walkthrough, and the bench log with every session's results. Blue LED pin moved to GPIO15 (spec, firmware, build guide and article figure updated). Dashboard and node-setup fixes found while testing |
| 2026-11-25 | Alerts follow-up (T107–T110): an overload beyond the sensor's range now counts as above the limit and keeps the alarm on (spec, device and server changed, tested on the PC). For the real-board alert test (T087) there is now a Spanish bench sheet (5 bulb-on, 5 bulb-off, 1 with the server stopped) and a script that scores the run and saves the evidence with one command (`make alerts-run`). Remote alerts can now go to phones through ntfy, with Spanish title and text; tested end to end with a fake ntfy server (alert reached it within 10 s). The free ntfy service cannot lock a topic, so the secret topic name protects it (accepted, see decision 6). Real-phone check (T110): a simulated alert reached the phone in Spanish 3.9 s after the device event (target 10 s). The first try failed only because the server was still running an old build; rebuilt and passed |
| 2026-11-25 | Three decisions after the alerts phase: remote alerts will go through ntfy (Telegram as fallback); an overload beyond the sensor's calibrated range will also sound the local alarm (spec change to come); the alert test on the real board (T087) runs in the same bench session as the loop check and calibration, with the 15 W example limit |
| 2026-11-25 | Alerts, Phase 5 (11 tasks; notification sender, `energyctl` commands and dashboard panel 7 by Codex, reviewed): the ESP32 checks the power every second; only a value above the limit for the whole confirmation time (default 10 s) turns on the red LED and buzzer, and they stay on until the power has been back under 95 % of the limit for the clearing time. Bad readings never count as zero and never switch the alert off; they raise a separate "measurement quality" alert. The limit is set with `energyctl` (at most 25 W), stored on the device, and an older setting can never replace a newer one. The server turns device events into alerts (open → acknowledged → resolved, every step recorded), checks them against the stored limit and the recent readings, and sends each new alert once to a web address, retrying if it fails. Simulated run of 60 episodes: all 20 sustained excesses alerted and cleared, none of the 20 brief surges or 20 below-limit runs did; local warning within 0.5 s, remote alert within 3.5 s (targets 2 s and 10 s); with the server stopped the local warning still worked and the alert arrived once the server was back. Still open: which notification service to use (decision 6), and the bulb run on the real board |
| 2026-11-25 | Consumption history, Phase 4 (8 tasks; queries, dashboard panel and the seven-day test data by Codex, reviewed and corrected): the dashboard now shows energy per hour, day and week, worked out from the differences of the watt-hour counter (never by adding up totals), in Lima time with weeks starting Monday, and the busiest hour of the period. A simulated week of the bulb loop (120,960 readings, one restart in the middle) gives a clear busiest hour: Thu 19 Nov 18:00, 23.9 Wh. Daily data can be exported to Parquet files with a record of how they were made. The ESP32 now resends queued readings oldest first, at least 2 per second (tested on the PC). Fixed: readings stamped before the device first gets the time would have blocked the server in a retry loop; they are now refused once. Also fixed: some dashboard sections (quality, pipeline health) were set up in a way Grafana does not display. 10-minute outage test on the server: all 120 readings kept during the outage were stored within 2 s of reconnecting (target: 99 % within 5 min), once each and in order; restarts of the server, a paused database, duplicates, conflicting IDs and a full queue were also handled |
| 2026-11-25 | Live monitoring, device part (Phase 3B, 17 tasks): the ESP32 software measures the 12 V loop every 5 s (power as the average of volts × amps, never volts × amps of the averages), labels each reading valid/degraded/invalid with the reason, keeps a running watt-hour total that survives restarts (after a crash the next reading is marked "uncertain", and the total can step back by up to one minute of energy), queues up to 256 readings while offline, and shows values, quality and connection on the screen with "NO VALIDADO". New serial commands for the bench calibration steps (zero offset, polarity, freeze). New script checks a bulb run against its label (10–16 V, power within ±20 %, bulb-off current near zero) and keeps file hashes. Everything is tested on the PC; nothing has run on the board yet |
| 2026-11-25 | Live monitoring, server part (Phase 3A, 15 tasks; dashboard queries and the two guides by Codex, reviewed): readings from the fake node are validated, stored exactly once, and acknowledged; a crash in the middle of saving is repeated safely on restart (tested with a real crash). Dashboard: live values only while the node is online and the reading is under 15 s old, otherwise STALE/OFFLINE/NO DATA, with a permanent "not validated" banner. New `energyctl` command registers nodes and calibrations and rejects alert limits above 25 W. Guides: 12 V wiring checklist (signed by two members) and nominal calibration procedure. Fixed along the way: fake-node reruns reused message IDs (now a fresh ID set per run). 1-hour simulated run (T042): all 720 readings stored once, all acknowledged, 100 % on the dashboard within 10 s (target 95 %) |
| 2026-11-25 | Building started (Phases 1–2, 32 tasks; Claude with Codex on the server setup). The server stack starts with one command and only opens the two planned ports; a fake node sends readings over an encrypted connection that rejects unknown or impersonating devices. Firmware basics (clock, Wi-Fi/credential setup, pin map) pass their tests on the PC, checked against reference values computed independently from test signals of the 12 V loop. Test apps for build-guide stages 1–4 are written and noted in the guide; they still need the board. Note: the board's first start permanently stores an encryption key in the chip (one time, harmless) |
| 2026-11-25 | Test plan: no CI service; firmware tests run on our PCs without the board (expected values from a Python reference calculation, firmware messages checked against the data formats), board tests later; 11 test tasks added (106 tasks), including the real-device latency and outage runs; the run counts decided for the article are now in the plan. Diagrams: plan's electrical diagram fixed for the 12 V loop, new physical deployment diagram, and article Fig. 1 redrawn as a component and deployment diagram. Git history squashed (32 → 16 commits) |
| 2026-11-23 | Spec Kit commands now work as native slash commands in Claude Code (`/speckit-implement`, etc.), alongside Codex. No specs or templates changed |
| 2026-11-18 | Article Methodology merged with plan B (12 V bulb loop) and revised after the reviewer's comments: clearer test units and repetitions, step-by-step alert and outage tests, honest wording on delivery guarantees, uncertainty without a reference meter, and a separate metrics section. Details in article/README.md (AD-16) |
| 2026-11-18 | Parts list checked: the build guide now lists every part with an exact quantity (23 rows: 100 kΩ ×1, 4.7 kΩ ×2, 10 kΩ ×3, 470 Ω ×3, 1 kΩ ×1, 10 µF ×1, 22 nF ×2, male-to-female jumpers, 18 AWG loop cable, wire stripper) and a short shopping summary; polarity notes for the capacitor, buzzer and RGB LED. Leftover 220 V details removed from the plan's pin table, research, data model, task T033 and the contract examples (now 12.6 V, 1.62 A, 20.4 W) |
| 2026-11-18 | Plan B: no electrician available, so the demo measures a 12 V halogen bulb fed by a thermally protected 12 V AC adapter. RCD, test box, household loads and the qualified review leave the MVP (kept for a future 220 V test). Tests are now E1 (bulb vs. its label, ±20 %), E2 alerts (bulb on/off, ~15 W limit), E3 latency, E4 recovery, E5 busiest hour with the simulator. Specs, tasks (+2: calibration registration, retention test), build guide, article (Fig. 4 redrawn, Tables I–II) updated |
| 2026-11-18 | Consistency check (`/speckit.analyze`): no critical issues; 3 high to fix before the first 220 V session (who builds the test box, a circular rule on "accepted" calibration, how the dashboard learns the "not validated" label). Build guide: new section 4 on building hardware, firmware and server in parallel, then integrating |
| 2026-11-18 | Task list created (`specs/.../tasks.md`, 93 tasks): setup, shared foundations, then live monitoring (the MVP), history, alerts. Breadboard tests and the server with fake data can run at the same time. Project guides go in `guides/` because `docs/` is not tracked |
| 2026-11-18 | No reference multimeter (we can't afford a True RMS one): constitution 2.0.0 now allows a demo build whose readings are labelled "not validated". Tests E1–E4 check readings against appliance labels (±15 %) instead of claiming accuracy; the test box is now just plug, ACS712 and socket. Article, specs and build guide updated |
| 2026-11-18 | Article: new test-setup figure (Fig. 4), step-by-step test session, and the load or action for each test in Table II. The enclosure is now a test box for the ACS712 only; the multimeter (not a clamp meter) reads current in series through its sockets |
| 2026-11-18 | Low-voltage circuit goes on a breadboard (no soldering); the AC adapter plugs into a female barrel jack with screw terminals instead of cutting its cable (jack drawn in Fig. 2 and listed in Table I) |
| 2026-11-18 | Minimal MVP: temperature sensor (DHT22), barrel socket, 12 V polarity bulb and dedicated test panel dropped; LEDs, buzzer and OLED kept. Protection is the 30 mA RCD from the home panel (or a portable one) plus the outlet's existing breaker, if the reviewer accepts it |
| 2026-11-18 | No lab available: protection (30 mA RCD + 10 A breaker) becomes a portable test panel to buy, assembled by an electrician; household test loads; 12 V bulb for the polarity check |
| 2026-11-18 | Build guide translated to Spanish. Reference multimeter will be bought (not borrowed) |
| 2026-11-18 | Article trimmed from 7 to 5 pages: shorter Introduction, components table, step-by-step signal flow through the circuit, implementation stages, one merged test table. Build guide for the team added (`hardware/build-guide.md`) |
| 2026-11-18 | Fig. 3 is now the complete circuit with every ESP32-S3 pin (OLED assumed 4-pin I²C); pin table added to the plan; transistor for the buzzer added to the parts list. Circuit schematic added to the article (Fig. 3). Parts list now has Spanish search terms for buying in Peru. We don't own a multimeter: borrow one from a lab |
| 2026-11-18 | Hardware adapted to the parts we own (ACS712, ESP32-S3, OLED). Specs, Methodology and Figures 1–2 updated. Relay bench idea dropped. ACS712 confirmed as the 20 A version |
| 2026-11-11 | Figures 1–3 drawn (TikZ); Fig. 1 redone as a layered diagram with a legend. Methodology draft merged (`METODOLOGIA` branch). README simplified |
| 2026-11-04 | Repo published on GitHub (private) |
| 2026-10-28 | Article set up; Introduction drafted with 15 verified references; authors added |
| 2026-10-14 | System design finished (specification, plan, research) |

Full history: `git log`.
