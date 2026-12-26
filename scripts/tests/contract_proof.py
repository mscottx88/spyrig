"""The window contract proof (E02): every window kind against every capability C1 to C15, by each way the contract
lists for it (mouse, keys, menu), each cell on its own fresh app in a real pseudo-terminal (pty_app). A cell acts as a
user would and is judged from the screen and from the app's window state, which the app writes to the file named by
SPYRIG_STATE (Dashboard.window_state). The contract itself is the epic's window-contract.md; this file holds its
kinds, capabilities and ways, and EXPECTED, the gaps still open, each pinned to the reason its cell fails.

Run alone: python3 contract_proof.py [kind, capability or kind/capability…] prints the report and every failure
(SPYRIG_CONTRACT=all: every look; SPYRIG_SCREENS=1: each failure's screens too)."""
import json, os, re, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pty_app import AGENTS, App, Disk, sid
from test_interactions import DIALOGS, frame_button, listed, menu_title, same, yes

A1, A2, A3 = AGENTS
MAIN = "main session"
SESSION_TITLE = "prompt of session 0"
PROC = f"proc:{sid(0)}:"   # a process window's id: this, then its process's ("main", an agent's)
# The looks (C16): 160x45 phosphor by default; SPYRIG_CONTRACT=all adds 78x24 and 46 columns, and mono and terminal
LOOKS = ((160, 45, "phosphor", "symbols"), (78, 24, "phosphor", "symbols"), (46, 24, "phosphor", "symbols"),
         (160, 45, "mono", "ascii"), (160, 45, "terminal", "symbols"))
CAPS = ("C1", "C1b", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10", "C11", "C12", "C13", "C14", "C15")
# The ways the contract's table lists for each capability (a "—" there: no cell)
WAYS = {"C1": "mouse keys menu", "C1b": "mouse keys menu", "C2": "mouse keys", "C3": "mouse keys", "C4": "mouse keys menu",
        "C5": "mouse keys menu", "C6": "mouse keys menu", "C7": "mouse keys menu", "C8": "mouse keys menu",
        "C9": "mouse keys menu", "C10": "mouse keys menu", "C11": "mouse keys menu", "C12": "keys", "C13": "keys",
        "C14": "keys menu", "C15": "mouse"}
SHIFT = {"left": "\x1b[1;2D", "right": "\x1b[1;2C", "up": "\x1b[1;2A", "down": "\x1b[1;2B"}
OTHER = "waits"   # the second window a cell needs beside the session's window or a box: the waiting list (small, floating)


class Skip(Exception):
    """A cell the contract says a kind does not have; the reason names the contract's rule."""


# ---------- the kinds (contract section 2) ----------
class Kind:
    """A window kind: how a cell brings it on screen and finds it again. `wid`: its id in the window state; `name`: its
    title on screen; `entry`: its name in the window list and the menus; `role`: session, pane (a box of the session's
    window), part (a part of another window with parts, `home`: that window's id: a process window's listing), member
    (docked into another window, `home`: its group's host when that is not the session's window), window (one of its
    own) or dialog; `reopen`: the keys that open it again after a close (none: its entry in the window list, D4);
    `item`: its name in View > Panes when it is not `entry`; `lone`: it runs on LoneDisk (the session's one box), so
    the window that takes the keys away from it is the waiting list; `out`: a member that takes a place of its own out
    of its group, so it is moved and snapped as a window is (W Ctrl+←, Window > Dock the window left)."""

    def __init__(self, label, wid, name, entry, role, view="grid", keys=(), reopen=(), bring=None, lines=False,
                 home=None, item=None, lone=False, out=False):
        self.label, self.wid, self.name, self.entry, self.role = label, wid, name, entry, role
        self.view, self.keys, self.reopen, self._bring, self.lines = view, keys, reopen, bring, lines
        self.home, self.item, self.lone, self.out = home, item, lone, out

    def bring(self, c):
        c.a.key(*self.keys)
        if self._bring:
            self._bring(c)


def select_a1(c):
    c.a.click(*c.grab(wid=A1, name=A1))
    time.sleep(.5)   # (a press on it at once would make the click a double-click)


def pull_out_a1(c):
    select_a1(c)
    c.a.key("W", "u", "esc")


def select_main(c):
    """The session's one box (LoneDisk) chosen: a click on its label, on the session window's title line."""
    c.a.click(*c.grab(wid="main", name=MAIN))
    time.sleep(.5)


def select_part(c):
    """A part chosen in its window: a click on its label (the window commands act on it then, not on its window)."""
    c.a.click(*c.grab())
    time.sleep(.5)


def select_details(c):
    """Info's details given the keys: a click on them."""
    c.a.click(*c.spot())
    time.sleep(.5)


_DIALOG = {  # DIALOGS' name: (window state id, the contract's name, window list entry)
    "help": ("help", "help", "help"), "settings": ("settings", "settings", "settings"), "info": ("info", "info", "info"),
    "waits": ("waits", "waiting list", "waiting"), "sessions": ("picker", "sessions", "sessions"),
    "overview": ("overview", "live sessions", "overview"), "history": ("timeline", "history", "history"),
    "viewer": ("viewer", "transcript viewer", "file")}
KINDS = [Kind("session window", "session", SESSION_TITLE, MAIN, "session"),
         Kind("box", A1, A1, A1, "pane", bring=select_a1, lines=True),
         Kind("box pulled out", f"session/{A1}", A1, A1, "window", bring=pull_out_a1, lines=True),
         Kind("process tree", "tree", "Process tree", "Process tree", "member", view="tree", reopen=("v",), lines=True),
         Kind("process window", PROC + "main", MAIN, MAIN, "window", keys=("enter",), reopen=("enter",))] + \
        [Kind(_DIALOG[n][1], _DIALOG[n][0], DIALOGS[n][1], _DIALOG[n][2], "dialog", keys=(DIALOGS[n][0],),
              reopen=(DIALOGS[n][0],), lines=n == "sessions") for n in DIALOGS] + \
        [Kind("listing", PROC + "main/list", "listing", MAIN, "part", keys=("enter",), reopen=("enter",), bring=select_part,
              lines=True, home=PROC + "main", item="listing"),
         Kind("box alone on its page", "main", MAIN, MAIN, "pane", bring=select_main, lines=True, lone=True),
         Kind("info's task list", "info", DIALOGS["info"][1], "info", "dialog", keys=("i",), reopen=("i",)),
         Kind("info's details", "info:details", " details ", "details", "member", keys=("i",), bring=select_details,
              lines=True, home="info", out=True)]
BY_LABEL = {k.label: k for k in KINDS}
BG = "bq1x2y3z4"   # the background command RowsDisk adds: info's row


def ago(sec):
    return (datetime.now(timezone.utc) - timedelta(seconds=sec)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


class RowsDisk(Disk):
    """Disk, and a row for each dialog that lists one only when there is something to list: a background command in
    the first session (info's tasks) and a permission it waits on (the waiting list). Only their C1b cells run on it,
    so every other cell sees the plain Disk."""

    def __init__(self):
        super().__init__()
        out = self.session / "tasks" / f"{BG}.output"
        out.write_text("".join(f"build line {n}\n" for n in range(30)))
        said = (f"Command running in background with ID: {BG}. Output is being written to: {out}. You will be notified "
                "when it completes.")
        rows = [{"type": "assistant", "timestamp": ago(30), "cwd": "/work/demo", "message": {"role": "assistant", "content": [
                    {"type": "tool_use", "id": "toolu_bg1", "name": "Bash",
                     "input": {"command": "make build", "run_in_background": True, "description": "build it"}}]}},
                {"type": "user", "timestamp": ago(29), "cwd": "/work/demo", "message": {"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": "toolu_bg1", "content": said}]}}]
        with self.agents[0].open("a") as f:
            f.write("".join(json.dumps(r) + "\n" for r in rows))
        events = self.root / "events"
        events.mkdir(exist_ok=True)
        (events / f"{sid(0)}.jsonl").write_text(json.dumps(
            {"ts": ago(5), "event": "Notification", "session_id": sid(0), "notification_type": "permission_prompt",
             "message": "Claude needs your permission to use Bash"}) + "\n")


ON_ROWS = {("info", "C1b"), ("waiting list", "C1b"), ("info's task list", "C1b"), ("info's details", "C1b")}   # RowsDisk's


class LoneDisk(Disk):
    """Disk with no agents: the first session's one box (its main session) alone on its page."""

    def __init__(self):
        super().__init__()
        for f in self.agents[1:]:
            f.unlink()
        for f in (self.session / "tasks").iterdir():
            f.unlink()
        self.agents = self.agents[:1]


# ---------- one cell: its app, and the window state it reads (SPYRIG_STATE) ----------
class Cell:
    def __init__(self, a, kind, path):
        self.a, self.k, self.path = a, kind, path
        self.before = ""

    def mark(self):
        """The screen before the action a check judges (its own setup done): the failure's "before"."""
        self.a.settle()
        self.before = self.a.text()

    def st(self) -> dict:
        """The window state after the app has drawn what it was sent."""
        self.a.settle()
        for _ in range(20):
            try:
                return json.loads(Path(self.path).read_text())
            except (OSError, ValueError):
                time.sleep(.05)
        raise AssertionError("no window state written")

    def entry(self, st=None, wid=None) -> dict | None:
        """A window or pane in the state (default: the kind's; a box torn off: its part window's): {"state", "rect"
        (the workspace's), "member" (its group's host), "home" (a part's window, while it is at home there), …}; None:
        not there."""
        st = st or self.st()
        ids = [wid] if wid else [self.k.wid] + ([f"session/{self.k.wid}"] if self.k.role == "pane" else [])
        for i in ids:
            for w in st["windows"]:
                if w["on"] == i or i in w["panes"]:
                    return {**w, "pane": i, "member": None}
            for p in st["panes"] + st.get("parts", []):
                if p["pane"] == i:
                    return p
        return None

    def rect(self, st=None, wid=None):
        e = self.entry(st, wid)
        return tuple(e["rect"]) if e and e.get("rect") else None

    def shown(self, st=None) -> bool:
        e = self.entry(st)
        return bool(e) and e["state"] not in ("closed", "min") and e.get("rect") is not None

    def keys_on(self, st=None) -> bool:
        st = st or self.st()
        wid = (self.entry(st) or {}).get("pane", self.k.wid)
        if self.k.role == "session":
            return st["front"] == ""
        if self.k.role == "pane" and wid == self.k.wid:
            return st["front"] == "" and st["keys"] == wid
        return st["front"] == wid or st["keys"] == wid or st["keys"].startswith(wid + "/")

    def full(self, st=None) -> tuple:
        st = st or self.st()
        return 0, 0, self.a.w, st["ws"][1]

    def maxed(self, st=None) -> bool:
        st = st or self.st()
        e = self.entry(st)
        return bool(e) and (e["state"] == "max" or e.get("rect") is not None and tuple(e["rect"]) == self.full(st))

    def screen(self, r, st=None):
        """A workspace rect on the screen."""
        st = st or self.st()
        return r[0], r[1] + st["ws"][0], r[2], r[3]

    def grab(self, st=None, wid=None, name=None):
        """A cell on a window's title (default: the kind's; its name on its top line), for a drag or a click."""
        st = st or self.st()
        r = self.rect(st, wid)
        yes(r, f"{wid or self.k.label} is not on screen")
        x, y, w, _h = self.screen(r, st)
        name = name or (self.k.name if wid is None else None)
        at = self.a.find(name, y, y + 1) if name else None
        if at and x <= at[0] < x + w:
            return at[0] + 1, y
        return x + 4, y

    def spot(self, st=None):
        """A cell inside the kind, off its lines and title, that no other window covers."""
        st = st or self.st()
        x, y, w, h = self.screen(self.rect(st), st)
        cover = [self.screen(o["rect"], st) for o in st["windows"] if o.get("rect")
                 and o["on"] not in ("session", self.k.wid, self.k.home) and o["state"] not in ("min", "closed")]
        cover += [self.screen(p["rect"], st) for p in st["panes"] if p.get("member") == self.k.wid and p.get("rect")
                  and p["state"] not in ("min", "closed")]   # (a window docked into it: info's details under its list)
        for dy in (h // 2, h // 3, 2 * h // 3, 1, h - 2):
            for dx in (w // 2, w // 4, 3 * w // 4, 2, w - 3):
                px, py = x + max(1, min(w - 2, dx)), y + max(1, min(h - 2, dy))
                if not any(cx <= px < cx + cw and cy <= py < cy + ch for cx, cy, cw, ch in cover):
                    return px, py
        raise AssertionError(f"nothing of {self.k.label} shows")

    def middle_of(self, wid, st=None):
        """The middle of another window or pane: a drop there is on no edge band."""
        st = st or self.st()
        r = self.rect(st, wid)
        yes(r, f"{wid} is not on screen")
        x, y, w, h = self.screen(r, st)
        return x + w // 2, y + h // 2


def menu_item(a, what, x0=0, last=False, x1=None):
    """A cell on an item of the open menu or submenu (its label right of the menu's line, a check or a mark between),
    from column x0 (a submenu's) up to x1; the last such item, or the first. A menu taller than the screen is scrolled to
    it by its ▼ border, as a user would."""
    def look():
        found = []
        for y in range(2, a.h):
            line = re.sub(r"\[(\w)\]", r"\1", a.line(y))
            for m in re.finditer(r"[│|] [^│|]{0,5}?" + re.escape(what) + r"(\s|$)", line):
                if m.start() == 0 and y == a.h - 3:   # (the frame's line on the window list's row, not a menu's)
                    continue
                x = a.column(y, m.start() + m.group(0).index(what[0]))
                if x0 <= x < (a.w if x1 is None else x1):
                    found.append((x + 1, y))
        return found
    found = look()
    for _ in range(30):
        more = [(x, y) for y in range(a.h - 1, 2, -1) for x in [a.line(y).find("▼")] if x >= 0]
        if found or not more:
            break
        a.click(a.column(more[0][1], more[0][0]), more[0][1])
        found = look()
    yes(found, f"no menu item {what}")
    return found[-1] if last else found[0]


def win_menu(a, *path):
    """Window > path…, by the mouse."""
    a.click(*menu_title(a, "Window"))
    for what in path:
        a.click(*menu_item(a, what))


def panes_menu(a, entry, what, last=False):
    """View > Panes > the entry (the last of that name: a process window's, after its box's) > what: a pane's own
    menu path."""
    a.click(*menu_title(a, "View"))
    at = menu_item(a, "Panes")
    a.click(*at)
    at = menu_item(a, entry, at[0] + 8, last, at[0] + 8 + 34)   # (the submenu's width: never the window list beyond)
    a.click(*at)
    a.click(*menu_item(a, what, at[0] + len(entry)))


def window_list(c, entry=None):
    """An entry in the window list (default: the kind's; a process window's is the last, after its box's: a listing's
    too, its window's)."""
    a, name = c.a, entry or c.k.entry
    row = a.line(a.h - 3)
    i = row.rfind(name[:10]) if entry is None and c.k.role in ("window", "part") and name == MAIN else row.find(name[:10])
    if i < 0:
        return listed(a, name)
    return a.column(a.h - 3, i) + 1, a.h - 3


def away(c):
    """The keys to another window, the kind left open: A2's entry in the window list, or for the session's window (and a
    box alone, LoneDisk: there is no A2) the waiting list opened over it."""
    a = c.a
    if c.k.role == "session" or c.k.lone:
        a.key(DIALOGS[OTHER][0])
    else:
        a.click(*window_list(c, A2))
    st = c.st()
    yes(not c.keys_on(st), f"the keys stayed on {c.k.label}")
    yes(c.shown(st), f"{c.k.label} closed when the keys went to another window")
    return st


def other(c):
    """The second window for the session's window or a box: the waiting list, floating; its id. A part of info: by
    Tools > Waiting on you (info floating ignores a key it does not use, D2)."""
    if c.k.home == "info":
        c.a.click(*menu_title(c.a, "Tools"))
        dots = "..." if "aiting on you..." in c.a.text() else "…"   # (the ascii icons draw … as ...)
        c.a.click(*menu_item(c.a, "Waiting on you" + dots))
    else:
        c.a.key(DIALOGS[OTHER][0])
    yes(c.rect(None, OTHER), "the waiting list did not open")
    return OTHER


def focus(c):
    """The keys to the kind, by its entry in the window list (a click there on the window with the keys minimizes
    it: none then; a click on a title would close a floating dialog, D2)."""
    if not c.keys_on():
        c.a.click(*window_list(c, MAIN if c.k.role == "session" else None))
        yes(c.keys_on(), f"its entry in the window list did not give {c.k.label} the keys")


def toggled(c, before, what):
    st = c.st()
    yes(c.maxed(st) != before, f"{what} did not {'restore' if before else 'maximize'} it: {c.entry(st)}")
    return st


def elsewhere(c, st):
    """The middle of another box than the kind (a drop there is on no edge band: the kind floats there): main's, or
    A2's for main; with none on screen (LoneDisk), the kind's own middle."""
    other_ = "main" if c.k.wid != "main" else A2
    return c.middle_of(other_ if c.rect(st, other_) else None, st)


def docked_to(c, st):
    """The window the kind is docked into (its group's host), else None."""
    e = c.entry(st)
    if e and e.get("member"):
        return e["member"]
    return next((w["on"] for w in st["windows"] if e and e["pane"] in w["members"]), None)


# ---------- the capabilities (contract section 3): each way acts, then judges ----------
def outside(c, st):
    """A cell of the session's window that the kind does not cover."""
    x, y, w, h = c.screen(c.rect(st), st)
    top = st["ws"][0]
    for py in range(top + 2, top + st["ws"][1] - 1):
        for px in (1, c.a.w - 2, 4, c.a.w - 5):
            if not (x <= px < x + w and y <= py < y + h):
                return px, py
    raise AssertionError(f"{c.k.label} covers the whole session window")


def c1(c, way):
    a = c.a
    if way == "mouse" and c.k.role == "dialog":   # a click on the window behind takes the keys; the dialog stays (D2)
        c.mark()
        a.click(*outside(c, c.st()))
        st = c.st()
        yes(c.shown(st), f"a click outside {c.k.label} closed it")
        yes(not c.keys_on(st), f"a click outside {c.k.label} left it the keys")
    else:
        away(c)
        c.mark()
    if way == "mouse":
        a.click(*c.spot())
    elif way == "keys":
        for _ in range(10):
            if c.keys_on():
                break
            a.key("tab")
    else:
        a.click(*window_list(c, MAIN if c.k.role == "session" else None))
    st = c.st()
    yes(c.shown(st), f"{c.k.label} is not on screen")
    yes(c.keys_on(st), f"{c.k.label} does not have the keys: keys {st['keys']!r}, front {st['front']!r}")


def opened_process(st, who):
    return any(w["on"].startswith(PROC + who) or any(p.startswith(PROC + who) for p in w["panes"] + w["members"])
               for w in st["windows"]) or any(p["pane"].startswith(PROC + who) for p in st["panes"])


# C1b on a dialog: (a text on the row to choose, what choosing it does, judged on the window state and the screen). The
# session window's lines are its boxes', and help and the transcript viewer have no rows: their cells skip (contract
# section 6). Settings' Enter changes the row's value (its one exception to the lists' model).
ROWS = {
    "sessions": ("dead", "the sessions did not close on the choice, or the session was not chosen"),
    "live sessions": ("00000000", "the live sessions did not close on the choice"),
    "waiting list": ("permission", "the waiting list did not jump to the process waiting"),
    "info": (BG, "info did not open the task's window"),
    "info's task list": (BG, "info did not open the task's window"),
    "info's details": ("build line", "info's details did not open the task's window"),
    "history": ("agent started", "history did not open the row's process"),
    "settings": ("Wrap details", "the setting did not change"),
}


def row_of(c, st):
    """A cell on a row to choose: a dialog's (ROWS), a tree row for a1, else a line near the kind's bottom."""
    a, k = c.a, c.k
    x, y, w, h = c.screen(c.rect(st), st)
    want = ROWS[k.label][0] if k.label in ROWS else A1[:2] if k.role == "member" else None
    if want is None:
        return x + 12, y + h - 3
    r = next((y2 for y2 in range(y + 1, y + h - 1) if want in a.line(y2)[x:x + w]), None)
    yes(r, f"no row of {k.label} shows {want!r}")
    return x + 1 + (a.line(r)[x:x + w].find(want) if k.role == "member" else 5), r


def chosen(c, st, was, picked):
    """Whether choosing the row at `picked` did what the kind's rows do (ROWS); `was`: the state before the choice."""
    a, k = c.a, c.k
    if k.label == "sessions":
        n = re.search(r"\b(\d{8})\b", picked)
        return not c.shown(st) and bool(n) and bool(a.find(f"prompt of session {int(n.group(1))}", 0, 3))
    if k.label == "live sessions":
        return not c.shown(st) and st["front"] == ""
    if k.label == "waiting list":
        return not c.shown(st) and st["keys"] == "main"
    if k.label in ("info", "info's task list", "info's details"):
        return opened_process(st, BG)
    if k.label == "history":
        return opened_process(st, A1[:2]) or st["keys"] == A1
    if k.label == "settings":   # (the row's own columns: a window behind may change on the same line)
        x, _y, w, _h = c.screen(c.rect(st), st)
        return c.shown(st) and c.keys_on(st) and a.line(c.row_at)[x:x + w] != picked[x:x + w]
    if k.wid.startswith(PROC):   # a line of a process window opens beside it, the window staying (E01: its details)
        return c.shown(st) and len([w for w in st["windows"] if w["state"] != "closed"]) > \
            len([w for w in was["windows"] if w["state"] != "closed"])
    return opened_process(st, "main" if k.wid == "main" else A1[:2])


def c1b(c, way):
    a, k = c.a, c.k
    if k.role == "session":
        raise Skip("C1b: the session window's lines are its boxes' (contract section 6)")
    if k.label in ("help", "transcript viewer"):
        raise Skip(f"C1b: {k.label} has no rows that open (contract section 6)")
    st = c.st()
    at = row_of(c, st)
    c.mark()
    a.click(*at)
    st = c.st()
    yes(c.shown(st), f"a click on a row closed {k.label}")
    yes(c.keys_on(st), f"a click on a row does not give {k.label} the keys")
    time.sleep(.5)   # (the choice is not a double-click with the click that selected)
    c.row_at, picked = at[1], a.line(at[1])
    if way == "mouse":
        a.double(*at)
    elif way == "keys":
        a.key("enter")
    else:   # Process > Open: the app's Process menu calls it Zoom
        a.click(*menu_title(a, "Process"))
        a.click(*menu_item(a, "Zoom"))
    now = c.st()
    yes(chosen(c, now, st, picked), ROWS[k.label][1] if k.label in ROWS else
        f"a row of {k.label} did not open: keys {now['keys']!r}, front {now['front']!r}")


def c2(c, way):
    a, k = c.a, c.k
    st = c.st()
    was = c.rect(st)
    yes(was, f"{k.label} is not on screen")
    if way == "mouse":
        x, y = c.grab(st)
        full, maxed = c.full(st), c.maxed(st)
        if k.role in ("pane", "member", "part"):   # dropped in the middle of another pane (no edge band) it floats there
            to = elsewhere(c, st)
        elif maxed:                        # (it comes off maximized, under the pointer)
            to = (x + 8, y + 4)
        else:                              # as far as the area lets it go, up to 8 columns and 4 rows
            right, below = full[2] - was[0] - was[2], full[3] - was[1] - was[3]
            to = (x + (min(8, right) if right >= was[0] else -min(8, was[0])), y + min(4, below))
        a.drag((x, y), (x + (1 if to[0] >= x else -1), y + (1 if to[1] > y else 0)), to)
        st = c.st()
        r = c.rect(st)
        yes(r and c.shown(st), f"{k.label} is gone after the drag")
        if k.role in ("pane", "member", "part") or maxed:
            yes(r[1] + st["ws"][0] == to[1], f"its title is not where it was dropped: {was} -> {r}, dropped on row {to[1]}")
        else:
            same(r, (was[0] + to[0] - x, was[1] + to[1] - y, was[2], was[3]), f"dragged by {(to[0] - x, to[1] - y)}")
    else:
        a.key("W", "down", "left", "esc")
        st = c.st()
        r = c.rect(st)
        yes(r and c.shown(st), f"{k.label} is gone")
        yes(r != was and (r[1] > was[1] or r[0] < was[0]), f"W then arrows did not move it: {was} -> {r}")


def border_drag(c, st, n=4):
    """A border of the kind dragged n cells inward: the bottom right corner where it is not on the workspace's edge,
    else a side that is not."""
    a = c.a
    x, y, w, h = c.screen(c.rect(st), st)
    bottom = st["ws"][0] + st["ws"][1] - 1
    right, low = x + w - 1, y + h - 1
    if right < a.w - 1 and low < bottom:
        pts = ((right, low), (right - n // 2, low - 1), (right - n, low - 2))
    elif right < a.w - 1:
        pts = ((right, y + h // 2), (right - n // 2, y + h // 2), (right - n, y + h // 2))
    elif low < bottom:
        pts = ((x + w // 2, low), (x + w // 2, low - 1), (x + w // 2, low - 2))
    elif x > 0:
        pts = ((x, y + h // 2), (x + n // 2, y + h // 2), (x + n, y + h // 2))
    else:
        raise AssertionError(f"no border of {c.k.label} to drag: {c.rect(st)}")
    a.drag(*pts)


def c3(c, way):
    a, k = c.a, c.k
    st = c.st()
    # maximized, a window has no border to drag: restored first (a box alone filling the workspace: its window)
    if c.maxed(st) and (k.role not in ("pane", "member", "part") or c.rect(st) == c.full(st)):
        a.click(*a.button(k.name, "max")) if way == "mouse" else a.key("W", "x", "esc")
        st = c.st()
        yes(not c.maxed(st), "it did not restore to be resized")
        c.mark()
    was = c.rect(st)
    yes(was, f"{k.label} is not on screen")
    if way == "mouse":
        border_drag(c, st)
    else:
        a.key("W", SHIFT["left"], SHIFT["up"], "esc")
    st = c.st()
    r = c.rect(st)
    yes(r and c.shown(st), f"{k.label} is gone")
    yes(r[2:] != was[2:], f"its size did not change: {was} -> {r}")


def c4(c, way):
    a, k = c.a, c.k
    st = c.st()
    before, was = c.maxed(st), c.rect(st)
    pane = k.role in ("pane", "member", "part")   # Ctrl+↑ ↓ act on the pane with the keys (the contract's keys for C4)

    def act(n):
        if way == "mouse":   # its □ or ❐; a pane has none (a group's are the group's): its title double-clicked
            try:
                at = None if pane else a.button(k.name, "max")
            except (AssertionError, TypeError):
                at = None
            a.click(*at) if at else a.double(*c.grab())
        elif way == "keys":
            # (a pane that fills the workspace, a box alone there, is maximized: ↓ restores it first, then ↑)
            a.key(("ctrl_down" if n != before else "ctrl_up") if pane else "W", *(() if pane else ("x", "esc")))
        else:
            win_menu(a, "Maximize or restore")
    act(0)
    toggled(c, before, way)
    time.sleep(.5)   # (two clicks in a row on one cell are a double-click)
    act(1)
    same(c.rect(), was, "maximized and restored, it is not where it was")


def c5(c, way):
    a, k = c.a, c.k
    st = c.st()
    was = c.rect(st)
    pane = k.role in ("pane", "member", "part")
    if way == "mouse":
        if pane:
            a.click(*window_list(c))   # (its entry, the kind with the keys: a click minimizes it)
        else:
            a.click(*a.button(k.name, "min"))
    elif way == "keys":   # W m, and Window > Minimize, for every kind (the contract's row)
        a.key("W", "m", "esc")
    else:
        win_menu(a, "Minimize")
    st = c.st()
    e = c.entry(st)
    yes(e and (e["state"] == "min" or not c.shown(st)), f"{k.label} is not minimized: {e}")
    time.sleep(.5)
    a.click(*window_list(c, MAIN if k.role == "session" else None))
    st = c.st()
    yes(c.shown(st), "the window list did not restore it")
    same(c.rect(st), was, "restored, it is not where it was")


def c6(c, way):
    a, k = c.a, c.k
    if k.role == "session":
        raise Skip("D1: the session window has no ✕; q quits")
    if way == "mouse":
        a.click(*a.button(k.name, "close"))
    elif way == "keys":
        a.key("W", "w", "esc")
    elif k.role in ("pane", "member", "part"):
        panes_menu(a, k.item or k.entry, "Close")
    else:
        win_menu(a, "Close")
    st = c.st()
    e = c.entry(st)
    yes(e is None or e["state"] == "closed", f"{k.label} is not closed: {e}")
    if k.reopen:
        a.key(*k.reopen)
    else:   # D4: a closed box comes back from its entry in the window list
        a.click(*window_list(c))
    yes(c.shown(), f"{k.label} did not open again")
    if k.role == "dialog":   # docked, then closed the same way, it opens again where it was (G4)
        a.key("ctrl_left")
        st = c.st()
        docked = (c.entry(st) or {}).get("state"), c.rect(st)
        if way == "mouse":
            a.click(*a.button(k.name, "close"))
        elif way == "keys":
            a.key("W", "w", "esc")
        else:
            win_menu(a, "Close")
        yes(not c.shown(), f"{k.label} docked is not closed")
        a.key(*k.reopen)
        st = c.st()
        same(((c.entry(st) or {}).get("state"), c.rect(st)), docked, "closed docked, it did not open again where it was")


def c7(c, way):
    a, k = c.a, c.k
    st = c.st()
    whole = k.role in ("session", "window") or k.out   # (the menu's item for a pane or dialog: Dock left)
    if way == "mouse":
        x, y = c.grab(st)
        a.drag((x, y), (x + 1, y + 2), (2, a.h // 2), (0, a.h // 2))
    elif way == "keys":   # W Ctrl+←, for every kind (the contract's row)
        a.key("W", "ctrl_left", "esc")
    else:
        win_menu(a, "Dock the window left" if whole else "Dock left")
    st = c.st()
    r = c.rect(st)
    yes(r and c.shown(st), f"{k.label} is gone")
    full = c.full(st)
    yes(r[0] == 0 and r[2] < full[2] and r[3] >= full[3] - 1, f"not snapped to the left edge: {r}")


def c8(c, way):
    a, k = c.a, c.k
    st = c.st()
    if k.role in ("session", "pane", "part"):
        host = other(c)
    else:
        host = k.home or "session"   # (a member: back into its home, the window it was docked into)
        if k.role == "member":   # out first (to the middle of a box), then docked back
            a.drag(c.grab(st), (c.grab(st)[0] + 2, c.grab(st)[1] + 2), c.middle_of("main", st))
            yes(docked_to(c, c.st()) is None, f"{k.label} did not come out to be docked again")
    st = c.st()
    c.mark()
    if way == "mouse":
        x, y = c.grab(st)
        hx, hy, hw, hh = c.screen(c.rect(st, host), st)
        band = (hx + hw - 2, hy + hh // 2) if host == "session" else (hx + 1, hy + hh // 2)
        a.drag((x, y), (x + 1, y + 2), (band[0] + (-2 if host == "session" else 2), band[1]), band)
    else:
        focus(c)
        if way == "keys":
            a.key("W", "d", "esc")
        else:
            win_menu(a, "Dock into the previous window")
    st = c.st()
    together = docked_to(c, st) == host or any(w["on"] == (c.entry(st) or {}).get("pane") and host in w["members"]
                                              for w in st["windows"])
    yes(together, f"{k.label} is not docked into {host}: {st['windows']}")


def c9(c, way):
    a, k = c.a, c.k
    if k.role == "session":
        raise Skip("the session window hosts every group: nothing to pull it out of (C9)")
    if k.role in ("dialog", "window"):   # docked first, into the session's window
        a.key("W", "d", "esc")
        yes(docked_to(c, c.st()) == "session", f"{k.label} did not dock into the session window to be pulled out")
    st = c.st()
    c.mark()
    if way == "mouse":
        x, y = c.grab(st)
        to = elsewhere(c, st) if k.role in ("pane", "part") else c.middle_of(A2, st)
        a.drag((x, y), (x + 2, y + 3), (to[0] + 2, to[1]), to)
    elif way == "keys":
        focus(c) if k.role in ("pane", "part") else None
        a.key("W", "u", "esc")
    else:
        panes_menu(a, k.item or k.entry, "Undock", last=k.role == "window")
    st = c.st()
    e = c.entry(st)
    alone = e and e.get("rect") and docked_to(c, st) is None and not e.get("home") and \
        (k.role != "pane" or e["pane"] == f"session/{k.wid}")
    yes(alone, f"{k.label} is not a window of its own: {e}")


def c10(c, way):
    a, k = c.a, c.k
    st = c.st()
    target = other(c) if k.role in ("session", "pane", "part") else "session"
    if k.role == "member":   # out first
        a.drag(c.grab(st), (c.grab(st)[0] + 2, c.grab(st)[1] + 2), c.middle_of("main", st))
    if k.role in ("pane", "part"):   # a box (or a listing) stacks as its own window
        focus(c)
        a.key("W", "u", "esc")
    if k.role == "part" and way == "mouse":   # (its window, maximized, came in front of the waiting list: it is
        a.click(*window_list(c, _DIALOG[OTHER][2]))   # brought back to be seen)
    st = c.st()
    c.mark()
    if way == "mouse":
        src = c.grab(st)
        to = c.grab(st, target, SESSION_TITLE if target == "session" else DIALOGS[OTHER][1].strip())
        a.drag(src, (src[0] + 1, src[1] + 2), (to[0], to[1] + 1), to)
    else:
        focus(c)
        if way == "keys":
            a.key("W", "s", "esc")
        else:
            win_menu(a, "Stack")
    st = c.st()
    mine = (c.entry(st) or {}).get("pane", k.wid)
    w = next((w for w in st["windows"] if mine in w["panes"]), None)
    yes(w and target in w["panes"], f"{k.label} is not a tab beside {target}: {st['windows']}")
    if way != "mouse":
        if way == "keys":
            a.key("W", "e", "esc")
        else:
            win_menu(a, "Unstack")
        st = c.st()
        w = next((w for w in st["windows"] if mine in w["panes"]), None)
        yes(w and target not in w["panes"], f"{k.label} did not unstack: {st['windows']}")


def c11(c, way):
    a, k = c.a, c.k
    if k.role in ("session", "pane", "member", "part"):   # beside a second window
        other(c)
        focus(c)
    st = c.st()
    c.mark()
    was = c.rect(st)
    if way == "mouse":   # the title held on the workspace's top row opens the layouts bar: its first layout's left zone
        x, y = c.grab(st)
        top = st["ws"][0]
        a.drag((x, y), (x, y + 2), (a.w // 2, top + 2), (a.w // 2, top), drop=False)
        row = a.line(top + 1)
        x0 = next((i for i in range(a.w) if row[i:i + 1] in ("┌", "╭", "+", "┏", "╔") and i > 2), None)
        yes(x0 is not None, "the layouts bar did not open")
        a.move(x0 + 3, top + 3)
        a.release(x0 + 3, top + 3)
    elif way == "keys":
        a.key("W", "v", "esc")
    else:
        win_menu(a, "Columns")
    st = c.st()
    r = c.rect(st)
    yes(r and c.shown(st) and r != was, f"the arrangement did not move {k.label}: {was} -> {r}")
    if way == "keys":
        a.key("W", "z", "esc")
        same(c.rect(), was, "z did not undo the arrangement")


def others(st, k):
    return sorted((w["on"], w["state"], w["rect"]) for w in st["windows"] if w["on"] != k.wid) + \
        sorted((p["pane"], p["state"], p["rect"]) for p in st["panes"] if p["pane"] != k.wid and not p["pane"].startswith(k.wid + "/"))


def c12(c, way):
    a, k = c.a, c.k
    st = c.st()
    yes(c.keys_on(st), f"{k.label} does not have the keys after it opened")
    if k.role in ("session", "pane"):   # its keys are its boxes': ↓ moves among them, and the keys stay in the window
        was = [(w["on"], w["state"], w["rect"]) for w in st["windows"]]
        a.key("down")
        st = c.st()
        same(st["front"], "", "↓ took the keys out of the session window")
        same([(w["on"], w["state"], w["rect"]) for w in st["windows"]], was, "↓ changed a window")
        return
    was = others(st, k)
    a.key("down")
    st = c.st()
    yes(c.keys_on(st), f"↓ took the keys from {k.label}: {st['keys']!r}")
    if k.label == "sessions":   # the owner's skip (contract section 6): ↓ previews the highlighted session behind it
        a.key("esc")
        st = c.st()
        yes(not c.keys_on(st), f"Esc did not give the keys back to the window behind: keys {st['keys']!r}")
        raise Skip("C12: the sessions list previews the highlighted session in the session window (owner's skip)")
    if k.role != "member":   # (the tree's selection is the boxes' too)
        same(others(st, k), was, "↓ changed another window")
    if k.role in ("window", "part"):   # G5: v, which the session window uses, from a window of its own
        a.key("v")
        st = c.st()
        same(others(st, k), was, "v changed another window")
    a.key("esc")
    st = c.st()
    yes(not c.keys_on(st), f"Esc did not give the keys back to the window behind: keys {st['keys']!r}")


def change(c):
    """The kind moved away from its default place: docked left (a box in its window), or for the tree its border
    dragged. Returns its state and rect."""
    a, k = c.a, c.k
    if k.role == "member" and not k.out:
        border_drag(c, c.st())
    elif k.role in ("pane", "dialog", "part"):
        a.key("ctrl_left")
    else:
        a.key("W", "ctrl_left", "esc")
        if "a layouts" in a.line(a.h - 2):   # (that Esc closed the offer to fill beside it: window mode is still on)
            a.key("esc")
    st = c.st()
    yes(c.rect(st), f"{k.label} is not on screen after it was moved")
    return (c.entry(st) or {}).get("state"), c.rect(st)


def restart(c):
    """Quit by the frame's ✕ and start again on the same files with what was saved."""
    a = c.a
    a.click(*frame_button(a, 2))
    yes(a.ended(8), "the frame's ✕ did not quit")
    yes("Traceback" not in a.raw, "a traceback before the restart")
    got = json.loads(a.prefs.read_text())
    keep = {k: v for k, v in got.items() if k in ("tree_sidebar", "theme", "icons", "windows")}
    a.close()
    c.a = App(a.disk, a.w, a.h, env={"SPYRIG_STATE": c.path}, **keep)


def c13(c, way):
    want = change(c)
    c.mark()
    restart(c)
    st = c.st()
    yes(c.shown(st), f"{c.k.label} did not come back after a restart")
    same(((c.entry(st) or {}).get("state"), c.rect(st)), want, "after a restart, it is not where it was")


def c14(c, way):
    st = c.st()
    default = (c.entry(st) or {}).get("state"), c.rect(st)
    moved = change(c)
    yes(moved != default, f"{c.k.label} did not move from its default to be reset: {moved}")
    c.mark()
    if way == "keys":
        c.a.key("W", "r", "esc")
    else:
        win_menu(c.a, "Reset")
    st = c.st()
    home = c.k.wid.startswith("session/") and (c.entry(st, c.k.wid[len("session/"):]) or {}).get("rect")
    yes(c.shown(st) or home, f"{c.k.label} is gone after a reset")
    if not home:   # (a box pulled out: back where it was pulled out to, or home in the session window, its default)
        same(((c.entry(st) or {}).get("state"), c.rect(st)), default, "reset did not restore its default")
    c.a.key("W", "z", "esc")
    same(((c.entry() or {}).get("state"), c.rect()), moved, "the reset was not undone")


def c15(c, way):
    a = c.a
    a.click(*menu_title(a, "Window"))
    yes(re.search(r"Save (the )?layout|Saved layouts", a.text()), "no saved layouts in the Window menu (C15, built in E03)")


CHECKS = {"C1": c1, "C1b": c1b, "C2": c2, "C3": c3, "C4": c4, "C5": c5, "C6": c6, "C7": c7, "C8": c8, "C9": c9,
          "C10": c10, "C11": c11, "C12": c12, "C13": c13, "C14": c14, "C15": c15}

def table(text) -> dict:
    """{cell: (gap, reason)} from lines of "kind/capability/way", the gap's id and the reason, two spaces apart."""
    out = {}
    for line in text.strip().splitlines():
        cell, gap, why = re.split(r"\s{2,}", line.strip(), 2)
        out[tuple(cell.split("/"))] = (gap, why)
    return out


def reason(text) -> str:
    """A failure's reason as EXPECTED pins it: its first line without "AssertionError: ", up to the first ": " (what
    follows is the state that differed), each number as #."""
    first = re.sub(r"^AssertionError: ", "", text.split("\n", 1)[0])
    return re.sub(r"\d+", "#", first.split(": ", 1)[0]).strip()


# The cells that fail at this build, each with the gap that keeps it red (contract section 5, a departure of section 4,
# or the capability) and the reason it fails: the suite stays green while they fail for that reason, and fails when
# one fails another way, skips, or passes (take it out then), as when any other cell fails. At 160x45, the look the
# suite runs (mono and terminal judge alike there).
EXPECTED = table("""
    session window/C15/mouse        C15   no saved layouts in the Window menu (C#, built in E#)
    box/C15/mouse                   C15   no saved layouts in the Window menu (C#, built in E#)
    box pulled out/C6/mouse         C6    box pulled out did not open again
    box pulled out/C6/keys          C6    box pulled out did not open again
    box pulled out/C6/menu          C6    box pulled out did not open again
    box pulled out/C15/mouse        C15   no saved layouts in the Window menu (C#, built in E#)
    process tree/C15/mouse          C15   no saved layouts in the Window menu (C#, built in E#)
    process window/C1b/mouse        C1b   a row of process window did not open
    process window/C1b/keys         C1b   a row of process window did not open
    process window/C1b/menu         C1b   a row of process window did not open
    process window/C9/mouse         C9    process window is not a window of its own
    process window/C15/mouse        C15   no saved layouts in the Window menu (C#, built in E#)
    settings/C15/mouse              C15   no saved layouts in the Window menu (C#, built in E#)
    info/C15/mouse                  C15   no saved layouts in the Window menu (C#, built in E#)
    sessions/C15/mouse              C15   no saved layouts in the Window menu (C#, built in E#)
    waiting list/C15/mouse          C15   no saved layouts in the Window menu (C#, built in E#)
    history/C1b/mouse               C1b   history did not open the row's process
    history/C1b/keys                C1b   history did not open the row's process
    history/C1b/menu                C1b   history did not open the row's process
    history/C15/mouse               C15   no saved layouts in the Window menu (C#, built in E#)
    live sessions/C15/mouse         C15   no saved layouts in the Window menu (C#, built in E#)
    help/C15/mouse                  C15   no saved layouts in the Window menu (C#, built in E#)
    transcript viewer/C15/mouse     C15   no saved layouts in the Window menu (C#, built in E#)
    listing/C1b/mouse               C1b   a row of listing did not open
    listing/C1b/keys                C1b   a row of listing did not open
    listing/C1b/menu                C1b   a row of listing did not open
    listing/C15/mouse               C15   no saved layouts in the Window menu (C#, built in E#)
    box alone on its page/C15/mouse  C15   no saved layouts in the Window menu (C#, built in E#)
    info's task list/C15/mouse      C15   no saved layouts in the Window menu (C#, built in E#)
    info's details/C15/mouse        C15   no saved layouts in the Window menu (C#, built in E#)
""")

# At 78x24 and 46 columns (SPYRIG_CONTRACT=all), the cells that fail there and not at 160x45, or fail another way: C16
# (every capability everywhere), not yet told apart into gaps of the app and cells the proof cannot reach at that size
# (a menu scrolled on a short screen, a window list cut short); and OFF_SMALL, EXPECTED's cells that do not fail there
# (they pass, or skip: the tree's under 47 columns).
SMALL = {78: table("""
    session window/C2/mouse         C16   its title is not where it was dropped
    box/C6/menu                     C16   no menu item Close
    box/C8/mouse                    C16   box is not docked into waits
    box/C9/menu                     C16   no menu item Undock
    box pulled out/C9/menu          C16   no menu item Undock
    process tree/C2/keys            C16   process tree is gone
    process tree/C3/mouse           C16   its size did not change
    process tree/C6/menu            C16   no menu item Close
    process tree/C9/menu            C16   no menu item Undock
    process tree/C11/keys           C16   the arrangement did not move process tree
    process tree/C11/menu           C16   the arrangement did not move process tree
    process tree/C14/keys           C16   process tree did not move from its default to be reset
    process tree/C14/menu           C16   process tree did not move from its default to be reset
    process window/C1/menu          C16   process window does not have the keys
    process window/C2/mouse         C16   its title is not where it was dropped
    process window/C5/mouse         C16   the window list did not restore it
    process window/C5/keys          C16   the window list did not restore it
    process window/C5/menu          C16   the window list did not restore it
    process window/C9/menu          C16   no menu item Undock
    settings/C9/menu                C16   no menu item Undock
    info/C9/menu                    C16   no menu item Undock
    sessions/C9/menu                C16   no menu item Undock
    waiting list/C9/menu            C16   no menu item Undock
    history/C9/menu                 C16   no menu item Undock
    live sessions/C9/menu           C16   no menu item Undock
    help/C9/menu                    C16   no menu item Undock
    transcript viewer/C9/menu       C16   no menu item Undock
    process tree/C3/keys            C16   its size did not change
    listing/C1/menu                 C16   listing does not have the keys
    listing/C5/mouse                C16   listing is not minimized
    listing/C5/keys                 C16   the window list did not restore it
    listing/C5/menu                 C16   the window list did not restore it
    listing/C6/menu                 C16   no menu item Close
    listing/C8/keys                 C16   its entry in the window list did not give listing the keys
    listing/C8/menu                 C16   its entry in the window list did not give listing the keys
    listing/C9/menu                 C16   no menu item Undock
    listing/C10/mouse               C16   its entry in the window list did not give listing the keys
    listing/C10/keys                C16   its entry in the window list did not give listing the keys
    listing/C10/menu                C16   its entry in the window list did not give listing the keys
    listing/C11/mouse               C16   its entry in the window list did not give listing the keys
    listing/C11/keys                C16   its entry in the window list did not give listing the keys
    listing/C11/menu                C16   its entry in the window list did not give listing the keys
    box alone on its page/C6/menu   C16   no menu item Close
    box alone on its page/C9/menu   C16   no menu item Undock
    info's task list/C9/menu        C16   no menu item Undock
    info's details/C6/menu          C16   no menu item Close
    info's details/C9/menu          C16   no menu item Undock
"""), 46: table("""
    session window/C2/mouse         C16   its title is not where it was dropped
    session window/C8/mouse         C16   session window is not docked into waits
    session window/C8/menu          C16   no menu item Dock into the previous window
    session window/C11/mouse        C16   the layouts bar did not open
    box/C6/menu                     C16   no menu item Close
    box/C7/keys                     C16   not snapped to the left edge
    box/C7/menu                     C16   not snapped to the left edge
    box/C8/mouse                    C16   box is not docked into waits
    box/C8/menu                     C16   no menu item Dock into the previous window
    box/C9/menu                     C16   no menu item Undock
    box/C14/keys                    C16   box did not move from its default to be reset
    box/C14/menu                    C16   box did not move from its default to be reset
    box pulled out/C1/menu          C16   a# is not in the window list
    box pulled out/C5/mouse         C16   a# is not in the window list
    box pulled out/C5/keys          C16   a# is not in the window list
    box pulled out/C5/menu          C16   a# is not in the window list
    box pulled out/C8/menu          C16   no menu item Dock into the previous window
    box pulled out/C9/menu          C16   no menu item Undock
    box pulled out/C11/mouse        C16   the layouts bar did not open
    process window/C1/menu          C16   process window does not have the keys
    process window/C2/mouse         C16   its title is not where it was dropped
    process window/C5/mouse         C16   the window list did not restore it
    process window/C5/keys          C16   the window list did not restore it
    process window/C5/menu          C16   the window list did not restore it
    process window/C8/menu          C16   no menu item Dock into the previous window
    process window/C9/menu          C16   no menu item Undock
    process window/C11/mouse        C16   the layouts bar did not open
    settings/C1/menu                C16   settings is not in the window list
    settings/C5/mouse               C16   settings is not in the window list
    settings/C5/keys                C16   settings is not in the window list
    settings/C5/menu                C16   settings is not in the window list
    settings/C6/mouse               C16   TypeError
    settings/C8/menu                C16   no menu item Dock into the previous window
    settings/C9/menu                C16   no menu item Undock
    settings/C11/mouse              C16   the layouts bar did not open
    info/C1/menu                    C16   info is not in the window list
    info/C5/mouse                   C16   info is not in the window list
    info/C5/keys                    C16   info is not in the window list
    info/C5/menu                    C16   info is not in the window list
    info/C8/menu                    C16   no menu item Dock into the previous window
    info/C9/menu                    C16   no menu item Undock
    info/C11/mouse                  C16   the layouts bar did not open
    sessions/C1/menu                C16   sessions is not in the window list
    sessions/C1b/mouse              C16   the sessions did not close on the choice, or the session was not chosen
    sessions/C1b/keys               C16   the sessions did not close on the choice, or the session was not chosen
    sessions/C5/mouse               C16   sessions is not in the window list
    sessions/C5/keys                C16   sessions is not in the window list
    sessions/C5/menu                C16   sessions is not in the window list
    sessions/C6/mouse               C16   TypeError
    sessions/C8/menu                C16   no menu item Dock into the previous window
    sessions/C9/menu                C16   no menu item Undock
    sessions/C11/mouse              C16   the layouts bar did not open
    waiting list/C1/menu            C16   waiting is not in the window list
    waiting list/C5/mouse           C16   waiting is not in the window list
    waiting list/C5/keys            C16   waiting is not in the window list
    waiting list/C5/menu            C16   waiting is not in the window list
    waiting list/C6/mouse           C16   TypeError
    waiting list/C8/menu            C16   no menu item Dock into the previous window
    waiting list/C9/menu            C16   no menu item Undock
    waiting list/C11/mouse          C16   the layouts bar did not open
    history/C1/menu                 C16   history is not in the window list
    history/C5/mouse                C16   history is not in the window list
    history/C5/keys                 C16   history is not in the window list
    history/C5/menu                 C16   history is not in the window list
    history/C6/mouse                C16   TypeError
    history/C8/menu                 C16   no menu item Dock into the previous window
    history/C9/menu                 C16   no menu item Undock
    history/C11/mouse               C16   the layouts bar did not open
    live sessions/C1/menu           C16   overview is not in the window list
    live sessions/C1b/mouse         C16   no row of live sessions shows '#'
    live sessions/C1b/keys          C16   no row of live sessions shows '#'
    live sessions/C1b/menu          C16   no row of live sessions shows '#'
    live sessions/C5/mouse          C16   overview is not in the window list
    live sessions/C5/keys           C16   overview is not in the window list
    live sessions/C5/menu           C16   overview is not in the window list
    live sessions/C6/mouse          C16   TypeError
    live sessions/C8/menu           C16   no menu item Dock into the previous window
    live sessions/C9/menu           C16   no menu item Undock
    live sessions/C11/mouse         C16   the layouts bar did not open
    help/C1/menu                    C16   help is not in the window list
    help/C5/mouse                   C16   help is not in the window list
    help/C5/keys                    C16   help is not in the window list
    help/C5/menu                    C16   help is not in the window list
    help/C8/menu                    C16   no menu item Dock into the previous window
    help/C9/menu                    C16   no menu item Undock
    help/C11/mouse                  C16   the layouts bar did not open
    transcript viewer/C1/menu       C16   file is not in the window list
    transcript viewer/C5/mouse      C16   file is not in the window list
    transcript viewer/C5/keys       C16   file is not in the window list
    transcript viewer/C5/menu       C16   file is not in the window list
    transcript viewer/C6/mouse      C16   TypeError
    transcript viewer/C8/menu       C16   no menu item Dock into the previous window
    transcript viewer/C9/menu       C16   no menu item Undock
    transcript viewer/C11/mouse     C16   the layouts bar did not open
    box/C11/mouse                   C16   the layouts bar did not open
    sessions/C1b/menu               C16   the sessions did not close on the choice, or the session was not chosen
    listing/C1/menu                 C16   listing does not have the keys
    listing/C5/mouse                C16   listing is not minimized
    listing/C5/keys                 C16   the window list did not restore it
    listing/C5/menu                 C16   the window list did not restore it
    listing/C6/menu                 C16   no menu item Close
    listing/C7/keys                 C16   not snapped to the left edge
    listing/C7/menu                 C16   not snapped to the left edge
    listing/C8/keys                 C16   its entry in the window list did not give listing the keys
    listing/C8/menu                 C16   its entry in the window list did not give listing the keys
    listing/C9/menu                 C16   no menu item Undock
    listing/C10/mouse               C16   its entry in the window list did not give listing the keys
    listing/C10/keys                C16   its entry in the window list did not give listing the keys
    listing/C10/menu                C16   its entry in the window list did not give listing the keys
    listing/C11/mouse               C16   its entry in the window list did not give listing the keys
    listing/C11/keys                C16   its entry in the window list did not give listing the keys
    listing/C11/menu                C16   its entry in the window list did not give listing the keys
    listing/C14/keys                C16   listing did not move from its default to be reset
    listing/C14/menu                C16   listing did not move from its default to be reset
    box alone on its page/C2/mouse  C16   its title is not where it was dropped
    box alone on its page/C3/mouse  C16   TypeError
    box alone on its page/C6/mouse  C16   TypeError
    box alone on its page/C6/menu   C16   no menu item Close
    box alone on its page/C8/mouse  C16   box alone on its page is not docked into waits
    box alone on its page/C8/keys   C16   box alone on its page is not docked into waits
    box alone on its page/C8/menu   C16   no menu item Dock into the previous window
    box alone on its page/C9/mouse  C16   box alone on its page is not a window of its own
    box alone on its page/C9/menu   C16   no menu item Undock
    box alone on its page/C11/mouse  C16   the layouts bar did not open
    info's task list/C1/menu        C16   info is not in the window list
    info's task list/C5/mouse       C16   info is not in the window list
    info's task list/C5/keys        C16   info is not in the window list
    info's task list/C5/menu        C16   info is not in the window list
    info's task list/C8/menu        C16   no menu item Dock into the previous window
    info's task list/C9/menu        C16   no menu item Undock
    info's task list/C11/mouse      C16   the layouts bar did not open
    info's details/C1/menu          C16   details is not in the window list
    info's details/C5/mouse         C16   details is not in the window list
    info's details/C5/keys          C16   details is not in the window list
    info's details/C5/menu          C16   details is not in the window list
    info's details/C6/mouse         C16   details is not in the window list
    info's details/C6/keys          C16   details is not in the window list
    info's details/C6/menu          C16   no menu item Close
    info's details/C8/menu          C16   no menu item Dock into the previous window
    info's details/C9/menu          C16   no menu item Undock
    info's details/C11/mouse        C16   details is not in the window list
    info's details/C11/keys         C16   details is not in the window list
    info's details/C11/menu         C16   details is not in the window list
""")}
OFF_SMALL = {78: set(),
             46: {("process tree", "C15", "mouse")}}


def expected(look) -> dict:
    """{cell: (gap, reason)} for a look: EXPECTED (the themes judge alike), at a smaller size with SMALL's cells and
    without OFF_SMALL's."""
    w = look[0]
    if w not in SMALL:
        return dict(EXPECTED)
    return {**{c: g for c, g in EXPECTED.items() if c not in OFF_SMALL[w]}, **SMALL[w]}


def where(cell, look) -> str:
    return f"{'/'.join(cell)} at {look[0]}x{look[1]} {look[2]}"


def verdicts(results) -> list[str]:
    """What fails the suite: a cell that fails and is not expected to (a regression); one expected to fail that fails
    for another reason (a regression before the gap's step), skips, or passes (its gap is closed: take it out of
    EXPECTED)."""
    out = []
    for (cell, look), (got, text) in results.items():
        want = expected(look).get(cell)
        at = where(cell, look)
        if got == "fail" and want is None:
            out.append(f"{at} fails: {text}")
        elif got == "fail" and reason(text) != want[1]:
            out.append(f"{at} fails another way than its gap {want[0]} ({want[1]}): {text}")
        elif got == "skip" and want is not None:
            out.append(f"{at} skips ({text}) though EXPECTED lists it (gap {want[0]})")
        elif got == "pass" and want is not None:
            out.append(f"{at} passes: remove it from EXPECTED (gap {want[0]})")
    return out


def details(results) -> list[str]:
    """A line for each cell that did not pass: a skip with its reason, a failure with its first line and its gap."""
    out = []
    for (cell, look), (got, text) in results.items():
        if got != "pass":
            want = expected(look).get(cell)
            tag = f"  [expected: {want[0]}]" if got == "fail" and want else ""
            out.append(f"{got.upper():4} {where(cell, look)}: {text.split(chr(10), 1)[0]}{tag}")
    return out


# ---------- running them ----------
def cells(names=None):
    """Every (kind, capability, way), or those whose kind or capability is named."""
    out = [(k.label, cap, way) for k in KINDS for cap in CAPS for way in WAYS[cap].split()]
    return [t for t in out if not names or any(n in (t[0], t[1], f"{t[0]}/{t[1]}", "/".join(t)) for n in names)]


def run_cell(disk, cell, look):
    """("pass" | "fail" | "skip", what went wrong, the screens before and after the action judged; or why it skipped).
    A window of its own judged on C12 starts with the session window's tree showing, so `v` there would hide it (G5)."""
    label, cap, way = cell
    k = BY_LABEL[label]
    w, h, theme, icons = look
    if k.wid == "tree" and w < 47:
        return "skip", "the process tree is hidden under 47 columns"
    path = os.path.join(disk.root, f"state-{'-'.join(cell).replace(' ', '_')}-{w}x{h}-{theme}.json")
    view = "tree" if cap == "C12" and k.role == "window" else k.view
    a = c = None
    try:
        a = App(disk, w, h, view=view, theme=theme, icons=icons, env={"SPYRIG_STATE": path})
        c = Cell(a, k, path)
        k.bring(c)
        c.st()
        c.mark()
        CHECKS[cap](c, way)
        yes("Traceback" not in c.a.raw, "a traceback")
        return "pass", ""
    except Skip as e:
        return "skip", str(e)
    except Exception as e:
        where = traceback.extract_tb(e.__traceback__)[-1]
        said = f"{type(e).__name__}: {e}" + ("" if isinstance(e, AssertionError) else f" at line {where.lineno}")
        now = c.a if c is not None else a   # (none: the app did not start, and the error shows its screen)
        said += f"\n--- before ---\n{c.before if c is not None else ''}\n--- after ---\n{now.text() if now else ''}"
        return "fail", said
    finally:
        for app in {id(x): x for x in (a, c.a if c is not None else None) if x is not None}.values():
            app.close()


def run_all(looks, names=None, jobs=None):
    """{(cell, look): (result, text)}"""
    disk, rows, lone = Disk(), RowsDisk(), LoneDisk()
    try:
        todo = [(cell, look) for look in looks for cell in cells(names)]
        pick = lambda cell: lone if BY_LABEL[cell[0]].lone else rows if cell[:2] in ON_ROWS or BY_LABEL[cell[0]].home == "info" \
            or cell[0] == "info's task list" else disk   # (info's details show while it lists a task: RowsDisk's; its
        #                                                  task list with them docked under it, unlike the info kind)
        with ThreadPoolExecutor(jobs or min(12, max(4, (os.cpu_count() or 4) - 2))) as pool:
            got = list(pool.map(lambda t: run_cell(pick(t[0]), *t), todo))
        return dict(zip(todo, got))
    finally:
        disk.close()
        rows.close()
        lone.close()


MARK = {"pass": "✓", "fail": "✗", "skip": "-"}


def report(results) -> str:
    """One line per kind in each look, one mark per capability and way (✓ pass, ✗ fail, - skip); the totals."""
    lines = []
    for look in dict.fromkeys(l for _, l in results):
        w, h, theme, icons = look
        lines += [f"{w}x{h} {theme} {icons}", f"  {'':22}" + " ".join(cap.ljust(3) for cap in CAPS)]
        for k in KINDS:
            marks = ["".join(MARK[results[((k.label, cap, way), look)][0]] if ((k.label, cap, way), look) in results
                             else " " for way in WAYS[cap].split()).ljust(3) for cap in CAPS]
            lines.append(f"  {k.label:22}" + " ".join(marks))
        n = {r: sum(1 for (_, l), (got, _) in results.items() if l == look and got == r) for r in MARK}
        lines.append(f"  {n['pass']} pass, {n['fail']} fail, {n['skip']} skipped")
    lines.append("each column: mouse, keys, menu, as the contract lists them")
    return "\n".join(lines)


if __name__ == "__main__":
    t = time.monotonic()
    got = run_all(LOOKS if os.environ.get("SPYRIG_CONTRACT") == "all" else LOOKS[:1], sys.argv[1:] or None)
    print(report(got))
    print("\n".join(details(got)))
    if os.environ.get("SPYRIG_SCREENS"):
        for (cell, look), (r, text) in got.items():
            if r == "fail":
                print(f"\n===== {'/'.join(cell)} {look}\n{text}")
    for v in verdicts(got):
        print("SUITE " + v.split("\n", 1)[0])
    if os.environ.get("SPYRIG_TABLE"):   # the lines EXPECTED and SMALL hold, for each look run
        for look in dict.fromkeys(l for _, l in got):
            print(f"\n# {look}")
            for (cell, l), (r, text) in got.items():
                if l == look and r == "fail":
                    print(f"    {'/'.join(cell):40}  {expected(look).get(cell, ('?',))[0]:4}  {reason(text)}")
    print(f"{len(got)} cells in {time.monotonic() - t:.0f} s")
