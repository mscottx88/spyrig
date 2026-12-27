---
title: "A process's details are a window"
ticket: 6
status: built
interactive: true
review: "medium"
baseline_revision: "2180aa84e536166c7f0fb49d467098bd40f93260"
---

## Verification & AC Proof

The proof is the contract proof with every cell (`SPYRIG_CONTRACT=all`) at 160x45, 78x24 and 46x24 in phosphor, and at 160x45 in mono and terminal.

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
| --- | --- | --- | --- |
| E02-REQ-30 | `scripts/spyrig/dash_process.py:434`, `scripts/spyrig/dash_desk.py:204` | Contract proof, kind "process's details" (39 cells) | C1 to C14 pass at every size and theme; its C15 cell fails (story 2.7) |
| E02-REQ-31 | `scripts/spyrig/dash_process.py:106` (unchanged) | 72 frames (6 looks, 3 sizes, tree on and off, start and process opened) against the baseline | Equal (the bottom 3 rows left out: they hold the time and the key hints) |
| E02-REQ-32 | `scripts/spyrig/dash_process.py:434` | Proof cells process window/C1b and listing/C1b, 3 ways each; `OpenALine` in test_details_window.py | The 6 cells went from fail to pass |
| E02-REQ-33 | `scripts/spyrig/dash_process.py:600` | Journey `zoom_enter_opens_the_lines_details_which_follow`; `WhileOut` | Pass at 120x40 and 80x24 |
| E02-REQ-34 | `scripts/spyrig/dash_process.py:708` | The same journey; `test_on_a_small_screen_and_in_every_look` | The title shows the process and the line, at 46 columns too |
| E02-REQ-35 | `scripts/spyrig/dash_process.py:484` | `test_the_reading_keys_do_what_they_do_docked`; the same journey (`u`, `/`) | Same results docked and out |
| OKR-1 | the rows above | Contract proof | 160x45 and 78x24: 668 pass, 18 fail, 16 skipped (before: 624, 23, 16). 46x24: 630, 17, 55 (before: 586, 22, 55). No cell went from pass to fail. Every failure left is C15 |
| INV-5 | all modules | `wc -l`, `test_split.py` | Largest changed module: panes.py, about 1,050 lines (cap 1,500) |
| INV-6 | all modules | `test_split.py` | Pass |
| INV-11 | helptext.py, main.py, SKILL.md, README.md | Full suite | Pass; the copies were updated together |
| INV-12 | `demo/frames.py`, `demo/film.py`, `demo/av/script.json` | `test_demo.py`, `test_demo_stage.py` | Pass. The video is not regenerated (owner's step) |
| INV-16 | `scripts/spyrig/dash_panes.py:30` | `test_a_listing_pulled_out_by_an_earlier_version_loads_as_it_was` | Pass on the shape the baseline writes |
| INV-17 | - | `test_interactions.py` in a real terminal | Pass |
| INV-18 | - | test_details_window.py on the baseline | 25 tests run there, 13 failures and 28 errors (subtests counted) |
| INV-22 | - | `python3 scripts/tests/bench.py`, baseline and now | Busy frame 2.0 ms in both |
| Restart | `scripts/spyrig/dash_panes.py:30` | Journey `zoom_double_click_opens_the_line_and_a_restart_keeps_it` | The details are where they were |

Full suite (6 parts at once): 1,636 tests, 0 failures, 5 skipped.

## Added on the owner's report

"I cannot resize the half-split layout. dragging on the line of the top/bottom window causes the bottom window to pop out"; "this behaviour should be tested and enforced on all layouts". Both faults below were in the baseline.

| Fault | Implementation | Test |
| --- | --- | --- |
| A drag on the line between an upper and a lower window took the lower one out, since that line is also its title line; so did a drag at the end of a line on the frame's edge | `scripts/spyrig/windows_drag.py:197`, `scripts/spyrig/windows_drag.py:203` | `scripts/tests/test_layout_lines.py`: every shared line of every layout, either window in front, every kind of window; journey `the_line_between_a_top_and_a_bottom_window_resizes_both` |
| With the upper window in front, its bottom border hid the lower window's name and buttons | `scripts/spyrig/windows.py:386` | `test_the_lower_window_shows_its_name_and_buttons_whichever_is_in_front` |
| A press on a T joint (three windows) moved one of its two lines or both, by which window was in front | `scripts/spyrig/windows_drag.py`, `_lines_at` | `test_a_joint_moves_every_window_round_it_both_ways` |
| A joint of two kinds of line (the docked tree's line ending on the line over a process window) moved one way only: each kind had its own drag. A lower window's name over a joint took the drag | `scripts/spyrig/dash_drag.py`, `join_lines` and `at_joint`; `scripts/spyrig/panes.py`, `join` | `test_a_joint_of_two_kinds_of_line_moves_both_ways` |

## Rulings

- Ruling: Enter in a process window opens the line and no longer maximizes; `z` does. The story asks for Enter; `z` had the same action. Cost if wrong: one key binding.
- Ruling: details out of a process window stay over it. A maximized process window hid them as soon as a line was selected. Cost if wrong: one function.
- Ruling: one of the two parts is out at a time. The other is what the process window shows. Cost if wrong: a window with no part needs a design.
- Ruling: on a shared line the lower window's name moves it and the rest of the line resizes both, as for panes. Cost if wrong: one function.
- Ruling: three cells of the new kind changed how the proof judges or sets up (C2 by the keys, C3 and C8 by the mouse). The contract file states each.

## Review

Medium, one fresh reviewer, on story 2.6. Three findings, all confirmed and fixed, each with a test:

1. The name of details docked into a window opened a second copy at home and did not pull them out.
2. An undo after a process window closed brought back the record that its details were out.
3. Process > Zoom stepped to the next match while a find was kept, and did not open the line.

No finding was rejected. Coverage gap: the reviewer read the change before the work on lines between windows and before these three fixes; tests cover both, but no second reader has seen them.
