---
title: "A process drags out of the tree"
ticket: 3
status: built
interactive: true
review: "medium"
baseline_revision: "e57337fd07b822824af6a0d5682744a2e3e2db29"
---

# A process drags out of the tree: result

A tree row pulled off the tree is its process's window dragged. It uses the drag of any window, so the previews, the docks and the layouts bar are the same. The press still acts at once, as a click does; the drag first takes that back. Over the tree, or after Esc, every window is as it was before the press.

Also fixed: a docked window's name dragged to the top edge and then into another window's edge ended the app with an error.

## Rulings

- Ruling: the whole tree counts as "on the tree", its edges too - a drop there must change nothing - with the tree docked at the left, the frame's left edge is not a target for a row; the layouts bar is, also where it lies over the tree.
- Ruling: the window dropped has the keys - as after any window drag - Esc gives them back.
- Ruling: W z after a drop of an open process puts its window back; after a new one is docked, it takes back the dock and the window stays open, floating - opening a process is no undo step - one more key to close it.
- Ruling: a row of a process that others are docked into moves that whole window - windows docked together are one - the process is pulled out alone by W u.
- Ruling: a row does not drag while the terminal loses mouse releases - there each click would pick its row up - W u and W d do the same by keys.
- Ruling: a row moved one line or two columns while held is a drag, as for a window's title - one rule for all drags - a click whose hand slips a line opens nothing and is made again.

## Verification & AC Proof

Whole suite on the final code: 1,732 tests, 1 failure under load (`test_messages`, a timing test), which passes 5 of 5 alone. Contract proof on the same code: 0 failures at 4 looks. At 46 columns 3 cells failed with three looks run at once; that look run again alone: 0 failures.

Random drags over random arrangements (docked, floating, minimized, zoomed, stacked, with details out): about 1,200 on the code before the last help text edits, 0 failures.

| ID | Implementation | Executed test | Observed result |
|---|---|---|---|
| E01-REQ-20 | `scripts/spyrig/dash_drag.py:279` | `test_interactions`: `tree_row_dropped_on_open_workspace_floats_its_process_there`, `tree_row_dropped_on_a_windows_edge_docks_its_process_there` | It floats with its title under the pointer; it docks across the bottom |
| E01-REQ-21 | `scripts/spyrig/windows_drag.py:226` | `test_interactions`: `tree_row_held_at_the_top_edge_opens_the_layouts_bar_and_esc_changes_nothing`; `test_row_drag`: `Dropped` | The frost at an edge, the layouts bar at the top; a drop on the bar places the window |
| E01-REQ-22 | `scripts/spyrig/windows_drag.py:237` | `test_row_drag`: `OpenOne` (beside the tree, floating, maximized, minimized, stacked, tab); the first journey above | One window, moved |
| E01-REQ-23 | `scripts/spyrig/dash_drag.py:225` | `test_row_drag`: `TakenBack`; `test_interactions`: `tree_row_dropped_back_on_the_tree_changes_nothing` | The same windows, places and undo steps as before the press |
| Clicks as before | `scripts/spyrig/dash_mouse.py:288` | `test_tree_drill`; `test_row_drag`: `StillAClick` | All pass |
| INV-5 | `scripts/spyrig/` | `wc -l scripts/spyrig/*.py` | The longest module has 1,362 lines |
| INV-6 | `scripts/spyrig/dash_drag.py` | `test_split` | 11 of 11 pass |
| INV-9 | - | Whole suite | The exit tests pass |
| INV-11, INV-12 | `helptext.py`, `main.py`, `SKILL.md`, `README.md`, `demo/` | Whole suite | Updated in this change; the video is not regenerated |
| INV-17 | - | The four `tree_row_` journeys, in 4 looks | 16 of 16 pass |
| INV-18 | - | `test_row_drag` and the journeys on the baseline | The journeys fail there, 0 of 16; so do the drag tests |
| INV-21 | - | The journeys in mono with ASCII icons; `Dropped` in three themes | Pass |

## Review

Level: medium, one independent reviewer. Verdict: no high or medium defect. 2 low findings, both confirmed and fixed, none rejected:

1. The first frame after Esc could draw a process docked at the bottom two rows short.
2. No test switched the session in the middle of a drag.
