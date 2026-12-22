---
id: 3
type: story
title: "Dialogs stay open and windows move like windows"
parent: epic-window-contract-closed
covers: [E02-REQ-12, E02-REQ-13, E02-REQ-14, E02-REQ-15, E02-REQ-16, E02-REQ-17, E02-REQ-18, E02-REQ-19, E02-REQ-20, E02-REQ-21, E02-REQ-22]
okrs: []
invariants: [INV-11, INV-12, INV-13, INV-17, INV-18, INV-20, INV-21]
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - scripts/spyrig/dash_mouse.py
  - scripts/spyrig/dash_drag.py
  - scripts/spyrig/windows_drag.py
  - scripts/spyrig/dash_keys.py
  - scripts/spyrig/helptext.py
after: [1]
refined: true
hitl: false
risk: high
---

# Dialogs stay open and windows move like windows

## Description

Floating dialogs stay until Esc or ✕ closes them, a group's ✕ closes only its front member, W plus arrows moves a window, and top-row drags move sideways. It closes D2, D6, D7, G1, G5, G9 and G10 and the double line on the top band.

## Requirements

- **E02-REQ-12 — Outside click keeps a dialog:** IF the user clicks outside a floating dialog, THEN spyrig shall bring the clicked window forward and keep the dialog open.
- **E02-REQ-13 — Unused key keeps a dialog:** IF the user presses a key that a floating dialog does not use, THEN spyrig shall keep the dialog open.
- **E02-REQ-14 — Group close:** WHEN the user presses a group's ✕ or W w, spyrig shall close only the group member that has the keys.
- **E02-REQ-15 — Session window stays:** IF a close command targets the session window, THEN spyrig shall keep the session window open.
- **E02-REQ-16 — Move by keys:** WHEN the user presses W and then an arrow, spyrig shall move the front window one step in that direction.
- **E02-REQ-17 — Top-row drag moves:** WHEN a title drag starts on the workspace's top row, spyrig shall move the window sideways without maximizing it.
- **E02-REQ-18 — Top edge counts on return:** WHILE a drag that started on the top row continues, spyrig shall count the top edge only after the pointer leaves and returns.
- **E02-REQ-19 — No false top dock:** IF the user drops a title below the top edge without reaching it, THEN spyrig shall not dock the window to the top half.
- **E02-REQ-20 — First click focuses:** WHEN the user clicks a background window, spyrig shall bring that window forward and do nothing else.
- **E02-REQ-21 — Keys stay with the front window:** WHEN the user presses a window key, spyrig shall act only on the front window.
- **E02-REQ-22 — No double line on the top band:** WHILE the tree is docked on the top band, spyrig shall draw a single line under the tree.

## Invariants & Boundaries

- Binding invariants: `INV-11` (Help copies agree), `INV-12` (Demo current), `INV-13` (Contrast), `INV-17` (Proved end to end), `INV-18` (Fail first), `INV-20` (No flashing), `INV-21` (Color never alone)
- Must not change: Esc stays spyrig's back key (D8).
- Must not change: On a background window, − □ ✕, title drag and border drag still act on the first press (D5).

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| E02-REQ-12 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-13 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-14 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-15 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-16 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-17 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-18 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-19 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-20 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-21 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| E02-REQ-22 | The contract proof's cells for this clause | Each cell passes | Contract proof in a real pty, failing first on the base commit (INV-18) |
| INV-11 | The W-arrow move and the dialog close rules | HELP, keys_line(), the main.py docstring, SKILL.md and README describe them | Help copy tests |
| INV-12 | The same changes | demo/frames.py scenes and demo/av/script.json beats show them | test_demo |

Verify: Open help and click the tree: help stays and the tree comes forward; W then → moves help; drag a top-row title sideways and it moves without maximizing; W w on the docked tree closes the tree and the session window stays.

## References

- parent — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/epic-window-contract-closed.md, section Requirements
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
