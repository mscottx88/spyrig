---
type: epic
title: "Keymaps and keymap editor"
parent: initiative-spyrig-v1
covers: [E04, CAP-7]
okrs: [OKR-1]
invariants: [INV-1, INV-2, INV-5, INV-6, INV-10, INV-11, INV-12, INV-16, INV-17, INV-18, INV-22]
sources:
  - _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md
companions: []
after:
  - epic-window-contract-closed
refined: false
risk: medium
---

# Keymaps and keymap editor

## Description

A user edits the keymaps in an editor, saves their own keysets, and restores from them; the default keys are the first keyset.

## Outcome

A spyrig user reassigns a key by pressing it in the editor, saves the keyset, restarts, and the key still works.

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

- Reassigning a key in the editor, saving the keyset and restarting keeps the new key working.
- Every copy of the keys follows the active keyset (INV-11).
- The contract proof still reports 0 failures with each preset keyset active (OKR-1).

## Boundaries

- Touch point: the layout picker and storage shape; owner: epic-window-contract-closed (story 7).

## References

- parent — _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md, section Capabilities
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Epic map, E04 (the "Saved for this epic" list)

## Notes

- Decision: 2026-12-26 (owner) this epic waits on epic-window-contract-closed, whose story 7 builds saved layouts, instead of the dropped epic-named-layouts.
