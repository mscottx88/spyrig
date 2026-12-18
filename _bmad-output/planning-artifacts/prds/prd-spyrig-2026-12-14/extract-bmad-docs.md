# Extract: BMad docs (navigation model, demo video plan)

Sources: `_bmad-output/navigation-model.md` (last commit 2026-12-08, 7c10bca), `_bmad-output/demo-video-plan.md` (last commit 2026-12-02, b822a4f). Extracted 2026-12-14.

## Navigation model (`_bmad-output/navigation-model.md`)

### Owner decisions
- Origin: owner 2026-12-01: "make sure all navigation is consistent". [navigation-model.md:1]
- `q` in a process window closes that window (owner 2026-12-03, plan-v2 §5.3); until 2026-12-07 zoom was a view of the main screen and `q` quit from it (redesign phase 2 made it a process window). [navigation-model.md:32-34]
- A process window docked into another window, which zoom maximized alone, goes back docked on Esc (owner 2026-12-07). [navigation-model.md:35-38]
- Tab/Shift+Tab on the main screen: "one ring that follows the screen" (owner 2026-12-08: "Tab follows the screen"), also after boxes were dragged: tree sidebar (when on), then boxes left to right, top to bottom, page by page. [navigation-model.md:74]
- Kept exceptions (owner decisions): settings ←→ change values; main screen Tab cycles focus, Space pauses, ←→ move between boxes; kept finds take Enter/`]`/`[` (`n` is PgDn so cannot be "next match"); elsewhere `]`/`[` switch session; help closes on any non-navigation key, `q` included. [navigation-model.md:70-78]

### Behavior rules
- Single source: the rules live in the comment block beside `KEY_SCREENS` in `scripts/spyrig/helptext.py`; `test_navigation_model.py` and `test_group_nav.py` check them on rendered frames. [navigation-model.md:3-4]
- Aliases: `h j k l`, `n p`, `G`, `<` reach every handler as ← ↓ ↑ →, PgDn PgUp, End, Home (KeyDecoder), so aliases work wherever their keys do. [navigation-model.md:4-5]
- Screen × key matrix covers 16 screens/contexts: grid, process tree sidebar, box beside the sidebar, process window listing, process window details, help, settings, info list, info details, session list `s`, overview `m`, waiting `w`, history `H`, viewer `e`, filter prompt `/`. [navigation-model.md:11-27]
- Grid: ↑↓ box above/below; Tab next box wrapping; Home/End first/last box; PgUp/PgDn page of boxes; ←→ box left/right; Space pause; Enter zoom; Esc clear filter; `q` quit; wheel scrolls box under it. [navigation-model.md:13]
- Tree sidebar: ←→ fold/parent and unfold/first child; `-` folds agents, `=` all (all or nothing); PgUp/PgDn changed from ±10 rows to a page; view moved from recentering to `follow_view`. [navigation-model.md:14]
- Process window listing: Home/End oldest/newest (follows); Esc: zoom-opened closes, else restore; `q` closes the window (was quit); wheel 3 lines. [navigation-model.md:16]
- Process window details: Enter next match (find); Esc clears find then back to the lines. [navigation-model.md:17]
- Help: key row to row with ▶ cursor, open headings skipped; Tab next heading; ←→ fold on heading; Space/Enter toggle heading. [navigation-model.md:18]
- Filter prompt `/`: typed keys are text, ↑↓ still move the selection, Tab cycles focus, Enter keeps → done, Esc clears. [navigation-model.md:27]
- Every screen: `q` closes the open screen, quits only from main; opening key closes too. Esc one level back (search → focused second pane → screen). View follows cursor with `follow_view` (one line to spare, never recenters, never jumps a heading to top). Wheel moves a selection where there is one, else scrolls text. [navigation-model.md:31-40]
- Plain lists (`list_step`): ↑↓ clamped, Tab wrapping, Home/End ends, PgUp/PgDn page, Enter acts, 1-9 pick. Share one handler and one look (`plain_list_key`, `list_body`, `clamp_listed`): search line on top, "no … matches", scroll bar and `12–42 of 101`; Esc, `q`, `Q` and opening key close. [navigation-model.md:41, 53-55]
- Grouped lists (help, settings, info, sidebar folds): open heading never a stop, folded one is, blank line never; Tab heading to heading; `-`/`=` all or nothing (second `-` changes nothing); one stepper `grouped_step`; one `Search`; footers via `fit_keys`. [navigation-model.md:42-52]
- Text panes: ↑↓ line, PgUp/PgDn page (`scroll_delta`: rows in view less one), Home/End positional (history newest-first, so Home = newest). [navigation-model.md:56-59]
- One find in a pane (process details, viewer, info details): line holding every word matches; each word lit; `match 2 of 7` / `no match`. [navigation-model.md:60-61]
- Footers: position first, hints that fit, Esc hint always last and right-aligned; vocabulary `Esc close` / `Esc back` / `Esc clear`, `↑↓ move` / `↑↓ scroll`, `/ search` / `/ find`, `⏎ switch`; `•` marks session on screen, ▶ is cursor only. [navigation-model.md:62-65]
- Keys row: every screen names its own (`screen_name`, `KEY_SCREENS`); process window rows renamed `process`, `process:detail` (were `zoom`, `zoom:detail`). [navigation-model.md:66-68]

### Constraints / quality bars
- Navigation consistency is mechanically tested on rendered frames (two named test files). [navigation-model.md:3-4]

### Glossary candidates
- **follow_view**: the one view-follows-cursor rule. **list_step / grouped_step**: plain and grouped list steppers. **range_note**: `12–42 of 101` footer. **fit_keys**: footer hint fitting. **Plain list / grouped list / text pane**: the three navigation families. [navigation-model.md:39-65]
- **Ring**: the Tab focus cycle on the main screen. [navigation-model.md:14-15, 74]

## Demo video plan (`_bmad-output/demo-video-plan.md`)

### Owner decisions
- Owner asks (2026-12-01): "a produced ~5-minute film, not a slideshow: walkthrough, animations, narration, music, sound effects, recorded at 1080p and optimized for streaming"; show every scenario, state, graphic and setting, the session picker, mouse use, responsive layout; "Showcase this as an amazing add-on for Claude Code." American English. [demo-video-plan.md:3-7]
- Decisions (owner, 2026-12-01): staged session (synthetic data, nothing private, deterministic); generated audio (narration clips, music) committed; video not committed; ~5 minutes. [demo-video-plan.md:9-10]
- Owner 2026-12-01 on the cross-session question interrupt: "Love this interrupt!", "Make sure that's in the demo". [demo-video-plan.md:72-73]
- Coverage, owner 2026-12-01: "I want the demo to be all encompassing." test_demo to check every user-visible feature mechanically. [demo-video-plan.md:84-97] SUPERSEDED 2026-12-02 per owner memory note ("film shows highlights, not every feature; relax test_demo coverage when reshooting"; see extract-owner-rules.md).
- Level of detail (owner 2026-12-01): "these 'some screens' examples are what I am looking for regarding level of detail in the demo". Bar: 6-7 agents at once with full boxes, ctx 77-92%, per-box cost $1-$80, same-file warnings, recovered errors, failed command, unread reports, your turn, compaction notes, tree with folds and 7 children, 3-column grid, populated overlays. [demo-video-plan.md:138-152]

### Capabilities the demo must show (scene outline, ~5 min)
- 17 scenes: cold open (busy tree, comet, spinners); the problem ("Claude Code runs agents and commands you cannot see; one chat, many processes"); install; solo; pair; busy (gates, shimmer, monitors, failures, sweep); zoom; tree; attention (question pulse, permission, bell, `w`, `!`, `a`); sessions (interrupt, `s` picker with peek, `d`, `]`/`[`, `m`); `H`, `/`, `i`, `e`/`y`; responsive reflow; settings via ‹ ›; themes montage; screensaver; text outputs and accessibility; close "Watch your agents work." [demo-video-plan.md:61-82]
- The "problem statement" for the product, as framed for the film: agents and commands Claude Code runs are invisible from one chat. [demo-video-plan.md:64]

### Constraints / quality bars
- Demo uses the real `Dashboard` driven through actions (keys, real-hit Mouse events, resizes, settings changes), rendering SVG frames on a controlled clock. [demo-video-plan.md:30-33]
- `scripts/tests/test_demo.py`: staged world builds, every scene's actions run and render, every scene has words, every word cue exists, theme montage covers THEMES ("Keeps 'demo current' mechanically checked"). [demo-video-plan.md:39-40]
- Streaming encode: 1080p, libx264 high 4.1, crf 20, maxrate/bufsize 8M, 2 s GOP, faststart; loudness normalization loudnorm I=-16 LUFS. [demo-video-plan.md:19-21]
- Toolchain: ffmpeg static 7.0.2, Node ≥24, uv (numpy/scipy for music.py); engine reused from the owner's earlier demo films. [demo-video-plan.md:12-23]
- Stage tests: `test_demo_stage.py` 7 tests, ~1 s. [demo-video-plan.md:44-45]
- test_no_personal_paths scans what git would ship (node_modules ignored). [demo-video-plan.md:136]
- Staging recipe facts that encode product behavior: agent states reported (SubagentHandback, or turn ended + age>20), waiting (turn ended + own live cmd), idle (mid-turn age>120 s), failed (StopFailure), unread (SubagentStop after main's last reply); session state dead / asking / active / input (<30 min) / idle; grid columns min(3, width // 70), 3 columns need ≥210 cells. [demo-video-plan.md:114-117, 129]
- Every agent's owner is main in staged data: "no agent → sub-agent nesting; deepest tree is main → agent → that agent's commands/monitors". [demo-video-plan.md:107-108]

### Status, gaps, backlog
- Phase A done 2026-12-01 (stage.py + scenarios: solo, pair, busy-deep, many-sessions, swarm). Phases B (frames.py shots), C (page), D (engine scripts), E (narration, music, record), F (tests, docs, cleanup of old pipeline) still unchecked in the plan. [demo-video-plan.md:42-59] The plan file was last committed 2026-12-02 while `demo/` holds `spyrig-demo.mp4`, `film.py`, `frames.py`, `av/script.json` and later demo commits (e.g. bd31d93 T4), so the checklist is stale. [git log; ls demo/]
- Known demo gaps: paths in zoom/info detail show the stage temp folder (pass a short fixed `root`); emoji badges (💲) lose digits in rich's SVG export (use symbols for stills or fix export). [demo-video-plan.md:165-167]
- Phase A's busy-deep was "too thin"; swarm scenario added to reach the detail bar (7 agents, 26-70 steps each, ~$72 header, 11 processes, renders 160×45 and 220×55). [demo-video-plan.md:151-164]

### Glossary candidates
- **Staged world / scenario**: synthetic, deterministic Claude config + tmp dir driving the real dashboard (`demo/stage.py`): solo, pair, busy-deep, many-sessions, swarm. [demo-video-plan.md:27-29, 44-54]
- **Shot**: an SVG frame sequence with target boxes for camera and cursor. [demo-video-plan.md:31-33]
- **Peek**: the live preview behind the session list. [demo-video-plan.md:74]
- **Also waiting on you interrupt**: header row naming another session waiting on a question. [demo-video-plan.md:72-73]
