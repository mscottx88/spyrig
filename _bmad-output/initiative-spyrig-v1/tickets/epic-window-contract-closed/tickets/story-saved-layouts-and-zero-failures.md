---
id: 7
type: story
title: "Saved layouts, and zero failures"
parent: epic-window-contract-closed
covers: [E02-REQ-29, E02-REQ-36, E02-REQ-37, E02-REQ-38, E02-REQ-39, E02-REQ-40, E02-REQ-41, E02-REQ-42, E02-REQ-43, E02-REQ-44, E02-REQ-45]
okrs: [OKR-1]
invariants: [INV-2, INV-5, INV-6, INV-11, INV-12, INV-16, INV-17, INV-18, INV-22]
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - scripts/spyrig/prefs.py
  - scripts/spyrig/windows.py
  - scripts/spyrig/dash_desk.py
  - scripts/spyrig/dash_menus.py
  - scripts/spyrig/helptext.py
  - scripts/tests/contract_proof.py
after: [6]
refined: true
hitl: false
risk: medium
---

# Saved layouts, and zero failures

## Description

A user saves the current layout under a name, switches between named layouts and the built-in Default, and copies, renames or deletes their own. It closes the contract proof's 17 C15 failures, so the proof reports 0.

## Requirements

- **E02-REQ-29 (OKR-1) — Zero failures:** WHEN the contract proof runs on the epic's final commit, the proof shall report 0 failing checks.
- **E02-REQ-36 — Save a layout:** WHEN the user saves the current layout under a name, spyrig shall store the place, size and state of every window under that name.
- **E02-REQ-37 — Switch layouts:** WHEN the user chooses a named layout or a preset, spyrig shall arrange the windows as that layout has them.
- **E02-REQ-38 — Copy a layout:** WHEN the user copies a layout, spyrig shall store the copy under a new name.
- **E02-REQ-39 — Rename a layout:** WHEN the user renames a named layout, spyrig shall keep its arrangement under the new name.
- **E02-REQ-40 — Delete a layout:** WHEN the user deletes a named layout, spyrig shall remove that layout from the list.
- **E02-REQ-41 — Presets alongside:** spyrig shall list its one built-in preset, Default (the layout W r restores), beside the user's named layouts.
- **E02-REQ-42 — Layouts survive a restart:** WHEN spyrig restarts, spyrig shall list every named layout saved before.
- **E02-REQ-43 — Reset always there:** WHILE a named layout is in use, spyrig shall restore the default layout on W r.
- **E02-REQ-44 — Unmatched windows ignored:** IF a chosen layout and the open windows do not match, THEN spyrig shall skip each window that is not there and leave each open window the layout does not name as it is, without a message.
- **E02-REQ-45 — One list for every session:** spyrig shall offer the same named layouts in every session.

## Invariants & Boundaries

- Binding invariants: `INV-2` (Nothing leaves the machine), `INV-5` (No giant files), `INV-6` (One-way imports), `INV-11` (Help copies agree), `INV-12` (Demo current), `INV-16` (Old state loads), `INV-17` (Proved end to end), `INV-18` (Fail first), `INV-22` (Performance gate)
- Must not change: `W r` and `W z` work as they do today. The layouts bar and Window > Tile, Columns, Rows and Cascade are unchanged. Keysets are not built here; the picker and the storage shape are made so keysets can reuse them (PRD, E03).

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E02-REQ-36, E02-REQ-37 | A layout saved, W r, then the layout chosen | Every window is where it was saved | Real-terminal journey |
| E02-REQ-38, E02-REQ-39, E02-REQ-40 | A layout copied, renamed and deleted | The list shows each change | Real-terminal journey |
| E02-REQ-41 | The layouts list on a fresh start | Default is listed, and choosing it gives the layout W r gives | Real-terminal journey |
| E02-REQ-42 | A restart after saving "review" | "review" is listed and restores its windows | Real-terminal journey |
| E02-REQ-43 | W r while a named layout is in use | The default layout; the named one is still listed | Real-terminal journey |
| E02-REQ-44 | A layout with a process window chosen after that process ended, with a dialog open that it does not name | The other windows are placed, the dialog stays as it was, and no message shows | Real-terminal journey |
| E02-REQ-45 | A layout saved in one session, then another session opened | The layout is listed there | Real-terminal journey |
| E02-REQ-29 | The contract proof at every size and theme | 0 failing checks | Contract proof in a real pty |
| INV-16 | Settings saved by 0.2.6 | They load, with the layout they held | Unit test on the saved shape |

Verify: Move the tree, pull a box out, save the layout as "review", press W r, restart, choose "review": every window is where it was. The contract proof reports 0 failing checks at every size and theme.

## References

- parent — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/epic-window-contract-closed.md, section Requirements
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/feature-baseline.md, section FR-24: Named layouts
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section E03: Named layouts

## Notes

- Decision: 2026-12-26 (owner) one preset ships built in: Default.
- Decision: 2026-12-26 (owner) a window that is not there, and an open window the layout does not name, are silently ignored.
- Decision: 2026-12-26 (owner) one saved list serves every session, as the one layout saved today does.
