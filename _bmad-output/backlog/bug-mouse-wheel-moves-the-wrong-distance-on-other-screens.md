---
id: 4
type: bug
title: "The mouse wheel does not move 3 lines a notch on other screens"
parent: none
covers: []
invariants: [INV-17]
context:
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md
after: []
refined: false
hitl: false
risk: low
severity: P3
---

# The mouse wheel does not move 3 lines a notch on other screens

## Description

On screens other than the main one, a mouse wheel notch does not move 3 lines.

## Reproduction

Not yet written: the builder records exact steps, actual output and expected output when this bug is refined.

## Acceptance Criteria

- **BUG-01 — Expected behavior:** WHEN the user turns the mouse wheel one notch on any screen, spyrig shall move that screen 3 lines.
- **BUG-02 — Regression tests:** WHEN the test suite runs, new regression tests shall fail without the fix and pass across affected cases.
- **BUG-03 — No-change proof:** IF the reproduction passes on current code, THEN the implementer shall record proof in `Notes` (superseding `BUG-01` and `BUG-02`).

## References

- parent — none
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Scope and non-goals (In v1, outside the epics)
