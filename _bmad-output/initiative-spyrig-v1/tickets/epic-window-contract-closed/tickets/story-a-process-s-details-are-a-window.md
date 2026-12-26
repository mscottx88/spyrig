---
id: 6
type: story
title: "A process's details are a window"
parent: epic-window-contract-closed
covers: [E02-REQ-30, E02-REQ-31, E02-REQ-32, E02-REQ-33, E02-REQ-34, E02-REQ-35]
okrs: [OKR-1]
invariants: [INV-5, INV-6, INV-11, INV-12, INV-16, INV-17, INV-18, INV-22]
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - scripts/spyrig/dash_process.py
  - scripts/spyrig/dash_drag.py
  - scripts/spyrig/dash_panes.py
  - scripts/spyrig/dash_desk.py
  - scripts/tests/contract_proof.py
after: [5]
refined: true
hitl: false
risk: high
---

# A process's details are a window

## Description

A process window's details become a window of their own: docked where they are today, pulled out by the user, always showing their own process. Opening a line of the listing opens its details, which closes the contract proof's 6 C1b failures.

## Requirements

- **E02-REQ-30 — Details is a window:** spyrig shall show a process window's details as a window that passes capabilities C1 to C14.
- **E02-REQ-31 — Details start docked:** WHEN a process window opens, spyrig shall dock its details window where the details pane is today.
- **E02-REQ-32 — Line opens its details:** WHEN the user opens a line of a process window's listing by mouse, keys or menu, spyrig shall bring the details out as a window of their own, on that line.
- **E02-REQ-33 — Details follow their process:** WHILE a details window is pulled out, spyrig shall show in it the line selected in its own process's listing.
- **E02-REQ-34 — Title names the process:** spyrig shall name the process and the line in the details window's title.
- **E02-REQ-35 — Reading keys stay:** WHEN the details window has the keys, spyrig shall wrap, find and copy with the keys that do so in the details pane today.

## Invariants & Boundaries

- Binding invariants: `INV-5` (No giant files), `INV-6` (One-way imports), `INV-11` (Help copies agree), `INV-12` (Demo current), `INV-16` (Old state loads), `INV-17` (Proved end to end), `INV-18` (Fail first), `INV-22` (Performance gate)
- Must not change: A fresh start looks the same as today. Opening a second process still works as it does now (epic-many-process-windows).

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E02-REQ-30 | The details window is a kind of the contract proof | Its cells pass for C1 to C14, by mouse, keys and menu | Contract proof in a real pty |
| E02-REQ-31 | A process opened on a fresh start | The screen is the same as before the change | Golden screens |
| E02-REQ-32 | Double-click, Enter and Process > Zoom on a line of the process window and of its listing | The details come out as a window of their own on that line; the 6 C1b cells pass | Contract proof in a real pty |
| E02-REQ-33 | Details pulled out, then another line selected in the listing | The details show the new line | Real-terminal journey |
| E02-REQ-34 | Details pulled out | The title names the process and the line | Real-terminal journey |
| E02-REQ-35 | `u`, `/` and `y` with the keys in the details window | Each does what it does in the details pane today | Unit tests and a real-terminal journey |
| INV-16 | A process window saved by 0.2.6 with its listing pulled out | It loads as it was | Unit test on the saved shape |

Verify: Open a process: its details sit where they do today. Pull them out, select another line in the listing and the details follow; restart, and they are where they were.

## References

- parent — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/epic-window-contract-closed.md, section Requirements
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/feature-baseline.md, section FR-15: Details window
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/extract-window-contract.md, section Multi-proc build behavior

## Notes

- Decision: 2026-12-26 (owner) opening a line while the details are docked beside the listing brings them out as a window of their own, one more window on the screen, as the contract proof's C1b check expects.
- Check beyond the criteria (high risk): the whole contract proof before and after, at every size and theme, with no cell going from pass to fail.
- The brief saved with the PRD (extract-window-contract.md, "Multi-proc build behavior") says: the title is `details · <process> · line N`; there is one details window for each process window; Tab goes between the listing and the details; Esc goes back to the listing.
