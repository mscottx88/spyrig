---
title: "Several processes side by side"
ticket: 1
status: built
interactive: true
review: "medium"
baseline_revision: "466a7d44a3abc089b73373019641acb70f5e1453"
---

# Several processes side by side: result

Each process opens in a window of its own beside the tree, next to those open there. None closes another. The windows tile the boxes' room down to 24 columns by 4 rows each; what has no room for a tile is a tab.

The tiling is in `scripts/spyrig/windows_stands.py` (new). The process windows' rules are in `scripts/spyrig/dash_process.py`.

## Rulings

- Ruling: Esc in a process window whose tree is off the screen closes that window - there is no tree to take the keys - one more key to open it again.
- Ruling: a box chosen in the window list while processes are beside the tree opens its process there - the box itself is hidden - the box is reached by closing the processes.
- Ruling: `W r` puts process windows beside the tree when it shows, else maximized - this is the contract's default place - `W z` takes it back.
- Ruling: `v` in a maximized process window puts every maximized process window beside the tree - one left maximized would cover the tree - `z` maximizes one again.
- Ruling: Tab and "the last one with the keys" skip a process hidden as a tab - it is not on the screen - it is reached by its title, the tree or the window list.
- Ruling: a double-click on a tiled process's name maximizes it inside the group - as every member of a group does - a second double-click takes it back.
- Ruling: a tile's title shows the names of the tabs behind it, and in little room a count (`+2`); clicks on the count go round them all - tabs appear only when tiles are narrow, so the names alone would never fit - names are cut sooner.
- Ruling: the contract proof's `v` check for the listing and the details changed: `v` there acts on their maximized process window (E01-REQ-13) - the old check asked that nothing move - no cell was removed.

- Ruling: `W w` with the keys on a process window's details closes only the details; `q` still closes the process - `q` closes the window, as everywhere - two keys with two results there.
- Ruling: a process window's own ✕ is left out where its name would have fewer than 8 cells (12 with tabs behind it) - the name matters more - `q`, `W w` or the menu closes it there.

## Changes after the first build

The owner found that the details had no ✕, and approved four changes and the fix of the older crash:

1. A process window's details have a ✕ on their line. It closes only them. This supersedes "a process window's parts close with it".
2. Each of several process windows side by side has a ✕ of its own. The group's ✕ in the corner still closes the member with the keys (contract D6).
3. `W w` closes the details when they have the keys, however they got them.
4. The contract proof clicks only a kind's own ✕, and checks that the other windows stay.
5. Help docked, with every other window minimized, no longer crashes on a key help does not use.

Then the owner found that minimize did not work on the details, and that the buttons came and went with how the window was arranged:

6. The details have a − beside their ✕ in every arrangement: in their window, floating, docked anywhere, maximized. It collapses only them, and + shows them again (a strip: a click on it or on its entry in the window list). `W m` does the same while they have the keys. This supersedes "minimizing one member minimizes them all" for the details only. The one place without buttons is a tile too narrow for them beside the group's own (18 columns): there `W m` and `W w` do it.
7. A window docked in a group and collapsed to a strip shows ▸ and its name, and a click on it or on its entry in the window list opens it. Before, it was blank and neither click opened it.
8. In ASCII, a − or + button on the bright border acts. The border was drawn over it.

`Ruling:` info's details keep only their ✕ - the request was about a process's details - one more line in `own_buttons` if wrong.

The new tests fail on the code before these changes. 3,640 random arrangements at 5 sizes draw with no error and no overlap on a title line.

## Verification & AC Proof

Whole suite on the final code: 1,697 tests in 12 parallel parts, 1 failure: the Ctrl+Z check below. The contract proof on the same code: 0 failures at all 5 looks.

Checks in a real terminal that fail now and then under the load of parallel runs:

- `test_q_ctrl_c_and_ctrl_z_on_a_real_terminal` (Ctrl+Z): passes 5 of 5 alone.
- `grid_collapse_and_back`: passes 15 of 15 alone.
- `a_marquee_crosses_the_status_line_and_leaves_it_as_it_was`: still fails now and then alone. The computer's clock steps back 0.19 s every 30 s, and the marquee moves by that clock. Each step back of the text was at such a clock step, on the code before the story too (2 of 45 runs, 3 of 45 with the story).

600 random sequences of actions after the review's fixes: no error. Their only hits were a 23-column tile on a 45-column screen, where the session window itself is that narrow.

| ID | Implementation | Executed test | Observed result |
|---|---|---|---|
| E01-REQ-01 | `scripts/spyrig/dash_process.py:176` | `test_interactions`: `tree_drill_three_clicked_rows_show_side_by_side_and_close_one_at_a_time` | 3 clicks, 3 windows |
| E01-REQ-02 | `scripts/spyrig/dash_mouse.py:275` | `test_interactions`: `tree_drill_three_clicked_rows_show_side_by_side_and_close_one_at_a_time` | Each click opens one |
| E01-REQ-03 | `scripts/spyrig/dash_mouse.py:275` | `test_interactions`: `tree_drill_three_clicked_rows_show_side_by_side_and_close_one_at_a_time` | The keys stay in the tree |
| E01-REQ-04 | `scripts/spyrig/dash_process.py:176` | `test_tree_drill`: `test_a_click_opens_each_and_one_on_an_open_row_gives_it_the_keys` | It has the keys, no second window |
| E01-REQ-05 | `scripts/spyrig/dash_process.py:132` | `test_interactions`: `sidebar_a_click_on_an_open_row_or_a_double_click_gives_it_the_keys` | It has the keys |
| E01-REQ-06 | `scripts/spyrig/windows_stands.py:235` | `test_interactions`: `tree_drill_three_clicked_rows_show_side_by_side_and_close_one_at_a_time` | 3 side by side, the tree as wide as it was |
| E01-REQ-07 | `scripts/spyrig/windows_stands.py:235` | `test_windows`: `test_tiles_shrink_to_24_by_4_before_more_become_tabs` (160x45 and 78x24); `tree_drill_no_room_makes_tabs` | No tile under 24x4; `+1` on the title |
| E01-REQ-08 | `scripts/spyrig/dash_process.py:251` | `test_tree_drill`: `test_with_the_sessions_window_maximized_the_arrows_still_bring_one_forward` | It comes forward, the keys in the tree |
| E01-REQ-09 | `scripts/spyrig/dash_process.py:251` | `test_tree_drill`: `test_up_and_down_in_the_tree_open_nothing_and_esc_goes_to_the_open_one_selected` | Nothing opens |
| E01-REQ-10 | `scripts/spyrig/windows_stands.py:147` | `test_interactions`: `tree_drill_three_clicked_rows_show_side_by_side_and_close_one_at_a_time` | `q`, the ✕ and `W w` each close one |
| E01-REQ-11 | `scripts/spyrig/windows_stands.py:147` | `test_interactions`: `tree_drill_three_clicked_rows_show_side_by_side_and_close_one_at_a_time` | The boxes are back after the last |
| E01-REQ-12 | `scripts/spyrig/dash_process.py:371` | `test_interactions`: `tree_drill_three_clicked_rows_show_side_by_side_and_close_one_at_a_time` | The keys in the tree, all 3 there |
| E01-REQ-13 | `scripts/spyrig/dash_process.py:264` | `tree_drill_z_then_v_puts_it_back_among_the_others`; `test_tree_drill`: `test_v_in_a_maximized_stack_or_group_leaves_no_hidden_tree_with_the_keys` | Beside the tree, which has the keys |
| E01-REQ-14 | `scripts/spyrig/dash_process.py:132` | `test_tree_drill`: `test_tree_closed_minimized_or_given_way_a_drill_in_is_maximized_as_before` | Maximized, the first kept |
| E01-REQ-15 | `scripts/tests/contract_proof.py:125` | Contract proof, 5 looks | 0 fail at all 5 looks: 804 pass and 16 skipped, or 722 and 98 at 46 columns. The first run at 46 columns had 1 failure (help, C11 by the menu: no menu opened) with 3 looks at once; run alone, 0 |
| OKR-1 | - | Contract proof, 5 looks | 0 fail at all 5 looks: 804 pass and 16 skipped, or 722 and 98 at 46 columns. The first run at 46 columns had 1 failure (help, C11 by the menu: no menu opened) with 3 looks at once; run alone, 0 |
| INV-5 | `scripts/spyrig/windows_stands.py` | `wc -l scripts/spyrig/*.py` | No module over 1,500 lines |
| INV-6 | `scripts/spyrig/facade.py` | `test_split` | Pass |
| INV-9 | - | `test_interactions`, `test_end_to_end`: each app ends clean | Pass |
| INV-11 | `helptext.py`, `main.py`, `README.md`, `SKILL.md` | `test_tree_drill`: `Words` | Pass |
| INV-12 | `demo/frames.py`, `demo/film.py`, `demo/av/script.json` | `test_demo` | Pass. The video is not made again (owner's step) |
| INV-13 | - | Whole suite (theme contrast tests) | Pass; no new color |
| INV-17 | - | `test_interactions`, `test_end_to_end`, contract proof | Pass |
| INV-18 | - | The new tests run on `466a7d4`; the review's tests run before their fixes | They fail there |
| INV-21 | `scripts/spyrig/dash_process.py:609` | `test_tree_drill`: `test_a_tiles_title_says_what_is_behind_it_in_every_look` (mono ASCII, terminal) | Text, not color |
| INV-22 | - | Busy frame at 160x45, 300 runs | Median 2.9 ms with 1 window (2.9 before), 3.6 with 3, 5.0 with 6 |

## Review

Level: medium, one independent reviewer. It covered every changed file and their callers, and ran about 2,200 random sequences of actions. Six findings, all confirmed:

1. With the session window restored and maximized again, ↑ and ↓ in the tree brought no window forward. Fixed.
2. A click on an open process's row while the tree was maximized gave the keys to a window that was not on the screen. Fixed.
3. `v` in a maximized stack, or in a process window with help docked into it, gave the keys to a tree hidden behind it. Fixed: the window comes out of the stack or group and goes beside the tree.
4. The hidden boxes could have the keys after a pulled-out box had them. Fixed.
5. Sizes set by hand are evened out when a process opens in another session. Not fixed here: E01-REQ-17 (story 1.2) covers it, and that ticket has a note.
6. A crash that was there before this story: help docked, every other window that had the keys minimized, then a key help does not use. Fixed after the first build, with the owner's approval.

No finding was rejected.
