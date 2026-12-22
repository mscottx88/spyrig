---
id: 2
type: bug
title: "An agent of a resumed workflow whose earlier attempt died stays inactive forever"
parent: none
covers: []
invariants: [INV-15, INV-21]
context:
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md
after: []
refined: false
hitl: false
risk: medium
severity: P2
---

# An agent of a resumed workflow whose earlier attempt died stays inactive forever

## Description

An agent of a resumed workflow whose earlier attempt died reads "inactive" for the rest of the session. It shall read "stopped".

## Reproduction

Not yet written: the builder records exact steps, actual output and expected output when this bug is refined.

## Acceptance Criteria

- **BUG-01 — Expected behavior:** WHEN a workflow resumes after an earlier attempt's agent died, spyrig shall show that agent as stopped, not inactive.
- **BUG-02 — Regression tests:** WHEN the test suite runs, new regression tests shall fail without the fix and pass across affected cases.
- **BUG-03 — No-change proof:** IF the reproduction passes on current code, THEN the implementer shall record proof in `Notes` (superseding `BUG-01` and `BUG-02`).

## References

- parent — none
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Scope and non-goals (In v1, outside the epics)
