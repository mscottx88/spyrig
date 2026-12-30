---
id: 3
type: story
title: "Keysets of your own"
parent: epic-keymaps-and-keymap-editor
covers: [E04-REQ-27, E04-REQ-28, E04-REQ-29, E04-REQ-30, E04-REQ-48, E04-REQ-49]
okrs: [OKR-1]
invariants: [INV-1, INV-2, INV-5, INV-6, INV-10, INV-11, INV-12, INV-16, INV-17, INV-18, INV-22]
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor.md
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - scripts/spyrig/dash_layouts.py
  - scripts/spyrig/named.py
  - scripts/spyrig/helptext.py
  - scripts/tests/contract_proof.py
after: [2]
refined: true
hitl: false
risk: low
---

# Keysets of your own

## Description

A user copies, renames, switches and deletes their own keysets, and the built-in ones stay protected.

## Requirements

- **E04-REQ-27 — Copy:** WHEN the user copies a keyset, spyrig shall add a keyset with the same keys under a new name.
- **E04-REQ-28 — Rename:** WHEN the user renames a keyset of their own, spyrig shall keep its keys under the new name.
- **E04-REQ-29 — Delete:** WHEN the user confirms deleting a keyset of their own, spyrig shall remove that keyset.
- **E04-REQ-30 — Active one deleted:** WHEN the user deletes the active keyset, spyrig shall make Default active.
- **E04-REQ-48 — Built-in keysets protected:** IF the user tries to rename or delete a built-in keyset, THEN spyrig shall refuse and say that the keyset is built in.
- **E04-REQ-49 — Name taken:** IF the user gives a keyset a name that another keyset has, THEN spyrig shall refuse the name and say why.

## Invariants & Boundaries

- Binding invariants: `INV-1` (Observer only), `INV-2` (Nothing leaves the machine), `INV-5` (No giant files), `INV-6` (One-way imports), `INV-10` (No personal paths), `INV-11` (Help copies agree), `INV-12` (Demo current), `INV-16` (Old state loads), `INV-17` (Proved end to end), `INV-18` (Fail first), `INV-22` (Performance gate)
- Must not change: The saved layouts list and its keys work as before.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E04-REQ-27 | Copy "My keys", and copy Vim | A keyset with the same keys under a new name | Journey |
| E04-REQ-28 | Rename the copy "laptop" | The same keys under "laptop" | Journey |
| E04-REQ-29, 30 | Delete "laptop" while it is active, and confirm | It is gone and Default is active; without the confirmation nothing changes | Journey; unit test |
| E04-REQ-48 | Rename and delete Default, Vim and Arrows | Refused: the keyset is built in | Unit test |
| E04-REQ-49 | Give a keyset the name of another one, a built-in one included | Refused, with the reason | Unit test |
| INV-16 | Keysets saved by story 2 | They load and can be copied, renamed and deleted | Unit test |
| INV-22 | The benches | No measure below Passable | `bench.py` |
| INV-5, INV-6, INV-10 | The changed modules | Under 1,500 lines, imports one way, no home paths | `test_split.py`, `test_no_personal_paths_in_shipped_files` |
| INV-11, INV-12 | The new keys and screens | Every help copy and the demo scenes show them | Full suite, `test_demo.py` |
| INV-17, INV-18 | The new tests | They run in a real terminal, and fail on the base commit | Recorded in the result file |

Verify: Copy "My keys", rename the copy "laptop", switch between the two, delete "laptop" while it is active: Default is active and "My keys" is still there.

## References

- parent — _bmad-output/initiative-spyrig-v1/tickets/epic-keymaps-and-keymap-editor/epic-keymaps-and-keymap-editor.md, section Requirements
- prd — _bmad-output/initiative-spyrig-v1/tickets/epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor.md, sections Journeys and flows, and Rules, edge cases and failure modes
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md

## Notes

- Unlike the saved layouts list, a built-in keyset can be copied: copying is how a user starts from Vim or Arrows.
