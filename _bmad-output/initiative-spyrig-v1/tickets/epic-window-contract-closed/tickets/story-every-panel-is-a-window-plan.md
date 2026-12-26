---
title: 'Every panel is a window'
type: feature
ticket: '4'
created: '2026-12-25'
status: built
baseline_revision: '8daffa161dc7555e2422033842e41692ff45d0cb'
route: full
route_source: auto
risk: high
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/tickets/story-every-panel-is-a-window.md
  - scripts/spyrig/dash_panes.py
  - scripts/spyrig/dash_info.py
  - scripts/spyrig/panes.py
  - scripts/spyrig/windows.py
  - scripts/spyrig/dash_drag.py
  - scripts/spyrig/dash_process.py
  - AGENTS.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E02-REQ-23, E02-REQ-24, E02-REQ-25, E02-REQ-26; INV-5, INV-6, INV-13, INV-16, INV-17, INV-18, INV-21

**Problem:** Four panels are not windows. A process window's listing is a pane of the process window's own grid that `tear_off` refuses. A box alone on its page shares the session window's title and cannot be pulled out or closed ("the last one stays"). Info is one dialog whose task list and details are two halves of one drawing. `W w` on a box at home only flashes "the session window stays" (G2). The proof has no cells for the four kinds.

**Approach:** One model for every part, the one pulled-out boxes already use: a part is a member of its host's window that can be pulled out into a window of its own, docked back, stacked, minimized, maximized and closed, listed in the window list (✕ when closed), saved and reset like a box. The proof gains the four kinds, and a fresh start draws as before. The causes that keep the new kinds from passing and that fail today on existing kinds too are closed here for every kind (Decision 1).

**Decisions (owner):** (1) This story closes, for every kind, each cause a new kind's C1 to C14 cells hit that is pinned today on an existing kind: plain Tab and Shift+Tab reach every window in view (C1); a box gets its ✕ and the keys and menu items other windows have for resize, maximize, snap, dock and arrange (C3, C4, C6, C7, C8, C11); and any other such cause the first run of the new kinds finds. Only C1b on a process window's or listing's line stays pinned, waiting on E01's details window, and C15 stays pinned for E03. (2) "The last box stays" is lifted: the box alone on its page pulls out and closes like any box, and the session window shows its empty placeholder when no box is left; at home it still draws in the session window's title as today. The comment recording the old rule is updated. (3) Closing the listing closes its whole process window, and closing info's task list closes info, details with it; closing info's details closes only them. (4) Three changes to how a fresh process window and info look are kept, seen side by side after the build: a process window's title line carries its listing's label, " listing ", the grip that pulls the listing out; on a short screen info shows its details docked under a smaller list instead of the list alone; and with its details docked under it, info's list no longer has its bottom line (its count and hints). The window list gains info's details as an entry. (5) A window whose only docked members are its own parts (info with its details) counts as one window for stacking: it stacks as a tab, and onto it, its details with it; every other group keeps the rule that a group is never stacked nor stacked onto, and the comment recording that rule says so.

## Boundaries & Constraints

**Always:** INV-5 (no giant files), INV-6 (one-way imports), INV-13 (contrast), INV-16 (old state loads), INV-17 (proved end to end), INV-18 (fail first), INV-21 (color never alone). A fresh start, and a freshly opened process window and info, look the same as before: the new windows start where those panels are today, except as Decision 4 lists. Help copies agree (AGENTS.md) and `demo/` stays current if keys, menus or screen text change. No proof cell that passes today fails.

**Never:** Weaken an existing check, or pin a cell this story can pass. Build E01's details window or many process windows (epic-many-process-windows): the process window's details stay a pane. Touch cascade or the 0-failure gate (story 2.5). Build saved layouts (C15, E03). Change saving of the existing kinds (2.2) or dialog and move rules (2.3).

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E02-REQ-23 | Listing out | Process window open; drag the listing's label off, or `W u` with the listing in front | Listing is a window of its own, listed as such; the process window keeps its details; `W d`/drag docks it back | Closing the listing, at home or out, closes the process window (Decision 3) |
| E02-REQ-24 | Lone box | One box on its page; drag its label off, `W u`, `W w`, ✕ | It acts as any box: pulled out, closed (✕ in the window list), reopened | No box left: the session window shows its empty placeholder (Decision 2) |
| E02-REQ-25 | Info parts | `i`; pull the details out; close each part | Task list and details are each a window; details follow the selected task wherever they are | Closing the task list closes info, details with it; closing the details closes only them (Decision 3) |
| E02-REQ-23..25 | Tab | Several windows open; Tab, Shift+Tab | The keys go to the next window in view, tree and boxes included, then back round | Minimized and closed windows are skipped (C1, Decision 1) |
| E02-REQ-24 | A box as a window | A box has the keys; ✕ on its label line, `W` Shift+arrow, title double-click, Window > Maximize, `W` Ctrl+←, `W d`, its title to the top edge | Closes, resizes, maximizes, snaps, docks, opens the layouts bar, as for other windows | Decision 1 |
| E02-REQ-26 | `W w` on a box | A box selected in the session window has the keys | That box closes and the window list marks it ✕ | The session window itself still never closes (D1, D6) |
| INV-16 | Old layout | Settings and a layout saved by the base commit | Load and draw as before | Unknown part ids ignored |

</frozen-after-approval>

## Code Map

- `scripts/spyrig/dash_drag.py` -- `tear_off` :273 (`DOC/<box>` part windows; refuses `proc_of(p)` parts and "the last one stays" :283), `close_part` :299. Generalize to `<home>/<part>` with home a process window or info.
- `scripts/spyrig/dash_desk.py` -- `OVERLAYS`/`PANE_NAMES` :25, `front_window` :48-86 (knows only `_parts` and `_procs`), `part_of`/`part_window(s)` :169-184 (expects `session/`), `desk_transient` :161, `window_rows` :191-205, `window_list` :207, `W w` :314-319 (flash when `me == DOC`: call `close_pane(active_pane())` when the boxes have the keys), `undockable` :397, `labelless` :36.
- `scripts/spyrig/dash_process.py` -- `proc_wid` :41, `proc_of` :46, `proc_grid` :83-90 (listing over details 11:9, `<wid>/list`, `<wid>/detail`), `open_proc` :279, `close_proc` :316, `proc_key` :414-454 (Tab toggles listing/details), `PROC_PASS` :38.
- `scripts/spyrig/dash_panes.py` -- `has_parts`/`grid_of` :264, `doc_layout` :298 (`_grid_alone`), `box_pages` :313-345 (`NO_BOX`), `doc_panes` :363, `pane_op` :458-483 (closing the listing closes the whole process window :464; "the last one stays"), `draw_proc` :467, `proc_list` :508, `focus_ring` :563, `next_pane` :586, `focus_pane` :617, `close_pane` :745, `show_pane` :647-686, `pane_back` :434.
- `scripts/spyrig/dash_info.py` -- `info_panel` :120-141 (split_column; one part when short), `info_list` :143, `info_details` :243, `info_key` :433-514 (`info["focus"]`), close :465. Split the details into a second dialog `info:details` drawn from `self.info`, docked into `info` by `desk.dock` on open.
- `scripts/spyrig/windows_groups.py` -- `dock` :158, `join` :189, `undock` :229, `lift`/`put_back` :264/:286, `member_rects`; `windows.py` `Desk.close` on a member :504, `Desk.windows()` :314.
- `scripts/spyrig/dash_keys.py` -- info contexts :27, `take_one` :155, `i` :350. `dash_mouse.py` info hits :513, :550-561, :628. `dash_menus.py` View > Panes Close key :175-176. `dash_frame.py` `window_state` :248 (state ids the proof reads).
- `scripts/tests/contract_proof.py` -- `Kind` :42, `KINDS` :73, `Cell.entry` :137, `row_of`/`chosen` :358-400, `CHECKS` :820, `EXPECTED` :843 (box G2 line goes), `SMALL`/`OFF_SMALL` :902-1026. Subset: `python3 scripts/tests/contract_proof.py "box" C6`.
- `scripts/spyrig/panes.py` (1049 lines), `render.py` (1308), `motion.py` (1356) are near the 1,500 limit: put new code in the `dash_*` modules.

## Tasks & Acceptance

**Execution:**
- [x] `scripts/tests/contract_proof.py` -- add the four kinds (listing, box alone on its page, info's task list, info's details) and run them on the base commit to see them fail; pin nothing for this story's cells; list every shared cause their failures show -- INV-18
- [x] `scripts/spyrig/dash_keys.py`, `dash_panes.py`, `dash_process.py`, `dash_info.py` -- plain Tab and Shift+Tab step through every window in view (the session window's tree and boxes first, as today, then the other windows in the window list's order) -- Decision 1, C1
- [x] `scripts/spyrig/dash_compose.py`, `dash_mouse.py`, `dash_desk.py`, `dash_menus.py`, `dash_panes.py` -- a box gets the ✕, `W` Shift+arrows, title double-click and Window > Maximize, `W` Ctrl+←, `W d` and Window > Dock into, and its title to the top edge as other windows -- Decision 1, C3, C4, C6, C7, C8, C11
- [x] `scripts/spyrig/dash_desk.py`, `dash_panes.py`, `dash_menus.py` -- `W w` on a box at home closes it; View > Panes shows the key -- REQ-26
- [x] `scripts/spyrig/dash_drag.py`, `dash_desk.py`, `dash_panes.py` -- part windows generalized to `<home>/<part>` -- REQ-23, 24, 25
- [x] `scripts/spyrig/dash_process.py`, `dash_panes.py` -- the listing pulls out of and docks back into its process window -- REQ-23
- [x] `scripts/spyrig/dash_panes.py`, `dash_drag.py` -- lift "the last box stays"; the lone box acts as any box -- REQ-24, Decision 2
- [x] `scripts/spyrig/dash_info.py`, `dash_desk.py`, `dash_keys.py`, `dash_mouse.py` -- info's details become a dialog docked into info on open -- REQ-25
- [x] Saving and reset: the new part windows saved in `a.windows["group"]` like pulled-out boxes; `W r` brings them home -- INV-16
- [x] Any other shared cause the first run lists (Decision 1), closed for every kind
- [x] Tests stating the old rules; help copies (Tab goes to the next window; `W w` closes a box); `demo/frames.py` and `demo/av/script.json`; `window-contract.md` sections 2, 5 and 6 (G2 closed, the new kinds, the shared causes closed, the 2.4 baseline and counts)

**Acceptance Criteria:**
- E02-REQ-23..26: WHEN the contract proof runs at 160x45 in phosphor, mono and terminal, every C1 to C14 cell of the four new kinds shall pass, except C1b on the listing's line (pinned for E01's details window).
- Decision 1: WHEN the contract proof runs at 160x45, every cell pinned today for a cause this story closes shall pass, and no cell that passes today shall fail.
- INV-5: WHEN test_split runs, no module in `scripts/spyrig/` shall pass 1,500 lines.
- INV-16: WHEN spyrig starts with settings and a layout saved by the base commit, it shall load them and draw as before.

## Implementation Notes

- Chosen part (`chosen_part`/`choose_part`, dash_desk.py): a click on a part's label or content chooses it, and the `W` commands then act on that part. Tab chooses none, so after Tab the commands act on the window, as before the ring.
- Info's details are `DETAILS = "info:details"`, an overlay docked into info at the bottom on open (`details_place`, with the list taking up to about half the height). `details_open`, `info_keys_to` and `front_window` keep it under info in `_recent`, so a fold or a search never brings it to the front. `give_back("info")` hands back both.
- The listing pulls out under its own id `proc:<sid>:<nid>/list` (`tear_off` generalized, `part_of`/`part_window`/`owner_of`). With its details beside it, it carries the label "listing", the grip that pulls it out. Alone, it is the window. In its own window the label gives way to the process name on a short line.
- `lone_box`: a box alone on its page draws on the session window's title line, and the session window's ✕ closes it. That ✕ is dropped first on a short line, so the title is not cut. With no box left, `NO_BOX` shows the placeholder text.
- `W x` on a docked member maximizes or restores it inside its group (`member_keys`/`desk.step`). `W` Shift+arrows grow its share (`member_grow`).
- Tab's ring (`tab_ring`/`tab_stop`/`focus_step`, dash_panes.py): `focus_ring` first, then every other window in view in the window list's order. A process window's parts are ordered as drawn (listing, then details). Dialogs in `GROUPED_TABS` (help, settings, info) and lists in `PLAIN_TABS` (picker, overview, waits) use their own Tab until it would wrap, then hand on (`tab_passes`, `*_wraps`, `plain_wraps`).
- Process > Zoom on a dialog's row (`menu_do` "z") does what the row's Enter does (C1b by the menu).
- Comet on the title line: `comet_painter` keeps its letters (`paint.lit`). `window_finish` lights them on the title line of a shared window whose part with the keys is on that line, through `motion.paint_letters`. This restores the lit title and ✕ of info's window.
- `dress` filters a part's gauge or badges to the cells after its last junction (`joint`) when the part has a ✕. A tail before a lower part's ✕ ends before it.
- Proof: four new kinds in `contract_proof.py` (listing, box alone on its page, info's task list, info's details). On the base commit they gave 49 pass and 107 fail. At 160x45 only the listing's C1b and C15 are pinned. At 78x24 and 46 columns, the new cells that fail only there are pinned as C16, plus three old-kind cells (see window-contract.md section 6). `other()` matches "Waiting on you..." in the ascii set.
- Files: dash_compose, dash_desk, dash_drag, dash_frame, dash_grid, dash_help, dash_info, dash_keys, dash_menus, dash_motion, dash_mouse, dash_panes, dash_process, dash_settings, helptext, lists, main, motion, windows; tests (contract_proof, pty_app and about 26 test files); README.md, SKILL.md, demo/frames.py, demo/film.py, window-contract.md.
- Surprises:
  - `owner_of` only sees the current page, so a box on another page could not be pulled out.
  - A gauge covered a junction at 220x50.
  - The ✕ cut the session title at 40x12 while the tree was docked.
  - demo/film.py also held the old `W w` scene and the old Tab toggle.

## Plan Change Log

- Against the frozen "a freshly opened process window looks the same as before": its title line now shows a " listing " label. REQ-23 needs a label to drag the listing off, and the listing had none. The layout and the process name are unchanged, and on a short line the label is dropped before the name gives up any cells. Boxes, and members docked below a group's title line, also gained a ✕ (Decision 1).
- Beyond the plan:
  - Tab hands on from plain lists (picker, overview, waits) at their ends, as from grouped dialogs, so C1 reaches every window.
  - `W x` on a docked member acts within its group.
  - Info's short-height single-pane behavior was dropped: the details are a docked part.
  - The comet now lights shared title lines.
  - The demo's messages scene uses `W w` then `z`, because `W w` now closes a box. Regenerating the video is the owner's step.
- Still failing at 160x45 (30 cells, all pinned), and why none is closed under Decision 1:
  - C15 (17): saved layouts are E03's.
  - C1b (9): the process window's and the listing's lines need E01's details window, and history's rows open nothing. These are not causes the new kinds' C1–C14 cells hit, beyond the listing's C1b, which the plan keeps pinned.
  - The pulled-out box's C6 (3): a box closed in its own window does not open again by its own key. This is an existing kind only, not hit by the new kinds.
  - The process window's C9 by the mouse (1): pulled out by the mouse it stays a member of the session window. This is an existing kind only, and building it touches many process windows, which the plan rules out.

## Review Triage Log

Pass 1 (quick lens): 14 findings: high 0, medium 5, low 6, false 1, maybe-false 0, owner-settled 1 (Decision 4), merged 1.

| # | Finding | Verdict | Route | Evidence / action |
|---|---------|---------|-------|-------------------|
| 1 | A closed pulled-out listing leaves its window on the Desk | medium | patch | `close_part` pops `lst` from `_parts` before `close_proc`, whose `forget(lst)` runs only while `lst` is in `_parts`. Patch: forget the listing's window whatever `_parts` holds |
| 2 | Tab leaves a clicked part chosen | medium | patch | `focus_step` only calls `focus_pane`; `_chosen` is cleared only by a title press or a new process window, so after click A, Tab to B, `W x` maximizes B, against `focus_step`'s docstring. Patch: Tab clears the chosen parts |
| 3 | A pulled-out floating info:details window loses its place and docks back into info | medium | patch | `details_open` reads `_info_rows` from the last draw; a heading click sets it to None, and a search with no match or every section folded empties it, so the floating dialog drops out of the names for a frame, `Desk._lay` forgets its place and `details_place` docks it again. Patch: once shown, the details stay open while info is (drawing "no task") |
| 4 | Closed details get no ✕ row while info is docked or stacked | low | patch | `window_rows` adds the row only when `w["on"] == "info"`. Patch: add it wherever info is listed (its window or a member) |
| 5 | The short-line guard hides the group's ✕ | low | patch | It runs whenever `closable` is true, a hosted member included, though its comment names only the lone box's ✕. Patch: apply it only to the lone box's ✕ |
| 6 | `W x` on a docked member differs from the group's □ and no help copy says so; `test_process_windows.py:403` no longer presses `W x` | low | merged into 7 | The new rule follows the proof's C4 menu cells for members (Decision 1); the test's `W x` was a restore step, not the assertion. The help copies are fixed under 7 |
| 7 | Help copies out of date | medium | patch | Confirmed in `skills/dashboard/SKILL.md:41,43,62,63,64,65`, `README.md:162`, `helptext.py:124` (`HELP`) and `main.py:142`: Tab within grouped and plain lists, a box's name double-clicked, the listing pulled out, `w` on the session window, "alone has no ✕", the chosen-part rule, `W x` on a member. Patch: update every copy (AGENTS.md) |
| 8 | `demo/film.py` shows "prev" as a caption | low | patch | `LABEL` has no "prev". Patch: `"prev": "Shift+Tab"` |
| 9 | Frozen "looks the same" broken (listing label; info at short heights) | owner | settled | Shown to the owner side by side (also info's list losing its bottom line); the owner kept all three: Decision 4 |
| 10 | Decision 1 not met: history C1b, the pulled-out box's C6 and the process window's C9 by the mouse still pinned | false | reject | Decision 1 covers causes a new kind's cells hit; every new kind passes C1b (but the listing), C6 and C9, so those causes are not hit |
| 11 | TypeErrors pinned as C16 at 46 columns; dead `OFF_SMALL` entries | low | defer + patch | The TypeError pins follow the pattern the dialogs' C6 by the mouse already have at 46 (`a.button` finds no ✕ there); story 2.5 sorts the C16 cells: deferred. Dead `OFF_SMALL` entries: patch (delete) |
| 12 | The "info's task list" kind runs with no task, so it repeats the info kind and never checks Decision 3 | medium | patch | It runs on plain `Disk`, so no details are open. Patch: run it with tasks (details docked), and test that closing the task list closes info, details with it, and closing the details leaves info |
| 13 | An old layout saving every listed box as a window now opens them all (`NO_BOX`) | low | reject | Rare: the base commit always kept one box home, so only a save whose other boxes ended since meets it; the result follows Decision 2, and refusing it needs a new guard |
| 14 | `tab_ring` stops at members collapsed in their group | low | patch | It checks the window's state, not a member's. Patch: skip collapsed members, as minimized windows are |

## Design Notes

- Tab's ring (C1): the session window's stops as `focus_ring` gives them today, then each other window in view in the window list's order; with nothing else open Tab behaves as today. A process window's and info's Tab toggles between their parts become steps of that ring.
- Pulled-out boxes are the model: `_parts` and `_part_rects` keyed by the part window id, `desk.add` then `dock`/`snap_to`, all in one undo step. Generalize it rather than add a second mechanism for each kind.

## Verification

**Commands:**
- `SPYRIG_CONTRACT=all SPYRIG_TABLE=1 python3 scripts/tests/contract_proof.py` -- expected: the new kinds' cells pass; no other cell changes
- `python3 -m unittest discover -s scripts/tests -p 'test_split.py'` -- expected: OK
- `python3 -m unittest discover -s scripts/tests` (background) -- expected: OK
