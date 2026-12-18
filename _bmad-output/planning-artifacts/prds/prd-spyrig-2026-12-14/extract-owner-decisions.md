# Extract: dated owner decisions in code and git history

Sources: `grep -rn "owner 20" scripts/ demo/ README.md` (377 hits: 197 in app/demo code, the rest in `helptext.py`, README and tests) and `git log` bodies mentioning the owner (122 commits, 2026-11-28 to 2026-12-14). Grouped by topic. Newest date wins; superseded items are marked SUPERSEDED with what replaced them. Decisions already quoted in extract-product-surface.md from `helptext.py` are repeated here only when needed for a conflict. Extracted 2026-12-14.

## Process and architecture

- 2026-12-04: "dashboard.py is enormous. it should be decomposed into pieces inside a folder with a main.py" → `scripts/spyrig/` package, `dashboard.py` a launcher/facade. [scripts/dashboard.py:7; spyrig/__init__.py:1; test_split.py:1; git log (10+ split commits)]
- No module grows past 1,500 lines (`LIMIT = 1500`), checked by `test_split.py`. [test_split.py:3, 25, 186]
- 2026-12-07: "keep 1,800 until the windows rework, then split windows.py" → split in phase 2.0 (windows_base, windows_drag, windows_groups); the 1,800 exception is gone (`OVER = {}`). [spyrig/windows.py:34; test_split.py:26; git 55b604b]
- 2026-12-01 decisions are recorded beside the code ("owner 2026-12-01"); this is the convention for every dated decision. [git log body, 2026-12-01]
- 2026-12-01: "improve the existing code ... Work in parallel". [scripts/tests (quote)]
- 2026-12-04: "fix bugs" (the two bugs the keysets design found; e.g. ASCII-only digit keys). [spyrig/keyboard.py:190; git log]
- 2026-12-07: redesign approved ("yes, go with that redesign"), phase 1 of 6. [git log body]
- 2026-12-09: sidebar speed "Later, as backlog"; 2026-12-12: "Do them all" (backlog follow-ups done: sidebar perf da408e0, deploys fix add4289). [git log body]
- 2026-12-12: "yes, fix the deploys box after phase 4" (built, add4289). [git log body; tests quote "yes, fix the deploys box"]
- 2026-12-12: "looks good" (the tree-as-window block as shown). [git log body]

## Windows model (frame, windows, panes, dialogs)

- 2026-12-02: "Add this windowed capability to spyrig in a consistent way. make all content in a window, dockable, moveable, arrangeable"; "The whole screen should appear in a fullscreen MDI form"; "When in single session mode (only one open) it should be fullscreen within the MDI"; "think of the system in windows style" with "- + x on all windows". [spyrig/dash_desk.py:17-19; git log body]
- 2026-12-02: "The new dashboard should have a top level menu bar now" (menu bar as in Windows). [spyrig/menu.py:1; dash_menus.py:13]
- 2026-12-02: "the panes should be resizable like a flex grid too". [spyrig/dash_panes.py:17; panes.py:1]
- 2026-12-02: "- + X on all windows" — SUPERSEDED for panes by 2026-12-03 "no pane buttons" (− □ ✕ are windows' only). [plan-v2-final.md:49; dash_compose.py:56; main.py:110]
- 2026-12-03: "SHARED BORDERS" (no double borders, one line between neighbors). [render.py:458, 680; panes.py:9; dash_compose.py:347]
- 2026-12-03: "TITLES" (session window title = session's title, "main session" if none). [dash_compose.py:648]
- 2026-12-03: "DOCKING": windows docked together form one window with one border and one title line; "undock by dragging the label away". [windows.py:20; dash_desk.py:167; dash_drag.py:274]
- 2026-12-03: "labels on lines" (a pane's name on its top line); grid boxes hang one row under the title line so every box shows its name. [dash_desk.py:36; dash_panes.py:207]
- 2026-12-02 dialogs never docked — SUPERSEDED by 2026-12-03: "Dialogs should act like all windows do"; "only a docked one is saved in the layout" ("DIALOGS ARE WINDOWS"). [helptext.py:97; dash_panes.py:49; windows.py:15, 573]
- 2026-12-03 floating dialog closes on a click outside — SUPERSEDED by window contract D2 (2026-12-13): floating dialogs are ordinary windows; Esc or ✕ closes them (decided, not yet built per contract §4). [contract.md:57]
- 2026-12-05: "'listing' cannot be torn away. it has no title bar." [git log body]
- 2026-12-06: "a window is a window is a window"; plan 4.10's count rule (Cascade/Tile/Stack only with 2+ windows) dropped: window commands act on the session window alone too. [dash_desk.py:286; dash_keys.py:303; dash_menus.py:131, 197; helptext.py:391-393]
- 2026-12-02 a single open session fills the frame — SUPERSEDED by 2026-12-06: the lone session window opens maximized, ❐ restores it to a window; it stays where it was put (rule that sent it back to filling dropped); "keep it" (title line kept when maximized). [dash_desk.py:24, 149; dash_compose.py:200; tests quote]
- 2026-12-06: "the broken outer border, at the expense of vertical space, should be avoided. either encompass the whole window or drop the borders." (encompass: full-height side lines, tees). [render.py:826]
- 2026-12-06: "can the joints between gradient borders use a gradient value itself to try to blend at that joint?", "make the blend work +/2 spaces from the arbitrary joint", "the blend should work for the comet too". [render.py:969]
- 2026-12-06: W w on a pane of the session window: it has no key (closes the window with the keys). [dash_menus.py:175]
- 2026-12-07: "this double title bar is awkward" → one title line per window; a box alone on its page has the title line as its top line. [dash_grid.py:161; dash_panes.py:214]
- 2026-12-07: "windows need a maximize / restore button". [windows.py:438]
- 2026-12-07: "The min/max/restore buttons are not rendered consistently. Some have grey backgrounds, some don't." → buttons on the terminal's own background. [dash_compose.py:607; git af72567]
- 2026-12-07: "zoom = maximize a process window" (redesign phase 2): one window per process, listing over details, opened maximized. [dash_process.py:1]
- 2026-12-07: zoom on a docked process window maximizes it alone; Esc puts it back docked. [windows_groups.py:267; dash_process.py:364]
- 2026-12-07 Q1: ❐ on a zoom-opened window = "Normal window". [tests quote]
- 2026-12-12: "close the whole window" (x on a maximized process window's listing). [dash_panes.py:378]
- 2026-12-12: "the tree can be minimized or closed or pulled out into its own window. it should by default act like a sidebar (docked leftside)". [dash_sidebar.py:1; windows_groups.py:198; demo/frames.py:84]
- 2026-12-12 Q3 "yes, any docked window minimizes alone" — SUPERSEDED same day: "OK so when windows are docked they should share a common control set of functions in the corner. When window is undocked it should have its own set of controls in the corner. When two or more windows are docked, minimizing one minimizes them all, etc." [git log 2e00756 body; tree-drill/design.md:561-565]
- 2026-12-06 "no ✕ on the session window until several sessions" — SUPERSEDED for one state by 2026-12-12 Q4: while a process stands in for the boxes, a ✕ on the session window's title line "closes the process (never the session)". [dash_panes.py:653; windows.py:247]
- 2026-12-12 layouts: "Can one of the layouts include a top half full width dock?" (top/bottom halves second in the layouts bar, so a narrow bar keeps them); latest: "Keep maximize and add the full width top dock layout from the top-half layout." [windows_base.py:19; git log body]
- 2026-12-12: "People can create their own layouts this way. Move a tree to the top maxes it wide. …" [git log body]
- 2026-12-12 deploys box torn off vanished until W r → stays in its window (fixed). [dash_desk.py:180]

## Process tree, drill-in and process windows

- 2026-12-01: "a tree that expand and collapse, expand all, collapse all"; ← folds or goes to parent, → unfolds or first child; ▾/▸ click toggles. [dash_tree.py:36, 146; dash_sidebar.py:238; dash_mouse.py:259]
- 2026-12-01: "+ and - work differently in the process tree and settings" → `-`/`=` all-or-nothing everywhere; refresh moved to `{`/`}` ("Remap the main screen refresh keys - / + to something else and use them for trees"). [dash_tree.py:73; dash_keys.py:374-379]
- 2026-12-01: "processes sort differently, which can cause the cursor to jump" → stable tie order. [dash_tree.py:97]
- 2026-12-01: tree rows show the same ctx gauge bar as the box. [dash_tree.py:175]
- 2026-12-01: "Clicking a process in the tree should choose it (drill in)"; "Clicking a line in a process should drill into it."; "Clicking a session should choose it." — SUPERSEDED by 2026-12-13: "A window with focus, clicked again on a line item, should focus on that. A window without focus on click should just bring it to the foreground."; "Select; double-click opens". [git cbcd9e5, 4af64b1, 166f65f; dash_grid.py:80, 103; dash_keys.py:417; dash_mouse.py:274]
- 2026-12-02: tree click on a non-active row only shows it; second click on the selected row zooms ("again: zoom") — SUPERSEDED by 2026-12-13 select/double-click (T7). [plan-v2-final.md:54; tree-drill/design.md:439]
- 2026-12-02: "drilling into a process line should just pull up the full text for that line, not drill into the whole process detail screen". [SKILL.md:61]
- 2026-12-05: "the 'details' about the context and everything should appear in the 'listing' header. with a separator between the list." [dash_grid.py:191]
- 2026-12-07 zoom maximizes a process window — SUPERSEDED while the tree is on screen by 2026-12-12: "clicking a process in the tree closes tree, it should just show that process list of output" (drill-in beside the tree). [dash_process.py:101, 117; windows_groups.py:334; demo/frames.py:77]
- 2026-12-12 Q1 "yes, follow" (another tree row shows that process beside the tree) — SUPERSEDED by 2026-12-14 "Select; bring forward if open" (multi-proc brief; not yet built; code still follows at dash_sidebar.py:248, dash_process.py:195). [dash_sidebar.py:248; dash_process.py:195; multi-proc/brief.md:8]
- 2026-12-12 T2.1 "a second drill replaces the first" — SUPERSEDED by 2026-12-14: "I should be able to open as many process windows as I want." (tabs beside the tree; not yet built). [multi-proc/brief.md:6, 14]
- 2026-12-08: sidebar a quarter of the session window (`SIDE_SHARE = 0.25`), ≥24, hidden below 47 columns; double-click on its line returns to a quarter. [dash_sidebar.py:19, 264; dash_compose.py:307]
- 2026-12-13: "using 'v' on an unrelated window manipulates the tree view of another unrelated window." → keys act only on the window with the keys (T8). [dash_sidebar.py:189-197; dash_keys.py:35, 222]
- 2026-12-14: "when in a maximized process window, 'v' should bring the process tree to the foreground" (overrides T8 for that case; not yet built). [multi-proc/brief.md:9, 17]

## Keys and navigation

- 2026-12-01: "make sure all navigation is consistent"; "search for any inconsistencies across screens" (one `range_note` format). [helptext.py:268; lists.py:160-162; navigation-model.md:1]
- 2026-12-01: "Tabbing in help causes the sections to pop to the top, causing inconsistent scroll" → `follow_view`. [lists.py:20]
- 2026-12-01: "Add search to anything reasonable"; "Can we highlight the found search elements letter by letter?"; "Can't search details in info?". [lists.py:489, 576; dash_info.py:31, 306, 448; dash_process.py:676]
- 2026-12-01: "Arrow down through settings is pausing on group labels and you can see it" → open headings never a stop. [dash_settings.py:232]
- 2026-12-01: settings drop main-screen key shortcuts for rows ("probably best to drop them since they are ignored anyway"). [dash_settings.py:265]
- 2026-12-02: "Arrows will conflict with trees and other motion in Dash. With Ctrl+Arrow we could support window "controls"." [dash_keys.py:165; helptext.py:282]
- 2026-12-03: q closes a process window, quits only from the session window (plan-v2 §5.3); 2026-12-01 table had q quit from zoom too — SUPERSEDED. [dash_process.py:417; helptext.py:279-281]
- 2026-12-04: wrap toggle Alt+Z ("Alt+Z is used in VS Code for this") — SUPERSEDED same day: "go without an Alt+Z combo, that also does not collide with existing keybindings" → `u`. Alt+Z never reaches VS Code's terminal on the owner's machine. [dash_tree.py:102; dash_viewer.py:257; dash_keys.py:368; git 8cb1dc9]
- 2026-12-04: a right-click paste must not trigger a search; pasted text is never keys. [keyboard.py:91; git log]
- 2026-12-05: a click keeps a typed `/` filter and then acts ("dragging windows did not work in filter mode"). [helptext.py:296; git log]
- 2026-12-07: "Pick up, follow, drop" for a terminal that lost a release; at most 3 terminal resets per lost release, 1 s apart. [dash_keys.py:72, 115; screen.py:204]
- 2026-12-07: "sometimes dragging windows by their title works sometimes it does not"; "dragging over claude and releasing still breaks the app". [tests quote; git log body]
- 2026-12-08: "Consistency with tab order is also important"; Tab is the ring and follows the screen, arrows and Tab agree after boxes were moved. [dash_panes.py:458-460]

## Mouse

- 2026-12-01: "Can the mouse not take any effect unless the terminal currently has focus?" (Mouse needs focus); "can the wheel always work regardless of focus?"; "Can the wheel also grant focus when it's not there so a subsequent click is not doubly required?" (click within 3 s of wheel acts). [prefs.py:71-78; git log]
- 2026-12-01: "Mousewheel over a process should scroll that process, not tab between processes"; "Mouse wheel over main session is still scrolling process tree selections". [dash_mouse.py:660; git cbcd9e5]
- 2026-12-01: settings ‹/› one step per click; › aligned in one column; section heading click folds. [dash_mouse.py:548-554; dash_frame.py:77]
- 2026-12-02: "Can the scroll bar itself be scrolled and the content updated in real time ?". [dash_mouse.py:381]
- 2026-12-05: on a click that took a drag, the offer stays up. [dash_mouse.py:60]
- 2026-12-07: "only the content should grow and the scroll bar adjusted" (a box scrolled back stays on its lines as new ones arrive). [dash_mouse.py:601]
- 2026-12-13: "clicking a window in this mode should not do anything but bring it to the focus." [dash_mouse.py:96-122; dash_drag.py:70]

## Settings, header and lists look

- 2026-12-01: "Group settings?" → sections + search. "Make settings responsive so the status column is not truncated unnecessarily" (width ≥74); "keep a static column width across pages so settings do not move around"; "scroll bar lost in settings". [helptext.py:217; dash_settings.py:291, 338, 404]
- 2026-12-01: "Hide finished and Hide finished after can be combined."; "Hide finished : never ?" (inf). [helptext.py:168; prefs.py:16]
- 2026-12-01: "Option for show / hide dead" (sessions). [prefs.py:36]
- 2026-12-01: "can cpu, memory, disk ... be expressed with the same style gradient progress bar or percent (option)" (System style). [prefs.py:37]
- 2026-12-01: "When Bell is toggled on it should sound. When it is toggled off it should not." [dash_settings.py:142; git 4acf4e6]
- 2026-12-01: "Can the spinner style animate in the settings window?" (yes). [dash_settings.py:89]
- 2026-12-01: "lists should also only highlight the label"; group headings drawn the same ("should be consistent"); ▶ cursor vs ▸ folded. [dash_frame.py:40, 64; theme.py:190, 202]
- 2026-12-01: title bar left = project wordmark + git branch; right = session title. [dash_frame.py:172, 189]
- 2026-12-01: "You can't see the theme name anymore on the main screen?" → theme name in header/status while it fits; "should be there at the top like it used to be". [dash_frame.py:290-293; git ec7f5ef, 583c796]
- 2026-12-01: "Why aren't the progress bars ... more like the ctx meter progress bar?"; "Why aren't progress bars in process view rendered gradient colors?" → one bar for both. [model.py:13; tests quote]
- 2026-12-01: header active mark spins like a running box. [dash_frame.py:268]
- 2026-12-02: "Running should always show if something is running" (spinner on every title line, label, window-list entry); "why arent running info animated?". [dash_grid.py:119, 284; dash_panes.py:683]
- 2026-12-07: "i think we should hide with an option the test lock line at the top" (Test lock line setting). [dash_frame.py:334]

## Viewer, info, copy

- 2026-12-01: "I don't really want to 'open in VS Code'" → "Show here, VS Code inside" (`e` viewer, `E` opens VS Code); nothing in info opens an editor. [dash_keys.py:393; dash_viewer.py:66; readers.py:431; dash_info.py:398]
- 2026-12-01: "Details pane focus decides" (`y`/`Y` in info). [dash_info.py:411]
- 2026-12-04: "can we toggle line wrapping in details ?", "horizontal scrolling ?", "horizontal scroll bars ?". [lists.py:362]

## Motion and delight

- 2026-11-30: "the active window has comet, regardless of production. It was meant to be a fun focus indicator." — SUPERSEDED as default by 2026-12-01 (comet "only work with production": `output` default), kept as the `focus` option; 2026-12-01 "Can comet features in settings be combined? off | focus | output". [dash_motion.py:292; motion.py:87; helptext.py:196; git c0dc765]
- 2026-11-30: comet hold 15 s after a box's last output ("the first 2 s hold showed it for a split second only"). [motion.py:92]
- 2026-11-30: "Animate unfocused" on by default (in VS Code the dashboard is watched while typing elsewhere). [dash_motion.py:114]
- 2026-11-30: comet darker on light themes (paper) so it does not vanish. [motion.py:201]
- 2026-12-01: comet "a lit line, never a filled block" ("this blocky thing is going around" was terrible); a test forbids background/reverse on comet cells. [motion.py:398; git f32db06]
- 2026-12-01: comet "very very subtle" on many themes → per-border contrasting color (ΔE). [motion.py:372]
- 2026-12-01: comet slow by default (old pace now "fast"). [motion.py:84]
- 2026-12-01: every spinner turns clockwise; "variations of spinner styles ... as another setting, with the current as the default". [motion.py:39, 42]
- 2026-12-01: "Make it matrix style" (half-width katakana screensaver); "The screensaver should use gradient / comet effects too"; "turning on the screensaver manually with Z does not work" (Z works even with another session waiting). [motion.py:629; dash_motion.py:340; tests quote]
- 2026-12-02: snooze "a collection of faces starting with eyes open, droopy eyes, yawn, sleep, snoozing"; 2026-12-03: "the snooze effect was supposed to cycle through many faces, not between ZZZ and a sleeping face"; 2026-12-04: without the open-eyes faces. [motion.py:70-71; SKILL.md:106]

## Data, sessions, resources

- 2026-11-30: an idle session (quiet ≥30 min after its turn) does not make the start-up picker appear or win the default choice. [sessions.py:34-36]
- 2026-12-01: session list is a live preview, chosen over the read-only peek ("Sessions popup and peek mode are kind of awkward"). [dash_views.py:87; git log body]
- 2026-12-01: a question's own dialog is shown as the question, not also as a permission. [attention.py:134]
- 2026-12-01: subfolder renaming the project for a moment is ignored. [readers.py:98]
- 2026-12-01: "Offer a setting with no cap on resource limits for the dashboard. If the user wants to drain their whole machine they can."; "no cap on resource limits" also lifts the screensaver rate. [common.py:61; dash_motion.py:49; motion.py:1043]
- 2026-12-02: a command that logs `EXIT=1` and goes on is running. [dash_data.py:280]
- 2026-12-02: a resumed agent after a failed turn shows running. [attention.py:190]
- 2026-12-02: sessions as child windows (plan; NOT BUILT). [dash_session.py:51]
- 2026-12-03: "Why can't I see the activity in spyrig ?" → workflow runs shown. [demo/stage.py:883; git log]
- 2026-12-07: "can the built in recording feature help?" → recordings capture all input events. [record.py:10]

## Demo

- 2026-12-01: "I want the demo to be all encompassing" — SUPERSEDED 2026-12-02: "A highlight reel: most of the major features and screens, not each key in detail." [demo/film.py:11; demo-video-plan.md:84-86]
- 2026-12-01: "Love this interrupt!", "Make sure that's in the demo". [demo/stage.py:1078]
- 2026-12-02: narration: a key's name never runs into its description. [demo/av/narrate.mjs:4]
- 2026-12-12: film shows drill-in beside the tree and the tree as a window. [demo/film.py:43-45]

## Icons and themes

- 2026-12-01 (owner screenshot): 🖥 and 🗄 drew as ▯ in VS Code's terminal font → words instead. [SKILL.md:195]
- 2026-12-01: underline is reserved for a search match. [theme.py:14]
- 2026-12-13: "go ahead and fix the ascii glyphs too" (tree branches, scroll bars in ASCII). [theme.py:205; git f50ee3c]

## Conflicts resolved by date (summary)

- Click semantics: 2026-12-01 one click opens/chooses → 2026-12-13 click selects, double-click opens → 2026-12-14 tree row single click "Select; bring forward if open".
- Comet: 2026-11-30 focus indicator always → 2026-12-01 output default, focus optional.
- Dialogs: 2026-12-02 never docked → 2026-12-03 like all windows (click outside closes floating) → 2026-12-13 D2 floating dialogs ordinary windows.
- Session window: 2026-12-02 fills the frame → 2026-12-06 maximized, restorable, stays where put.
- Session ✕: 2026-12-06 none until several sessions → 2026-12-12 Q4 ✕ while a process stands in (closes the process only).
- Docked minimize: 2026-12-12 Q3 alone → 2026-12-12 later: group minimizes together.
- Drill-in: 2026-12-07 maximize → 2026-12-12 beside the tree (one, follows) → 2026-12-14 many, as tabs.
- Top edge: 2026-12-12 dock full width → same day "Keep maximize and add the full width top dock layout from the top-half layout."
- Wrap key: 2026-12-04 Alt+Z → same day `u`.
- Demo: 2026-12-01 all encompassing → 2026-12-02 highlight reel.
