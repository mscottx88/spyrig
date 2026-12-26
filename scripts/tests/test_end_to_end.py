"""End to end, on the real app in a real pseudo-terminal (pty_app): journeys through the hook script, the files on disk, the
screen and the saved settings, and random play (keys, clicks, drags, wheel, resizes) that must never crash, hang, quit by
itself or leave the terminal changed. The app finds no program on its PATH (no clipboard, editor or gh call), and the random
play sends no q, y, Y or E.

    SPYRIG_RANDOM=60x180 python3 -m unittest discover -s scripts/tests -p test_end_to_end.py    # a long play: seeds x steps
"""
import fcntl, json, os, pty, random, re, select, signal, struct, subprocess, sys, tempfile, termios, time, unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE / "tests")]
import dashboard as d
from pty_app import AGENTS, APP, KEYS, App, Disk, row, sid
from test_interactions import docked_right, item, listed, menu_title, opened, pane, panes_menu, seam, title, ws_top

A1, A2, A3 = AGENTS
MAIN = "main session"
BOXES = (MAIN, A1, A2, A3)
SIDE = ("process tree", MAIN, A1, A2)   # the sidebar (it has no label: found by its rows) and boxes beside it


def yes(got, what):
    if not got:
        raise AssertionError(what)


def same(got, want, what):
    if got != want:
        raise AssertionError(f"{what}: {got!r}, not {want!r}")


def env(disk):
    return dict(os.environ, HOME=str(disk.home), SPYRIG_EVENTS=str(disk.root / "events"), SPYRIG_PREFS=str(disk.root / "prefs.json"),
                CLAUDE_CODE_TMPDIR=str(disk.root / "tmp"))


def hook(disk, event, **kw):
    """An event through the real hook script."""
    data = dict(hook_event_name=event, session_id=sid(0), transcript_path=str(disk.agents[0]), **kw)
    subprocess.run([sys.executable, str(HERE / "spyrig_hook.py")], input=json.dumps(data).encode(), env=env(disk), check=True)


def again(disk, a):
    """Quit with q, and start again with the settings it saved."""
    a.send("q", False)
    yes(a.ended(8), "q does not quit")
    same(a.p.returncode, 0, "exit")
    saved = json.loads(a.prefs.read_text())
    return App(disk, a.w, a.h, **{k: v for k, v in saved.items() if k in ("tree_sidebar", "theme", "icons", "windows")}, interval=1.0)


def frames(a, names):
    """Each pane's rect, by its name (test_interactions.pane: on shared lines)."""
    return {n: pane(a, n) for n in names}


# ---------- the journeys: each gets its own disk and an app on it ----------
JOURNEYS = []


def journey(view="grid", **kw):
    def add(f):
        JOURNEYS.append((f.__name__, dict(view=view, interval=1.0, **kw), f))
        return f
    return add


@journey("tree")
def a_permission_shows_and_clears(disk, a):
    yes(a.find("permission") is None, "already shows a permission")
    hook(disk, "PermissionRequest", agent_id=A1, tool_name="Bash")
    yes(a.until(lambda: a.find("permission: Bash") or a.find("waiting on you"), 8), "PermissionRequest never shows")
    hook(disk, "PermissionDenied", agent_id=A1, tool_name="Bash")
    yes(a.until(lambda: not a.find("permission: Bash") and not a.find("waiting on you"), 8), "PermissionDenied does not clear it")


@journey("tree")
def an_agent_fails_and_resumes(disk, a):
    hook(disk, "StopFailure", agent_id=A2, error="rate_limit")
    yes(a.until(lambda: a.find("turn failed: rate_limit"), 8), "a failed turn never shows")
    hook(disk, "SubagentStart", agent_id=A2, agent_type="fork")
    yes(a.until(lambda: not a.find("turn failed"), 8), "a resumed agent still shows as failed")


@journey()
def new_output_appears_by_itself(disk, a):
    with open(disk.agents[1], "a") as f:
        f.write(row("assistant", 0, "ZEBRA-NEW-LINE here"))
    yes(a.until(lambda: a.find("ZEBRA-NEW-LINE"), 8), "a new transcript line never appears")


@journey("tree")
def sidebar_row_to_box_to_zoom_and_back(disk, a):
    a.click(*a.find(A2[:8]))
    yes(a.until(lambda: pane(a, "process tree") and a.find("a2 step 59")), "a click on a row does not select its box")
    a.key("z")   # (with the tree on screen the process shows beside it, in the boxes' place)
    yes(a.until(lambda: pane(a, "process tree") and a.frame("details"), 3), "z does not show the process beside the tree")
    a.key("esc")
    yes(a.until(lambda: pane(a, "process tree") and not a.frame("details"), 3), "Esc does not bring the boxes back")
    a.key("esc", "tab")
    yes(a.until(lambda: "Esc boxes" not in a.text(), 3), "Esc and Tab do not leave the sidebar for the boxes")


@journey()
def settings_survive_a_restart(disk, a):
    a.key("v")
    yes(a.until(lambda: pane(a, "process tree"), 3), "v does not switch to the tree")
    a.key("t")
    b = again(disk, a)
    try:
        saved = json.loads(a.prefs.read_text())
        same(saved["tree_sidebar"], True, "the tree saved as on")
        yes("view" not in saved, "the old view is still written")
        yes(saved["theme"] != "phosphor", "t did not save the theme")
        yes(pane(b, "process tree"), "the saved view does not come back")
        yes(b.find(saved["theme"]), f"the theme {saved['theme']} does not come back")
    finally:
        b.close()


@journey()
def switch_session_and_back(disk, a):
    a.key("s")
    yes(a.until(lambda: a.frame(" sessions "), 3), "s does not open the session list")
    a.key("down", "enter")
    yes(a.until(lambda: a.find("prompt of session") and "prompt of session 0 " not in a.line(0), 5), "Enter does not switch session")
    a.key("`")
    yes(a.until(lambda: "prompt of session 0 " in a.line(0), 5), "` does not switch back")


@journey()
def zoom_restore_dock_switch_session_and_back(disk, a):
    """Redesign phase 2: zoom opens the process's window, maximized; its ❐ makes it a normal window, W d docks it into
    the session's; a session switch parks it, and coming back shows it as it was."""
    a.key("enter")
    yes(a.until(lambda: (w := a.window(MAIN)) and w[2] == a.w, 3), "Enter does not open its window maximized")
    a.click(*a.button(MAIN, "max"))
    yes(a.until(lambda: (w := a.window(MAIN)) and w[2] < a.w, 3), "❐ does not make it a normal window")
    a.key("W", "d", "esc")
    yes(a.until(lambda: docked_right(a, MAIN) and a.frame("details"), 3), "W d does not dock it into the session's window")
    a.key("s")
    yes(a.until(lambda: a.frame(" sessions "), 3), "s does not open the session list")
    a.key("down", "enter")
    yes(a.until(lambda: "prompt of session 0 " not in a.line(0) and not a.frame("details"), 5),
        "the switch does not park the window")
    a.key("`")
    yes(a.until(lambda: "prompt of session 0 " in a.line(0) and docked_right(a, MAIN) and a.frame("details"), 5),
        "` does not bring it back as it was")


@journey("tree")
def resizes_during_use(disk, a):
    for w, h in ((80, 24), (200, 60), (60, 20), (120, 40)):
        a.resize(w, h)
        yes(a.p.poll() is None and "Traceback" not in a.raw, f"died at {w}x{h}")
        yes(a.line(0)[:1] in "┌╭╔┏+", f"no frame at {w}x{h}")
    yes(all(frames(a, ("process tree", MAIN)).values()), f"the sidebar or a box is gone after the resizes: {frames(a, ('process tree', MAIN))}")


def ends(a, what):
    yes(a.ended(8), f"does not end on {what}")
    same(termios.tcgetattr(a.slave), a.before, "the terminal modes")
    for seq, name in (("\x1b[?1049l", "alternate screen"), ("\x1b[?25h", "cursor"), ("\x1b[?1002l", "mouse")):
        yes(seq in a.raw[-4000:], f"{name} not restored on {what}")


@journey()
def q_restores_the_terminal(disk, a):
    a.send("q", False)
    ends(a, "q")


@journey()
def ctrl_c_restores_the_terminal(disk, a):
    a.send("\x03", False)
    ends(a, "Ctrl+C")


@journey()
def sigterm_restores_the_terminal(disk, a):
    os.kill(a.p.pid, signal.SIGTERM)
    ends(a, "SIGTERM")


@journey()
def menu_quit_restores_the_terminal(disk, a):
    a.click(*menu_title(a, "File"))
    at = item(a, "Quit")
    a.report(*at, settle=False)
    a.report(*at, up=True, settle=False)
    ends(a, "File > Quit")


def played(disk, cast, seconds=4) -> tuple[bytes, int | None]:
    """What --play writes to a terminal for a while, and its exit status once q is sent."""
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 45, 130, 0, 0))
    p = subprocess.Popen([sys.executable, "-B", str(APP), "--play", str(cast)], stdin=slave, stdout=slave, stderr=slave,
                         env=dict(env(disk), TERM="xterm-256color", COLORTERM="truecolor"), start_new_session=True)
    out, end = b"", time.monotonic() + seconds
    try:
        def take(until):
            nonlocal out
            while time.monotonic() < until and p.poll() is None:
                if select.select([master], [], [], .1)[0]:
                    out += os.read(master, 65536)
        take(end)
        os.write(master, b"q")
        take(time.monotonic() + 4)
        return out, p.poll()
    finally:
        if p.poll() is None:
            p.kill()
        p.wait()
        os.close(master)
        os.close(slave)


@journey("tree")
def record_then_play(disk, a):
    a.key("R")
    yes(a.until(lambda: a.find("REC"), 4), "R shows no REC")
    a.key("down")
    time.sleep(.5)
    a.pump(.3)
    a.resize(90, 28)   # a recording that shrinks plays too
    a.key("up")
    a.key("R")
    yes(a.until(lambda: not a.find("REC"), 4), "R does not stop the recording")
    casts = list(Path(disk.home).rglob("*.cast*"))
    yes(casts, "no recording was written")
    out, status = played(disk, casts[0])
    same(status, 0, "--play's exit")
    yes(d.icon("fold_open", a.icons).encode() in out and b"Traceback" not in out, "the recording does not show the sidebar (its fold mark)")


@journey()
def once_and_text_outputs(disk, a):
    for args in (["--once", "--width", "120", "--height", "40"], ["--once", "--plain"], ["--once", "--json"], ["--list"]):
        on = [] if args == ["--list"] else [str(disk.session)]
        r = subprocess.run([sys.executable, "-B", str(APP), *on, *args], capture_output=True, text=True, env=env(disk), timeout=40)
        yes(r.returncode == 0, f"{args}: exit {r.returncode} {r.stderr[-200:]}")
        yes(r.stdout.strip(), f"{args}: no output")
        if "--json" in args:
            json.loads(r.stdout)


# the menu bar and the panes
@journey()
def the_menu_bar_by_mouse(disk, a):
    a.click(*menu_title(a, "View"))
    a.click(*item(a, "Process tree"))
    yes(pane(a, "process tree") and not opened(a), "View > Process tree")
    x, y = menu_title(a, "Tools")
    a.press(x, y)
    at = item(a, "Settings…")
    a.move(*at)
    a.release(*at)
    yes(a.frame(" settings "), "Tools > Settings, pressed, dragged and let go")
    a.key("esc")
    a.click(*menu_title(a, "View"))
    a.click(*item(a, "Process tree"))
    yes(all(frames(a, BOXES).values()) and not pane(a, "process tree"), "View > Process tree, again")


@journey()
def the_menu_bar_by_key(disk, a):
    a.key("f10", "right", "down", "enter")
    yes(pane(a, "process tree"), "F10, View, Process tree")
    a.key("alt_t")
    yes(opened(a), "Alt+T")
    a.key("esc")
    a.key("alt_v", "t")
    yes(all(frames(a, BOXES).values()) and not pane(a, "process tree"), "Alt+V, T")
    a.key("alt_h", "esc", "i")
    yes(a.frame(" info "), "the keys are the view's again")


@journey()
def every_splitter_and_a_restart(disk, a):
    """Each border of each view dragged; the panes are there again after a restart."""
    for view, names, pairs in (("grid", BOXES, ((MAIN, A1, 2), (A1, A2, -2), (A2, A3, 1))),
                               ("tree", ("process tree", MAIN, A1), (("process tree", MAIN, 5),))):
        if view == "tree":
            a.key("v")
        for first, second, n in pairs:
            was = frames(a, names)
            x, y, axis = seam(a, first, second)
            a.drag((x, y), *([(x + n, y)] if axis == "x" else [(x, y + n)]))
            now = frames(a, names)
            i = 2 if axis == "x" else 3
            same((now[first][i], now[second][i]), (was[first][i] + n, was[second][i] - n), f"{view}: {first} | {second}")
            yes(all(now.values()), f"{view}: a pane is gone")
        want = frames(a, names)
        b = again(disk, a)
        try:
            same(frames(b, names), want, f"{view} after a restart")
        finally:
            a.close()
            a = b
    a.key("z")
    x, y, axis = seam(a, MAIN, "details")
    a.drag((x, y), (x, y - 2) if axis == "y" else (x - 2, y))
    want = frames(a, (MAIN, "details"))
    a.key("q")                                   # q closes the process window first (redesign phase 2), then quits
    yes(pane(a, "process tree"), "q did not close the process window")   # (the tree behind it)
    b = again(disk, a)
    a.close()
    try:
        b.key("z")
        same(frames(b, (MAIN, "details")), want, "zoom after a restart")
    finally:
        b.close()


@journey()
def close_and_reopen_a_pane(disk, a):
    was = frames(a, BOXES)
    panes_menu(a, A1, "Close")             # (a pane has no X)
    same(pane(a, A1), None, "closed")
    b = again(disk, a)
    a.close()
    try:
        same(pane(b, A1), None, "closed after a restart")
        b.click(*listed(b, A1[:7]))
        same(frames(b, BOXES), was, "back from the window list")
        panes_menu(b, A2, "Close")
        same(pane(b, A2), None, "a2 closed")
        panes_menu(b, A2, "Show")
        same(frames(b, BOXES), was, "back from the View menu")
        b.key("W", "w")                         # (W w: the box with the keys closes, the session's window stays)
        yes(b.until(lambda: frames(b, BOXES) != was, 3), "W w does not close the box with the keys")
        b.key("z", "esc")                       # (W z takes it back)
        yes(b.until(lambda: frames(b, BOXES) == was, 3), "W z does not bring it back")
    finally:
        b.close()


@journey("tree")
def a_dialog_over_panes(disk, a):
    was = frames(a, SIDE)
    a.key("s")
    f = a.frame(" sessions ")
    yes(f, "s does not open the session list")
    a.drag((f[0] + 4, f[1]), (f[0] + 6, f[1] + 1), (f[0] + 8, f[1] + 2))
    same((a.frame(" sessions ") or (0, 0))[1], f[1] + 2, "it follows the pointer down to")
    x = was["process tree"][0] + was["process tree"][2] - 1
    a.drag((x, 5), (x + 4, 5), (x + 8, 5))
    yes(a.frame(" sessions "), "a press on a border behind closes it (window contract D2: it stays open)")
    same(frames(a, SIDE)["process tree"], was["process tree"], "the first press on a window behind only focuses it")
    a.key("s", "esc")                      # its key brings it the keys back, Esc closes it
    same(a.frame(" sessions "), None, "s then Esc do not close it")
    same(frames(a, SIDE), was, "and nothing else changed")
    a.key("?")
    yes(a.frame(" help "), "?")
    a.key("esc")
    same(frames(a, SIDE), was, "the panes after help")


@journey()
def dock_help_restart_it_is_still_docked(disk, a):
    """Help docked into the session's window (W d) is saved, and opens docked again at the next start; closed, it is not
    saved any more."""
    a.key("?", "W", "d", "esc", "esc")
    f = a.frame(" help ")
    yes(f and f[0] + f[2] == a.w and f[1] == ws_top(a), f"W d did not dock help: {f}")
    b = again(disk, a)
    a.close()
    try:
        same(b.frame(" help "), f, "help after a restart")
        b.key("?", "?")                           # (its key brings it forward, again closes it)
        same(b.frame(" help "), None, "its key closes it")
        c = again(disk, b)
        b.close()
        b = c
        same(b.frame(" help "), None, "closed, it is not saved")
    finally:
        b.close()


@journey()
def tear_off_a_box_cascade_and_reset(disk, a):
    """A box's name dragged onto the middle of another undocks it as a window of its own; W c cascades it with the
    session's window; W r brings it home where it was."""
    was = frames(a, BOXES)
    x, y = title(a, A2)
    m = pane(a, MAIN)
    a.drag((x, y), (x + 3, y + 2), (m[0] + m[2] // 2, m[1] + m[3] // 2))
    f = a.window(A2[:8])
    yes(f and f[1] > ws_top(a), f"torn off: {f}")
    a.key("W", "c")
    g = a.window(A2[:8])
    yes(g and g != f, f"W c did not cascade it: {g}")
    a.key("r", "esc")
    same(a.window(A2[:8]), None, "W r: a window still")
    same(frames(a, BOXES), was, "W r: home where it was")


@journey("tree")
def drill_beside_the_tree_pull_it_out_dock_it_on_top_and_restart(disk, a):
    """a drill-in shows the process beside the tree (it follows the tree's selection; Esc brings the
    boxes back), and the tree is a window: pulled out (W u), dragged onto the session window's top band it docks full
    width above the boxes ("Move a tree to the top maxes it wide"), and a restart brings it back there."""
    t0 = pane(a, "process tree")
    a.key("down", "enter")
    yes(a.until(lambda: pane(a, "process tree") and a.frame("details") and a.find(A1[:8], ws_top(a), ws_top(a) + 1), 3),
        "Enter on a tree row does not show the process beside the tree")
    a.key("tab", "tab", "down")                   # listing → details → the tree; ↓ there: the next process follows
    yes(a.until(lambda: a.find(A2[:8], ws_top(a), ws_top(a) + 1) and a.frame("details"), 3), "the process shown does not follow the tree")
    a.key("esc", "esc")                           # the keys to the process, then the boxes back
    yes(a.until(lambda: pane(a, "process tree") == t0 and not a.frame("details") and pane(a, A3), 3),
        f"Esc Esc does not bring the boxes back beside the tree as it was: {pane(a, 'process tree')} vs {t0}")
    a.key("W", "u", "esc")
    x, y, _w, _h = a.window("Process tree") or (None,) * 4
    yes(x is not None, "W u does not pull the tree out into a window of its own")
    top = ws_top(a)
    a.drag((x + 3, y), (x + 8, y + 4), (a.w // 2, top + 4), (a.w // 2, top + 2))
    on_top = lambda app: (t := pane(app, "process tree")) and (t[0], t[1], t[2]) == (0, ws_top(app), app.w) and \
        (m := pane(app, MAIN)) and m[1] >= t[1] + t[3] - 2
    yes(a.until(lambda: on_top(a), 3), f"dragged onto the top band it does not dock full width: {pane(a, 'process tree')}")
    b = again(disk, a)
    a.close()
    try:
        yes(b.until(lambda: on_top(b), 3), f"a restart does not bring it back on top: {pane(b, 'process tree')}")
        b.key("W", "r", "esc")
        yes(b.until(lambda: (t := pane(b, "process tree")) and t[0] == 0 and t[1] == ws_top(b) and t[2] < b.w // 2, 3),
            f"W r does not dock it back at the left: {pane(b, 'process tree')}")
    finally:
        b.close()


def run_journey(name, make, f) -> str:
    """What went wrong, "" when nothing."""
    disk, a = Disk(), None
    try:
        a = App(disk, **make)
        f(disk, a)
        yes("Traceback" not in a.raw, "a traceback")
        return ""
    except Exception as e:
        return f"{type(e).__name__}: {e}"
    finally:
        if a is not None:
            a.close()
        disk.close()


# ---------- random play ----------
LETTERS = list("?o,vVtisHmw!afg/hjklnpGrRZWxzcdbDuMSTCOB0123456789{}[]-=+`e<> ")
NAMED = [k for k in KEYS if k not in ("focus_in", "focus_out")]


WINDOW_KEYS = [["W", "d"], ["W", "u"], ["W", "d", "esc"], ["W", "u", "esc"], ["W", "ctrl_left"], ["W", "ctrl_right"],
               ["W", "ctrl_up"], ["W", "ctrl_down"], ["W", "c"], ["W", "r", "esc"]]


def label_cells(a) -> list:
    """Cells on the names that sit on lines (a pane's, a box's, a window's title): where a label drag starts."""
    return [(a.column(y, m.start() + 3), y) for y in range(2, a.h - 3)
            for m in re.finditer(r"[─━═-]  ?[^\s─━═-]", a.line(y)) if m.start() + 3 < len(a.line(y))]


def may_quit(act, rows) -> bool:
    """Whether an action quits by design: let go over the frame's X, the q quit hint or File > Quit, or a key with that
    menu open."""
    if any("Quit" in r.replace("[Q]", "Q") for r in rows[2:]):
        return True
    if act[0] not in ("click", "double", "drag"):
        return False
    cells = act[1] if act[0] == "drag" else [act[1]]
    if act[0] == "double" and cells[0][1] == len(rows) - 2:   # the keys row: the first click may change it under the
        return True                                          # second (Esc back leaves a pane; q quit takes its place)

    def quits(x, y):
        near = rows[y][max(0, x - 8):x + 8] if 0 <= y < len(rows) else ""
        return y == 0 and x >= len(rows[0]) - 12 or y == len(rows) - 2 and (
            "quit" in near or re.search(r"\bq( q\w*)?…", near) is not None)   # (cut short: q…, q q…, q qu…)
    return quits(*cells[0]) and quits(*cells[-1])


def play(seed, steps) -> tuple[str, int]:
    """One game: what went wrong ("" when nothing) and the actions played. A game that quits by design starts again."""
    r = random.Random(seed)
    w, h = r.choice([(120, 40), (80, 24), (160, 50), (100, 30), (60, 20)])
    disk, log, a = Disk(), [], None

    def start():
        return App(disk, w, h, view=r.choice(["grid", "tree"]), theme=r.choice(["phosphor", "mono", "dracula", "terminal"]),
                   icons=r.choice(["symbols", "ascii", "emoji"]), interval=1.0)

    def wrong(what, more=""):
        return f"seed {seed} {w}x{h} step {len(log)}: {what}; last actions {log[-4:]}\n{more}", len(log)

    def clean(a):
        if a.p.returncode:
            return f"exit {a.p.returncode}"
        return "" if termios.tcgetattr(a.slave) == a.before else "the terminal is not restored"
    try:
        a = start()
        while len(log) < steps:
            k, x, y = r.random(), r.randrange(a.w), r.randrange(a.h)
            if k < .35:
                act = ("key", r.choice(NAMED + ["esc"] * 4))
            elif k < .55:
                act = ("key", r.choice(LETTERS))
            elif k < .6:
                act = ("keys", r.choice(WINDOW_KEYS))
            elif k < .72:
                act = ("click", (x, y))
            elif k < .78:
                act = ("double", (x, y))
            elif k < .86:
                act = ("drag", [(x, y)] + [(r.randrange(a.w), r.randrange(a.h)) for _ in range(r.randint(1, 4))])
            elif k < .9 and (on := label_cells(a)):    # a name on a line: tear it off, dock it, move it
                act = ("drag", [r.choice(on)] + [(r.randrange(a.w), r.randrange(a.h)) for _ in range(r.randint(1, 3))])
            elif k < .96:
                act = ("wheel", (x, y), r.random() < .5)
            elif k < .985:
                act = ("press+esc", (x, y))
            else:
                act = ("resize", *r.choice([(120, 40), (80, 24), (160, 50), (60, 20), (40, 12)]))
            log.append(act)
            t, rows = time.monotonic(), a.rows()
            if act[0] == "key":
                a.key(act[1])
            elif act[0] == "keys":
                a.key(*act[1])
            elif act[0] == "click":
                a.click(*act[1])
            elif act[0] == "double":
                a.double(*act[1])
            elif act[0] == "drag":
                a.drag(*act[1])
            elif act[0] == "wheel":
                a.wheel(*act[1], act[2])
            elif act[0] == "press+esc":
                a.press(*act[1])
                a.key("esc")
                a.release(*act[1])
            else:
                a.resize(*act[1:])
            took = time.monotonic() - t
            if may_quit(act, rows):   # it may be on its way out: a frame drawn meanwhile ends the wait for the action
                a.ended(1.5)
            if "Traceback" in a.raw:
                return wrong("a traceback", a.raw[a.raw.index("Traceback"):][-1500:])
            if a.p.poll() is not None:
                if not may_quit(act, rows) or clean(a):
                    return wrong(clean(a) or "it quit", "\n".join(rows))
                a.close()
                a = start()
                continue
            if took > 6:
                return wrong(f"{took:.1f} s for one action")
            if any(len(s) > a.w * 2 for s in a.rows()):
                return wrong("a row wider than the screen")
        for _ in range(8):
            a.key("esc")
        for _ in range(3):
            if a.p.poll() is None:
                a.send("q", False)
                a.ended(4)
        if a.p.poll() is None:
            return wrong("q does not quit", a.text())
        return (wrong(clean(a)) if clean(a) else ("", len(log)))
    except Exception as e:
        return wrong(f"{type(e).__name__}: {e}")
    finally:
        if a is not None:
            a.close()
        disk.close()


@unittest.skipUnless(sys.platform.startswith("linux"), "needs a pseudo-terminal and /proc")
class EndToEnd(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        empty = tempfile.TemporaryDirectory()
        self.addCleanup(empty.cleanup)
        path = mock.patch.dict(os.environ, {"PATH": empty.name})   # no clip.exe, code or gh
        path.start()
        self.addCleanup(path.stop)

    def test_the_journeys(self):
        with ThreadPoolExecutor(4) as pool:
            got = list(pool.map(lambda j: run_journey(*j), JOURNEYS))
        for (name, _make, _f), wrong in zip(JOURNEYS, got):
            with self.subTest(journey=name):
                self.assertEqual(wrong, "")

    def test_random_play(self):
        seeds, steps = (int(n) for n in os.environ.get("SPYRIG_RANDOM", "6x80").split("x"))
        with ThreadPoolExecutor(4) as pool:
            got = list(pool.map(lambda n: play(n, steps), range(100, 100 + seeds)))
        for n, (wrong, _steps) in enumerate(got):
            with self.subTest(seed=100 + n):
                self.assertEqual(wrong, "")
        if "SPYRIG_RANDOM" in os.environ:
            print(f"\nrandom play: {sum(s for _, s in got)} actions in {seeds} games, {sum(bool(w) for w, _ in got)} faults")


if __name__ == "__main__":
    unittest.main()
