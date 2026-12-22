---
id: 6
type: bug
title: "Folded tree rows hide a running row"
parent: none
covers: []
invariants: [INV-21]
context:
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md
after: []
refined: false
hitl: false
risk: medium
severity: P2
---

# Folded tree rows hide a running row

## Description

Folding rows in the process tree can hide a row that is still running, so the user misses live work.

## Reproduction

Not yet written: the builder records exact steps, actual output and expected output when this bug is refined.

## Acceptance Criteria

- **BUG-01 — Expected behavior:** WHILE a process is running, spyrig shall keep its tree row visible when the user folds rows above it.
- **BUG-02 — Regression tests:** WHEN the test suite runs, new regression tests shall fail without the fix and pass across affected cases.
- **BUG-03 — No-change proof:** IF the reproduction passes on current code, THEN the implementer shall record proof in `Notes` (superseding `BUG-01` and `BUG-02`).

## References

- parent — none
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Scope and non-goals (In v1, outside the epics)
