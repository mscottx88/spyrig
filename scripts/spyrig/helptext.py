"""The help copies kept in code: HELP_KEYED (its keys marked for keyset.shown) and HELP, legend, SETTINGS and its sections, KEY_HINTS and keys_line, KEY_SCREENS (with the
navigation model) and HINT_KEYS. A change to keys, settings or flags updates every copy (AGENTS.md)."""
from __future__ import annotations

from spyrig import windows
from spyrig.keyset import ACTIVE, shown, unmarked
from spyrig.theme import THEMES, icon, icon_sp


HELP_KEYED = [
    ("Move", [("«*↑ ↓ ← →|↑ ↓ ← →  or  h j k l»", "select a box, or a row while the process tree has the keys"),
              ("Tab / Shift+Tab", "the next window or pane, round every window in view, as the screen shows it, "
                                  "starting with the session's window (with the process tree on, the tree, then each box, left to "
                                  "right, top to bottom, page by page; processes beside the tree: each one's listing, details; "
                                  "it follows the screen after boxes were dragged too), then each other window shown, "
                                  "in the window list's order (a process window's listing and details, info's tasks and "
                                  "details, each a stop; a dialog's own Tab, group to group or row to row, hands on "
                                  "at its end); Shift+Tab goes back the same way; minimized and closed windows are "
                                  "skipped; round again at the ends"),
              ("«*n p|n / p»", "next / previous page (the boxes; in the process tree, a page of rows)"),
              ("«*Home|Home  or  <»  /  «*End|G  or  End»", "first / last process («g» is the token gauge key: see Arrange)"),
              ("← →  /  «-» «=»", "the process tree, while it has the keys: ← folds the selected node (folded, or without children: goes to its parent), "
                              "→ unfolds it (open: goes down to its child); «-» folds every agent, "
                              "«=» unfolds all; a click on ▾ / ▸ toggles")]),
    ("Look", [("Enter  or  «z»", "zoom: the selected process in a window of its own, one per process, several at once: beside "
                               "the process tree, in the boxes' place, while the tree is on screen (keys on its listing; "
                               "next to the ones open there, none of which closes: side by side, and as tabs when there is "
                               "no room; a double-click on a tree row opens its process too, a click only goes to an open one; Esc "
                               "gives the keys to the tree; closing the last one brings the boxes back; «z» "
                               "maximizes it, Esc puts it back beside the tree; they come back with their session, at the "
                               "next start too), else maximized (one docked into another "
                               "window alone, Esc or «z» docks it back); Esc or «z» goes back, its ❐ makes it a normal window"),
              ("«i»", "info: background tasks, workflow runs, monitors, stories and the test-lock queue; ↑↓ select a task, its details "
                    "and output below; ⏎ zooms it, in its process window (no box: focuses the details: ↑↓ scroll, End newest, Esc "
                    "back); the task list and the details are panes of info's window (each pulls out by its name, "
                    "✕ on the details closes them alone, closing the list closes info); Tab group, "
                    "← → / «Space@info» fold a section, «-» / «=» all; «/» searches tasks and output (details: finds, «]@info:details» next); «y» copies the command "
                    "(details focused: the output shown), «Y» the output path"),
              ("↑ ↓ / PgUp PgDn", "in a process window: move the line cursor a line or a page; the line's full text shows in "
                                  "the details"),
              ("Enter", "in a process window (or a double-click on a line, or Process > Zoom): open the line, its details "
                        "out in a window of their own that names the process and the line and follows the line cursor; «z» "
                        "maximizes it, Esc goes back to the listing, «q» or ✕ closes it alone (Enter opens it there again), "
                        "«W» «z@windows:many» or «W» «r@windows:many» docks it back"),
              ("Tab", "in a process window: the listing, then the details (↑↓ PgUp PgDn scroll them, Esc back), then the next "
                     "window; the listing or the details pull out by their name into a window of their own while the other shows; "
                     "closing the listing closes the process window (docked, the name there is the process's: it pulls the whole "
                     "window out)"),
              ("Home / End", "in a process window: the oldest line / the newest (following new lines again); in the details "
                             "their top / bottom"),
              ("«u»", "wrap / unwrap the details (a process window's; the Wrap details setting, saved) and the «e» viewer; "
                        "unwrapped, ← → scroll them sideways (with the focus on them), as do a sideways wheel, Shift+wheel "
                        "and the bar along the bottom"),
              ("«/»", "in a process window: search the lines; in the details, find (lines holding every word, each word lit): "
                    "⏎ or «]@viewer» next, «[@viewer» previous; Esc clears"),
              ("Esc", "one step back: clear a search, leave a focused pane (a process window's or info's details; the "
                      "process tree: the keys go to the boxes, or a process beside it), then close the "
                      "screen (a docked dialog gives the keys back instead: see dialogs); a process window zoom opened "
                      "closes, one maximized from a window goes back to its place (docked there again, if it was), "
                      "a docked one gives the keys back, one beside the tree gives them to the tree and stays; a pane "
                      "undocked into its own window gives the keys back to the window behind")]),
    ("Sessions", [("«s»", "list recent sessions over a live preview: ↑↓ show each one behind the list (every key works on it); ⏎ or "
                         "1–9 keeps it, Esc goes back; «/» searches them; «d@sessions» shows / hides dead ones; • marks where you were"),
                  ("«]» / «[»", "next / previous session, no list"),
                  ("«`»", "back to the session you were just on")]),
    ("Arrange", [
                 ("«*o|o  or  ,»", "settings: every option on one screen, in sections (Display, Boxes, Header, Attention, Motion, Performance, Mouse); ↑↓ move, Tab group, ←→ change, «Space@settings» folds a section (→ unfolds it), «-» / «=» all, «/» search, saved automatically"),
                 ("«v»", "show / hide the process tree, a window: every process, docked at the left of the "
                       "session's window as a sidebar (a quarter; it gives way under 47 columns), with the keys. A "
                       "window like any other: minimized with its group, closed, pulled out "
                       "by its label or «W» «u@windows:many» into a window of its own (- □ ✕), docked back on any side. «v», «f», «/» and the "
                       "moves act only in the session's window or the tree («v» in a maximized process window: the tree, and every maximized one beside it; not from one beside it: "
                       "View > Process tree there)"),
                 ("«f»", "hide / show finished processes"),
                 ("«g»", "token gauge: top border right ⇄ bottom border left ⇄ off"),
                 ("«t»", "next theme: " + ", ".join(THEMES))]),
    ("Refresh", [("«}» / «{»", "refresh faster / slower: 1, 2, 5, 10, 30 s (also 0.25 and 0.5 s with Resource limits: uncapped)"),
                 ("«Space|space»", "pause / resume (keys still work while paused)"),
                 ("«r»", "refresh now")]),
    ("Views", [("«m»", "overview: every live session on the machine, one row each; ↑↓ move, ⏎ switch to it, 1–9 jump, «/» search, "
                     "Esc close; • marks the session on screen"),
               ("«H»", "history: this session's events, newest first (agents, commands, workflow runs, questions, permissions, compactions, errors); "
                     "↑↓ PgUp PgDn move, ⏎ (or a double-click) opens the agent or command in the row, Home the newest, End the oldest; «/» searches them"),
               ("«/»", "filter the boxes and tree rows by text (title, description, command); ↑↓ still move while you type; "
                     "⏎ or a click done, Esc clear")]),
    ("General", [("«?»  ·  «-» / «=»", "this help, on every screen: ↑↓ move row to row, PgUp PgDn a page, Tab group, past the last on to the next "
                                 "window (a row while searching), ← → «Space@help» fold a group, «-» / «=» all (settings, info, the process tree too), «/» search; "
                                 "Esc, «q» or «?» close it, other keys do nothing"),
                 ("«Z»", "screensaver now: Matrix rain and comets (Motion full); any key returns"),
                 ("«A»", "about spyrig: a boot log with this run's figures, then the big logo with the version, license, "
                       "repo and figures (animated with Motion full; also Help > About spyrig); any key returns"),
                 ("«R»", "record the screen, on every screen: «R» again stops; saved under agent-dashboard/recordings/ as a gzipped "
                       "asciicast file (● REC in the header meanwhile); spyrig --play plays it back"),
                 ("«q»", "quit from the session's window (the docked tree too); on an open screen (help too, docked or not) "
                       "it closes that screen, in a process window, the tree out on its own or a pane undocked into "
                       "its own window that window")]),
]
HELP_KEYED.insert(len(HELP_KEYED) - 1, ("Act", [   # on the selected process (a box or a sidebar row), and on a process window's process
    ("«e»", "show the box's whole transcript or log here, following new lines («w@viewer» or «u» wraps, ← → then scroll sideways; «/» finds; «E» inside opens it in VS Code)"),
    ("«y»", "copy: the main session's resume command, else the box's transcript or log path (OSC 52; clip.exe in WSL)")]))
HELP_KEYED.insert(len(HELP_KEYED) - 1, ("Panes", [
    ("«*F10»  or  Alt+letter", "the menus, every command in them: ← → menu to menu, ↑↓ item to item, ⏎ or the underlined letter "
                            "chooses, Esc closes; a key shown in a menu works without it"),
    ("Ctrl+arrows", "the pane with the keys: «Ctrl+←|←» «Ctrl+→|→» dock it at that side (no room there: at that edge of the frame, its own window), «Ctrl+↑|up» maximizes or expands it, «Ctrl+↓|down» restores or collapses "
                    "it; in a window of one pane (a dialog, a pane undocked) the window: «Ctrl+←|←» «Ctrl+→|→» dock it at that edge, or at "
                    "that side of the window it is docked into"),
    ("«W»", "window mode, its commands in the keys row: " + ", ".join(f"«{k}@windows:many» {name}" for k, name in windows.COMMANDS)
          + " («c@windows:many» cascades the windows, docked ones as one; «C@windows:many» takes them apart first, so each cascades on its own; «r@windows:many» goes "
            "back to the default layout, «z@windows:many» to the one before)"
          + ", each on the window with the keys (the session's alone too), or on the part a click chose (a box, "
            "the listing or details, info's details: «x@windows:many», «d@windows:many», «u@windows:many», «w@windows:many», Shift+arrows and «Ctrl+arrows@windows:many» act on it until Tab, Shift+Tab or a "
            "press on the window's title line); «x@windows:many» on a window docked into a group maximizes or restores it there; «d@windows:many» docks the window with the keys into the "
            "previous one, «u@windows:many» undocks the pane or window with the keys (a box, the listing or details, info's details too); Tab the next pane or window; the arrows move it "
            "2 columns or a row a press (docked or maximized, it comes off first; a box: the session's window), each "
            "press its own undo (a floating dialog's too), "
            "«Ctrl+arrows@windows:many» dock it, Shift+arrows resize it; Esc, «W@windows:many» or «q@windows:many» leave; windows docked together are one: «m@windows:many» "
            "minimizes them all, «w@windows:many» closes the member with the keys (the details, when they have them: «m@windows:many» and «w@windows:many» act on them alone; never the session's window; on it, the box with "
            "the keys, the last one too: the session's window then says so)"),
    ("«L»", "saved layouts: every window's place, size and state under a name, one list for every session: ⏎ (1–9, a "
          "double-click) uses one, «s@layouts» saves the windows as they are, «c@layouts» copies, «r@layouts» renames, «d@layouts» deletes («d@layouts» again: sure), «/» "
          "searches; Default is built in, the layout «W» «r@windows:many» gives. A window that is not there is skipped, one the layout does "
          "not name stays as it is; «W» «z@windows:many» takes a switch back; also in Window > Saved layouts and Save the layout as"),
    ("«K»", "keysets: Default, Vim, Arrows (a key without Ctrl or Alt for every command) and your own, one list for every "
            "session, the one in use marked; ⏎ (1–9, a double-click) uses one, from the next key on, and every key shown, "
            "here too, is its own; kept for the next start; «/» searches; also Tools > Keysets"),
    ("window list", "at the bottom: every pane, then after │ every other window (- collapsed or minimized, + maximized, ✕ "
                    "closed); a click shows it, on the one with the keys collapses or minimizes it, a double-click "
                    "maximizes or restores it; +N at its end counts those with no room: a click opens the Window menu on all "
                    "of them. A closed box only hides, the last one too: the list, View > Panes (also "
                    "collapse, maximize, close, undock), «W» then «r@windows:many», or a question on it bring it back (one closed in a window of its own: there, where it was). "
                    "A pane pulled out goes back with Put back in its window (Window menu, View > Panes); with every box "
                    "pulled out, Enter or a double-click on the session's empty window puts them all back, and one docked "
                    "into it goes back too"),
    # (superseding the earlier never docked); "only a
    # docked one is saved in the layout"
    ("dialogs", "settings, help, info, the lists, the viewer open floating, centered, windows like any other: a "
                "click outside brings the window clicked in front with the keys (it may cover the dialog: its key or "
                "the window list brings it back) and a key it does not use does nothing; Esc, ✕, «q» or its key close "
                "it. Docked («W» «d@windows:many», Ctrl+arrows, a drag to an edge) it stays until «q», its key, ✕ or «W» «w@windows:many»; Esc and a key "
                "help does not use give the keys back; it is saved and opens there again, closed or at the next start")]))
HELP_KEYED.insert(len(HELP_KEYED) - 1, ("Mouse (the Mouse setting; --no-mouse for one run)", [
    ("click", "a window without the keys (its scroll bar too): to the front, nothing else; in the one with them, select: a line in a box, a row of the process tree (an open process comes forward with the keys; a double-click opens one that is not), a session, a box's name, a settings row, "
              "a waiting item, an info task, a history event; a name on a stack's title line (+2 when there is no room for them): shows that window; a menu: opens it; a settings value's ‹ or ›: step it; a group's heading or a tree "
              "node's ▾ / ▸: fold / unfold it; a key hint or a button (- □ ✕) acts when let go over it"),
    ("double-click", "what Enter does there: zoom (a box's line: the cursor on it), open a process window's line (its details), switch, jump to it, change the setting; a pane's name maximizes or restores it "
                     "(a box's too; alone in its window, the window); a window's title maximizes or restores it"),
    ("-  □  ✕", "on every window's title line: minimize, maximize, close; □ is ❐ while the window is maximized and "
                "restores it (ASCII + and =; the session's has no ✕ of its own (while its one box is on its title line, the "
                "✕ there closes that box), and its ❐ restores it from filling the "
                "workspace to a window of its own); docked windows share one in the group's corner (- minimizes them all, ✕ closes the "
                "member with the keys, never the session's window: «q» quits); a box "
                "has only ✕, at the right of its name, closing it; a docked window (info's details too, each of several process windows "
                "side by side) has its own - □ ✕ there, for it alone: - collapses it to its name or a strip (+, or a click on the strip, "
                "shows it again; Ctrl+↓ too), □ maximizes it in the group (❐ restores it); - gives way to its name, then □, in a narrow one, and the one in the "
                "corner has the group's; a process window's details have - and ✕ wherever they are, for them alone (+ "
                "shows them again; in a very narrow one, «W» «m@windows:many» and «W» «w@windows:many»); other panes have none (- and □: double-click the name, Ctrl+arrows, View "
                "> Panes); a process window's ❐ makes it a normal "
                "window (Esc, «z» or ✕ then); the title bar's: minimize all, restore all, quit"),
    ("drag", "a line between panes resizes both (where lines meet, of panes or windows, both ways; a double-click evens them; the process tree's line: a double-click goes back to a quarter of the window); a pane's or a docked window's name: onto "
             "a pane's edge moves it, onto a window's or the frame's edge docks it, elsewhere undocks it; a window's "
             "title (or a tree row) moves it, onto another window's title stacks the two (the line names every window in the stack; a name dragged off it takes that window out, the rest of the line moves them all), onto an edge docks it (a frost shows where; the top edge opens the layouts bar: halves side by side or top over bottom, thirds, quarters; past its ends: maximized; a title on the top rows drags sideways there, the top edge counting once it has left them), its border resizes it; the line two docked windows share resizes both (off the lower one's name); a scroll bar's "
             "thumb scrolls (above or below it: a page); Esc takes it back. After a release the terminal lost (let go "
             "over another panel), a press picks it up, it follows the pointer, and the next click drops it"),
    ("wheel", "moves a selection one row (settings, info's tasks, the lists, history, the process tree's rows); scrolls text (a box's lines, "
              "a process window's panes, where the cursor stays on its line, info's details, this help, the viewer); sideways, or with Shift: an unwrapped pane sideways"),
    ("Shift+drag", "select text while the mouse is on (the terminal's own selection)")]))
HELP_KEYED.insert(len(HELP_KEYED) - 1, ("Waiting on you", [("«w»", "list everything waiting on you, in every live session, with its age; ⏎ jumps to it; «/» searches it"),
                                ("«!»", "jump to the next thing waiting on you (cycles; switches session if needed)"),
                                ("«a»", "acknowledge: stop highlighting the current waits (and clear the finish alert)")]))
HELP = [(group, [(unmarked(k), unmarked(what)) for k, what in rows]) for group, rows in HELP_KEYED]   # as Default has it
# a row only where the keyset in use has a key for it: Default moves by whole pages
HALF_PAGE_ROW = ("«half_down» / «half_up»", "half a page down / up, on every screen")


def help_rows() -> list[tuple[str, list]]:
    """Help's groups with the keys of the keyset in use."""
    if ACTIVE.now.plain:
        return HELP
    if (got := _HELP_ROWS.get(ACTIVE.rev)) is None:
        _HELP_ROWS.clear()
        got = _HELP_ROWS[ACTIVE.rev] = [(group, [(shown(k), shown(what)) for k, what in rows]) for group, rows in HELP_KEYED]
        if ACTIVE.now.keys["half_down"] or ACTIVE.now.keys["half_up"]:
            got[0][1].insert(3, (shown(HALF_PAGE_ROW[0]), HALF_PAGE_ROW[1]))
    return got


_HELP_ROWS: dict = {}
def legend(icons: str = "symbols") -> list[tuple[str, str]]:
    """The help screen's legend in an icon set; a row whose glyph another row already shows is left out."""
    i = lambda m: icon(m, icons)
    sp = lambda m: icon_sp(m, icons)
    queued_apart = i("queued") != i("input")
    rows = [(f"{i('you')} you:", "a message you sent (in the main session's box)"),
            (i("active"), "active: output in the last 2 minutes"),
            (i("cmd_running"), "a background command running (a gate, a test run)"),
            (i("idle"), "inactive: still running, quiet for 2 minutes or more"),
            (i("asking"), "blinking: the session asked you a question; answer it in Claude Code"),
            (i("permission"), "blinking: a permission prompt waits for you in Claude Code (needs the hooks)"),
            (i("your_turn"), "main session, dim: your turn, Claude finished and waits for your input (hooks)"),
            (i("unread"), "a subagent's report the main session has not acted on yet (hooks)"),
            (f"{i('errors')}3", "on a box's border: API or tool errors in the last 15 minutes (its process window lists them)"),
            (i("same_file"), "on a box's border: two live agents edited the same file (its process window lists the paths)"),
            (f"{sp('model')}Opus·high {i('cost')}", "on a box's border: model and effort, estimated cost at API list prices"),
            (f"{sp('cache')}cache 3m", "an idle box's prompt cache time left (dims as it runs out), then cache cold"),
            (i("compaction_soon"), "by the gauge: auto-compaction is a few replies away at the recent growth"),
            (i("compacted"), "a step: the context was compacted here"),
            (i("input"), "waiting: the session for your input" + ("" if queued_apart else ", or a command queued on the test lock")),
            (i("queued"), "a command queued on the test lock"),
            (i("waiting"), "an agent waiting on its own background work"),
            (i("monitor"), "a monitor watching (Monitor tool): until its stream ends or it expires"),
            (i("dead"), "dead: gone without finishing (its session or process is no longer running)"),
            (i("done"), "reported / done"), (i("failed"), "failed"),
            (i("cancelled"), "a workflow run (or its agent) stopped before it ended"), (i("lock_held"), "holds the test lock")]
    out, seen = [], set()
    for g, what in rows:
        if g and g not in seen:
            seen.add(g)
            out.append((g, what))
    return out


# The settings screen (o): (setting, label, its one-key shortcut, what it does).
SETTINGS = [
    ("theme", "Theme", "", "colors of every box"),
    ("tree_sidebar", "Process tree", "", "every process, parent → child, in a sidebar window; «v» shows / hides it"),
    ("sort", "Sort", "", "started: where each process first appeared, so boxes stay put; activity: latest output first"),
    ("ended", "Dead sessions", "", "the session list and «]» «[»: show or hide dead sessions (Claude Code exited)"),
    ("icons", "Icons", "", "state marks, badges and key hints: emoji, symbols or plain ASCII"),
    ("gauge_at", "Token gauge", "", "where a box's token gauge sits: top border, bottom border, hidden"),
    ("interval", "Refresh every", "", "seconds between re-reads (keys redraw at once)"),
    # one row for two saved prefs (active_only, stale) 0 = at once (f's toggle); a number = minutes a finished process stays before it hides; inf = never
    ("hide", "Hide finished", "", "reported, done, stopped and dead processes hide at once, this long after they finish, or never"),
    ("attention", "Attention signals", "", "what blinks or is marked: all waits, questions only, or off"),
    ("bell", "Bell", "", "ring the terminal bell once per question or permission prompt waiting on you; switching it on rings once"),
    ("context_window", "Context window", "", "ctx gauge's window; auto: status line, else Claude Code's model table"),
    ("model_badge", "Model badge", "", "each box's model and effort on its border, e.g. Opus·high"),
    ("cost", "Cost estimate", "", "≈$ per box and the session total in the header, at API list prices"),
    ("errors", "Error counts", "", "API and tool errors of the last 15 minutes on each box (its process window lists them)"),
    ("same_file", "Same-file warning", "", "mark live agents that edited the same file (its process window lists the paths)"),
    ("runway", "Compaction ETA", "", "replies left before auto-compaction at the recent growth, by the ctx gauge"),
    ("cache_timer", "Cache countdown", "", "an idle box's prompt-cache time left, then cache cold"),
    ("usage_window", "Usage window", "", "plan usage windows (5h, 7d) in the header, from the status line script"),
    ("lock_line", "Test lock line", "", "the test lock's holders and waiters as a row at the top, when its lock file "
                                        "exists (info always lists them)"),
    ("system", "System indicators", "", "cpu, memory and disk in the header (C: drive: Windows' C: under WSL2); a command box's cpu and memory"),
    ("system_style", "System style", "", "the header's readings: numbers (memory used/total), percent, or bars (the ctx gauge's meter)"),
]
SETTING_FLAG = {"bell": "--no-bell", "stale": "--stale", "context_window": "--context-window", "icons": "--icons"}
SETTINGS += [
    ("finish_alerts", "Finish alerts", "", "bell and a header line when a command or agent finishes: all, failures only, off"),
    ("motion", "Motion", "", "full: animations, waits pulse then hold; reduced: steady; off: text only. "
                             "«a» stops the highlight on current waits"),
    ("fps", "Frame rate", "", "animation frames a second while something moves (data keeps its own refresh)"),
    ("anim_spinner", "Spinners", "", "a spinner on running boxes"),
    ("anim_snooze", "Snooze", "", "an inactive box's mark cycles through sleepy faces, droopy to snoozing, round again"),
    ("spinner_style", "Spinner style", "", "default (the icon set's), arc, halves, quarters, orbit, bars, star; "
                                           "moon, clock, earth with the emoji icons (else default)"),
    # one row for the comet's two saved prefs (anim_comet on/off, comet_on where)
    ("comet", "Comet", "", "a light round a border. focus: the selected box or active window, always; "
                           "output: each box while it produces output"),
    ("comet_speed", "Comet speed", "", "how fast the comet laps the border: slow, medium or fast (it still speeds up with output)"),
    ("anim_celebrate", "Celebrations", "", "a 1 s sweep round a box: green when a gate passes or an agent finishes, red on failure"),
    ("anim_shimmer", "Shimmer", "", "a light crosses a progress bar while it advances"),
    ("anim_pulse", "Pulse", "", "a wait breathes in color for its first 5 s instead of blinking (truecolor terminals)"),
    # one row for the title name's two saved prefs (anim_title on/off, title_every how often)
    ("title", "Title name", "", "the spyrig name appears along the title bar, plays, goes, and comes back elsewhere: "
                                "often (within 20 s), sometimes (within 1 min), rarely (within 2 min), or off"),
    ("anim_unfocused", "Animate unfocused", "", "keep animating while you type elsewhere (the Claude panel, an editor); off pauses until the terminal has focus"),
    ("screensaver", "Screensaver", "", "Matrix rain and comets after this long idle with nothing running, or «Z» now; any key ends it"),
    # (default: rise and fade)
    ("messages", "Messages", "", "what a key did: rise floats up and fades; toast, a box at the bottom right; "
                                 "marquee crosses the status line; keys, before the key hints"),
]
SETTING_FLAG["motion"] = "--motion"
SETTINGS.append(("gradient", "Gradient borders", "", "borders shade toward a theme accent (truecolor); rotating turns them while something else moves"))
SETTINGS.append(("mouse", "Mouse", "", "click selects, double-click zooms, the wheel scrolls; a dragged line resizes panes, a pane's name, a window's title or a tree row moves, docks or undocks it; Shift+drag selects text"))
SETTINGS.append(("mouse_focus", "Mouse needs focus", "", "on: the click that focuses the terminal only focuses it; the wheel "
                                                         "always scrolls, and a click just after it acts"))
SETTINGS.append(("limits", "Resource limits", "", "uncapped: no frame-time safety net, 0.25 s refresh, every line kept (boxes, viewer, "
                                                  "info); can use a lot of CPU and memory"))
SETTING_FLAG["limits"] = "--uncapped"
SETTINGS.append(("wrap_details", "Wrap details", "", "the details panes (a process window's) wrap long lines; off: whole lines, ←→ and a "
                                                   "bar along the bottom scroll them sideways. «u» toggles it"))
# The settings screen's sections, in screen order (→ sections + / search). SETTINGS
# is put in this order, so a row's index (the selection, a click's ("set", n)) walks the screen top to bottom; a row
# no section names lands in "Other" at the end.
SETTING_SECTIONS = [
    ("Display", ("theme", "tree_sidebar", "sort", "icons", "interval", "ended", "wrap_details")),
    ("Boxes", ("hide", "gauge_at", "context_window", "model_badge", "cost", "errors", "same_file",
               "runway", "cache_timer")),
    ("Header", ("usage_window", "lock_line", "system", "system_style")),
    ("Attention", ("attention", "bell", "finish_alerts")),
    ("Motion", ("motion", "anim_spinner", "spinner_style", "anim_snooze", "comet", "comet_speed", "gradient",
                "anim_celebrate", "anim_shimmer", "anim_pulse", "title", "anim_unfocused", "screensaver",
                "messages")),
    ("Performance", ("fps", "limits")),
    ("Mouse", ("mouse", "mouse_focus")),
]
SETTING_SECTION = {k: name for name, keys in SETTING_SECTIONS for k in keys}
SETTINGS.sort(key=lambda s: [k for _, keys in SETTING_SECTIONS for k in keys].index(s[0]) if s[0] in SETTING_SECTION else 10 ** 6)
SETTING_SECTION.update({s[0]: "Other" for s in SETTINGS if s[0] not in SETTING_SECTION})
SETTING_FLAG["mouse"] = "--no-mouse"
SETTINGS_KEYED = {key: what for key, _label, _short, what in SETTINGS}   # the descriptions with their keys marked, as the screen shows them
SETTINGS[:] = [(*row[:3], unmarked(row[3])) for row in SETTINGS]
SETTINGS_DESC_LINES = 2   # the settings panel keeps room for a description this many lines long (a test holds every row to it)
# The keys row: (icon meaning or "", key, what it does, shown only when the set has an icon for it). A key
# written as @meaning is itself read from the icon table (arrows, Enter). With the symbols this is the row as
# it was before the icons setting; the emoji add Tab's hint, which that row never had room for.
KEY_HINTS = [("", "?", "help", False), ("key_settings", "o", "settings", False), ("key_info", "i", "info", False),
             ("", "s", "sessions", False), ("", "[ ]", "switch", False), ("", "{/}", "refresh", False),
             ("", "space", "pause", False), ("", "@arrows", "select", False), ("key_cycle", "Tab", "cycle", True),
             ("key_zoom", "@enter", "zoom", False), ("", "v", "tree", False), ("", "n/p", "page", False),
             ("", "f", "active", False), ("key_gauge", "g", "gauge", False), ("key_theme", "t", "theme", False),
             ("key_quit", "q", "quit", False),
             ("", "m", "overview", False), ("", "H", "history", False), ("", "/", "filter", False)]
KEY_HINTS.append(("", "e/y", "show/copy", False))
KEY_HINTS.append(("", "R", "record", False))
KEY_HINTS.append(("", "W", "windows", False))
KEY_HINTS.append(("", "L", "layouts", False))
KEY_HINTS.append(("", "K", "keysets", False))


def keys_line(icons: str = "symbols") -> str:
    out = []
    for meaning, key, what, needs_icon in KEY_HINTS:
        g = icon(meaning, icons) if meaning else ""
        if needs_icon and not g:
            continue
        key = icon(key[1:], icons) if key.startswith("@") else key
        out.append(f"{g + ' ' if g else ''}{key} {what}")
    return " · ".join(out)


# The keys row per screen, most useful first: (icon meaning or "", key, what it does). The first and the last
# hint always show (help and the way out); the rest are added in order while they fit the row, so a narrow
# terminal drops the least useful ones instead of cutting the row off mid-word.
_NAV = [("", "s", "sessions"), ("key_info", "i", "info"), ("key_settings", "o", "settings")]
_TAIL = [("", "[ ]", "switch"), ("", "space", "pause"), ("", "{/}", "refresh"), ("key_gauge", "g", "gauge"),
         ("key_theme", "t", "theme"), ("key_quit", "q", "quit")]
# The navigation model, one set of rules for every screen (tests: test_navigation_model.py, test_group_nav.py). h j k l, n p, G and < reach the handlers as
# ← ↓ ↑ →, PgDn PgUp, End and Home (KeyDecoder), so every alias works wherever its key does.
# Every screen:
# - Keys go to the active window: the last one opened, clicked or
#   moved. F10 and Alt+letter open the menus, whose items do exactly what their keys do. A click on a window without
#   the keys brings it to the front with them and does nothing else; in the one with the keys a click selects and a
#   double-click (or Enter) opens.
# - q closes the active screen (Esc too) and quits only from the session's window (the boxes, the process tree docked
#   into it; out on its own the tree is a window q closes); the key that opened a
#   screen (s m w H i o e) closes it again; a key a floating screen does not use does nothing, help's too (window
#   contract D2; R records on every screen, W is window mode on every screen). In a process window q closes that window (plan-v2 §5.3; this
#   rule had q quit from zoom too until then, when zoom became a process window: redesign phase 2).
# - Ctrl+arrows and, in window mode, Shift+arrows are the windows' ("Arrows will conflict with trees
#   and other motion in Dash. With Ctrl+Arrow we could support window "controls"."); plain arrows are the content's,
#   but in window mode, where they move the window with the keys (window contract D7).
#   Esc first takes back a drag under way, then steps back as below; any other key takes it back too, then acts.
# - Esc steps back one level: it clears a kept / search first, then leaves a focused second pane (a process window's
#   details, info's details; the process tree gives the keys to the boxes, or to a process window beside it), then closes
#   the screen. A process window (redesign phase 2; "zoom: back to the view it came from" until then): one
#   zoom opened maximized closes, one maximized from a window goes back to its place, a floating one closes, a placed
#   one gives the keys back (the docked dialogs' rule). zoom on a docked process window maximizes it
#   alone; Esc puts it back docked. While the process tree is on screen a drill-in opens the process beside the tree, in
#   the boxes' place, next to the process windows there, none of which closes; so does a double-click on a tree row (a
#   click only goes to an open one). Esc on its listing gives the keys to the tree and closes nothing; the boxes are back (the tree
#   as wide as it was) when the last one closes; z maximizes it over the frame and Esc puts it back beside the tree.
#   With the tree closed, minimized or too narrow, zoom maximizes.
# - / searches; while you type, letters are text and the move keys still move (the grid / tree filter too); Enter keeps
#   it, Esc clears it. A click keeps it too and then acts, so a window drags while a filter is typed.
# - The view follows the cursor the same way everywhere (follow_view): it moves only as far as needed to show the
#   cursor with one line to spare, never recentering and never jumping a heading to the top; a cursor already in view leaves the view alone.
# - The wheel moves a selection one row where there is one (lists, history, settings, the tree, info's tasks) and scrolls text
#   WHEEL_LINES a notch where there is not (help, the viewer, a process window's panes, info's details, a
#   process box). A process window's listing scrolls as a box does: its cursor stays on its line, out of view too, until
#   a key or a click moves it (list_wheel).
# - A scroll bar's thumb drags the view, a list's selection kept in it, and its track pages.
# Plain lists (the session list s, the overview m, the waiting list w, history H, the tree's rows, a process window's lines,
# info's tasks):
# - ↑↓ one row, clamped at the ends; Tab / Shift+Tab one row (list_step), past the last (first) on to the next window
#   (tab_ring, plain_wraps); Home / End the ends; PgUp / PgDn a
#   page; Enter acts on the row (open, switch, jump, zoom); digits 1-9 pick a numbered row and act on it.
# Grouped lists: help (?), settings (o) and info (i) navigate and look alike, and the tree's folds follow the same
# keys:
# - ↑↓ (k/j) move item to item (help: each key row is one); an open heading is never a stop, a folded one is (it stands in for its rows;
#   a blank line between groups never is). The item under the cursor shows ▶ and is lit as one run; the view follows
#   it, and the wheel scrolls with the cursor kept in view. Help, in a room of a few lines, is the exception: there a
#   view the wheel or the scroll bar leaves may hold no stop at all, and ↑↓ may scroll a line instead of moving
#   (help_key), so that every line, the blank and heading between groups included, can be reached.
# - One stepper for all three (grouped_step, on top of list_step): PgUp / PgDn a page from wherever the cursor is (a
#   heading included), Home / End the first / last item.
# - Tab / Shift+Tab go to the next / previous group's heading, past the last (first) on to the next window (tab_ring,
#   the *_wraps); the view scrolls to it. While a / search shows
#   its matches (unfolded; no heading is a stop then) they move one item, wrapping, as on a plain list.
# - On a heading: ← folds, → unfolds (on an open heading: enters its first item), Space or Enter toggle. On an item:
#   Space folds its group and the cursor goes to the heading; ← does too in info. A click on a heading toggles it and
#   puts the cursor there.
# - - / = (or +) fold / unfold every group, all or nothing: a second - changes nothing. The tree's - folds every node under the main session. - puts an
#   item's cursor on its heading; = leaves the cursor where it was (on a folded heading: onto that group's first item).
# - A blank line above every heading but the first; headings drawn by group_head (▾ / ▸, name, "(N)" folded); the one
#   under the cursor lit as one run (lit). A / search (Search, the one every screen uses) shows its matches unfolded.
# - One handler (plain_list_key) and one look (list_body, clamp_listed) for the session list, the overview, the
#   waiting list and history: the search line on top, "no … matches" under the table, a scroll bar and range_note ("12–42 of 101")
#   in the footer when the rows overflow; Esc, q, Q and the opening key close each.
# Text panes (the viewer e, a process window's listing and details, info's details:
#   while the details show ↑↓ move a line cursor there, as in a process window's listing): ↑↓ a line, PgUp / PgDn
#   a page (scroll_delta: the rows in view less one), Home / End the top / bottom (positional: in history, a list
#   newest first, Home is the newest and End the oldest; elsewhere End is the newest line and follows new lines again); a scroll bar
#   and range_note when they overflow.
# - The / find of a text pane (find_key, find_matches, seek_match, light_found): a full text, the viewer and info's
#   details find alike: a line holding every word matches and each word in it is lit; "match 2 of 7" / "no match".
# Footers (footer / fit_keys): where the view is first (range_note: the rows in view, settings counts its settings;
# "following"), then the hints that fit, the Esc hint always last; "Esc close" closes an overlay, "Esc back" leaves a
# focused pane (info's details, a process window's details), "Esc clear" while a search is typed or kept; "↑↓ move" on lists,
# "↑↓ scroll" on text panes; "/ search" filters a list, "/ find" finds in a pane; the session on screen is marked •
# (ICONS "current"), ▶ is the cursor only.
# Exceptions, each an owner decision kept on purpose:
# - settings: ←→ (and Enter) on a row change its value, so a section folds from its heading (Tab) or with Space;
# - the main screen: Tab / Shift+Tab cycle the focus round (the process tree when it is on screen, then the boxes as
#   drawn; process windows beside the tree: the tree, each one's listing and details), then every other window in view
#   (tab_ring; a grouped list's own Tab hands on to it at the list's end), Space pauses, ← → in the grid move
#   between boxes; in the tree ← → fold and unfold, as on a heading;
# - a full text, the e viewer and info's details: Enter or ] go to the next match of a kept find, [ to the
#   previous (n is PgDn); elsewhere ] [ switch session.
KEY_SCREENS = {
    "grid": [("", "?", "help"), ("key_zoom", "@enter", "zoom"), ("key_cycle", "Tab", "next"), *_NAV,
             ("", "@arrows", "select"), ("", "v", "tree"), ("", "n/p", "page"), ("", "f", "active"), *_TAIL],
    "tree": [("", "?", "help"), ("key_zoom", "@enter", "zoom"), ("key_cycle", "Tab", "next"), *_NAV,
             ("", "@updown", "move"), ("", "@leftright", "fold"), ("", "-/=", "fold all"), ("", "v", "hide"),
             ("", "Esc", "boxes"), ("", "f", "active"), *_TAIL],
    # a process window (redesign phase 2: zoom opens one, maximized): its listing; q closes it
    "process": [("", "?", "help"), ("", "Esc", "back"), ("", "@updown", "move"), ("key_cycle", "Tab", "details"),
                ("", "/", "search"), ("", "@enter", "open"), ("key_zoom", "z", "zoom"), ("", "Home/End", "oldest/newest"), ("", "PgUp/PgDn", "page"),
                ("key_settings", "o", "settings"), ("", "space", "pause"), ("key_theme", "t", "theme"), ("", "q", "close")],
    # its details focused (Tab): they scroll, / finds in them, Esc goes back to the lines, Tab on to the next window
    "process:detail": [("", "?", "help"), ("", "@updown", "scroll"), ("", "/", "find"), ("", "PgUp/PgDn", "page"),
                       ("", "u", "wrap"), ("", "Home/End", "top/bottom"), ("key_cycle", "Tab", "next"), ("", "space", "pause"),
                       ("key_theme", "t", "theme"), ("", "Esc", "back")],
    "settings": [("", "?", "help"), ("", "@updown", "move"), ("key_cycle", "Tab", "group"), ("", "@leftright", "change"),
                 ("", "space", "fold"), ("", "-/=", "all"), ("", "/", "search"), ("", "Esc", "close")],
    "info": [("", "?", "help"), ("", "@updown", "move"), ("key_cycle", "Tab", "group"), ("", "@leftright", "fold"),
             ("", "-/=", "all"), ("", "/", "search"), ("key_zoom", "@enter", "zoom"), ("", "y/Y", "copy/path"),
             ("", "PgUp/PgDn", "page"), ("", "Esc", "close")],
    # the info details focused: their output scrolls and / finds in them; Esc back to the list, Tab on to the next window
    "info:details": [("", "?", "help"), ("", "@updown", "scroll"), ("", "/", "find"), ("", "PgUp/PgDn", "page"),
                     ("", "End", "newest"), ("", "y/Y", "copy/path"), ("key_cycle", "Tab", "next"), ("", "Esc", "back")],
    "sessions": [("", "?", "help"), ("", "@updown", "preview"), ("", "@enter", "keep"), ("", "1–9", "jump"),
                 ("", "/", "search"), ("", "d", "dead"), ("", "PgUp/PgDn", "page"), ("", "Esc", "back")],
    # the overview (m): every live session, one row each
    "overview": [("", "?", "help"), ("", "@updown", "move"), ("", "@enter", "switch"), ("", "1–9", "jump"),
                 ("", "/", "search"), ("", "PgUp/PgDn", "page"), ("", "Esc", "close")],
    # history (H): newest first, so Home is the newest event and End the oldest (Home / End are the top and bottom)
    "timeline": [("", "?", "help"), ("", "@updown", "move"), ("", "@enter", "open"), ("", "PgUp/PgDn", "page"), ("", "Home/End", "newest/oldest"),
                 ("", "/", "search"), ("", "Esc", "close")],
    # the saved layouts (L); while a name is typed, or a delete is asked, its footer says what the keys do
    "layouts": [("", "?", "help"), ("", "@updown", "move"), ("", "@enter", "use"), ("", "s", "save as"), ("", "c", "copy"),
                ("", "r", "rename"), ("", "d", "delete"), ("", "/", "search"), ("", "1–9", "use"), ("", "Esc", "close")],
    "help": [("", "@updown", "move"), ("key_cycle", "Tab", "group"), ("", "@leftright", "fold"), ("", "space", "fold"),
             ("", "-/=", "all"), ("", "/", "search"), ("", "PgUp/PgDn", "page"), ("", "Esc", "close")],
    # e's viewer: the file scrolls here; E opens it in VS Code
    "viewer": [("", "?", "help"), ("", "@updown", "scroll"), ("", "PgUp/PgDn", "page"), ("", "Home/End", "oldest/newest"),
               ("", "/", "find"), ("", "w", "wrap"), ("", "@leftright", "sideways"), ("", "E", "VS Code"), ("", "y", "copy"),
               ("", "Esc", "close")],
}
# window mode (W): the windows' commands, each a click too; Ctrl+arrows work outside it as well; d and u
# dock and undock the window or pane with the keys, the arrows move it (window contract D7), Ctrl+arrows dock it and
# Shift+arrows resize it (plan 4.9). Every
# command acts on the window with the keys whenever one is on screen ("windows:many"), the session's alone too (owner
# "a window is a window is a window"; plan 4.10's count rule, a c s only with two or more windows, is
# dropped), every one minimized too ("windows", the row without a c s e, is gone with it)
_WIN_TAIL = [("", "d", "dock"), ("", "u", "undock"), ("", "Tab", "next"), ("", "@arrows", "move"), ("", "Ctrl+arrows", "dock"),
             ("", "Shift+arrows", "resize"), ("", "Esc", "done")]
KEY_SCREENS["windows:many"] = [*[("", k, name) for k, name in windows.COMMANDS], *_WIN_TAIL]
KEY_SCREENS["waits"] = [("", "?", "help"), ("", "@updown", "move"), ("", "@enter", "jump"), ("", "!", "next"),
                        ("", "a", "acknowledge"), ("", "/", "search"), ("", "PgUp/PgDn", "page"), ("", "Esc", "close")]
KEY_SCREENS["keysets"] = [("", "?", "help"), ("", "@updown", "move"), ("", "@enter", "use"), ("", "1–9", "use"), ("", "/", "search"),
                          ("", "PgUp/PgDn", "page"), ("", "Esc", "close")]
KEY_SCREENS["grid:tree"] = [("", "v", "hide") if h[1] == "v" else h for h in KEY_SCREENS["grid"]]   # the boxes have the keys, the sidebar beside them
# a part window of its own (a box pulled out of the session's window): its box's keys, none of the session window's (owner
# "using 'v' on an unrelated window manipulates the tree view of another unrelated window."); q closes it
KEY_SCREENS["part"] = [("", "?", "help"), ("key_zoom", "@enter", "zoom"), ("key_cycle", "Tab", "next"), *_NAV,
                       ("", "e", "view"), ("", "space", "pause"), ("key_theme", "t", "theme"), ("", "q", "close")]


def _beside(rows: list, esc: str | None) -> list:
    """A process window's row while it is beside the tree, in the boxes' place:
    Tab goes round the tree, the listing and the details ("next"), Esc (on the listing) gives the keys to the tree. v is the
    tree's own key there, not the process window's (window contract C12, G5)."""
    return [("key_cycle", "Tab", "next") if h[1] == "Tab" else ("", "Esc", esc) if esc and h[1] == "Esc" else h
            for h in rows]


# the listing beside the tree (its Esc: the tree); its details (their Esc: back to the listing, as ever)
KEY_SCREENS["process:tree"] = _beside(KEY_SCREENS["process"], "tree")
KEY_SCREENS["process:tree:detail"] = _beside(KEY_SCREENS["process:detail"], None)
for _screen in ("grid", "grid:tree", "tree", "process", "process:tree", "process:tree:detail"):   # window mode: after
    KEY_SCREENS[_screen].insert(len(KEY_SCREENS[_screen]) - 1, ("", "W", "windows"))           # the waiting-on-you keys
for _screen in ("grid", "grid:tree", "tree"):   # the waiting-on-you keys: the last hint before quit (shown when there is room)
    KEY_SCREENS[_screen].insert(len(KEY_SCREENS[_screen]) - 1, ("", "w/!", "waiting"))
# the tree with the keys while process windows are beside it: Esc gives the keys to the one that had them last, not the boxes
KEY_SCREENS["tree:process"] = [("", "Esc", "process") if h[1] == "Esc" else h for h in KEY_SCREENS["tree"]]


# What a click on a key hint presses: the keys a hint's key label names, in order (a label of two keys, "n/p" or
# "[ ]", splits at its / or space, an arrow glyph pair per glyph; its icon and description press the first). Labels
# not listed press themselves when one character long; "1-9" and the like press nothing.
HINT_KEYS = {"?": ["?"], "@enter": ["enter"], "Tab": ["next"], "Esc": ["esc"], "space": [" "],
             "n/p": ["pgdn", "pgup"], "[ ]": ["[", "]"], "+/-": ["+", "-"], "{/}": ["{", "}"], "w/!": ["w", "!"], "e/y": ["e", "y"],
             "-/=": ["-", "="], "y/Y": ["y", "Y"],
             "Home/End": ["home", "end"], "End": ["end"], "PgUp/PgDn": ["pgup", "pgdn"], "@updown": ["up", "down"],
             "@leftright": ["left", "right"], "@arrows": ["up", "down", "left", "right"]}
