---
id: 1
type: story
title: "Several processes side by side"
parent: epic-many-process-windows
covers: [E01-REQ-01, E01-REQ-02, E01-REQ-03, E01-REQ-04, E01-REQ-05, E01-REQ-06, E01-REQ-07, E01-REQ-08, E01-REQ-09, E01-REQ-10, E01-REQ-11, E01-REQ-12, E01-REQ-13, E01-REQ-14, E01-REQ-15]
okrs: [OKR-1]
invariants: [INV-5, INV-6, INV-9, INV-11, INV-12, INV-13, INV-17, INV-18, INV-21, INV-22]
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - scripts/spyrig/dash_process.py
  - scripts/spyrig/dash_sidebar.py
  - scripts/spyrig/dash_mouse.py
  - scripts/spyrig/windows_groups.py
  - scripts/spyrig/dash_compose.py
  - scripts/spyrig/helptext.py
  - scripts/tests/contract_proof.py
after: ["2.7"]
refined: true
hitl: false
risk: high
---

# Several processes side by side

## Description

Opening a process never closes another: each gets a window of its own, tiled with the others beside the tree. A click on a tree row opens one with the keys still in the tree.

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

## Invariants & Boundaries

- Binding invariants: `INV-5` (No giant files), `INV-6` (One-way imports), `INV-9` (Clean exit), `INV-11` (Help copies agree), `INV-12` (Demo current), `INV-13` (Contrast), `INV-17` (Proved end to end), `INV-18` (Fail first), `INV-21` (Color never alone), `INV-22` (Performance gate)
- Must not change: A fresh start looks the same as today. With the tree closed or too narrow, a process still opens maximized. The finished agents' row still opens no window.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E01-REQ-01, 02, 03, 06 | 3 tree rows clicked, one after another, at 160x45 | 3 process windows side by side beside the tree; ↓ still moves the tree's selection | Real-terminal journey |
| E01-REQ-04, 05 | A click on the row of an open process; a double-click and Enter on a row | That window is in front with the keys; no second window of the process | Real-terminal journey and unit tests |
| E01-REQ-07 | Processes opened until a tile would be under 24x4, at 160x45 and 78x24 | The next one is a tab; no tiled window is under 24x4 | Unit tests at both sizes and a journey |
| E01-REQ-08, 09 | ↑ and ↓ over open and unopened processes | The open one comes forward; none opens; the keys stay in the tree | Unit tests and a journey |
| E01-REQ-10, 11 | ✕, `W w` and `q` on one of three, then on the rest | Only that one closes; the boxes are back after the last | Real-terminal journey |
| E01-REQ-12 | Esc in the listing of one of three | The keys are in the tree; all 3 windows stay | Real-terminal journey |
| E01-REQ-13 | `z`, then `v` | The window is beside the tree with the others; the tree has the keys | Real-terminal journey |
| E01-REQ-14 | The tree closed; two processes opened from their boxes | The second is maximized; the first is still in the window list | Unit test |
| E01-REQ-15 | The proof's new kind, every size and theme | 0 failing checks | Contract proof in a real pty |

Verify: Click 3 processes in the tree: all 3 windows show side by side and the keys are still in the tree. Close one: the other two stay. The contract proof reports 0 failing checks.

## References

- parent — _bmad-output/initiative-spyrig-v1/tickets/epic-many-process-windows/epic-many-process-windows.md, section Requirements
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Epic map, E01

## Notes

- Decision: 2026-12-27 (owner) a single click on a tree row opens its process and the keys stay in the tree. This supersedes the window contract's C1b ("a click selects") for tree rows; this story updates the contract.
- Decision: 2026-12-27 (owner) ↑ and ↓ bring an open process's window forward and open nothing. This supersedes "the process beside the tree follows the selection", recorded in the code; this story updates that comment.
- Decision: 2026-12-27 (owner) windows shrink to 24 columns by 4 rows before more become tabs.
- Decision: 2026-12-27 (owner) Esc gives the keys to the tree and closes nothing. This supersedes "Esc brings the boxes back".
- Assumption: the boxes stay hidden while any process window is beside the tree, as today; closing the last one brings them back.
- Check beyond the criteria (high risk): the whole contract proof before and after, at every size and theme, with no cell going from pass to fail, and the busy-frame bench with several process windows open.
