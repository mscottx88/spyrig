---
type: epic
title: "Performance and proof"
parent: initiative-spyrig-v1
covers: [E07, CAP-11]
okrs: [OKR-2, OKR-3, OKR-4, OKR-5, OKR-6, OKR-7]
invariants: [INV-1, INV-2, INV-5, INV-6, INV-10, INV-11, INV-12, INV-17, INV-18, INV-22, INV-23]
sources:
  - _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md
companions: []
after: []
refined: false
risk: high
---

# Performance and proof

## Description

The application is always performant, and its speed and correctness are proved in a real pty, using spyrig's own recording for local measurements.

## Outcome

The owner sees a change that slows a frame below its Passable band fail the local gate, and the release commit meets Passable or better on OKR-2 to OKR-7.

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-2 | Animation frame median and p99, bench `frame.busy.160x45` | median 4.2 ms | median ≤ 5 ms, p99 < 40 ms (owner) | median ≤ 4 ms, p99 < 20 ms | median ≤ 2 ms, p99 < 10 ms | Bench on every change; below Passable fails the change | not sliced yet |
| OKR-3 | Busy-session refresh time, capped mode | one refresh seen at 164 ms | median ≤ 50 ms, max ≤ 250 ms | median ≤ 30 ms, max ≤ 150 ms | median ≤ 15 ms, max ≤ 75 ms | Bench on every change; below Passable fails the change | not sliced yet |
| OKR-4 | Share of one core, idle, Motion reduced | not measured | < 2% (owner) | < 1% | < 0.5% | One-minute average on every change; below Passable fails the change | not sliced yet |
| OKR-5 | Share of one core, busy session, capped, one-minute average | 27–40% seen, uncapped, very large session | ≤ 25% | ≤ 15% | ≤ 10% | One-minute average on every change; below Passable fails the change | not sliced yet |
| OKR-6 | Line coverage of `scripts/spyrig/` | not measured | ≥ 90% | ≥ 95% | ≥ 98% | Coverage run on the release commit | not sliced yet |
| OKR-7 | Full suite, real-terminal checks and golden compare on a loaded machine | 5 known load-sensitive tests | All green; known flaky tests isolated | All green, 0 flaky, full run < 10 min | All green, 0 flaky, full run < 5 min | Local full run on the release commit | not sliced yet |

## Invariants

- **INV-1 — Observer only:** spyrig shall never send input to Claude Code.
- **INV-2 — Nothing leaves the machine:** spyrig shall never send session data off the machine.
- **INV-5 — No giant files:** No module in `scripts/spyrig/` shall pass 1,500 lines.
- **INV-6 — One-way imports:** Each module shall import only modules above it in the declared order.
- **INV-10 — No personal paths:** No repository file shall hold an absolute home path.
- **INV-11 — Help copies agree:** A change to keys, settings or flags shall update every copy of the help in the same change.
- **INV-12 — Demo current:** A user-visible change shall update the demo scenes and narration in the same change.
- **INV-17 — Proved end to end:** Each user-visible behavior shall have a real-terminal check.
- **INV-18 — Fail first:** A new behavior's tests shall fail on the base commit before the change lands.
- **INV-22 — Performance gate:** IF a change drops a measure of OKR-2 to OKR-5 below its Passable band, THEN the local gate shall fail the change.
- **INV-23 — Measure only while recording:** WHILE the recording feature is off, spyrig shall record no measurements of itself.

## Done when

- A change that drops OKR-2 to OKR-5 below Passable fails the local gate (INV-22).
- The release commit's coverage run meets OKR-6 Passable.
- The full suite is green on a loaded machine with the 4 load-sensitive journeys and 1 pty check fixed or isolated (OKR-7 Passable).
- spyrig records no measurements while recording is off (INV-23).

## Boundaries

- Non-goal: CI on hosted runners (PRD, Later).
- Non-goal: telemetry or measurements that leave the machine (INV-2).

## References

- parent — _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md, section Capabilities
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Epic map, E07 (the "Saved for this epic" list)

## Notes

- Open question: OQ-5 frame-time safety net: time only the drawing, not the terminal write; owner, in E07.
- Open question: OQ-7 coverage tool: which tool measures OKR-6; settled in E07.
