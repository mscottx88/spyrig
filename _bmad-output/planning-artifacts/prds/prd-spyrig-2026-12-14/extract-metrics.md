# Extract: metrics (sizes, tests, frame budget, cadences)

Measured on main at cf1c327, 2026-12-14, with `wc -l`, `grep -c 'def test_'` and `grep` of module constants. Measured timings are quoted from their sources.

## Code size

- `scripts/` Python total: 23,027 lines in 61 files (`scripts/*.py` 2 files + `scripts/spyrig/*.py` 58 modules + `spyrig_hook.py`). [wc -l]
- Launcher and hook: `scripts/dashboard.py` 35, `scripts/spyrig_hook.py` 119. [wc -l]
- Module size cap: 1,500 lines per module (`LIMIT = 1500` in `test_split.py`); no exceptions today (`OVER = {}`; windows.py's 1,800 allowance ended with its split). Largest module `render.py` 1,254 (84% of cap). [test_split.py:25-26, 186]
- Per module (lines), largest first: render.py 1254; motion.py 1068; panes.py 1050; windows.py 887; dash_compose.py 813; dash_process.py 724; dash_panes.py 690; dash_mouse.py 668; windows_groups.py 594; lists.py 593; play.py 589; menu.py 525; dash_info.py 515; workflows.py 506; dash_views.py 496; usage.py 493; readers.py 479; helptext.py 435; dash_keys.py 433; dash_settings.py 415; screen.py 413; dash_desk.py 408; dash_data.py 402; windows_drag.py 401; main.py 390; dash_motion.py 386; dash_workflows.py 386; export.py 379; procs.py 368; dash_frame.py 365; dash_drag.py 326; dash_attention.py 320; dash_grid.py 312; dash_help.py 307; attention.py 303; keyboard.py 296; dash_viewer.py 284; dash_sidebar.py 280; theme.py 278; dash_waits.py 275; system.py 275; dash_session.py 263; dash_gauges.py 259; dash_tree.py 244; dash_menus.py 211; prefs.py 167; windows_base.py 161; common.py 160; eta.py 158; dash_search.py 149; statusline.py 147; timeline.py 131; record.py 124; model.py 104; sessions.py 77; overview.py 75; facade.py 47; `__init__.py` 15. [wc -l]
- Docs: README.md 242 lines / 24,200 bytes; skills/dashboard/SKILL.md 205 lines / 93,290 bytes (the skill Claude loads); hooks/hooks.json 19 lines (14 events). [wc -l; wc -c]
- Demo: demo/stage.py 1,126; demo/frames.py 390; demo/film.py 231 lines; `demo/av/script.json` narration beats. [wc -l]

## Tests

- 81 Python files in `scripts/tests/`, 75 of them `test_*.py`; 29,556 lines of test code (more than the app's 23,027). [ls; wc -l]
- `def test_` count: 1,435. Last full-suite gate reported 1,471 tests OK (T8 gate, 2026-12-14; unittest counts more than `def test_` lines, e.g. inherited cases). [grep; spyrig-run-state.md:53]
- Real-terminal (pty) checks: 123 `@check` functions in `test_interactions.py`; the T8 gate ran 692/692 (checks × looks). [grep; spyrig-run-state.md:53]
- Journeys: `test_end_to_end.py` (random play + journeys); golden frame compare: 84 cases differ vs base at T8 as intended; phase 3 golden 385/385. [spyrig-run-state.md:53, 184]
- Full suite wall time 5-7 min (`python3 -m unittest discover -s scripts/tests`); runs one at a time, `nice -n 10`, load < 8 (bench < 1.5). [AGENTS.md:24; spyrig-run-state.md:16]
- Window contract proof (outside repo, `~/spyrig-work/window-proof/contract_proof.py`): 271 pass / 36 fail on cf1c327 (269/38/29 skipped on 74955a9); owner's three rules R1-R3: R2 4/4, R3 2/2, R1 fails on part-window click and D2. [spyrig-run-state.md:52; contract.md:77]
- Known environment failure: `test_signals HooksJson test_every_event_exists_in_the_installed_claude_code`. Known load flakes: 4 journeys, 1 pty check (pass alone). [phase4/design.md:343; spyrig-run-state.md:40]
- Bench tool `scripts/tests/bench.py` (not a test, nothing asserts): cases frame.busy.WxH, frame.tree.160x45, frame.docked.160x45, refresh.stage.WxH, cold.transcript.NMB, real.* (--session); prints median ms, min ms, runs, peak RSS for cold cases. [bench.py:1-19]
- CI: manual-only; the local run is the only gate. [AGENTS.md:30]

## Frame budget and animation cadence (`spyrig/motion.py` unless noted)

- `FRAME_BUDGET = 0.040` s ("a safety net, not a target") over `BUDGET_WINDOW = 2.0` s median; over budget: halve fps, then Motion reduced for the run; footer note `NOTE_SECONDS = 15.0`. [motion.py:105-107; SKILL.md:126]
- `FPS_CHOICES = (10, 20, 30, 60, 120)`, `FPS_DEFAULT = 20` ("above 30 costs CPU"). INCONSISTENCY: README says uncapped "adds 60 and 120 fps" while motion.py, SKILL.md and the settings list all five choices regardless of limits. `SAVER_FPS = 15`. `SPIN_RATE = 10.0` frames/s. [motion.py:30-41; README.md:39]
- Other motion timings: `SNOOZE_STEP = 1.5` s; `PULSE_PERIOD = 2.0` s (1 luminance change/s, WCAG 2.3.1 < 3); `CELEBRATE_SECONDS = 1.0`; `SHIMMER_PERIOD = 1.4`, `SHIMMER_HOLD = 10.0`; `COMET_HOLD = 15.0`; `OUTPUT_HOLD = 2.0`; `GRADIENT_LAP = 12.0`; `NON_TEXT_CONTRAST = 3.0`; `COMET_HEAVY = 4`; `SAVER_LAP = 9.0`; `SAVER_STARS = (1.8, 4.5)`; comet laps 10/6/4 s slow/medium/fast, down to 5/2.5/1.5 s with output. [motion.py:41-107, 340, 657-658; SKILL.md:107]
- Cache bounds: `PAINTED_MAX = 4096`, `ROWS_MAX = 256` (painted-row caches). [motion.py:483-485]
- Measured frame costs: pty on main anim frame median 4.8 ms (render 1.6, diff 2.9, write 0.1); owner's real run anim median 4.2 ms, net never fired (2026-12-14). Sidebar-on frame 3.18 ms vs 1.50 off (2026-12-09, since fixed by da408e0). T2: drilled 1.87 ms vs boxes 2.65 ms. "a few ms" normally. [spyrig-run-state.md:20, 47-48, 184; SKILL.md:126]
- Measured CPU: idle with Comet focus ~10% of one core at 20 fps vs 1.3% Motion reduced; gradients static 0.07% vs 0.06% off (6.8% vs 6.1% with comet at 20 fps). [SKILL.md:107, 112]
- Keysets plan target (not built): key translation well under 10 µs per key. [keysets-plan.md:964-965]

## Refresh and input cadence

- Refresh interval default 5 s (`PREF_DEFAULTS["interval"] = 5.0`); choices `INTERVALS = [1, 2, 5, 10, 30]`; uncapped adds 0.25 and 0.5 s. [prefs.py:13-14, 24]
- `/proc` walk shared per refresh: `PROC_TTL = 0.15` s. Hidden (other) sessions full read every `HIDDEN_EVERY = 15.0` s when nothing changed. GitHub Actions footer every 60 s. [procs.py:11; dash_session.py:139; main.py:25]
- `QUIET = 120` s → inactive; `ERROR_WINDOW = 15*60` s; `RECOVERED_AFTER = 60.0` s; `MOTION_SECONDS = 5.0` (pulse then steady); `TOAST_SECONDS = 15.0` (finish alert); `BLINK = 0.5` s. [procs.py:75; usage.py:99; prefs.py:42-44; common.py:122]
- Input: `ESC_WAIT = 0.05` s; `DOUBLE_CLICK = 0.4` s; `FOCUS_CLICK_SECONDS = 0.4`; `WHEEL_GRANTS_SECONDS = 3.0`; `WHEEL_LINES = 3`; `PASTE_MAX = 4096` chars; `PASTE_STALE = 1.0` s; `FLASH_SECS = 3.0`; lost-release reset `RESETS, RESET_EVERY = 3, 1.0`, `RESET_GAP = 0.15` s. [keyboard.py:20, 83-84, 196-198; prefs.py:76-80; dash_keys.py:115; screen.py:278]

## Data read and memory caps (capped mode; uncapped lifts them)

- Box keeps last 300 lines/steps; `e` viewer `VIEW_KEEP = 20_000`; info lists 40 tasks; ended session read from its last 4 MB; token totals `CHUNK = 32 MB` per poll; `READ_BLOCK = 8 MB` transcript read unit. [readers.py:61, 421-427; dash_info.py:46; dash_session.py:179; usage.py:280; common.py:89]
- Workflow end record / output not parsed over `OUTPUT_CAP = 8 MB`; `SCRIPT_HEAD = 16 KB`; finished workflow agent `WF_TAIL = 1 MB`; overview title search `TITLE_TAIL = 1 MB`; history question tail `TAIL = 8 MB`. [workflows.py:47-48; dash_workflows.py:21; overview.py:12; timeline.py:15]
- ETA history: `KEEP = 5` runs per command, `MAX_KEYS = 200` commands; no ETA before 5%; history preferred from 10%; rate needs 20 s and 3 items; complete at 95%; reuse only within 0.5x-2x item counts. [eta.py:13-20]
- Hook events file trimmed to ~512 KB once past 1 MB; hook stdin cap 8 MB; message 200 chars. [spyrig_hook.py:24-27]

## Layout size thresholds

- Process tree: 1/4 of session window, ≥24 columns, hidden below 47 columns; stand-in needs 24 columns. [dash_sidebar.py:19; tree-drill/design.md:410-413]
- Grid columns `min(3, width // 70)` (3 columns need ≥210 cells; may have changed since 2026-12-01). [demo-video-plan.md:129]
- Settings panel width ≥74 (≤ screen); descriptions ≤2 lines (`SETTINGS_DESC_LINES = 2`). [dash_settings.py:291-296; helptext.py:235]
- Listing keeps 3 list lines under its header (`LIST_KEEP = 3`). [dash_grid.py:188]
- Verification sizes: 160x45, 78x24, 46 columns; themes phosphor, mono, terminal. [contract.md:50, 95]
- System indicator thresholds: warn ≥85% CPU/mem/disk, fail ≥95% mem/disk; WSL C: probe must answer <50 ms. ctx gauge warn ≥70%, fail >90%. [SKILL.md:92; main.py:46-47]
