---
title: 'Cascade all, and a clean contract proof'
type: feature
ticket: '5'
created: '2026-12-26'
status: built
baseline_revision: 'ba48650fa88f5c4b037b7bd9de577fedbe9b35bd'
route: full
route_source: auto
risk: high
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - scripts/spyrig/windows.py
  - scripts/spyrig/windows_base.py
  - scripts/spyrig/dash_menus.py
  - scripts/spyrig/helptext.py
  - AGENTS.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E02-REQ-27, E02-REQ-28, E02-REQ-29; INV-11, INV-12, INV-14, INV-17, INV-18, INV-22; OKR-1, OKR-2

**Problem:** Cascade moves a docked group as one window, so the tree and docked dialogs never cascade on their own. The contract proof still fails 30 cells at 160x45, 77 at 78x24 and 172 at 46 columns, where the epic asks for 0.

**Approach:** A new command, Cascade all, takes every group apart and lays every window on the screen in one cascade, with `W r` as the way back. Every failing cell is closed at every size, except the 23 that need saved layouts or the details window, which two new stories of this epic build next.

**Decisions (owner):** (1) Cascade all is a second command beside `c`, which stays as it is. (2) Boxes in the session window, a process window's listing and info's details stay in their windows; pulled-out ones cascade as windows. (3) All 30 cells failing at 160x45 are to be fixed, in stages: this story fixes 7 (a closed pulled-out box reopens as its own window where it was; a history row selects, then opens its process; a process window pulls out by the mouse). The other 23 (C15 17, C1b on the process window and the listing 6) stay listed as failing, never skipped, until new stories in this epic build saved layouts and the details window; the epic does not close before 0 failing checks. (4) Every cell that fails only at 78x24 or 46 columns is fixed here.

## Boundaries & Constraints

**Always:** INV-11 (help copies agree), INV-12 (demo current), INV-14 (motion can stop), INV-17 (proved end to end), INV-18 (fail first), INV-22 (performance gate). The window with the keys ends in front and keeps them. Minimized and closed windows stay as they are. No proof cell that passes today fails.

**Never:** Add an undo of cascade's own, change `z`, or change what `c` does. Build saved layouts or the details window here (the two stories to come), or many process windows (epic-many-process-windows). Weaken a check or add a skip to make a cell pass: a cell with no physical room at a size goes back to the owner.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E02-REQ-27 | Everything open | Tree docked, help docked, settings floating; `W C`, or Window > Cascade all | Session window, tree, help and settings each float, in no group, each title line visible | Small area: the offsets wrap, as today |
| E02-REQ-27 | Process beside the tree | A process stands in for the boxes; `W C` | Session window, tree and process window are three cascaded windows, the boxes back in the session window | - |
| E02-REQ-27 | Cascade unchanged | Help docked in the session window; `W c` | The group cascades whole, as today | - |
| E02-REQ-28 | Back | `W r` after `W C` | Default layout in one step: tree docked left, session window filling the workspace, dialogs centered, process windows maximized | - |
| E02-REQ-28 | Undo | `W z` after `W C` | The arrangement before it, groups included, as `z` works today | - |
| E02-REQ-29 | Box reopened | A pulled-out box closed, then its window list entry clicked | Its own window again, where it was | `W r` still brings it home |
| E02-REQ-29 | History row | Click a row, then Enter, a double-click or Process > Zoom | The row is selected, then its process's window opens | A row with no process: a message, nothing opens |
| E02-REQ-29 | Window list cut short | Click the `+N` at its end | The Window menu opens on its list of every window | - |
| E02-REQ-29 | Proof | All sizes and themes | Only the 23 cells above fail (22 at 46 columns, where the tree is hidden) | - |
| INV-22 | Bench | Every window cascaded, busy fixture | Median 5 ms or less, p99 under 40 ms | - |

</frozen-after-approval>

## Code Map

- `scripts/spyrig/windows.py` -- `Desk.command` `"c"`: geometry, order and wrap to share with `C`; `"r"`; `_undo` leaves floating dialogs where they are.
- `scripts/spyrig/windows_groups.py` -- `_ungroup` (hands a group on, drops a stand-in), `undock` (one undo step each, so `C` ungroups under one snapshot).
- `scripts/spyrig/windows_base.py` -- `COMMANDS` feeds the keys row and help; `dash_menus.py` -- `WINDOW_ITEMS`, `window_enabled`.
- `scripts/spyrig/dash_desk.py` -- `window_key`, `part_home` (info's details stay with info), `details_place`, `window_list` (the `+N` has no click today).
- `scripts/spyrig/dash_sidebar.py` -- `tree_place` docks a tree nobody placed: a cascaded tree must count as placed; `tree_where` saves it.
- `scripts/spyrig/dash_drag.py` -- `close_part` sends a closed pulled-out box home; `dash_panes.py` `_show_pane` reopens it there (3 cells); the label drag near `undock(m, d["rect"])` (process window C9, 1 cell).
- `scripts/spyrig/dash_views.py` `timeline_*`, `timeline.py` `Event` (no process id), `dash_mouse.py` overlay hits -- history has no cursor (3 cells).
- `scripts/spyrig/windows_drag.py` -- `_loose`: 3/5 of 78 columns is 46, which hides the docked tree; the layouts bar at 46 columns.
- `scripts/tests/contract_proof.py` -- proof faults seen at small sizes: `panes_menu` expects a submenu to the right (it is drawn to the left when there is no room); `menu_item` misses a label cut with `…`; `window_list` cannot reach entries behind `+N`; `a.button` finds no ✕ on a cut title (TypeError). `EXPECTED`, `SMALL`, `OFF_SMALL`.
- Run with `PYTHONUSERBASE=$HOME/.local`: the test app gets a temporary HOME, which hides a `rich` in the user site folder. Run the five looks side by side; rerun an unexpected failure alone before counting it.

## Tasks & Acceptance

**Execution:**
- [x] `scripts/tests/contract_proof.py`, `test_windows.py`, `test_window_menus.py`, `test_interactions.py` -- Cascade all and the way back, by keys and menu, seen failing on the base commit -- INV-18
- [x] `scripts/spyrig/windows_base.py`, `windows.py`, `windows_groups.py`, `dash_desk.py`, `dash_sidebar.py`, `dash_menus.py` -- the command `C` and Window > Cascade all -- REQ-27, REQ-28
- [x] `scripts/spyrig/dash_drag.py`, `dash_panes.py` -- a pulled-out box reopens in its own window; a process window pulls out by the mouse -- REQ-29
- [x] `scripts/spyrig/timeline.py`, `dash_views.py`, `dash_mouse.py`, `dash_menus.py` -- history rows select and open -- REQ-29
- [x] `scripts/tests/contract_proof.py` -- fix the proof's own faults at small sizes, then rerun to see which failures are the app's -- REQ-29
- [x] `scripts/spyrig/dash_desk.py`, `dash_mouse.py`, `windows_drag.py` and what that rerun names -- close the app's gaps at small sizes -- REQ-29
- [x] `scripts/tests/contract_proof.py` -- `EXPECTED` holds only the 23; `SMALL` is empty -- REQ-29
- [x] `scripts/tests/bench.py` -- a cascaded frame case with p99 -- INV-22
- [x] Every help copy, `demo/`, `window-contract.md` (C11, section 5's cascade, counts) -- INV-11, INV-12
- [ ] `tickets.py note` on this story: Sofia adds the saved layouts and details window stories to this epic

**Acceptance Criteria:**
- E02-REQ-29: WHEN the contract proof runs at every size and theme, no cell shall fail but the 23 of Decision 3. (0 failing checks is reached on the epic's final commit, after the two stories to come.)
- INV-18: WHEN the new checks run on the base commit, they shall fail.
- INV-22: WHEN the bench runs with every window cascaded, the frame shall stay within OKR-2 Passable.

## Implementation Notes

- `C` takes every group and stack apart (`take_apart`), then runs `c`'s own layout (`_cascade`), under one undo step. `W z` after it also brings floating dialogs back where they were: the step says which.
- A box pulled out and closed keeps its place in memory only; after a restart it opens at home, as before.
- A docked process window's name (its listing's label) drags the whole window out. On a window of its own the same label still pulls out the listing alone; docked, that is `W u`.
- History is a plain list now: the wheel and the arrows move its selection, Tab goes on to the next window.
- Gaps of the app closed at 78x24 and 46 columns: `window-contract.md`, section 6, lists them. New behavior among them: Ctrl+← and Ctrl+→ on a box or a listing with no room at that side take it to that edge of the frame as a window of its own; a lone box's ✕ is on its title line in any window of 46 columns or more (story 2.4 left it out of any short line, and clicks there hit the wrong button).
- Found on the way: a listing pulled out was lost at a restart (its process window came back empty); fixed.
- The proof: `SMALL` is empty, `EXPECTED` holds the 23. For a docked member C11 also reads its group's rect ("a docked group is one window"), and the tree at its least width is resized wider, not narrower.
- Bench: `frame.cascade5` (session window, tree, a process window, help, settings) and `frame.cascade7` (history, and info with its details, too), median and p99.
- `tickets.py note` refused the note for this story, since it has a plan. For Sofia: two stories to add to this epic, saved layouts (C15, 17 cells) and the details window (C1b on the process window and the listing, 6 cells).
- **Accepted by the owner after review:** (1) seven cascaded windows may pass INV-22's 5 ms median in this story (5.7 ms, p99 21 ms; five windows 4.7 ms, the busy frame 2.0 ms): each window costs about 0.5 ms to draw, under `c` too. (2) A lone box's ✕ shows in any window of 46 columns or more, the title cut for it, in place of story 2.4's rule that left it out of a short line.

## Plan Change Log

## Review Triage Log

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | Letters `k`, `j`, `G`, `<` are lost while typing in history's `/` search | medium | patch | Reproduced: typing `task<G` leaves `tas`; the session list, which passes the raw key, keeps `task`. `timeline_key` runs `scroll_key` before the search sees the key. |
| 2 | Ctrl+← on a maximized box already at that side tears it out of the session window | medium | patch | Reproduced at 160x45: `b1` docked left, maximized, then Ctrl+← gives the part window `session/b1`. `part_to_edge` reads the maximized layout, so its "there already" test never holds. |
| 3 | A question on a box closed in its own window brings it back out of sight | medium | patch | Reproduced: minimized then closed, `part_back` leaves the window `min` and not drawn; behind a maximized session window it stays behind. `reopen_waiting` never raises it. |
| 4 | README does not say history's rows select and open | medium | patch | Confirmed: README's one mention of history is its search row. INV-11 names every help copy. |
| 5 | C11 also passes when only the group's rect changes | false | reject | The group did move, and the contract's section 1, approved by the owner before this story, says "a docked group is one window". The undo half compares both rects, so it is stricter. Reported to the owner all the same. |
| 6 | The `tickets.py note` task is open | false | reject | About this plan file, not a defect in the code: the tool refuses a note on a ticket that has a plan. Reported to the owner. |

## Design Notes

- `C` is `c` with one step before it: under a single snapshot, every group is taken apart, then `c`'s own layout runs over the windows that result. No second layout routine.
- Key `C`: free in window mode, and paired with `c` as `M` is with `m`.
- Stacked tabs come apart too: each is a window.

## Verification

**Commands:**
- `PYTHONUSERBASE=$HOME/.local SPYRIG_CONTRACT=all python3 scripts/tests/contract_proof.py` -- expected: 23 fail at 160x45 and 78x24, 22 at 46 columns, all of them Decision 3's
- `python3 scripts/tests/bench.py` -- expected: within OKR-2 Passable
- `PYTHONUSERBASE=$HOME/.local python3 -m unittest discover -s scripts/tests` (background) -- expected: OK
