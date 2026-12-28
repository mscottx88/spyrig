---
title: "Opened processes come back"
ticket: 2
status: built
interactive: true
review: "medium"
baseline_revision: "f903a5863b6a4dc416fc4ee55cc17fed1c41dac0"
---

# Opened processes come back: result

The process windows beside the tree come back as they were with their session: sizes, tabs, strips, splits, and those maximized by zoom. The settings file keeps them per session (`windows.beside`), for the last 24 sessions. A session switch keeps them in memory. Both ways use the same record.

Saved layouts had the windows side by side since story 1.1. This story adds a real-terminal check of that.

## Rulings

- Ruling: windows are kept per session, not one set for all - process ids belong to a session - the settings file grows a little with each session.
- Ruling: "no longer listed" includes a finished process hidden by `f` (hide finished) - it is not in the tree either - its window does not come back at the next start; a process hidden only by the `/` filter does come back.
- Ruling: at a start the tree or the session's window has the keys, as before - no window that comes back takes them - one key more to go to it.
- Ruling: details floating in a window apart come back there for the session spyrig starts on; for a session shown later they are at home in their process window - the settings file has one set of floating windows - they are pulled out again by hand.
- Ruling: a process docked by hand with no other process beside the tree is not saved, as before - only windows in the boxes' place count as beside the tree - it is opened again by hand.
- Ruling: the check that a process beside the tree is never saved was replaced - this story asks for the opposite - the rest of what is saved is still checked to be unchanged.

## Verification & AC Proof

Whole suite on the final code: 1,715 tests, 0 failures. Contract proof on the same code: 0 failures at all 5 looks. The restart and session switch checks fail on the baseline.

Random arrangements (`drill`, drags, moves, strips, docks, zoom), each compared after a restart and after a session switch: about 1,400 on the code before the last one-line fix, 1 mismatch. That fix closed it.

| ID | Implementation | Executed test | Observed result |
|---|---|---|---|
| E01-REQ-16 | `scripts/spyrig/dash_process.py:419` | `test_interactions`: `tree_drill_three_beside_come_back_after_a_restart`; `test_beside_back`: `test_after_a_restart_*` | 3 windows, one resized, at the same columns; tabs, splits and details as they were |
| E01-REQ-17 | `scripts/spyrig/windows_stands.py:337` | `test_interactions`: `tree_drill_three_beside_come_back_after_another_session`; `test_beside_back`: `test_back_in_a_session_its_windows_are_as_they_were_left` | The sizes set by hand are kept, with 0, 1 or 3 windows opened in the other session |
| E01-REQ-18 | `scripts/spyrig/dash_layouts.py` (story 1.1) | `test_interactions`: `tree_drill_a_saved_layout_opens_the_three_again`; contract proof C15 | 3 closed windows open again where the layout has them. Passes on the baseline too |
| E01-REQ-19 | `scripts/spyrig/windows_stands.py:337` | `test_beside_back`: `test_a_process_no_longer_listed_is_skipped_and_the_others_have_its_room` | No gap, no message, tiled or arranged by hand |
| OKR-1 | - | Contract proof, 5 looks | 804 pass, 0 fail, 16 skipped; 722, 0 and 98 at 46 columns |
| INV-5 | `scripts/spyrig/` | `wc -l scripts/spyrig/*.py` | The longest module has 1,362 lines |
| INV-6 | `scripts/spyrig/dash_process.py` | `test_split` | 11 of 11 pass |
| INV-16 | `scripts/spyrig/prefs.py` | `test_saved_layouts`; `a_restart_reads_every_older_saved_layout_*`; `test_what_cannot_be_read_stops_nothing` | Older files load as before; a damaged entry stops nothing |
| INV-17 | - | The three journeys above, in 4 looks | 12 of 12 pass |
| INV-18 | - | `test_beside_back` and the journeys on the baseline | Restart and session switch fail there |
| INV-22 | `scripts/spyrig/windows_stands.py` | Frame time with 0, 1, 3 and 6 windows, against the baseline | The same: 5.2 ms median with 6 windows, 5.1 to 5.2 before |
| `--once`, `--fresh` | `scripts/spyrig/dash_process.py:419` | `test_once_and_fresh_restore_none` | No process window |

## Review

Level: medium, one independent reviewer. 7 findings, all confirmed and fixed, none rejected:

1. Two spyrigs on one settings file erased each other's sessions. Each now writes only the sessions it showed.
2. A `/` filter made windows count as gone at a session switch.
3. Restored from maximized after a restart, a window had the size for an 80x24 screen.
4. Past 24 parked windows, a session came back with some missing.
5. The tree's width changed with a strip and a window at the right of it all.
6. A zoomed window was lost when spyrig quit from another session.
7. The demo narration did not say it.
