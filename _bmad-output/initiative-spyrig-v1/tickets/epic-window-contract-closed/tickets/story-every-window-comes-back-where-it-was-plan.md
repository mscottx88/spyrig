---
title: 'Every window comes back where it was'
type: feature
ticket: '2'
created: '2026-12-24'
status: built
baseline_revision: 'd0e8966a93a3329355a5ffc30fcc7224ecb8ce17'
route: full
route_source: auto
risk: medium
review: ''
review_source: ''
lenses_ran: []
review_loop_iteration: 0
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/tickets/story-every-window-comes-back-where-it-was.md
  - scripts/spyrig/windows_groups.py
  - scripts/spyrig/dash_desk.py
  - scripts/spyrig/dash_viewer.py
  - scripts/spyrig/prefs.py
  - AGENTS.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E02-REQ-06, E02-REQ-07, E02-REQ-08, E02-REQ-09, E02-REQ-10, E02-REQ-11; INV-9, INV-16, INV-17, INV-18

**Problem:** A docked dialog reopens floating (G4), a pulled-out box and the viewer are lost at a restart (G7, D3), `W r` leaves a process window restored (G8), and restoring a minimized group from a box's window-list entry drops the process standing in for the boxes (G3).

**Approach:** A docked dialog closed keeps its place like any pane; the saved layout gains pulled-out boxes, open process windows and the docked viewer with its file; reset maximizes open process windows; a restore of a minimized group restores it whole before any box is chosen.

**Decisions (owner):** (1) The viewer comes back after a restart only when it was docked, like every other dialog; a floating viewer does not. (2) This story also remembers open process windows across a restart (the proof's process window C13 cell), though no E02 requirement names it.

## Boundaries & Constraints

**Always:** INV-9 (clean exit), INV-16 (old state loads), INV-17 (proved end to end), INV-18 (fail first). A fresh start's default layout looks as before. A floating dialog still forgets its place when closed. A closed dialog is never saved as open: it does not reopen at the next start.

**Never:** Change dialogs' click-outside or key behavior (2.3). Add window kinds (2.4). Change cascade or the 0-failure gate (2.5). Save a floating viewer. Weaken an existing check in `test_interactions.py`.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E02-REQ-06 | Viewer docked, restart | Viewer on a log, docked left, quit by ✕ | Viewer open on that file, docked left, same rect | Saved file gone: viewer not opened, nothing raised |
| E02-REQ-07 | Dialog at an edge, restart | Each dialog docked left | Same edge, same rect | No error expected |
| E02-REQ-08 | Pulled-out box, restart | Box pulled out, docked left | Its window back, docked left, its box not tiled | Box's process not listed: no window, nothing raised |
| E02-REQ-09 | Docked dialog closed, reopened | Docked at an edge or into the session window; closed by ✕, `W w`, menu or its key | Opens where it was docked | Floating one: opens centered as before |
| E02-REQ-10 | Group restore | Tree shown, process beside it, `W m`, then any entry of the group clicked | Session window, tree and process all back | No error expected |
| Decision 2 | Process window, restart | Process window open, docked left (or maximized), quit by ✕ | Back on the same process, same state and rect | Its process not listed in this session: not opened, nothing raised |
| E02-REQ-11 | Reset | Process window open, `W r` or Window > Reset | Process window maximized | No error expected |
| INV-16 | Old prefs | A prefs.json saved by the base commit | Loads; a fresh start draws as before | Unknown or bad keys ignored |

</frozen-after-approval>

## Code Map

- `scripts/spyrig/windows.py` -- module docstring ("Closing a dialog forgets its place"), `_lay` (drops every absent dialog's window: `gone`), `forget`, `close`, `command("r")`. The rule to change lives in `_lay` and the docstring.
- `scripts/spyrig/windows_groups.py` -- `_regroup` ungroups an absent dialog (the loop over `self.dialogs`); other absent members stay closed in the group's grid. `group_json`, `edge_docked` (needs `w.tabs`: absent ones excluded), `load_group`.
- `scripts/spyrig/dash_desk.py` -- `close_overlay` calls `desk.forget` for every dialog; `docked_dialog(name)`; `window_key` (`W r`: `desk.command("r")` then `arrange_panes("r")`).
- `scripts/spyrig/dash_panes.py` -- `REOPEN`, `group_record`, `open_saved_group`, `dock_saved_group` (save and restore of docked dialogs and the session window: reuse for part windows and the viewer); `_show_pane` (calls `proc_unstand` when a box is chosen while a process stands in: the G3 cause); `arrange_panes("r")`.
- `scripts/spyrig/dash_drag.py` -- `tear_off` (`_parts[wid] = "grid"`, `_part_rects`, `desk.add`), `close_part`.
- `scripts/spyrig/dash_process.py` -- `open_proc` (a new window: `desk.add`, `w.max = True`), `_procs`.
- `scripts/spyrig/dash_viewer.py` -- `open_viewer` (builds `self.viewer` from `selection_target`).
- `scripts/spyrig/dash_compose.py:178-195` -- first frame: `open_saved_group`, arrange, `dock_saved_group`, arrange again.
- `scripts/tests/test_saved_group.py` -- asserts the viewer is never saved (`test_a_docked_help_is_saved_and_reopens_docked_the_viewer_never`, `test_a_saved_viewer_or_an_unknown_dialog_is_not_opened`): D3 supersedes that rule.
- `scripts/tests/contract_proof.py` -- `EXPECTED` rows G4 (24), G7, G8 (2), D3 to remove once green.

## Tasks & Acceptance

**Execution:**
- [x] `scripts/tests/test_group_restore.py` -- new real-pty test of E02-REQ-10 (tree view, Enter on main, `W m`, a box's window-list entry; then the tree's and the process's entries) -- G3 has no proof cell; fails first.
- [x] `scripts/tests/test_saved_group.py` -- the docked viewer saved with its file and reopened, a floating one not; a saved viewer whose file is gone, or with no file, not opened; a pulled-out box and a process window saved and restored, one of another session not opened; a docked dialog closed and reopened docked (edge and group); a closed one not saved -- fails first.
- [x] `scripts/spyrig/windows.py`, `scripts/spyrig/windows_groups.py` -- an absent dialog drops its place only when its window was a floating dialog; docked, grouped, tiled or stacked it keeps it -- G4.
- [x] `scripts/spyrig/dash_desk.py` -- `close_overlay` forgets only a floating dialog; `W r` maximizes each open process window -- G4, G8.
- [x] `scripts/spyrig/dash_panes.py`, `scripts/spyrig/dash_viewer.py`, `scripts/spyrig/dash_process.py` -- `group_record` saves only open dialogs, the docked viewer (`"viewer": {"file", "what"}`), each pulled-out box alone in its window (`"parts": {box: edge|free, max, min}`) and each open process window alone in its window (`"procs": {window id: edge|free, max, min}`); `open_saved_group`/`dock_saved_group` restore them; `_show_pane` restores a minimized session window whole before treating a box as chosen -- G7, D3, Decision 2, G3.
- [x] `scripts/tests/contract_proof.py` -- remove the cells that pass from `EXPECTED`/`SMALL` (process window C13 among them) -- the proof stays exact.
- [x] `scripts/spyrig/main.py`, `skills/dashboard/SKILL.md` -- the docstring's and the skill's text on what is saved (closing a docked dialog keeps its place; the docked viewer, pulled-out boxes and process windows are saved) -- they state the old rule.
- [x] `_bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md` -- section 5 rows G3, G4, G6, G7, G8 and D3 closed by story 2.2; section 6 counts and G3 measured -- the yardstick.

**Acceptance Criteria:**
- INV-18: WHEN the new and changed tests run on the base commit, each new check shall fail.
- INV-16: WHEN spyrig loads a prefs.json without `parts` or `viewer`, spyrig shall open the same layout as the base commit.
- E02-REQ-09: IF a floating dialog closes, THEN spyrig shall open it centered the next time.

## Implementation Notes

- The group record is also written when a box's window or a process window opens or closes (`dash_compose.workspace`): before, only a Desk change or a dialog opening or closing wrote it, so a process window opened maximized was never saved.
- A process window's saved place keeps its floating rect beside `max`, so un-maximizing it after a restart puts it back where it was.
- Restoring a pulled-out box reads this frame's boxes first (`grid_boxes(ns)`): at the first frame `order` is not set yet.
- `open_viewer` keeps `FileView.transcript` for its title's kind; `open_viewer_file` returns the reader.
- Two older tests stated rules this story supersedes and were brought in line: `test_process_windows` (`W r` now maximizes a process window, G8, rather than floating it) and `test_saved_layouts` (an open process window is saved inside `group`, where an older build ignores it; the downgrade check of the top-level keys is unchanged). The Desk's saving comment in `windows_groups.py` names the windows saved now.

## Plan Change Log

- Found by the proof after the first build, both fixed in place. (1) The offer to fill beside a window snapped to an edge (`Desk.assist`) outlived that window once a docked dialog closed without losing its place, so the next Esc closed the offer instead of leaving window mode, and the dialog's key then ran a window command (five G4 keys cells). The offer now names the window it was made for (`"by"`) and goes when that window closes (`windows.py` `_lay`, `windows_drag.py` `_offer`); `test_saved_group.py` checks it and fails without the fix. (2) The proof's `change()` for a window pressed `W` Ctrl+← Esc, and that Esc closed the same offer, leaving window mode on, so the reset that followed never ran (G8 and the pulled-out box's C14 cells). It now presses Esc again while window mode shows. The pulled-out box's two C14 cells pass with it: they were the proof's fault, not a gap.

## Review Triage Log

One context-free reviewer; each finding checked against the code, each fix with a test in `test_saved_group.py` that fails without it.

- **Fixed (regression):** a closed docked dialog kept in its group's `members` (G4) counted as present, so the session window or a process window that had hosted it was no longer saved alone (`group_record`, `place_record`). Only the members there now count.
- **Fixed (regression):** for the same reason a floating dialog that had hosted a now-closed docked one no longer counted as floating (`Desk.floating_dialog`): Esc and a click outside no longer closed it. Only the members there now count.
- **Fixed (regression):** a box chosen from the window list of a minimized session window was no longer selected (the G3 early return). It returns early only while a process stands in for the boxes.
- **Fixed:** restoring pulled-out boxes could leave the session window with no box; the last one stays home, as `tear_off` keeps it.
- **Fixed:** a pulled-out deploys box was saved but never restored (`deploys` is not in `order`); it comes back while there are deploys. No test: the fixture has no deploys.
- **Fixed:** restored box and process windows got float rects sized for the Desk's default 80x24 (opened before the first layout); `dock_saved_group` sizes them for the real workspace.
- **Fixed (was there before, INV-16):** a saved `dialogs` list holding a list or a dict raised at start (`dict.fromkeys`); only strings are read.

## Design Notes

The Desk already keeps the place of a pane that is not there (a closed box): a docked dialog joins that rule, so no new store is needed. `_lay`'s `gone` keeps only the windows that were floating dialogs (alone, no dock, no members); `_regroup` stops ungrouping absent dialogs. `group_json` gets only the open dialogs, so a closed one is never saved as open.

Pulled-out boxes and the viewer are saved inside `a.windows["group"]` (no new top-level key: an older build ignores them). A part window is restored only when it is alone in its window (floating, at an edge, maximized or minimized, as `place_free` and `place_edge` allow); one docked into another window comes back as a window of its own at its last rect.

Process windows are saved by window id (`proc:<session>:<process>`), so one is reopened only in its own session and only while its process is listed; maximized it reopens as `open_proc` opens one, else at its saved edge or rect. Its split stays in the existing `zoom` entry.

G3: `proc_unstand` on a chosen box stays as it is while the group shows; while the session window is minimized, the click restores it first and returns.

## Verification

**Commands:**
- `python3 -m unittest discover -s scripts/tests -p 'test_group_restore.py'` -- expected: OK
- `python3 -m unittest discover -s scripts/tests -p 'test_saved_group.py'` -- expected: OK
- `SPYRIG_CONTRACT=all python3 -m unittest discover -s scripts/tests -p 'test_contract_proof.py'` -- expected: OK, G3/G4/G7/G8/D3 cells passing and out of `EXPECTED`
- `PYTHONUSERBASE="$HOME/.local" python3 -m unittest discover -s scripts/tests` (background) -- expected: OK
