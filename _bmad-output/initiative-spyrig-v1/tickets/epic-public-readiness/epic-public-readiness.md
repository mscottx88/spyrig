---
type: epic
title: "Public readiness"
parent: initiative-spyrig-v1
covers: [E06, CAP-3, CAP-10]
okrs: [OKR-8]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-5, INV-6, INV-7, INV-8, INV-10, INV-11, INV-12, INV-15, INV-17, INV-18, INV-19, INV-22]
sources:
  - _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md
companions: []
after:
  - epic-many-process-windows
  - epic-window-contract-closed
  - epic-named-layouts
  - epic-keymaps-and-keymap-editor
  - epic-hover
  - epic-performance-and-proof
refined: false
risk: medium
---

# Public readiness

## Description

The repository is already public; this epic makes it fit for strangers, who find, install and understand spyrig from it.

## Outcome

A stranger on a clean Linux or WSL machine goes from the public README to a live dashboard in 10 minutes or less with no private credentials (OKR-8 Passable).

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-8 | Time from the public README to a live dashboard on a clean Linux or WSL machine, following only the docs | not possible: no licence, README says private | ≤ 10 min, no private credentials | ≤ 5 min | ≤ 2 min | Owner walk-through before each release | not sliced yet |

## Invariants

- **INV-1 — Observer only:** spyrig shall never send input to Claude Code.
- **INV-2 — Nothing leaves the machine:** spyrig shall never send session data off the machine.
- **INV-3 — Hook records metadata only:** The hook shall record only event names, ids and timestamps.
- **INV-4 — Hook never blocks:** IF the hook meets an error, THEN the hook shall exit 0 without output.
- **INV-5 — No giant files:** No module in `scripts/spyrig/` shall pass 1,500 lines.
- **INV-6 — One-way imports:** Each module shall import only modules above it in the declared order.
- **INV-7 — Runs from source:** spyrig shall need nothing beyond Python 3.10+ and `rich` 13+.
- **INV-8 — Never installs:** IF `rich` is missing, THEN spyrig shall print install options and install nothing.
- **INV-10 — No personal paths:** No repository file shall hold an absolute home path.
- **INV-11 — Help copies agree:** A change to keys, settings or flags shall update every copy of the help in the same change.
- **INV-12 — Demo current:** A user-visible change shall update the demo scenes and narration in the same change.
- **INV-15 — Format tolerance:** IF a Claude Code field is missing, THEN spyrig shall show "unknown".
- **INV-17 — Proved end to end:** Each user-visible behavior shall have a real-terminal check.
- **INV-18 — Fail first:** A new behavior's tests shall fail on the base commit before the change lands.
- **INV-19 — Stable JSON:** IF the meaning of a `--json` key changes, THEN spyrig shall bump `schema_version`.
- **INV-22 — Performance gate:** IF a change drops a measure of OKR-2 to OKR-5 below its Passable band, THEN the local gate shall fail the change.

## Done when

- The owner's OKR-8 walk-through on a clean machine finishes in 10 minutes or less.
- The hook list names all 14 events and the check against the installed Claude Code's events passes.
- A test fails when the installed Claude Code has a model the window and price tables lack.
- Each release bumps the plugin version, carries a changelog entry, and names the Claude Code versions it was tested with.

## Boundaries

- Non-goal: macOS and native Windows (PRD, Later).
- Waits on the other epics only for the release itself; its docs and checks can start earlier.

## References

- parent — _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md, section Capabilities
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Epic map, E06 (the "Saved for this epic" list)
