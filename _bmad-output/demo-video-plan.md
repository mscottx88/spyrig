# spyrig demo video: plan

Owner asks (2026-12-01): a produced ~5-minute film, not a slideshow: walkthrough, animations, narration, music, sound
effects, recorded at 1080p and optimized for streaming. Show every kind of scenario (one process, two, deep busy
trees), every state (session states, active, idle, waiting, done, failed, dead…), every graphic and setting
(themes, comet, gradients, spinners, sweeps, shimmer, pulse, screensaver), the session picker, mouse use and
the responsive layout. "Showcase this as an amazing add-on for Claude Code." American English.

Decisions (owner, 2026-12-01): staged session (synthetic data, nothing private, deterministic); generated audio
(narration clips, music) committed; video not committed; ~5 minutes.

## Reused tooling (from the owner's earlier demo films)

- An earlier demo's film engine: `scripts/frame-capture.mjs` (frame-stepped capture via CDP screenshots on a
  fake clock), `narration-track.mjs`, `ensure-ffmpeg.mjs`, `narrate.mjs` (msedge-tts, word-boundary timings,
  per-scene hash cache), `music.py` + `music-presets.json` (synthesized music, ducked under voice; synthesized,
  panned sound effects), `audition.mjs`, `still.mjs`, `record.mjs`; deck engine helpers in `src/deck.js`
  (`track`, `pathAt`, `fade`, `camOn`, `ctxFor().W(word)`, render/advance loop, the `__deck*` contract).
- An earlier demo's `stream-encode.mjs`: the 1080p streaming copy (libx264 high 4.1, crf 20,
  maxrate/bufsize 8M, 2 s GOP, faststart).
- Added here: loudness normalization (loudnorm I=-16 LUFS) in the mux, which neither source film has.
- ffmpeg: static 7.0.2 cached in that engine's `.tools/ffmpeg` (or `$FFMPEG`, or
  ensure-ffmpeg's download). Node ≥ 24, uv (numpy/scipy for music.py).

## Architecture

1. `demo/stage.py` — a staged world: a temp CLAUDE config + tmp dir with synthetic transcripts, subagents,
   background commands, hook events and sessions, plus patches for the /proc readers (liveness, CPU/mem,
   test lock, system stats) and the clock. Named scenarios: solo, pair, busy-deep, many-sessions, …
2. `demo/frames.py` — drives the real `Dashboard` through each scene's actions (keys, Mouse events with real
   hit metadata, resizes, settings changes) and renders *shots*: SVG frame sequences (static, or animated at a
   fixed fps on a controlled clock) plus target boxes (cell rects → stage px) for the camera and cursor.
   Writes `demo/public/shots/` (git-ignored) and `demo/src/generated/shots.js`.
3. `demo/src/script.js` (words: `say`/`speak` per scene), `demo/src/deck.js` (scene builders: which shot when,
   camera, cursor, clicks, cards, keycaps, fx, all keyed to spoken words), `demo/index.html`.
4. Narration clips + manifest committed (`demo/public/narration/`, `demo/src/generated/narration.js`); music
   rendered per film at record time from a preset (deterministic seed).
5. `demo/scripts/record.mjs` → master mp4 (+ .vtt, chapters) → `.stream.mp4` (1080p streaming copy).
6. `scripts/tests/test_demo.py` — the staged world builds, every scene's actions run and render, every scene has
   words, every word cue exists, the theme montage covers THEMES. Keeps "demo current" mechanically checked.

## Phases

- [x] A. stage.py + scenarios (recipe from the dashboard's data layer). Built 2026-12-01: `demo/stage.py`, tests in
  `scripts/tests/test_demo_stage.py` (7 tests, ~1 s). API: `open_scenario(name, theme, view, icons, root, **opts)` →
  `Scene(world, sess, dash, h)`; `sc.draw(t, width, height, fresh)` → (segment rows, SVG); `sc.refresh(dt)`,
  `sc.burst(seconds, fps)`, `sc.key(*keys)`, `sc.click(lines, x, y, kind)`, `stage.find(lines, pred)` (a click target's
  cell), `stage.plain(lines)`. World: `Clock` (shared; `clock.at(t)` writes as of an earlier time), `World.session()`,
  `rate()`, `eta()`; `Sess`/`Agent` (a `Log`): `you/say/spend/call/result/tool/ask/compact/api_error/note/bg/monitor`,
  `Sess.agent/event/permission/your_turn/context/title`, `Agent.handback/fail/permission`; `Task` (bg command or
  monitor): `out/playwright/tests/event/alive/queue/finish(code)/kill`. Scenarios: solo (your turn), pair (main + an
  agent starting), busy-deep (4 agents with own commands/monitors; gates done/failed/running 68/120 with ETA/queued;
  question, agent permission prompt, compaction, API retries, a failed agent, an unread report; 5h 78 %),
  many-sessions (6 sessions: active, active+permission, asking, your turn, idle 50 min, dead 3 h).
- [ ] B. frames.py shots: time control, mouse, sizes, targets
- [ ] C. page: index.html, deck.js, script.js
- [ ] D. engine scripts copied/adapted; package.json; README
- [ ] E. narration (voice pick), music preset, record, stream copy, review stills
- [ ] F. tests, AGENTS.md/README touch-ups, cleanup of the old pipeline (record-av.mjs, record.mjs, still.mjs)

## Scene outline (~5 min)

1. Cold open: busy deep tree, comet and spinners running, title card "spyrig".
2. The problem: Claude Code runs agents and commands you cannot see; one chat, many processes.
3. Install (plugin + launcher) and start beside Claude Code.
4. Solo: one process, your turn; the grid, the top bar (project · branch · title).
5. Pair: an agent starts; Tab / click select; comet on the producing box.
6. Busy: deep tree, gates with progress bars + shimmer, monitors, failures, a finish sweep.
7. Zoom (click a line), tool call input/result, full-text pane, wheel scroll.
8. Tree view: agents → sub-agents → commands; Tab into the box under the tree.
9. Attention: a question pulses, permission prompt, bell; `w` waiting list, `!` jump, `a` acknowledge.
10. Sessions: mid-swarm another session asks a question and the header raises "also waiting on you: session … (s to
    switch)" (owner 2026-12-01: "Love this interrupt!", "Make sure that's in the demo"); `s` opens the picker with
    every session state and its peek; `d` hides the dead ones ("d show dead (2)"); ⏎ switches, `` ` `` comes back;
    `]`/`[`; `m` overview of the machine.
11. History `H`, filter `/`, info `i`, open/copy `e`/`y`.
12. Responsive: the window shrinks and grows; the grid re-flows, the header trims.
13. Settings `o`: click ‹ › to change motion, comet, gradient, icons; mouse.
14. Themes montage (all of THEMES), icon sets, gradient borders.
15. Screensaver, then any key wakes it.
16. Text outputs: `--plain`, `--json` for scripts and screen readers; accessibility.
17. Close: install line, "Watch your agents work."

## Coverage: all encompassing (owner 2026-12-01)

"I want the demo to be all encompassing." Every user-visible feature appears in some scene, and `test_demo` checks it
mechanically so a new feature without a scene fails the suite:
- every screen in `KEY_SCREENS` (grid, tree, zoom and its full-text pane, settings, help, info and its details pane,
  the session list and its peek, overview `m`, history `H`, waiting `w`, `e`'s viewer, the screensaver);
- every `SETTINGS` row changed on screen at least once (sections folded and searched too), every theme in the montage,
  every icon set, every session state, every node state (running, idle, waiting, reported, failed, done, dead, asking,
  permission, your turn, unread, compacting, recovered errors, same-file);
- every key in `HELP` pressed (or clicked through its key hint) in some scene, `/` search with letter marks on each
  searchable screen, folding with Tab, ← →, Space and `- / =`, copy `y`/`Y`, the refresh keys `{ }`;
- the attention signals: a question, a permission prompt, the bell, finish alerts, the "also waiting on you" interrupt;
- motion: spinners in each style, comet (focus and output), gradients, sweeps, shimmer, pulse, celebrations;
- text outputs (`--plain`, `--json`), `--once`, `--uncapped`, the mouse (click, double-click, wheel, ✕, ‹ ›).
Scenes stay at the swarm's level of detail (see Level of detail).

The swarm world (2026-12-01) also has the other sessions for this: checkout-ui asking a question (20 s), docs-site
with your turn, and two dead ones (billing-jobs, orders-api-spike).

## Staging recipe (verified in memory, 2026-12-01)

- Files: transcript `claude_dir()/projects/<slug>/<sid>.jsonl`; tasks `<CLAUDE_CODE_TMPDIR>/claude-<uid>/<slug>/<sid>/tasks`;
  agents = `tasks/a<id>.output` symlink → `projects/<slug>/<sid>/subagents/agent-<aid>.jsonl` + `agent-<aid>.meta.json`
  `{"description","model"}`. Every agent's owner is main: no agent → sub-agent nesting; deepest tree is
  main → agent → that agent's commands/monitors (Bash/Monitor tool_use + result written in the agent's jsonl).
- Line formats: see `Transcript._entry`/`Usage.entry` in dashboard.py; usage rows carry model/usage (cost, ctx);
  `perTurnEffort`; `system` `compact_boundary` / `api_error`; `ai-title`; pending AskUserQuestion = asking.
- Background command: Bash tool_result text "Command running in background with ID: <tid>. Output is being written
  to: <out>." ; end = `<task-notification>` with status in a later user entry. Alive iff patched `open_files()` holds
  the resolved output path; Playwright lines (`Running N tests…`, `✓ n [chromium] › …`) drive progress.
- Agent states: reported (SubagentHandback, or turn ended + age>20), waiting (turn ended + own live cmd), idle
  (mid-turn age>120), running, failed (StopFailure event), unread (SubagentStop event after main's last reply).
- Session state: dead (not in live set) / asking / active / input (<30 min) / idle. Events file
  `$SPYRIG_EVENTS/<sid>.jsonl` for permission prompts, Stop (your turn), SubagentStop, StopFailure, SessionEnd.
- Clock: patch `d.time.time`, `d.datetime` (now()), TZ=UTC + tzset. After EVERY write `os.utime(path,(clock,clock))`.
  Create agent files in display order (ctime is not settable).
- Patch: live_session_ids, open_files, proc_cmdlines, queued_on_lock, comm, scan_test_lock, SysStats.sample,
  SysStats.proc_figures, ring, copy_to_clipboard, open_in_editor, motion_fx.Rain (seeded), d.PREFS;
  env SPYRIG_RATE/CONTEXT/ETA_HISTORY/TEST_LOCK, SPYRIG_CLAUDE_SETTINGS="", pop CLAUDE_CONFIG_DIR.
- `a.once` must be False (else no observe_motion: no sweeps/shimmer/alerts); a.remember=False; a.animate,
  a.truecolor, a.mouse_tty True. Motion clips: fresh draw at t0, write output, fresh draw at t0+5, then fresh=False
  frames at t+i/fps. Sweep needs running→done between two fresh draws (lasts 1 s); pulse 5 s after first seen.
- Mouse: `ev = d.Mouse("press", x, y); ev.hit = d.hit_at(lines, x, y); dash.key(ev)` on the drawn lines; targets
  by Style.meta (`("set", i, ±1)`, `("node", id)`, region `("box", id)`, `("pick", i)`, `("close",)`, `("key", k)`).
- Geometry: rich SVG cell (x, y) → px (9 + 12.2·x, 41 + 24.4·y) with the default template; chrome-free template
  in the prototype puts cell (x, y) at (12.2·x, 24.4·y). Grid columns: min(3, width // 70): 3 columns need ≥ 210.
- Prototype stills: scratchpad `proto/setting.html` (editor + Claude Code chat + spyrig panel).

## Done so far

- Screensaver: gradient rain + framed comet + shooting comets + wordmark; `Z` starts it (Motion full, nothing
  waiting); docs and tests updated. Settings columns fixed width across pages (test_system SettingsColumns).
- test_no_personal_paths now scans what git would ship (node_modules ignored).

## Level of detail (owner 2026-12-01)

The owner's live screenshots of spyrig watching this very session are the bar for the demo's detail: "these 'some
screens' examples are what I am looking for regarding level of detail in the demo". What they show, and what the
staged scenarios (demo/stage.py) must reach:
- 6–7 agents at once, each box full: a step line per second or two, with timestamps (Bash: <description>, Edit: <file>,
  Read: <file>, Agent: <task>, short assistant replies, "you:" prompts and handbacks in the main session).
- ctx gauges at 77–92 % (some amber/red), per-box cost ($1–$80), "same file" warnings (several agents editing one
  file), "✗ 1 recovered" errors, a failed command (✗) in a box, unread reports, "your turn", compaction notes.
- The tree view with ▾/▸ folds and 7 children; the grid with 3 columns, a finished-agents box, the header with 7
  processes, cpu/mem/disk, plan usage.
- Overlays with real content: settings in sections, info with tasks and the details pane (command, exit code, output),
  help, the session picker with many sessions (active, idle, dead), the zoom with a ctx detail line.
Phase A's busy-deep (4 agents, a few lines each) is too thin: enrich it (or add a "swarm" scenario) to this density
before Phase B shots.

### swarm scenario (Phase A, 2026-12-01)

`stage.open_scenario("swarm")`: the "Level of detail" bar. Seven agents (Rate limiter: token bucket · Review: auth
middleware · E2E: checkout flow · Migrate: Redis client v5 · Perf: limiter hot path · Docs: API reference · Load test:
200 rps) launched over ~25 min, 26–70 steps each from a seeded generator (Bash with descriptions, Read/Grep/Edit of a
shared file set, ~25 % short replies), interleaved in time; ctx 76–90 % (`Log.aim(frac, replies)`); costs $4–$18 per
agent, ~$72 in the header; same-file marks on four agents; a Playwright gate at 74/120 (1 failed), a vitest watch, a
benchmark run and a Redis monitor of the agents' own, a staging-deploy monitor of main's; perf waiting on its
benchmarks, docs reported and unread, load failed (529), the limiter's old error recovered, a fresh failed Bash in
e2e; main with prompts, launches, SendMessage, a compaction, your turn. Handles: main, limiter, review, e2e, redis,
perf, docs, load, vitest, gate, redis-log, bench, deploy. Renders at 160×45 and 220×55 (11 processes in the header).
Gaps: paths in zoom/info detail show the world's temp folder (/tmp/spyrig-stage-…/…/orders-api/…) — pass a short
fixed `root` for shots that show paths; emoji badges (💲) lose their digits in rich's SVG export (use icons="symbols"
for stills or fix the export in Phase B).
