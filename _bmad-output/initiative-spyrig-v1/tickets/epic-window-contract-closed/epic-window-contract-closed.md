---
type: epic
title: "Window contract closed"
parent: initiative-spyrig-v1
covers: [E02, E03, CAP-6, CAP-7]
okrs: [OKR-1]
invariants: [INV-1, INV-2, INV-5, INV-6, INV-9, INV-10, INV-11, INV-12, INV-13, INV-14, INV-16, INV-17, INV-18, INV-20, INV-21, INV-22]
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

# Window contract closed

## Description

The theme of v1: everything that can be a window acts like one: resizable, minimizable, maximizable, movable and dockable. Every window kind passes every capability in the window contract, proved in a real terminal, and every panel that can be a window is one.

## Outcome

A spyrig user moves, resizes, docks, stacks, minimizes, maximizes, closes and restores every window by mouse, keys and menu, and the contract proof reports 0 failures (OKR-1 Passable).

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Failing window kind × capability checks in the real-terminal contract proof | 36 fail on cf1c327 | 0 fail (owner) | 0 fail, every skip named by the contract | 0 fail at 160x45, 78x24 and 46 columns, in all three test themes | Contract proof run on the release commit | S1, S5, S6, S7 |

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
- **INV-14 — Motion can stop:** WHEN Motion is off, spyrig shall draw no animation.
- **INV-16 — Old state loads:** spyrig shall load settings and layouts that older versions saved.
- **INV-17 — Proved end to end:** Each user-visible behavior shall have a real-terminal check.
- **INV-18 — Fail first:** A new behavior's tests shall fail on the base commit before the change lands.
- **INV-20 — No flashing:** spyrig shall flash no more than 3 times a second.
- **INV-21 — Color never alone:** spyrig shall show each state with a mark or word as well as its color.
- **INV-22 — Performance gate:** IF a change drops a measure of OKR-2 to OKR-5 below its Passable band, THEN the local gate shall fail the change.

## Requirements

- **E02-REQ-01 (OKR-1) — Proof covers the contract:** WHEN the full suite runs, the contract proof shall check every window kind against capabilities C1 to C15 by mouse, keys and menu.
- **E02-REQ-02 — Proof runs the real app:** The contract proof shall drive the real application in a real pty and judge each check from window state and screen.
- **E02-REQ-03 (OKR-1) — Proof reports each cell:** WHEN the contract proof finishes, the proof shall report pass, fail or a named skip for each window kind and capability.
- **E02-REQ-04 — Proof shows failures:** IF a contract check fails, THEN the proof shall show the screen before and after the failing action.
- **E02-REQ-05 (OKR-1) — Proof sizes and themes:** WHEN all sizes and themes are requested, the contract proof shall run at 160x45, 78x24 and 46 columns in phosphor, mono and terminal.
- **E02-REQ-06 — Viewer remembered:** WHEN spyrig restarts, spyrig shall reopen the transcript viewer at its saved place and size.
- **E02-REQ-07 — Edge dock remembered:** WHEN spyrig restarts, spyrig shall restore each dialog docked at an edge to that edge.
- **E02-REQ-08 — Pulled-out box remembered:** WHEN spyrig restarts, spyrig shall restore each pulled-out box at its saved place.
- **E02-REQ-09 — Docked dialog reopens docked:** WHEN the user reopens a closed docked dialog, spyrig shall open the dialog where it was docked.
- **E02-REQ-10 — Group restore is whole:** WHEN the user restores a minimized tree group from the window list, spyrig shall restore every member, its process window included.
- **E02-REQ-11 — Reset maximizes the process window:** WHEN the user resets the layout with W r, spyrig shall show an open process window maximized.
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
- **E02-REQ-23 — Listing is a window:** spyrig shall show a process window's listing as a window that passes capabilities C1 to C14.
- **E02-REQ-24 — Lone box is a window:** spyrig shall show a box alone on its page as a window that passes capabilities C1 to C14.
- **E02-REQ-25 — Info parts are windows:** spyrig shall show info's task list and info's details as two windows that each pass capabilities C1 to C14.
- **E02-REQ-26 — Box closes by keys:** WHEN the user presses W w on a box, spyrig shall close that box and list it as closed in the window list.
- **E02-REQ-27 — Cascade all:** WHEN the user chooses cascade all, spyrig shall undock and cascade every window on the screen, the tree and session window included.
- **E02-REQ-28 — Back from a cascade:** WHEN the user presses W r after a cascade, spyrig shall restore the default layout in one step.
- **E02-REQ-29 (OKR-1) — Zero failures:** WHEN the contract proof runs on the epic's final commit, the proof shall report 0 failing checks.
- **E02-REQ-30 — Details is a window:** spyrig shall show a process window's details as a window that passes capabilities C1 to C14.
- **E02-REQ-31 — Details start docked:** WHEN a process window opens, spyrig shall dock its details window where the details pane is today.
- **E02-REQ-32 — Line opens its details:** WHEN the user opens a line of a process window's listing by mouse, keys or menu, spyrig shall bring the details out as a window of their own, on that line.
- **E02-REQ-33 — Details follow their process:** WHILE a details window is pulled out, spyrig shall show in it the line selected in its own process's listing.
- **E02-REQ-34 — Title names the process:** spyrig shall name the process and the line in the details window's title.
- **E02-REQ-35 — Reading keys stay:** WHEN the details window has the keys, spyrig shall wrap, find and copy with the keys that do so in the details pane today.
- **E02-REQ-36 — Save a layout:** WHEN the user saves the current layout under a name, spyrig shall store the place, size and state of every window under that name.
- **E02-REQ-37 — Switch layouts:** WHEN the user chooses a named layout or a preset, spyrig shall arrange the windows as that layout has them.
- **E02-REQ-38 — Copy a layout:** WHEN the user copies a layout, spyrig shall store the copy under a new name.
- **E02-REQ-39 — Rename a layout:** WHEN the user renames a named layout, spyrig shall keep its arrangement under the new name.
- **E02-REQ-40 — Delete a layout:** WHEN the user deletes a named layout, spyrig shall remove that layout from the list.
- **E02-REQ-41 — Presets alongside:** spyrig shall list its one built-in preset, Default (the layout W r restores), beside the user's named layouts.
- **E02-REQ-42 — Layouts survive a restart:** WHEN spyrig restarts, spyrig shall list every named layout saved before.
- **E02-REQ-43 — Reset always there:** WHILE a named layout is in use, spyrig shall restore the default layout on W r.
- **E02-REQ-44 — Unmatched windows ignored:** IF a chosen layout and the open windows do not match, THEN spyrig shall skip each window that is not there and leave each open window the layout does not name as it is, without a message.
- **E02-REQ-45 — One list for every session:** spyrig shall offer the same named layouts in every session.

## Story Coverage Matrix

| Story | Chunky Vertical Slice | Requirements Covered | Binding Invariants | OKRs Moved |
| --- | --- | --- | --- | --- |
| **S1** | The contract proof runs from the repository's tests | E02-REQ-01, E02-REQ-02, E02-REQ-03, E02-REQ-04, E02-REQ-05 | INV-1, INV-10, INV-17, INV-18, INV-22 | OKR-1 |
| **S2** | Every window comes back where it was | E02-REQ-06, E02-REQ-07, E02-REQ-08, E02-REQ-09, E02-REQ-10, E02-REQ-11 | INV-9, INV-16, INV-17, INV-18 | OKR-1 |
| **S3** | Dialogs stay open and windows move like windows | E02-REQ-12, E02-REQ-13, E02-REQ-14, E02-REQ-15, E02-REQ-16, E02-REQ-17, E02-REQ-18, E02-REQ-19, E02-REQ-20, E02-REQ-21, E02-REQ-22 | INV-11, INV-12, INV-13, INV-17, INV-18, INV-20, INV-21 | OKR-1 |
| **S4** | Every panel is a window | E02-REQ-23, E02-REQ-24, E02-REQ-25, E02-REQ-26 | INV-5, INV-6, INV-13, INV-16, INV-17, INV-18, INV-21 | OKR-1 |
| **S5** | Cascade all, and a clean contract proof | E02-REQ-27, E02-REQ-28, E02-REQ-29 | INV-11, INV-12, INV-14, INV-17, INV-18, INV-22 | OKR-1, OKR-2 |
| **S6** | A process's details are a window | E02-REQ-30, E02-REQ-31, E02-REQ-32, E02-REQ-33, E02-REQ-34, E02-REQ-35 | INV-5, INV-6, INV-11, INV-12, INV-16, INV-17, INV-18, INV-22 | OKR-1 |
| **S7** | Saved layouts, and zero failures | E02-REQ-29, E02-REQ-36, E02-REQ-37, E02-REQ-38, E02-REQ-39, E02-REQ-40, E02-REQ-41, E02-REQ-42, E02-REQ-43, E02-REQ-44, E02-REQ-45 | INV-2, INV-5, INV-6, INV-11, INV-12, INV-16, INV-17, INV-18, INV-22 | OKR-1 |

## Done when

- The contract proof, run from the repository's tests, reports 0 failing checks (OKR-1 Passable).
- A listing, a box alone on its page, and info's task list and details each pass the contract as windows of their own.
- A process window's details are a window of their own: docked by default, pulled out by the user, following their process.
- A layout saved as "review" is listed after a restart, and choosing it puts every window where it was.
- Cascade all undocks and cascades every window on the screen, and `W r` restores the default layout.
- Settings and layouts saved by the base commit still load (INV-16), and a fresh start looks the same as before.

## Boundaries

- Non-goal: many process windows at once; owner: epic-many-process-windows.
- Non-goal: keysets; owner: epic-keymaps-and-keymap-editor, which reuses the layouts' picker and storage shape (story 7).
- Non-goal: the session window's ✕, which waits on several sessions as child windows (PRD, Later).

## References

- parent — _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md, section Capabilities
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Epic map, E02 (the "Saved for this epic" list)
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
- companion — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/extract-window-contract.md

## Notes

- Decision: 2026-12-22 OQ-4 settled by the owner: the window contract is rebuilt in the repository from `extract-window-contract.md` as [window-contract.md](window-contract.md), this epic's companion; it replaces the lost original outside the repository.
- Decision: 2026-12-22 no epic PRD: the rebuilt contract, the PRD's saved list and the owner's recorded decisions settle how every capability works, so the epic is refined straight from them.
- Decision: 2026-12-22 five stories in one ordered lane, because all of them change the window code: the proof first (it is the yardstick and sets the baseline), then remembered state and dialog behavior side by side after it, then every panel a window (its new kinds need both), then cascade all and the 0-failure gate.
- Open question: OQ-9 proof baseline: "271 pass, 36 fail" or "271 of 336" for cf1c327; story 1's rebuilt proof sets the new baseline and settles it.
- Open question: OQ-10 `addendum.md`: cited for state definitions, bounds and import order, but no such file exists; owner. Not blocking: the import order lives in `spyrig/facade.py` and the window states in the contract.
- Open question: hover (E05) and this epic both change the mouse code with no dependency between them; owner decides whether E05 waits on this epic.
- Assumption: the existing `z` undo stays as it is; "cascade has no undo of its own" means cascade all adds none.
- Decision: 2026-12-26 (owner, story 5's plan, Decision 3) the details window and saved layouts are built in this epic, right after story 5, and the epic does not close before the contract proof has 0 failing checks. This moves the details window here from epic-many-process-windows and contract C15 from epic-named-layouts.
- Decision: 2026-12-26 two stories, the details window first: it adds a window kind, and a saved layout has to hold every kind.
- Decision: 2026-12-26 (owner) opening a line brings the docked details out as a window of their own.
- Decision: 2026-12-26 (owner) saved layouts: one built-in preset, Default; windows that do not match are silently ignored; one list serves every session.
- Decision: 2026-12-26 (owner) epic-named-layouts is dropped, because story 7 builds all of it; this epic owns E03, and epic-keymaps-and-keymap-editor waits on this epic (story 7).
