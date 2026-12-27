---
title: "Saved layouts, and zero failures"
ticket: 7
status: built
interactive: true
review: "medium"
baseline_revision: "7329b528a6df3f5482d232d06ebaa1d0f8f143b0"
---

## Verification & AC Proof

The proof is the contract proof with every cell (`SPYRIG_CONTRACT=all`) at 160x45, 78x24 and 46x24 in phosphor, and at 160x45 in mono and terminal. The journeys are `scripts/tests/test_layout_journeys.py`: the real app in a real terminal, quit and started again on the same settings.

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
| --- | --- | --- | --- |
| E02-REQ-29 | `scripts/tests/contract_proof.py`, `c15` | Contract proof | 0 failures at every size and theme. 160x45 (three themes) and 78x24: 763 pass, 16 skipped. 46x24: 722 pass, 57 skipped. Before: 18 fail (46x24: 17) |
| E02-REQ-36 | `scripts/spyrig/dash_layouts.py:137`, `scripts/spyrig/windows_groups.py:652` | C15 of every kind; restart journey | Pass |
| E02-REQ-37 | `scripts/spyrig/dash_layouts.py:169`, `scripts/spyrig/windows_groups.py:691` | C15 of every kind (a double-click, the keys, the Window menu); `Switch` in test_layouts.py, 14 arrangements | Pass: every window and pane is where it was saved |
| E02-REQ-38 | `scripts/spyrig/dash_layouts.py:88` | C15; `test_copy_rename_and_delete` | Pass |
| E02-REQ-39 | `scripts/spyrig/dash_layouts.py:88` | C15; `test_copy_rename_and_delete` | Pass |
| E02-REQ-40 | `scripts/spyrig/dash_layouts.py:88` | C15; `test_copy_rename_and_delete` | Pass |
| E02-REQ-41 | `scripts/spyrig/dash_layouts.py:79` | C15; restart journey (a fresh start lists only Default); `test_default_is_w_r` | Pass |
| E02-REQ-42 | `scripts/spyrig/named.py:57` | Journey `a_layout_is_there_after_a_restart_with_every_window_where_it_was`, 160x45 and 78x24 | Pass |
| E02-REQ-43 | `scripts/spyrig/dash_layouts.py:183` | The same journey | Pass |
| E02-REQ-44 | `scripts/spyrig/dash_layouts.py:191` | Journey `a_process_that_ended_is_skipped_and_an_open_dialog_stays_without_a_message` | Pass |
| E02-REQ-45 | `scripts/spyrig/dash_layouts.py:65` | Journey `a_layout_saved_in_one_session_is_in_every_other` | Pass |
| OKR-1 | the rows above | Contract proof | As E02-REQ-29 |
| INV-2 | `scripts/spyrig/named.py` | Read: the module writes one local file and opens no connection | Pass |
| INV-5 | all modules | `wc -l`, `test_split.py` | Largest module: motion.py, 1,362 lines (cap 1,500) |
| INV-6 | all modules | `test_split.py` | Pass |
| INV-11 | helptext.py, main.py, SKILL.md, README.md | Full suite | Pass; the copies were updated together |
| INV-12 | `demo/frames.py`, `demo/film.py`, `demo/av/script.json` | `test_demo.py` | Pass. The video is not regenerated (owner's step) |
| INV-16 | `scripts/spyrig/prefs.py` (unchanged) | `test_settings_saved_by_0_2_6_load_with_their_layout` | Pass |
| INV-17 | - | The three journeys; C15 | Pass |
| INV-18 | - | C15 failed for every kind on the baseline | From fail to pass |
| INV-22 | - | `python3 scripts/tests/bench.py` | Busy frame at 160x45: 2.0 ms, as recorded for story 2.6 |

Full suite (12 parts at once): 1,668 tests, 0 failures, 6 skipped.

## Added on the owner's report

"In this four corner arrangment, the four windows will not resize left, right, up, down using the four corner joint"; "some move, not all". The fault was in the baseline.

| Fault | Implementation | Test |
| --- | --- | --- |
| At a cross inside one frame, a line ends on the long one from each side, and a drag took only the first: two of the four windows did not follow it | `scripts/spyrig/panes.py`, `hit`, `drag` and `_room` | `test_a_cross_inside_one_frame_moves_all_four_both_ways` (docked windows split either way, and boxes); `test_at_a_cross_of_four_panes_the_lines_from_both_sides_are_taken`; journey `grid_drag_a_crossing`, which now measures all four |

## Rulings

- Ruling: the layouts are in a file of their own, `prefs.layouts.json`, beside the settings. An older spyrig rewrites its settings file whole and would drop them. Cost if wrong: one function (`named_file`).
- Ruling: `L` opens the list. It had no use before. Cost if wrong: one key binding.
- Ruling: a process window is saved without its session, so a layout finds the same process in any session that lists it. Agents of other sessions have other names, so in practice this places the main session's window. Cost if wrong: one function (`layout_id`).
- Ruling: Default cannot be renamed, copied or deleted, and its name cannot be taken. Cost if wrong: one check.
- Ruling: deleting asks once (`d`, then `d` again). `W z` does not bring a deleted layout back. Cost if wrong: one prompt.
- Ruling: with `--fresh` the list starts empty and is not written, as the other settings. Cost if wrong: one check.
- Ruling: the list itself is a dialog and joins the proof as a kind of its own. No layout holds it: its C15 is judged on the session's window.
- Ruling: C15 is taken by three ways (mouse, keys, menu), where the contract listed one, since C16 asks for every way.

- Ruling: a layouts file that cannot be read (a broken edit) is never written over: saving is refused and says so. Cost if wrong: one check.
- Ruling: a list holds 200 layouts at the most; a save past that is refused and says so. Cost if wrong: one number.

## Known limits

- Of 720 random arrangements tried before the review's fixes, 5 did not come back exactly; of 480 tried after them, none. The 5: windows so cramped that one must give way to another, or an order left over from `W z`. No arrangement stopped the app.

## Review

Medium, one fresh reviewer. Seven findings, all confirmed and fixed; the first five each have a test that failed before the fix:

1. A process standing beside the tree stayed there when the layout had its window in a place of its own.
2. After a switch and `W z`, Esc closed the process beside the tree and did not put it back where it was.
3. A layouts file that could not be read counted as empty, and the next save wrote over it.
4. The 201st layout was reported as saved, and then dropped.
5. A window closed (a box pulled out, a process's details) opened at home after a switch, not in its own window.
6. C15 did not check which layout a delete removed, or the arrangement of a copy.
7. The contract had no entry for story 2.7.

No finding was rejected. Coverage gap: the reviewer read the change before these fixes. Tests, the proof and the random arrangements cover them, but no second reader has seen them.
