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
  - _bmad-output/initiative-spyrig-v1/tickets/epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor.md
companions:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor.md
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
after: []
refined: true
risk: high
---

# Keymaps and keymap editor

## Description

A user edits the keymaps in an editor, saves their own keysets, and restores from them; the default keys are the first keyset.

## Outcome

A spyrig user reassigns a key by pressing it in the editor, restarts, and the key still works.

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Failing window kind × capability checks in the real-terminal contract proof | 36 fail on cf1c327 | 0 fail (owner) | 0 fail, every skip named by the contract | 0 fail at 160x45, 78x24 and 46 columns, in all three test themes | Contract proof run on the release commit | S1, S2 |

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

## Requirements

**Keysets**

- **E04-REQ-01 — Three presets:** spyrig shall list the built-in keysets Default, Vim and Arrows beside the user's own keysets.
- **E04-REQ-38 — Open the keyset list:** WHEN the user presses `K` outside window mode in a built-in keyset, or chooses Tools > Keysets…, spyrig shall open the keyset list.
- **E04-REQ-02 — Active one marked:** The keyset list shall mark the active keyset with a mark or word.
- **E04-REQ-03 — Switch:** WHEN the user chooses a keyset, spyrig shall act on the keys of that keyset from the next key press.
- **E04-REQ-04 — Every copy follows:** spyrig shall show the active keyset's keys in the keys row, help, menus, footers, messages and settings descriptions.
- **E04-REQ-05 — Survives a restart:** WHEN spyrig restarts, spyrig shall use the keyset that was active before.
- **E04-REQ-06 — Default unchanged:** WHILE Default is active, spyrig shall give every key the command it has today.
- **E04-REQ-07 — Vim:** WHILE Vim is active, spyrig shall use `g` and `G` for first and last, Ctrl+D, Ctrl+U, Ctrl+F and Ctrl+B for scrolling, `n` and `N` for the next and previous match, `:` for the menu bar, `H J K L` in window mode and `b` for the gauge.
- **E04-REQ-08 — Arrows:** WHILE Arrows is active, spyrig shall offer a key without Ctrl or Alt for every command.

**The editor**

- **E04-REQ-39 — Open the editor:** WHEN the user presses `e` in the keyset list or chooses Tools > Keymap editor…, spyrig shall open the keymap editor on the active keyset.
- **E04-REQ-09 — Every command listed:** The keymap editor shall list every command of every screen.
- **E04-REQ-10 — What a row shows:** Each row of the keymap editor shall show the command, its keys, every screen it works on and whether the keys come from a preset or the user.
- **E04-REQ-37 — Shared commands:** WHEN the user changes the keys of a command that works on several screens, spyrig shall apply the change on all of them.
- **E04-REQ-11 — Filter:** WHEN the user types in the filter, the keymap editor shall list only the commands whose name, key or screen matches.
- **E04-REQ-12 — Search by key:** WHEN the user presses a key in the search-by-key mode, the keymap editor shall list only the commands that use that key.
- **E04-REQ-13 — Start an edit:** WHEN the user clicks a row's edit icon or presses Enter on the row, the keymap editor shall open the key listener for that command.
- **E04-REQ-14 — First press taken:** WHEN the first key arrives in the key listener, the key listener shall show that key as the new one, Enter, Esc and Tab included.
- **E04-REQ-15 — Apply:** WHEN the user presses Enter after a key has arrived, the key listener shall apply that key to the command.
- **E04-REQ-16 — Taken key named:** IF the new key is already used on any screen where the command works, THEN the key listener shall name the commands that use it.
- **E04-REQ-40 — Swap, replace or cancel:** IF the new key is already used on any screen where the command works, THEN the key listener shall offer swap, replace and cancel.
- **E04-REQ-41 — Swap:** WHEN the user chooses swap, spyrig shall give the other command the key that the new key takes the place of.
- **E04-REQ-42 — Replace:** WHEN the user chooses replace, spyrig shall remove the new key from the other command.
- **E04-REQ-17 — Must-keep keys:** IF a change would leave an arrow key, Enter, Esc or Tab without a command on a screen, THEN spyrig shall refuse the change and say why.
- **E04-REQ-18 — Nothing arrived:** IF no key arrives within 10 seconds, THEN the key listener shall say that the terminal sent nothing and stay open.
- **E04-REQ-19 — Same signal:** IF the terminal sends the same signal for the pressed combination as for another key, THEN the key listener shall show the key that spyrig receives.
- **E04-REQ-20 — Cancel:** WHEN the user presses Esc after a key has arrived, or clicks Cancel, the key listener shall close and change nothing.
- **E04-REQ-21 — Presets stay as they are:** IF the user changes a key while a built-in keyset is active, THEN spyrig shall make the change in a new keyset of the user's named "My keys" and make that keyset active.
- **E04-REQ-22 — Saved at once:** WHEN a change is applied, spyrig shall save the keyset.
- **E04-REQ-23 — Several keys:** The keymap editor shall let a command have more than one key.
- **E04-REQ-43 — Change one key:** WHEN the user edits a key of a command, spyrig shall replace only that key.
- **E04-REQ-44 — Add a key:** WHEN the user adds a key to a command, spyrig shall keep the command's other keys.
- **E04-REQ-24 — Remove a key:** WHEN the user removes a key from a command, spyrig shall stop acting on that key for that command.
- **E04-REQ-25 — A way back in:** IF a change would leave the keymap editor without a key, THEN spyrig shall keep its Tools menu item working.
- **E04-REQ-26 — Reset one command:** WHEN the user resets a command, spyrig shall give the command the keys of the preset its keyset was made from.
- **E04-REQ-45 — Reset meets a taken key:** IF a reset would give a command a key that another command now uses on the same screen, THEN spyrig shall offer swap, replace and cancel.
- **E04-REQ-46 — Reserved keys:** IF the user presses Ctrl+C or Ctrl+Z in the key listener, THEN spyrig shall stop or suspend as it does everywhere else.
- **E04-REQ-47 — Typed text stays text:** WHILE a filter or a name prompt is open, spyrig shall treat printable keys as text in every keyset.

**The user's own keysets**

- **E04-REQ-27 — Copy:** WHEN the user copies a keyset, spyrig shall add a keyset with the same keys under a new name.
- **E04-REQ-28 — Rename:** WHEN the user renames a keyset of their own, spyrig shall keep its keys under the new name.
- **E04-REQ-29 — Delete:** WHEN the user confirms deleting a keyset of their own, spyrig shall remove that keyset.
- **E04-REQ-30 — Active one deleted:** WHEN the user deletes the active keyset, spyrig shall make Default active.
- **E04-REQ-48 — Built-in keysets protected:** IF the user tries to rename or delete a built-in keyset, THEN spyrig shall refuse and say that the keyset is built in.
- **E04-REQ-49 — Name taken:** IF the user gives a keyset a name that another keyset has, THEN spyrig shall refuse the name and say why.
- **E04-REQ-50 — "My keys" taken:** IF "My keys" exists when a change to a built-in keyset needs a new keyset, THEN spyrig shall name the new keyset "My keys 2", or the next free number.
- **E04-REQ-31 — One list for every session:** spyrig shall offer the same keysets in every session.
- **E04-REQ-32 — Unreadable file:** IF the saved keysets cannot be read, THEN spyrig shall use Default, say so and leave the file unchanged.
- **E04-REQ-51 — No save over an unreadable file:** WHILE the saved keysets cannot be read, spyrig shall refuse to save a keyset and say why.
- **E04-REQ-33 — Unknown entries:** IF a saved keyset names a command that this version does not have, THEN spyrig shall ignore that entry and keep it in the file.

**Measures**

- **E04-REQ-34 (OKR-1) — Presets proved:** WHEN the contract proof runs with Default, Vim or Arrows active, the proof shall report 0 failing checks at every size and theme it tests.
- **E04-REQ-35 (OKR-1) — New windows proved:** WHEN the contract proof runs, the proof shall check the keyset list and the keymap editor as window kinds of their own.
- **E04-REQ-36 — Translation cost:** spyrig shall translate a key to its command in under 10 µs.

## Story Coverage Matrix

| Story | Chunky Vertical Slice | Requirements Covered | Binding Invariants | OKRs Moved |
| --- | --- | --- | --- | --- |
| **S1** | Choose your keys | E04-REQ-01, E04-REQ-02, E04-REQ-03, E04-REQ-04, E04-REQ-05, E04-REQ-06, E04-REQ-07, E04-REQ-08, E04-REQ-31, E04-REQ-32, E04-REQ-33, E04-REQ-34, E04-REQ-35, E04-REQ-36, E04-REQ-38, E04-REQ-47 | INV-1, INV-2, INV-5, INV-6, INV-10, INV-11, INV-12, INV-16, INV-17, INV-18, INV-22 | OKR-1 |
| **S2** | Change a key by pressing it | E04-REQ-09, E04-REQ-10, E04-REQ-11, E04-REQ-12, E04-REQ-13, E04-REQ-14, E04-REQ-15, E04-REQ-16, E04-REQ-17, E04-REQ-18, E04-REQ-19, E04-REQ-20, E04-REQ-21, E04-REQ-22, E04-REQ-23, E04-REQ-24, E04-REQ-25, E04-REQ-26, E04-REQ-35, E04-REQ-37, E04-REQ-39, E04-REQ-40, E04-REQ-41, E04-REQ-42, E04-REQ-43, E04-REQ-44, E04-REQ-45, E04-REQ-46, E04-REQ-50, E04-REQ-51 | INV-1, INV-2, INV-5, INV-6, INV-10, INV-11, INV-12, INV-16, INV-17, INV-18, INV-22 | OKR-1 |
| **S3** | Keysets of your own | E04-REQ-27, E04-REQ-28, E04-REQ-29, E04-REQ-30, E04-REQ-48, E04-REQ-49 | INV-1, INV-2, INV-5, INV-6, INV-10, INV-11, INV-12, INV-16, INV-17, INV-18, INV-22 | OKR-1 |

## Done when

- A key reassigned by pressing it in the editor still works after a restart.
- Every copy of the keys follows the active keyset (INV-11).
- The contract proof still reports 0 failures at 160x45, 78x24 and 46 columns, in all three test themes, with each preset active (OKR-1, Excellent).
- With Default active, every key does what it did before this epic.

## Boundaries

- Non-goal: key sequences, mouse buttons, and importing or exporting keysets.
- Non-goal: theme editing; owner: the backlog.
- Touch point: the layout picker and storage shape; owner: epic-window-contract-closed (story 7).

## References

- parent — _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md, section Capabilities
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Epic map, E04 (the "Saved for this epic" list)
- prd — _bmad-output/initiative-spyrig-v1/tickets/epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor/prd-epic-keymaps-and-keymap-editor.md, section Requirements
- contract — _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md

## Notes

- Decision: 2026-12-26 (owner) this epic waits on epic-window-contract-closed, whose story 7 builds saved layouts, instead of the dropped epic-named-layouts.
- Decision: 2026-12-30 (owner) the epic PRD is final and adopted here: its 51 requirements and its three-story slice map, verbatim.
- Open question: E04-OQ-3, whether Ctrl+F, Ctrl+B, Ctrl+D and Ctrl+U reach spyrig in VS Code's terminal; the builder, in story 1.
- Decision: 2026-12-30 (owner) this epic starts before epic-window-contract-closed is closed by its retrospective; what it needs from there, the saved layouts' list and storage, is built, so story 1 waits on story 2.7 and not on the whole epic. It supersedes the decision of 2026-12-26 above.
- Decision: 2026-12-30 (owner) no separate UX or architecture design: the editor follows VS Code and the existing lists, and the plan review of story 1 covers the key handling.
- Decision: 2026-12-30 (owner) three stories in one ordered lane, since all three change the same key code: choosing a keyset first (the riskiest), then the editor, then the user's own keysets.
