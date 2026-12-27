---
id: 3
type: story
title: "A process drags out of the tree"
parent: epic-many-process-windows
covers: [E01-REQ-20, E01-REQ-21, E01-REQ-22, E01-REQ-23]
okrs: [OKR-1]
invariants: [INV-5, INV-6, INV-9, INV-11, INV-12, INV-17, INV-18, INV-21]
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - scripts/spyrig/dash_drag.py
  - scripts/spyrig/dash_mouse.py
  - scripts/spyrig/windows_drag.py
  - scripts/spyrig/dash_sidebar.py
  - scripts/spyrig/helptext.py
after: [2]
refined: true
hitl: false
risk: medium
---

# A process drags out of the tree

## Description

Dragging a row off the tree opens that process's window where it is dropped, with the same previews as any dragged window.

## Requirements

- **E01-REQ-20 — Row dragged out:** WHEN the user drops a dragged tree row on the workspace outside the tree, spyrig shall open that process's window where it was dropped.
- **E01-REQ-21 — Row docks as a window does:** WHILE a tree row is dragged, spyrig shall show the same dock previews and layouts bar as for a dragged window.
- **E01-REQ-22 — Open one moves:** WHEN the user drops the row of a process whose window is open, spyrig shall move that window to the drop.
- **E01-REQ-23 — Drag taken back:** IF the user presses Esc during the drag or drops the row on the tree, THEN spyrig shall change no window.

## Invariants & Boundaries

- Binding invariants: `INV-5` (No giant files), `INV-6` (One-way imports), `INV-9` (Clean exit), `INV-11` (Help copies agree), `INV-12` (Demo current), `INV-17` (Proved end to end), `INV-18` (Fail first), `INV-21` (Color never alone)
- Must not change: A click and a double-click on a tree row act as story 1 has them. Dragging the tree's own title still moves the tree.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E01-REQ-20 | A row dropped on open workspace and on a window's edge | The process's window floats there, or is docked there | Real-terminal journey |
| E01-REQ-21 | A row held over a frame edge and the top edge | The dock preview and the layouts bar show | Real-terminal journey |
| E01-REQ-22 | The row of an open process dropped elsewhere | Its one window moves there | Unit test and a journey |
| E01-REQ-23 | Esc during the drag; a drop back on the tree | No window opens or moves | Real-terminal journey |

Verify: Drag a tree row to the right edge: the preview shows, and on release the process's window is docked there. Drag another and press Esc: nothing changes.

## References

- parent — _bmad-output/initiative-spyrig-v1/tickets/epic-many-process-windows/epic-many-process-windows.md, section Requirements
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Epic map, E01

## Notes

- Already built (stories 2.4 and 2.5): dragging a listing's name off its pane opens it as a window where it is dropped. This story adds the tree's rows.
- Assumption: dropping the row of a process that is open moves its window, since a process has one window.
