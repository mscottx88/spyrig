---
id: 1
type: story
title: "The contract proof runs from the repository's tests"
parent: epic-window-contract-closed
covers: [E02-REQ-01, E02-REQ-02, E02-REQ-03, E02-REQ-04, E02-REQ-05]
okrs: [OKR-1]
invariants: [INV-1, INV-10, INV-17, INV-18, INV-22]
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - scripts/tests/pty_app.py
  - scripts/tests/test_interactions.py
  - scripts/spyrig/windows.py
after: []
refined: true
hitl: false
risk: high
---

# The contract proof runs from the repository's tests

## Description

A builder runs the full suite and gets the contract proof's report: one cell per window kind and capability, gaps red. It settles the real baseline (OQ-9) every later story is measured against.

## Requirements

- **E02-REQ-01 (OKR-1) — Proof covers the contract:** WHEN the full suite runs, the contract proof shall check every window kind against capabilities C1 to C15 by mouse, keys and menu.
- **E02-REQ-02 — Proof runs the real app:** The contract proof shall drive the real application in a real pty and judge each check from window state and screen.
- **E02-REQ-03 (OKR-1) — Proof reports each cell:** WHEN the contract proof finishes, the proof shall report pass, fail or a named skip for each window kind and capability.
- **E02-REQ-04 — Proof shows failures:** IF a contract check fails, THEN the proof shall show the screen before and after the failing action.
- **E02-REQ-05 (OKR-1) — Proof sizes and themes:** WHEN all sizes and themes are requested, the contract proof shall run at 160x45, 78x24 and 46 columns in phosphor, mono and terminal.

## Invariants & Boundaries

- Binding invariants: `INV-1` (Observer only), `INV-10` (No personal paths), `INV-17` (Proved end to end), `INV-18` (Fail first), `INV-22` (Performance gate)
- Must not change: The suite's run time stays under 10 minutes on the owner's machine (OKR-7 Good).

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E02-REQ-01 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-02 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-03 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-04 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-05 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| Baseline | The proof on this story's base commit | The report's pass, fail and skip counts are written into the contract's section 6 as the new baseline, settling OQ-9 | Read the report and the contract |

Verify: Run the full suite; the proof report lists every kind from the contract against C1 to C15, each cell pass, fail or a named skip, and the failing cells match the contract's open gaps.

## References

- parent — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/epic-window-contract-closed.md, section Requirements
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
