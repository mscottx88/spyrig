---
id: 1
type: story
title: "The spyrig name appears, animates and moves along the title bar"
okrs: [OKR-2, OKR-4]
invariants: [INV-14, INV-20, INV-21, INV-22, INV-11, INV-12]
context:
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md
  - AGENTS.md
after: []
refined: true
hitl: false
risk: medium
---

# The spyrig name appears, animates and moves along the title bar

## Description

The name "spyrig" appears at a random place along the title bar, each letter materializing with an effect. It animates while shown, leaves with an exit effect, stays hidden for a random time, then reappears elsewhere with a different effect (owner).

## Requirements

- **REQ-01 — Appear:** WHEN the hidden period ends, spyrig shall show the name at a random free position along the title bar.
- **REQ-02 — Materialize:** WHEN the name appears, spyrig shall bring in each letter with an entrance effect.
- **REQ-03 — New entrance:** WHEN the name appears again, spyrig shall use an entrance effect different from the previous one.
- **REQ-04 — Loop:** WHILE the name is shown, spyrig shall play a looping animation on the name.
- **REQ-05 — Exit:** WHEN the shown period ends, spyrig shall remove the name with an exit effect.
- **REQ-06 — Hide:** WHEN the exit effect ends, spyrig shall hide the name for a random period.
- **REQ-07 — Move:** WHEN the name reappears, spyrig shall place the name away from its previous position.
- **REQ-08 — Cover nothing:** spyrig shall never draw the name over the project name, the branch, the session title or the buttons.
- **REQ-09 — No room:** IF the title bar has no free space for the name, THEN spyrig shall skip that appearance.
- **REQ-10 — Motion full only:** WHILE Motion is not full, spyrig shall draw no title animation.
- **REQ-11 — Solid colors:** WHERE the theme has no truecolor, spyrig shall carry each effect through letters and positions, not color fades.
- **REQ-12 — No flashing:** spyrig shall change the name's luminance no more than 3 times a second.
- **REQ-14 — Entrance length:** WHEN the name appears, spyrig shall play the entrance effect for 2 to 3 seconds.
- **REQ-15 — Loop length:** WHEN the entrance effect ends, spyrig shall loop the name for 3 to 5 seconds.
- **REQ-16 — Exit length:** WHEN the loop ends, spyrig shall play the exit effect for 2 to 3 seconds.
- **REQ-17 — Hidden length:** WHEN the exit effect ends, spyrig shall hide the name for a random period of up to 2 minutes.
- **REQ-18 — Setting:** The settings screen shall offer an on/off row for the title name animation, on by default.
- **REQ-19 — Setting off:** WHILE the title name row is off, spyrig shall draw no title name animation.
- **REQ-13 (OKR-2) — Frame time:** WHILE the name animates, the frame time shall stay within the Passable band of OKR-2.

## Invariants & Boundaries

- Binding invariants: `INV-14` (Motion can stop), `INV-20` (no flashing), `INV-21` (color never alone), `INV-22` (performance gate), `INV-11` (help copies agree), `INV-12` (demo current)
- Must not change: the project name, branch and session title on the title bar; the title bar's buttons and drag behavior; the existing wordmark gradient.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| REQ-01, REQ-02, REQ-04 | Motion full, wide terminal, hidden period over | Name appears letter by letter in free space, then loops | Motion test on the `busy_dash` fixture |
| REQ-03, REQ-07 | Two appearances in a row | Different entrance effect; different position | Motion test with a seeded random source |
| REQ-05, REQ-06 | Shown period over | Exit effect plays; name absent until the next appearance | Motion test |
| REQ-08, REQ-09 | Long session title at 46 and 78 columns | Name never overlaps title text or buttons; skipped when no room | Rendered-frame test at 46, 78 and 160 columns |
| REQ-10 | Motion reduced, then off | No name animation drawn | Motion test |
| REQ-11 | `mono` and `terminal` themes | Effects visible without truecolor | Rendered-frame test |
| REQ-12 | Every effect | No more than 3 luminance changes a second | Frame-sequence test |
| REQ-14 to REQ-17 | One full cycle with a seeded random source | Entrance 2–3 s, loop 3–5 s, exit 2–3 s, hidden at most 120 s | Motion test on a fake clock |
| REQ-18, REQ-19 | Fresh settings; then the row turned off | Row shows on; with it off, no name animation drawn | Settings test and motion test |
| REQ-13 | `frame.busy.160x45` bench with the name animating | Median and p99 within OKR-2 Passable | Bench |

Verify: Run spyrig with Motion full and `COLORTERM=truecolor`, watch the title bar for a few minutes, and see the name come, animate, leave and return elsewhere with a new effect.

## References

- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, sections OKRs and Invariants
- project rules — AGENTS.md, sections Conventions that differ from defaults and Known pitfalls

## Notes

- Decision (owner): The animation tick may wake periodically for the name. Under Motion full with the row on, the tick need not stop for good; this narrows the built rule that the tick stops when nothing moves.
- Note: The tick rule is recorded in the module docstring of `scripts/spyrig/motion.py`; the build updates that text to match the periodic-wake decision.
- Decision (owner): The name has its own on/off row among the animation settings, on by default. The new row updates every help copy and the demo (INV-11, INV-12).
- Decision (owner): Entrance 2–3 seconds, loop 3–5 seconds, exit 2–3 seconds, then hidden for a random period of up to 2 minutes.
- Decision (owner): Motion reduced shows no name animation, as with the other animations (only full animates).
- Decision (owner): The "Animate unfocused" setting applies: the name pauses while the terminal is unfocused unless that setting is on.
- Decision (owner): The name never covers other title-bar text (REQ-08).
