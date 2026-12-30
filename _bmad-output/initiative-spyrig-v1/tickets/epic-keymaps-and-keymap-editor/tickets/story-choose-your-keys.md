---
id: 1
type: story
title: "Choose your keys"
parent: epic-keymaps-and-keymap-editor
covers: [E04-REQ-01, E04-REQ-02, E04-REQ-03, E04-REQ-04, E04-REQ-05, E04-REQ-06, E04-REQ-07, E04-REQ-08, E04-REQ-31, E04-REQ-32, E04-REQ-33, E04-REQ-34, E04-REQ-35, E04-REQ-36, E04-REQ-38, E04-REQ-47]
okrs: [OKR-1]
invariants: [INV-1, INV-2, INV-5, INV-6, INV-10, INV-11, INV-12, INV-16, INV-17, INV-18, INV-22]
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor.md
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - scripts/spyrig/keyboard.py
  - scripts/spyrig/dash_keys.py
  - scripts/spyrig/helptext.py
  - scripts/spyrig/dash_menus.py
  - scripts/spyrig/dash_layouts.py
  - scripts/spyrig/named.py
  - scripts/spyrig/prefs.py
  - scripts/tests/contract_proof.py
  - scripts/tests/bench.py
after: ["2.7"]
refined: true
hitl: false
risk: high
---

# Choose your keys

## Description

A user switches between the Default, Vim and Arrows keysets from a list, and every key and every shown key follows, also after a restart.

## Requirements

- **E04-REQ-01 — Three presets:** spyrig shall list the built-in keysets Default, Vim and Arrows beside the user's own keysets.
- **E04-REQ-02 — Active one marked:** The keyset list shall mark the active keyset with a mark or word.
- **E04-REQ-03 — Switch:** WHEN the user chooses a keyset, spyrig shall act on the keys of that keyset from the next key press.
- **E04-REQ-04 — Every copy follows:** spyrig shall show the active keyset's keys in the keys row, help, menus, footers, messages and settings descriptions.
- **E04-REQ-05 — Survives a restart:** WHEN spyrig restarts, spyrig shall use the keyset that was active before.
- **E04-REQ-06 — Default unchanged:** WHILE Default is active, spyrig shall give every key the command it has today.
- **E04-REQ-07 — Vim:** WHILE Vim is active, spyrig shall use `g` and `G` for first and last, Ctrl+D, Ctrl+U, Ctrl+F and Ctrl+B for scrolling, `n` and `N` for the next and previous match, `:` for the menu bar, `H J K L` in window mode and `b` for the gauge.
- **E04-REQ-08 — Arrows:** WHILE Arrows is active, spyrig shall offer a key without Ctrl or Alt for every command.
- **E04-REQ-31 — One list for every session:** spyrig shall offer the same keysets in every session.
- **E04-REQ-32 — Unreadable file:** IF the saved keysets cannot be read, THEN spyrig shall use Default, say so and leave the file unchanged.
- **E04-REQ-33 — Unknown entries:** IF a saved keyset names a command that this version does not have, THEN spyrig shall ignore that entry and keep it in the file.
- **E04-REQ-34 (OKR-1) — Presets proved:** WHEN the contract proof runs with Default, Vim or Arrows active, the proof shall report 0 failing checks at every size and theme it tests.
- **E04-REQ-35 (OKR-1) — New windows proved:** WHEN the contract proof runs, the proof shall check the keyset list and the keymap editor as window kinds of their own.
- **E04-REQ-36 — Translation cost:** spyrig shall translate a key to its command in under 10 µs.
- **E04-REQ-38 — Open the keyset list:** WHEN the user presses `K` outside window mode in a built-in keyset, or chooses Tools > Keysets…, spyrig shall open the keyset list.
- **E04-REQ-47 — Typed text stays text:** WHILE a filter or a name prompt is open, spyrig shall treat printable keys as text in every keyset.

## Invariants & Boundaries

- Binding invariants: `INV-1` (Observer only), `INV-2` (Nothing leaves the machine), `INV-5` (No giant files), `INV-6` (One-way imports), `INV-10` (No personal paths), `INV-11` (Help copies agree), `INV-12` (Demo current), `INV-16` (Old state loads), `INV-17` (Proved end to end), `INV-18` (Fail first), `INV-22` (Performance gate)
- Must not change: With Default active, every key does what it does today and every screen looks as it does today, except the new `K` and Tools > Keysets…. Settings and layouts saved by 0.2.16 load as before.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E04-REQ-01, 02, 38 | Press `K`; choose Tools > Keysets… | The list shows Default, Vim and Arrows, the active one marked with a mark or word | Real-terminal journey |
| E04-REQ-03, 04 | Choose Vim, then Arrows | The next key press follows the new keyset; the keys row, help, menus, footers, messages and settings descriptions show its keys | Journey; a test that compares every shown key with the active keyset |
| E04-REQ-05 | Choose Vim, quit, start again | Vim is active | Journey |
| E04-REQ-06 | Every key on every screen with Default active | The same command as on the base commit | Table test recorded on the base commit |
| E04-REQ-07 | Each key the requirement names, with Vim active | Its command runs | Unit test for each key; Ctrl+D, Ctrl+U, Ctrl+F and Ctrl+B tried by hand in VS Code (E04-OQ-3) |
| E04-REQ-08 | Arrows active | Every command has a key without Ctrl or Alt | Test over every command |
| E04-REQ-31 | A second session | The same keysets are listed | Unit test |
| E04-REQ-32 | A keysets file that is not valid JSON | Default is active, a message says so, the file is byte for byte the same | Unit test |
| E04-REQ-33 | A saved keyset that names an unknown command | The entry is ignored, and is still in the file after a save | Unit test |
| E04-REQ-34 (OKR-1) | The proof with each preset active, at 160x45, 78x24 and 46 columns, in three themes | 0 failing checks | Contract proof |
| E04-REQ-35 (OKR-1) | The proof with the keyset list as a window kind | Its cells run and pass | Contract proof |
| E04-REQ-36 | The key translation benchmark | Under 10 µs for a key | `bench.py`, in the local gate |
| E04-REQ-47 | Letters typed at a filter and at a name prompt, with Vim active | They are text | Unit test |
| INV-1, INV-2 | Read the change | Keys go only to spyrig; keysets go only to a local file | Review |
| INV-16 | Settings and layouts from 0.2.16 | They load as before | Unit test on the saved shapes |
| INV-22 | The benches | No measure below Passable | `bench.py` |
| INV-5, INV-6, INV-10 | The changed modules | Under 1,500 lines, imports one way, no home paths | `test_split.py`, `test_no_personal_paths_in_shipped_files` |
| INV-11, INV-12 | The new keys and screens | Every help copy and the demo scenes show them | Full suite, `test_demo.py` |
| INV-17, INV-18 | The new tests | They run in a real terminal, and fail on the base commit | Recorded in the result file |

Verify: Press K, choose Vim: G goes to the last process, and the keys row, help and menus show Vim's keys. Restart: Vim is still active. Choose Default: every key does what it did before.

## References

- parent — _bmad-output/initiative-spyrig-v1/tickets/epic-keymaps-and-keymap-editor/epic-keymaps-and-keymap-editor.md, section Requirements
- prd — _bmad-output/initiative-spyrig-v1/tickets/epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor.md, sections Journeys and flows, and Rules, edge cases and failure modes
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md

## Notes

- Open question: E04-OQ-3, do Ctrl+F, Ctrl+B, Ctrl+D and Ctrl+U reach spyrig in VS Code's terminal? The builder tries them there. PgUp and PgDn scroll in every preset, so the answer does not hold up the story.
- High risk: beyond the criteria, the owner uses spyrig with Default for a normal session before the story is accepted.
- From the code: the key reader turns `h j k l`, `n`, `p`, `G` and `<` into arrows, pages and ends before any screen sees them, so a keyset must be applied where that happens. Each screen compares keys as fixed letters, and shown keys are fixed text in the help, menus and footers.
- From the code: the saved layouts' list and storage already do what the keyset list and file need, the unreadable file included.
- The keymap editor, its `e` key and its Tools item come with story 2.
