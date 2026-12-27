# The window contract

Every window kind in spyrig and the capabilities each one must pass, proved in a real terminal. This is E02's companion and the yardstick for E01 and E04.

The owner approved the original contract on 2026-12-13 and revised it on 2026-12-14. That file lived outside the repository and is lost. On 2026-12-22 the owner chose to rebuild it here from [extract-window-contract.md](../../../planning-artifacts/prds/prd-spyrig-2026-12-14/extract-window-contract.md), the record kept with the PRD. This file is now the contract. A change to it is an owner decision, and the change that makes it updates this file.

The yardstick (owner): "an intuitive windows-like experience." Each capability names what Microsoft Windows does. spyrig matches it unless a departure below says otherwise. Anything a window kind cannot do is a gap to close, not a design choice.

## 1. Owner rules

- **Every window can be a window.** "Any window that can be a window is a window. What the user does is up to them."
- **No second-class windows.** "A window is a window is a window": one capability set for every kind, alone or with others.
- **Resettable layout.** "The layout should be intuitive from the start and resettable." Layouts and saved layouts are options.
- **A docked group is one window.** It has one set of controls in the group's corner, and minimizing one member minimizes them all. An undocked window has its own controls.
- **A click focuses.** A first click on a window without focus only brings it forward. A click on a line in the focused window selects that line. A double-click or Enter opens.
- **Process windows stay open.** "I should be able to open as many process windows as I want." Opening one never closes another (owner 2026-12-14; built in E01).

## 2. Window kinds

| Kind | What it is | Default place |
|---|---|---|
| Frame | Title bar, menu bar, window list (taskbar), keys row, status line: the whole terminal | Fixed |
| Session window | One Claude Code session holding its boxes | Maximized in the workspace |
| Box | One process's live lines | Tiled in the session window |
| Box pulled out | A box in its own window | Where it was dropped |
| Process tree | The tree of the session's processes | Docked left, 1/4 wide (at least 24 columns), hidden under 47 columns |
| Process window | One process: its list of lines and its details | Tabs beside the tree when the tree shows, newest in front; else maximized (E01) |
| Details window | One process window's details: command, result, output | Docked in its process window's group (story 2.6) |
| Dialog | Help, settings, info, waiting list, sessions, live sessions, history, transcript viewer | Floating, centered |
| Listing | A process window's list of lines, as a window of its own; closing it closes its process window | Docked in its process window, over the details (story 2.4) |
| Box alone on its page | A box that is the only one on its page, as a window of its own | Its name on the session window's title line (story 2.4) |
| Info's task list, info's details | The two parts of info, each a window of its own; closing the list closes info, the details with it; closing the details closes only them | Docked together in info's window, the list over the details (story 2.4) |

## 3. Capabilities (every kind, every row)

| ID | Capability | Mouse | Keys | Menu |
|---|---|---|---|---|
| C1 | **Focus** | A first click only focuses | Tab and Shift+Tab go to the next window | Window list click |
| C1b | **Select, then open** | A click selects; a double-click opens; a click on a tree row selects and brings that process's window forward if it is open | Enter opens | Process > Open |
| C2 | **Move** | Drag the title (on a line shared with the window above: the name) | `W`, then plain arrows (D7) | — |
| C3 | **Resize** | Drag a border or corner; the line two placed windows share resizes both, in every layout, anywhere on it but a name or a button | `W`, then Shift+arrows | — |
| C4 | **Maximize and restore** | □ or ❐, or double-click the title | `W x`; Ctrl+↑ and Ctrl+↓ act on the pane with the keys | Window > Maximize or restore |
| C5 | **Minimize and restore** | −, or a window list click restores; the frame buttons minimize or restore all | `W m`; `W M` minimizes all | Window menu |
| C6 | **Close and reopen** | ✕ | `W w`, `q`; reopen through its own key | Its menu item or the window list |
| C7 | **Snap to an edge** | Drag to a frame edge with a frost preview; corners give a quarter; the top edge shows the layouts bar; past its ends maximizes | `W` Ctrl+← and Ctrl+→ | Window > Dock left or right, Layouts |
| C8 | **Dock into another window** (as Visual Studio does) | Drag onto an edge of another window | `W d` | Window menu |
| C9 | **Pull out (undock)** | Drag the name or title off | `W u` | View > Panes |
| C10 | **Stack as tabs and unstack** | Drop onto a title line | `W s`, `W e` | Window menu |
| C11 | **Arrange** | The layouts bar | `W a`, `t`, `v`, `o`, `c`, `C` (cascade all: every group and stack apart first, each window on its own); `z` undoes, `W r` goes back to the defaults | Window menu |
| C12 | **Keys follow the front window** | — | A key never acts on another window; app-wide keys (`?`, `s`, `i`, `o`, `m`, `H`, `w`, `W`, `R`, the menus, `q`) stay app-wide; Esc gives the keys back to the window behind | — |
| C13 | **Remembered** | — | Every window comes back after a restart where it was: placement, size, docked, minimized | — |
| C14 | **Reset** | — | `W r` restores section 2's defaults in one step, and it can be undone | Window > Reset |
| C15 | **Saved layouts** | Save under a name, switch, rename, delete; built-in presets; reset always available | — | — (built in story 2.7) |
| C16 | **Everywhere** | Every capability by mouse, keys and menu, alone or with others, at 160x45, 78x24 and 46 columns, in every theme (truecolor, mono, terminal) | | |

## 4. Departures from Windows (all decided by the owner on 2026-12-13)

| ID | Decision | What it means |
|---|---|---|
| D1 | Keep | The session window has no ✕; `q` quits. A ✕ comes when several sessions can be open. |
| D2 | Change | A floating dialog is an ordinary window. A click outside it, or a key it does not use, no longer closes it; Esc or ✕ does. |
| D3 | Change | The transcript viewer is remembered across a restart like every other window. |
| D4 | Keep | A closed window stays in the window list marked ✕; that is how a closed box comes back. |
| D5 | Keep | On a background window, − □ ✕, a title drag and a border drag act on the first press. |
| D6 | Change | The ✕ in a group's corner, and `W w`, close the member with the keys; the session window itself never closes. |
| D7 | Change | `W`, then plain arrows, moves the front window. |
| D8 | Keep | Esc is spyrig's "back", not only a way to close dialogs. |

## 5. Gaps to close

Measured at build 74955a9. The proof rebuilt in E02 measures them again, and a gap it finds closed is recorded as closed.

| ID | Gap | Capability | Closed by |
|---|---|---|---|
| G1 | `W w` on the docked tree cannot close it | C6, D6 | Found closed by the rebuilt proof (story 2.1) |
| G2 | `W w` on a box cannot close it; only View > Panes does | C6 | Story 2.4 (a box also has its own ✕, and the last box closes too: the session window then says it has none) |
| G3 | With a process beside the tree, `W m` then a restore from the window list brings back the tree and boxes but not the process | C5 | Story 2.2 (measured by `scripts/tests/test_group_restore.py`: no kind's default placement puts a process beside the tree) |
| G4 | Docked settings, closed and reopened, open floating rather than where they were | C6, C13 | Story 2.2 |
| G5 | `v` from a pulled-out box or a process window hides the session window's tree | C12 | E02 (the rebuilt proof found it closed from a pulled-out box); closed from a process window by story 2.3 |
| G6 | A dialog docked at an edge is not remembered after a restart | C13 | Found closed by the rebuilt proof (story 2.1); the transcript viewer (D3) by story 2.2 |
| G7 | A pulled-out box is gone after a restart, because it is saved as closed | C13 | Story 2.2 |
| G8 | `W r` leaves a process window restored rather than maximized | C14 | Story 2.2 |
| G9 | A window whose title is on the workspace's top row cannot be dragged sideways; the drag maximizes it. Decided (owner 2026-12-14): a drag that starts on the top row moves the window sideways, and the top edge counts only after the pointer leaves the top row and comes back | C2, C7 | Story 2.3 |
| G10 | A title dropped two rows below the top docks into the top half though the pointer never reached the top edge | C7 | Story 2.3 |
| — | C15 saved layouts are not built | C15 | Story 2.7 |

Other E02 work from the PRD:

- Cascade all (story 2.5: `W C`, Window > Cascade all, beside `c`, which still cascades a docked group whole): every window on the screen undocks and cascades, including the tree, the session window, settings, help and every other dialog (owner). A window's own parts stay in it: the boxes in the session window, a process window's listing, info's details; one pulled out cascades as a window. The way back is reset (`W r`); cascade has no undo of its own (owner), and the windows' `W z` takes it back as it does any arrangement.
- The double line under a tree docked on the top band is removed (story 2.3: the boxes' names sit on the one line under the tree).

## 6. The contract proof

- **What it covers:** every kind in section 2, against every capability C1 to C15, by mouse, keys and menu.
- **How it runs:** it drives the real application in a real pty and judges each cell from the app's window state and the screen.
- **Where it runs:** at 160x45 in phosphor by default. With all sizes and themes on, it also runs at 78x24 and 46 columns and in mono and terminal.
- **What it reports:** one cell per kind and capability (pass, fail, or a skip that names its reason), with the screen before and after for every failure.
- **Gaps stay red** until they are built. A skip is allowed only where this contract says a kind does not have a capability; D1 (the session window's ✕) is one. The owner granted three more: C1b where a kind shows no rows (the session window, whose lines are its boxes', help and the transcript viewer); C9 for the session window, which hosts every group and has nothing to be pulled out of; and C12 for the sessions list, which previews the highlighted session in the session window behind it on each move, so ↓ there changes another window by design (story 2.3, Decision 1).
- **Where it lives:** in the repository's tests. It runs with the full suite.
- **The last baseline** before the proof was lost, at build 74955a9 and 160x45 phosphor: 269 pass, 38 fail, 29 skipped. The PRD's figure for cf1c327 is 36 failures (OQ-9).
- **The rebuilt proof** is `scripts/tests/contract_proof.py`, run by `scripts/tests/test_contract_proof.py`. It drives each cell on a fresh app and judges it from the screen and from the window state the app writes when `SPYRIG_STATE` names a file. It has 507 cells: the 13 kinds of section 2 that exist today (session window, box, box pulled out, process tree, process window, the eight dialogs), against C1 to C15, each by every way the table above lists (a "—" there has no cell). The frame has no cells: its place is fixed and it is not a window. Each expected failure is pinned to the reason it fails, so a cell that starts failing another way, or skips, fails the suite like any regression.
- **The new baseline**, at build e45c5b7 (window behavior as it was) and 160x45 phosphor: 375 pass, 117 fail, 15 skipped. Mono and terminal at 160x45 give the same cells, for the same reasons. At 78x24: 351 pass, 141 fail, 15 skipped. At 46 columns: 261 pass, 192 fail, 54 skipped (the tree's cells skip there).
- **OQ-9 is settled:** the old counts (38 and 36 failures over 336 cells) came from a proof that is lost and counted cells another way, so neither can be checked. This proof's count is the yardstick from here on, and stories 2.2 to 2.5 move it.
- **After story 2.2**, at 160x45 phosphor: 406 pass, 86 fail, 15 skipped (mono and terminal the same). At 78x24: 382 pass, 110 fail, 15 skipped. At 46 columns: 286 pass, 167 fail, 54 skipped. Story 2.2 closed G4 (24 cells), G7, G8 (2), D3 and the process window's C13. The pulled-out box's two C14 cells were the proof's own fault: its Esc after `W` Ctrl+← closed the offer to fill beside the window, so window mode stayed on. The proof now presses Esc again while window mode shows.
- **The 86 failures at 160x45 after story 2.2, by what kept them red:** C15 (13), D7 (13: `W` then arrows moves nothing), C1 (11: plain Tab never reaches a window outside the session window's boxes), C1b (11: a process window's line opens nothing until E01's details window; history's rows open nothing; Process > Open does nothing on a dialog's row), D2 (8: a click outside a floating dialog closes it), G10 (5), C6 (4), C8 (4), C4 (3: a box's title double-clicked, and Window > Maximize or restore on a box or the tree), C3 (2), C11 (2: a pane's title does not open the layouts bar), C12 (2: Esc in a pulled-out box; ↓ in the sessions previews in the session window), and one each for C5 (the window list does not restore the minimized tree), C7 (`W` Ctrl+← on a box), C9, C10, D6, G2, G5 (`v` from a process window) and G9. The test lists each cell with its id and reason, so a gap that closes fails the suite until it is taken off the list.
- **After story 2.3**, at 160x45 phosphor: 439 pass, 52 fail, 16 skipped (mono and terminal the same). At 78x24: 413 pass, 78 fail, 16 skipped. At 46 columns: 314 pass, 138 fail, 55 skipped. Story 2.3 closed D2 (8 cells: a click outside a floating dialog focuses the clicked window, which comes in front of the dialog; the dialog stays open), D7 (13: `W` then the arrows move the front window two columns or one row, window mode stays on, each step one undo), G9 and G10 (6: a drag that starts on the top rows ignores the top edge until the pointer leaves them), D6 (the group's ✕ and `W w` close the member with the keys; the session window never closes), G5 (`v` from a process window changes no other window), the pulled-out box's C12 (Esc gives the keys back to the session window), and the sessions list's C12 by the owner's skip above. D2 also closed three cells the 2.2 list pinned to other reasons: the session window's C8 and C10 by the mouse and the box's C8 by the mouse, whose outside click had closed the waiting list before the drag. At 78x24 and 46 columns, four cells that the old rule hid now fail another way there and are listed as C16: the box's C8 by the mouse at both sizes and the session window's C8 by the mouse at 46 columns (the dragged window does not dock into the waiting list there), and the process tree's C2 by the keys at 78x24 (the tree is gone after the session window comes off its maximized size). C11's top-edge path is unchanged: a drag that starts below the top rows still opens the layouts bar, maximizes past its ends and docks into the session window's top band.
- **The 52 failures at 160x45 after story 2.3, by what keeps them red:** C15 (13), C1b (11), C1 (11), C6 (4), C4 (3), C3 (2), C8 (2), C11 (2), and one each for C5, C7, C9 and G2.
- **After story 2.4**, the proof has 663 cells: the four kinds section 2 added (the listing, a box alone on its page, info's task list and info's details) join the 13, each against C1 to C15 by every way. At 160x45 phosphor: 617 pass, 30 fail, 16 skipped (mono and terminal the same). At 78x24: 570 pass, 77 fail, 16 skipped. At 46 columns: 436 pass, 172 fail, 55 skipped. Run on the build before the story, the four new kinds' cells gave 49 pass and 107 fail. Story 2.4 closed the shared causes those cells hit, for every kind: Tab and Shift+Tab go round every window in view, the session window's stops first, then each other window in the window list's order, a grouped dialog's own Tab handing on at its end (C1, 11 cells of the old kinds); a box has a ✕ on its name's line, `W w` closes the box with the keys, the last one too (G2), and `W` Shift+arrows, `W x`, Window > Maximize or restore, `W` Ctrl+←, `W d`, Window > Dock and the layouts bar act on a box chosen by a click (C3, C4, C6, C7, C8, C11: 9 cells of the box, and the process tree's C3 by the keys, C4 by the menu, C5 and C11 by the mouse); Process > Open on a dialog's row opens it, as Enter does (C1b by the menu, 5 dialogs). Every C1 to C14 cell of the new kinds passes at 160x45 in the three themes except the listing's C1b, which waits for E01's details window as the process window's does. "The last box stays" is lifted: with no box left the session window says so, and at home a box alone on its page still draws its name on the session window's title line. Closing the listing closes its process window; closing info's task list closes info, the details with it; closing the details closes only them. At 78x24 and 46 columns, the new kinds' cells that fail only there are listed as C16, as the other kinds' are, along with three cells of old kinds that now pass at 160x45 but not there: the process tree's C3 by the keys at 78x24, and the box's C11 by the mouse and the sessions list's C1b by the menu at 46 columns. The box's C7 by the keys at 46 columns now fails another way there (it is not snapped to the left edge, where it was gone).
- **Decision 4 (owner):** three changes to the look are kept: a process window's title line carries its listing's label, "listing", while its details show; on a short screen info's details stay docked under a smaller list; and info's list has no bottom line (its count and hints) while its details are docked under it.
- **The 30 failures at 160x45 after story 2.4, by what keeps them red:** C15 (17, built in E03), C1b (9: the process window's and the listing's lines open nothing until E01's details window, and history's rows open nothing), C6 (3: a pulled-out box closed does not open again by its own key) and C9 (1: the process window pulled out by the mouse).
- **After story 2.5**, at 160x45 phosphor: 624 pass, 23 fail, 16 skipped (mono and terminal the same). At 78x24: 624 pass, 23 fail, 16 skipped. At 46 columns: 586 pass, 22 fail, 55 skipped. The 23 are the same at every size (at 46 columns the process tree is hidden, so its C15 cell skips): C15 (17, saved layouts) and C1b (6: the process window's and the listing's lines, which open the details window); two stories of this epic build them, and the epic does not close before 0. Story 2.5 closed the other 7 at 160x45: a box pulled out and closed opens again in its own window, where it was (C6, 3); history's rows select, then open their process (C1b, 3); a docked process window pulls out by its name (C9, 1). It added Cascade all to C11 (by the keys and the menu, with both ways back), and to C6 that a window closed and opened again is where it was.
- **After story 2.6**, the proof has 702 cells: the process's details join as a kind of their own, against C1 to C15 by every way (39 cells). At 160x45 phosphor: 668 pass, 18 fail, 16 skipped (mono and terminal the same). At 78x24: 668 pass, 18 fail, 16 skipped. At 46 columns: 630 pass, 17 fail, 55 skipped. Every failure left is C15 (saved layouts, story 2.7), one for each kind (at 46 columns the process tree is hidden, so its cell skips). Story 2.6 closed the 6 C1b cells: opening a line of the process window or its listing (a double-click, Enter, Process > Zoom) brings its details out as a window of their own on that line. One of the two parts is out at a time. The details name the process and the line, follow the listing's cursor and stay over their process window; closing them closes only them. In a process window too small for both parts, the one with the keys shows. In the proof, a part at home is judged for C2 by the keys on its window's place, since the window moves and comes off its maximized size; for C3 by the mouse, details that fill the bottom of the window are resized by the line they share with the listing; and for C8 the waiting list is moved off that line first, as for a box.
- **Lines between placed windows** (owner's rule, for every layout): `scripts/tests/test_layout_lines.py` drags every shared line of every layout of the layouts bar, and of Tile, Columns and Rows, with either window in front and with every kind of window on each side. No window may come off its place, and both sides must resize. Where lines meet, at four corners or a T, the joint moves both ways with every window round it, whichever is in front. That holds for lines of different kinds too: one inside a window (between its panes, or between windows docked together) that ends on a line between windows moves with it, as one drag, one Esc and one undo. The joint's cell is the joint's even where a name lies over it. Before, a drag on the line over a lower window took that window out, since the line is also its title line.
- **The cells that failed only at 78x24 or 46 columns** (C16) are gone from the list. Faults of the proof: a submenu drawn left of its menu, a menu item or a title cut short with …, a window list entry behind the `+N` (reached through its click, which opens the Window menu on every window), a drop on the layouts bar where it covers the middle of the screen, the waiting list lying over the label a cell drags, and the process tree already at its least width (resized wider there, not narrower). Gaps of the app: the session window coming off its maximized size, or tiled, too small for the tree docked in it; the letting go of the press that opened a submenu choosing the item under it; a lone box's ✕ left out of a short title line while clicks still counted it; Ctrl+← and Ctrl+→ refused on a box or listing with no room beside the others (it goes to that edge of the frame as a window of its own); the session window dragged onto a dialog at 46 columns with no room to host it; and the session lists' columns squeezing the session itself away. For a window docked into another, C11 reads the rect of the group as well as its own: a docked group is one window (section 1).
- **Skips (16):** D1 (the session window's three C6 cells); the session window's three C9 cells; C1b for the session window, help and the transcript viewer (nine cells); the sessions list's C12 (Decision 1 of story 2.3).
- **Not measured yet:** D5. G3 needs a process window beside the tree, which no kind's default placement gives, so `scripts/tests/test_group_restore.py` measures it apart from the proof. Parts of rows no cell takes: C1's Shift+Tab; C5's `W M` and the frame's buttons; C6's `q`; C7's Ctrl+→, corners, the frost preview, the layouts bar's ends and Window > Layouts; C10's unstack by the mouse; C11's `W a`, `t`, `o` and `c` (only `v`, `C`, `z`, `r`, the layouts bar's first layout, Window > Columns and Window > Cascade all are taken); C12's app-wide keys (only ↓, `v` and Esc are taken).
