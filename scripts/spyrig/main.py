#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["rich>=13"]
# ///
"""Live terminal dashboard for a Claude Code session: its processes as boxes, with a process tree beside them.

usage: spyrig [SESSION] [--list]
  With no SESSION: the one live session; if several are live, it opens on the session list. [--log GLOB]... [--gh OWNER/REPO]... [--stale MIN|never]
                    [--theme NAME] [--icons emoji|symbols|ascii] [--view grid|tree] [--no-mouse] [--once] [--width N --height N] [--no-color]
                    [--plain | --announce | --json] [--record FILE] [--play [FILE]]

Boxes:
  main session   the orchestrator's last steps (from the session transcript)
  agents         each subagent's last steps, model and state (tasks/a*.output)
  shells         background commands (tasks/b*.output, or the .log the command writes), the
                 session's and each agent's, auto-backgrounded calls too; Playwright logs get a progress bar
  monitors       Monitor tool watches (the session's and each agent's): their events, until they end or expire
  workflows      Workflow tool runs (tasks/w*.output, the run's journal and agents under the session's
                 subagents/workflows/): name, summary, phases with agents done of started ("Verify 2/3"), each agent,
                 tokens, the result once it ended; running, done, failed or stopped. Its agents are boxes under it,
                 their own background commands and monitors under them
  test lock      optional: holders and waiters of a test-lock.sh flock wrapper (only when its lock file exists;
                 the Test lock line setting hides the row)
  deploys        latest GitHub Actions runs per --gh repo (gh run list, every 60 s)

Views: grid (boxes; quiet background commands nest as lines in their agent's box; finished
agents fold into one box; every row is full: later rows take the extra boxes, so 5 boxes in 3
columns are 2 then 3; ↑↓ go to the most overlapping box; pages when it overflows), and the process tree, a window docked as a sidebar at the left of the session's window by default (v; every process, parent → child; --view tree starts with it on;
it minimizes, closes, comes out into a window of its own by its label or W u, and docks back onto a window's side).
Zoom (Enter or z) opens a process in a window of its own, maximized: one per process, several at once; Esc or z goes
back, its ❐ makes it a normal window you move, dock and tile like any other, q closes it. In it, Enter (or a double-click)
on a line brings the line's details out as a window of their own, which follows the listing's cursor. With the process tree on
screen it shows beside the tree instead, in the boxes' place next to the ones open there, none of which closes (side
by side, and as tabs when there is no room; a double-click on a tree row opens its process too, a click only goes to an open one,
and ↑↓ there bring an open one forward; Esc gives the keys to the tree, closing the last one brings the boxes back, z
maximizes it and Esc puts it back beside the tree; they come back as they were with their session, at the next start too;
the ✕ on the session window's title line closes it, never the session); the tree closed, minimized or too narrow, it is maximized. The screen is one frame: a title bar (project · branch, the session's
title, - + ✕), the menu bar (File, View, Process, Tools, Window, Help: every command; F10, Alt+letter or a click), the
workspace, the window list (every pane with its state mark, then every other window; a click shows it, on the one
with the keys collapses or minimizes it, a double-click maximizes it), the keys row (the active pane's keys; a
click acts as the key) and the status bar. The session opens as one window filling the workspace (maximized; + or a
double-click on its title restores it to a window you move, size and dock like any other, + again maximizes it, W r
puts it back): its title line carries the session's title and - +, and its panes share their lines, each pane's name on its top line: the boxes, and the process tree docked at their left (a quarter
of the window, 24 cells at least, hidden when the window is under 47 wide; drag its line to resize it, a double-click on the line goes back to a quarter);
a process window holds the listing and the details (Panes, below). Themes: phosphor (default), amber, dos, neon, mono,
solarized, nord, dracula, gruvbox, catppuccin, paper (light terminals), contrast, terminal
(the terminal's own 16 colors).
Gauges (main session and agent boxes): ctx = the last reply's context as a share of the point where Claude Code
auto-compacts, as its "N% until auto-compact" reads (warn ≥ 70 %, fail > 90 %); window from the status line or
Claude Code's model table, auto-compact window from its settings (autoCompactWindow); out/in = tokens written/read
over the whole transcript, cache = cache-hit rate.
Keys: F10 menus · arrows/hjkl select · Enter zoom (in a process window: open the line) · Esc back · v process tree · Tab / Shift+Tab the next window or pane, round every window in view: the tree and the boxes as drawn (processes beside the tree: the tree, each one's listing and details), then each other window (a process window's listing and details, info's tasks and details, each a stop; the lists go row to row first) · n/p page · f active only ·
u wrap / unwrap the details (a process window's; saved as Wrap details) and the e viewer: unwrapped, ← → scroll them
sideways and a bar along the bottom shows where ·
t theme · o (or ,) settings · i info · Z screensaver · A about · R record · ? help · q quit (in a process window: close it). Groups fold (help's key groups, the
settings and info sections, a tree node's children): ← → (in the process tree, and on a folded heading), Space, or a click on
▾ / ▸; - / = fold and unfold all (help, settings, info, the process tree); Tab / Shift+Tab go group to group in help,
settings and info (one row while a / search shows its matches; past the last group, on to the next window), PgUp / PgDn a page. Help, settings and info search
with /, as every other screen does. { / } refresh slower / faster.
/ searches the session list (s), the overview (m), history (H), the waiting list (w) and a process window's lines: every word,
any case, N of M shown, the matched letters marked (underline and bold) as you type; / finds in the e viewer, a
full text (a process window's, the tree's) and info's details by the same rule (a line holding every word; each word lit; ⏎ or ] next, [ previous,
"match 3 of 17"; the viewer stops following until it is cleared). Enter keeps a search, Esc clears it, Esc again
closes the screen; q and ? are typed while typing, and ↑↓ still move.
Sessions: s lists them over a live preview (↑↓ show each behind the list, every key working; ⏎ keeps it, Esc goes back).
More views: m every live session on the machine, one row each (⏎ switches to it; • marks the one on screen) · H the
session's history (agents, commands, workflow runs, questions, permission prompts, compactions, errors; newest first: Home the newest,
End the oldest; ⏎ or a double-click on one opens its process) · / filter the boxes and the process tree's rows by text (↑↓ still move while typing; ⏎ or a click done, Esc clears).
Lists and text panes alike: PgUp / PgDn a page, a scroll bar and "12–42 of 101" when they overflow, End the newest
line where the newest is at the bottom. A Playwright progress bar shows an ETA ("ETA ~4m") from the rate and the last run of the same command.
Box borders (each on/off in settings): model·effort ("Opus·high"), ≈$ cost estimated at API list prices (the session
total in the header), ✗N errors (API errors and retries, tool errors) of the last 15 min, ⇆ same file (two live
agents edited one path), "compacts in ~N replies" by the gauge, and an idle box's prompt-cache countdown. A process
window lists the detail. i: background tasks, workflow runs and monitors, the selected one's details and output below (Enter zooms it, y copies its command or, the details focused, the output shown; Y its output path; / searches the tasks, their
commands and output too; the details focused, / finds in them: ⏎ or ] next, [ previous);
stories (agent-hours, points) and the test-lock queue when present.
Header: the plan usage windows (5h, 7d) when spyrig/statusline.py is the status line (SKILL.md), and system
indicators (cpu % busy and load, memory used/total, disk % of the home filesystem, the Windows C: drive under WSL2);
a background command's box shows the CPU % and memory of its processes and their descendants.
Settings (o): one screen for every option (theme, process tree, sort, dead sessions (show/hide; d in the session list), icons, token gauge, refresh, hide finished (at once,
after N min or never), attention signals, bell, context window, motion, frame rate, each animation, spinner style, screensaver,
messages, resource limits), in sections (Display, Boxes, Header, Attention, Motion, Performance, Mouse); ←→ change a value, the dashboard behind previews it;
/ searches the rows (label, section, description, value) as you type.
Motion (--motion full|reduced|off; spyrig/motion.py): full animates (spinners in the Spinner style setting: the icon
set's default, arc, halves, quarters, orbit, bars, star, or with the emoji icons moon, clock, earth; an inactive box's
mark cycling through sleepy faces; a comet round a box producing output, a sweep when a box finishes, shimmer on an advancing progress bar, a pulse on waits, the
spyrig name coming and going along the title bar (the Title name row: often, sometimes, rarely or off), a screensaver when idle or on Z) on its own tick (10/20/30/60/120 fps) that runs only while something moves and the terminal has focus; frames redraw from the
last refresh's data and never read files; gradients need COLORTERM=truecolor. reduced and off: nothing moves.
Messages (settings row): what a key did rises from just above the window list and fades (rise, the default; reverse
video, unfaded, in mono and terminal), or shows in a toast at the bottom right, crosses the status line (marquee), or
sits ahead of the key hints (keys); drawn only (clicks reach what is under it); still with Motion reduced or off.
Resource limits (--uncapped, settings row): capped (default) keeps a frame-time safety net (slow frames halve the frame
rate, then reduce motion for the run), a 1 s fastest refresh, a box's last 300 lines, the e viewer's last 20,000 and
40 info tasks; uncapped lifts all of them (0.25 / 0.5 s refresh too) and can use a lot of CPU and memory.
Icons (--icons, settings row): emoji (default; drawn for VS Code's terminal, xterm.js Unicode 11 widths, never with
U+FE0F), symbols (● ✓ ✗ ◆ …, the look before the setting) or ascii (plain ASCII marks and key hints, the tree's branches and the scroll bars too).
Attention: an unanswered question (AskUserQuestion) blinks and rings. With the spyrig_hook.py hooks
installed (SKILL.md), a permission prompt also blinks and rings once (`!`), the main box marks your turn
(`◇`, dim) and a subagent's report the main session has not acted on yet is marked `◈` (no bell); the
header counts the blinking waits ("waiting on you: N"). Events: ~/.claude/agent-dashboard/events/<session>.jsonl.
Text output (spyrig/export.py; no screen, no keys): --plain re-prints the state as linear text every refresh (for
screen readers), --announce prints one line per change, --json one JSON snapshot per refresh (schema in SKILL.md);
with --once, one.
Recording (spyrig/record.py): R on any screen starts and stops one (● REC and its time in the header meanwhile), saved as
~/.claude/agent-dashboard/recordings/<time>.cast.gz; --record FILE records the whole run with no mark in the header
(gzipped when FILE ends in .gz; an existing FILE is refused). It is an asciicast v2 file: every frame's text and colors as the
terminal got them, with its time, and everything the terminal sent: keys, text, the mouse. Gunzip it, then asciinema play it or make a video with agg.
Playing (spyrig/play.py): --play FILE plays one back (plain or gzipped) with a status row; --play alone lists the saved ones.
Space pause, ←→ skip 5 s, + - speed, Esc back, q quit; pauses over 2 s are shortened, the keys pressed show as captions.
Refreshes every 5 s (--interval); keys redraw at once. Reads local files only (plus `gh` when --gh is given);
writes only its saved settings (~/.claude/agent-dashboard/prefs.json), and beside them the saved layouts and the ETA history
(eta-history.json: each command's last run durations), never with --fresh or --once, and the recordings you ask for.
Panes: they always fill the session's window, with no gaps and none behind another, two neighbors sharing one line.
Drag the line between two to resize both (where lines meet, of panes or windows, both ways); a double-click on it makes
the two sides equal. A pane has no - or □ (they are the windows', docked ones too): its name sits on its top line, a box's with a ✕ at its
right that closes it (W w too; the last box as well: the session's window then says so). A window docked into a group
(info's details, each of several process windows side by side) has its own - □ ✕ there, for it alone, while its name has
room: - collapses it to its name or a strip (+ shows it again), □ maximizes it in the group, ❐ restores it. A process
window's details have a - and a ✕ of their own wherever they are, docked or not: only they collapse to their name or a
strip (+ shows them again, or a click on the strip or in the window list) or close (W m and W w too while they have the keys; q closes the process). Drag the name onto the edge of another pane to move it there, onto another window's edge or the frame's edge to
dock it there, or anywhere else to undock it as a window of its own (a process window's listing or details too, while the other shows: closing
the listing closes the process window, closing the details only them; a frosted preview shows where; Esc takes it back); a double-click on it maximizes or
restores the pane (a box's too; alone in its window, the window). Ctrl+↓ collapses a
pane to its name line or a strip, View > Panes closes it: a process's box is only hidden (its process goes
on; the window list, View > Panes, W then r, or a question or permission prompt on it bring it back; one
closed in a window of its own opens there again, where it was). Info's task list and details are panes of its window: closing the list closes info, closing the details
closes them alone. A process window's
title moves it, as any window's (docked into another window, its name there pulls it out); zoom on one docked into another window maximizes it alone, and Esc or z docks it back
where it was. In a small terminal the process tree docked as a sidebar gives way first (under 47 columns; a drill-in is maximized then). The title
bar's - and + minimize and restore all, its ✕ quits. Keys go to the active pane or dialog, and act on its window only:
v, f, / and the moves act only while the session's window (or the process tree) has the keys (v in a maximized
process window opens the tree with every maximized one beside it; from one beside the tree: View > Process tree). Settings, help, info, the lists and the viewer are dialogs: they open
floating, centered over the panes, and move and resize, windows like any other. A window's title dragged to the top
edge opens the layouts bar (halves side by side or top over bottom, thirds, quarters; W a too); past the bar's ends it
maximizes. A title on the top rows drags sideways there: the top edge counts once the pointer has left them. Dragged to
an edge or onto another window's edge, by W d, or by Ctrl+← →, a dialog docks there like any window (superseding the
earlier never docked). A click outside a floating one brings the window clicked in front with the keys, where it may
cover the dialog (its key or the window list brings it back), and a key it does not use does nothing: Esc, ✕, q or its
own key close it; so help and settings can sit side by side. A docked one stays until closed (q, its own key, ✕, W w):
Esc gives the keys back to the window that had them, and a key help does not use goes back and acts there. A first
click on a window without the keys, its scroll bar too, only brings it forward. A pane undocked into a window of its
own: Esc gives the keys back to the window behind, q closes it. Ctrl+arrows: ← → dock the pane with the keys at that side (no room beside the others, in
a narrow window: at that edge of the frame, in a window of its own), ↑ maximizes or expands it,
↓ restores or collapses it; in a window of one pane (a dialog, a pane undocked) they move the window: ← → dock it at
that edge, or at that side of the window it is docked into. W window mode: its commands in the keys row (layouts,
tile, columns, rows, cascade, cascade all, stack, unstack, minimize, maximize or restore, close, minimize all, undo,
reset; c cascades docked windows as one, C takes them apart first; r goes back to the default layout), acting on
the window with the keys, the session's alone too, or on the part a click chose (a box, the listing or details, info's details:
x, d, u, w, Shift+arrows and Ctrl+arrows act on it until Tab, Shift+Tab or a press on the window's title line), W x on a
window docked into a group maximizing or restoring it there, windows docked together being one (one - □ ✕ in the group's corner:
its - (W m) minimizes them all, a docked window's own - only it; its ✕ and W w close the member with the keys, never the session's window, which
has no ✕ of its own but while its one box is on its title line, the box's) (Window > Arrange panes tiles the panes; View > Panes collapses, maximizes, closes or undocks any pane;
Put back in its window, there and in the Window menu, returns a pane pulled out; with every box pulled out, Enter or a double-click on
the session's empty window puts them all back, and one docked into it goes back too),
d docks the window with the keys into the one that had them before, u undocks the pane or window with the keys (a process window's listing or details too, while the other shows), Tab the
next pane or window, the arrows move the window with the keys 2 columns or a row a press (docked or maximized, it comes
off first; a box: the session's window), each press its own undo (a floating dialog's too); Ctrl+arrows dock it and
Shift+arrows resize it; Esc, W or q leave. The line two docked windows share resizes both; the lower one's name on it moves that one. One undo (W z) takes back the last change of the windows or the panes. The layout is saved (the boxes, the process tree's width and where it is,
the split a process window opens with, wide and narrow apart), one for every session (never with --fresh or --once);
the window layouts saved before the panes are not used. A dialog
docked into the session's window or at an edge is saved too and opens there again at the next start (the viewer on its
file, while it is there; not with --once); a floating one never is. A box pulled out, a process window and its details pulled out are saved
where they are and open there again while their process is listed. A docked dialog closed opens again where it was;
a floating one opens centered. W r maximizes each process window.
Saved layouts (L, or Window > Saved layouts): every window's place, size and state under a name, one list for every
session, kept beside the settings (prefs.layouts.json; with --fresh this run's only). ⏎, 1-9 or a double-click uses one; s saves the
windows as they are (Window > Save the layout as), c copies, r renames, d deletes (d again: sure), / searches. Default
is built in: the layout W r gives. A window the layout has that is not there (its process ended) is skipped, one open
that it does not name stays as it is; W z takes a switch back.
Keysets (K, or Tools > Keysets): Default (the keys named here), Vim (g G, Ctrl+D Ctrl+U half a page, Ctrl+F Ctrl+B a page,
n N the next and previous match, : the menus, b the gauge; in window mode H L dock, K maximizes, J restores), Arrows (a key
without Ctrl or Alt for every command: \\ the menus, < > ^ _ for Ctrl+arrows) and your own (prefs.keysets.json, beside the
settings), one list for every session. ⏎, 1-9 or a double-click uses one from the next key on; every key shown is its own,
and it is kept for the next start.
Mouse (settings row, --no-mouse for one run; xterm SGR reporting: clicks, the wheel, and motion only while a button is
held, so a still or hovering mouse costs nothing): a click on a window without the keys brings it to the front, nothing
else; in the one with the keys a click selects a box, a line in it (lit: Enter zooms to it), a row of the process tree (an open process
comes forward with the keys, a double-click opens one that is not; dragged off the tree, its process's
window, a new one or the one open, goes where it is let go, as a window dragged by its title; on the tree again, nothing), a session or a settings row;
a window dropped on another's title is stacked with it, and the title line names every window in the stack (a count, +2, when there is no room):
a click on a name shows that window, a drag takes it out, a drag of the rest of the line moves them all; and a double-click does what Enter does
(on a line in a box: its process window, the cursor on that line, beside the tree when it is on screen; on a line in a process window: its details, out), a key hint acts as its
key, a window's - □ ✕ minimize, maximize (❐ restore while maximized) and close it (a process window's ❐ makes it a normal window); a button
and a key hint act when let go, and dragged off or with Esc they do nothing. The
wheel scrolls (a sideways wheel, or Shift+wheel, scrolls an unwrapped pane sideways). A scroll bar's thumb drags,
its content following; a press above or below it (left or right of a sideways bar's) pages; Esc puts the view back. While it is on, Shift+drag selects text. Reporting goes off on exit, Ctrl+C, a crash, Ctrl+Z and SIGTERM.
On the selected process (a box or a tree row, a process window's process): e shows its whole transcript or log here in a viewer that follows new lines
(w or u wraps, ← → scroll it sideways unwrapped, E opens it in VS Code with code -g), y copies the main session's resume command or the box's path (OSC 52; clip.exe too in WSL). Home or < first process, G or End last.
Paths: ~/.claude is $CLAUDE_CONFIG_DIR when set; live sessions are found under <temp>/claude-<uid>, <temp> being
$CLAUDE_CODE_TMPDIR when set, else /tmp and $TMPDIR. Test lock: $SPYRIG_TEST_LOCK, $SPYRIG_AGENT.
"""
from __future__ import annotations

import argparse, contextlib, glob, html, io, textwrap, json, math, os, re, shlex, subprocess, sys, threading, time
import base64, platform, shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from itertools import compress, repeat
from operator import is_, is_not
from pathlib import Path

try:
    from rich.console import Console, Group
    from rich.layout import Layout, LayoutRender
    from rich.padding import Padding
    from rich.panel import Panel
    from rich.segment import Segment
    from rich.table import Table
    from rich.style import Style
    from rich.color import Color
    from rich.text import Text
    from rich.cells import cell_len
    from rich import box
except ImportError:  # pragma: no cover
    sys.exit("dashboard.py needs the 'rich' package: pip install rich")

if not __package__:   # run as a file (python3 scripts/spyrig/main.py): scripts/, which holds spyrig/, on the path
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from spyrig import eta as spyrig_eta, overview as spyrig_overview, timeline as spyrig_timeline   # views: ETA history, session overview (m), history (H)
from spyrig import menu as menus   # the menu bar: drop-downs, their keys and mouse
from spyrig import motion as motion_fx   # motion and delight: spinners, gradients, pulse, comet, sweeps, shimmer, rain
from spyrig import panes   # the panes inside a session's window: splitters, docking, collapsing (no drawing)
from spyrig import record as spyrig_record   # R / --record: the screen to an asciicast file
from spyrig import windows   # the window rules: which panes sit where, drags, snaps, keys (no drawing)
from spyrig import workflows as wf   # Workflow runs: their journals, agents, end records and task ids (no drawing)
from spyrig.common import dash_dir, tilde
from spyrig.theme import THEMES, ICON_SETS
from spyrig.procs import live_session_ids
from spyrig.system import SysStats
from spyrig.prefs import MOTION, load_prefs, resolve_prefs, GAUGE_AT
from spyrig.sessions import sessions, busy_sessions, list_sessions
from spyrig.screen import hit_at, Screen, DrawnTrue
from spyrig.keyboard import Mouse, keys, next_wait
from spyrig.dash_session import SessionMixin
from spyrig.dash_data import DataMixin
from spyrig.dash_workflows import WorkflowsMixin
from spyrig.dash_attention import AttentionMixin
from spyrig.dash_waits import WaitsMixin
from spyrig.dash_desk import DeskMixin
from spyrig.dash_panes import PanesMixin
from spyrig.dash_drag import DragMixin
from spyrig.dash_compose import ComposeMixin
from spyrig.dash_mouse import MouseMixin
from spyrig.dash_motion import MotionMixin
from spyrig.dash_frame import FrameMixin
from spyrig.dash_gauges import GaugesMixin
from spyrig.dash_grid import GridMixin
from spyrig.dash_tree import TreeMixin
from spyrig.dash_sidebar import SidebarMixin
from spyrig.dash_info import InfoMixin
from spyrig.dash_process import ProcessMixin
from spyrig.dash_layouts import LayoutsMixin
from spyrig.dash_keysets import KeysetsMixin
from spyrig.dash_help import HelpMixin
from spyrig.dash_settings import SettingsMixin
from spyrig.dash_views import ViewsMixin
from spyrig.dash_search import SearchMixin
from spyrig.dash_viewer import ViewerMixin
from spyrig.dash_menus import MenusMixin
from spyrig.dash_keys import KeysMixin


class Dashboard(SessionMixin, DataMixin, WorkflowsMixin, AttentionMixin, WaitsMixin, DeskMixin, PanesMixin, DragMixin,
                ComposeMixin, MouseMixin, MotionMixin, FrameMixin, GaugesMixin, GridMixin, TreeMixin, SidebarMixin, InfoMixin,
                ProcessMixin, LayoutsMixin, KeysetsMixin, HelpMixin, SettingsMixin, ViewsMixin, SearchMixin, ViewerMixin, MenusMixin, KeysMixin):
    """One session's dashboard: its methods and class attributes are the mixins' (spyrig/dash_*.py)."""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("session", nargs="?", help="a --list number, a session id prefix or folder (default: this folder's latest session)")
    ap.add_argument("--session", dest="session_opt", help=argparse.SUPPRESS)
    ap.add_argument("--list", action="store_true", help="list recent sessions and exit")
    ap.add_argument("--log", action="append", default=[], help="extra log glob to show (repeatable)")
    ap.add_argument("--gh", action="append", default=[], help="OWNER/REPO whose Actions runs to show (repeatable)")
    ap.add_argument("--interval", type=float, default=None, help="seconds between refreshes (keys still act at once; default: last used, else 5)")
    ap.add_argument("--stale", type=lambda v: math.inf if v == "never" else float(v), default=None, metavar="MIN",
                    help="hide finished processes after this many minutes, or never (default: last saved, else 20; "
                         "this run only)")
    ap.add_argument("--context-window", type=int, default=None, metavar="N",
                    help="context window in tokens for the ctx gauge, also used as the auto-compact window (default: last "
                         "saved, else auto: the status line's window, else Claude Code's model table, with the "
                         "autoCompactWindow of Claude Code's settings; this run only)")
    ap.add_argument("--theme", choices=list(THEMES), default=None, help="default: last used, else phosphor")
    ap.add_argument("--view", choices=["grid", "tree"], default=None,
                    help="tree: start with the process tree on (a window, docked at the left as a sidebar), grid: off (default: last used, else grid)")
    ap.add_argument("--icons", choices=list(ICON_SETS), default=None,
                    help="state marks, badges and key hints: emoji (default), symbols (the look before this setting) "
                         "or ascii (default: last saved, else emoji; this run only)")
    ap.add_argument("--gauge", dest="gauge_at", choices=list(GAUGE_AT), default=None,
                    help="where a box's token gauge sits: top (border, right), bottom (border, left) or off; default: last used, else top")
    ap.add_argument("--fresh", action="store_true", help="ignore and do not update the saved settings for this run")
    ap.add_argument("--once", action="store_true", help="print one frame and exit")
    ap.add_argument("--no-bell", dest="bell", action="store_false", default=None,
                    help="no terminal bell when the session asks you a question (default: last saved, else on; this run only)")
    ap.add_argument("--motion", choices=list(MOTION), default=None,
                    help="how much moves: full (animations: spinners, comet, sweeps, shimmer, screensaver; a wait pulses "
                         "or blinks 5 s, then holds steady), reduced (nothing moves; waits steady) or off (no highlight, "
                         "the text marks only) (default: last saved, else full; this run only)")
    ap.add_argument("--no-mouse", dest="mouse", action="store_false", default=None,
                    help="no mouse: clicks select and zoom, the wheel scrolls, - □ and the close mark act on their window, "
                         "a dragged line resizes panes, a pane's name, a window's title or a tree row moves, docks or undocks it, "
                         "a dragged scroll bar scrolls (default: last saved, else on; this run only). While it is on, Shift+drag selects text")
    ap.add_argument("--uncapped", dest="limits", action="store_const", const="uncapped", default=None,
                    help="Resource limits uncapped: no frame-time safety net, frame rates to 120 fps, refresh down to "
                         "0.25 s, every line kept; can use a lot of CPU and memory (default: last saved, else capped; this run only)")
    ap.add_argument("--help-keys", action="store_true", help="print one frame of the key help and exit")
    ap.add_argument("--record", metavar="FILE",
                    help="record the whole run to FILE, a new asciicast v2 file (asciinema play FILE; gzipped when FILE ends "
                         "in .gz), with no REC mark in the header (for films); R records on demand instead")
    ap.add_argument("--play", metavar="FILE", nargs="?", const="",
                    help="play a recording back here (an asciicast v2 file, plain or gzipped); with no FILE, choose from the "
                         "saved ones. Space pause, left/right skip 5 s, + - speed, Esc back, q quit")
    ap.add_argument("--width", type=int)
    ap.add_argument("--height", type=int)
    ap.add_argument("--no-color", action="store_true")
    text_out = ap.add_mutually_exclusive_group()   # non-visual output (spyrig/export.py): no screen, no keys
    text_out.add_argument("--plain", action="store_true",
                          help="linear plain text, re-printed every refresh (for screen readers); with --once, once")
    text_out.add_argument("--announce", action="store_true",
                          help="print one line per change: states, questions, permission prompts, finished, failed, errors")
    text_out.add_argument("--json", action="store_true",
                          help="one JSON snapshot per refresh, one per line (with --once, one); schema in SKILL.md")
    a = ap.parse_args()
    if a.record and (a.once or a.help_keys or a.plain or a.announce or a.json or a.list):
        ap.error("--record needs the live screen (not --once, --help-keys, --list or a text output)")
    if a.play is not None and (a.once or a.help_keys or a.plain or a.announce or a.json or a.list or a.record
                               or a.session or a.session_opt):
        ap.error("--play only plays a recording (not with a session, --once, --help-keys, --list, --record or a text output)")
    if a.play is not None and not (sys.stdin.isatty() and sys.stdout.isatty()):
        ap.error("--play needs a live terminal")
    a.session = a.session or a.session_opt
    a.active_only = None
    resolve_prefs(a, {} if a.fresh else load_prefs())
    a.remember = not a.fresh
    if a.list:
        list_sessions(a.icons)
        return
    if a.play is not None:
        from spyrig import play as spyrig_play
        spyrig_play.main(a.play, dash_dir() / "recordings", Console(no_color=a.no_color, width=a.width, height=a.height),
                          Screen, keys, a.icons)
        return
    d = Dashboard(a)
    d.start_keyset()
    if a.once and d.system_level() != "off":
        # a snapshot's CPU % needs two samples: take the first now, so reading the transcripts is the gap between them
        # (sample_system then sleeps only when that was too short to count)
        d.sys = SysStats()
        d.sys.sample()
    if a.plain or a.announce or a.json:
        from spyrig import export as spyrig_export
        spyrig_export.main(d, "plain" if a.plain else "announce" if a.announce else "json", a.once)
        return
    if not a.session and not a.once:
        live = live_session_ids()
        if len(busy_sessions([s for s in sessions() if s.name in live], live)) > 1:
            d.open_picker()         # several sessions working or waiting on you: let the user choose (Esc keeps this one)
    console = Console(no_color=a.no_color, width=a.width, height=a.height)
    if a.help_keys:
        d.help, a.once = True, True
    if a.once:
        h = a.height or console.height
        console.print(DrawnTrue(d.render(console.width, h)), height=h)
        return
    a.animate = True   # the live screen animates (Motion permitting); --once and the text outputs never do
    a.truecolor = motion_fx.truecolor_env() and console.color_system == "truecolor"
    a.mouse_tty = sys.stdin.isatty()   # no keyboard to read: no mouse reporting either (nothing would read it)
    import signal
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))   # a kill: unwind, so the screen restores the terminal
    if a.record:
        try:
            d.start_record(Path(a.record).expanduser(), mark=False, size=(console.width, console.height))
        except OSError as e:
            sys.exit(f"spyrig: cannot record to {a.record}: {e.strerror or e}")
    try:
        run_screen(d, console)
    finally:
        if (path := d.stop_record()) is not None:
            print(f"spyrig: recorded to {tilde(str(path))}")


def run_screen(d: "Dashboard", console: Console) -> None:
    """main()'s live screen: draw, read keys, until q. A recording open on `d` (R, --record) gets every frame."""
    with Screen(console, mouse=d.mouse_on()) as screen, keys(screen) as read:
        screen.set_recorder(d.__dict__.get("recorder"))
        try:
            last = 0.0
            while True:
                due = not d.paused and time.time() - last >= d.interval
                if due or d.force:
                    last, d.force = time.time(), False
                t0 = time.perf_counter()
                if due:
                    screen.invalidate()   # each data refresh repaints every row (heals anything else written to it)
                screen.update(d.render(console.width, console.height, fresh=due or d.force))
                if not due:   # a redraw from the cached model (animation, blink): its time counts toward the budget
                    d.frame_took(time.perf_counter() - t0)
                k = read(next_wait(d, last, time.time()))
                while k is not None:   # drain bursts so a held key doesn't lag
                    if isinstance(k, Mouse):
                        if k.kind not in ("drag", "move") or d.__dict__.get("btn") is not None:
                            k.hit = hit_at(screen.lines, k.x, k.y)   # what is under it in the frame on screen
                        if k.kind in ("release", "drag", "move") and not d.mouse_hold(k):   # nothing to redraw
                            k = read(0.02)
                            continue
                    was_forced = d.force
                    if not d.press(k):
                        return
                    if d.__dict__.pop("_reset_terminal", False):
                        screen.reset_terminal()      # a release was lost: what a restart of the app does cures it
                        d.reset_done()
                    screen.set_mouse(d.mouse_on())   # the Mouse setting acts at once
                    screen.set_any_motion(d.wants_any_motion())   # every motion while the terminal has lost a release
                    screen.set_recorder(d.__dict__.get("recorder"))   # R started or stopped one
                    if k == "focus_in":
                        screen.invalidate()   # repaint everything once the terminal is back
                    fresh = d.force and not was_forced
                    if fresh:
                        last, d.force = time.time(), False
                    screen.update(d.render(console.width, console.height, fresh=fresh))
                    k = read(0.02)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    from spyrig.main import main   # run as a file: the package's copy, the one the launcher runs (split plan §2.4)
    main()
