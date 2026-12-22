---
id: 5
type: bug
title: "Help at 9 or 10 rows shows no body line"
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

# Help at 9 or 10 rows shows no body line

## Description

With the terminal 9 or 10 rows tall, the help screen shows no line of its body.

## Reproduction

Not yet written: the builder records exact steps, actual output and expected output when this bug is refined.

## Acceptance Criteria

- **BUG-01 — Expected behavior:** WHILE the terminal is 9 or 10 rows tall, the help screen shall show at least one body line.
- **BUG-02 — Regression tests:** WHEN the test suite runs, new regression tests shall fail without the fix and pass across affected cases.
- **BUG-03 — No-change proof:** IF the reproduction passes on current code, THEN the implementer shall record proof in `Notes` (superseding `BUG-01` and `BUG-02`).

## References

- parent — none
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Scope and non-goals (In v1, outside the epics)
