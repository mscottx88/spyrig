# Extract: product surface (README, AGENTS, SKILL, --help, helptext, plugin, hooks)

Sources: `README.md`, `AGENTS.md`, `skills/dashboard/SKILL.md`, `scripts/spyrig/main.py` (module docstring = `--help`, lines 6-153; flags lines 233-284), `scripts/spyrig/helptext.py`, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `hooks/hooks.json`, `scripts/spyrig_hook.py`, `bin/spyrig` (header). Extracted 2026-12-14. Home paths written as `~`. SKILL.md is cited by physical line (its paragraphs are single long lines).

## Product identity and positioning

- Product: "A live terminal dashboard for Claude Code sessions"; run `spyrig` in a terminal next to Claude Code; refreshes every few seconds; shows everything the session has running. [README.md:3-4]
- Plugin manifest description: "Live terminal dashboard of a Claude Code session's agents, background commands, monitors and token use, with attention signals." Version `0.1.0`; keywords dashboard, terminal, subagents, monitoring. [.claude-plugin/plugin.json]
- The repo is both marketplace and plugin (`source: "./"`). [.claude-plugin/marketplace.json; README.md:239]
- The version lives in `.claude-plugin/plugin.json` only; bump it to ship an update. [README.md:241-242]
- Read-only stance: "It only reads local files (Claude Code's transcripts and task output under `~/.claude`), plus `gh` when you ask for the GitHub Actions footer." [README.md:46-47]; writes only saved settings, ETA history and requested recordings, never with `--fresh` or `--once`. [main.py docstring:105-107]
- The chat cannot redraw in place, so the view runs in a terminal beside the chat; Claude cannot open a terminal for the user. [SKILL.md:8]
- CONFLICT with PUBLIC audience: README says "> Internal use only. This repository is private and has no open-source licence." and install depends on a private repo and the user's git credentials. [README.md:49, 73-80]
- Brand-specific content in shipped surface: a brand theme and internal test-lock default names (both removed 2026-12-14). [SKILL.md:22; README.md:202-206]

## Requirements / platform constraints

- Claude Code (terminal or VS Code extension). [README.md:53]
- Linux or WSL only: reads `/proc` for processes, CPU and memory; macOS and Windows outside WSL unsupported. [README.md:54-55; SKILL.md:10]
- Python 3.10+ as `python3` (or `SPYRIG_PYTHON`); `rich` 13+; checks for rich and prints install options; "It never installs anything by itself." Options: apt `python3-rich` (Ubuntu 24.04+), `pip install --user`, or uv via `SPYRIG_UV=1`. [README.md:60-66; bin/spyrig header]
- Claude Code data locations honored: `$CLAUDE_CONFIG_DIR` (else `~/.claude`), live sessions under `/tmp/claude-<uid>`, `$CLAUDE_CODE_TMPDIR/claude-<uid>`, `$TMPDIR/claude-<uid>`. [README.md:56-59; main.py docstring:152-153]
- Nothing to install or build; runs from source; `scripts/spyrig/` is never a pip package (no pyproject/setup). [AGENTS.md:3]

## Install / update / uninstall

- Install via `/plugin marketplace add <repo>/spyrig` then `/plugin install spyrig@spyrig`; start a new Claude Code session so hooks load. [README.md:70-80]
- `spyrig --install-launcher [DIR] [--force]` writes `~/.local/bin/spyrig` shim that looks up the installed plugin every run (updates need no reinstall); refuses to overwrite a `spyrig` it did not write unless `--force`; warns if `~/.local/bin` not on PATH. [README.md:82-95; bin/spyrig:37-50]
- Skill instructs Claude never to pass `--force` on its own: "tell the user rather than passing `--force` on your own." [SKILL.md:18]
- Plugin `bin/` is only on Claude's Bash tool PATH, not the user's terminal PATH. [README.md:82-83; SKILL.md:18]
- Hand-registered hooks must be removed or every event is recorded twice. [README.md:97-100; SKILL.md:145]
- Update: `/plugin marketplace update spyrig`, `/plugin update spyrig@spyrig`, restart Claude Code; launcher follows automatically. [README.md:215-219]
- Uninstall: plugin uninstall + marketplace remove; manually `rm ~/.local/bin/spyrig`, `rm -rf ~/.claude/agent-dashboard`, remove `statusLine`. [README.md:221-229]

## What the plugin installs

- Hooks (14 events): Notification, Stop, SubagentStop, UserPromptSubmit, PermissionRequest, PermissionDenied, StopFailure, SubagentStart, SessionStart, SessionEnd, PreCompact, PostCompact, Elicitation, ElicitationResult; each runs `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/spyrig_hook.py"`, timeout 5 s, `async: true` except SessionEnd (synchronous because the process is exiting). [hooks/hooks.json; SKILL.md:145]
- DOC GAP: README lists hooks only "for Notification, Stop, SubagentStop and UserPromptSubmit" (4 of 14). [README.md:178]
- A skill `dashboard` (`/spyrig:dashboard`): Claude tells the user what to run or pastes a text snapshot into chat. [README.md:173-174, 184]
- `bin/spyrig` on Claude's Bash PATH while the plugin is enabled. [README.md:185]
- Plugin cannot set the status line; usage windows need an opt-in `statusLine` entry that replaces any existing status line. [README.md:191-201; SKILL.md:86]

## What the hook records (privacy contract)

- One compact JSON line per event to `~/.claude/agent-dashboard/events/<session_id>.jsonl` (`$SPYRIG_EVENTS` overrides). [spyrig_hook.py:4-8]
- Fields kept: `ts` (UTC ISO ms), `event`, `session_id`, `transcript_path`; when present `notification_type`, `message` (cut to 200 chars), `agent_id`, `agent_transcript_path`, `agent_type`, `stop_hook_active`; plus token-only `tool_name`, `tool_use_id`, `mcp_server_name`, `elicitation_id`, `error`, `trigger`, `source`, `reason` (SessionEnd only). [spyrig_hook.py:9-14, 28-36]
- Free-text values dropped (regex token checks); a PermissionDenied reason "is the classifier's prose: never kept". [spyrig_hook.py:29-36]
- "Tool inputs and outputs, prompts, summaries and last messages are never copied." (SKILL adds MCP schemas.) [spyrig_hook.py:13-14; SKILL.md:143]
- Reliability bar: "It never blocks or fails Claude Code: every error is swallowed, it prints nothing, it always exits 0, and it uses the standard library only." [spyrig_hook.py:16-17]
- File size bound: trimmed to newest ~512 KB of whole lines once past 1 MB; stdin capped at 8 MB; file mode 0600; one `O_APPEND` write per line so concurrent hooks keep lines whole. [spyrig_hook.py:17, 24-27, 73-101]
- Session ids must match `[A-Za-z0-9_-]{1,128}` or the event is dropped. [spyrig_hook.py:29, 50]
- Renaming the hook's `ts` or `event` keys "silently turns off the attention signals." [AGENTS.md:15]
- Without hooks the dashboard still works and shows only unanswered questions; help and settings say "hooks not installed". [README.md:182-183; SKILL.md:143]

## Capabilities: what the user sees

- Main session and each subagent as boxes: latest steps, state (running, quiet, waiting, done, failed), model and effort, estimated cost at API list prices, recent errors, context gauge reading like Claude Code's "N% until auto-compact" with a "compacts in ~N replies" estimate. [README.md:6-8]
- Background commands and monitors Claude started: last output lines, Playwright progress bar, live CPU and memory, alive or not. [README.md:9-10; main.py docstring:16-18]
- Workflow runs (Workflow tool) as boxes: name, summary, phases with agents done of started (`Verify 2/3`), agents bar, running count, tokens, result; states running/done/failed/stopped (`⊘`); each agent a box under it. [README.md:11-14; SKILL.md:205]
- Attention signals: unanswered question or permission prompt pulses or blinks and rings the bell once; "your turn" and "subagent report unread" marks. [README.md:15-16]
- Windowed screen: one frame (title bar, menu bar, workspace, window list, keys row, status bar); session fills it as one window with panes; resize, move, dock, undock, collapse, maximize, close by mouse, Ctrl+arrows and `W`; dialogs dock; layout saved. [README.md:17-20; main.py docstring:35-42]
- Header: session totals and machine indicators (CPU, load, memory, disk, Windows C: under WSL) as numbers, percents or bars. [README.md:21-22; SKILL.md:92]
- Motion (full/reduced/off): spinners (styles), snooze faces, comet trace, gradient borders, finish sweep, shimmer, pulse on waits, gradient gauges, Matrix-style screensaver; "It costs nothing when nothing moves, pauses while the terminal is unfocused, and Motion off keeps the plain refresh cadence." [README.md:23-30]
- Recording: `R` toggles, `● REC` in header, saved `~/.claude/agent-dashboard/recordings/<time>.cast.gz`; `--record FILE`; `--play [FILE]` plays back (space, ←→ 5 s, +/- speed 0.25x-8x, q). Recording holds keys, pasted text and mouse: "look before sharing one". [README.md:31-36; SKILL.md:118-120]
- Process tree as left sidebar window (`v`), zoom (Enter) shows one process in its own window beside the tree or maximized; 14 color themes (`t`), 3 icon sets, settings screen (`o`) saved. [README.md:42-45]
- Session discovery: `spyrig` opens this folder's live session (several live: opens on the session list); `--list`, `spyrig 2`, `spyrig <id prefix>`. [README.md:106-112]
- Session list `s` over a live preview (↑↓ previews each, Enter/1-9 keeps, Esc back, `/`, `d` dead ones); `]`/`[` switch, `` ` `` jumps back. [README.md:138; helptext.py:47-50]
- Overview `m`: every live session on the machine, one row each (project, title, state, waits, agents, commands, ctx %, cost, last activity); read by read-only copies that never ring or save. [SKILL.md:168]
- History `H`: session events newest first (agents, commands, workflow runs, questions, permission prompts, compactions, errors), memory only. [SKILL.md:169]
- Waiting list `w`, `!` next wait (cross-session), `a` acknowledge. [helptext.py:122-124; SKILL.md:96-97]
- Finish alerts: header line for 15 s plus bell (all / failures only / off); a command counts as a gate when it has a progress bar or its title names a gate/test run. [SKILL.md:98]
- Info panel `i`: background tasks, workflow runs, monitors with details pane and output; optional stories and test-lock sections; `y` copy command/output, `Y` output path; searchable including output. [README.md:137; SKILL.md:84]
- `e` viewer: whole transcript or log, rendered as steps (never raw JSON), follows new lines, keeps last 20,000; `E` opens in VS Code via `code -g`, "the only place the dashboard opens an editor". [SKILL.md:49]
- `y` copies main session's resume command (`claude --resume <id>`, with `cd <folder> &&`) or a box's path via OSC 52 (plus `clip.exe` in WSL). [SKILL.md:49]
- `/` filter on boxes and tree; `/` search on every list/screen with letter-by-letter match marking; `/` find in text panes with `match N of M`, `]`/`[`. [SKILL.md:170-171]
- ETA on progress bars from last completed run of the same command (5 runs kept in `eta-history.json`) or observed rate. [SKILL.md:172; main.py docstring:68]
- Markdown rendered in steps (bold, code, italic, links; details also headings, bullets, fenced blocks); tool calls and logs verbatim. [SKILL.md:51]
- Errors stand out: API errors, retries, tool errors drawn in failure color with failed mark. [SKILL.md:45]
- Snapshot in chat: `spyrig <session> --once --no-color --icons symbols --width 160 --height 40`. [SKILL.md:176]
- Accessibility/automation outputs: `--plain` (linear text per refresh, for screen readers), `--announce` (one line per change), `--json` (NDJSON, schema version 1, keys always present, `null` when unknown; meaning change bumps `schema_version`). [README.md:121-123; SKILL.md:178-191]
- Optional integrations: status-line usage windows (`5h 23% ↻2h14m · 7d 41% ↻3d`, Pro/Max/Ultra, terminal UI only, not VS Code extension), test-lock queue, BMAD story keys (agent-hours, Fibonacci points), GitHub Actions footer (`--gh`, every 60 s). [README.md:187-210]

## Badges and gauges (behavior rules)

- ctx = 100 − Claude Code's "N% until auto-compact"; tokens = last reply input + cache write + cache read; 100% mark = auto-compact window − min(model max output, 20k) − 13k, "computed as Claude Code 2.1.332 does (read from its installed binary)". Warn ≥70%, fail >90%. [SKILL.md:28; main.py docstring:46-49]
- Window source precedence: user setting / `--context-window` → status line (main session) → `MODEL_WINDOWS` table → estimate (200k, or 1M once a reply passed 200k). Auto-compact window from settings precedence. Status line's own `used_percentage` deliberately not used. [SKILL.md:30-33]
- Maintenance obligation: "Update `MODEL_WINDOWS` when Claude Code adds a model"; price table `PRICES` in `spyrig/usage.py` from the `claude-api` skill. [SKILL.md:33; SKILL.md:78]
- Cost `≈$`: API list prices incl. cache writes 1.25×/2×, fast mode 2×; "A subscription is not billed per token, so it is only an indicator." [SKILL.md:78]
- Errors badge `✗N`: API errors, retries, tool errors in last 15 min; "recovered" (dim) a minute after a normal reply. [SKILL.md:79]
- Same-file `⇆`: two live agents edited one path. Compaction ETA from last 12 replies' growth. Cache countdown 5 min / 1 h then `cache cold`. [SKILL.md:80-82]
- Token totals counted incrementally (only appended bytes read each refresh). [SKILL.md:26]
- Badges shrink in order when space is short: gauge first, then badges, then only warnings. [SKILL.md:75]

## States (glossary-grade)

- running `●`/🏃 (time since last output; a live quiet command reads `running · quiet 13m`, never inactive); monitor watching `◷`/👀; inactive `○`/💤 (agent mid-turn quiet ≥2 min); waiting `◌`/⏳ (agent's turn ended while its own background work lives); reported/done `✓`/✅; failed `✗`/❌; dead `💀` (gone without finishing); stopped `⊘` (workflow run); queued on test lock 🔒; holds test lock `■`/🧪; question `?`/❓; permission `!`; your turn `◇`; unread report `◈`. [SKILL.md:201; helptext.py legend():130-150]
- active = output in the last 2 minutes; inactive = quiet 2 minutes or more. [helptext.py:131-133]
- Liveness rules: command alive while a process holds its output (or `.log`) open; monitor alive while a process runs its command or until expiry; finished items hide after "hide finished after" but never while something of their own lives. [SKILL.md:203]
- Grid: background command with no log is a line in its agent's box; finished agents fold into one box ("finished agents"); every row full (5 boxes in 3 columns = 2 then 3); overflow pages. [SKILL.md:201; main.py docstring:27-29]

## Settings (SETTINGS, sections in screen order)

- Display: Theme, Process tree, Sort (started / activity), Icons, Refresh every, Dead sessions, Wrap details. [helptext.py:220-221]
- Boxes: Hide finished (one row for two prefs, at once / N min / never; owner 2026-12-01 "Hide finished and Hide finished after can be combined."), Token gauge, Context window, Model badge, Cost estimate, Error counts, Same-file warning, Compaction ETA, Cache countdown. [helptext.py:168-170, 222-223]
- Header: Usage window, Test lock line, System indicators, System style. Attention: Attention signals (all / questions only / off), Bell, Finish alerts. [helptext.py:224-225]
- Motion: Motion, Spinners, Spinner style, Snooze, Comet (one row: off | focus | output; owner 2026-12-01 "Can comet features in settings be combined? off | focus | output"), Comet speed, Gradient borders, Celebrations, Shimmer, Pulse, Animate unfocused, Screensaver. Performance: Frame rate, Resource limits. Mouse: Mouse, Mouse needs focus. [helptext.py:196-199, 226-229]
- Sections + `/` search came from owner 2026-12-01: "Group settings?". [helptext.py:217]
- Settings descriptions held to 2 lines (a test holds every row to it). [helptext.py:235]
- Persistence: `~/.claude/agent-dashboard/prefs.json` (`SPYRIG_PREFS`); `--theme/--view/--interval/--gauge` win for that run and are saved by keys; `--no-bell/--stale/--context-window/--icons/--motion/--no-mouse` are "this run only"; `--fresh` ignores and leaves saved settings; `--once` never writes. [SKILL.md:37; helptext.py:186]
- Each change applies at once and previews behind the panel. [SKILL.md:35]

## Keys and navigation model (behavior rules)

- Global keys: F10/Alt+letter menus (File, View, Process, Tools, Window, Help; "every command, with its key"), arrows/hjkl, Tab/Shift+Tab cycle as drawn, Enter zoom, `v` tree, `n`/`p` page, `f` hide finished, `i` info, `s` sessions, `o`/`,` settings, Ctrl+arrows pane/window docking, `W` window mode, `t` theme, `g` gauge position, `}`/`{` refresh, space pause, `r` refresh now, `q` quit/close, `u` wrap, Esc back, Home/`<` and End/`G`, `e` viewer, `/` search, `y` copy, `Z` screensaver, `R` record, `?` help, `m`, `H`, `w`, `!`, `a`. [README.md:128-152; helptext.py HELP:9-124]
- Window mode `W` commands: `a` layouts, `t` tile, `v` columns, `o` rows, `c` cascade, `s` stack, `e` unstack, `m` minimize, `x` maximize/restore, `w` close, `M` minimize all, `z` undo (one level), `r` reset; `d` dock into previous, `u` undock; Shift+arrows resize. [README.md:141; main.py docstring:130-136]
- Owner 2026-12-01: "make sure all navigation is consistent" → one navigation model for every screen (plain lists, grouped lists, text panes, footers). [helptext.py:268-351]
- Keys go to the active window (owner 2026-12-02: "make all content in a window") and act on that window only (owner 2026-12-13: "using 'v' on an unrelated window manipulates the tree view of another unrelated window."). [helptext.py:272-276, 400-403; SKILL.md:43]
- Click rule (owner 2026-12-13): "A window with focus, clicked again on a line item, should focus on that. A window without focus on click should just bring it to the foreground."; "Select; double-click opens". [helptext.py:275-276]
- `q` closes the active screen; quits only from the session's window; in a process window it closes that window (owner 2026-12-03, plan-v2 §5.3). [helptext.py:277-281]
- Ctrl+arrows and Shift+arrows are the windows'; plain arrows are content's (owner 2026-12-02: "Arrows will conflict with trees and other motion in Dash. With Ctrl+Arrow we could support window "controls"."). [helptext.py:282-284]
- Esc steps back one level (drag → search → focused pane → screen). Drill-in beside tree: owner 2026-12-12 "clicking a process in the tree closes tree, it should just show that process list of output" supersedes 2026-12-07 "zoom maximizes a process window" while the tree is on screen. [helptext.py:285-294]
- A click keeps a typed `/` filter and then acts (owner 2026-12-05). [helptext.py:295-296]
- View follows cursor minimally, never recentering (owner 2026-12-01: "Tabbing in help causes the sections to pop to the top"). [helptext.py:297-299]
- Scroll bar thumb drags live (owner 2026-12-02: "Can the scroll bar itself be scrolled and the content updated in real time ?"). [helptext.py:303-304]
- Grouped lists help/settings/info and tree folds share keys (owner 2026-12-01: "help screen navigation, settings navigation, and other group / collapsing / tree views should be consistent"; "Gaps in help are nice, but missing in settings, etc"; "Can't see the cursor in the help screen when arrowing through items"; "+ and - work differently in the process tree and settings"). [helptext.py:309-332]
- `}`/`{` moved off `+`/`-` for refresh (owner 2026-12-01), as `-`/`=` fold all. [SKILL.md:39]
- Intentional exceptions: settings ←→ change values; main screen Tab cycles focus, Space pauses, ←→ move boxes (fold in tree); kept find takes Enter/`]`/`[`. [helptext.py:345-351]
- Keys row per screen (`KEY_SCREENS`): `?` first, way out last; narrow terminals drop least useful hints instead of cutting mid-word; each hint clickable. [helptext.py:262-264, 352-425; SKILL.md:47]
- Part window (box pulled out) gets only its box's keys, none of the session window's. [helptext.py:400-403]
- Wrap toggle `u` (owner 2026-12-04: "can we toggle line wrapping in details ?", "horizontal scrolling ?", "horizontal scroll bars ?"; Alt+Z superseded same day: "go without an Alt+Z combo, that also does not collide with existing keybindings"). [SKILL.md:43]
- Several keys in one read each act in order; a split escape sequence is reassembled. [SKILL.md:49]

## Windows, panes, mouse (behavior rules)

- Frame (owner 2026-12-02: "The whole screen should appear in a fullscreen MDI form"; "When in single session mode (only one open) it should be fullscreen within the MDI"); menu bar (owner 2026-12-02: "The new dashboard should have a top level menu bar now"; "think of the system in windows style"). [SKILL.md:47; helptext.py:83]
- Session window opens maximized (owner 2026-12-06); title line carries session title, model, cost, ctx (owner 2026-12-03 "TITLES"; owner 2026-12-07 "this double title bar is awkward"). Restore button (owner 2026-12-07: "windows need a maximize / restore button"). [SKILL.md:47]
- Panes always fill the session's window, no gaps, none behind another; neighbors share one line (owner 2026-12-03 "SHARED BORDERS"); joints drawn per theme box style. [main.py docstring:108; SKILL.md:63]
- Pane has no buttons (owner 2026-12-03: "no pane buttons"); name on its top line; double-click name maximizes/restores. [main.py docstring:110-113]
- Process tree is a window (owner 2026-12-12: "the tree can be minimized or closed or pulled out into its own window. it should by default act like a sidebar (docked leftside)"); a quarter of the window, ≥24 cells, hidden under 47 columns. [SKILL.md:63; main.py docstring:41-42]
- Process window = listing (header of figures; owner 2026-12-05: "the 'details' about the context and everything should appear in the 'listing' header. with a separator between the list.") + details (the line's full text; owner 2026-12-02: "drilling into a process line should just pull up the full text for that line, not drill into the whole process detail screen"). [SKILL.md:61, 63]
- Closing a process box hides the box, never the process; the last pane never closes; title bar ✕ quits (owner 2026-12-01). [SKILL.md:63]
- Dialogs (settings, help, info, lists, viewer) float centered, move, resize and dock like any window (owner 2026-12-03: "Dialogs should act like all windows do", superseding 2026-12-02's never docked; "only a docked one is saved in the layout"). [helptext.py:97-101; main.py docstring:120-127]
- Docking by drag of a pane name or window title onto edge bands; frosted preview; refused if it would push a pane out; top edge opens layouts bar (halves, thirds, quarters; owner 2026-12-12: "Keep maximize and add the full width top dock layout from the top-half layout."). [SKILL.md:64]
- Lost-release handling (VS Code terminal; owner 2026-12-05; owner 2026-12-07 restart-style cure): hand terminal back and re-take, up to 3 times a second apart; then pick/follow/drop mode with `?1003h`. [SKILL.md:64; README.md:164]
- Layout saved per session, wide and narrow apart, in `prefs.json` (`grid`, `sidebar`, `treewin`, `zoom`, `windows.group`); never with `--fresh`/`--once`; pre-pane layouts not used. [SKILL.md:65; main.py docstring:136-140]
- Mouse: xterm SGR (`?1002h`+`?1006h`), motion only while a button is held ("a still or hovering mouse costs nothing"); never on for `--once`/text modes/non-tty; reporting off on every exit, Ctrl+C, crash, SIGTERM, Ctrl+Z (restored after `fg`). "Everything it does has a key too." [SKILL.md:57, 71]
- Mouse needs focus setting (owner 2026-12-01: "Can the mouse not take any effect unless the terminal currently has focus?"): focusing click within 0.4 s ignored; click within 3 s of wheel acts. [SKILL.md:57]
- Bracketed paste: paste never taken as keys (owner 2026-12-04); fills a `/` search (≤4096 chars) else ignored. [SKILL.md:69]
- Buttons and key hints act on release; dragged off or Esc does nothing ("as in Windows"). [SKILL.md:67]
- Click hit-testing reads per-cell style metadata from the frame; "nothing is computed per frame". [SKILL.md:70]
- Double-click = second press on same target within 0.4 s. [SKILL.md:62]

## Constraints / quality bars

- Contrast: every fixed-color theme color reaches WCAG 4.5:1 against background; `tests/test_a11y.py` fails below. Comet ΔE ≥40 and 3:1; gradient cells ≥3:1 (WCAG 1.4.11). [SKILL.md:24; tail:24, 29]
- Motion WCAG 2.2.2 (Motion setting); pulse one luminance change a second, under WCAG 2.3.1's three; never color alone for find marks. [SKILL.md:99, 110, 171]
- Frame budget: median redraw over 2 s > 40 ms halves frame rate, then drops Motion to reduced for the run; frames normally take a few ms. [SKILL.md:126]
- Animation tick 10/20/30/60/120 fps (default 20) only while something animates; stops entirely when nothing moves or paused; animation frames never read files (tested). [SKILL.md:123-125; main.py docstring:85-86]
- Measured CPU: idle with comet `focus` ≈10% of one core at 20 fps vs 1.3% Motion reduced; gradients static 0.07% vs 0.06% off; 6.8% vs 6.1% with comet at 20 fps. [SKILL.md:107, 112]
- Capped limits (default): refresh ≥1 s, box 300 lines, viewer 20,000, info 40 tasks, ended session read from last 4 MB, token totals 32 MB per refresh; uncapped lifts all (owner 2026-12-01: "If the user wants to drain their whole machine they can"). [SKILL.md:127; README.md:37-40]
- Screen written by difference; each data refresh repaints every row. Gradients cached per theme/width/size. [SKILL.md:129-130]
- Truecolor only when `COLORTERM` is `truecolor`/`24bit`, never for `terminal`/`mono` themes. [SKILL.md:130]
- System indicators from `/proc` once per refresh; WSL C: drive only when `/mnt/c` answered in <50 ms first read; warn ≥85%, fail ≥95%. [SKILL.md:92]
- Workflow end record or output over 8 MB not parsed; dead session's agents read from last 1 MB. [SKILL.md:205]
- Icon width rule: VS Code xterm.js Unicode 11 widths, never emit U+FE0F; `XTERM_WIDTH` hardcoded; `tests/test_icons.py` asserts width equality and full frames exactly screen width in every set. Emoji 🖥 and 🗄 dropped (drew as ▯; owner screenshot 2026-12-01). [SKILL.md:195-197]
- ASCII icon set draws tree branches and scroll bars in ASCII (owner 2026-12-13: "go ahead and fix the ascii glyphs too"). [SKILL.md:195]
- Never write an absolute home path into any repo file; `test_no_personal_paths_in_shipped_files` scans the whole tree. [AGENTS.md:10]
- Keep `demo/` current: user-visible changes update `demo/frames.py` scenes and `demo/av/script.json` narration; regenerating the video is the owner's step. [AGENTS.md:9]
- Dated owner decisions are not reversed without asking; newest date wins; superseding change updates the older comment. [AGENTS.md:8]
- Help copies: a change to keys/settings/flags updates `HELP`, `SETTINGS`, `keys_line()`, main.py docstring, SKILL.md, README.md in the same change; "Tests check only a few words, and `HELP` is the copy that gets missed." [AGENTS.md:34; helptext.py:1-2]
- American English in comments, docstrings, screen text. [AGENTS.md:35] (README/SKILL still contain British spellings: "colour", "licence", "serialise".) [README.md:44, 49, 202; SKILL.md:22]
- Visual changes checked in `mono` and `terminal` themes (no truecolor; gradient/fade/bold-on-bold effects vanish). [AGENTS.md:39]
- Architecture: `scripts/dashboard.py` launcher and facade namespace; `spyrig/main.py` docstring + flags + loop + `Dashboard`; `dash_*.py` mixins by concern; imports downward only in `facade.SPLIT` order; `dash_*` never import each other; `test_split.py` checks. [AGENTS.md:13-20]
- Tests: `unittest` only (no pytest), full suite 5-7 min `python3 -m unittest discover -s scripts/tests`, run in background mode (not nohup: SIGINT tests); CI manual-only (hosted runners disabled by enterprise policy) so local run is the only gate; write for Python 3.10. [AGENTS.md:24-31]
- `claude plugin validate .` after editing `.claude-plugin/` or `hooks/hooks.json`. [AGENTS.md:31]
- `--once` frames never animate and load saved settings unless `--fresh`; check motion with `busy_dash` fixture or live with `COLORTERM=truecolor`. [AGENTS.md:32]
- Module-level runtime-rebound names read as `module.NAME` (only `common.UNCAPPED`). [AGENTS.md:40]

## Known gaps / inconsistencies visible in the surface

- Public-audience conflict: private repo, "Internal use only", no license; install relies on git credentials for a private repo. [README.md:49, 77-80]
- README hook list out of date (4 vs 14 events). [README.md:178 vs hooks/hooks.json]
- VS Code extension does not run status-line commands, so no usage windows there. [README.md:200-201]
- Auto-compact window with no setting is "only an estimate: Claude Code may then use a server-side default spyrig cannot see." [SKILL.md:31]
- `MODEL_WINDOWS` and `PRICES` are manual copies needing updates when Claude Code/pricing changes. [SKILL.md:33; SKILL.md:78]
- `HELP` most often missed copy; tests check only a few words. [AGENTS.md:34]
- No features for review 🔎, implementer 🛠, reviewer, shared/canary 📦, Linear 🔗, story done 🏁 (glyphs not used). [SKILL.md:195]

## Glossary candidates

- **Box**: one process's pane in the grid (main session, agent, shell, monitor, workflow run). [main.py docstring:13-25]
- **Main session**: the orchestrator's transcript. **Agent/subagent**: Task-tool child with `tasks/a*.output`. **Shell**: background command (`tasks/b*.output` or its `.log`). **Monitor**: Monitor tool watch. **Workflow run**: Workflow tool run (`tasks/w*.output`). [main.py docstring:14-22]
- **Gate**: a command with a progress bar or a title naming a gate/test run. [SKILL.md:98]
- **Grid**: the boxes view. **Process tree**: sidebar window, parent → child. **Drill-in**: a process shown beside the tree in the boxes' place. [main.py docstring:27-35; helptext.py:292]
- **Process window**: zoom's window for one process: listing + details. **Listing**: the process's lines under a figures header. **Details**: the selected line's full text. [main.py docstring:43; SKILL.md:63]
- **Pane**: a part of a window, sharing lines with neighbors, no buttons. **Window**: has a title line and `-` `□` `✕`. **Dialog**: settings/help/info/lists/viewer window. **Part window**: a box pulled out of the session window. [main.py docstring:108-140; helptext.py:400-401]
- **Window list**: bottom row listing every pane, then other windows. **Keys row**: active pane's key hints. **Status bar**: bottom border state. **Title bar**/**menu bar**: top of frame. [main.py docstring:35-40]
- **ctx gauge**: last reply's context as share of the auto-compact point. **Runway / Compaction ETA**: replies until compaction. **Cache countdown**: prompt-cache time left. [main.py docstring:46-49; helptext.py:178-179]
- **Waits / waiting on you**: questions, permission prompts, MCP input, failed turns, unread reports, your turn, recent errors. **Acknowledge (`a`)**. [SKILL.md:96]
- **Finish alert**, **Celebration/sweep**, **Comet**, **Shimmer**, **Pulse**, **Snooze**, **Screensaver**. [helptext.py:188-205]
- **Frame budget**, **Resource limits (capped/uncapped)**, **tick**. [SKILL.md:124-127]
- **Hooks events file**: `events/<session>.jsonl`. **Status line script**: `spyrig --statusline`. **Test lock**: `test-lock.sh` flock wrapper. **Stories / points**: BMAD story key aggregation. [README.md:176-210]
- **Layouts bar**: top-edge docking targets. **Frost / frosted preview**: drop target preview. [SKILL.md:64]
