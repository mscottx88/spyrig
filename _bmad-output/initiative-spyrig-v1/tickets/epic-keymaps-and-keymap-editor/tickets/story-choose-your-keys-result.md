---
title: "Choose your keys"
ticket: 1
status: built
interactive: true
review: "low"
baseline_revision: "6b3d04270c984fb61d3a347de647eb2f04817edc"
---

# Choose your keys: plan

The owner approved this plan: `H J K L` dock in window mode, built on the branch `story-4.1-choose-your-keys`.

## Approach

Every screen already compares a key with the name it has today. That name stays the command's own key, and a keyset is a table, for each screen, from the key pressed to that name. It is applied in one place, before any screen sees the key. The screens' key handlers stay as they are.

1. **The key as pressed.** The key reader turns `h j k l n p G <` into moves. The move keeps the letter it came from, so a keyset can give that letter another command.
2. **Translation.** The main loop translates a pressed key and hands it on. Default has no table: its keys pass through untouched. Clicks on key hints and menu items name commands, so they are never translated. Typed text and mouse events are not translated either.
3. **The commands.** A new module, `scripts/spyrig/keyset.py`, lists every command with a stable id, its screens and its Default key, and holds the three presets. Story 2's editor lists the same table.
4. **Shown keys.** The help, keys row, menus, footers, messages and settings text name a command's key by a mark, which is filled in with the active keyset's key for that screen. With Default the text comes out as it is today. The keys row's cache takes the keyset into its key.
5. **The list.** `scripts/spyrig/dash_keysets.py`, opened by `K` and Tools > Keysets…, on the shared list handler (as the saved layouts). Enter, 1-9 or a double-click chooses.
6. **Saved.** The active keyset's name goes in the settings file. The user's own keysets go in a file of their own through `named.py`, which already keeps a file it cannot read. Entries with an unknown command are skipped on use and kept in the file.

## The presets

| Command | Default | Vim | Arrows |
| --- | --- | --- | --- |
| First, last | `Home` `<`, `End` `G` | `g`, `G` (and Home, End) | `Home`, `End` `G` |
| Page down, up | `n`, `p`, PgDn, PgUp | Ctrl+F, Ctrl+B, PgDn, PgUp | as Default |
| Half a page down, up | none | Ctrl+D, Ctrl+U | none |
| Next, previous match | `]`, `[` | `n`, `N` (and `]`, `[`) | as Default |
| Menu bar | F10 | `:` (and F10) | `\` (and F10) |
| Token gauge | `g` | `b` | `g` |
| Dock left, right | Ctrl+← → | also `H`, `L` in window mode | also `<`, `>` |
| Maximize, restore or collapse | Ctrl+↑ ↓ | also `K`, `J` in window mode | also `^`, `_` |

Everything else is as in Default. In Vim, `n` and `N` do nothing where no search is kept, and `p` does nothing.

## Order of work

1. Record what every key does on every screen on the base commit, as a table in the tests (E04-REQ-06). It must pass on the base commit and after each step below.
2. The command table, the presets, the translation and its benchmark case.
3. The shown keys, one surface at a time, with the existing render checks unchanged under Default.
4. The keyset list, the settings, the restart and the unreadable file.
5. The keyset list as a kind in the contract proof, and the proof run with each preset pressing that preset's keys.
6. README, SKILL.md, `--help`, the window contract, and the demo scenes with their narration.
7. The whole suite, the proof at every look for each preset, the benches, and a review.

## Risks

- **A shown key that is missed.** Help is prose with keys inside it. A test walks every screen under Vim and Arrows and fails on a shown key that does not run what the text says.
- **The proof takes three times as long.** The suite runs every cell with Default and the key cells with Vim and Arrows; every cell at every look runs for each preset before the story is called built.
- **VS Code keeps Ctrl+F.** The owner tried it in VS Code's terminal: Ctrl+B arrives, Ctrl+F does not (E04-OQ-3). Vim keeps Ctrl+F for other terminals, and PgDn does the same in VS Code. Ctrl+U and Ctrl+D are not settled: the first test, `cat -v`, cannot show them.

## Rulings

- Ruling: Ctrl+D and Ctrl+U move half a page - as in Vim; spyrig has no half page today, so the shared list and scroll steps get one - cost if wrong: two table entries.
- Ruling: Arrows is Default plus plain keys for the Ctrl and Alt ones - the requirement asks for that and no more - cost if wrong: the preset's table.
- Ruling: an older spyrig drops the active keyset's name when it saves its settings - the keysets themselves are in their own file - cost if wrong: Default is active after going back and forward.
- Ruling: Vim shows PgDn and PgUp for a page and also takes Ctrl+F and Ctrl+B - VS Code's terminal keeps Ctrl+F for itself - cost if wrong: the order of two keys.
- Ruling: a built-in keyset in use stays in use when the keysets file cannot be read; Default is used when the active keyset is one of the user's own - the built-in ones do not come from the file. E04-REQ-32 says Default without that distinction - cost if wrong: one condition in `start_keyset`.
- Ruling: `K` does nothing in window mode with Default - E04-REQ-38 opens the list outside window mode only, and Vim uses `K` there - cost if wrong: one condition.
- Ruling: the digits pick a row in every keyset, and a prompt keeps Enter, Esc and Backspace - so no keyset can lock a user out of a list or a prompt - cost if wrong: two conditions.
- Ruling: a recording being played keeps its own keys - it is a player, not the dashboard - cost if wrong: its keys join the table.
- Ruling: E04-REQ-36 is measured on the translation itself (`keyset.command`). Finding which screen has the keys is work the app already did on each key press.

## Verification & AC Proof

Tests are in `scripts/tests/`, app files in `scripts/spyrig/`.

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
| --- | --- | --- | --- |
| E04-REQ-01 | dash_keysets.py:64 | `test_keysets.py`: the list marks the one in use; terminal journey `test_chosen_quit_and_started_again` | Pass: Default, Vim, Arrows, then the user's own |
| E04-REQ-02 | dash_keysets.py:94 | Same tests | Pass: a mark and the words "in use" |
| E04-REQ-03 | dash_keys.py:62, keyset.py:212 | Same tests; `test_vims_keys_pressed_and_shown` (terminal) | Pass: the very next key follows the new keyset |
| E04-REQ-04 | keyset.py:285, lists.py `hint_pieces` | `test_every_hint_follows_a_keyset_that_moves_every_key`, `test_help_settings_and_menus_name_the_keys_in_use` | Pass |
| E04-REQ-05 | dash_keysets.py:33, prefs.py:134 | `test_chosen_quit_and_started_again` (terminal) | Pass: Vim chosen, quit, started again, Vim's keys act and show |
| E04-REQ-06 | keyset.py:212 | `test_key_table.py`: every key on every screen against the table recorded on the base commit | Pass: only `K` differs |
| E04-REQ-07 | keyset.py:105 | `test_vims_keys`, `test_half_a_page`, `test_vims_window_mode_docks_with_h_l_k_j` | Pass. By hand in VS Code: Ctrl+B arrives, Ctrl+F does not. Ctrl+D and Ctrl+U in VS Code: NOT VERIFIED |
| E04-REQ-08 | keyset.py:105 | `test_arrows_has_a_key_without_ctrl_or_alt_for_every_command` | Pass |
| E04-REQ-31 | dash_keysets.py:24 | `test_the_choice_is_there_at_the_next_start_and_in_every_session` | Pass |
| E04-REQ-32 | dash_keysets.py:33 | `test_a_file_that_cannot_be_read_is_left_as_it_is` | Pass, three broken files, each unchanged; see the ruling |
| E04-REQ-33 | keyset.py:185 | `test_a_command_this_version_does_not_have_stays_in_the_file` | Pass |
| E04-REQ-34 (OKR-1) | contract_proof.py `KEYSETS` | `SPYRIG_CONTRACT=all SPYRIG_KEYSET=<name> python3 contract_proof.py` for each preset | Pass, 0 failing with each of the three: 845 pass, 16 skipped at 160x45 (phosphor, mono, terminal) and 78x24; 763 pass, 98 skipped at 46 columns. Run with a steady clock; see the note under this table |
| E04-REQ-35 (OKR-1) | contract_proof.py, kind "keyset list" | The same runs | Pass: 41 cells of its own at 160x45. The keymap editor is story 2 |
| E04-REQ-36 | keyset.py:212 | `bench.py keys` | Pass: 0.07 µs with Default, 0.17 to 0.20 µs with Vim and Arrows. The whole press, finding the screen included: 5 µs in the grid, 140 µs in the tree |
| E04-REQ-38 | dash_keys.py `main_key`, dash_menus.py | `test_the_tools_menu_opens_it`; terminal journeys press `K` | Pass |
| E04-REQ-47 | dash_keys.py:69 | `test_text_typed_stays_text`, each preset | Pass |
| INV-1, INV-2 | dash_keysets.py, keyset.py | Read the change | Keys go to spyrig only; it reads a local file and writes the settings |
| INV-5, INV-6, INV-10 | facade.py | `test_split.py`, `test_no_personal_paths_in_shipped_files` | Pass |
| INV-11, INV-12 | helptext.py, main.py, README.md, SKILL.md, demo/ | `test_dashboard.py`, `test_demo.py` | Pass. The demo video is not regenerated: the owner's step |
| INV-16 | prefs.py:134 | `test_saved_layouts.py`, `test_layouts.py`, `test_saved_group.py` | Pass: a settings file without a keyset loads as Default |
| INV-17 | | `InATerminal` in `test_keysets.py`; the contract proof | Pass |
| INV-18 | | The new tests against the base commit | They cannot pass there: it has no keysets. The key table passes there, as it must |
| INV-22 | | `bench.py` on the base commit and on the change | Pass: `frame.busy.160x45` median 1.9 to 2.1 ms, the same as the base commit; refreshes the same. The other measures of the initiative (shares of one core, one-minute averages): NOT VERIFIED |

Whole suite on the final code: 89 of 90 unit test files, `test_interactions.py` and `test_contract_proof.py` pass. `test_recorded_drags.py` failed in that run and in 2 of 5 repeats, each time together with the base commit; with a steady clock it passed 4 times out of 4.

**The clock of the computer the tests ran on** steps back about 1.7 s every 32 s. The app times messages, and stamps its recordings, by that clock, so some terminal checks fail now and then, on the base commit too: run at the same moments, both versions failed the same message checks and the same drag check. The first full proof had 19 failing cells of 12,915 for this reason; each passed 4 times out of 4 when repeated. The proof counted above gave the app a clock that never steps. In that run 6 cells at 46 columns still failed, because three proofs ran side by side; run one at a time, 46 columns has none.

The owner's normal session with Default, which the ticket asks for before acceptance, is still to do.

## Review

Level `low`, done inline by the builder, not `high` as planned: the higher levels start reviewer subagents, and the owner has not asked for those. The whole change was read once more after it was built, for correctness and for the repo's rules. No defect was found in that pass.
