"""The explorer: long random play of the windows by real events (keys, clicks, drags), with the window contract's rules
checked after every step, so that a combination nobody thought of is still tried. Each action is kept by its meaning
("drag help's title to the frame's left edge"), found on the screen again when it is replayed; a failing run is then cut
down to the fewest actions that still break the same rule (shrink).

Run alone: python3 explorer.py [runs] [first seed] [steps] prints every distinct failure with its shortest steps.
The clock is the explorer's own, so a seed always plays the same."""
import json, random, sys, time, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (str(HERE.parent), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
import dashboard as d
from test_frame import dash_in
from test_mouse import draw

SIZES = ((160, 45), (120, 36), (78, 24))
DOC, TREE, NO_BOX = d.Dashboard.DOC, d.Dashboard.TREE, d.Dashboard.NO_BOX
DIALOGS = {"help": "?", "settings": "o", "info": "i", "waits": "w", "timeline": "H", "overview": "m", "keysets": "K",
           "layouts": "L"}
ARRANGE = ("d", "u", "m", "x", "t", "v", "o", "c", "C", "s", "e", "left", "right", "up", "down", "ctrl_left", "ctrl_right")
FRAME_EDGES = ("L", "R", "TL", "TR", "BL", "BR")


class Broken(Exception):
    """A rule broken: its name and what was seen."""

    def __init__(self, rule, seen):
        super().__init__(f"{rule}: {seen}")
        self.rule, self.seen = rule, seen


class Play:
    """One app in memory, played by events as the terminal sends them, drawn after each."""

    previews = True   # whether preview() can tell

    def __init__(self, size=(160, 45), check=True, only=None):
        self.now = 1796135400.0
        self.patch = unittest.mock.patch("time.time", lambda: self.now)
        self.patch.start()
        self.W, self.H = size
        self.checking = check
        self.dash = dash_in(icons="symbols")
        self.dash.deploys, self.dash.logs = None, {}
        for p in [p for p in self.dash._ns if only and p not in only]:   # (`only`: the processes there are)
            del self.dash._ns[p]
        self.lines = None
        self.frame()

    def end(self):
        self.patch.stop()

    # ---------- events ----------
    def frame(self):
        self.lines = draw(self.dash, self.W, self.H)
        self.once()

    def once(self):
        """No window or box is there twice, in a drag too: a window of its own, docked into one, or the one dragged."""
        desk = self.desk
        wins = {id(w): w for w in [*desk.view, *desk.wins, *([desk.drag["win"]] if desk.drag else [])]}.values()
        held = [p for w in wins for p in (*w.panes, *w.members)]
        twice = sorted({p for p in held if held.count(p) > 1})
        self.rule(not twice, "a window is there once", f"twice: {twice} in {list(wins)}")

    def key(self, *keys):
        for k in keys:
            self.now += 1
            self.dash.key(k)
            self.frame()

    def event(self, kind, x, y, button=0):
        ev = d.Mouse(kind, x, y, button)
        ev.hit = d.hit_at(self.lines, x, y)
        if kind == "press":
            self.dash.key(ev)
        elif self.dash.mouse_hold(ev):
            self.dash.key(ev)
        self.frame()

    def dash_proc(self, p):
        """Whether the box `p`, chosen while process windows are in the boxes' place, shows as its process's window."""
        return self.dash.proc_of(self.keys_on()) is not None and self.dash.proc_of(self.keys_on()).endswith(f":{p}")

    def under_dialog(self, p):
        """Whether only floating windows cover the session's window, filling the workspace: it stays behind them, whoever
        has the keys (Desk.raise_)."""
        w = self.desk.win_of(p) or self.desk.win_of(DOC)
        return w is not None and w.on == DOC and w.flows and not (w.max or w.min)

    def click(self, at, n=1):
        self.now += 2
        for _ in range(n):
            self.now += .1
            self.event("press", *at)
            self.event("release", *at)

    # ---------- what is on the screen ----------
    @property
    def desk(self):
        return self.dash.desk()

    def shown(self):
        return [p for p in self.dash._rects if p != NO_BOX]

    def probe(self, x, y):
        ev = d.Mouse("press", x, y, 0)
        ev.hit = d.hit_at(self.lines, x, y)
        return ev

    def grab(self, p):
        """A cell a hand would drag `p` by: its name, or its window's title line; None: covered, or not on screen."""
        dash, desk, top = self.dash, self.desk, self.dash._ws[0]
        if (at := self.tab_cell(p)) is not None:     # (behind another in its stack: its name on that one's title line)
            return at
        r = dash._rects.get(p) or (desk.member_rects.get(p) if p == DOC else None)
        w = desk.win_of(p)
        if r is None and p == DOC and w is not None and w in desk.view:
            r = w.rect
        if r is None:
            return None
        found = None
        for x in range(r[0] + 1, r[0] + r[2] - 1):
            ev = self.probe(x, top + r[1])
            over = desk.hit(x, r[1])
            if over is None or dash.button_at(ev) is not None:
                continue
            hit = ev.hit or {}
            if "tab" in hit:                         # (another window's name)
                continue
            if hit.get("label") == p:
                return x + 1 if (self.probe(x + 1, top + r[1]).hit or {}).get("label") == p else x, top + r[1]
            if "label" not in hit and w is not None and over[0] is w and w.on == p and r[1] == w.rect[1] and \
                    over[1] == "move":
                if "name" in hit:                    # (its name always moves it; the line beside it, shared with a
                    return x, top + r[1]             # window above, resizes both: contract C2)
                found = found or (x, top + r[1])
        return found

    def tab_cell(self, p):
        """The cell of the name of `p`, stacked behind another window, on the title line; None: it has none there."""
        w = self.desk.win_of(p)
        if w is None or w not in self.desk.view or p not in w.tabs or w.on == p:
            return None
        y = w.rect[1]
        return next(((x, self.top() + y) for x in range(w.rect[0] + 1, w.rect[0] + w.rect[2] - 1)
                     if (over := self.desk.hit(x, y)) is not None and over[0] is w
                     and (self.probe(x, self.top() + y).hit or {}).get("tab") == p), None)

    def session_window(self):
        """(whether the session's window is minimized, what is docked in it)."""
        w = self.desk.win_of(DOC)
        return w.min, list(w.members)

    def tab_shown(self, p):
        on = self.desk.win_of(p).on
        return on == p and (p == DOC or self.dash.front_child() == p)

    def button(self, p, what, own=True):
        """The cell of `p`'s - □ or ✕: its window's, else (`own`) the one a docked window or a pane has of its own."""
        dash, top = self.dash, self.dash._ws[0]
        r = dash._rects.get(p) or (self.desk.win_of(p).rect if p == DOC and self.desk.win_of(p) in self.desk.view else None)
        if r is None:
            return None
        for x in range(r[0] + r[2] - 1, r[0], -1):
            b = dash.button_at(self.probe(x, top + r[1]))
            if b == ("pane", what, p) or own and b in (("p" + what, p), ("p" + what, dash.proc_of(p))):
                return x, top + r[1]
        return None

    def to(self, where, p):
        """The cell a drag ends on: ("edge", name), ("mid",), ("band", window, side), ("title", window)."""
        top, W, H = self.dash._ws[0], self.desk.W, self.desk.H
        if where[0] == "edge":
            e = where[1]
            x = 0 if "L" in e else W - 1 if "R" in e else W // 2
            y = 0 if "T" in e else H - 1 if "B" in e else H // 2
            return x, top + y
        if where[0] == "mid":
            return W // 2 + 3, top + H // 2 + 1
        r = self.dash._rects.get(where[1])
        if r is None or where[1] == p:
            return None
        x, y, w, h = r
        if where[0] == "title":
            return x + w // 2, top + y
        side = where[2]
        return {"left": (x + 2, y + h // 2), "right": (x + w - 3, y + h // 2), "top": (x + w // 2, y + 2),
                "bottom": (x + w // 2, y + h - 2)}[side][0], top + {"left": y + h // 2, "right": y + h // 2, "top": y + 2,
                                                                 "bottom": y + h - 2}[side]

    def carry(self, p, where):
        """`p` grabbed and carried to `where`, not let go: the pointer's cell, None when that cannot be done."""
        at = self.grab(p)
        end = self.to(where, p) if at is not None else None
        if end is None:
            return None
        self.now += 2
        self.event("press", *at)
        mid = (self.desk.W // 2, self.dash._ws[0] + self.desk.H // 2)
        for x, y in ((at[0] + 3, at[1] + 1), mid, ((mid[0] + end[0]) // 2, (mid[1] + end[1]) // 2), end):
            self.event("drag", x, y)
        return end

    def preview(self):
        """Where the frost says a drop would put what is dragged, None: nowhere in particular."""
        dd = self.dash.__dict__.get("doc_drag")
        if dd is not None and dd.get("moved") and not dd.get("split"):
            return tuple(dd["rect"]) if dd.get("rect") and (dd.get("hover") or ("float",))[0] != "float" else None
        got = self.dash.drop_rect() if self.desk.drag is not None and self.desk.drag["moved"] else None
        return tuple(got) if got else None

    def layout(self):
        """Where everything is, as a user sees it: each window's and pane's place, what is minimized or closed."""
        dash = self.dash
        rows = {r["on"]: r["state"] for r in dash.window_rows()}
        return {"rects": {p: tuple(r) for p, r in dash._rects.items()}, "states": rows,
                "out": sorted(dash.__dict__.get("_parts") or {}), "page": getattr(dash, "page", 0)}

    def keys_on(self):
        return self.dash.active_pane()

    def process_with_keys(self):
        """The process window whose listing or details have the keys, None: neither."""
        me = self.keys_on() or ""
        return me.rsplit("/", 1)[0] if me.startswith("proc:") and me.endswith(("/list", "/detail")) else None

    def is_open(self, name):
        return name in self.dash.open_overlays()

    def listed(self):
        """{window or pane: its state}, as the window list has them."""
        return {r["on"]: r["state"] for r in self.dash.window_rows()}

    def choose(self, p):
        """`p` clicked in the window list."""
        self.now += 2
        self.dash.list_click(p)
        self.frame()

    def shut(self, name):
        """A dialog closed by its ✕."""
        self.dash.close_pane(name)
        self.frame()

    def pulled_out(self):
        return list(self.dash.__dict__.get("_parts") or {})

    def boxes(self):
        """{box: its state} of the session's window."""
        return {r["on"]: r["state"] for r in self.dash.window_rows() if r.get("doc")}

    def session_rect(self):
        w = self.desk.win_of(DOC)
        return tuple(w.rect) if w is not None and w in self.desk.view else None

    def places(self):
        return self.dash._rects

    def top(self):
        """The workspace's first row on the screen."""
        return self.dash._ws[0]

    def room(self):
        return self.desk.W, self.desk.H

    # ---------- the actions ----------
    def do(self, act):
        """One action; False: it is not possible here (nothing was done)."""
        what, *a = act
        if what == "open":
            if self.is_open(a[0]):
                return False
            self.key(DIALOGS[a[0]])
        elif what == "key":
            self.key(a[0])
        elif what == "win":
            self.key("W", a[0])
            self.leave()
        elif what == "drag":
            w = self.desk.win_of(a[0]) if self.previews else None
            group = list(w.docked) if w is not None and w.panes == [a[0]] and a[0] != DOC else []
            end = self.carry(a[0], tuple(a[1]))
            if end is None:
                return False
            pre = self.preview()
            self.event("release", *end)
            self.landed(a[0], pre, a[1], group)
            self.leave()
        elif what == "drag_esc":
            was = self.layout()
            end = self.carry(a[0], tuple(a[1]))
            if end is None:
                return False
            self.key("esc")
            self.event("release", *end)
            self.same("Esc takes a drag back", was, self.layout(), f"drag {a[0]} to {a[1]}, Esc")
        elif what == "drag_key":                      # a key while the button is held
            end = self.carry(a[0], tuple(a[1]))
            if end is None:
                return False
            self.key(*a[2])
            self.event("drag", end[0] - 2, end[1])
            self.event("release", end[0] - 2, end[1])
            self.leave()
        elif what == "button":
            at = self.button(a[0], a[1])
            if at is None:
                return False
            self.click(at)
        elif what == "resize":
            r, top = self.places().get(a[0]), self.top()
            if r is None:
                return False
            at = {"right": (r[0] + r[2] - 1, top + r[1] + r[3] // 2), "left": (r[0], top + r[1] + r[3] // 2),
                  "bottom": (r[0] + r[2] // 3, top + r[1] + r[3] - 1)}[a[1]]
            self.now += 2
            self.event("press", *at)
            end = (at[0] + a[2], at[1]) if a[1] != "bottom" else (at[0], at[1] + a[2] // 3)
            end = max(0, min(self.W - 1, end[0])), max(top, min(top + self.room()[1] - 1, end[1]))
            self.event("drag", (at[0] + end[0]) // 2, (at[1] + end[1]) // 2)
            self.event("drag", *end)
            self.event("release", *end)
        elif what == "show":
            if a[0] not in self.listed() or a[0] in (self.keys_on(), self.process_with_keys()):   # (on the one
                #                                                       with the keys: collapses or minimizes it)
                return False
            away = self.session_window()[0] and a[0] in self.boxes()
            self.choose(a[0])
            small, members = self.session_window()    # (minimized: its group comes back whole, a process in the boxes' place)
            whole = away and not small and any(m.startswith("proc:") for m in members)
            here = self.keys_on() if self.dash_proc(a[0]) else a[0]
            said = self.said()                        # (the app may say why it cannot)
            self.rule(whole or self.visible(here) or self.under_dialog(here) or "no room" in said, "a window chosen in the window list shows", f"{a[0]} chosen: not on screen")
        elif what == "click":
            r = self.places().get(a[0])
            if r is None:
                return False
            x, y = r[0] + r[2] // 2, r[1] + r[3] // 2
            self.click((x, self.top() + y))
        elif what == "tab":                           # the name of a window stacked behind another clicked
            at = self.tab_cell(a[0])
            if at is None:
                return False
            self.click(at)
            self.rule(self.tab_shown(a[0]), "a click on a stack's name shows that window", f"{a[0]} clicked: {self.keys_on()} has the keys")
        elif what == "size":
            self.W, self.H = a
            self.frame()
        else:
            raise ValueError(act)
        if self.checking:
            self.rules()
        return True

    def said(self):
        """The message the app shows, "": none."""
        return self.dash.flash_text() or ""

    def leave(self):
        """Out of window mode and of the offer to fill the room beside a docked window."""
        for _ in range(3):
            if self.desk.assist or self.desk.fly or self.dash.__dict__.get("winmode"):
                self.key("esc")

    # ---------- the rules ----------
    def rule(self, ok, rule, seen):
        if self.checking and not ok:
            raise Broken(rule, seen)

    def same(self, rule, was, now, how):
        if was == now or was["page"] != now["page"]:   # (the keys went to a box on another page: other boxes show)
            return
        diff = []
        for k in ("rects", "states"):
            for p in sorted({*was[k], *now[k]}):
                if was[k].get(p) != now[k].get(p):
                    diff.append(f"{p}: {was[k].get(p)} -> {now[k].get(p)}")
        if was["out"] != now["out"]:
            diff.append(f"pulled out: {was['out']} -> {now['out']}")
        self.rule(not diff, rule, f"{how}: " + "; ".join(diff[:5]))

    def visible(self, p):
        """Whether any cell of `p` is on the screen, not under windows in front."""
        if NO_BOX in self.dash._rects and p == self.keys_on() and p in self.dash.order + [*self.dash.shut()] and p not in self.dash._rects:
            p = DOC                                   # (the session's window with no box left has the keys itself)
        p = self.dash.part_window(p) or p             # (a box pulled out: its window)
        r = self.dash._rects.get(p)
        if r is None:
            if p != DOC:
                return False
            w = self.desk.win_of(DOC)
            return w is not None and w in self.desk.view
        w = self.desk.win_of(p) if p in self.desk.panes else self.desk.win_of(self.dash.proc_of(p) or DOC)
        if w is None or w not in self.desk.view:
            return False
        front = [v.rect for v in self.desk.view[self.desk.view.index(w) + 1:]]
        x, y, ww, hh = r
        return any(not any(a <= cx < a + c and b <= cy < b + e for a, b, c, e in front)
                   for cy in range(y, y + hh) for cx in range(x, x + ww, 2))

    def landed(self, p, pre, where, group=()):
        """A drop puts what was dragged where the frost showed (`group`: the windows docked into it, which go along: the
        frost is the whole group's)."""
        if pre is None:
            return
        got = self.dash._rects.get(p) or self.dash._rects.get(f"{DOC}/{p}")
        if got is None:
            home = self.dash.part_of(p)
            got = self.dash._rects.get(home) if home else None
        if got is None and p == DOC and self.desk.win_of(DOC) in self.desk.view:
            got = self.desk.win_of(DOC).rect
        if p == DOC and where[0] != "edge" and self.desk.host_of(p) is not None and p in self.desk.member_rects:
            got = self.desk.member_rects[p]          # (docked into a window; at an edge its whole group goes there)
        elif p == DOC or got is None:
            w = self.desk.win_of(p)
            got = w.rect if w is not None else got
        self.rule(got is not None, "a drop keeps the window on screen", f"{p} dropped on {where}: gone")
        if self.dash.proc_part(p) and self.dash.part_window(p) is None:   # (docked, its name is the process's: the whole window)
            got = self.dash._rects.get(self.dash.proc_of(p)) or got
        w = self.desk.win_of(p)
        both = [got, *(r for q, r in self.dash._rects.items() if (q in group or self.desk._part_of(q) == p) and self.desk.win_of(q) is w)]
        x, y = min(r[0] for r in both), min(r[1] for r in both)      # (info goes with its details, or alone out of a group)
        whole = x, y, max(r[0] + r[2] for r in both) - x, max(r[1] + r[3] for r in both) - y
        if w is not None and w.docked and w.panes == [p]:
            whole = tuple(w.rect)                                    # (what is docked in it goes with it)
        own = self.dash._rects.get(p) or got
        off = min(max(abs(a - b) for a, b in zip(pre, r)) for r in (whole, own))
        self.rule(off <= 1, "a drop lands where the preview showed", f"{p} dropped on {where}: shown {pre}, landed {tuple(got)}")

    def rules(self):
        """What holds on every frame, whatever was done."""
        dash, desk = self.dash, self.desk
        for y, row in enumerate(self.lines):
            n = sum(d.cell_len(s.text) for s in row if not s.control)
            self.rule(n == self.W, "every row fills the screen's width", f"row {y} is {n} cells of {self.W}")
        for w in desk.view:
            x, y, ww, hh = w.rect
            self.rule(x >= 0 and y >= 0 and x + ww <= desk.W and y + hh <= desk.H and ww > 0 and hh > 0,
                      "every window is inside the workspace", f"{w.on} at {w.rect} in {desk.W}x{desk.H}")
        for i, w in enumerate(desk.view):
            x, y, ww, _h = w.rect
            if len(w.tabs) < 2 or any(a < x + ww and x < a + c and b <= y < b + e for a, b, c, e in (v.rect for v in desk.view[i + 1:])):
                continue
            names = {t for cx in range(x, x + ww) if (t := (self.probe(cx, self.top() + y).hit or {}).get("tab"))}
            line = "".join(s.text for s in self.lines[self.top() + y] if not s.control)
            self.rule(names == {*w.tabs} - {w.on} or len(names) == 1 and f"+{len(w.tabs) - 1}" in line,
                      "a stack's title line names every window in it", f"{w.tabs}, {w.on} in front: {sorted(names)} in {line}")
        rects = [(p, r) for p, r in desk.member_rects.items() if desk.host_of(p) == desk.host_of(DOC)]
        for i, (p, a) in enumerate(rects):
            for q, b in rects[i + 1:]:
                if self.dash.group_hides(desk.win_of(p), p) or self.dash.group_hides(desk.win_of(q), q):
                    continue
                ox, oy = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]), min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
                self.rule(ox <= 1 or oy <= 1, "windows docked together do not overlap", f"{p} {tuple(a)} and {q} {tuple(b)}")
        names = [n for r in dash.window_rows() for n in r["panes"]]
        twice = sorted({n for n in names if names.count(n) > 1})
        self.rule(not twice, "the window list names each window once", f"twice: {twice}")
        boxes = {dash.part_of(n) or n for n in names}
        lost = [b for b in dash.order if b not in boxes]
        self.rule(not lost, "every process's box is in the window list", f"missing: {lost}")
        keys = dash.active_pane()
        if desk.view and keys not in (None, NO_BOX) and not dash.menu_bar().active:
            self.rule(self.visible(keys) or self.under_dialog(keys), "the window with the keys is on the screen", f"{keys} has the keys, not visible")
        if NO_BOX in dash._rects and dash.boxes_out():
            beside = [w for w in dash.boxes_out() if desk.host_of(w) is not None and desk.host_of(w) == desk.host_of(DOC)]
            self.rule(not beside, "no box is docked beside an empty session window", f"{beside}")


# ---------- the round trips: a law tried at a point of the play ----------
def undo_law(s, act):
    """W z takes back one arrangement, whole."""
    was, me = s.layout(), act[1] if act[0] != "win" else s.keys_on()
    w = s.desk.win_of(me) if s.previews else None
    own = w is not None and me in w.panes and s.desk.floating_dialog(w) and (act[0] != "win" or act[1] in ("m", "x"))
    if not s.do(act):
        return False
    if s.layout() == was or own:                     # (a dialog moved about by the mouse is not undone: Desk.remember)
        return False
    s.key("W", "z")
    s.leave()
    s.same("W z takes back the last arrangement", was, s.layout(), f"{act} then W z")
    return True


def twice_law(s, k):
    """W x twice: as it was."""
    was = s.layout()
    if s.listed().get(s.keys_on()) in (None, "min", "closed"):   # (nothing on screen to maximize)
        return False
    s.do(("win", k))
    if s.layout() == was or "max" not in s.layout()["states"].values():   # (it filled the workspace already: restored,
        return False                                                      # and the next W x is another window's)
    s.do(("win", k))
    s.same("maximize then restore puts a window back", was, s.layout(), f"W {k} twice on {s.keys_on()}")
    return True


def minimize_law(s):
    """Minimized, then clicked in the window list: as it was."""
    was, me = s.layout(), s.keys_on()
    if s.listed().get(me) in (None, "min", "closed"):
        return False
    s.do(("win", "m"))
    if s.layout() == was:
        return False
    s.choose(me)
    s.same("minimize then restore puts a window back", was, s.layout(), f"W m on {me}, then its window list entry")
    return True


def dialog_law(s, name):
    """A dialog opened and closed leaves every other window where it was."""
    if s.is_open(name):
        return False
    was = s.layout()
    s.do(("open", name))
    if not s.is_open(name):
        return False
    s.shut(name)
    s.same("a dialog opened and closed changes nothing else", was, s.layout(), f"{name} opened and closed")
    return True


def reset_law(s):
    """W r: section 2's defaults, the same whatever was done before."""
    s.key("W", "r")
    s.leave()
    s.rule(not s.pulled_out(), "W r brings every pulled-out pane home", f"{s.pulled_out()}")
    r = s.session_rect()
    s.rule(r == (0, 0, *s.room()), "W r fills the workspace with the session window", f"{r}")
    left = [p for p, state in s.boxes().items() if state != "auto"]
    s.rule(not left, "W r shows every box", f"{left}")
    return True


def edge_law(s, p, edge):
    """Any window or pane carried by its title to a frame edge shows where it would dock (contract C7)."""
    was = s.layout()
    end = s.carry(p, ("edge", edge))
    if end is None:
        return False
    if s.previews and s.desk.drag is not None and s.desk.drag["grip"] != "move":   # (only its corner was free to grab: a border)
        s.key("esc")
        s.event("release", *end)
        return False
    pre = s.preview()
    s.key("esc")
    s.event("release", *end)
    s.rule(pre is not None or not s.previews, "a window carried to a frame edge shows its docking preview", f"{p} carried to {edge}: no preview")
    s.same("Esc takes a drag back", was, s.layout(), f"drag {p} to {edge}, Esc")
    return True


LAWS = {"undo": undo_law, "twice": twice_law, "minimize": minimize_law, "dialog": dialog_law, "reset": reset_law, "edge": edge_law}


def step(s, act):
    """An action or a law (("law", name, …)); an error in the app is a broken rule too."""
    try:
        return LAWS[act[1]](s, *act[2:]) if act[0] == "law" else s.do(act)
    except Broken:
        raise
    except Exception as e:
        import traceback
        at = traceback.extract_tb(e.__traceback__)[-1]
        raise Broken(f"the app never fails ({type(e).__name__} in {at.name})", f"{act}: {e}") from e


def pick(s, r):
    """A random action that a hand could make now."""
    shown = s.shown()
    p = r.choice(shown) if shown else DOC
    grabbable = r.choice([*shown, DOC])

    def target():
        k = r.random()
        if k < .4:
            return ("edge", r.choice(FRAME_EDGES))
        if k < .55:
            return ("mid",)
        return ("band", r.choice(shown or [DOC]), r.choice(("left", "right", "top", "bottom"))) if k < .85 else ("title", r.choice(shown or [DOC]))
    drag = lambda: ("drag", grabbable, target())
    hidden = [q for w in s.desk.view for q in w.tabs if q != w.on] if s.previews else []
    tabs = [(8, lambda: ("tab", r.choice(hidden))), (8, lambda: ("drag", r.choice(hidden), target()))] if hidden else []
    make = [*tabs, (18, drag), (5, lambda: ("drag_esc", grabbable, target())),
            (3, lambda: ("drag_key", grabbable, target(), r.choice((("v",), ("enter",), ("W", "d"), ("W", "u"), ("W", "z"), ("W", "m"))))), (14, lambda: ("win", r.choice(ARRANGE))),
            (9, lambda: ("open", r.choice(list(DIALOGS)))), (6, lambda: ("key", r.choice(("v", "enter", "next", "prev", "esc", "down", "right", "ctrl_up", "ctrl_down", "ctrl_left", "ctrl_right")))),
            (6, lambda: ("button", p, r.choice(("min", "max", "close")))), (5, lambda: ("resize", p, r.choice(("left", "right", "bottom")), r.choice((-20, -9, 9, 20)))),
            (6, lambda: ("show", r.choice(list(s.listed())))), (4, lambda: ("click", p)),
            (8, lambda: ("law", "undo", r.choice((drag(), ("win", r.choice(ARRANGE)))))), (3, lambda: ("law", "twice", "x")),
            (4, lambda: ("law", "minimize")), (4, lambda: ("law", "dialog", r.choice(list(DIALOGS)))), (2, lambda: ("law", "reset")),
            (5, lambda: ("law", "edge", grabbable, r.choice(FRAME_EDGES)))]
    return r.choices([m for _n, m in make], [n for n, _m in make])[0]()


def start(size, make=None):
    return (make or Play)(size[:2], **({"only": size[2:]} if size[2:] else {}))


def play(size, acts, make=None):
    """Play `acts` on a fresh app: the rule broken (Broken), None: none. `size`: (columns, rows), and the one process
    there is, None or left out: nine."""
    s = start(size, make)
    try:
        for act in acts:
            step(s, act)
    except Broken as b:
        return b
    finally:
        s.end()
    return None


def explore(seed, steps=30, sizes=SIZES, make=None):
    """One random run: (size, the actions tried, what broke) or None. (One that proved not possible is kept too: trying it
    may have moved the keys, or the clock.)"""
    r = random.Random(seed)
    size = r.choice(sizes) + (("main",) if make is None and seed % 5 == 4 else ())   # (a session with one process)
    s, done = start(size, make), []
    try:
        for _ in range(steps):
            act = pick(s, r)
            done.append(act)
            step(s, act)
    except Broken as b:
        return size, done, b
    finally:
        s.end()
    return None


def shrink(size, acts, rule):
    """The fewest of `acts` that still break `rule`."""
    fails = lambda some: (b := play(size, some)) is not None and b.rule == rule
    if not fails(acts):
        return None                                  # (does not replay)
    n = max(1, len(acts) // 2)
    while n:
        i = 0
        while i < len(acts):
            less = acts[:i] + acts[i + n:]
            if fails(less):
                acts = less
            else:
                i += n
        n //= 2
    return acts


def one(args):
    seed, steps = args
    got = explore(seed, steps)
    if got is None:
        return None
    size, acts, b = got
    short = shrink(size, acts, b.rule)
    if short is None:
        return seed, size, b.rule, b.seen, acts, False
    return seed, size, b.rule, play(size, short).seen, short, True


def main(argv):
    from concurrent.futures import ProcessPoolExecutor
    import os
    runs, first, steps = (int(a) for a in [*argv, *("200", "0", "30")[len(argv):]])
    found, t = {}, time.time()
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
        for got in pool.map(one, [(first + i, steps) for i in range(runs)], chunksize=4):
            if got:
                found.setdefault(got[2], []).append(got)
    bad = sum(map(len, found.values()))
    print(f"{runs} runs of {steps} steps in {time.time() - t:.0f} s: {bad} broke a rule, {len(found)} rules")
    for rule, got in sorted(found.items(), key=lambda kv: -len(kv[1])):
        print(f"\n## {rule}  ({len(got)} runs)")
        for seed, size, _r, seen, acts, again in sorted(got, key=lambda g: (not g[5], len(g[4])))[:6]:
            print(f"  seed {seed} {size[0]}x{size[1]}{'' if again else ' (does not replay)'}: {seen}")
            print("     " + json.dumps(acts))


if __name__ == "__main__":
    main(sys.argv[1:])
