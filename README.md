# spyrig

A live terminal dashboard for Claude Code sessions. Run `spyrig` in a terminal next to Claude Code and it shows,
refreshing every few seconds, everything the session has running:

- **the main session and each subagent** as boxes: their latest steps, state (running, quiet, waiting, done,
  failed), model and effort, an estimated cost at API list prices, recent errors, and a context gauge that reads
  like Claude Code's own "N% until auto-compact", with a "compacts in ~N replies" estimate;
- **background commands and monitors** that Claude started, with their last output lines (Playwright logs get a
  progress bar), live CPU and memory, and whether they are still alive;
- **workflow runs** (Claude Code's Workflow tool) as boxes: the run's name and summary, its phases with how many of their
  agents are done (`Verify 2/3`), agents done of started as a bar, how many are running, tokens, and once it ends its
  result; running, done, failed or stopped (`⊘`). Each of its agents is a box under it (label, phase, model, its last
  steps, its own background commands), and ends like a subagent that reported;
- **attention signals**: an unanswered question or a permission prompt pulses (or blinks) and rings the bell once; "your turn"
  and "subagent report unread" marks show what is waiting on you;
- **a windowed screen**: one frame (title bar, menu bar with every command, workspace, window list, keys, status bar); the
  session fills it as one window with its own title line, split into panes (the boxes, with the process tree, a window of its own, docked as a sidebar at their left when you ask for it;
  a process window has its own listing and details) that share their lines; you resize them by those lines, move, dock or undock them by their names, collapse,
  maximize or close them, with the mouse or Ctrl+arrows and `W`; dialogs dock like any window; your layout is saved, and you can keep others under names (`L`);
- a header with session totals and machine indicators (CPU, load, memory, disk, and the Windows C: drive under WSL), as
  numbers, percents or small bars (settings: System style);
- **motion** (the Motion setting: full / reduced / off): spinners on running boxes (the Spinner style setting: the
  icon set's default, arc, halves, quarters, orbit, bars or star; moon, clock or earth with the emoji icons), an inactive box's mark cycling
  through sleepy faces (droopy, yawn, asleep, snoozing, and round again), a comet tracing the border of each
  box producing output (or, with the Comet setting on focus, the active window) and lighting the text on it, gradient borders, a
  green or red sweep when a gate or agent finishes, shimmer on advancing progress bars, a
  pulse on waits, the spyrig name appearing along the title bar, playing, and coming back elsewhere (settings: Title
  name: often, sometimes, rarely or off), gradient gauges and a screensaver (Matrix-style katakana rain, a comet lapping the screen, shooting comets)
  when idle or on `Z`. It costs nothing when nothing moves, pauses while
  the terminal is unfocused, and Motion off keeps the plain refresh cadence.
- **messages** (the Messages setting): what a key did rises from just above the window list and fades (`rise`, the
  default; reverse video and no fade in the mono and terminal themes), or shows in a small box at the bottom right
  (`toast`), crosses the status line once (`marquee`), or sits ahead of the key hints (`keys`). A message never takes a
  click or moves a window; with Motion reduced or off it stands still.
- **recording**: `R` on any screen starts and stops a recording of the dashboard (`● REC` in the header meanwhile), saved as
  `~/.claude/agent-dashboard/recordings/<time>.cast.gz`; `--record FILE` records a whole run without the mark. It is a
  gzipped asciicast v2 file: `spyrig --play FILE` plays it back in the terminal (`--play` alone lists the saved ones; space
  pauses, ← → skip 5 s, + - change the speed, q quits), or gunzip it for asciinema, or agg and ffmpeg for a video. It holds
  whatever the dashboard showed and everything sent to it (keys, typed and pasted text, mouse clicks and drags), so look
  before sharing one. `python3 scripts/tests/cast_tools.py FILE` lists the mouse gestures in one and what each moved.
- **resource limits** (the Resource limits setting, or `--uncapped` for one run): capped by default (slow frames halve
  the frame rate, then reduce motion; refresh no faster than 1 s; a box keeps its last 300 lines, the `e` viewer
  20,000, info lists 40 tasks). Uncapped lifts all of them, adds 60 and 120 fps and a 0.25 / 0.5 s refresh, and can
  use as much CPU and memory as your machine has.

The grid of boxes, with the process tree as a sidebar beside it (`v` shows or hides it; it is a window: minimize it, pull it out by its label, dock it anywhere); zoom (Enter)
shows one process in a window of its own beside the tree, in the boxes' place (several side by side; closing the last one brings the boxes back), or maximized when the tree is off; click, double-click
and the wheel work too. Thirteen color themes
(`t`), three icon sets (emoji, symbols, plain ASCII), and a settings screen (`o`) that saves your choices.
It only reads local files (Claude Code's transcripts and task output under `~/.claude`), plus `gh` when you ask for
the GitHub Actions footer.

spyrig is open source under the [MIT License](LICENSE).

## Requirements

- Claude Code (terminal or VS Code extension).
- **Linux or WSL only.** spyrig reads `/proc` for processes, CPU and memory; macOS and Windows (outside WSL) are not
  supported.
- Claude Code's data where Claude Code keeps it: `~/.claude`, or `$CLAUDE_CONFIG_DIR` when you set it (transcripts,
  settings, and spyrig's own `agent-dashboard/` folder), and live sessions under `/tmp/claude-<uid>`, or
  `$CLAUDE_CODE_TMPDIR/claude-<uid>` when you set it (spyrig also looks under `$TMPDIR/claude-<uid>`). Below,
  `~/.claude` means `$CLAUDE_CONFIG_DIR` when it is set.
- Python 3.10 or newer as `python3` (or set `SPYRIG_PYTHON` to another interpreter).
- The Python package [`rich`](https://pypi.org/project/rich/) 13 or newer. spyrig checks for it and, if it is
  missing, prints how to install it. It never installs anything by itself. Any one of these works:
  - `sudo apt install python3-rich` on Debian/Ubuntu 24.04 or newer (older releases ship rich older than 13);
  - `python3 -m pip install --user 'rich>=13'` (some distros refuse this with "externally-managed-environment");
  - [uv](https://docs.astral.sh/uv/): put `export SPYRIG_UV=1` in your shell profile and spyrig runs through
    `uv run`, which keeps rich in uv's own cache. (pipx installs applications, not libraries, so it cannot supply rich.)

## Install

spyrig installs from a local copy of this repository. In Claude Code, with your copy at `~/spyrig`:

```
/plugin marketplace add ~/spyrig
/plugin install spyrig@spyrig
```

Give `marketplace add` the path to your copy if it is somewhere else. Start a new Claude Code session afterwards so
the plugin's hooks load.

Then put the `spyrig` command on your terminal's PATH. The plugin's `bin/` folder is only on the PATH of Claude's
own Bash tool, so do this once, either by asking Claude:

> run `spyrig --install-launcher`

or yourself, in a terminal:

```bash
bash "$(ls -d ~/.claude/plugins/cache/spyrig/spyrig/*/ | sort -V | tail -n 1)bin/spyrig" --install-launcher
```

This writes a small `~/.local/bin/spyrig` that looks up the installed plugin every time it runs, so plugin updates
need no reinstall. It will not replace an existing `spyrig` it did not write (pass `--force` to replace one), and
it tells you if `~/.local/bin` is not on your PATH. To use another folder: `spyrig --install-launcher DIR`.

**If you registered spyrig hooks by hand before** (a `spyrig_hook.py` command under `hooks` in
`~/.claude/settings.json`), remove those entries: the plugin registers the same hooks, and both copies would record
every event twice. A `spyrig` you wrote yourself in `~/.local/bin` is left alone by `--install-launcher`; remove it
first if you want the plugin's.

## Run

Open a second terminal (VS Code: Terminal, Split Terminal) in your project folder and run:

| Command | What it does |
| --- | --- |
| `spyrig` | the live session in this folder (with several live sessions, it opens on the session list) |
| `spyrig --list` | recent sessions, numbered |
| `spyrig 2` | open the second session in that list |
| `spyrig 1a2b3c4d` | open a session by the start of its id |
| `spyrig --help` | every option |

Useful options: `--view tree` (the process tree on), `--theme NAME`, `--icons emoji|symbols|ascii` (use `symbols` or `ascii` if emoji
misalign in your terminal), `--interval N` (refresh seconds, default 5), `--gh OWNER/REPO` (a footer of recent
GitHub Actions runs, needs `gh`), `--no-bell`, `--no-mouse` (no mouse for this run), `--record FILE` (record the run), `--play [FILE]` (play a recording back), `--uncapped` (no resource
limits for this run), `--fresh` (ignore saved
settings), and
`--once --no-color --width 160 --height 40` for a one-off text snapshot.

For screen readers and scripts: `--plain` (the state as linear text, re-printed every refresh), `--announce`
(one line per change: questions, permission prompts, finished, failed, errors) and `--json` (one JSON snapshot
per refresh, or one with `--once`); the schema is in `skills/dashboard/SKILL.md`.

Keys (press `?` inside for the full list: each key row there is an item with a cursor, ↑↓ move row to row, Tab
goes group to group and past the last on to the next window, ← → Space fold a group, `-`/`=` all, `/` searches; Esc, `q` or `?` close it, other keys do nothing):

| Key | Action |
| --- | --- |
| F10 or Alt+letter | the menus (File, View, Process, Tools, Window, Help): every command, with its key; arrows move, Enter or the underlined letter chooses, Esc closes |
| arrows or `h j k l` | select a box or row |
| Tab / Shift+Tab | the next window or pane, round every window in view as the screen shows it, also after boxes were dragged: the session's window first (the process tree when it is on, then the boxes left to right, top to bottom, page by page; with processes beside the tree: the tree, each one's listing and details), then each other window shown, in the window list's order (a process window's listing and details, info's tasks and details, each a stop; help, settings and info go group to group first and the lists row to row, handing on at their end), then round again (Shift+Tab is the reverse); minimized and closed windows are skipped |
| Enter | zoom: the selected process in a window of its own, one per process, several at once. With the process tree on screen it shows beside the tree, in the boxes' place, the keys on its listing: next to the ones open there, none of which closes (side by side; with no room for one more, it is a tab: its name, or in little room a count (+2), is on the shown one's title, and a click there shows it). A double-click on a tree row opens its process too, a click only goes to an open one (it comes forward with the keys; on any other row a click just selects), and ↑↓ there bring it forward without them. Esc gives the keys to the tree and closes nothing, closing the last one brings the boxes back, `z` maximizes it over the frame and Esc puts it back beside the tree; they come back as they were with their session, at the next start too (a process no longer listed is skipped), the `✕` on the session window's title line closes it. With the tree off, minimized or too narrow, maximized (one per process, several at once; Enter on a box that has one brings it forward; one docked into another window is maximized alone, and Esc or `z` docks it back where it was); Esc or `z` goes back, its `❐` makes it a normal window you move and dock like any other. In a process window: open the line, its details come out as a window of their own that names the process and the line and follows the listing's cursor (`z` maximizes it, Esc goes back to the listing, `q` or `✕` closes it alone and Enter opens it there again, `W` `z` or `W` `r` docks it back). In the process tree: zoom the selected row's process (`z` too) |
| `v` | show or hide the process tree: a window, docked at the left of the session's window as a sidebar by default (it hides by itself in a window narrower than 47 columns, the setting stays on); with the tree having the keys ↑↓ move, ← → fold and unfold a node's children, `-` / `=` all, a click on `▾`/`▸` toggles; drag its line to resize it. Like any window it minimizes (docked, together with its group), closes, comes out by its label or `W` `u` into a window of its own with `-` `□` `✕`, and docks back onto a window's side (the session window's top: full width above the boxes). `v`, `f`, `/` and the moves act on the session's window only: with another window in front (a box pulled out, a process window, a dialog of its own) they do nothing; `v` does nothing from a process beside the tree either (View > Process tree does it there), and in a maximized process window it opens the tree with every maximized process window beside it |
| `n` / `p` | next / previous page |
| `f` | hide finished processes |
| `i` | info panel: background tasks, workflow runs and monitors (plus the optional sections below; a run's details are its phases, agents and whole result); ↑↓ or a click selects a task and shows its details and the end of its output below; Enter or a double click zooms it (a task with no box left: scroll its output there); `y` copies its command (the details focused: the output shown), `Y` its output path; Tab goes section to section (past the last, on to the next window), ← → Space fold the sections; the task list and the details are panes of info's window: each pulls out by its name, the details' `✕` closes them alone, closing the list closes info; `-`/`=` all; `/` searches the tasks, their commands and output too; with the details focused, `/` finds in them (Enter or `]` next, `[` previous, `match 2 of 7`) |
| `s` | list sessions over a live preview (↑↓ show each session behind the list, every key working; Enter or 1–9 keeps it, Esc goes back; `/` searches them, `d` shows / hides dead ones; `•` marks where you were); `]` / `[` switch session, `` ` `` jumps back |
| `o` or `,` | settings, in sections (theme, process tree, sort, icons, gauges, refresh, attention signals, bell, and more); `/` searches them; Tab goes section to section, Space folds a section, `-`/`=` all (help, info and the process tree fold the same way) |
| Ctrl+arrows | the pane with the keys: ← → dock it at that side (no room beside the others, in a narrow window: at that edge of the frame, in a window of its own), ↑ maximize or expand, ↓ restore or collapse; in a window of one pane (a dialog, a pane undocked) the window: ← → dock it at that edge, or at that side of the window it is docked into |
| `W` | window mode: its commands show in the keys row (`a` layouts, `t` tile, `v` columns, `o` rows, `c` cascade (docked windows as one), `C` cascade all (taken apart first, each on its own), `s` stack, `e` unstack, `m` minimize, `x` maximize or restore, `w` close, `M` minimize all, `z` undo, `r` reset), each acting on the window with the keys, the session's window alone too (Window > Arrange panes tiles the panes), `d` docks the window with the keys into the one that had them before, `u` undocks the pane or window with the keys; Tab goes to the next pane or window; the arrows move the window with the keys 2 columns or a row a press (docked or maximized, it comes off first; a box: the session's window), window mode staying on, each press its own undo (a floating dialog's too); Ctrl+arrows dock it and Shift+arrows resize it; `w` on windows docked together closes the member with the keys, never the session's window (on it, the box with the keys, the last one too); one `z` takes back the last change of the windows or the panes; Esc, `W` or `q` leave |
| `L` | saved layouts: every window's place, size and state under a name, one list for every session. Enter (or 1–9, or a double-click) uses one, `s` saves the windows as they are, `c` copies, `r` renames, `d` deletes (`d` again: sure), `/` searches. `Default` is built in: the layout `W` `r` gives. A window that is not there any more is skipped, an open one the layout does not name stays as it is, and `W` `z` takes a switch back. Also in Window > Saved layouts and Window > Save the layout as |
| `K` | keysets, also Tools > Keysets…: `Default` (the keys in this table), `Vim` (`g` `G`, `Ctrl+D` `Ctrl+U` half a page, `Ctrl+F` `Ctrl+B` a page, `n` `N` the next and previous match, `:` the menus, `b` the token gauge; in window mode `H` `L` dock left and right, `K` maximizes, `J` restores or collapses), `Arrows` (every command has a key without Ctrl or Alt: `\` the menus, `<` `>` `^` `_` for Ctrl+← → ↑ ↓) and your own. Enter (or 1–9, or a double-click) uses one from the next key on, in every session; the keys row, help and the menus show its keys, and it is kept for the next start |
| `t` | next theme |
| `g` | move the token gauge (top, bottom, off) |
| `}` / `{` | refresh faster / slower |
| space | pause; `r` refreshes now |
| `A` | about spyrig (also Help > About spyrig): a boot log with this run's figures, then the big logo with the version, license, repo and figures; animated with Motion full, still otherwise; any key returns |
| `q` | quit; with an open screen active (help, settings, info, a list, the viewer) it closes that screen, in a process window that window |
| `u` | wrap or unwrap long lines in the details (a process window's; the Wrap details setting, saved) and in the `e` viewer; unwrapped, ← → (with the focus on them) scroll them sideways, as do a sideways wheel, Shift+wheel and a scroll bar along the bottom |
| Esc | one step back: clear a search, leave a focused pane (a process window's or info's details, the process tree: the keys go back to the boxes, or to a process beside it), close the screen (a docked dialog stays and gives the keys back); a process window zoom opened closes, one maximized from a window goes back to its place (docked there again, if it was), a docked one gives the keys back; one beside the process tree gives the keys to the tree and stays; a pane undocked into a window of its own gives the keys back to the window behind |
| Home or `<` / `G` or End | first / last process |
| `e` | show the selected box's whole transcript or log here, in a viewer that follows new lines (`w` or `u` wraps, ← → then scroll sideways; `/` finds text: Enter or `]` next, `[` previous; `E` inside opens it in VS Code with `code -g`) |
| `H` | history: this session's events, newest first; ↑↓ or a click selects one, Enter or a double-click opens its process's window (or says that the process is no longer listed), PgUp/PgDn a page, Home the newest, End the oldest, `/` searches them, Esc or `H` closes |
| `/` on a screen | search it: the session list, the overview `m`, history `H`, the waiting list `w`, the saved layouts `L`, settings, help, info and a process window's lines keep the rows with every word and mark the matched letters; `e`'s viewer, a process window's details and info's details find and light the text (a line holding every word; `match 3 of 17`). Enter keeps it, Esc clears, Esc again closes |
| `y` | copy the main session's resume command (`claude --resume <id>`), or the selected box's transcript or log path (through the terminal, OSC 52; under WSL also `clip.exe`) |

Mouse (on by default; the Mouse setting turns it off, `--no-mouse` for one run): a click on a window without the keys (its scroll bar too) brings it to the front, nothing else (its title line's buttons, a drag of its title or border still act); in the window with the keys,
click selects a box, a line in a box (lit), a row of the process tree (an open process comes forward with the keys; a double-click opens one that is not), a session, settings row or waiting item
(a settings value's `‹`/`›` step it with one click); double-click does what Enter does: zoom (a line in a box: its process window, the cursor on that line, beside the tree when the tree is on screen), open a process window's line (its details come out), switch, jump, change;
a click on a menu opens it (a press can also drag to an item and let go). Every window
has `-` `□` `✕` on its title line: minimize, maximize, close; `□` turns to `❐` while the window is maximized and restores it (in ASCII `+` and `=`; the session's window has no `✕` of its own: `q` quits; while its one box is on its title line, the `✕` there closes that box; windows docked together share one set in the group's corner: its `-` minimizes them all, and its `✕` closes the member with the keys (a process beside the tree, the tree, a docked dialog), never the session's window; the title bar's `-` `+` `✕` minimize all, restore all and quit).
Panes have no `-` or `□`: neighbors share one line, and a pane's name sits on its top line, a box's with a `✕` at its right that closes it (as `W` `w` does; the last box too: the session's window then says so), while every docked window (info's details too, and each of several process windows side by side) has its own `-` `□` `✕` there, for it alone: `-` collapses it to its name or a strip (`+`, or a click on the strip, shows it again), `□` maximizes it in the group (`❐` restores it); where its name needs the room `-` goes first, then `□`, and the one in the group's corner has the group's beside its name; a process window's details have a `-` and a `✕` of their own wherever they are, docked or not: only they collapse to their name or a strip (`+` shows them again, or a click on the strip or in the window list) or close (`W` `m` and `W` `w` too while they have the keys; `q` closes the process); double-click the name to maximize or restore the pane (a box's too; alone in its window, the window), Ctrl+↓ collapses it,
View > Panes closes it (a process box is only hidden, never its process; a process window's listing or details pull out by their name while the other shows, and closing the listing closes the process window; a process window's title moves it, as any window's, and docked into another window its name there pulls it out). Buttons and key hints act when you let go: drag off one, or press Esc, and nothing happens. Drag the line between two panes to resize both (where lines meet, of panes and of windows alike, both ways; a double-click makes them equal);
drag a pane's name onto another pane's edge to move it there, onto another window's edge or the frame's edge to dock it there, or anywhere else to undock it as a window of its own (a frosted preview shows where); the line two docked windows share resizes both, and the lower one's name on it moves that window;
drag a window's title to move it, onto another window's title to stack the two (the title line then names every window in the stack, or counts them, `+2`, when there is no room: a click on a name shows that window, a drag takes it out of the stack, a drag of the rest of the line moves them all), onto an edge or another window's edge to dock it (windows docked together share one border and one title line; the top edge opens the layouts bar: halves side by side or top over bottom, thirds, quarters; past the bar's ends it maximizes; a title on the top rows drags sideways there, and the top edge counts once the pointer has left them);
drag a row off the process tree to open its process's window where you let go, with the same previews and layouts bar (the window of a process already open moves there; let go on the tree, nothing changes);
drag a scroll bar's thumb and the content follows (a press above or below it moves a page; an unwrapped pane's bar runs along its bottom);
Esc takes a drag back, and any other key does so before it acts. A terminal that loses a release (VS Code's, let go over another panel) is handed back and taken again at once, as quitting and starting the app does (which cures VS Code's; a later press that still comes alone tries again, up to three times); if it still sends presses alone, each one is a whole click until it reports releases again; meanwhile a press on what a drag moves (a title, a border, the line between panes, a pane's name, a scroll bar's thumb) picks it up, it follows the pointer, and the next click drops it (Esc puts it back). Settings, help, info, the lists and the viewer are dialogs: they open floating and centered, and move; dragged to an edge or onto another window's edge, by `W` `d`, or by Ctrl+← →, one docks there like any window. They are windows like any other: a click outside a floating one brings the window clicked in front with the keys, where it may cover the dialog (its key or the window list brings it back), and a key it does not use does nothing; Esc, `✕`, `q` or its own key close it
(so help can sit beside settings); a docked one stays until closed (`q`, its own key, `✕`, `W` `w`): Esc gives the keys back, and a key help does not use goes back and acts there. A dialog docked into the session's window or at an edge opens there again when you close and reopen it, and is saved with your layout and opens there again at the next start (the viewer on its file, while the file is there; not with `--fresh` or `--once`). A box pulled out and a process window are saved where they are too, and open there again while their process is listed. A pane undocked into a window of its own: Esc gives the keys back to the window behind, `q` closes it. The window list at the bottom lists every pane, then every other window: a click shows one and gives it the keys, a click on the one with the keys collapses or minimizes it, a double-click maximizes or restores it; a `+N` at its end counts the windows with no room there, and a click on it opens the Window menu on its list of every window. A box closed while in a window of its own opens there again, where it was; View > Panes has each pane's show, collapse, maximize, close and undock. A pane pulled out goes back where it came from with Put back in its window (Window menu, or View > Panes), the other windows staying where they are; with every box pulled out, Enter or a double-click on the session's empty window puts them all back, and one docked into it goes back too. The wheel
moves a selection one row in lists and scrolls text panes (over a box: its lines; over a process window's listing: its lines, the cursor staying where it is; a sideways wheel, or Shift+wheel, scrolls an unwrapped pane sideways); a key hint acts as its key when clicked. While the mouse is on, hold
**Shift** and drag to select text. A paste (VS Code's right-click pastes) is never taken as keys: it fills an open `/`
search and is ignored anywhere else. Motion is reported only while a button is held (a still or hovering mouse costs nothing), and reporting is turned off
on every exit, Ctrl+C, a crash and Ctrl+Z.

Settings are saved to `~/.claude/agent-dashboard/prefs.json` (`SPYRIG_PREFS` overrides the path), named layouts beside them in `prefs.layouts.json`, and your own keysets in `prefs.keysets.json` (a file that cannot be read is left as it is, and only the built-in keysets are listed).

Claude also gets a `dashboard` skill from the plugin (`/spyrig:dashboard`), so you can ask it to "show the
dashboard" and it will tell you what to run, or paste a text snapshot into the chat.

## What the plugin adds to Claude Code

- **Hooks** for Notification, Stop, SubagentStop and UserPromptSubmit. Each runs `scripts/spyrig_hook.py` (standard
  library only, never blocks, prints nothing, always exits 0), which appends one short line per event to
  `~/.claude/agent-dashboard/events/<session id>.jsonl`: the time, event name, session id, transcript path, the
  notification type and the first 200 characters of its message, and subagent ids. Never tool inputs or outputs. A
  file is trimmed once it passes 1 MB. These power the permission-prompt, your-turn and unread-report signals;
  without them the dashboard still works and shows only unanswered questions.
- **A skill**, `dashboard`, describing spyrig to Claude.
- **`bin/spyrig`**, on Claude's Bash tool PATH while the plugin is enabled.

## Optional integrations

Each of these is off unless its piece is present. Without it, nothing about it shows.

- **Plan usage windows and the exact context window (status line).** Claude Code passes the 5-hour and 7-day usage
  windows only to a status-line command, and a plugin cannot set the status line. To opt in (after
  `--install-launcher`), add this to `~/.claude/settings.json`. It replaces any status line you already have:

  ```json
  "statusLine": {"type": "command", "command": "~/.local/bin/spyrig --statusline", "refreshInterval": 60}
  ```

  The header then shows `5h 23% ↻2h14m · 7d 41% ↻3d`, and the main session's context gauge uses the exact window.
  It saves only those numbers under `~/.claude/agent-dashboard/`. The VS Code extension does not run status-line
  commands, so there the header has no usage windows.
- **Test-lock queue.** If you serialize test runs across agents with a `test-lock.sh light|heavy <command>` wrapper
  around `flock`, spyrig shows who holds the lock and who is waiting, in the header and in the info panel (the Test lock line
  setting hides the header's row). It appears only while the lock file exists: `$SPYRIG_TEST_LOCK`,
  default `/tmp/spyrig-tests.lock`. Holders are named by their `SPYRIG_AGENT` environment variable, else by their
  working folder.
- **Stories.** When a subagent's description names a story key such as `54-17` (BMAD-style), the info panel adds a
  stories section: agents per story, agent-hours (each agent's first to last transcript entry), and points
  (1 point per 10 agent-hours, rounded up to a Fibonacci number). With no such descriptions the section is hidden.
- **GitHub Actions footer.** `--gh OWNER/REPO` (repeatable) lists recent runs via `gh run list`.

Environment variables: `SPYRIG_PYTHON` (interpreter), `SPYRIG_UV=1` (run through uv), `SPYRIG_PREFS` (settings
file), `SPYRIG_EVENTS` (hook events folder), `SPYRIG_RATE` and `SPYRIG_CONTEXT` (status-line output), and
`SPYRIG_STATE` (a test hook: the file the app writes its window state to, for the window contract proof).

## Update

`/plugin marketplace update spyrig`, then `/plugin update spyrig@spyrig` (or turn on auto-update for this
marketplace under `/plugin`, Marketplaces). Restart Claude Code afterwards. The `~/.local/bin/spyrig` launcher
follows the update by itself.

## Uninstall

```
/plugin uninstall spyrig@spyrig
/plugin marketplace remove spyrig
```

Then, in a terminal: `rm ~/.local/bin/spyrig` (the launcher), `rm -rf ~/.claude/agent-dashboard` (saved settings
and hook events), and remove the `statusLine` entry from `~/.claude/settings.json` if you added it.

## Development

```bash
pip install 'rich>=13'
python3 -m unittest discover -s scripts/tests
claude plugin validate .
```

Layout: `.claude-plugin/` (marketplace and plugin manifests; this repository is both), `bin/spyrig` (launcher),
`hooks/hooks.json`, `scripts/` (`dashboard.py`, the dashboard's launcher; `spyrig/`, its modules and the status-line
script; `spyrig_hook.py`, the hook; `tests/`), `skills/dashboard/SKILL.md`. The version lives in
`.claude-plugin/plugin.json` only; bump it to ship an update.

## License

MIT. See [LICENSE](LICENSE).
