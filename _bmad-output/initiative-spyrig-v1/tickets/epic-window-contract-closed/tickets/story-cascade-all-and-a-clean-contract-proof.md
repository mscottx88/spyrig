---
id: 5
type: story
title: "Cascade all, and a clean contract proof"
parent: epic-window-contract-closed
covers: [E02-REQ-27, E02-REQ-28, E02-REQ-29]
okrs: [OKR-1, OKR-2]
invariants: [INV-11, INV-12, INV-14, INV-17, INV-18, INV-22]
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - scripts/spyrig/windows.py
  - scripts/spyrig/windows_base.py
  - scripts/spyrig/dash_menus.py
  - scripts/spyrig/helptext.py
after: [4]
refined: true
hitl: false
risk: medium
---

# Cascade all, and a clean contract proof

## Description

Cascade all undocks and cascades every window on the screen, W r brings the default back, and the contract proof reports 0 failures. This closes the epic's OKR-1 target.

## Requirements

- **E02-REQ-27 — Cascade all:** WHEN the user chooses cascade all, spyrig shall undock and cascade every window on the screen, the tree and session window included.
- **E02-REQ-28 — Back from a cascade:** WHEN the user presses W r after a cascade, spyrig shall restore the default layout in one step.
- **E02-REQ-29 (OKR-1) — Zero failures:** WHEN the contract proof runs on the epic's final commit, the proof shall report 0 failing checks.

## Invariants & Boundaries

- Binding invariants: `INV-11` (Help copies agree), `INV-12` (Demo current), `INV-14` (Motion can stop), `INV-17` (Proved end to end), `INV-18` (Fail first), `INV-22` (Performance gate)
- Must not change: Cascade all adds no undo of its own; the existing z undo is unchanged.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E02-REQ-27 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-28 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-29 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| INV-22 | The frame bench with every window cascaded | frame.busy.160x45 stays within OKR-2 Passable | Bench |

Verify: Open help and settings, choose cascade all: every window, tree and session window included, is undocked and cascaded; W r restores the default layout; the full suite's contract proof reports 0 failing checks.

## References

- parent — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/epic-window-contract-closed.md, section Requirements
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md

## Notes

- From 2.3: at 78 columns a session window coming off its full size floats at 46 columns (_loose's 3/5), hiding the docked tree; the proof's process tree/C2/keys at 78x24 is listed C16 for this (deferred-work.md).
