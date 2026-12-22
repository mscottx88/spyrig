---
type: epic
title: "Hover"
parent: initiative-spyrig-v1
covers: [E05, CAP-8]
okrs: [OKR-2]
invariants: [INV-1, INV-2, INV-5, INV-6, INV-10, INV-11, INV-12, INV-13, INV-14, INV-17, INV-18, INV-20, INV-21, INV-22]
sources:
  - _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md
companions: []
after: []
refined: false
risk: medium
---

# Hover

## Description

A user points at things to learn about them: what is under the pointer is highlighted, and tooltips and previews explain it.

## Outcome

A spyrig user rests the pointer on a truncated title and reads its full text, and frame time stays within OKR-2 Passable.

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-2 | Animation frame median and p99, bench `frame.busy.160x45` | median 4.2 ms | median ≤ 5 ms, p99 < 40 ms (owner) | median ≤ 4 ms, p99 < 20 ms | median ≤ 2 ms, p99 < 10 ms | Bench on every change; below Passable fails the change | not sliced yet |

## Invariants

- **INV-1 — Observer only:** spyrig shall never send input to Claude Code.
- **INV-2 — Nothing leaves the machine:** spyrig shall never send session data off the machine.
- **INV-5 — No giant files:** No module in `scripts/spyrig/` shall pass 1,500 lines.
- **INV-6 — One-way imports:** Each module shall import only modules above it in the declared order.
- **INV-10 — No personal paths:** No repository file shall hold an absolute home path.
- **INV-11 — Help copies agree:** A change to keys, settings or flags shall update every copy of the help in the same change.
- **INV-12 — Demo current:** A user-visible change shall update the demo scenes and narration in the same change.
- **INV-13 — Contrast:** Each theme shall give text at least 4.5:1 contrast and marks at least 3:1.
- **INV-14 — Motion can stop:** WHEN Motion is off, spyrig shall draw no animation.
- **INV-17 — Proved end to end:** Each user-visible behavior shall have a real-terminal check.
- **INV-18 — Fail first:** A new behavior's tests shall fail on the base commit before the change lands.
- **INV-20 — No flashing:** spyrig shall flash no more than 3 times a second.
- **INV-21 — Color never alone:** spyrig shall show each state with a mark or word as well as its color.
- **INV-22 — Performance gate:** IF a change drops a measure of OKR-2 to OKR-5 below its Passable band, THEN the local gate shall fail the change.

## Done when

- Resting on a truncated title shows its full text.
- Every tooltip's text is also reachable without a mouse.
- With hover on, the frame bench stays within OKR-2 Passable; with hover off, a moving pointer costs nothing.

## Boundaries

- Non-goal: link underline flicker, which the terminal controls (PRD, Later).

## References

- parent — _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md, section Capabilities
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Epic map, E05 (the "Saved for this epic" list)

## Notes

- Open question: OQ-8 hover default: on or off; owner, in E05.
- Open question: owner idea 2026-12-22, not yet in the PRD: hover auto-highlights menus, menu items and tooltip text, and shows textual information in a dockable window. The PRD's rule is that additions update it first; owner decides before E05 is refined.
