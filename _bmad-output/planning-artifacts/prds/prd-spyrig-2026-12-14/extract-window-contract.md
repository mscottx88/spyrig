# Extract: window contract and multi-process brief

Sources: `~/spyrig-work/window-contract/contract.md` (APPROVED by the owner 2026-12-13; edited through 2026-12-14), `~/spyrig-work/multi-proc/brief.md` (owner 2026-12-14; the next build). Extracted 2026-12-14. Both files live outside the repo.

## Status and framing

- Contract status: "APPROVED by the owner 2026-12-13 ("Yes": section 2 as written, and the recommendation on every departure D1-D8)". A real-terminal test is generated from the page and proves each cell; "Anything a window kind cannot do is listed as a gap to close, not as a design choice." [contract.md:1-3]
- The yardstick (owner 2026-12-13): "The idea is to create an intuitive windows-like experience." Each capability names what Microsoft Windows does; spyrig matches unless the owner decides otherwise; departures are listed. [contract.md:5]
- Next build (brief): many process windows as tabs beside the tree, and the details pane as its own window; starts after the "Messages" agent is done ("one background agent at a time"); branch `feat/multi-proc` off main. [brief.md:1-3]

## Owner rules (verbatim)

- "Any window that can be a window is a window. What the user does is up to them." [contract.md:8; brief.md:10]
- "A window is a window is a window": one capability set for every kind, alone or with others, no second-class windows. [contract.md:9]
- "The layout should be intuitive from the start and resettable." Layouts and saved layouts are options. [contract.md:10]
- Docked windows are one window: one set of controls in the group's corner; minimizing one minimizes them all; an undocked window has its own controls. [contract.md:11]
- "Clicking a window ... should not do anything but bring it to the focus." / "A window with focus, clicked again on a line item, should focus on that. A window without focus on click should just bring it to the foreground." Owner chose: a click selects, a double-click opens. [contract.md:12]
- Owner 2026-12-14: "When I double click or otherwise select a process from the process tree, if it's session output window is not yet open it should open. any existing process windows should also remain open. I should be able to open as many process windows as I want." [brief.md:6]
- Owner 2026-12-14, where new windows go: "Tabs beside the tree" (newest in front, as VS Code editor tabs; any tab pullable into its own window). [brief.md:7]
- Owner 2026-12-14, single click on a tree row: "Select; bring forward if open" (no open until double-click or Enter). Replaces 2026-12-12 "follow". [brief.md:8; contract.md:35]
- Owner 2026-12-14: "when in a maximized process window, 'v' should bring the process tree to the foreground." (process returns to its tab beside the tree; tree gets the keys; overrides T8 for this case). [brief.md:9, 17]
- Owner 2026-12-14 on details: "Why doesn't "details" act like a window?" → "yes, add details as a window to that build". [brief.md:10]

## Window kinds (contract section 1)

- Frame: title bar, menu bar, window list (taskbar), keys row, status line; the whole terminal. [contract.md:18]
- Session window: one Claude Code session holding its boxes; maximized in the workspace. [contract.md:19]
- Box: one process's live lines, tiled in the session window. Box pulled out: a box in its own window, where dropped. [contract.md:20-21]
- Process tree: docked left, 1/4 wide (≥24 columns), hidden under 47 columns. [contract.md:22]
- Process window: one process (list of lines + details); "as many as the user opens (owner 2026-12-14)"; as tabs beside the tree when shown, newest in front; else maximized; "opening one never closes another". [contract.md:23]
- Dialogs: help, settings, info, waiting list, sessions, live sessions, history, transcript viewer; floating, centered. [contract.md:24]
- Details window: one process window's details (command, result, output), docked in its process window's group by default; pullable, floatable, dockable (owner 2026-12-14). [contract.md:25]
- Next phase (deferred): a process window's list, a box alone on its page, info's task list and details, each its own window. [contract.md:26; brief.md:20]

## Capabilities C1-C16 (every kind, every row)

- C1 Focus: first click only focuses (owner 2026-12-13); Tab/Shift+Tab next window; window list click. [contract.md:34]
- C1b Select, then open: click selects; double-click or Enter opens; single click on a tree row selects and brings its window forward if open (owner 2026-12-14). [contract.md:35]
- C2 Move: title drag; no move key today (D7 decided: build W then plain arrows). [contract.md:36, 62]
- C3 Resize: border/corner drag; W then Shift+arrows. [contract.md:37]
- C4 Maximize/restore: □/❐, title double-click, W x, Window > Maximize or restore (plain Ctrl+↑/↓ act on the pane with the keys). [contract.md:38]
- C5 Minimize/restore: − , W m, window list click restores; W M minimize all; frame buttons minimize/restore all. [contract.md:39]
- C6 Close/reopen: ✕, W w, q; reopen via its own key, menu item or window list. [contract.md:40]
- C7 Snap to an edge: frame edge drag with frost preview, corners quarter, top edge layouts bar, past its ends maximize; W Ctrl+←/→; Window > Dock left/right, Layouts. [contract.md:41]
- C8 Dock into another window (as Visual Studio): drag onto edge, W d; docked group is one window. [contract.md:42]
- C9 Pull out (undock): drag name/title off, W u, View > Panes. [contract.md:43]
- C10 Stack as tabs/unstack: drop onto a title line, W s / W e. [contract.md:44]
- C11 Arrange: layouts bar, W a/t/v/o/c, z undo. [contract.md:45]
- C12 Keys follow the front window; a key never acts on another window (owner 2026-12-13); app-wide keys (? s i o m H w W R, menus, q) stay app-wide; Esc gives keys back to the window behind. [contract.md:46]
- C13 Remembered: every window comes back after restart where it was (placement, size, docked, minimized). [contract.md:47]
- C14 Reset: W r or Window > Reset to section 1 defaults, one step, undoable. [contract.md:48]
- C15 Saved layouts: save under a name, switch, rename, delete; built-in presets; reset always available. "Not built (a gap)". [contract.md:49]
- C16 Everywhere: every capability by mouse, keys and menu, alone or with others, at 160x45, 78x24 and 46 columns, in every theme (truecolor, mono, terminal). [contract.md:50]

## Departures D1-D8 (all decided 2026-12-13)

- D1 KEEP: session window has no ✕; q quits; "a ✕ comes when several sessions can be open (owner 2026-12-06)". [contract.md:56]
- D2 DECIDED CHANGE: floating dialogs become ordinary windows; a click outside or an unused key no longer closes them; Esc or ✕ does. (Today help closes on any unused key and floating dialogs close on a click outside.) [contract.md:57]
- D3 DECIDED CHANGE: the transcript viewer is remembered across restart like the rest. [contract.md:58]
- D4 KEEP: a closed window stays in the window list marked ✕ (how a closed box comes back). [contract.md:59]
- D5 KEEP: on a background window, − □ ✕, title drag and border drag act on the first press (built in T7). [contract.md:60]
- D6 DECIDED: the ✕ in a group's corner (and W w) closes the member with the keys; the session window itself never closes (fixes G1). [contract.md:61]
- D7 DECIDED CHANGE: W then plain arrows move the front window. [contract.md:62]
- D8 KEEP: Esc is spyrig's "back" (not only dialogs close). [contract.md:63]

## Gaps (contract section 4, measured at T2 build 74955a9, 2026-12-13)

- Keyboard window commands probe: 225 runs (every kind × W m, x, w, u, d, s, e, t, c, Shift+arrows, Ctrl+arrows, r). [contract.md:67]
- G1: W w on the docked tree cannot close it ("the session window stays: q quits"); breaks owner 2026-12-12 "the tree can be minimized or closed", C6 → with D6. [contract.md:71]
- G2: W w on a box cannot close it; only View > Panes → every-panel phase. [contract.md:72]
- G3: process beside the tree + W m, restore from window list brings back tree and boxes but not the process → fix after T8. [contract.md:73]
- G4: docked settings closed then reopened opens floating, not where it was (C6, C13) → fix after T8. [contract.md:74]
- G5: v from a pulled-out box or a process window hides the session window's tree (C12) → T8 (T8 merged as cf1c327 per git log). [contract.md:75]
- G6: a dialog docked at an edge (Ctrl+→) not remembered after restart (8 failures) → fix after T8. [contract.md:86]
- G7: a pulled-out box is gone after restart (saved as closed) → "fix after T8, first". [contract.md:87]
- G8: W r leaves a process window restored instead of maximized (C14) → fix after T8. [contract.md:88]
- G9: a window whose title is on the workspace's top row cannot be dragged sideways (drag maximizes). DECIDED (owner 2026-12-14): "a drag starting on the top row moves sideways; the top edge counts only after the pointer leaves the top row and comes back". [contract.md:89]
- G10: a title dropped two rows below the top docks into the top half though the pointer never reached the top edge → fix after T8. [contract.md:89]
- C15 saved layouts not built (1 failure). [contract.md:85]

## Proof numbers / quality bars

- Contract proof (13 kinds × C1-C15 by mouse, keys and menu, 160x45 phosphor, judged from app window state): 269 pass, 38 fail, 29 skipped. Failures: 13 C2 move by keys; 6 C1 click on a background window does more than focus; 2 C12 v from other windows; 3 C6 docked tree cannot close; 1 C15; 8 G6; 1 G7; 1 G8; 3 G9/G10. [contract.md:77-89]
- Owner's three rules check (real terminal, state file + screen): 4 of 14 pass at 74955a9; R1 click on window behind selects/opens (5 cases), R2 single click opens a process (2 cases), R3 v from another window hides session tree (2 cases); expected to pass after T7 and T8. [contract.md:91]
- Proof spec: every kind × every capability × mouse/keys/menu, at 160x45, 78x24 and 46 columns, in phosphor, mono and terminal; report with one cell per kind and capability, screen before and after; "Gaps stay red until they are built." [contract.md:95]
- Multi-proc test bar: unit tests failing first on the base; pty checks (`test_interactions` @check pattern) at 160x45, 78x24, 46 cols, phosphor/mono/terminal; golden screens of a fresh start unchanged except where intended; add contract-proof kinds "process tabs" and "details window" and run the whole proof before and after: "no pass→fail"; help copies, demo scenes + narration updated. [brief.md:22-27]

## Multi-proc build behavior (planned, not built)

- Double-click/Enter on a tree row (or a box line double-click, Process > Open) opens the process window if not open, else brings it front with keys (no duplicate); with the tree shown, a new one is a tab in the stand-in area beside the tree, newest in front; with tree closed/minimized/narrow, maximized, earlier ones stay as tabs. [brief.md:13]
- Existing process windows never close because another opens; supersedes owner 2026-12-12 T2.1 "a second drill replaces the first" and Q1 "follow"; dated comments must be updated. [brief.md:14]
- Single click on a tree row selects; brings an open window's tab forward; keys stay in the tree; nothing opens. [brief.md:15]
- Esc on the front process tab shows the boxes again; tabs stay open and listed; ✕ closes the front tab only (D6). [brief.md:16]
- Tabs use existing stack machinery (W s / W e, drop onto a title line); labels are process names truncated with …; each listed in the window list. [brief.md:18]
- Restart restores open process tabs (C13); W r default layout has no process windows (to confirm). [brief.md:19]
- Details window: title `details · <process> · line N`, full control set, passes C1-C15; default docked with its process window in today's rect so a fresh start looks unchanged; one per process window, follows that process's selected line; a pulled-out details window keeps its own process whatever tab is front; Tab switches listing/details, Esc back to listing; `u`, `/`, `y` keep working; layout remembered; W r restores. [brief.md:20]

## Open questions in these sources

- Esc on a process tab: exact definition was posed as a question ("closes the boxes' stand-in view? Define: …"). [brief.md:16]
- Whether W r's default has no process windows open ("confirm by reading contract section 1"). [brief.md:19]
- Keys after single-click bring-forward: brief reasons "keep the keys in the tree". [brief.md:15]
- What the ✕ closes for groups other than the process-beside-tree group was unwritten until D6. [contract.md:61]

## Glossary candidates

- **Window contract**: the approved capability list C1-C16 every window kind must pass. **Capability (Cn)**, **Departure (Dn)**, **Gap (Gn)**. [contract.md:28-89]
- **Window kind**: Frame, Session window, Box, Box pulled out, Process tree, Process window, Dialog, Details window. [contract.md:16-26]
- **Docked group**: windows docked together acting as one window with one control set. [contract.md:11, 42]
- **Stand-in area**: the place beside the tree where a process window stands in for the boxes. [brief.md:13]
- **Process tab**: a process window stacked as a tab in the stand-in area. [brief.md:7, 18]
- **Contract proof**: the generated real-terminal test and its report. [contract.md:77, 95]
- **Owner's three rules (R1-R3)**: click only focuses a background window; single click selects, double-click opens; keys never act on another window. [contract.md:91]
