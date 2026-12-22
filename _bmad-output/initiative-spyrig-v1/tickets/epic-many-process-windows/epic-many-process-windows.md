---
type: epic
title: "Many process windows"
parent: initiative-spyrig-v1
covers: [E01, CAP-5, CAP-6]
okrs: [OKR-1]
invariants: [INV-1, INV-2, INV-5, INV-6, INV-9, INV-10, INV-11, INV-12, INV-13, INV-16, INV-17, INV-18, INV-21, INV-22]
sources:
  - _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md
companions:
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/extract-window-contract.md
after:
  - epic-window-contract-closed
refined: false
risk: high
---

# Many process windows

## Description

A user monitors many processes at once: each process is a window of its own, opened beside the tree and tiled with the others, each carrying its own details, which the user can undock.

## Outcome

A spyrig user clicks 3 processes in the tree and sees all 3 side by side, with the keys still in the tree, and every process window passes the contract (OKR-1).

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Failing window kind × capability checks in the real-terminal contract proof | 36 fail on cf1c327 | 0 fail (owner) | 0 fail, every skip named by the contract | 0 fail at 160x45, 78x24 and 46 columns, in all three test themes | Contract proof run on the release commit | not sliced yet |

## Invariants

- **INV-1 — Observer only:** spyrig shall never send input to Claude Code.
- **INV-2 — Nothing leaves the machine:** spyrig shall never send session data off the machine.
- **INV-5 — No giant files:** No module in `scripts/spyrig/` shall pass 1,500 lines.
- **INV-6 — One-way imports:** Each module shall import only modules above it in the declared order.
- **INV-9 — Clean exit:** WHEN spyrig exits by any path, spyrig shall restore the terminal modes.
- **INV-10 — No personal paths:** No repository file shall hold an absolute home path.
- **INV-11 — Help copies agree:** A change to keys, settings or flags shall update every copy of the help in the same change.
- **INV-12 — Demo current:** A user-visible change shall update the demo scenes and narration in the same change.
- **INV-13 — Contrast:** Each theme shall give text at least 4.5:1 contrast and marks at least 3:1.
- **INV-16 — Old state loads:** spyrig shall load settings and layouts that older versions saved.
- **INV-17 — Proved end to end:** Each user-visible behavior shall have a real-terminal check.
- **INV-18 — Fail first:** A new behavior's tests shall fail on the base commit before the change lands.
- **INV-21 — Color never alone:** spyrig shall show each state with a mark or word as well as its color.
- **INV-22 — Performance gate:** IF a change drops a measure of OKR-2 to OKR-5 below its Passable band, THEN the local gate shall fail the change.

## Done when

- Clicking 3 processes in the tree shows all 3 windows side by side, and the keys stay in the tree.
- Opened process tabs come back after a restart.
- The contract proof gains the process tab and details window kinds and reports 0 failures for them (OKR-1).
- A fresh start looks the same as before (golden screens).

## Boundaries

- Non-goal: the window contract gaps for other kinds; owner: epic-window-contract-closed.
- Touch point: the contract proof; owner: epic-window-contract-closed.

## References

- parent — _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md, section Capabilities
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Epic map, E01 (the "Saved for this epic" list)
- companion — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/extract-window-contract.md
