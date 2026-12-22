---
id: 3
type: bug
title: "Text with U+FE0F or U+200D gets the wrong width"
parent: none
covers: []
invariants: [INV-21]
context:
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md
after: []
refined: false
hitl: false
risk: low
severity: P3
---

# Text with U+FE0F or U+200D gets the wrong width

## Description

Text holding the variation selector U+FE0F or the zero-width joiner U+200D is measured with the wrong width, so rows misalign. The width rule is the owner's call.

## Reproduction

Not yet written: the builder records exact steps, actual output and expected output when this bug is refined.

## Acceptance Criteria

- **BUG-01 — Expected behavior:** WHEN a row holds U+FE0F or U+200D, spyrig shall measure its width by the owner's chosen rule.
- **BUG-02 — Regression tests:** WHEN the test suite runs, new regression tests shall fail without the fix and pass across affected cases.
- **BUG-03 — No-change proof:** IF the reproduction passes on current code, THEN the implementer shall record proof in `Notes` (superseding `BUG-01` and `BUG-02`).

## References

- parent — none
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Scope and non-goals (In v1, outside the epics)
