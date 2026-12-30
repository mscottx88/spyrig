---
title: "Keymaps and keymap editor"
template: prd-epic
label: "Epic PRD"
version: 1.2.0
status: final
created: "2026-12-29"
updated: "2026-12-30"
sources:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-keymaps-and-keymap-editor/epic-keymaps-and-keymap-editor.md
  - _bmad-output/initiative-spyrig-v1/initiative-spyrig-v1.md
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/extract-design-docs.md
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/tickets/story-saved-layouts-and-zero-failures.md
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/tickets/story-saved-layouts-and-zero-failures-result.md
---

# Keymaps and keymap editor

## Table of Contents

- [Context](#context)
- [Journeys and flows](#journeys-and-flows)
- [Requirements](#requirements)
- [Rules, edge cases and failure modes](#rules-edge-cases-and-failure-modes)
- [Instrumentation](#instrumentation)
- [Seams](#seams)
- [Changes to the parent](#changes-to-the-parent)
- [Chunky story slice map](#chunky-story-slice-map)
- [Open questions](#open-questions)

## Context

Parent: [spyrig v1 PRD](../../../../planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md), epic E04, layouts and keysets (CAP-7).

A user edits the keymaps in an editor, saves their own keysets, and restores from them; the default keys are the first keyset. The editor follows VS Code's Keyboard Shortcuts window (owner).

- **Moves:** contract proof (OKR-1 -> Excellent): 0 failing checks at 160x45, 78x24 and 46 columns, in all three test themes, with each preset active.
- **Bound by:** observer only (INV-1), nothing leaves the machine (INV-2), no giant files (INV-5), one-way imports (INV-6), no personal paths (INV-10), help copies agree (INV-11), demo current (INV-12), old state loads (INV-16), proved end to end (INV-17), fail first (INV-18), performance gate (INV-22).
- **Out:** key sequences (one press after another), mouse buttons, theme editing (a backlog story), importing and exporting keysets (owner).

## Journeys and flows

- **E04-UJ-1 — Mei uses the keys she already knows.**
  1. She presses `K` to open the list of keysets and sees Default, Vim and Arrows, with Default marked as active (E04-REQ-01, E04-REQ-02, E04-REQ-38).
  2. She chooses Vim. The keys row, help and menus show Vim's keys at once (E04-REQ-03, E04-REQ-04).
  3. She restarts spyrig, and Vim is still active (E04-REQ-05).
- **E04-UJ-2 — Mei gives a command the key she wants.**
  1. She presses `e` in the keyset list to open the keymap editor, and sees every command with its keys, the screens it works on and its source (E04-REQ-09, E04-REQ-10, E04-REQ-39).
  2. She types "find" in the filter. The list keeps the matching commands and highlights the match (E04-REQ-11).
  3. She clicks the edit icon on the Find row, or presses Enter on it (E04-REQ-13).
  4. She presses the key she wants. The key listener shows it and names the commands that already use it on any screen where Find works (E04-REQ-14, E04-REQ-16).
  5. She applies it. Default stays as it was, and the change is in a new keyset, "My keys", which is now active (E04-REQ-15, E04-REQ-21, E04-REQ-22).
  6. She restarts spyrig, and the key still works (E04-REQ-05).
- **E04-UJ-3 — Mei finds out what a key does, and undoes a change.**
  1. She searches by pressing a key, and the list shows only the commands that use it (E04-REQ-12).
  2. She adds a second key to a command, then removes the first (E04-REQ-23, E04-REQ-24, E04-REQ-44).
  3. She resets another command, which gets back the keys of the preset she started from (E04-REQ-26).
- **E04-UJ-4 — Mei keeps two keysets of her own.** She copies "My keys", renames the copy "laptop", switches between the two, and deletes the one she no longer wants (E04-REQ-27 to E04-REQ-30).

```mermaid
flowchart TD
  A[Edit a command] --> B[Key listener waits]
  B -->|nothing arrives| C[Says so, stays open]
  C --> B
  B -->|key arrives| D{Used on a screen where the command works?}
  D -->|no| E[Apply]
  D -->|yes| F{Swap, replace or cancel}
  F -->|swap or replace| G{A must-keep key left without a command?}
  G -->|no| E
  G -->|yes| H[Refused, says why]
  F -->|cancel| B
  E --> I{Active keyset built in?}
  I -->|yes| J[Saved to My keys, made active]
  I -->|no| K[Saved to the active keyset]
```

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

## Rules, edge cases and failure modes

| Case | What spyrig does |
| --- | --- |
| The key is already used on a screen where the command works | Names the commands, then offers swap, replace or cancel (owner; E04-REQ-16, E04-REQ-40) |
| The same key is used only on screens where the command does not work | No conflict (owner) |
| The command works on several screens, such as search | One row in the editor; a change applies on all of them (owner; E04-REQ-37) |
| A change leaves arrows, Enter, Esc or Tab with no command | Refused (owner; E04-REQ-17) |
| Enter, Esc or Tab is the key to assign | The first press is always taken; Enter applies and Esc cancels only after it (E04-REQ-14) |
| VS Code or the terminal keeps the combination | "Nothing arrived" after 10 seconds (E04-REQ-18) |
| Ctrl+C, Ctrl+Z | Never assignable: they stop and suspend spyrig (E04-REQ-46) |
| Ctrl+I, Ctrl+M, Ctrl+[ | The terminal sends Tab, Enter and Esc for them; the listener shows those (E04-REQ-19) |
| Text typed at a filter or a name prompt | Stays text, whatever the keyset (E04-REQ-47) |
| The digits 1 to 9 that pick a numbered row | Fixed in every keyset, and count as taken on those screens (owner) |
| A built-in keyset is changed while "My keys" exists | The change goes to a new keyset, "My keys 2" (E04-REQ-50) |
| Another command took a key that a reset gives back | Offers swap, replace or cancel (E04-REQ-45) |

## Instrumentation

| Measure | How it is read | By whom |
| --- | --- | --- |
| Contract proof (OKR-1) | The proof's report on the release commit, run once with each preset active | The owner, at release |
| Key translation time | A benchmark case beside the existing frame and refresh ones, in the local gate | The builder, on each change |

## Seams

| Other side | What this epic needs or offers | Owner | When it is unavailable |
| --- | --- | --- | --- |
| Window contract closed (E02) | Needs the list window and named storage built for saved layouts | E02, built | Not a risk: it is in the code |
| Hover (E05) | Offers the active keys for any tooltip that shows a key hint | E04 | Tooltips show Default's keys |
| Theme editing (backlog) | Offers the pattern: edit a built-in, get a copy of your own | E04 | None |

## Changes to the parent

- Applied to the parent PRD: E04's check no longer has a "save the keyset" step, because applied changes save at once. E03's and E04's entries now say that E02 built the picker and storage.
- For Sofia, in the epic ticket: Outcome and Done when lose the "save the keyset" step the same way.
- For the builder: the window contract gains two window kinds: the keyset list and the keymap editor.

## Chunky story slice map

| Story | Outcome | Journeys |
| --- | --- | --- |
| **S1 — Choose your keys** | A user switches between Default, Vim and Arrows, and every key and every shown key follows | E04-UJ-1 |
| **S2 — Change a key by pressing it** | A user finds a command, presses a new key, applies it, and it still works after a restart | E04-UJ-2, E04-UJ-3 |
| **S3 — Keysets of your own** | A user copies, renames, switches and deletes their own keysets | E04-UJ-4 |

They build in that order: S1 carries the risk, since every key press goes through it.

**Coverage**

| Items | Story |
| --- | --- |
| E04-REQ-01 to E04-REQ-08, E04-REQ-31, E04-REQ-32, E04-REQ-33, E04-REQ-34 (OKR-1), E04-REQ-36, E04-REQ-38, E04-REQ-47 | S1 |
| E04-REQ-09 to E04-REQ-26, E04-REQ-37, E04-REQ-39 to E04-REQ-46, E04-REQ-50, E04-REQ-51 | S2 |
| E04-REQ-27 to E04-REQ-30, E04-REQ-48, E04-REQ-49 | S3 |
| E04-REQ-35 (OKR-1) | S1 for the keyset list, S2 for the editor |
| INV-1, INV-2, INV-5, INV-6, INV-10, INV-11, INV-12, INV-16, INV-17, INV-18, INV-22 | S1, S2, S3 |

## Open questions

- **E04-OQ-3 — Vim's scrolling keys in VS Code:** Do Ctrl+F, Ctrl+B, Ctrl+D and Ctrl+U reach spyrig in VS Code's terminal? Owner: the builder, by trying them there. Needed in S1. Blocks only those four keys in E04-REQ-07. PgUp and PgDn scroll in every preset, so Vim ships either way.

**Settled**

- **E04-OQ-1 — Shared commands:** a change applies on every screen where the command works (owner, 2026-12-30; E04-REQ-37).
- **E04-OQ-2 — How it opens:** `K` opens the keyset list, as `L` opens the saved layouts, and `e` there opens the editor; the Tools menu has an item for each. The owner left the choice open on 2026-12-30. `K` has no command today (E04-REQ-38, E04-REQ-39).
