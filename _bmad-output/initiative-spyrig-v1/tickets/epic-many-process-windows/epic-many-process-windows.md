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
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/extract-window-contract.md
after: []
refined: true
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
| OKR-1 | Failing window kind × capability checks in the real-terminal contract proof | 36 fail on cf1c327 | 0 fail (owner) | 0 fail, every skip named by the contract | 0 fail at 160x45, 78x24 and 46 columns, in all three test themes | Contract proof run on the release commit | S1 |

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

## Requirements

- **E01-REQ-01 — Others stay open:** WHEN the user opens a process, spyrig shall keep every other process window open.
- **E01-REQ-02 — Tree click opens:** WHEN the user clicks a tree row whose process has no window, spyrig shall open that process's window.
- **E01-REQ-03 — Keys stay in the tree:** WHEN a tree click opens a process's window, spyrig shall keep the keys in the tree.
- **E01-REQ-04 — Tree click focuses an open one:** WHEN the user clicks a tree row whose process has an open window, spyrig shall bring that window forward with the keys.
- **E01-REQ-05 — Double-click takes the keys:** WHEN the user double-clicks a tree row or presses Enter on it, spyrig shall show that process's window with the keys.
- **E01-REQ-06 — Side by side:** WHILE the tree is on screen, spyrig shall tile the process windows opened from it side by side in the boxes' place beside the tree.
- **E01-REQ-07 — No room: tabs:** IF one more tile would make a process window smaller than 24 columns by 4 rows, THEN spyrig shall add the new window as a tab of a tiled one.
- **E01-REQ-08 — Arrows bring forward:** WHEN ↑ or ↓ in the tree selects a process with an open window, spyrig shall bring that window forward and keep the keys in the tree.
- **E01-REQ-09 — Arrows open nothing:** WHEN ↑ or ↓ in the tree selects a process with no window, spyrig shall move only the selection.
- **E01-REQ-10 — Close is alone:** WHEN the user closes a process window, spyrig shall close only that window.
- **E01-REQ-11 — Boxes return:** WHEN the last process window beside the tree closes, spyrig shall show the boxes in their place again.
- **E01-REQ-12 — Esc goes to the tree:** WHEN the user presses Esc in a process window beside the tree with nothing in it left to leave, spyrig shall give the keys to the tree and keep every process window open.
- **E01-REQ-13 — v puts it back:** WHEN the user presses v in a maximized process window, spyrig shall put the window back beside the tree and give the tree the keys.
- **E01-REQ-14 — Tree hidden: maximized:** WHILE the tree is not on screen, spyrig shall open a process's window maximized and keep the earlier ones open behind it.
- **E01-REQ-15 (OKR-1) — Proof with several:** WHEN the contract proof runs, the proof shall check a process window tiled beside the tree with others against capabilities C1 to C15 and report 0 failing checks.
- **E01-REQ-16 — Back after a restart:** WHEN spyrig restarts, spyrig shall reopen each process window beside the tree at its saved place among the others.
- **E01-REQ-17 — Back after a session switch:** WHEN the user returns to a session, spyrig shall show its process windows as they were left.
- **E01-REQ-18 — Saved in a layout:** WHEN the user chooses a saved layout, spyrig shall arrange the process windows beside the tree as that layout has them.
- **E01-REQ-19 — Gone process skipped:** IF a saved process is no longer listed, THEN spyrig shall skip its window and give its room to the others.
- **E01-REQ-20 — Row dragged out:** WHEN the user drops a dragged tree row on the workspace outside the tree, spyrig shall open that process's window where it was dropped.
- **E01-REQ-21 — Row docks as a window does:** WHILE a tree row is dragged, spyrig shall show the same dock previews and layouts bar as for a dragged window.
- **E01-REQ-22 — Open one moves:** WHEN the user drops the row of a process whose window is open, spyrig shall move that window to the drop.
- **E01-REQ-23 — Drag taken back:** IF the user presses Esc during the drag or drops the row on the tree, THEN spyrig shall change no window.

## Story Coverage Matrix

| Story | Chunky Vertical Slice | Requirements Covered | Binding Invariants | OKRs Moved |
| --- | --- | --- | --- | --- |
| **S1** | Several processes side by side | E01-REQ-01, E01-REQ-02, E01-REQ-03, E01-REQ-04, E01-REQ-05, E01-REQ-06, E01-REQ-07, E01-REQ-08, E01-REQ-09, E01-REQ-10, E01-REQ-11, E01-REQ-12, E01-REQ-13, E01-REQ-14, E01-REQ-15 | INV-5, INV-6, INV-9, INV-11, INV-12, INV-13, INV-17, INV-18, INV-21, INV-22 | OKR-1 |
| **S2** | Opened processes come back | E01-REQ-16, E01-REQ-17, E01-REQ-18, E01-REQ-19 | INV-5, INV-6, INV-16, INV-17, INV-18, INV-22 | OKR-1 |
| **S3** | A process drags out of the tree | E01-REQ-20, E01-REQ-21, E01-REQ-22, E01-REQ-23 | INV-5, INV-6, INV-9, INV-11, INV-12, INV-17, INV-18, INV-21 | OKR-1 |

## Done when

- Clicking 3 processes in the tree shows all 3 windows side by side, and the keys stay in the tree.
- Opened process windows come back after a restart, where they were.
- A row dragged out of the tree opens its process's window where it is dropped.
- The contract proof covers a process window tiled with others beside the tree and reports 0 failures (OKR-1).
- A fresh start looks the same as before (golden screens).

## Boundaries

- Non-goal: the window contract gaps for other kinds; owner: epic-window-contract-closed.
- Non-goal: the details window, built in epic-window-contract-closed (story 6).
- Touch point: the contract proof; owner: epic-window-contract-closed.

## References

- parent — _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md, section Capabilities
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Epic map, E01 (the "Saved for this epic" list)
- companion — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/extract-window-contract.md
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md

## Notes

- Decision: 2026-12-27 no epic PRD: the PRD's saved list, the window contract and the owner's answers below settle how it works.
- Decision: 2026-12-27 (owner) a single click on a tree row opens its process, the keys staying in the tree (the PRD's rule); it supersedes the window contract's "a click selects" for tree rows.
- Decision: 2026-12-27 (owner) ↑ and ↓ in the tree bring an open process's window forward and open nothing.
- Decision: 2026-12-27 (owner) process windows shrink to 24 columns by 4 rows, then more become tabs.
- Decision: 2026-12-27 (owner) Esc in a process window beside the tree gives the keys to the tree and closes nothing.
- Decision: 2026-12-27 (owner) three stories in one ordered lane, since all three change the same window code: several side by side first (the riskiest), then coming back, then the drag out of the tree.
- Decision: 2026-12-27 (owner) this epic starts before epic-window-contract-closed is closed by its retrospective; what it needs from there, the contract proof and the saved layouts, is built, so story 1 waits on story 2.7 and not on the whole epic.
