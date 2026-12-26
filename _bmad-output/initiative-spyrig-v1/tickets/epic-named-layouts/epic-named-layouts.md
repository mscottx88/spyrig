---
type: epic
title: "Named layouts"
parent: initiative-spyrig-v1
covers: [E03, CAP-7]
okrs: [OKR-1]
invariants: [INV-1, INV-2, INV-5, INV-6, INV-10, INV-11, INV-12, INV-16, INV-17, INV-18, INV-22]
sources:
  - _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md
companions: []
after:
  - epic-window-contract-closed
refined: false
status: dropped
risk: medium
---

# Named layouts

## Description

A user saves, switches and restores named layouts, with presets alongside and reset always available.

## Outcome

A spyrig user saves a layout as "review", restarts, and it comes back; the contract's saved-layouts capability passes (OKR-1).

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Failing window kind × capability checks in the real-terminal contract proof | 36 fail on cf1c327 | 0 fail (owner) | 0 fail, every skip named by the contract | 0 fail at 160x45, 78x24 and 46 columns, in all three test themes | Contract proof run on the release commit | not sliced yet |

## Invariants

- **INV-1 — Observer only:** spyrig shall never send input to Claude Code.
- **INV-2 — Nothing leaves the machine:** spyrig shall never send session data off the machine.
- **INV-5 — No giant files:** No module in `scripts/spyrig/` shall pass 1,500 lines.
- **INV-6 — One-way imports:** Each module shall import only modules above it in the declared order.
- **INV-10 — No personal paths:** No repository file shall hold an absolute home path.
- **INV-11 — Help copies agree:** A change to keys, settings or flags shall update every copy of the help in the same change.
- **INV-12 — Demo current:** A user-visible change shall update the demo scenes and narration in the same change.
- **INV-16 — Old state loads:** spyrig shall load settings and layouts that older versions saved.
- **INV-17 — Proved end to end:** Each user-visible behavior shall have a real-terminal check.
- **INV-18 — Fail first:** A new behavior's tests shall fail on the base commit before the change lands.
- **INV-22 — Performance gate:** IF a change drops a measure of OKR-2 to OKR-5 below its Passable band, THEN the local gate shall fail the change.

## Done when

- Saving a layout as "review", restarting and switching to it restores every window where it was.
- Layouts saved by older versions still load (INV-16).
- The contract proof's saved-layouts checks pass (OKR-1).

## Boundaries

- Non-goal: keysets; owner: epic-keymaps-and-keymap-editor, which reuses this epic's picker and storage shape.
- Touch point: the saved window state; owner: epic-window-contract-closed.

## References

- parent — _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md, section Capabilities
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Epic map, E03 (the "Saved for this epic" list)

## Notes

- Dropped: 2026-12-26 (owner) epic-window-contract-closed builds all of it in its story 7, Saved layouts, and zero failures.
