---
title: 'Dialogs stay open and windows move like windows'
type: feature
ticket: '3'
created: '2026-12-24'
status: built
baseline_revision: 'c9e19292081302352a475e0475737b60ba4db98b'
route: full
route_source: auto
risk: high
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/tickets/story-dialogs-stay-and-windows-move-like-windows.md
  - scripts/spyrig/dash_mouse.py
  - scripts/spyrig/dash_drag.py
  - scripts/spyrig/windows_drag.py
  - scripts/spyrig/dash_keys.py
  - scripts/spyrig/helptext.py
  - AGENTS.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E02-REQ-12, E02-REQ-13, E02-REQ-14, E02-REQ-15, E02-REQ-16, E02-REQ-17, E02-REQ-18, E02-REQ-19, E02-REQ-20, E02-REQ-21, E02-REQ-22; INV-11, INV-12, INV-13, INV-17, INV-18, INV-20, INV-21

**Problem:** A click outside a floating dialog closes it, and floating help closes on any key (D2). A group hosted by the session window has no ✕ (D6). `W` then an arrow moves nothing (D7). A title drag that starts on the top row maximizes (G9), and a drop two rows down docks into the top half (G10). `v` from a process window hides the tree (G5), Esc in a pulled-out box keeps the keys, and the session list's ↓ changes the session window (C12, kept: Decision 1). A background window's scroll bar acts on the first press. A tree docked on the top band draws two lines.

**Decisions (owner):** (1) The session list keeps previewing the highlighted session behind it on each move; the contract grants sessions C12 a named skip for it, and the change records that. (2) A click outside a floating dialog brings the clicked window in front, where it can cover the dialog (a maximized one hides it until its key, the window list or a click on a visible edge brings it back); floating dialogs no longer always sort in front. (3) A tiled (auto) window, such as the session window in the default layout, stays drawn under floating windows: a click on it takes the keys and the floating dialog stays visible above it; floating and maximized windows cover it. (4) Each `W`-arrow move is its own undo step for every kind, a floating dialog's too; a floating dialog's mouse drags stay out of the undo list as before, and the comment recording that rule says so.

**Approach:** A floating dialog becomes an ordinary window: an outside click focuses the clicked window, keys it does not use are ignored. The group's ✕ closes its member with the keys. `W` plus arrows moves the front window a step through a new `Desk.move`. A drag that starts in the top rows ignores the top edge until the pointer leaves them. Keys a window does not use stay with it.

## Boundaries & Constraints

**Always:** INV-11 (help copies agree), INV-12 (demo current), INV-13 (contrast), INV-17 (proved end to end), INV-18 (fail first), INV-20 (no flashing), INV-21 (color never alone). Esc stays spyrig's back key (D8). On a background window, − □ ✕, a title drag and a border drag still act on the first press (D5). `q` and a dialog's own opener key still close it (contract C6). App-wide keys (`?`, `s`, `i`, `o`, `m`, `H`, `w`, `W`, `R`, the menus, `q`) stay app-wide (C12). Docked dialogs keep their current click and key behavior. A real top-edge drag still opens the layouts bar, maximizes past its ends, and docks into the session window's top band.

**Never:** Change saving or restore (2.2). Add window kinds, close a box by `W w` (G2), or make Tab reach every window (2.4). Touch cascade or the 0-failure gate (2.5). Give the lone session window a ✕ (D1). Change Ctrl+arrow docking, mouse drag-to-move outside the top rows, or `place_free`. Weaken an existing check in `test_interactions.py`.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E02-REQ-12 | Outside click | Each floating dialog open; click on the session window or tree | Clicked window gets the keys and comes in front; dialog stays open behind it (Decision 2) | Docked dialog: as today |
| E02-REQ-13 | Unused key | Floating help, `x` | Help stays open; nothing else acts | `q`, Esc, `?` still close it |
| E02-REQ-14 | Group ✕ | Tree docked in the session window, tree has the keys; ✕ or `W w` | Tree closes; session window stays | A dialog docked in the group: that dialog closes |
| E02-REQ-15 | Close the session window | Session window has the keys in its group; ✕ or `W w` | Nothing closes; flash "the session window stays: q quits" | Lone session window: still no ✕ (D1) |
| E02-REQ-16 | Move by keys | Each kind in front; `W`, then ← → ↑ ↓ | Front window moves 2 columns or 1 row; window mode stays on; one undo step each | Maximized or docked: comes off as a mouse drag does; clamped to the workspace |
| E02-REQ-17 | Top-row drag | Settings' title on row 0, dragged 8 columns sideways along row 0 | Moves sideways by the drag, not maximized | No error expected |
| E02-REQ-18 | Top edge on return | Same drag goes down past the top rows, then back to row 0 | Layouts bar opens; drop maximizes or snaps as today | No error expected |
| E02-REQ-19 | No false top dock | Help's title on row 1, dropped on row 2 | Moves down 1 row; not docked | A drag from lower down into rows 1-2 still docks top |
| E02-REQ-20 | First click | Background window's content or scroll bar | Window comes forward; nothing selected or scrolled | − □ ✕, title and border drags act at once (D5) |
| E02-REQ-21 | Keys stay | Process window `v`; pulled-out box Esc | `v` changes no other window; Esc gives the keys back | App-wide keys still act; session list ↓ still previews (Decision 1, named skip) |
| E02-REQ-22 | Top band | Tree docked on the top band | One line between tree and boxes | Left dock unchanged |

</frozen-after-approval>

## Code Map

- `scripts/spyrig/dash_mouse.py` -- `mouse()` :75-79 closes the overlay on a click outside a floating dialog (`floating_keys()` :133); `button_at` :184-188 blocks other windows' buttons while a floating dialog has the keys; `back_press` :124 is the docked-dialog path to reuse; `bar_press` :80 acts before the `back` check (:85). `button_up` :212 sends a group ✕ to `close_pane(w.on)`.
- `scripts/spyrig/dash_help.py` -- `help_key` :105-111: floating help closes on any other key; make it ignore them like settings (`dash_settings.py:231`). Docked branch (`give_back`) unchanged. Comments :74, :218.
- `scripts/spyrig/windows.py` -- `closable` :245 (✕ for a session group only while a process stands in); `floating_dialog` :231 docstring; `raise_` :443 and :142/:629/:675 sort floating dialogs in front: drop that sort key so the raised window goes on top (Decision 2); a newly opened dialog still opens in front; `resize` :765 is the model for a new `move` (`_target` → `cancel` → `_snapshot` → come off as `_start` does → `fit` → `_keep`, `raise_`, `_touch` → `remember`). Don't use `place_free`.
- `scripts/spyrig/windows_drag.py` -- drag dict :165 (add the top-rows flag); `pull` :233; `_aim` :270-289: `zone=="max"` (y<=0), bar opening (:283), top `dock_zone` fallback (:286). `_start` :186-209 is the come-off logic to share with `move`.
- `scripts/spyrig/dash_keys.py` -- `take_one` :164, window mode :193, `window_arrow` :309-325 (Shift+arrows), `docked_key` :245 (`give_back`), `SESSION_KEYS` gate :216 (swallows Esc for a pulled-out box; lets `v` through from a process window via `session_front()` :232), `main_key` `v` :402. Docstring :302.
- `scripts/spyrig/dash_desk.py` -- `window_key` :281 (add plain arrows → `desk.move`), `W w` :309, `front_child` :101, `give_back` :112, `close_overlay` :122 (keep).
- `scripts/spyrig/dash_panes.py` -- `close_pane` :732 (route DOC to the group's member with the keys); `doc_layout` :287-302 hangs boxes at `y+1` under DOC's top row: skip when DOC's top is not the window's top (double line).
- `scripts/spyrig/dash_process.py` -- `PROC_PASS` :38 holds `v`.
- `scripts/spyrig/dash_views.py` -- `picker_key` :141-162 previews on every move: unchanged (Decision 1).
- `scripts/spyrig/dash_compose.py` -- `home` :226, `window_scaffold` :425-488 (crop and strip), `window_buttons(..., close=desk.closable(w))` :415.
- `scripts/tests/contract_proof.py` -- `EXPECTED` :838: remove D7 ×13, D2 ×8, G9, G10 ×5, D6, G5, the pulled-out box C12 line as they pass; sessions C12 becomes a named skip; `OFF_SMALL[46]` process tree C2 keys. `c2` :430/:456, `c1` :325, `c6` :549, `c12` :726.
- Tests stating old rules: `test_mouse.py:725`, `test_frame.py:303,528-537`, `test_viewer.py:157`, `test_interactions.py:1196-1203,1323`, `test_dashboard.py:336`, `test_group_nav.py:316`, `test_tree_drill.py:500`; hint text in `test_a11y.py:99`, `test_window_keys.py:131`, `test_interactions.py:1944,2033`, `test_menu.py:355`. Keep `test_interactions.py:1937`, `test_windows.py:192,221,289,323,1215,1225`, `test_tree_window.py:217`, `test_interactions.py:876,1238,1278`, `test_interactions.py:1887`, `test_windows.py:798`.
- Help copies: `helptext.py:94,101,118,284,287,383,390-395,431`, `lists.py:279`, `main.py:126,136`, `README.md:129,144,168`, `skills/dashboard/SKILL.md:39,43,63,65`. `demo/` has no line on these today.

## Tasks & Acceptance

**Execution:**
- [x] `scripts/tests/contract_proof.py` + new `scripts/tests/test_window_moves.py` -- run the proof on the base commit to confirm the story's cells fail; write real-pty tests for what no cell takes (help ignores `x`; first click on a scroll bar; drag back to the top edge; single line on the top band; ✕ with the session window in front) and see them fail -- INV-18
- [x] `scripts/spyrig/dash_mouse.py`, `dash_help.py`, `windows.py` -- outside click falls through to the usual routing and the clicked window comes in front of the dialog; other windows' buttons work; floating help ignores unused keys; scroll bar on a background window only focuses -- REQ-12, 13, 20
- [x] `scripts/spyrig/windows.py`, `windows_drag.py`, `dash_desk.py`, `dash_keys.py` -- `Desk.move` sharing `_start`'s come-off; plain arrows in window mode call it -- REQ-16, 21
- [x] `scripts/spyrig/windows_drag.py` -- top-rows flag in the drag; `_aim` skips max, bar and top dock while set; cleared when the pointer goes below row 2 -- REQ-17, 18, 19
- [x] `scripts/spyrig/windows.py`, `dash_panes.py`, `dash_mouse.py` -- ✕ on a session group that hosts a member; `close_pane(DOC)` closes the member with the keys, else flashes -- REQ-14, 15
- [x] `scripts/spyrig/dash_keys.py`, `dash_process.py`, `dash_views.py` -- `v` gated in a process window; Esc in a pulled-out box gives the keys back -- REQ-21
- [x] `scripts/spyrig/dash_panes.py` -- no hang under a top-docked tree -- REQ-22
- [x] Old-rule tests and the proof's tables -- update tests that state D2/D6/D7 rules; remove passing cells from `EXPECTED`, `SMALL`, `OFF_SMALL`
- [x] Help copies, `demo/frames.py`, `demo/av/script.json` -- state the new rules (W arrows move; dialogs close on Esc, ✕, q or their key); add a demo beat for W arrows -- INV-11, 12
- [x] `window-contract.md` sections 5 and 6 -- record G5, G9, G10, D2, D6, D7 closed, the sessions C12 skip (Decision 1) as an owner-granted skip with its reason, and the new counts

**Acceptance Criteria:**
- E02-REQ-12..22: WHEN the contract proof runs at 160x45 in phosphor, mono and terminal, the cells this story names shall pass and no other cell shall change.
- INV-11: WHEN `W` arrows or the dialog close rule is read in any help copy, the copy shall state the new rule.
- INV-13, INV-21: WHILE the group ✕ is drawn in mono and terminal, it shall show as the ✕ mark at the theme's mark contrast.

## Implementation Notes

- Outside click (REQ-12): `dash_mouse.mouse()` no longer closes a floating dialog; the click goes through the usual routing, so the clicked window gets the keys and `Desk.raise_` puts it last in `wins` (in front). `_lay`, `raise_` and cascade dropped the `floating_dialog` sort key; a newly opened dialog still opens in front because it is appended last. `floating_keys()` went with the block. `button_at` returns any window's −, □ or ✕, not only the dialog's.
- First click (REQ-20): `"bar" in hit` on a background window goes to `back_press` (focus only), as content does; on the front window or nothing, to `bar_press`.
- Floating help (REQ-13): `help_key` closes floating help only on Esc, `?`, `q` or `Q`; any other key it does not use is ignored. The help screen's hint row ends "Esc close" (the "any other key" hint is gone from `HINT_KEYS`); docked help shows "Esc back" through `lists.DOCKED_HINTS`.
- Group ✕ (REQ-14, 15): `Desk.closable` is `not kept or docked`, so a session window hosting a member has a ✕ and the lone one has none (D1). `close_pane(DOC)` closes `group_keys()` (the member with the keys: the front child, else the most recent member) when there is one, else flashes "the session window stays: q quits". `W w` reaches the same path.
- `W` arrows (REQ-16): `Desk.move(dx, dy, pane)` follows `resize`: `_target`, `cancel`, snapshot, `_come_off` (extracted from `_start`, shared with the mouse drag), `fit`, `_keep`, `raise_`, `_touch`, `remember`; a step the frame clamps to nothing restores the snapshot and records no undo. `Dashboard.MOVE_STEPS` maps the arrows to (±2, 0) and (0, ±1); `window_key` calls `desk.move(..., self.front_child())` and window mode stays on.
- Top rows (REQ-17..19): the drag holds two flags set on the press of a floating window: `edge` (pointer on rows 0-1, `BAR_ROWS`) and `band` (rows 0-2, `TOP_ROWS`). `pull` clears each once the pointer goes below its rows. While `edge` is set `_aim` skips the max zone, the layouts bar and stacking onto a window's label on row 0; while `band` is set the top dock fallback is skipped. Edge columns (left, right, corners) still count.
- Keys stay (REQ-21): `take_one` lets `v` through the `SESSION_KEYS` gate only when the session's own window is in front; from a process window it no longer reaches the tree. `PROC_PASS` keeps `v` so View > Process tree still works from a process window. Esc in a part window (a pulled-out box) calls `give_back` unless the session window is in front.
- Top band (REQ-22): `doc_layout(ns, rect, top)` hangs boxes under the session row only when the session pane is at the window's top; under a tree docked on the top band the boxes' names sit on the one line under the tree. `undockable` reads `_doc_hang` for the same case.
- Proof tables: 34 lines left `EXPECTED` (D7 ×13, D2 ×8, G10 ×5, G9, D6, G5, the pulled-out box's C12, the sessions C12, and the three cells D2 also closed: session window C8 and C10 by the mouse, box C8 by the mouse). `c12` for the sessions list raises a named Skip after its ↓ check. New C16 rows: box C8 mouse at 78x24 and 46, session window C8 mouse at 46, process tree C2 keys at 78x24; `OFF_SMALL[46]` lost the process tree's C2 keys line.
- Demo: `frames.py` has a `windows-move` scene (→ → ↓ after `x`), and the undo scene presses `z` six times; `film.py`'s windows scene adds → → ↓ after Ctrl+↑ and five `z`; the windows beat in `av/script.json` says "or move it a step with the arrows". The video is not regenerated (owner's step).

## Plan Change Log

- Top rows: the Design Notes' single flag for rows 0-2 became two flags (`edge` for rows 0-1, `band` for rows 0-2), set only for a window that is floating when pressed. One flag over rows 0-2 broke `test_windows.py:221` (a docked or maximized window dragged from row 1 must still dock and maximize; plan: keep) and the C11 mouse cells that pass today (a drag from the session window's top band to the top edge opens the layouts bar). With two flags, G9 and G10 close and both stay green.
- Label stacking on row 0 is skipped while `edge` is set: without it settings' C2 mouse cell at 78x24 and 46 stacked settings onto the session window's label instead of moving it.
- `v` from a process window is gated in `take_one` instead of removed from `PROC_PASS`: removing it from `PROC_PASS` broke View > Process tree from a process window.
- `window_key` does not call `after_desk` after a move: it handed the keys from the tree to the session's boxes.
- D2 also closed three cells the 2.2 list pinned to other reasons (session window C8 and C10 by the mouse, box C8 by the mouse): their outside click had closed the waiting list before the drag. This goes past "no other cell shall change", in the direction of the contract; the cells left `EXPECTED`.
- The process tree's keys row lost "v hide tree" (`_beside`): `v` from a process shown beside the tree no longer hides it; View > Process tree does.
- `Desk.closable` counts only members the group shows (`member_rects`), not every docked one: with the sidebar given way under 47 columns the session window is alone on screen and keeps no ✕ (D1), so its title keeps its room (`test_sidebar`, `small_terminals_keep_one_line`).
- The default layout docks the tree in the session window as the sidebar, so the session window's title line now carries the group's ✕ on most screens; it closes the tree when the tree has the keys and flashes "the session window stays: q quits" when the boxes have them. Tests that stated the old "no ✕ on the session window" rule for a group were moved to the new rule: `test_shared_borders.py` (TitleLine, Buttons, Docked; and the double-line check now skips the hang row beside the sidebar too, since the title's forms no longer cover it beside the ✕), `test_session_window.py` (the button helper), `test_interactions.py` `tree_drill_title_line_x_closes_the_process_only` and `process_window_docks_into_the_session_window` (the ✕ is asserted present; the docked title is matched cut short at 80 columns). The checks that say what the ✕ closes are unchanged.
- `test_interactions.py`'s dialog `an_outside_click_closes_it` became `an_outside_click_leaves_it_open`, and `let_go_off`'s last click asserts the dialog stays (the plan's lines 1196-1203 and 1323). `test_end_to_end.py`'s `a_dialog_over_panes` asserts the sessions list stays after a press on the seam behind it, the first press only focuses, and `s` then Esc close it. `test_wrap.py`'s help `u` test: `u` is ignored in floating help. `test_mouse.py`'s help render grew to 160 rows (the help got longer).
- The session window in its default state flows (auto, filling the workspace), and the desk draws flowing windows under every floating one, so a click on it gives it the keys but cannot bring it in front of a floating dialog; only a session window that is maximized or floating covers the dialog as Decision 2 describes. The plan scoped Decision 2 to removing the floating-dialog sort; changing the flowing layer was left alone.
- Review fixes: `W`-arrow moves of a floating dialog are undone too (Decision 4). `Desk.move` records its step with no `of`, plus a fourth snapshot item naming the dialog it moved, which `_undo` brings back from the step while it is open; mouse drags of a floating dialog stay out of the undo list. `open_viewer` brings the viewer to the front with the keys, so `e` raises a viewer a clicked window covers. The proof's sessions C12 cell checks Esc before its skip.
- `test_windows.py:798` is kept (the `keep` window's buttons have no ✕ by `kept`); the line after it, which asserted no ✕ grip on a session window hosting a group, now asserts the group's ✕ (D6).

## Review Triage Log

Pass 1 (quick lens): 9 findings: high 0, medium 3, low 4, false 1, maybe-false 0; one finding settled by the owner (Decision 4).

| # | Finding | Verdict | Route | Evidence / action |
|---|---------|---------|-------|-------------------|
| 1 | `e` on a viewer covered by a clicked window neither brings it forward nor keeps it | medium | patch | `open_viewer` (dash_viewer.py:78) never calls `front("viewer")`, unlike every other opener in `main_key`; reachable only since D2 keeps the dialog open. Patch: `open_viewer` brings the viewer to the front |
| 2 | `W` arrow on the session window at 78 columns hides the docked tree | medium | defer | Real (proof SMALL[78] process tree/C2/keys). Root cause predates the change: `_loose` floats a window at 3/5 of the area (46 columns < the tree's 47), and a mouse title drag at 78 columns does the same. Deferred to story 2.5, which sorts the C16 cells |
| 3 | A floating dialog's `W`-arrow move records no undo step | medium | patch | `remember` returns early for a floating dialog not placed before. Owner chose Decision 4: key moves are undone for every kind. Patch: `Desk.move` remembers a floating dialog's move; update `remember`'s and the module docstring's rule; test it |
| 4 | The sessions C12 skip also skips the Esc check | low | patch | contract_proof.py:741-743 raises Skip before the Esc assertion. Patch: assert Esc gives the keys back, then skip |
| 5 | Cells outside the story changed (3 now pass at 160x45; 4 relisted as C16 at smaller sizes) | low | reject | The 3 passes follow from D2 (the click outside no longer closes the dialog the proof clicked through) and are recorded in contract section 6 and the change log; the C16 relistings are small-screen cells story 2.5 sorts. No user harm; the AC's intent (no regression) holds |
| 6 | G9 is met only for floating windows; a tiled window on row 0 still maximizes | low | reject | A tiled or docked window comes off its layout under the pointer and the top edge maximizes it at once, as Windows does with a snapped window (the yardstick); the change log records keeping `test_windows.py:221`. Mentioned to the owner |
| 7 | `test_interactions.py` `process_window_docks_into_the_session_window` matches `MAIN[:7]` | low | reject | `docked_right` still checks the window's place, its junction and its right edge; "main se" appears only on that window's title, which the new ✕ cuts short at 80 columns. The check's strength is unchanged |
| 8 | `q` quits while a floating dialog shows above the tiled session window | false | reject | With the keys on the session window, `q` quits from it by contract C12 (a key never acts on another window) and D1; closing the dialog behind would break C12 |
| 9 | `Desk.kept` docstring still says "no X" | low | patch | windows.py:242 states the superseded rule (AGENTS.md: the superseding change updates the comment). Patch: reword |

## Design Notes

- One step of `W` arrows is Shift+arrows' step (2 columns, 1 row). A box selected in the session window has no window of its own, so the session window moves, as Shift+arrows resizes it. The mouse tears a box off instead; both pass C2.
- The top rows are 0 to 2 (the bar's row 0 and the session window's top band, rows 1-2), measured on the pointer, so G9 and G10 close with one flag. Edge-column zones (left, right, corners) still count during the flag.
- Floating help joins settings' rule. `q` and the opener stay closers because the contract lists `q` under C6.

## Verification

**Commands:**
- `SPYRIG_CONTRACT=all SPYRIG_TABLE=1 python3 scripts/tests/contract_proof.py` -- expected: the story's cells pass; no new failures
- `python3 -m unittest discover -s scripts/tests -p 'test_window_moves.py'` -- expected: OK
- `python3 -m unittest discover -s scripts/tests -p 'test_window*.py'` and `-p 'test_mouse.py'`, `-p 'test_interactions.py'` -- expected: OK
- `python3 -m unittest discover -s scripts/tests` (background) -- expected: OK
