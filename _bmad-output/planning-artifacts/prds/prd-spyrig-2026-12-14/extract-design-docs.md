# Extract: design docs (tree-drill, phase 3, phase 4, plan v2, keysets)

Sources (all outside the repo, under `~/spyrig-work/`): `tree-drill/design.md` (2026-12-12, with §9 owner answers), `phase3/design.md` (2026-12-08), `phase4/design.md` (2026-12-09), `scratchpad/design/plan-v2-final.md` (2026-12-04 to 12-06), `scratchpad/design/keysets-plan.md` (2026-12-04). Built status checked against `git log` on main (cf1c327) and `scripts/spyrig/`. Extracted 2026-12-14. Newest owner answer wins.

## Build status at a glance

- plan-v2 step 1 (shared borders, docking, dialogs as windows, listing header): BUILT (3d4118f, 2026-12-06). [git log]
- plan-v2 step 2 (process windows replace zoom): BUILT as redesign phase 2 (9185641 and others, 2026-12-07). [git log]
- plan-v2 step 3 (several sessions as child windows): NOT BUILT (no `session:<sid>` ids in code; contract D1 still says "a ✕ comes when several sessions can be open"). [plan-v2-final.md:782-830; contract.md:56]
- Phase 3 (tree = sidebar, `tree_sidebar` pref replaces `view`, Tab ring): BUILT 3.0-3.6 (83cb826 … 9248fe6, 2026-12-08/09). [git log]
- Phase 4 (no `self.view`, one saved layout, old saved shapes pinned): BUILT 4.1-4.4 (3adff5b … 94520be, 2026-12-09/12). [git log]
- Phase 4 follow-ups: deploys box torn off fixed (add4289 "a deploys box torn off stays in its window"); sidebar per-frame `tree_rows` cost fixed (da408e0 "the sidebar reuses fitted rows"). [git log; phase4/design.md:332-346]
- Tree-drill T0.1-T5 BUILT (1ef2ba7 … 8a60094, 2026-12-12/13), plus T6 (ascii glyphs), T7 (click to focus / select / double-click opens), T8 (keys act on the window with the keys) merged at cf1c327 (2026-12-14). [git log]
- Keysets: NOT BUILT (no `keyset` in `scripts/spyrig/`). [grep]
- "Every panel a window" phase (listing, details, box alone on its page, info's list and details as windows): NOT BUILT; details window pulled into the multi-proc build (owner 2026-12-14). [tree-drill/design.md:568-572; multi-proc/brief.md:10]
- Saved named layouts (owner 2026-12-06): NOT BUILT (contract C15 gap). [phase4/design.md:347; contract.md:49]

## Tree drill-in + tree as a window (`tree-drill/design.md`)

### Owner requests (verbatim, 2026-12-12)
- "Today, clicking a process in the tree closes tree, it should just show that process list of output. Clicking a line item of a process list output also closes the tree, it should just show the details of that line." [tree-drill/design.md:4-5]
- "the tree can be minimized or closed or pulled out into its own window. it should by default act like a sidebar (docked leftside)". [tree-drill/design.md:6-7]

### Decisions (built)
- Tree becomes a Desk window (id `"tree"`), docked by default into the session window's group at its left, 1/4 width, ≥24 columns; label "Process tree" on the title line is its grip; minimizable, closable (`v`), pull-out (label drag or W u), edge-dockable, docks back. [tree-drill/design.md:19-23]
- Drill-in with tree on screen: the process window stands in for the boxes beside the tree; Esc puts boxes back; `z` maximizes it alone; Esc/`z` back beside the tree. Tree not on screen (closed, minimized, <47 cols): drill-in maximizes as before. [tree-drill/design.md:24-30]
- Candidate (c) "stand-in" chosen over (a) covering window and (b) session window showing listing/details. [tree-drill/design.md:31-34]
- Tree placements: docked left (default), floating, edge-docked, docked elsewhere, minimized, closed; saved via `tree_sidebar` bool, `a.windows["sidebar"]` (width, readable by older builds), new `a.windows["treewin"]` (free/edge/min). Downgrade round trip falls back to docked (accepted). [tree-drill/design.md:141-210]
- Keys while drilled: Esc closes stand-in/back; z maximize; q closes stand-in; x on listing closes the whole window (owner 2026-12-12 "close the whole window"); W m/W u/W r/W w per table; Tab ring tree → listing → details; `v` closes tree, process stays. [tree-drill/design.md:385-408]
- Narrow: below 47 columns tree gives way; stand-in needs 24 columns. [tree-drill/design.md:410-413]
- Several sessions: each session Dashboard has its own Desk, tree window and stand-in; switching parks the stand-in. [tree-drill/design.md:415-417, 406]
- Themes: tree label and process title reversed while they have keys (focus never on a gradient alone; mono/terminal safe). [tree-drill/design.md:426-430]

### Owner answers (§9, 2026-12-12; newest wins)
- Q1 = yes, follow: once a process is shown beside the tree, a click on another row (and ↑↓) shows that process. SUPERSEDED 2026-12-14 by "Select; bring forward if open" (multi-proc brief; contract C1b). [tree-drill/design.md:552-553; brief.md:8, 14]
- Q2 = the listing (NOT the recommendation): box-line click opens the process beside the tree, cursor on that line, keys on its listing. [tree-drill/design.md:554-555]
- Q3 = yes, any docked window minimizes alone — SUPERSEDED same day by: "OK so when windows are docked they should share a common control set of functions in the corner. When window is undocked it should have its own set of controls in the corner. When two or more windows are docked, minimizing one minimizes them all, etc." No `minimize_member`. [tree-drill/design.md:556-565]
- Q4 = ✕ on the session window's title line while a process stands in; closes the process, never the session; supersedes 2026-12-06 "no ✕ on the session window" for that state only. [tree-drill/design.md:558-559]
- Owner principle 2026-12-12: "And any panel should be a window that can be docked." / "All of those should be separately dockable, stackable, controllable windows." (listing, details, box alone on its page, info's list and details). [tree-drill/design.md:568-572]
- Owner goal 2026-12-12: "People can create their own layouts this way. Move a tree to the top maxes it wide. Right now the sidebar is narrow but if I can pull it out, undock it, move it to the top, etc. I can do what I want." / "That's the experience I want." [tree-drill/design.md:573-576]
- Owner 2026-12-12 sequence on the top edge: "the frame's top edge should dock full width too" → "And the layouts overlay still functions." → "Can one of the layouts include a top half full width dock?" → latest, superseding: "Keep maximize and add the full width top dock layout from the top-half layout." (BUILT T1.5, 477c9ec). [tree-drill/design.md:577-586]

### Owner decisions listed as constraints (not to be reversed; §5)
- 2026-12-01 a line in a grid box drills in with the cursor on that line; ←/→ fold; `- =` fold all. 2026-12-02 second click on selected row zooms ("again: zoom"); "make all content in a window". 2026-12-03 DOCKING, SHARED BORDERS, TITLES, "no pane buttons", q closes a process window, DIALOGS ARE WINDOWS (only docked saved). 2026-12-05 the listing is never torn off as a pane. 2026-12-06 "everything that can be a window should act like a window"; "a window is a window is a window"; session window maximized; no ✕ on it until several sessions; unbroken outer frame; blended joints; drag a process out of the tree (backlog); layouts and keymaps are options. 2026-12-07 zoom = maximize a process window (superseded while tree on screen by 2026-12-12); "this double title bar is awkward"; zoom on docked process window maximizes it alone; ❐ = "Normal window"; "windows need a maximize / restore button". 2026-12-08 Tab is the ring and follows the screen; sidebar 1/4, min 24, hides <47. 2026-12-12 x on a maximized process window's listing closes the whole window. [tree-drill/design.md:433-462]

### Quality bars and process
- Gate per step: full suite, golden compare, `SPYRIG_INTERACTIONS=all` pty run; one gate at a time, `nice -n 10`. [tree-drill/design.md:469-470]
- Tests must fail first on the base commit before the behavior lands; ~50 new tests, ~35 test files touched. [tree-drill/design.md:489-500]
- "Every module stays under 1,500 lines" (largest touched windows.py ~890, dash_compose ~830, dash_process ~600). [tree-drill/design.md:493-494]
- Real-terminal checks at 160x45, 78x24 and 46 columns in phosphor, mono and terminal; bench `frame.busy.160x45` drilled vs not. [tree-drill/design.md:484-487, 545-546]
- Help copies, demo scenes (`tree-drill`, `tree-window`) and narration beats travel with the change; "Regenerating the film is the owner's." [tree-drill/design.md:482-483]

### Risks noted
- Hidden host code paths; focus moving from region to window (`side_focus` read in ~10 modules); golden churn; saved-file downgrade loses `treewin`; per-frame cost of a docked member. [tree-drill/design.md:531-546]

## Phase 3: tree = a sidebar (`phase3/design.md`) — BUILT

- Sidebar as a region of the session window (two-pane Grid `tree | boxes`, 1:3, min 24 each); the old tree view, `tree:box`, `tree:text`, tree text-pane code removed. (Later replaced by tree-as-Desk-window in tree-drill T1.1.) [phase3/design.md:14-24; tree-drill/design.md:19-23]
- `tree_sidebar` pref replaces `view`; saved `"view": "tree"` migrates to on; `--view tree|grid` flag kept. [phase3/design.md:25-30]
- Owner 2026-12-08 Q1: width 1/4, min 24 columns, drag to resize, saved, double-click edge back to 1/4, hidden below 47 columns (setting stays on). [phase3/design.md:552-554]
- Owner 2026-12-08 Q2: Tab is "the ring, not the plan's toggle"; "Consistency with tab order is also important": one focus order defined once, used by everything that moves or names focus. [phase3/design.md:556-559]
- Owner 2026-12-08 Q3 option (a): the ring follows the screen everywhere, also after boxes are dragged ("Owner 2026-12-08: Tab follows the screen"); deploys box not a stop. [phase3/design.md:561-565]
- Technical defaults (told, not asked): sidebar not in window list, not tear-off, not dockable right; single click selects; second click on active row zooms; Enter on finished-agents box turns sidebar on. (Several later reversed by the tree-as-window build.) [phase3/design.md:567-570]
- Plan shortfalls recorded: "73 uses of self.view" was 42 + 19 by then; details-in-tree features (Enter-to-details, find stepping, `u`, tear-off of `tree:text`) disappear; 144 tests mostly about that. [phase3/design.md:574-588]

## Phase 4: one saved layout (`phase4/design.md`) — BUILT

- Pure removal of dead `self.view`/`view_kind()`/`kind` plumbing with "no behavior change (golden 0 differ is the proof)". [phase4/design.md:11-17, 179-185]
- Saved layout keeps four keys `grid`, `sidebar`, `zoom`, `group`; no rename or nesting so files stay readable by older builds (downgrade-safe); every older saved shape pinned by a test, golden case and pty restart. [phase4/design.md:18-23]
- `--view grid|tree` stays; words-only help change. [phase4/design.md:24-27]
- Q1 deploys box torn off vanished; recommended fix in its own commit (since BUILT, add4289). [phase4/design.md:330-336]
- Carried: sidebar per-frame `tree_rows` ~2 ms of 3.2 ms at 160x45 and `_layout` 3x per frame (since fixed, da408e0); `test_signals HooksJson test_every_event_exists_in_the_installed_claude_code` fails on main because the installed Claude Code no longer lists an event (environment); internal `"zoom"` names could be renamed later; named saved layouts would copy the flat dict. [phase4/design.md:341-347]
- Process constraint: "all runs `nice -n 10`, one at a time, load < 8". [phase4/design.md:266]

## Plan v2 final: windows, docking, process windows, several sessions (`plan-v2-final.md`)

### Owner decisions mapped (newest wins) [plan-v2-final.md:42-65]
- 2026-12-02: fullscreen MDI frame, menu bar, "windows style"; a single open session fills the frame; several sessions as child windows; "- + X on all windows" (superseded for panes by 2026-12-03 "no pane buttons"); everything movable, dockable, arrangeable; scroll bars drag live; plain arrows to content, Ctrl+arrow to windows; Esc hides the full text; "Running should always show" (spinner on every title line, label and window-list entry); tree click on a non-active row only shows it below.
- 2026-12-03: "Replace everywhere": zoom goes, every zoom gesture opens a process window, an open one comes to the front, several at once; Cascade/Tile/Stack/Layouts whenever 2+ windows exist (later dropped by owner 2026-12-06 "a window is a window is a window", per helptext.py:391-393); grid click only where zoom was; q closes a process window, quits only from the session window; SHARED BORDERS, labels on lines, no pane buttons, title carries model · cost · ctx; TITLES; DOCKING; DIALOGS ARE WINDOWS (open floating and centered; floating closes with Esc or a click outside; docked stays; only docked saved — the click-outside rule is SUPERSEDED by contract D2, 2026-12-13).
- Defaults: no session ✕ until several sessions; build order (1) shared borders + docking, (2) process windows, (3) several sessions.

### Step 3 (NOT BUILT): several sessions as child windows [plan-v2-final.md:782-830]
- Session window id `session:<sid>`; per-session dialogs `name:<sid>`; app dialogs belong to the lead; the same session never open twice (opening fronts it).
- One Desk per frame; groups may mix sessions.
- Open a second session with `n` in the session list/overview (keysets plan recommends `N`, since `n` = PgDn) or File > Open session in a new window; auto session windows tile; one alone fills.
- ✕ on session windows appears once two or more are open; closing drops its process windows, dialogs, part windows; the last one loses ✕ and fills again; frame ✕ quits; `q` in a session window quits (open question 4, default quit).
- Hidden sessions refresh as `watch()` does; window list prefixes project once two sessions open; which sessions are open is not saved (restart opens one).

### Per-kind Esc / q / click outside / ✕ / saved table [plan-v2-final.md:832-841]
- Session window: Esc never closes; q quits; ✕ none until step 3. Floating dialog: Esc/q/click outside/✕ close; not saved (click outside superseded by D2). Docked dialog: Esc gives keys back; q closes; saved if docked into session group or at an edge. Floating process window: Esc/q/✕ close; not saved. Placed process window: Esc gives keys back. Part window: q/✕ send the part home closed; not saved.

### Open questions with defaults (each built as default) [plan-v2-final.md:1320-1366]
- 1 edge-docked windows side by side stay two windows sharing one line; 2 double-click a pane's name maximizes/restores (grid box name zooms); 3 grid rows hang under the title line, shared line between rows carries names left and states right; 4 `q` with several sessions quits; 5 session window title carries the forms of the process the listing shows; 6 session title shown twice (frame title bar owner 2026-12-01, session title line owner 2026-12-03) — "no dated decision is reversed without asking"; 7 edge-docked dialog is saved; 8 drop on a pane's middle undocks it.

### Glossary from plan v2 [plan-v2-final.md:67-89]
- **Window**, **title line**, **session window**, **process window**, **dialog**, **part window**; **part** (screen word stays "pane"); **shared line**; **label**; **group** (host + members; members are not tabs); **floating** vs **placed**; **edge dock** (screen says "Dock left/right", never "snap"); **Desk** (the window manager).

## Keysets: key-rebinding screen (`keysets-plan.md`) — NOT BUILT

### Owner decisions [keysets-plan.md:123-136]
- Owner 2026-12-04: "we should add a key-rebinding screen and capability. keysets."
- Owner 2026-12-04: presets plus the owner's own named sets: copy, rebind, switch, rename, delete; saved in prefs.
- Owner 2026-12-04: every command on every screen can be rebound; conflicts checked within each screen; arrows, Enter, Esc and Tab can be rebound but never left unbound.
- Owner 2026-12-04: designed now, built after step 1.
- Owner 2026-12-04: Alt+Z never reaches the VS Code terminal; wrap moves to plain `u`; keys that "also do not collide with existing keybindings".
- Owner 2026-12-06 (memory): layouts and keymaps are options: presets + user-saved named sets for both (see extract-owner-rules.md).

### Planned capabilities [keysets-plan.md:12-104]
- Keys screen listing every command (~170) grouped by screen, with folding, `/` search, cursor row; rebind by pressing a key, see exactly what bytes arrived or "nothing arrived" (10 s), conflicts resolved by swap/replace/cancel.
- Presets: Default (today's keys, wrap on `u`), Vim (`g`/`G`, Ctrl+D/U/F/B, `n`/`N` find, `:` menu bar, H J K L in window mode, gauge on `b`), Arrows (plain keys only; every Ctrl/Alt binding has a plain twin, menu on `\`, docking `<` `>`).
- Every display copy (keys row, help, footers, menus, flashes, settings descriptions) follows the active keyset.
- Architecture recommended: translation layer at input boundary with a thin registry (stable command ids, canonical keys), avoiding a ~1,500-line handler rewrite; cost one or two dict lookups per key press, nothing per frame.
- Build plan K0-K10 (decoder, registry, dispatch, display copies, persistence, screen, capture/conflicts, presets on real terminals, words/demo, real-terminal run).

### Open questions (each with recommended answer) [keysets-plan.md:1059-1112]
- "Never left unbound" = the key keeps a meaning on every screen; Moves shared across screens with per-screen override; `K` opens Keys screen (Tools > Keys…); presets Default/Vim/Arrows; plain twins for Ctrl+arrows in Default's window mode (changes Default, so asked); name the host keeping a key (VS Code, tmux, Windows Terminal) only when detected; mouse and chords out of scope; digit ranges fixed; storage in `prefs.json` with unknown entries carried; build after step 1; step 3 uses `N` not `n`; Alt+Z hidden alias of `u` in Default.

### Quality bars [keysets-plan.md:958-966, 1026-1056]
- Bench: `frame` and `refresh` within baseline noise; new `bench.py keys` expected well under 10 µs per key.
- Golden dispatch table and byte-identical render catalog under Default; static scan test that every canonical key compared in a handler is registered.
- Risks: Esc-then-letter read as Alt+letter (`ESC_WAIT` 50 ms) matters more with Alt bindings; ~20 test files pin key text; older frozen copies drop `"keys"`.
