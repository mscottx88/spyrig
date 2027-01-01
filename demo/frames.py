"""Render the spyrig demo as SVG frames (one per scene step) plus frames/frames.json for the recorders.

    python3 frames.py OUT_DIR --stage        the staged world (demo/stage.py: the swarm scenario), the film's source
    python3 frames.py OUT_DIR SESSION_ID     a real session on this machine (its projects show in the film)

--stage needs no Claude Code sessions and shows nothing of this machine. With a SESSION_ID, run it from a project
folder that has Claude Code sessions, so `spyrig --list` has rows to show. Frames are drawn by
the repo's own dashboard.py with the defaults a new user gets (`--fresh`: saved settings are neither read nor
written) and the live screen's look (motion on, truecolor). Each scene has a stable id; av/script.json keys its
narration by that id, and frames.json marks the first frame of each narrated scene with it (`beat`).

Keep this current with the plugin: a user-visible change to keys, settings, flags, themes or install steps updates
SCENES or the terminal screens below, and the matching beat in av/script.json (scripts/tests/test_demo.py checks
that every scene still runs and every beat still has a scene).
"""
import argparse, contextlib, html, io, json, os, re, subprocess, sys, time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"   # the repo's own dashboard.py
sys.path.insert(0, str(SCRIPTS))
import dashboard as d
from rich.console import Console, Group
from rich.panel import Panel
from rich.text import Text
from rich import box

W, H = 150, 40
SCRIPT_JSON = Path(__file__).resolve().parent / "av" / "script.json"
CLIPS = SCRIPT_JSON.parent / "clips"                         # av/narrate.mjs: one mp3 per beat
FFMPEG = Path(__file__).resolve().parent / ".tools" / "ffmpeg"   # scripts/ensure-ffmpeg.mjs


def namespace(session: str | None) -> argparse.Namespace:
    """The arguments `spyrig SESSION --fresh` would give the dashboard: every setting at its default."""
    a = argparse.Namespace(session=session, session_opt=None, list=False, log=[], gh=[], interval=None, stale=None,
                           context_window=None, theme=None, view=None, icons=None, gauge_at=None, fresh=True,
                           once=True, bell=None, motion=None, mouse=None, help_keys=False, width=W, height=H,
                           no_color=False, plain=False, announce=False, json=False)
    a.active_only = None
    d.resolve_prefs(a, {})
    a.remember = False                       # never write the viewer's prefs.json
    a.animate, a.truecolor, a.mouse_tty = True, True, False   # the live screen's look, frozen in each frame
    return a


# ---------- the dashboard scenes: (id, keys pressed, key shown, caption, seconds held) ----------
def theme_scenes() -> list[tuple]:
    """t through every theme in THEMES order, from the default back round to it."""
    names = list(d.THEMES)
    out = [(f"theme-{n}", ["esc", "t"] if i == 0 else ["t"], "t", f"t: {n}  ({i + 2}/{len(names)})", 1.1)
           for i, n in enumerate(names[1:])]
    out.append(("theme-back", ["t"], "t", f"…and back to {names[0]}", 1.4))
    return out


SCENES = [
    ("grid", [], "", "Every process this Claude Code session is running, live", 3.5),
    ("grid-tab", ["next"], "Tab", "One box per process. Tab / Shift+Tab step through them; a click selects one", 2.6),
    ("box", ["next"], "Tab", "Each box: latest steps, state, model, estimated cost and a context gauge", 3.0),
    ("top-bar", ["prev"], "⇧Tab", "The top bar: project · branch, the session title and the machine's load", 2.8),
    ("zoom", ["enter"], "⏎", "Enter (or a double-click) zooms one process: a window of its own, maximized. Its figures in a header, its listing with a line cursor…", 2.4),
    ("zoom-line", ["up", "up", "up"], "↑ ↑ ↑", "…and the details: the highlighted line's full text", 2.6),
    ("zoom-details", ["enter"], "⏎", "Enter (or a double-click) on a line opens it: its details come out as a window of their own, with its own - □ ✕", 2.6),
    ("zoom-follow", ["esc", "down"], "Esc ↓", "They name the process and the line, and follow the listing's cursor", 2.6),
    ("zoom-window", ["W", "x", "esc"], "W x", "W x (or its ❐) makes it a normal window: move it, dock it, keep two side by side; z maximizes it again, Esc closes it", 2.6),
    ("zoom-main", ["esc", "prev", "enter"], "⏎", "Zoom the main session", 1.8),
    ("tool-call", ["up", "up"], "↑ ↑", "A tool call shows its whole input and its result", 3.0),
    ("full-text", ["next"], "Tab", "Tab moves to the details…", 1.8),
    ("full-text-scroll", ["down"] * 6, "↓ × 6", "…which scrolls on its own (the wheel works too)", 2.4),
    ("full-text-unwrap", ["u"], "u", "u unwraps long lines: whole lines, and a scroll bar along the bottom", 2.6),
    ("full-text-sideways", ["right", "right"], "→ →", "← → scroll them sideways (a sideways wheel too); u wraps them again", 2.4),
    ("full-text-wrap", ["u"], "u", "Wrapped again: Wrap details is a setting, kept for next time", 1.8),
    ("tree", ["esc", "esc", "v"], "v", "v: the process tree, a window docked beside the boxes as a sidebar. Agents under the session or the agent that started them, commands under their agent, a workflow run's agents (and their commands) under it", 3.0),
    ("tree-box", ["down"], "↓", "↑↓ pick a process in the tree: its box comes forward; ⏎ opens it beside the tree", 2.4),
    ("states", ["down"], "↓", "Each process has a state: running, quiet, waiting, done or failed", 3.0),
    ("tree-fold", ["-"], "-", "- folds every agent's commands into it, with a count of what it hides; ← → fold one", 2.6),
    ("tree-unfold", ["="], "=", "= unfolds the whole tree again", 1.8),
    ("tree-tab", ["next"], "Tab", "Tab goes round as the screen shows it: the tree, then each box; Shift+Tab goes back", 2.4),

    # a drill-in with the tree on screen opens the process beside it, in the boxes' place, next to the ones there; the
    # boxes are back when the last one closes
    ("tree-drill", ["prev", "enter"], "⏎",
     "⏎ in the tree (or a double-click on a row, or on a line in a box) opens that process beside the tree, in the boxes' place", 3.0),
    ("tree-drill-tab", ["next"], "Tab", "Tab goes round the tree, the listing and the details", 2.2),
    ("tree-drill-more", ["next", "down", "enter"], "Tab ↓ ⏎", "Back in the tree, another one opens next to it, side by side (then as tabs), or where you drop its row; a restart brings them back", 2.8),
    ("tree-drill-esc", ["esc"], "Esc", "Esc gives the keys to the tree and closes nothing; ↑↓ there bring an open one forward", 2.6),
    ("tree-drill-back", ["esc", "q", "esc", "q"], "Esc q Esc q", "q closes the one with the keys; the last one closed, the boxes are back, the tree as wide as it was", 2.6),
    # docked, it has its own - □ ✕ beside its name, and minimizes with its group from the group's corner
    ("tree-window", ["W", "u", "esc"], "W u", "The tree is a window: W u (or a drag of its label) pulls it out, with its own - □ ✕", 2.6),
    ("tree-window-min", ["W", "m", "esc"], "W m", "W m (or its -) minimizes it to the window list", 2.2),
    ("tree-window-back", ["v", "W", "d", "esc"], "v W d", "v brings it back; W d docks it at the session window's left again (a drag onto the window's top: full width)", 2.8),
    ("viewer", ["e"], "e", "e shows the process's whole transcript or log right here, following new lines; E opens it in VS Code", 3.0),
    ("sessions", ["esc", "s"], "s", "s: every recent session, with its state", 2.6),
    ("preview", ["down"], "↓", "↓ shows that session itself behind the list, every key working; ⏎ keeps it, Esc goes back", 2.8),
    ("ended", ["down"], "↓", "Dead sessions (Claude Code exited) stay listed, so you can look back", 2.2),
    ("dead-hide", ["d"], "d", "d hides the dead ones; the footer counts them", 2.4),
    ("dead-show", ["d"], "d", "d again shows them", 1.6),
    ("switch", ["esc", "]"], "]", "] / [ switch session without the list", 2.4),
    ("back", ["`"], "`", "` jumps back to the session you were on", 2.0),
    ("overview", ["v", "m"], "m", "m: every live session on the machine, one row each", 3.0),
    ("history", ["esc", "H"], "H", "H: this session's history, newest first", 3.0),
    ("history-open", ["down", "down", "enter"], "↓ ↓ ⏎", "↑↓ or a click selects an event; ⏎ (or a double-click) opens its process", 2.6),
    ("filter", ["esc", "/", "t", "e", "s", "t"], "/ test", "/ filters the boxes and the tree's rows by text", 2.6),
    ("filter-keep", ["enter"], "⏎", "⏎ is done: the filter stays on; Esc clears it", 2.0),
    ("waiting", ["esc", "w"], "w", "w: everything waiting on you, in every live session; ! jumps to the next", 3.0),
    ("info", ["esc", "i"], "i", "i: background tasks, workflow runs, monitors and the test-lock queue", 2.6),
    ("info-select", ["down", "down"], "↓ ↓", "↑↓ or a click selects a task: its details and latest output show below", 2.8),
    ("info-zoom", ["enter"], "⏎", "⏎ (or a double click) zooms it, in its process window; a finished one scrolls its output in place", 2.6),
    ("settings", ["esc", "o"], "o", "o: every setting on one screen (motion, comet, mouse, icons…), saved as you go", 3.4),
    ("spinner-style", ["down"] * [k for k, *_ in d.SETTINGS].index("spinner_style") + ["right"], "↓ … →",
     "Spinner style: the icon set's own, arc, halves, quarters, orbit, bars, star; moon, clock, earth with emoji", 2.8),
    # messages more prevalent, "controllable as a setting": toast here, rise (the default) again next
    ("messages-toast", ["down"] * ([k for k, *_ in d.SETTINGS].index("messages") - [k for k, *_ in d.SETTINGS].index("spinner_style"))
     + ["right"], "↓ … →",
     "Messages: what a key did rises over the windows and fades (rise), or shows in a toast, a marquee, or before the key hints", 2.8),
    ("system-style", ["left"] + ["up"] * ([k for k, *_ in d.SETTINGS].index("messages") - [k for k, *_ in d.SETTINGS].index("system_style"))
     + ["right", "right"], "↑ … → →",
     "System style: the header's cpu, memory and disk as numbers, percents, or bars like the ctx meter", 2.8),
    ("settings-fold", [" "], "space", "Space folds a section; - / = fold or unfold them all; / searches every setting", 2.4),
    ("help", ["esc", "?"], "?", "? opens the key reference and the state legend on any screen", 3.6),
    ("help-tab", ["next", "next"], "Tab Tab", "Tab jumps group to group, ↑↓ row to row; the view scrolls only as far as it must", 2.6),
    ("help-fold", ["-"], "-", "Its groups fold: - folds them all, ← → or Space one, = unfolds; / searches the keys", 2.6),
    ("help-unfold", ["="], "=", "= unfolds them again", 1.6),
    *theme_scenes(),
    ("menu", ["f10"], "F10", "F10, Alt and a letter, or a click: the menus hold every command, with its key", 2.8),
    ("menu-view", ["right", "down"], "→ ↓", "← → go menu to menu, ↑↓ item to item; Esc closes", 2.4),
    # The session's window is a window too: it opens maximized,
    # and window mode's commands act on it alone as on one of several: x restores it, Ctrl+arrows dock it at a side of
    # the frame, Ctrl+up maximizes it, the arrows move it a step; z undoes each step.
    ("windows", ["esc", "W"], "W",
     "Everything is a pane of the session's window, opened maximized. W: window mode, for the window with the keys", 3.0),
    ("windows-tile", ["x"], "x", "x restores it to a window that moves and sizes like any other; x again maximizes it", 3.0),
    ("windows-move", ["right", "right", "down"], "→ → ↓",
     "In window mode the arrows move it a step: two columns, one row; window mode stays on", 2.8),
    ("windows-snap", ["ctrl_left"], "Ctrl+←", "Ctrl+← → dock the window at a side of the frame…", 2.8),
    ("windows-fill", ["ctrl_up"], "Ctrl+↑", "…Ctrl+↑ maximizes it", 2.4),
    ("windows-undo", ["z"] * 6 + ["esc"], "z … z Esc", "z undoes, step by step. A layout you keep is saved", 2.4),
    # (Messages: rise, the default)
    ("message", ["W", "w", "z", "esc"], "W w z",
     "What a key did rises from above the window list and fades: here W w closed the box with the keys and z took it back", 2.4),
    # The window docked at the left (Esc: no offer to fill beside it), saved under a name, W r, then chosen again in the list (Default is its first row); undone for the next scenes
    ("layout-save", ["W", "ctrl_left", "esc", "esc", "L", "s", *"review", "enter"], "L s",
     "L: saved layouts. s keeps every window where it is, under a name you give it…", 3.0),
    ("layout-reset", ["esc", "W", "r", "esc"], "W r", "…so move anything: W r goes back to the default layout…", 2.2),
    ("layout-use", ["L", "down", "enter"], "L ↓ ⏎", "…and L, or Window > Saved layouts, puts yours back, in any session", 2.8),
    ("layout-back", ["W", "z", "z", "z", "esc"], "W z", "W z undoes a switch, as it does any arrangement", 2.0),
    # Vim's keys chosen (the row under Default), then Default again for the next scenes
    ("keysets", ["K"], "K", "K: keysets. The keys as they are, Vim's, or one with no Ctrl or Alt in it…", 2.8),
    ("keyset-vim", ["down", "enter"], "↓ ⏎", "…and the next key is already the new one: the line of keys, the menus and help all follow", 3.0),
    ("keyset-back", ["K", "up", "enter"], "K ↑ ⏎", "Default is always there to go back to; the choice is kept for the next start", 2.2),
    # a box out of the session's window by W u, and home again from the Window menu
    ("pull-out", ["W", "u", "esc"], "W u", "W u pulls a pane out into a window of its own…", 2.4),
    ("put-back", ["alt_w", "b"], "Alt+W B", "…and Window > Put back in its window returns it, no other window moved", 2.6),
    # A dialog is a window too: with help floating, W d
    # docks it into the session's window, one border and one title line; Esc leaves window mode, help keeping the keys.
    ("dock-help-open", ["?", "W"], "? W", "A dialog is a window too, with the same commands: cascade, stack, dock…", 2.8),
    ("dock-help", ["d", "esc"], "d Esc", "W d docks help beside the session: one border, one title line; W u undocks it", 3.0),
    ("cascade-all", ["W", "C"], "W C", "C cascades every window on its own, docked ones too (c keeps docked windows together)", 3.0),
    ("cascade-back", ["z", "esc"], "z Esc", "z goes back to the arrangement before; r, to the default layout", 2.4),
    # ? first: docked help has the keys and stays on any key it does not use, so it would sit docked in every later
    # still; its own key closes it, and every scene after this one looks as before
    ("refresh", ["?", "}"], "}", "} / { set the refresh rate", 2.0),
    ("pause", [" "], "space", "space pauses (keys still work); r refreshes now", 2.4),
    ("live", [" "], "space", "Live: spinners on running boxes, a comet round each box, the spyrig name along the title bar", 3.0),
    ("record", ["R"], "R", "R records the screen, on any screen: REC and its time show in the header…", 2.6),
    ("record-stop", ["R"], "R", "…and R again saves it: spyrig --play plays it back, agg turns it into a video", 2.6),
    ("about", ["A"], "A", "A: about spyrig: a boot log with this run's figures, then the big logo; any key returns", 6.0),
]


# Scenes filmed as motion, not one still: (scene id, seconds) drawn at FPS from the last data (spinners, comet).
BURSTS = {"live": 2.4, "about": 6.0}
FPS = 8
# The closing scene, in a quiet world (the solo scenario: nothing waiting, so Z starts at once).
SAVER = ("saver", "Z", "Z: the screensaver now: Matrix rain and comets, when nothing is running; any key returns", 3.2)


# ---------- the terminal screens around them ----------
TH = d.THEMES["phosphor"]
BASE = f"{TH['fg']} on {TH['bg']}"


def term(lines, title):
    """A plain terminal screen: lines are (text, kind) with kind prompt|out|dim|title|claude|user."""
    styles = {"prompt": "bold " + TH["title"], "out": TH["fg"], "dim": TH["dim"], "title": "bold #99ffbb",
              "claude": TH["fg"], "user": "bold #ffffff"}
    body = []
    for text, kind in lines:
        t = Text()
        if kind == "prompt":
            t.append("$ ", style=TH["dim"])
        if kind == "user":
            t.append("> ", style=TH["dim"])
        if kind == "claude":
            t.append("● ", style=TH["main"])
        t.append(text, style=styles[kind])
        body.append(t)
    return Panel(Group(*body), box=box.SQUARE, border_style=TH["dim"], style=BASE, height=H, padding=(1, 3),
                 title=Text(f" {title} ", style=TH["title"]), title_align="left")


def typed(sid, lines, title, caption, key=""):
    """One frame per line, so commands appear to be typed; the last frame holds longest."""
    return [(sid if i == 1 else None, lines[:i], title, caption, key, 1.1 if i < len(lines) else 3.0)
            for i in range(1, len(lines) + 1)]


INSTALL = ["/plugin marketplace add ~/spyrig", "/plugin install spyrig@spyrig",
           "spyrig --install-launcher"]
SKILL = "/spyrig:dashboard"


def screens_before(listing: list[str]) -> list[tuple]:
    intro = [("intro", [("", "out"), ("spyrig", "title"), ("", "out"),
               ("A live view of everything a Claude Code session is running:", "out"),
               ("  · the main session and every subagent: steps, state, model, cost and context left", "out"),
               ("  · background commands and monitors, with their output (test runs get a progress bar)", "out"),
               ("  · what is waiting on you: questions and permission prompts, in every session", "out"),
               ("  · optionally, the latest GitHub Actions runs", "out"), ("", "out"),
               ("It runs in a terminal beside the chat and updates in place.", "dim")],
              "spyrig", "spyrig: a live terminal view of your Claude Code session", "", 4.0)]
    install = typed("install", [("# in Claude Code: add the marketplace and install the plugin", "dim"),
                                (INSTALL[0], "user"), (INSTALL[1], "user"),
                                ("# then put the spyrig command on your PATH (needs Python 3.10+ and rich)", "dim"),
                                (f"run {INSTALL[2]}", "user"),
                                ("installed ~/.local/bin/spyrig", "claude")],
                    "Claude Code: install", "Install: the spyrig plugin, then its launcher")
    start = typed("start", [("# open a second terminal in your project (VS Code: Terminal → Split Terminal)", "dim"),
                            ("spyrig --list", "prompt"), *[(l, "out") for l in listing],
                            ("spyrig", "prompt"),
                            ("# opens this folder's latest session · spyrig 2 or spyrig <id> picks another", "dim")],
                  "bash: start", "Start: spyrig opens the session for the folder you are in")
    skill = typed("skill", [("show the dashboard", "user"),
                            ("Run spyrig in a split terminal (Terminal → Split Terminal) in this project.", "claude"),
                            ("  It opens this session. Press ? inside for every key.", "claude"),
                            ("", "out"),
                            (f"or type the skill directly:  {SKILL}", "dim")],
                  "Claude Code", f"Or ask Claude: \"show the dashboard\" ({SKILL})")
    return intro + install + start + skill


def screens_after() -> list[tuple]:
    themes = list(d.THEMES)
    half = (len(themes) + 1) // 2
    cheat = [("cheat", [("spyrig                       this folder's latest session", "prompt"),
                        ("spyrig --list · spyrig 2    pick another session", "prompt"),
                        ("spyrig --view tree           start with the process tree on", "prompt"),
                        ("spyrig --theme NAME          " + " · ".join(themes[:half]), "prompt"),
                        ("                              " + " · ".join(themes[half:]), "dim"),
                        ("spyrig --icons ascii         emoji (default) · symbols · ascii", "prompt"),
                        ("spyrig --motion reduced      full · reduced · off", "prompt"),
                        ("spyrig --gh OWNER/REPO       add a GitHub Actions footer (gh run list)", "prompt"),
                        ("spyrig --once                print one frame, e.g. for a chat", "prompt"),
                        ("spyrig --plain · --json      text for screen readers · JSON for scripts", "prompt"),
                        ("spyrig --record FILE         record the whole run (asciicast)", "prompt"),
                        ("spyrig --play [FILE]         play a recording back, or pick one from a list", "prompt"),
                        ("", "out"),
                        ("In the app:  ? help · Tab/arrows select · ⏎ zoom · v process tree · s sessions · [ ] switch · m overview", "dim"),
                        ("             H history · / filter · w waiting · i info · o settings · t theme · e show · y copy", "dim"),
                        ("             { } refresh · space pause · W windows (Ctrl+arrows, drag) · q quit · click, double-click and the wheel", "dim")],
              "bash: commands", "Commands at a glance", "", 6.0)]
    outro = [("outro", [("", "out"), ("spyrig", "title"), ("", "out"),
                        (f"install   {INSTALL[1]}, then {INSTALL[2]}", "out"),
                        ("run       spyrig", "out"),
                        (f"ask       \"show the dashboard\"  or  {SKILL}", "out"),
                        ("keys      ? inside the app", "out")], "spyrig", "", "", 4.0)]
    return cheat + outro


# ---------- rendering ----------
def fix_svg(svg: str) -> str:
    """rich's export_svg sizes each text run by its code points (textLength = char width × len(text)) but places the
    next run by cells, so a run with a wide character (💲, 🧠) was squeezed into too few cells: the digits after an
    emoji crushed ("💲18" read "$1B"). Each run is re-sized by its cells."""
    def fix(m):
        text = html.unescape(m.group(2))
        n, cells = len(text), d.cell_len(text)
        if not n or n == cells:
            return m.group(0)
        return re.sub(r'textLength="([\d.]+)"', lambda t: f'textLength="{float(t.group(1)) / n * cells:g}"', m.group(0), count=1)
    return re.sub(r"<text([^>]*)>([^<]*)</text>", fix, svg)


def console() -> Console:
    return Console(record=True, width=W, height=H, force_terminal=True, color_system="truecolor", file=io.StringIO())


def render(out: Path, dash, listing: list[str], refresh: bool = True) -> list[dict]:
    """Write every frame's SVG into `out`; return the frame list for frames.json. `refresh`: re-read the session
    on the first frame and whenever a key asks for it (False draws from the data the dashboard already has)."""
    out.mkdir(parents=True, exist_ok=True)
    frames = []

    def add(con, sid, key, caption, hold, title):
        name = f"frame_{len(frames):02d}_{title.split(':')[0].replace(' ', '-')}.svg"
        (out / name).write_text(fix_svg(con.export_svg(title=title.split(":")[0])))
        frames.append({"file": name, "key": key, "caption": caption, "hold": hold, "beat": sid})

    def add_term(sid, lines, title, caption, key, hold):
        con = console()
        con.print(term(lines, title), height=H)
        add(con, sid, key, caption, hold, title)

    for f in screens_before(listing):
        add_term(*f)
    title_hidden(dash, time.time())
    first = True
    for sid, keys, keycap, caption, hold in SCENES:
        for k in keys:
            dash.press(k)
        con = console()
        con.print(dash.render(W, H, fresh=refresh and (first or dash.force)), height=H)
        first, dash.force = False, False
        add(con, sid, keycap, caption, hold, "spyrig")
    for f in screens_after():
        add_term(*f)
    return frames


def clip_seconds(path: Path) -> float | None:
    """A narration clip's length (ffmpeg's Duration line), or None without the clip or an ffmpeg."""
    if not path.exists():
        return None
    ff = os.environ.get("FFMPEG") or (str(FFMPEG) if FFMPEG.exists() else "ffmpeg")
    try:
        err = subprocess.run([ff, "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    except OSError:
        return None
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None


def fit_narration(frames: list[dict], pad: float = 0.6) -> None:
    """Each narrated scene lasts at least its line (av/clips/<id>.mp3) and a breath. A beat runs from its first frame to
    the next narrated one, so a scene without a line plays under the one before (the theme montage under one line, a
    typed terminal screen's later frames under its first); the beat's last frame holds what is missing. A frame of a
    scene with no line loses its beat mark, so the recorder logs only narrated beats."""
    beats = json.loads(SCRIPT_JSON.read_text())["beats"]
    for f in frames:
        if f["beat"] not in beats:
            f["beat"] = None
    starts = [i for i, f in enumerate(frames) if f["beat"]]
    for n, i in enumerate(starts):
        j = starts[n + 1] if n + 1 < len(starts) else len(frames)
        secs = clip_seconds(CLIPS / f"{frames[i]['beat']}.mp3")
        have = sum(f["hold"] for f in frames[i:j])
        if secs is not None and have < secs + pad:
            frames[j - 1]["hold"] = round(frames[j - 1]["hold"] + secs + pad - have, 3)


def title_hidden(dash, now: float) -> None:
    """The spyrig name stays off the stills, so a still is the same in every run; the live scene films it."""
    title = dash.animator().title
    title.rng.seed(7)
    title.appear_at(now + 24 * 3600, now)


def render_stage(out: Path, scenario: str = "swarm") -> list[dict]:
    """The film from the staged world (demo/stage.py): the same SCENES and terminal screens, drawn on the default
    theme at the world's own clock, BURSTS as motion, and SAVER in the quiet solo world."""
    import stage
    out.mkdir(parents=True, exist_ok=True)
    theme, frames = d.PREF_DEFAULTS["theme"], []

    def add(svg, sid, key, caption, hold, title="spyrig"):
        name = f"frame_{len(frames):03d}_{title.split(':')[0].replace(' ', '-')}.svg"
        (out / name).write_text(fix_svg(svg))
        frames.append({"file": name, "key": key, "caption": caption, "hold": round(hold, 3), "beat": sid})

    def add_term(sid, lines, title, caption, key, hold):
        con = console()
        con.print(term(lines, title), height=H)
        add(con.export_svg(title=title.split(":")[0]), sid, key, caption, hold, title)

    def add_burst(sc, sid, key, caption, seconds):
        for i, (_, svg) in enumerate(sc.burst(seconds, FPS, W, H)):
            add(svg, sid if i == 0 else None, key, caption, 1 / FPS)

    with stage.open_scenario(scenario, theme=theme, icons="emoji") as sc:
        title_hidden(sc.dash, sc.clock.t)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            d.list_sessions("emoji")
        for f in screens_before(buf.getvalue().splitlines()[:3]):
            add_term(*f)
        lines, _ = sc.draw(width=W, height=H, fresh=True)
        for sid, keys, keycap, caption, hold in SCENES:
            for k in keys:
                if isinstance(k, d.Mouse):
                    sc.click(lines, k.x, k.y, k.kind)
                else:
                    sc.key(k)
            lines, svg = sc.refresh(1.0, W, H)
            if sid in BURSTS:
                if sid == "live":   # the spyrig name enters along the title bar as the live scene is filmed
                    sc.dash.animator().title.appear_at(sc.clock.t, sc.clock.t)
                add_burst(sc, sid, keycap, caption, BURSTS[sid])
            else:
                add(svg, sid, keycap, caption, hold)
    sid, keycap, caption, hold = SAVER
    with stage.open_scenario("solo", theme=theme, icons="emoji") as sc:
        sc.draw(width=W, height=H, fresh=True)
        sc.key("Z")
        sc.refresh(1.0, W, H)
        add_burst(sc, sid, keycap, caption, hold)
    for f in screens_after():
        add_term(*f)
    fit_narration(frames)
    return frames


def main(argv: list[str]) -> None:
    if len(argv) != 3:
        sys.exit(__doc__)
    out = Path(argv[1]).resolve()
    if argv[2] == "--stage":
        frames = render_stage(out)
        (out / "frames.json").write_text(json.dumps(frames, indent=1))
        print(len(frames), "frames,", round(sum(f["hold"] for f in frames)), "s")
        return
    session = argv[2]
    listing = subprocess.run([sys.executable, str(SCRIPTS / "dashboard.py"), "--list", "--icons", "emoji"],
                             capture_output=True, text=True).stdout.splitlines()[:3]   # this folder's sessions
    frames = render(out, d.Dashboard(namespace(session)), listing)
    (out / "frames.json").write_text(json.dumps(frames, indent=1))
    print(len(frames), "frames")


if __name__ == "__main__":
    main(sys.argv)
