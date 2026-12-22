---
id: 7
type: bug
title: "The last_activity race gives a wrong activity time"
parent: none
covers: []
invariants: [INV-15]
context:
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md
after: []
refined: false
hitl: false
risk: medium
severity: P2
---

# The last_activity race gives a wrong activity time

## Description

A race on `last_activity` can leave a process with a wrong last-activity time, which skews its quiet and inactive states.

## Reproduction

Not yet written: the builder records exact steps, actual output and expected output when this bug is refined.

## Acceptance Criteria

- **BUG-01 — Expected behavior:** WHEN two refreshes update a process's last activity, spyrig shall keep the latest activity time.
- **BUG-02 — Regression tests:** WHEN the test suite runs, new regression tests shall fail without the fix and pass across affected cases.
- **BUG-03 — No-change proof:** IF the reproduction passes on current code, THEN the implementer shall record proof in `Notes` (superseding `BUG-01` and `BUG-02`).

## References

- parent — none
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Scope and non-goals (In v1, outside the epics)
