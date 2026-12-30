---
id: 2
type: story
title: "Change a key by pressing it"
parent: epic-keymaps-and-keymap-editor
covers: [E04-REQ-09, E04-REQ-10, E04-REQ-11, E04-REQ-12, E04-REQ-13, E04-REQ-14, E04-REQ-15, E04-REQ-16, E04-REQ-17, E04-REQ-18, E04-REQ-19, E04-REQ-20, E04-REQ-21, E04-REQ-22, E04-REQ-23, E04-REQ-24, E04-REQ-25, E04-REQ-26, E04-REQ-35, E04-REQ-37, E04-REQ-39, E04-REQ-40, E04-REQ-41, E04-REQ-42, E04-REQ-43, E04-REQ-44, E04-REQ-45, E04-REQ-46, E04-REQ-50, E04-REQ-51]
okrs: [OKR-1]
invariants: [INV-1, INV-2, INV-5, INV-6, INV-10, INV-11, INV-12, INV-16, INV-17, INV-18, INV-22]
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor.md
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - scripts/spyrig/keyboard.py
  - scripts/spyrig/dash_keys.py
  - scripts/spyrig/dash_menus.py
  - scripts/spyrig/dash_layouts.py
  - scripts/spyrig/lists.py
  - scripts/spyrig/named.py
  - scripts/spyrig/helptext.py
  - scripts/tests/contract_proof.py
after: [1]
refined: true
hitl: false
risk: medium
---

# Change a key by pressing it

## Description

A user finds any command in the keymap editor, gives it a new key by pressing it, and the key still works after a restart.

## Requirements

- **E04-REQ-09 — Every command listed:** The keymap editor shall list every command of every screen.
- **E04-REQ-10 — What a row shows:** Each row of the keymap editor shall show the command, its keys, every screen it works on and whether the keys come from a preset or the user.
- **E04-REQ-11 — Filter:** WHEN the user types in the filter, the keymap editor shall list only the commands whose name, key or screen matches.
- **E04-REQ-12 — Search by key:** WHEN the user presses a key in the search-by-key mode, the keymap editor shall list only the commands that use that key.
- **E04-REQ-13 — Start an edit:** WHEN the user clicks a row's edit icon or presses Enter on the row, the keymap editor shall open the key listener for that command.
- **E04-REQ-14 — First press taken:** WHEN the first key arrives in the key listener, the key listener shall show that key as the new one, Enter, Esc and Tab included.
- **E04-REQ-15 — Apply:** WHEN the user presses Enter after a key has arrived, the key listener shall apply that key to the command.
- **E04-REQ-16 — Taken key named:** IF the new key is already used on any screen where the command works, THEN the key listener shall name the commands that use it.
- **E04-REQ-17 — Must-keep keys:** IF a change would leave an arrow key, Enter, Esc or Tab without a command on a screen, THEN spyrig shall refuse the change and say why.
- **E04-REQ-18 — Nothing arrived:** IF no key arrives within 10 seconds, THEN the key listener shall say that the terminal sent nothing and stay open.
- **E04-REQ-19 — Same signal:** IF the terminal sends the same signal for the pressed combination as for another key, THEN the key listener shall show the key that spyrig receives.
- **E04-REQ-20 — Cancel:** WHEN the user presses Esc after a key has arrived, or clicks Cancel, the key listener shall close and change nothing.
- **E04-REQ-21 — Presets stay as they are:** IF the user changes a key while a built-in keyset is active, THEN spyrig shall make the change in a new keyset of the user's named "My keys" and make that keyset active.
- **E04-REQ-22 — Saved at once:** WHEN a change is applied, spyrig shall save the keyset.
- **E04-REQ-23 — Several keys:** The keymap editor shall let a command have more than one key.
- **E04-REQ-24 — Remove a key:** WHEN the user removes a key from a command, spyrig shall stop acting on that key for that command.
- **E04-REQ-25 — A way back in:** IF a change would leave the keymap editor without a key, THEN spyrig shall keep its Tools menu item working.
- **E04-REQ-26 — Reset one command:** WHEN the user resets a command, spyrig shall give the command the keys of the preset its keyset was made from.
- **E04-REQ-35 (OKR-1) — New windows proved:** WHEN the contract proof runs, the proof shall check the keyset list and the keymap editor as window kinds of their own.
- **E04-REQ-37 — Shared commands:** WHEN the user changes the keys of a command that works on several screens, spyrig shall apply the change on all of them.
- **E04-REQ-39 — Open the editor:** WHEN the user presses `e` in the keyset list or chooses Tools > Keymap editor…, spyrig shall open the keymap editor on the active keyset.
- **E04-REQ-40 — Swap, replace or cancel:** IF the new key is already used on any screen where the command works, THEN the key listener shall offer swap, replace and cancel.
- **E04-REQ-41 — Swap:** WHEN the user chooses swap, spyrig shall give the other command the key that the new key takes the place of.
- **E04-REQ-42 — Replace:** WHEN the user chooses replace, spyrig shall remove the new key from the other command.
- **E04-REQ-43 — Change one key:** WHEN the user edits a key of a command, spyrig shall replace only that key.
- **E04-REQ-44 — Add a key:** WHEN the user adds a key to a command, spyrig shall keep the command's other keys.
- **E04-REQ-45 — Reset meets a taken key:** IF a reset would give a command a key that another command now uses on the same screen, THEN spyrig shall offer swap, replace and cancel.
- **E04-REQ-46 — Reserved keys:** IF the user presses Ctrl+C or Ctrl+Z in the key listener, THEN spyrig shall stop or suspend as it does everywhere else.
- **E04-REQ-50 — "My keys" taken:** IF "My keys" exists when a change to a built-in keyset needs a new keyset, THEN spyrig shall name the new keyset "My keys 2", or the next free number.
- **E04-REQ-51 — No save over an unreadable file:** WHILE the saved keysets cannot be read, spyrig shall refuse to save a keyset and say why.

## Invariants & Boundaries

- Binding invariants: `INV-1` (Observer only), `INV-2` (Nothing leaves the machine), `INV-5` (No giant files), `INV-6` (One-way imports), `INV-10` (No personal paths), `INV-11` (Help copies agree), `INV-12` (Demo current), `INV-16` (Old state loads), `INV-17` (Proved end to end), `INV-18` (Fail first), `INV-22` (Performance gate)
- Must not change: Default, Vim and Arrows keep their keys, whatever the user edits. The digits 1 to 9 keep picking numbered rows. Ctrl+C and Ctrl+Z keep stopping and suspending spyrig.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E04-REQ-09, 10, 39 | Press `e` in the keyset list; choose Tools > Keymap editor… | Every command of every screen, with its keys, screens and source | Journey; a test that no command is missing |
| E04-REQ-11, 12 | Filter "find"; search by pressing a key | Only the matching commands | Unit test and journey |
| E04-REQ-13, 14, 15, 22 | Enter or a click on the edit icon, a key, then Enter | The listener shows the key, applies it and saves the keyset; Enter, Esc and Tab can each be the key | Journey; unit test |
| E04-REQ-16, 40, 41, 42 | A key already used on a screen where the command works | The commands are named; swap trades the keys, replace takes the key from the other, cancel changes nothing | Unit test for each choice, and one journey |
| E04-REQ-16, no conflict | A key used only on screens where the command does not work | Applied without a question | Unit test |
| E04-REQ-17 | A change that leaves an arrow, Enter, Esc or Tab without a command on a screen | Refused, with the reason | Unit test for each key |
| E04-REQ-18, 19 | No key for 10 seconds; Ctrl+I | "The terminal sent nothing", still open; Tab is shown | Unit test |
| E04-REQ-20 | Esc after a key; Cancel | The listener closes and nothing changes | Unit test |
| E04-REQ-21, 50 | A change with Default active, without and with a "My keys" | A new keyset "My keys", then "My keys 2", active; Default and the first "My keys" are unchanged | Journey |
| E04-REQ-23, 24, 43, 44 | Add a second key, change it, remove the first | Both work; only the picked one changes; the removed one does nothing | Unit test |
| E04-REQ-25 | The editor's own keys removed | Tools > Keymap editor… still opens it | Unit test |
| E04-REQ-26, 45 | Reset a command; reset one whose key is now taken | The preset's keys are back; swap, replace or cancel is offered | Unit test |
| E04-REQ-35 (OKR-1) | The proof with the keymap editor as a window kind | Its cells run and report 0 failing checks | Contract proof |
| E04-REQ-37 | Change the key of search | The new key searches on every screen that has search | Unit test and journey |
| E04-REQ-46 | Ctrl+C and Ctrl+Z in the listener | spyrig stops; spyrig suspends | Real-terminal check |
| E04-REQ-51 | A change while the keysets file cannot be read | Refused, with the reason; the file is unchanged | Unit test |
| INV-16 | A keyset choice saved by story 1 | It loads | Unit test |
| INV-22 | The benches | No measure below Passable | `bench.py` |
| INV-5, INV-6, INV-10 | The changed modules | Under 1,500 lines, imports one way, no home paths | `test_split.py`, `test_no_personal_paths_in_shipped_files` |
| INV-11, INV-12 | The new keys and screens | Every help copy and the demo scenes show them | Full suite, `test_demo.py` |
| INV-17, INV-18 | The new tests | They run in a real terminal, and fail on the base commit | Recorded in the result file |

Verify: Press K, then e, filter "find", press Enter on Find, press a free key and Enter: the key works at once in a new keyset "My keys", and still works after a restart.

## References

- parent — _bmad-output/initiative-spyrig-v1/tickets/epic-keymaps-and-keymap-editor/epic-keymaps-and-keymap-editor.md, section Requirements
- prd — _bmad-output/initiative-spyrig-v1/tickets/epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor.md, sections Journeys and flows, and Rules, edge cases and failure modes
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md

## Notes

- The key listener needs the key as it was pressed, before the key reader renames it (`h` must show as `h`, not as an arrow).
- Until story 3, a keyset the user made can be chosen but not copied, renamed or deleted.
