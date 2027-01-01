"""The window rules' shared pieces (split out of windows.py, redesign phase 2.0): the sizes and docks, the
window commands, buttons(), seams(), largest_free(), the Win and the lenient readers of saved places. Pure."""
from __future__ import annotations

import math

MIN_W, MIN_H = 18, 4
EPS = 1e-6
UNDO = 20
KEEP = 50                # process panes whose place is saved, the newest; `fixed` panes are always saved
BAR_W, BAR_H = 13, 7     # the layouts bar: cells per layout, its height (a 1-cell border)
BUTTON_W = 3             # cells of each of - + X on a window's top border
SLIP = 2                 # columns a pressed title moves sideways before its window does
# a dock is a part of the area, in fractions: left, top, right, bottom
LEFT, RIGHT = (0, 0, .5, 1), (.5, 0, 1, 1)
TOP, BOTTOM = (0, 0, 1, .5), (0, .5, 1, 1)   # full width
TL, TR, BL, BR = (0, 0, .5, .5), (.5, 0, 1, .5), (0, .5, .5, 1), (.5, .5, 1, 1)
DOCKS = {"L": LEFT, "R": RIGHT, "TL": TL, "TR": TR, "BL": BL, "BR": BR}
# (the top and bottom halves second, so a narrow bar keeps them, then "Keep maximize and add the full width top dock layout from the top-half layout.")
LAYOUTS = [[LEFT, RIGHT], [TOP, BOTTOM], [(0, 0, 2 / 3, 1), (2 / 3, 0, 1, 1)], [LEFT, TR, BR], [TL, TR, BL, BR],
           [(0, 0, 1 / 3, 1), (1 / 3, 0, 2 / 3, 1), (2 / 3, 0, 1, 1)], [(0, 0, .25, 1), (.25, 0, .75, 1), (.75, 0, 1, 1)]]
# Ctrl+arrow: (where it is, arrow) -> where it goes ("" comes off, "min" minimizes)
STEPS = {(None, "left"): "L", (None, "right"): "R", (None, "up"): "max", (None, "down"): "min",
         ("max", "down"): "", ("max", "left"): "L", ("max", "right"): "R",
         ("L", "right"): "", ("R", "left"): "", ("L", "up"): "TL", ("L", "down"): "BL", ("R", "up"): "TR", ("R", "down"): "BR",
         ("TL", "down"): "L", ("BL", "up"): "L", ("TR", "down"): "R", ("BR", "up"): "R",
         ("TL", "right"): "TR", ("TR", "left"): "TL", ("BL", "right"): "BR", ("BR", "left"): "BL",
         ("TL", "up"): "max", ("TR", "up"): "max", ("BL", "down"): "min", ("BR", "down"): "min"}
COMMANDS = [("a", "layouts"), ("t", "tile"), ("v", "columns"), ("o", "rows"), ("c", "cascade"), ("C", "cascade all"),
            ("s", "stack"), ("e", "unstack"), ("m", "minimize"), ("x", "maximize"), ("w", "close"), ("M", "minimize all"), ("z", "undo"),
            ("r", "reset")]
FIXED = frozenset(("main", "tree", "deploys", "header",
                   "help", "viewer", "settings", "info", "waits", "picker", "timeline", "overview", "layouts", "keysets"))


def over(a, b) -> bool:
    """Whether two docks overlap."""
    return a[0] < b[2] - EPS and b[0] < a[2] - EPS and a[1] < b[3] - EPS and b[1] < a[3] - EPS


def buttons(x: int, w: int, close: bool = True) -> dict[str, tuple[int, int]]:
    """The cells (first, end) of the buttons on the top border of a window at column x, w wide: "min", "max", "close",
    the close mark rightmost, two border cells right of it. A narrow window loses min first, then max, close last.
    close=False: a window that is never closed (Desk `keep`) has only min and max, max rightmost."""
    order = ("min", "max", "close") if close else ("min", "max")
    names = [n for i, n in enumerate(order) if w >= BUTTON_W * (len(order) - i) + 6]
    end = x + w - 2
    return {n: (end - BUTTON_W * (len(names) - i), end - BUTTON_W * (len(names) - i - 1)) for i, n in enumerate(names)}


def seams(rects, loose=()) -> dict:
    """Windows placed edge to edge share one line: {key: (x, y, w, h)} with every rect whose right edge touches
    another's left edge (the two overlapping in rows) one cell wider, and every one whose bottom edge touches another's
    top (overlapping in columns) one cell taller, so the left or upper one's border is drawn on the other's. Two keys
    both in `loose` are left apart (the caller's own layout placed them; their gap is its business)."""
    got = {k: list(r) for k, r in rects.items()}
    for a, (ax, ay, aw, ah) in rects.items():
        for b, (bx, by, bw, bh) in rects.items():
            if a == b or (a in loose and b in loose):
                continue
            if ax + aw == bx and ay < by + bh and by < ay + ah:
                got[a][2] = aw + 1
            if ay + ah == by and ax < bx + bw and bx < ax + aw:
                got[a][3] = ah + 1
    return {k: tuple(r) for k, r in got.items()}


def _test(spec):
    """A set of panes, or a predicate on one, as a predicate."""
    return spec if callable(spec) else frozenset(spec).__contains__


OPPOSITE = {"left": "right", "right": "left", "top": "bottom", "bottom": "top"}


def largest_free(W: int, H: int, taken: list) -> list | None:
    """The largest rectangle of a W x H area that none of the rects in `taken` touches (the topmost, then leftmost of
    equals); None when there is none of at least MIN_W x MIN_H."""
    def clip(v, size):
        return max(0, min(size, v))
    boxes = [(clip(x, W), clip(y, H), clip(x + w, W), clip(y + h, H)) for x, y, w, h in taken]
    xs = sorted({0, W, *(v for b in boxes for v in (b[0], b[2]))})
    ys = sorted({0, H, *(v for b in boxes for v in (b[1], b[3]))})
    col, row = {v: i for i, v in enumerate(xs)}, {v: i for i, v in enumerate(ys)}
    used = [[False] * (len(xs) - 1) for _ in range(len(ys) - 1)]
    for x0, y0, x1, y1 in boxes:
        for r in range(row[y0], row[y1]):
            for c in range(col[x0], col[x1]):
                used[r][c] = True
    best, area = None, 0
    for top in range(len(used)):
        blocked = [False] * (len(xs) - 1)
        for bottom in range(top, len(used)):
            blocked = [a or b for a, b in zip(blocked, used[bottom])]
            h, start = ys[bottom + 1] - ys[top], None
            for c in range(len(blocked) + 1):
                if c < len(blocked) and not blocked[c]:
                    start = c if start is None else start
                elif start is not None:
                    w = xs[c] - xs[start]
                    if w >= MIN_W and h >= MIN_H and w * h > area:
                        best, area = [xs[start], ys[top], w, h], w * h
                    start = None
    return best


class Win:
    """A window. `panes` are all it holds, `tabs` those there now, `on` the one shown; `rect` where it is now.
    `default`: at the floating rect the caller gives its pane, moved by nobody (never saved). `members`: the other
    windows docked into this one (it is their group's host, Desk.groups), `docked` those there now; they are not tabs.
    `base`: its rect before it shares a line with a neighbor (seams), which `rect` (drawn, and hit) may be one wider or
    taller than; drags and resizes work on `base`."""

    def __init__(self, panes, dock=None, free=None, on=None, default=False, members=None):
        self.panes, self.on, self.dock, self.free, self.default = list(panes), on or panes[0], dock, free, default
        self.max = self.min = False
        self.back = False   # maximized, but behind the windows of the view's layout (Desk.raise_)
        self.rect, self.tabs = [0, 0, MIN_W, MIN_H], list(panes)
        self.base = list(self.rect)
        self.members, self.docked = list(members or []), []

    @property
    def flows(self) -> bool:
        """Placed by the view's own layout."""
        return self.dock is None and self.free is None

    @property
    def state(self) -> str:
        return "min" if self.min else "max" if self.max else "dock" if self.dock else "auto" if self.flows else "float"

    def copy(self) -> "Win":
        w = Win(self.panes, self.dock, list(self.free) if self.free else None, self.on, self.default, self.members)
        w.max, w.min, w.rect, w.tabs = self.max, self.min, list(self.rect), list(self.tabs)
        w.base, w.docked, w.back = list(self.base), list(self.docked), self.back
        return w

    def __repr__(self) -> str:
        group = f" <{'+'.join(self.members)}>" if self.members else ""
        return f"Win({'+'.join(self.panes)}{group}, {self.state}, {self.rect})"



def _numbers(v) -> list | None:
    if not isinstance(v, (list, tuple)) or len(v) != 4:
        return None
    if not all(isinstance(n, (int, float)) and not isinstance(n, bool) for n in v):
        return None
    return list(v) if all(abs(n) < 100_000 and math.isfinite(n) for n in v) else None   # abs first: a huge int is no float


def _dock(v) -> tuple | None:
    n = _numbers(v)
    return tuple(n) if n and 0 <= n[0] < n[2] <= 1 and 0 <= n[1] < n[3] <= 1 else None


read_dock = _dock   # a saved dock's fractions, read leniently (None: not a dock), for the caller's own saved places


def _rect(v) -> list | None:
    n = [int(i) for i in _numbers(v) or ()]
    return n if n and n[0] >= 0 and n[1] >= 0 and n[2] > 0 and n[3] > 0 else None
