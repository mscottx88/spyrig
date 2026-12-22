---
id: 2
type: story
title: "Every window comes back where it was"
parent: epic-window-contract-closed
covers: [E02-REQ-06, E02-REQ-07, E02-REQ-08, E02-REQ-09, E02-REQ-10, E02-REQ-11]
okrs: []
invariants: [INV-9, INV-16, INV-17, INV-18]
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - scripts/spyrig/windows_groups.py
  - scripts/spyrig/dash_desk.py
  - scripts/spyrig/dash_viewer.py
  - scripts/spyrig/prefs.py
after: [1]
refined: true
hitl: false
risk: medium
---

# Every window comes back where it was

## Description

After a restart, a reopen or a reset, the viewer, edge-docked dialogs, pulled-out boxes, docked settings and process windows are back where the user left them. It closes gaps G3, G4, G6, G7 and G8 and departure D3.

## Requirements

- **E02-REQ-06 — Viewer remembered:** WHEN spyrig restarts, spyrig shall reopen the transcript viewer at its saved place and size.
- **E02-REQ-07 — Edge dock remembered:** WHEN spyrig restarts, spyrig shall restore each dialog docked at an edge to that edge.
- **E02-REQ-08 — Pulled-out box remembered:** WHEN spyrig restarts, spyrig shall restore each pulled-out box at its saved place.
- **E02-REQ-09 — Docked dialog reopens docked:** WHEN the user reopens a closed docked dialog, spyrig shall open the dialog where it was docked.
- **E02-REQ-10 — Group restore is whole:** WHEN the user restores a minimized tree group from the window list, spyrig shall restore every member, its process window included.
- **E02-REQ-11 — Reset maximizes the process window:** WHEN the user resets the layout with W r, spyrig shall show an open process window maximized.

## Invariants & Boundaries

- Binding invariants: `INV-9` (Clean exit), `INV-16` (Old state loads), `INV-17` (Proved end to end), `INV-18` (Fail first)
- Must not change: A fresh start's default layout looks the same as before.
- Must not change: Saved settings from older versions keep loading (INV-16).

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E02-REQ-06 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-07 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-08 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-09 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-10 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-11 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| INV-16 | Settings and layouts saved by the base commit | They load, and a fresh start looks the same as before | Golden screens and a saved-prefs test |

Verify: Dock settings at the right edge, pull a box out, open the viewer, quit and restart: all three are where they were; then W r shows the process window maximized.

## References

- parent — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/epic-window-contract-closed.md, section Requirements
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
