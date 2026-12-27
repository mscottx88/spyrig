---
id: 2
type: story
title: "Opened processes come back"
parent: epic-many-process-windows
covers: [E01-REQ-16, E01-REQ-17, E01-REQ-18, E01-REQ-19]
okrs: [OKR-1]
invariants: [INV-5, INV-6, INV-16, INV-17, INV-18, INV-22]
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - scripts/spyrig/dash_process.py
  - scripts/spyrig/dash_panes.py
  - scripts/spyrig/dash_layouts.py
  - scripts/spyrig/dash_session.py
  - scripts/spyrig/prefs.py
after: [1]
refined: true
hitl: false
risk: medium
---

# Opened processes come back

## Description

The process windows beside the tree return as they were after a restart, a session switch, or choosing a saved layout.

## Requirements

- **E01-REQ-16 — Back after a restart:** WHEN spyrig restarts, spyrig shall reopen each process window beside the tree at its saved place among the others.
- **E01-REQ-17 — Back after a session switch:** WHEN the user returns to a session, spyrig shall show its process windows as they were left.
- **E01-REQ-18 — Saved in a layout:** WHEN the user chooses a saved layout, spyrig shall arrange the process windows beside the tree as that layout has them.
- **E01-REQ-19 — Gone process skipped:** IF a saved process is no longer listed, THEN spyrig shall skip its window and give its room to the others.

## Invariants & Boundaries

- Binding invariants: `INV-5` (No giant files), `INV-6` (One-way imports), `INV-16` (Old state loads), `INV-17` (Proved end to end), `INV-18` (Fail first), `INV-22` (Performance gate)
- Must not change: Settings and layouts saved by 0.2.11 load as they do today. `--once` and `--fresh` restore no process window.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E01-REQ-16 | 3 windows beside the tree, one resized, one a tab; quit and start again | The same windows at the same places | Real-terminal journey |
| E01-REQ-17 | Another session shown, then the first again | Its windows are as they were left | Unit test and a journey |
| E01-REQ-18 | A layout saved with 3 windows, all closed, the layout chosen | The 3 windows are where the layout has them | Contract proof C15 and a journey |
| E01-REQ-19 | A saved process missing from the session at the start | The others fill its room; no message, no error | Unit test |
| INV-16 | State and layouts written by 0.2.11 | They load as before | Unit test on the saved shapes |

Verify: Open 3 processes beside the tree, resize one, restart: all 3 are back at their sizes. Save the layout, close them, choose it: they are back again.

## References

- parent — _bmad-output/initiative-spyrig-v1/tickets/epic-many-process-windows/epic-many-process-windows.md, section Requirements
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Epic map, E01

## Notes

- This story supersedes the rule that a process beside the tree is never saved, recorded in the tests and the code; the PRD's saved list (owner) asks for the windows to come back.
- From story 1.1's review: sizes set by hand in one session's process windows are evened out when a process opens beside the tree in another session (stands_tile rebuilds the shared group); E01-REQ-17 must keep them.
