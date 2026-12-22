---
id: 4
type: story
title: "Every panel is a window"
parent: epic-window-contract-closed
covers: [E02-REQ-23, E02-REQ-24, E02-REQ-25, E02-REQ-26]
okrs: []
invariants: [INV-5, INV-6, INV-13, INV-16, INV-17, INV-18, INV-21]
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - scripts/spyrig/dash_panes.py
  - scripts/spyrig/dash_info.py
  - scripts/spyrig/panes.py
  - scripts/spyrig/windows.py
after: [2, 3]
refined: true
hitl: false
risk: high
---

# Every panel is a window

## Description

A process window's listing, a box alone on its page, and info's task list and details each become windows of their own, and W w closes a box. The proof gains these kinds and they pass C1 to C14.

## Requirements

- **E02-REQ-23 — Listing is a window:** spyrig shall show a process window's listing as a window that passes capabilities C1 to C14.
- **E02-REQ-24 — Lone box is a window:** spyrig shall show a box alone on its page as a window that passes capabilities C1 to C14.
- **E02-REQ-25 — Info parts are windows:** spyrig shall show info's task list and info's details as two windows that each pass capabilities C1 to C14.
- **E02-REQ-26 — Box closes by keys:** WHEN the user presses W w on a box, spyrig shall close that box and list it as closed in the window list.

## Invariants & Boundaries

- Binding invariants: `INV-5` (No giant files), `INV-6` (One-way imports), `INV-13` (Contrast), `INV-16` (Old state loads), `INV-17` (Proved end to end), `INV-18` (Fail first), `INV-21` (Color never alone)
- Must not change: A fresh start looks the same as before: the new windows start where those panels are today.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E02-REQ-23 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-24 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-25 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-26 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| INV-5 | The new window kinds | No module in scripts/spyrig/ passes 1,500 lines | test_split |

Verify: Open info and pull its task list out, drag it to the right edge and back; do the same with a listing and a lone box; W w on a box closes it and the window list marks it ✕.

## References

- parent — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/epic-window-contract-closed.md, section Requirements
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
