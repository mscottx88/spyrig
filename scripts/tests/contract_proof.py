"""The window contract proof (E02): every window kind against every capability C1 to C15, by each way the contract
lists for it (mouse, keys, menu), each cell on its own fresh app in a real pseudo-terminal (pty_app). A cell acts as a
user would and is judged from the screen and from the app's window state, which the app writes to the file named by
SPYRIG_STATE (Dashboard.window_state). The contract itself is the epic's window-contract.md; this file holds its
kinds, capabilities and ways, and EXPECTED, the gaps still open, each pinned to the reason its cell fails.

Run alone: python3 contract_proof.py [kind, capability or kind/capability…] prints the report and every failure
(SPYRIG_CONTRACT=all: every look, =78 or =46: the looks that wide; SPYRIG_SCREENS=1: each failure's screens too;
SPYRIG_KEYSET=Vim or Arrows: the app has that keyset, and each cell presses its keys)."""
import json, os, re, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pty_app import AGENTS, App, DOTS_H, Disk, sid
from test_interactions import DIALOGS, frame_button, menu_title, same, yes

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
        "C14": "keys menu", "C15": "mouse keys menu"}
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
    of its group, so it is moved and snapped as a window is (W Ctrl+←, Window > Dock the window left); `tile`: a process
    window beside the tree, maximized and closed as a window is (W x, Window > Close), its parts being kinds of their own."""

    def __init__(self, label, wid, name, entry, role, view="grid", keys=(), reopen=(), bring=None, lines=False,
                 home=None, item=None, lone=False, out=False, tile=False):
        self.label, self.wid, self.name, self.entry, self.role = label, wid, name, entry, role
        self.view, self.keys, self.reopen, self._bring, self.lines = view, keys, reopen, bring, lines
        self.home, self.item, self.lone, self.out, self.tile = home, item, lone, out, tile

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


def open_two(c):
    """Two process windows beside the tree: A1's by a double-click on its row, then main's by Enter on its own (the keys on it,
    the tree's before it)."""
    a = c.a
    st = c.st()
    x, y, w, h = c.screen(c.rect(st, "tree"), st)
    r = next(r for r in range(y + 1, y + h - 1) if A1[:2] in a.line(r)[x:x + w])
    a.double(x + 1 + a.line(r)[x:x + w].find(A1[:2]), r)
    yes(c.rect(wid=PROC + A1), "a double-click on a tree row did not open its process")
    a.key("esc", "home", "enter")
    st = c.st()
    yes(c.rect(st, PROC + A1) and c.keys_on(st), "the two are not side by side beside the tree")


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
    "viewer": ("viewer", "transcript viewer", "file"), "layouts": ("layouts", "saved layouts", "layouts"),
    "keysets": ("keysets", "keyset list", "keysets")}
KINDS = [Kind("session window", "session", SESSION_TITLE, MAIN, "session"),
         Kind("box", A1, A1, A1, "pane", bring=select_a1, lines=True),
         Kind("box pulled out", f"session/{A1}", A1, A1, "window", bring=pull_out_a1, lines=True),
         Kind("process tree", "tree", "Process tree", "Process tree", "member", view="tree", reopen=("v",), lines=True),
         Kind("process window", PROC + "main", MAIN, MAIN, "window", keys=("enter",), reopen=("enter",))] + \
        [Kind(_DIALOG[n][1], _DIALOG[n][0], DIALOGS[n][1], _DIALOG[n][2], "dialog", keys=(DIALOGS[n][0],),
              reopen=(DIALOGS[n][0],), lines=n == "sessions") for n in DIALOGS] + \
        [Kind("listing", PROC + "main/list", "listing", MAIN, "part", keys=("enter",), reopen=("enter",), bring=select_part,
              lines=True, home=PROC + "main", item="listing"),
         Kind("process's details", PROC + "main/detail", " details ", MAIN, "part", keys=("enter",), reopen=("enter",),
              bring=select_part, lines=True, home=PROC + "main", item="details"),
         Kind("box alone on its page", "main", MAIN, MAIN, "pane", bring=select_main, lines=True, lone=True),
         Kind("info's task list", "info", DIALOGS["info"][1], "info", "dialog", keys=("i",), reopen=("i",)),
         Kind("process window beside the tree", PROC + "main", MAIN, MAIN, "member", view="tree", reopen=("enter",),
              bring=open_two, lines=True, home="session", out=True, tile=True),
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


# The keys another built-in keyset has for the ones the checks press (written out here, not read from the app): always, and
# in window mode
_WAYS4 = ("ctrl_left", "ctrl_right", "ctrl_up", "ctrl_down")
KEYSETS = {"Default": ({}, {}), "Vim": ({"f10": ":"}, {"f10": ":", **dict(zip(_WAYS4, "HLKJ"))}),
           "Arrows": ({"f10": "\\", **dict(zip(_WAYS4, "<>^_"))},) * 2}


class KeysetApp(App):
    """App whose keys are pressed as its keyset has them: the checks name Default's."""
    mode = False    # in window mode (W, until Esc)

    def __init__(self, *a, keyset="Default", **kw):
        self.keyset, self.named = KEYSETS[keyset], keyset
        super().__init__(*a, **kw, **({} if keyset == "Default" else {"keyset": keyset}))

    def key(self, *names):
        for k in names:
            super().key(self.keyset[self.mode].get(k, k))
            self.mode = k == "W" or self.mode and k != "esc"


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

    def still_open(self, st=None) -> bool:
        """Open, on screen or wholly behind another window (a box chosen comes in front of a maximized one)."""
        st = st or self.st()
        return self.shown(st) or self.covered(st)

    def covered(self, st=None) -> bool:
        """Maximized, and behind the window with the keys, which fills the workspace: nothing of it to press."""
        st, wid = st or self.st(), self.k.wid.rsplit("/", 1)[0] if self.k.wid.startswith(PROC) else self.k.wid
        w = next((w for w in st["windows"] if wid in (w["on"], *w["panes"])), None)
        return w is not None and w["state"] == "max" and st["front"] == "" and self.k.role != "session"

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

    def maxed(self, st=None, wid=None) -> bool:
        st = st or self.st()
        e = self.entry(st, wid)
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
        for n in [name, *(name[:n] + "…" for n in range(len(name) - 1, 3, -1))] if name else ():
            at = self.a.find(n, y, y + 1)   # (whole, else cut short with …: a narrow title line)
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


def drop(a, at):
    """A click that opens a menu (a menu's title, an item with a submenu): the box (x, y, w, h) it opened, at whichever
    side there was room."""
    was = [[a.cell(x, y) for x in range(a.w)] for y in range(a.h)]

    def menu(x, y):   # (App.box ends a box at the first line going right on its left side: a menu's separator)
        if not set("ES") <= set(a.arms(x, y)) or a.cell(x + 1, y) == DOTS_H:   # (dotted: the offer to fill, ASCII)
            return None
        x2 = next((k for k in range(x + 1, a.w) if a.cell(k, y) == " " or {"S", "W"} <= set(a.arms(k, y))), a.w)
        if x2 == a.w or a.cell(x2, y) == " ":
            return None
        end = None   # (its last row with a line across: where a window's lines go on under both its corners, its end)
        for y2 in range(y + 1, a.h):   # to the row that ends on both sides, and goes on down on one at the most (a
            left, right = a.arms(x, y2), a.arms(x2, y2)   # menu under it, ASCII: its line meets the corner)
            if not left or not right:
                break
            if "E" in left and "W" in right:
                end = x, y, x2 - x + 1, y2 - y + 1
                if not ("S" in left and "S" in right):
                    break
        return end
    a.click(*at)
    # (its corner, and the first cells beside it, may look as before: a separator's end, or a list's - under its line, ASCII)
    new = lambda x, y: a.cell(x, y) != was[y][x]
    # (not a window beside the menu whose line ends at it: nothing in it changed; a menu's part between separators: smaller)
    def changed(b):
        return sum(new(x, y) for y in range(b[1], b[1] + b[3]) for x in range(b[0], b[0] + b[2])) / (b[2] * b[3])

    # (an item clicked: not a part of the menu it is in, whose marks alone changed or which was still being drawn; its
    # submenu comes a frame later)
    side = next((x for x in range(at[0], -1, -1) if {"N", "S"} <= set(a.arms(x, at[1]))), None) if at[1] > 1 else None

    def there(b):
        return b[0] == side

    def opened():
        return [b for y in range(2, a.h - 1) for x in range(a.w - 1)
                if (new(x, y + 1) or any(new(k, y) for k in range(x, min(a.w, x + 8)))) and (b := menu(x, y))
                and changed(b) > .05
                and not there(b)]
    got = opened()
    for _ in range(5):   # (a frame already under way when the click came ends the wait for it early: the next one has it)
        if got:
            break
        a.pump(.2)
        got = opened()
    yes(got, "no menu opened")
    return max(got, key=lambda b: b[2] * b[3])


def menu_item(a, what, last=False, box=None):
    """A cell on an item of the open menu `box` (drop; else any on screen): its label right of the menu's line, a check
    or a mark between, cut with … where the menu has no room for it; the last such item, or the first. A menu taller
    than the screen is scrolled to it by its ▼ border, as a user would."""
    bx, by, bw, bh = box or (0, 2, a.w, a.h - 2)
    more = r"(?:…|\.)"
    whole = re.escape(what).replace("…", r"(?:…|\.+)")   # (ASCII writes … as dots)
    label = "|".join([whole] + [re.escape(what[:n].rstrip()) + " ?" + more for n in range(len(what) - 1, 5, -1)])

    def look():
        found = []
        for y in range(by, by + bh):
            line = re.sub(r"\[(\w)\]", r"\1", a.line(y))
            for m in re.finditer(r"[│|] [^│|]{0,5}?(" + label + r")(\s|$)", line):
                if box is None and m.start() == 0 and y == a.h - 3:   # (the frame's line on the window list's row)
                    continue
                x = a.column(y, m.start(1))
                if bx <= x < bx + bw:
                    found.append((x + 1, y))
        return found
    found = look()
    for _ in range(30):
        down = [(x, y) for y in range(by + bh - 1, 2, -1) for x in [a.line(y).find("▼")] if x >= 0]
        if found or not down:
            break
        a.click(a.column(down[0][1], down[0][0]), down[0][1])
        found = look()
    for _ in range(10):   # (a busy machine: the menu's items may come with a later frame than its border)
        if found:
            break
        a.pump(.2)
        found = look()
    yes(found, f"no menu item {what} in {(bx, by, bw, bh)}:\n" + ("" if found else "\n".join(a.rows())))
    return found[-1] if last else found[0]


def win_menu(a, *path):
    """Window > path…, by the mouse."""
    at = menu_title(a, "Window")
    for what in path:
        at = menu_item(a, what, box=drop(a, at))
    a.click(*at)


def panes_menu(a, entry, what, last=False):
    """View > Panes > the entry (the last of that name: a process window's, after its box's) > what: a pane's own
    menu path."""
    panes = drop(a, menu_item(a, "Panes", box=drop(a, menu_title(a, "View"))))
    a.click(*menu_item(a, what, box=drop(a, menu_item(a, entry, last, panes))))


def in_list(a, name, window=False):
    """A cell on an entry of the window list, its name cut short with … when the list is full (test_interactions.listed),
    None: not there (behind its +N). `window`: a process window's, which has its box's name: right of the │ between
    the boxes and the other windows, the last."""
    row = a.line(a.h - 3)
    if window:
        apart = max(row.find(" │ ", 1), row.find(" | ", 1))
        found = [m.start() for n in (name[:10], name[:7] + "…") for m in re.finditer(re.escape(n), row) if m.start() > apart > 0]
        i = max(found, default=-1)
    else:
        i = next((i for n in (name[:10], name[:7] + "…") for i in [row.find(n)] if i >= 0), -1)
    return (a.column(a.h - 3, i) + 1, a.h - 3) if i >= 0 else None


def window_list(c, entry=None):
    """An entry in the window list (default: the kind's; a process window's is the last, after its box's: a listing's
    too, its window's). One with no room there: its +N opens the Window menu on its list of every window, and the item
    there does what the entry's click does on a window without the keys."""
    a, name = c.a, entry or c.k.entry
    window = entry is None and (c.k.role in ("window", "part") or c.k.wid.startswith(PROC)) and name == MAIN
    if at := in_list(a, name, window):
        return at
    more = re.search(r" \+\d+ ", a.line(a.h - 3))
    yes(more, f"{name} is not in the window list")
    return menu_item(a, name, last=window, box=drop(a, (a.column(a.h - 3, more.start()) + 1, a.h - 3)))


def button(c, which):
    """The cell of the kind's - □ ✕: by its title (App.button), or, a title cut short, on its window's top line."""
    a = c.a
    try:
        return a.button(c.k.name, which)
    except (AssertionError, TypeError):   # (App.button's TypeError: it finds no window with that title)
        st = c.st()
        e = c.entry(st)
        host = (e or {}).get("member") or (e or {}).get("home") or ("session" if c.k.role == "pane" else None)
        for r in (c.rect(st), c.rect(st, host) if host else None):
            if r and (at := a.button_on(*c.screen(r, st)[:3], which)):
                return at
        raise AssertionError(f"{c.k.label} has no {which} button")


def own_close(c):
    """The cell of a tile's own ✕: the first on its line, before the - □ ✕ of the group it is docked in."""
    a, st = c.a, c.st()
    x, y, w, _h = c.screen(c.rect(st), st)
    close = "x" if a.icons == "ascii" else "✕"
    at = next((i for i in range(x + 1, x + w - 1) if [a.cell(j, y) or " " for j in (i - 1, i, i + 1)] == [" ", close, " "]), None)
    group = a.button_on(x, y, w, "close")
    yes(at is not None and (group is None or at != group[0] or a.button_on(x, y, w, "min") is None), f"{c.k.label} has no ✕ of its own")
    return at, y


def own_min(c, mark="-"):
    """The cell of the details' own − (+ while collapsed), before their ✕ on their line."""
    a, st = c.a, c.st()
    # (collapsed they are only a line: it is looked for in their process window)
    x, y, w, h = c.screen(c.rect(st) or c.rect(st, c.k.wid.rsplit("/", 1)[0]), st)
    close = "x" if a.icons == "ascii" else "✕"
    if mark == "+":
        y = next((j for j in range(y + h - 1, y, -1) if "details" in a.line(j)), y)
    at = next((i for i in range(x + w - 5, x, -1) if [a.cell(i + j, y) or " " for j in range(-1, 5)] == [" ", mark, " ", " ", close, " "]), None)
    yes(at is not None, f"{c.k.label} has no {mark} of its own")
    return at, y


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
    yes(c.still_open(st), f"{c.k.label} closed when the keys went to another window")
    return st


def other(c):
    """The second window for the session's window or a box: the waiting list, floating; its id. A part of info: by
    Tools > Waiting on you (info floating ignores a key it does not use, D2)."""
    if c.k.home == "info":
        tools = drop(c.a, menu_title(c.a, "Tools"))
        dots = "..." if "aiting on you..." in c.a.text() else "…"   # (the ascii icons draw … as ...)
        c.a.click(*menu_item(c.a, "Waiting on you" + dots, box=tools))
    else:
        c.a.key(DIALOGS[OTHER][0])
    st = c.st()
    yes(c.rect(st, OTHER), "the waiting list did not open")
    if c.k.role == "pane" or c.k.wid.endswith("/detail"):   # dragged by its title to the bottom: on a small screen it
        # opens over the box's own line, and over the line between a process window's listing and its details, whose
        # own edge bands come before another window's
        x, y = c.grab(st, OTHER, DIALOGS[OTHER][1].strip())
        low = st["ws"][0] + st["ws"][1] - c.rect(st, OTHER)[3]
        if y < low:
            c.a.drag((x, y), (x, y + 1), (x, low))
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
        a.click(*(window_list(c) if c.covered() else c.spot()))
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
    "saved layouts": ("Default", "the saved layouts did not close on the choice"),
    "keyset list": ("Default", "the keyset list did not close on the choice"),
}


def row_of(c, st):
    """A cell on a row to choose: a dialog's (ROWS), a tree row for a1, else a line near the kind's bottom."""
    a, k = c.a, c.k
    x, y, w, h = c.screen(c.rect(st), st)
    want = ROWS[k.label][0] if k.label in ROWS else A1[:2] if k.wid == "tree" else None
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
    if k.label in ("live sessions", "saved layouts", "keyset list"):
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
    yes(k.wid != "tree" or not opened_process(st, A1[:2]), "a click on a tree row opened its process")
    time.sleep(.5)   # (the choice is not a double-click with the click that selected)
    c.row_at, picked = at[1], a.line(at[1])
    if way == "mouse":
        a.double(*at)
    elif way == "keys":
        a.key("enter")
    else:   # Process > Open: the app's Process menu calls it Zoom
        a.click(*menu_item(a, "Zoom", box=drop(a, menu_title(a, "Process"))))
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
        elif maxed:                        # (it comes off maximized, under the pointer; on a narrow screen the layouts
            #                                bar is under it, a drop there takes a layout: dropped below the bar)
            to = (x + 8, y + 4) if a.w >= 100 else (a.w // 2, y + 10)
        else:                              # as far as the area lets it go, up to 8 columns and 4 rows
            right, below = full[2] - was[0] - was[2], full[3] - was[1] - was[3]
            to = (x + (min(8, right) if right >= was[0] else -min(8, was[0])), y + min(4, below))
        a.drag((x, y), (x + (1 if to[0] >= x else -1), y + (1 if to[1] > y else 0)), to)
        st = c.st()
        r = c.rect(st)
        yes(r and c.shown(st), f"{k.label} is gone after the drag")
        if k.role in ("pane", "member", "part") or maxed:
            low = c.full(st)[3] - r[3]     # (dropped lower than the area has room for it: at the area's bottom)
            yes(r[1] == min(to[1] - st["ws"][0], low), f"its title is not where it was dropped: {was} -> {r}, dropped on row {to[1]}")
        else:
            same(r, (was[0] + to[0] - x, was[1] + to[1] - y, was[2], was[3]), f"dragged by {(to[0] - x, to[1] - y)}")
    else:
        moves = k.home if k.role == "part" else None   # (a part at home moves with its window, which also comes off
        was = c.rect(st, moves)                        # its maximized size: the window's place is judged)
        a.key("W", "down", "left", "esc")
        st = c.st()
        r = c.rect(st, moves)
        yes(r and c.shown(st), f"{k.label} is gone")
        yes(r != was and (r[1] > was[1] or r[0] < was[0]), f"W then arrows did not move it: {was} -> {r}")


def least_wide(c, st) -> bool:
    """The process tree as narrow as it goes (78 columns open it so): it can only be made wider."""
    return c.k.wid == "tree" and c.rect(st)[2] <= 24


def border_drag(c, st, n=4):
    """A border of the kind dragged n cells inward: the bottom right corner where it is not on the workspace's edge,
    else a side that is not. The process tree at its least width (least_wide): outward."""
    a = c.a
    n = -n if least_wide(c, st) else n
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
    elif y > st["ws"][0]:    # (a process window's details: the line they share with the listing over them)
        pts = ((x + w // 2, y), (x + w // 2, y + 1), (x + w // 2, y + 2))
    else:
        raise AssertionError(f"no border of {c.k.label} to drag: {c.rect(st)}")
    a.drag(*pts)


def c3(c, way):
    a, k = c.a, c.k
    st = c.st()
    # maximized, a window has no border to drag: restored first (a box alone filling the workspace: its window)
    if c.maxed(st) and (k.role not in ("pane", "member", "part") or c.rect(st) == c.full(st)):
        a.click(*button(c, "max")) if way == "mouse" else a.key("W", "x", "esc")
        st = c.st()
        yes(not c.maxed(st), "it did not restore to be resized")
        c.mark()
    was = c.rect(st)
    yes(was, f"{k.label} is not on screen")
    if way == "mouse":
        border_drag(c, st)
    else:
        a.key("W", SHIFT["right" if least_wide(c, st) else "left"], SHIFT["up"], "esc")
    st = c.st()
    r = c.rect(st)
    yes(r and c.shown(st), f"{k.label} is gone")
    yes(r[2:] != was[2:], f"its size did not change: {was} -> {r}")


def c4(c, way):
    a, k = c.a, c.k
    st = c.st()
    before, was = c.maxed(st), c.rect(st)
    pane = k.role in ("pane", "member", "part") and not k.tile   # Ctrl+↑ ↓ act on the pane with the keys (the contract's keys for C4)

    def act(n):
        if way == "mouse":   # its □ or ❐; a pane has none (a group's are the group's): its title double-clicked
            try:
                at = None if pane or k.tile else button(c, "max")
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
    details = k.wid.endswith("/detail")
    rest = {(n, s) for n, s, _r in others(st, k)}
    if way == "mouse":
        if details:
            a.click(*own_min(c))
        elif pane:
            at = in_list(a, k.entry, k.wid.startswith(PROC) and k.entry == MAIN)   # (its entry, the kind with the keys: a click
            a.click(*(at or button(c, "min")))                    # minimizes it; behind the +N: its window's -)
        else:
            a.click(*button(c, "min"))
    elif way == "keys":   # W m, and Window > Minimize, for every kind (the contract's row)
        a.key("W", "m", "esc")
    else:
        win_menu(a, "Minimize")
    st = c.st()
    e = c.entry(st)
    yes(e and (e["state"] == "min" or not c.shown(st)), f"{k.label} is not minimized: {e}")
    if details:         # they alone: the process window and those beside it stay
        same({(n, s) for n, s, _r in others(st, k)}, rest, "minimizing the details minimized another window")
    time.sleep(.8)   # (a loaded machine reads the first click late: with it the next would be a double-click)
    # (details in their process window have no entry of their own: their + shows them again)
    a.click(*(own_min(c, "+") if details else window_list(c, MAIN if k.role == "session" else None)))
    st = c.st()
    yes(c.shown(st) and (c.entry(st) or {}).get("state") != "min", "it did not come back")
    same(c.rect(st), was, "restored, it is not where it was")


def c6(c, way):
    a, k = c.a, c.k
    if k.role == "session":
        raise Skip("D1: the session window has no ✕; q quits")
    was = (c.entry() or {}).get("state"), c.rect()
    st = c.st()
    rest = {n: s for n, s, _r in others(st, k)}
    if way == "mouse":
        if k.tile:       # (the keys to the tree: the group's ✕ in the corner would close that, only its own closes it)
            a.key("esc")
        x, y = own_close(c) if k.tile else button(c, "close")
        l, t, w, h = c.screen(c.rect(st), st)   # its own, not that of the window it is in; but a listing's is its process
        #                                         window's (closing it closes the process), a box's alone on its page
        #                                         the title line's, and the docked tree's the group's (contract D6)
        yes(k.lone or k.wid == "tree" or k.wid.endswith("/list") or l <= x < l + w and t <= y < t + h, f"{k.label} has no ✕ of its own: {x, y} in {c.rect(st)}")
        a.click(x, y)
    elif way == "keys":
        a.key("W", "w", "esc")
    elif k.role in ("pane", "member", "part") and not k.tile:
        panes_menu(a, k.item or k.entry, "Close")
    else:
        win_menu(a, "Close")
    st = c.st()
    e = c.entry(st)
    yes(e is None or e["state"] == "closed", f"{k.label} is not closed: {e}")
    if k.wid.endswith("/detail") or k.tile:     # it alone: its process window, and those beside it, stay as they were
        got = {n: s for n, s, _r in others(st, k)}
        same({n: got.get(n) for n in rest}, rest, f"closing {k.label} closed or changed another window")
    if k.reopen:
        a.key(*k.reopen)
    else:   # D4: a closed box comes back from its entry in the window list
        a.click(*window_list(c))
    st = c.st()
    yes(c.shown(st), f"{k.label} did not open again")
    if k.role == "window":   # in a window of its own, where it was (a box pulled out: not home in the session window)
        same(((c.entry(st) or {}).get("state"), c.rect(st)), was, "closed and opened, it is not where it was")
    if k.role == "dialog":   # docked, then closed the same way, it opens again where it was (G4)
        a.key("ctrl_left")
        st = c.st()
        docked = (c.entry(st) or {}).get("state"), c.rect(st)
        if way == "mouse":
            a.click(*button(c, "close"))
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
            a.drag(c.grab(st), (c.grab(st)[0] + 2, c.grab(st)[1] + 2), elsewhere(c, st))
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
        to = elsewhere(c, st)
        a.drag((x, y), (x + 2, y + 3), (to[0] + 2, to[1]), to)
    elif way == "keys":
        focus(c) if k.role in ("pane", "part") else None
        a.key("W", "u", "esc")
    else:
        panes_menu(a, k.item or k.entry, "Undock", last=k.role == "window" or k.wid.startswith(PROC))
    st = c.st()
    e = c.entry(st)
    alone = e and e.get("rect") and docked_to(c, st) is None and not e.get("home") and \
        (k.role != "pane" or e["pane"] == f"session/{k.wid}")
    yes(alone, f"{k.label} is not a window of its own: {e}")


def c10(c, way):
    a, k = c.a, c.k
    st = c.st()
    # (the session's window hosting a group of others takes no tab: a tiled process window's is the waiting list)
    target = other(c) if k.role in ("session", "pane", "part") or k.tile else "session"
    if k.role == "member":   # out first
        a.drag(c.grab(st), (c.grab(st)[0] + 2, c.grab(st)[1] + 2), elsewhere(c, st))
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


def arrangement(st):
    """Every window on screen: what it holds, its state and rect; and the one with the keys."""
    return sorted((w["on"], w["panes"], sorted(w["members"]), w["state"], w["rect"]) for w in st["windows"]
                  if w["state"] not in ("min", "closed")), st["front"]


def host_rect(c, st):
    """The rect of the window the kind is docked into (a docked group is one window: contract section 1), else None."""
    host = c.k.role == "member" and docked_to(c, st)
    return c.rect(st, host) if host else None


def cascade_all(c, way, default):
    """W C, or Window > Cascade all: every window on screen floats alone, in no group (info keeps its details), each at
    a place of its own in the cascade; the kind keeps the keys. W z brings the arrangement before it back, W r the
    `default` place."""
    a, k = c.a, c.k
    was = arrangement(c.st())

    def all_():
        a.key("W", "C", "esc") if way == "keys" else win_menu(a, "Cascade all")
    all_()
    st = c.st()
    got = [w for w in st["windows"] if w["state"] not in ("min", "closed")]
    yes(all(w["state"] == "float" and len(w["panes"]) == 1 and set(w["members"]) <= ({"info:details"} if w["on"] == "info" else set())
            for w in got), f"Cascade all left a window docked, stacked or not floating: {got}")
    yes(len({tuple(w["rect"][:2]) for w in got}) == len(got), f"Cascade all put two windows at one place: {got}")
    yes(c.shown(st) and c.keys_on(st), f"Cascade all took the keys from {k.label}: {st['keys']!r}")
    a.key("W", "z", "esc") if way == "keys" else win_menu(a, "Undo")
    same(arrangement(c.st()), was, "the undo did not bring back the arrangement before Cascade all")
    all_()
    a.key("W", "r", "esc") if way == "keys" else win_menu(a, "Reset")
    st = c.st()
    s = c.entry(st, "session")
    yes(s["state"] == "auto" and tuple(s["rect"]) == c.full(st), f"after Cascade all, a reset left the session window: {s}")
    if not k.wid.startswith("session/"):   # (a box pulled out: home, in the session window)
        same(((c.entry(st) or {}).get("state"), c.rect(st)), default, "after Cascade all, a reset did not restore its default")


def c11(c, way):
    a, k = c.a, c.k
    default = (c.entry() or {}).get("state"), c.rect()
    if k.role in ("session", "pane", "member", "part"):   # beside a second window
        other(c)
        focus(c)
    st = c.st()
    c.mark()
    was, host = c.rect(st), host_rect(c, st)
    if way == "mouse":   # the title held on the workspace's top row opens the layouts bar: its first layout's left zone
        x, y = c.grab(st)
        top = st["ws"][0]
        a.drag((x, y), (x, y + 2), (a.w // 2, top + 2), (a.w // 2, top), drop=False)
        x0 = next((x for x in range(1, a.w) if (b := a.box(x, top + 1)) and b[3] == 7), None)   # (7 rows high)
        yes(x0 is not None, "the layouts bar did not open")
        a.move(x0 + 3, top + 3)
        a.release(x0 + 3, top + 3)
    elif way == "keys":
        a.key("W", "v", "esc")
    else:
        win_menu(a, "Columns")
    st = c.st()
    r = c.rect(st)
    yes(r and c.shown(st) and (r != was or host_rect(c, st) != host), f"the arrangement did not move {k.label}: {was} -> {r}")
    if way == "keys":
        a.key("W", "z", "esc")
        st = c.st()
        same((c.rect(st), host_rect(c, st)), (was, host), "z did not undo the arrangement")
    if way != "mouse":
        cascade_all(c, way, default)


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
    if k.role == "window":   # G5: v, which the session window uses, from a window of its own
        a.key("v")
        st = c.st()
        same(others(st, k), was, "v changed another window")
    a.key("esc")
    st = c.st()
    yes(not c.keys_on(st), f"Esc did not give the keys back to the window behind: keys {st['keys']!r}")
    if k.role == "part":   # G5: v in a maximized process window acts on that window: beside the tree, which has the keys
        a.key(*k.keys)
        yes(c.maxed(wid=k.home), f"{k.label}'s process window did not open maximized")
        boxes = lambda s: [p[:2] for p in others(s, k) if not p[0].startswith(PROC) and p[0] != "tree"]
        was = boxes(c.st())
        a.key("v")
        st = c.st()
        t, r = c.rect(st, "tree"), c.rect(st, k.home)
        if t:
            yes(r and r[0] == t[0] + t[2] - 1, f"v did not put the process window beside the tree: {t} {r}")
            yes("tree" in str(st["keys"]), f"v did not give the tree the keys: {st['keys']!r}")
        else:                  # (no room for the tree)
            yes(c.maxed(st, wid=k.home), "v with no room for the tree moved the window")
        same(boxes(st), was, "v changed another window")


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
    c.a = KeysetApp(a.disk, a.w, a.h, keyset=a.named, env={"SPYRIG_STATE": c.path}, **keep)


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


def placed(st) -> list:
    """Every window and pane with its state, its place and the window it is docked into, but the list of saved layouts,
    which no layout holds. (Sorted: which is in front is test_layouts' to judge.)"""
    return sorted(str((e.get("pane") or e["on"], e["state"], e.get("rect"), e.get("member"), e.get("panes")))
                  for e in st["windows"] + st["panes"] + st.get("parts", []) if "layouts" not in (e.get("pane"), e.get("on")))


def from_menu(c, way, what):
    """Window > Saved layouts > what: by the mouse, or by the menus' keys (V opens the submenu, C its last item)."""
    if way == "keys":
        c.a.key("alt_w", "v", "c")
    else:
        win_menu(c.a, "Saved layouts", what)


def layouts_list(c, way) -> dict:
    """The list window opened from the Window menu: {name: a cell on its row}."""
    a = c.a
    from_menu(c, way, "Copy, rename or delete…")
    st = c.st()
    r = c.rect(st, "layouts")
    yes(r, "the saved layouts did not open from the Window menu")
    x, y, w, h = c.screen(r, st)
    out = {}
    for row in range(y + 1, y + h - 1):
        m = re.match(r"[│|║┃]?\s*\d+\s+(?:[^\w\s]\s+)?(\w+)", a.line(row)[x:x + w])
        if m:
            out[m.group(1)] = (x + 1 + m.start(1), row)
    return out


def switch(c, way, name):
    """A layout chosen: a double-click on its row, Enter on it, or its item in the Window menu."""
    a = c.a
    if way == "menu":
        return win_menu(a, "Saved layouts", name)
    rows = layouts_list(c, way)
    yes(name in rows, f"{name} is not in the list of saved layouts: {list(rows)}")
    if way == "mouse":
        a.double(*rows[name])
    else:
        a.key("home", *["down"] * list(rows).index(name), "enter")
    yes(c.rect(wid="layouts") is None, "the saved layouts did not close on the choice")


def c15(c, way):
    """The windows saved under a name, W r, then that layout chosen: every window and pane is where it was saved. Then
    renamed, copied and deleted, Default listed beside it all along; and Default chosen gives what W r gives."""
    a, k = c.a, c.k
    if k.wid == "layouts":   # (no layout holds the list itself: judged on the session's window, moved behind it)
        a.key("esc", "W", "ctrl_left", "esc")
        if "a layouts" in a.line(a.h - 2):
            a.key("esc")
    else:
        change(c)
    want = placed(c.st())
    if way == "keys":
        a.key("alt_w", "y")
    else:
        win_menu(a, "Save the layout as…")
    a.key(*"review", "enter", "esc")
    same(placed(c.st()), want, "saving the layout moved a window")
    c.mark()
    a.key("W", "r", "esc")
    default = placed(c.st())
    yes(default != want, "W r left every window where it was")
    switch(c, way, "review")
    same(placed(c.st()), want, "the layout chosen did not put every window back")
    switch(c, way, "Default")
    same(placed(c.st()), default, "Default is not what W r gives")
    same(list(layouts_list(c, way)), ["Default", "review"], "the layouts listed")
    a.key("end", "r", *["\x7f"] * 6, *"mine", "enter")
    a.key("esc")
    same(list(layouts_list(c, way)), ["Default", "mine"], "after a rename")
    a.key("end", "c", *["\x7f"] * 12, *"other", "enter")
    a.key("esc")
    same(sorted(layouts_list(c, way)), ["Default", "mine", "other"], "after a copy")
    a.key("esc")
    a.key("W", "r", "esc")
    switch(c, way, "other")
    same(placed(c.st()), want, "the copy lost the arrangement")
    names = list(layouts_list(c, way))
    a.key("end", "d", "d", "esc")
    same(list(layouts_list(c, way)), names[:-1], "after a delete")
    a.key("esc")
    a.key("W", "r", "esc")
    switch(c, way, names[1])
    same(placed(c.st()), want, "the other layout lost its arrangement with the delete")


CHECKS = {"C1": c1, "C1b": c1b, "C2": c2, "C3": c3, "C4": c4, "C5": c5, "C6": c6, "C7": c7, "C8": c8, "C9": c9,
          "C10": c10, "C11": c11, "C12": c12, "C13": c13, "C14": c14, "C15": c15}

def table(text) -> dict:
    """{cell: (gap, reason)} from lines of "kind/capability/way", the gap's id and the reason, two spaces apart."""
    out = {}
    for line in text.strip().splitlines():   # (none in an empty table)
        cell, gap, why = re.split(r"\s{2,}", line.strip(), 2)
        out[tuple(cell.split("/"))] = (gap, why)
    return out


def reason(text) -> str:
    """A failure's reason as EXPECTED pins it: its first line without "AssertionError: ", up to the first ": " (what
    follows is the state that differed), each number as #."""
    first = re.sub(r"^AssertionError: ", "", text.split("\n", 1)[0])
    return re.sub(r"\d+", "#", first.split(": ", 1)[0]).strip()


# The cells that fail at this build: none. A gap left open is a line here, "kind/capability/way  gap  reason", with the gap
# that keeps it red (contract section 5, a departure of section 4, or the capability) and the reason it fails: the suite
# stays green while it fails for that reason, and fails when one fails another way, skips, or passes (take it out then),
# as when any other cell fails. At 160x45, the look the suite runs (mono and terminal judge alike there).
EXPECTED = table("")

# At 78x24 and 46 columns (SPYRIG_CONTRACT=all), the cells that fail there and not at 160x45, or fail another way: none.
# A cell with no physical room at a size is the owner's to decide, not one to list here. OFF_SMALL: EXPECTED's cells
# that do not fail there (the process tree's skip: it is hidden under 47 columns).
SMALL = {78: {}, 46: {}}
OFF_SMALL = {78: set(), 46: set()}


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


def run_cell(disk, cell, look, keyset="Default"):
    """("pass" | "fail" | "skip", what went wrong, the screens before and after the action judged; or why it skipped).
    A window of its own judged on C12 starts with the session window's tree showing, so `v` there would hide it (G5)."""
    label, cap, way = cell
    k = BY_LABEL[label]
    w, h, theme, icons = look
    if k.view == "tree" and w < 47:
        return "skip", "the process tree is hidden under 47 columns"
    path = os.path.join(disk.root, f"state-{'-'.join(cell).replace(' ', '_')}-{w}x{h}-{theme}-{keyset}.json")
    view = "tree" if cap == "C12" and k.role == "window" else k.view
    a = c = None
    try:
        a = KeysetApp(disk, w, h, keyset=keyset, view=view, theme=theme, icons=icons, env={"SPYRIG_STATE": path})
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


def run_all(looks, names=None, jobs=None, keyset="Default", way=None):
    """{(cell, look): (result, text)}; `way`: only the cells done that way."""
    disk, rows, lone = Disk(), RowsDisk(), LoneDisk()
    try:
        todo = [(cell, look) for look in looks for cell in cells(names) if way in (None, cell[2])]
        pick = lambda cell: lone if BY_LABEL[cell[0]].lone else rows if cell[:2] in ON_ROWS or BY_LABEL[cell[0]].home == "info" \
            or cell[0] == "info's task list" else disk   # (info's details show while it lists a task: RowsDisk's; its
        #                                                  task list with them docked under it, unlike the info kind)
        with ThreadPoolExecutor(jobs or min(12, max(4, (os.cpu_count() or 4) - 2))) as pool:
            got = list(pool.map(lambda t: run_cell(pick(t[0]), *t, keyset), todo))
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
    size = os.environ.get("SPYRIG_CONTRACT", "")
    got = run_all(LOOKS if size == "all" else [l for l in LOOKS if str(l[0]) == size] or LOOKS[:1], sys.argv[1:] or None,
                  keyset=os.environ.get("SPYRIG_KEYSET") or "Default")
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
