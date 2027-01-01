"""The flex grid of panes inside one window of spyrig. Pure: no terminal, no file, no clock, no drawing. One Grid per window; the dashboard draws what layout()
returns and hands it the mouse and the keys, in the same cells as the rect it gave layout().

The panes always fill the rect exactly: no gap, no overlap, none behind another. They sit in a tree of splits: a "row"
puts its children side by side, a "col" one above the other, sharing its size by weight; a leaf is a pane. In plain
mode every pane draws its own border, so a splitter is the two border lines where two children touch.

Shared mode (Grid(..., shared=True): no double borders, one line between neighbors)
lays the tree out in grid units, one cell less each way than the rect, then widens every pane by one cell right and
down: neighbors overlap by exactly the line they share, and the last ones end on the rect's own right and bottom
border. A splitter is that one line's inner cells (its two end cells lie on another line, which owns them), a pane's
minimum is one cell less in grid units, and a collapsed pane is a 2-row box or a 3-column strip. The sizes are worked
out exactly as in plain mode (the same weights, minimums and give-way order); `area` and the minimums the caller gives
stay in cells. joints() and glyph() say where the drawn lines meet and which glyph goes there.

- A pane has a minimum size. When they do not all fit, panes give way: going from the last of the `panes` given (the
  most important, but `keep` before it) to the first, each is kept if it and those kept so far fit; the rest are in Layout.hidden until
  there is room again (nothing stored changes). The most important one is always shown, however small the rect.
- collapse: down to its title, 1 row in a column or a strip RAIL cells wide in a row. maximize: the only one drawn.
  close: not drawn until open(), which puts it back where it was. The last open pane is never closed, the last
  expanded one never collapsed.
- Nobody moved or resized a pane: the caller's default layout for the window's width is used. The first change keeps
  a copy of it as this grid's own, for that named layout alone (wide and narrow are arranged separately), until
  reset(). What is closed, collapsed or maximized is the window's, in every layout.
- A default of TILE: equal boxes in rows, as many columns as their minimums and the width allow. Panes come and go
  while running (add, remove, tile): tiled again while nobody moved one; in an arrangement of the user's own a new
  pane takes half of the largest, and one that comes back its old place while its neighbors are still there.
"""
from __future__ import annotations

import copy
import math
from typing import NamedTuple

TITLE, RAIL = 1, 3       # a collapsed pane's height in a column, its width in a row
SHARED_RAIL = 2          # the same in shared mode, in grid units: a 3-column strip (its two lines and one between)
DEPTH = 32               # splits nested deeper than this in a saved layout are dropped (their panes come back)
TILE = None              # a default layout's spec: tiles, in the panes' order
SIDES = {"left": ("row", 0), "right": ("row", 1), "top": ("col", 0), "bottom": ("col", 1)}


class Node:
    """A pane (name) or a split (axis, kids), with its weight among its siblings."""
    __slots__ = ("name", "axis", "kids", "w")

    def __init__(self, name: str | None = None, axis: str = "", kids: list | None = None, w: float = 1.0):
        self.name, self.axis, self.kids, self.w = name, axis, kids or [], w

    def names(self) -> list[str]:
        return [self.name] if self.name is not None else [n for k in self.kids for n in k.names()]


class Place(NamedTuple):
    """Where a removed pane was: in a split of this axis, after these panes and before those, its weight as a share of
    its siblings' together."""
    axis: str
    before: frozenset
    after: frozenset
    ratio: float


class Splitter(NamedTuple):
    axis: str            # "row": a vertical line, dragged left and right; "col": a horizontal one, up and down
    rect: tuple          # x, y, w, h of its cells: the two touching border lines (shared: the line's inner cells)
    path: tuple          # the split it is in: child indexes from the root
    i: int               # the children it resizes (the nearest one on each side that is not collapsed)
    j: int
    before: tuple        # the panes of child i, and of child j
    after: tuple


class Layout(NamedTuple):
    panes: dict          # name -> (x, y, w, h), together exactly the rect (shared mode: overlapping by their lines)
    splitters: list
    hidden: list         # open panes that gave way


class Hit(NamedTuple):
    pane: str
    splitters: tuple     # none; one; or one of each axis at a crossing (drag both)
    title: bool          # on the pane's top row: its title, and the lower line of a splitter above it (shared: the line)


def least(size: tuple) -> tuple[int, int]:
    """A minimum size."""
    return max(1, int(size[0])), max(1, int(size[1]))


def weight(v) -> float:
    """A usable weight; 1 for anything that is not one."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not v > 0 or v == math.inf:
        return 1.0
    return 1e6 if v > 1e6 else max(1e-6, float(v))


def build(spec) -> Node:
    """A default layout: "name", {"row": [...]} or {"col": [...]}; each item may be (item, weight)."""
    w = 1.0
    if isinstance(spec, (tuple, list)):
        spec, w = spec
    if isinstance(spec, str):
        return Node(spec, w=weight(w))
    (axis, kids), = spec.items()
    return Node(axis=axis, kids=[build(k) for k in kids], w=weight(w))


def row_counts(n: int, cols: int) -> list[int]:
    """Boxes per row, as the dashboard's grid: no row with an empty cell, none over `cols`, the extra boxes in the
    later rows (5 boxes, 3 columns: 2 then 3)."""
    rows = math.ceil(n / max(1, cols))
    base, extra = divmod(n, rows)
    return [base] * (rows - extra) + [base + 1] * extra


def share(total: int, weights: list, mins: list) -> list[int]:
    """`total` cells by weight, none under its minimum (together they fit), to the cell."""
    out: list = [None] * len(weights)
    free = list(range(len(weights)))
    while free:
        left = total - sum(v for v in out if v is not None)
        s = sum(weights[k] for k in free)
        low = [k for k in free if left * weights[k] / s < mins[k]]
        if not low:
            break
        for k in low:
            out[k] = mins[k]
        free = [k for k in free if k not in low]
    if free:
        exact = {k: left * weights[k] / s for k in free}
        for k in free:
            out[k] = max(mins[k], math.floor(exact[k] + 1e-9))
        for k in sorted(free, key=lambda k: (round(out[k] - exact[k], 6), k))[:max(0, total - sum(out))]:
            out[k] += 1
    extra = total - sum(out)     # all at their minimum, or rounding: the last ones take up the difference
    for k in reversed(range(len(out))):
        step = extra if extra > 0 else -min(-extra, out[k] - mins[k])
        out[k] += step
        extra -= step
    return out


class Grid:
    """panes: {name: (min width, min height)}, the first gives way first. defaults: {layout name: (from window width,
    spec)}, the widest that fits is used. closed: panes that are closed until opened. A spec of TILE tiles the panes,
    the most important first, in at most `columns` columns. shared: neighbors share one line (the module docstring).
    Minimums are in cells either way; shared mode works in grid units inside, so a caller that reads `panes` back and
    gives it again (add(), tile(), a new Grid) never shrinks one by a cell."""

    def __init__(self, panes: dict, defaults: dict, closed=(), columns: int | None = None, shared: bool = False):
        self.shared = bool(shared)
        self._e = 1 if self.shared else 0           # the cell each pane gives up to the line it shares
        self._rail = SHARED_RAIL if self.shared else RAIL
        self.panes = {n: least(m) for n, m in panes.items()}
        self.defaults, self.start_closed, self.columns = dict(defaults), {n for n in closed if n in self.panes}, columns
        if self.start_closed == set(self.panes):
            self.start_closed = set()
        self.order = list(reversed(self.panes))      # the tiles' order
        self.hints: dict[str, tuple] = {}            # an added pane -> (beside which, side)
        # members in the place of another, for the Desk (windows_stands): {the one hidden: its stand-ins}, {one hidden in
        # a tile of theirs: the one shown there}, their part of the tree as last laid out, what it was laid out from, and
        # the one that had the keys last
        self.stands: dict[str, list] = {}
        self.tabs: dict[str, str] = {}
        self.laid = self.asked = self.led = None
        self.keep: str | None = None                 # a pane that never gives way to the others (the one with the keys)
        self.area = (0, 0, 80, 24)
        self.reset(all=True)

    # ---------- state ----------
    def reset(self, all: bool = False) -> None:
        """The layout in use (all: every named one) back to its default; nothing closed (but what starts closed),
        collapsed or maximized."""
        if all:
            self.roots: dict[str, Node] = {}         # layout name -> the tree it was given by hand
            self.gone: dict[str, tuple] = {}         # a removed pane -> ({layout name: its Place}, closed, collapsed)
        else:
            self.roots.pop(self.default_name(), None)
            self.gone = {n: ({k: p for k, p in places.items() if k != self.default_name()}, False, False)
                         for n, (places, _c, _f) in self.gone.items()}
        self.closed, self.collapsed, self.max = self._starts(), set(), None
        self._drag = None

    @property
    def root(self) -> Node | None:
        """The layout in use's own tree; None: the default."""
        return self.roots.get(self.default_name())

    @root.setter
    def root(self, node: Node) -> None:
        self.roots[self.default_name()] = node

    def _starts(self) -> set:
        got = self.start_closed & set(self.panes)
        return got if got != set(self.panes) else set()

    def default_name(self, width: int | None = None) -> str:
        """The default layout used at this width (now: the last layout()'s)."""
        width = self.area[2] if width is None else width
        fit = [(w, n) for n, (w, _s) in self.defaults.items() if w <= width]
        return max(fit)[1] if fit else min((w, n) for n, (w, _s) in self.defaults.items())[1]

    def _default(self, name: str) -> Node | None:
        spec = self.defaults[name][1]
        return self._tiles() if spec is TILE else self._tidy(self._only(build(spec), set(self.panes)))

    def _tiles(self) -> Node:
        names = [n for n in self.order if n not in self.closed]
        rows, at = [], 0
        for k in row_counts(len(names), self._columns([self.panes[n] for n in names])):
            rows.append(Node(axis="row", kids=[Node(n) for n in names[at:at + k]]))
            at += k
        return self._tidy(Node(axis="col", kids=rows))

    def _columns(self, mins: list) -> int:
        # cells against the cell minimums in both modes, so shared mode tiles the same columns as plain (it always
        # fits: n boxes sharing n-1 lines need n-1 cells less than n apart)
        return max(1, min(self.area[2] // max(w for w, _h in mins), self.columns or len(mins), len(mins)))

    def _unit(self, size: tuple) -> tuple[int, int]:
        """A minimum in cells, in grid units (shared mode: one cell less each way, the line it shares)."""
        return max(1, size[0] - self._e), max(1, size[1] - self._e)

    def _units(self) -> tuple:
        """The area in grid units: the rect the tree is laid out in."""
        x, y, w, h = self.area
        return x, y, w - self._e, h - self._e

    def need(self) -> tuple[int, int]:
        """The least room, in cells, that shows the panes drawn now (none giving way that does not already): a group's
        minimum for a member that is a whole window."""
        root = self.tree()
        vis = self._visible(root)
        if not vis:
            return 1, 1
        w, h = self._need(root, vis)
        return w + self._e, h + self._e

    def tree(self) -> Node:
        """The tree in use: the layout's own, else the default for the width, with every pane in it."""
        return self.root if self.root is not None else self._complete(self._default(self.default_name()), self.default_name(), False)

    def own(self) -> Node:
        """This grid's own tree, from now on."""
        if self.root is None:
            self.root = self.tree()
        return self.root

    def moved(self) -> bool:
        """Something differs from the default layout in use."""
        return self.root is not None or bool(self.collapsed) or self.max is not None or self.closed != self._starts()

    def open_panes(self) -> list[str]:
        return [n for n in self.panes if n not in self.closed]

    def _snap(self) -> tuple:
        return copy.deepcopy(self.roots), set(self.closed), set(self.collapsed), self.max

    def _back(self, snap: tuple) -> None:
        roots, closed, collapsed, mx = snap
        self.roots, self.closed, self.collapsed, self.max = copy.deepcopy(roots), set(closed), set(collapsed), mx

    # ---------- layout ----------
    def layout(self, rect: tuple) -> Layout:
        """Where every pane is in this rect (x, y, width, height)."""
        self.area = tuple(rect)
        return self._layout()

    def _layout(self) -> Layout:
        units = self._units()
        if units[2] <= 0 or units[3] <= 0:
            return Layout({}, [], self.open_panes())
        root = self.tree()
        vis = self._visible(root)
        rects, lines = {}, []
        self._place(root, units, vis, (), rects, lines)
        if self.shared:      # each box one cell wider and taller: it ends on its neighbor's line, or on the border
            rects = {n: (x, y, w + 1, h + 1) for n, (x, y, w, h) in rects.items()}
        return Layout(rects, lines, [n for n in self.open_panes() if n not in vis and self.max is None])

    def _visible(self, root: Node, whole: bool = False) -> set:
        """The panes drawn (whole: though one is maximized, the ones that would be without it)."""
        if self.max is not None and not whole:
            return {self.max}
        there = set(root.names())
        every = {n for n in self.open_panes() if n in there}
        if not every or self._fits(root, every):
            return every
        kept: set = set()
        for n in sorted(reversed([n for n in self.open_panes() if n in there]), key=lambda n: n != self.keep):
            if not kept or self._fits(root, kept | {n}):
                kept.add(n)
        return kept

    def _fits(self, root: Node, vis: set) -> bool:
        w, h = self._need(root, vis)
        _x, _y, uw, uh = self._units()
        return w <= uw and h <= uh

    @staticmethod
    def _live(node: Node, vis: set) -> list[int]:
        """The indexes of the children with a pane that is drawn."""
        return [k for k, kid in enumerate(node.kids) if any(n in vis for n in kid.names())]

    def _flex(self, node: Node, live: list, vis: set) -> list[int]:
        """Of those, the ones that share by weight: not the ones with collapsed panes only (all of them, if all are)."""
        return [k for k in live if not all(n in self.collapsed for n in node.kids[k].names() if n in vis)] or live

    def _need(self, node: Node, vis: set) -> tuple[int, int]:
        if node.name is not None:
            return (self._rail, TITLE) if node.name in self.collapsed and self.max != node.name else self._unit(self.panes[node.name])
        sizes = [self._need(node.kids[k], vis) for k in self._live(node, vis)]
        ws, hs = [s[0] for s in sizes], [s[1] for s in sizes]
        return (sum(ws), max(hs)) if node.axis == "row" else (max(ws), sum(hs))

    def _sizes(self, node: Node, total: int, vis: set) -> tuple[list[int], list[int], list[int]]:
        """(the children drawn, their sizes along the axis, which of them share by weight)."""
        live = self._live(node, vis)
        if len(live) == 1:
            return live, [total], live
        d = 0 if node.axis == "row" else 1
        need = {k: self._need(node.kids[k], vis)[d] for k in live}
        flex = self._flex(node, live, vis)
        rest = total - sum(need[k] for k in live if k not in flex)
        got = dict(zip(flex, share(rest, [node.kids[k].w for k in flex], [need[k] for k in flex])))
        return live, [got.get(k, need[k]) for k in live], flex

    def _place(self, node: Node, rect: tuple, vis: set, path: tuple, rects: dict, lines: list) -> None:
        if node.name is not None:
            rects[node.name] = tuple(rect)
            return
        x, y, w, h = rect
        row = node.axis == "row"
        live, sizes, flex = self._sizes(node, w if row else h, vis)
        at = x if row else y
        seen = lambda k: tuple(n for n in node.kids[k].names() if n in vis)
        for pos, (k, size) in enumerate(zip(live, sizes)):
            self._place(node.kids[k], (at, y, size, h) if row else (x, at, w, size), vis, path + (k,), rects, lines)
            at += size
            i = next((m for m in reversed(live[:pos + 1]) if m in flex), None)
            j = next((m for m in live[pos + 1:] if m in flex), None)
            if i is not None and j is not None:
                if self.shared:      # the one line at `at`, less its end cells (they are on the lines around it)
                    rect = (at, y + 1, 1, h - 1) if row else (x + 1, at, w - 1, 1)
                else:
                    rect = (at - 1, y, 2, h) if row else (x, at - 1, w, 2)
                lines.append(Splitter(node.axis, rect, path, i, j, seen(i), seen(j)))

    # ---------- the mouse ----------
    def hit(self, x: int, y: int) -> Hit | None:
        """What is at this cell of the last layout (None: outside it). Shared mode: a line's cell is the pane's right
        of it or under it (that pane's title is there), the rect's own right and bottom border the pane they bound."""
        lay = self._layout()
        pane = self._at(lay.panes, x, y)
        if pane is None:
            return None
        on = [s for s in lay.splitters if inside(s.rect, x, y)]
        if self.shared and len(on) == 1:     # the inner lines ending on this one: a crossing drags them all, as in plain mode
            # (at a cross one ends here from each side, a 2 by 2 has a line above and one below: both, so all four panes
            # follow; the one from above, or the left, first)
            ends = [s for s in lay.splitters if s.axis != on[0].axis and _end(s, x, y) == (x, y)]
            on += sorted(ends, key=lambda s: s.rect[1] + s.rect[3] != y if s.axis == "row" else s.rect[0] + s.rect[2] != x)
        return Hit(pane, tuple(sorted(on, key=lambda s: s.axis != "row")), y == lay.panes[pane][1])

    def _at(self, panes: dict, x: int, y: int) -> str | None:
        """The pane a cell belongs to."""
        if not self.shared:
            return next((n for n, r in panes.items() if inside(r, x, y)), None)
        gx, gy, gw, gh = self.area
        if not inside(self.area, x, y):
            return None
        x, y = min(x, gx + gw - 2), min(y, gy + gh - 2)      # the border on the right and the bottom: the pane inside it
        return next((n for n, (a, b, c, d) in panes.items() if a <= x < a + c - 1 and b <= y < b + d - 1), None)

    def press(self, x: int, y: int) -> bool:
        """A press on a splitter (or a crossing): start dragging it."""
        h = self.hit(x, y)
        if h is None or not h.splitters:
            return False
        self._drag = (x, y, h.splitters, self._snap(), self.area)
        return True

    def join(self, x: int, y: int) -> bool:
        """A press on a line outside this grid that its rect ends on (shared mode): the splitters that end at that cell
        are held with it, so the joint they make moves both ways. False: none ends there."""
        ends = self.ends(x, y)
        if ends:
            self._drag = (x, y, ends, self._snap(), self.area)
        return bool(ends)

    def ends(self, x: int, y: int) -> tuple:
        """The splitters that end at a cell of the rect's own border (shared mode)."""
        gx, gy, gw, gh = self.area
        if not self.shared or not inside(self.area, x, y) or (x not in (gx, gx + gw - 1) and y not in (gy, gy + gh - 1)):
            return ()
        return tuple(s for s in self._layout().splitters if _end(s, x, y) == (x, y))

    def drag(self, x: int, y: int) -> bool:
        """Move the splitter held: only its two sides change, neither under its minimum. True if a size changed."""
        if self._drag is None:
            return False
        x0, y0, splitters, snap, area = self._drag
        # the terminal was resized under the drag: it ends where it was (across the lines held the room may change: the
        # line they end on moves with them, join)
        if any(self.area[a::2] != area[a::2] for a in {0 if s.axis == "row" else 1 for s in splitters}):
            self._drag = None
            return False
        # measured in the room there was at the press: in less, before the next frame has laid the windows out again, a
        # pane could give way
        now, self.area = self.area, area
        try:
            lay = self._layout()
            there = {(s.axis, s.path, s.i, s.j, s.before, s.after) for s in lay.splitters}
            if any((s.axis, s.path, s.i, s.j, s.before, s.after) not in there for s in splitters):
                return False         # (other panes there by now)
            self._back(snap)
            by = {"row": x - x0, "col": y - y0}
            for s in splitters:              # (the two lines of a cross go as far as both can: it stays one)
                by[s.axis] = self._room(s.path, s.i, s.j, by[s.axis])
            for s in splitters:
                self._shift(s.path, s.i, s.j, by[s.axis])
            return self._layout().panes != lay.panes
        finally:
            self.area = now

    def release(self) -> None:
        self._drag = None

    def cancel(self) -> bool:
        """Esc: exactly as it was before the press."""
        if self._drag is None:
            return False
        self._back(self._drag[3])
        self._drag = None
        return True

    def dragging(self) -> bool:
        return self._drag is not None

    def equal(self, x: int, y: int) -> bool:
        """A double-click on a splitter: its two sides get the same size (at a crossing, on both axes)."""
        h = self.hit(x, y)
        return any([self._equal(s) for s in (h.splitters if h else ())])

    def _equal(self, s: Splitter) -> bool:
        cells = self._cells(s.path)
        return self._shift(s.path, s.i, s.j, (cells[s.i] + cells[s.j]) // 2 - cells[s.i])

    def _node(self, path: tuple) -> Node:
        node = self.tree()
        for k in path:
            node = node.kids[k]
        return node

    def _cells(self, path: tuple) -> dict:
        """Child index -> size along the axis, of the children drawn in the split at `path`."""
        node, (_x, _y, w, h) = self.tree(), self._units()
        vis = self._visible(node)
        for k in (*path, None):
            live, sizes, _flex = self._sizes(node, w if node.axis == "row" else h, vis)
            cells = dict(zip(live, sizes))
            if k is None:
                return cells
            w, h = (cells[k], h) if node.axis == "row" else (w, cells[k])
            node = node.kids[k]

    def _room(self, path: tuple, i: int, j: int, by: int) -> int:
        """How many of `by` cells child j of the split can give child i (or the other way round), neither under its minimum."""
        node, want = self._node(path), self._cells(path)
        vis = self._visible(self.tree())
        d = 0 if node.axis == "row" else 1
        low = {k: self._need(node.kids[k], vis)[d] for k in (i, j)}
        return max(low[i] - want[i], min(by, want[j] - low[j]))

    def _shift(self, path: tuple, i: int, j: int, by: int) -> bool:
        """Child i of the split grows by `by` cells, child j gives them (or the other way round); True if any moved."""
        want, vis = self._cells(path), self._visible(self.tree())
        by = self._room(path, i, j, by)
        if not by:
            return False
        self.own()
        node = self._node(path)
        want[i] += by
        want[j] -= by
        a, b = node.kids[i], node.kids[j]
        both = a.w + b.w
        a.w = both * want[i] / (want[i] + want[j])
        b.w = both - a.w
        if self._cells(path) != want:        # minimums or rounding in the way: every weight is its size now
            flex = self._flex(node, list(want), vis)
            scale = sum(want[k] for k in flex) / sum(node.kids[k].w for k in flex)
            for k, kid in enumerate(node.kids):
                kid.w = float(want[k]) if k in flex else kid.w * scale
        return True

    # ---------- the keyboard ----------
    def grow(self, name: str, axis: str, by: int) -> bool:
        """The pane `by` cells larger (smaller: negative) along the axis; the next neighbor gives or takes them, else
        the one before, else the same a level up. False when nothing can."""
        if name not in self._layout().panes or self.max is not None:
            return False
        path = self._path(name)
        vis = self._visible(self.tree())
        for n in range(len(path) - 1, -1, -1):
            node, k = self._node(path[:n]), path[n]
            flex = self._flex(node, self._live(node, vis), vis)
            if node.axis != axis or k not in flex:
                continue
            at = flex.index(k)
            if at + 1 < len(flex) and self._shift(path[:n], k, flex[at + 1], by):
                return True
            if at and self._shift(path[:n], flex[at - 1], k, -by):
                return True
        return False

    def even(self, name: str, axis: str) -> bool:
        """The whole row (or column) the pane is in: every child the same weight."""
        path = self._path(name) or ()
        for n in range(len(path) - 1, -1, -1):
            if self._node(path[:n]).axis == axis:
                self.own()
                for kid in self._node(path[:n]).kids:
                    kid.w = 1.0
                return True
        return False

    # ---------- docking ----------
    def zone(self, x: int, y: int, name: str, band: bool = False) -> tuple | None:
        """Where a pane dragged by its title to this cell would go: (pane beside which, side), (None, side) at an edge
        of the grid, or None (outside, or over itself). Without `band` anywhere on a pane docks at its nearest side.
        With it (every drag of a label in the app) the outermost 2 columns or 1 row of the grid dock at that side of
        the whole grid, a pane's edge band (a quarter of it, 2 to 6 columns or 1 to 3 rows) beside it, and the rest is
        None: no dock there, so the drop floats the pane (the only way out of a window that fills the frame)."""
        gx, gy, gw, gh = self.area
        if not inside(self.area, x, y):
            return None
        edge = 2 if band else 1
        for side, at in (("left", x < gx + edge), ("right", x > gx + gw - 1 - edge), ("top", y == gy), ("bottom", y == gy + gh - 1)):
            if at:
                return None, side
        panes = self._layout().panes
        target = self._at(panes, x, y)
        if target is None or target == name:
            return None
        px, py, pw, ph = panes[target]
        far = {"left": (x - px + .5) / pw, "right": (px + pw - x - .5) / pw,
               "top": (y - py + .5) / ph, "bottom": (py + ph - y - .5) / ph}
        if band:
            bw, bh = max(2, min(6, pw // 4)), max(1, min(3, ph // 4))
            near = {"left": x - px < bw, "right": px + pw - 1 - x < bw, "top": y - py < bh, "bottom": py + ph - 1 - y < bh}
            far = {k: v for k, v in far.items() if near[k]}
            if not far:
                return None
        return target, min(far, key=far.get)

    def preview(self, name: str, target: str | None, side: str) -> tuple | None:
        """The rect dock() would give it; None when dock() would refuse."""
        snap = self._snap()
        rect = self._layout().panes.get(name) if self.dock(name, target, side) else None
        self._back(snap)
        return rect

    def dock(self, name: str, target: str | None, side: str) -> bool:
        """Take the pane out and put it on that side of `target` (None: of the whole grid); a closed one opens, a
        collapsed one expands, a maximized one is restored. Refused, with nothing changed, when it is there already,
        or when it or another pane would have to give way."""
        if name not in self.panes or side not in SIDES or name == target or (target is not None and (
                target not in self.panes or target in self.closed)):
            return False
        axis, after = SIDES[side]
        snap = self._snap()
        self.max = None
        gone = set(self._layout().hidden)
        self.own()
        was = shape(self._tidy(self._only(self.root, set(self.open_panes()))))
        root = self._tidy(self._only(self.root, set(self.panes) - {name}))
        if root is None:
            self._back(snap)
            return False
        self.closed.discard(name)
        self.collapsed.discard(name)
        leaf = Node(name)
        if target is None:
            self.root = self._tidy(self._at_edge(root, leaf, axis, after))
        else:
            self.root = self._beside(root, next(n for n in walk(root) if n.name == target), leaf, axis, after)
        self._rescale(self.root)
        same = shape(self._tidy(self._only(self.root, set(self.open_panes())))) == was
        hidden = set(self._layout().hidden)
        if same or name in hidden or hidden - gone:
            self._back(snap)
            return False
        return True

    def insert(self, node: Node, mins: dict, target: str | None, side: str) -> bool:
        """A whole subtree of new panes ({name: minimum in cells} for each) on that side of `target` (None: of the whole
        grid), its own splits and weights kept: a window docked into a group, with its members. They are the first to
        give way, the newest first. Refused, with nothing changed, when a name is there already, the target is not an
        open pane, or a pane would have to give way that did not already."""
        names = node.names() if isinstance(node, Node) else []
        if (not names or len(set(names)) != len(names) or set(names) & set(self.panes) or side not in SIDES
                or any(n not in mins for n in names)
                or (target is not None and (target not in self.panes or target in self.closed))):
            return False
        axis, after = SIDES[side]
        was = copy.deepcopy(self.__dict__)
        self.max, self._drag = None, None
        gone = set(self._layout().hidden)
        root = self.own()
        self.panes = {**{n: least(mins[n]) for n in reversed(names)}, **self.panes}
        self.order += names
        for n in names:
            self.gone.pop(n, None)
            self.hints.pop(n, None)
        sub = self._tidy(copy.deepcopy(node))
        if target is None:
            self.root = self._tidy(self._at_edge(root, sub, axis, after))
        else:
            self.root = self._beside(root, next(n for n in walk(root) if n.name == target), sub, axis, after)
        self._rescale(self.root)
        for layout, other in list(self.roots.items()):         # the other named layouts: where add() would put them
            if layout != self.default_name():
                self.roots[layout] = self._complete(other, layout, True)
        hidden = set(self._layout().hidden)
        if set(names) & hidden or hidden - gone:
            self.__dict__.update(was)
            return False
        return True

    def preview_insert(self, node: Node, mins: dict, target: str | None, side: str) -> dict | None:
        """The rects insert() would give the new panes, {name: rect}; None when it would refuse. Nothing changes."""
        was = copy.deepcopy(self.__dict__)
        try:
            if not self.insert(node, mins, target, side):
                return None
            lay = self._layout().panes
            return {n: lay[n] for n in node.names() if n in lay}
        finally:
            self.__dict__.update(was)

    def _path(self, name: str) -> tuple | None:
        def find(node, path):
            if node.name is not None:
                return path if node.name == name else None
            return next((p for k, kid in enumerate(node.kids) if (p := find(kid, path + (k,))) is not None), None)
        return find(self.tree(), ())

    @staticmethod
    def _only(node: Node, names: set) -> Node | None:
        """A copy of the tree with these panes only (not tidied)."""
        if node.name is not None:
            return Node(node.name, w=node.w) if node.name in names else None
        return Node(axis=node.axis, kids=[k for kid in node.kids if (k := Grid._only(kid, names)) is not None], w=node.w)

    @staticmethod
    def _tidy(node: Node | None) -> Node | None:
        """No empty split, no split of one, no split inside one of the same axis."""
        if node is None or node.name is not None:
            return node
        kids: list[Node] = []
        for kid in map(Grid._tidy, node.kids):
            if kid is not None and kid.name is None and kid.axis == node.axis:
                s = sum(k.w for k in kid.kids)
                for k in kid.kids:
                    k.w = k.w / s * kid.w
                kids += kid.kids
            elif kid is not None:
                kids.append(kid)
        if len(kids) == 1:
            kids[0].w = node.w
        node.kids = kids
        return None if not kids else kids[0] if len(kids) == 1 else node

    @staticmethod
    def _rescale(root: Node) -> None:
        """Weights of each split to an average of 1, none vanishing, so moving panes about for ever never wears them out."""
        for node in walk(root):
            s = sum(k.w for k in node.kids)
            for k in node.kids:
                k.w = max(1e-3, k.w / s * len(node.kids))
        root.w = 1.0

    @staticmethod
    def _beside(root: Node, at: Node, leaf: Node, axis: str, after: int, part: float = .5) -> Node:
        """`leaf` beside the node `at`, with `part` of its room: in its split when that has the axis, else in a new one."""
        parent = Grid._parent(root, at)
        leaf.w, at.w, room = at.w * part, at.w * (1 - part), at.w
        if parent is not None and parent.axis == axis:
            parent.kids.insert(parent.kids.index(at) + after, leaf)
            return Grid._tidy(root)
        new = Node(axis=axis, kids=[at, leaf] if after else [leaf, at], w=room)
        if parent is None:
            return Grid._tidy(new)
        parent.kids[parent.kids.index(at)] = new
        return Grid._tidy(root)

    @staticmethod
    def _at_edge(root: Node, leaf: Node, axis: str, after: int) -> Node:
        if root.axis == axis:
            leaf.w = sum(k.w for k in root.kids) / len(root.kids)
            root.kids.insert(len(root.kids) if after else 0, leaf)
            return root
        leaf.w, root.w = 1.0, 2.0
        return Node(axis=axis, kids=[root, leaf] if after else [leaf, root])

    # ---------- panes that come and go ----------
    def add(self, name: str, minimum: tuple, beside: str | None = None, side: str | None = None) -> bool:
        """A new pane (the first to give way), open, last of the tiles. In a layout arranged by hand it goes: to the
        place it had before remove(), while its neighbors are there; else on that side of `beside`, when given; else
        to its place in the default layout; else to half of the largest pane (its right, or lower, half); and along
        the bottom when there is no room anywhere. A name that is there only takes the new minimum (False). Ends a
        drag where it is."""
        fresh = name not in self.panes
        if not fresh:
            self.panes[name] = least(minimum)
            return False
        self._drag = None
        self.panes = {name: least(minimum), **self.panes}
        self.order.append(name)
        if beside is not None and side in SIDES:
            self.hints[name] = (beside, side)
        places, closed, collapsed = self.gone.get(name, ({}, name in self.start_closed, False))
        self.closed |= {name} if closed else set()
        self.collapsed |= {name} if collapsed else set()
        for layout, root in list(self.roots.items()):
            self.roots[layout] = self._complete(root, layout, True)
            self._rescale(self.roots[layout])
        self.gone.pop(name, None)
        return True

    def remove(self, name: str) -> bool:
        """The pane is gone; its room goes to its neighbors by weight. Refused for the last pane. Ends a drag."""
        if name not in self.panes or len(self.panes) == 1:
            return False
        self._drag = None
        self.gone[name] = ({layout: self._place_of(root, name) for layout, root in self.roots.items()},
                           name in self.closed, name in self.collapsed)
        del self.panes[name]
        self.order.remove(name)
        self.hints.pop(name, None)
        self.roots = {layout: self._tidy(self._only(root, set(self.panes))) for layout, root in self.roots.items()}
        self.closed.discard(name)
        self.collapsed.discard(name)
        self.max = None if self.max == name else self.max
        if not self.open_panes():
            self.closed.discard(list(self.panes)[-1])
        self._expand_one()
        return True

    def tile(self, panes: dict, rect: tuple | None = None) -> int:
        """Show these panes, {name: minimum} in the order they are tiled (the first the most important): the panes not
        among them are removed, new ones added. Returns how many of them fit, from the first; the rest are left out,
        for the caller to put on another page. A layout nobody arranged is tiled; one arranged by hand takes as many as
        it can with none giving way. When no pane is left from before, it is a new page: every layout starts afresh."""
        if rect is not None:
            self.area = tuple(rect)
        panes = {n: least(m) for n, m in panes.items()}
        names = list(panes)
        if not names:
            return 0
        if not set(names) & set(self.panes):
            self.roots, self.gone, self.hints = {}, {}, {}
        if self.root is not None:
            room, top = math.prod(max(0, v) for v in self._units()[2:]), 0
            while top < len(names) and (room >= 0 or not top):      # more than this cannot fit, however they sit
                n = names[top]
                small = n in self.closed | self.collapsed or any(self.gone.get(n, (0, False, False))[1:])
                room -= 0 if small else math.prod(self._unit(panes[n]))
                top += 1
            for k in range(top, 0, -1):
                was = copy.deepcopy(self.__dict__)
                self._show({n: panes[n] for n in names[:k]})
                if k == 1 or not [n for n in self.open_panes() if n not in self._visible(self.tree(), True)]:
                    return k
                self.__dict__.update(was)
        shut = {n for n in names if n in self.closed or self.gone.get(n, ((), False))[1]}   # they take no room
        mins = [panes[n] for n in names if n not in shut]
        room = max(1, self._columns(mins) * (self.area[3] // max(h for _w, h in mins))) if mins else 1
        if mins and self.area[2] + bool(self.shared) < max(w for w, _h in mins):
            room = 1                                  # (narrower than one of them: only one is ever drawn, none hidden)
        k = 0
        while k < len(names) and (room or names[k] in shut):
            room -= names[k] not in shut
            k += 1
        self._show({n: panes[n] for n in names[:k]})
        return k

    def _show(self, panes: dict) -> None:
        if set(panes) & set(self.panes):     # first the room, then the new ones
            for n in [n for n in self.panes if n not in panes]:
                self.remove(n)
        for n in panes:
            self.add(n, panes[n])
        for n in [n for n in self.panes if n not in panes]:
            self.remove(n)
        self.panes = {n: panes[n] for n in reversed(panes)}
        self.order = list(panes)

    @staticmethod
    def _parent(root: Node, node: Node) -> Node | None:
        return next((n for n in walk(root) if any(k is node for k in n.kids)), None)

    def _place_of(self, root: Node, name: str) -> Place:
        node = next(n for n in walk(root) if n.name == name)
        parent = self._parent(root, node)
        k = parent.kids.index(node)
        near = lambda m: frozenset(parent.kids[m].names()) if 0 <= m < len(parent.kids) else frozenset()
        return Place(parent.axis, near(k - 1), near(k + 1), node.w / sum(n.w for n in parent.kids if n is not node))

    def _return(self, root: Node, leaf: Node, place: Place) -> Node | None:
        """`leaf` back where it was; None when neither neighbor is there as it was."""
        there = set(root.names())
        for names, after in ((place.before, 1), (place.after, 0)):
            if not names or not names <= there:
                continue
            at = self._group(root, names)
            if at is None:
                continue
            parent = self._parent(root, at)
            if parent is not None and parent.axis == place.axis:
                leaf.w = place.ratio * sum(k.w for k in parent.kids)
                parent.kids.insert(parent.kids.index(at) + after, leaf)
                return self._tidy(root)
            return self._beside(root, at, leaf, place.axis, after, place.ratio / (1 + place.ratio))
        return None

    def _group(self, root: Node, names: frozenset) -> Node | None:
        """The part of the tree that is exactly these panes (some neighboring children of a split are made one)."""
        node = self._common(root, set(names))
        if set(node.names()) == names:
            return node
        at = [k for k, kid in enumerate(node.kids) if names & set(kid.names())]
        kids = [node.kids[k] for k in at]
        if at != list(range(at[0], at[-1] + 1)) or {n for kid in kids for n in kid.names()} != names:
            return None
        new = Node(axis=node.axis, kids=kids, w=sum(k.w for k in kids))
        node.kids[at[0]:at[-1] + 1] = [new]
        return new

    def _hides(self, root: Node) -> set:
        there = set(root.names())
        return {n for n in self.open_panes() if n in there} - self._visible(root, True)

    def _largest(self, root: Node, leaf: Node) -> Node | None:
        """`leaf` in the right (or lower) half of the largest pane with room for both, which nobody else's size pays
        for; None when there is none."""
        units = self._units()
        if units[2] <= 0 or units[3] <= 0:
            return None
        rects: dict = {}
        vis = self._visible(root, True)
        if vis:
            self._place(root, units, vis, (), rects, [])
        low_leaf = self._unit(self.panes[leaf.name])
        for n, rect in sorted(rects.items(), key=lambda it: -it[1][2] * it[1][3]):
            for axis in () if n in self.collapsed else ("row", "col") if rect[2] >= 2 * rect[3] else ("col", "row"):
                d = 0 if axis == "row" else 1
                have, low = rect[2 + d], self._unit(self.panes[n])[d]
                if have >= low + low_leaf[d] and rect[3 - d] >= low_leaf[1 - d]:
                    part = max(low_leaf[d], min(have // 2, have - low)) / have
                    return self._beside(root, next(k for k in walk(root) if k.name == n), leaf, axis, 1, part)
        return None

    # ---------- close, collapse, maximize ----------
    def close(self, name: str) -> bool:
        """Not drawn until open(); refused for the last open pane."""
        if name not in self.open_panes() or len(self.open_panes()) == 1:
            return False
        self.closed.add(name)
        if self.max == name:
            self.max = None
        self._expand_one()
        return True

    def open(self, name: str) -> bool:
        """A closed pane back where it was (a maximized one is restored, so it shows)."""
        if name not in self.closed:
            return False
        self.closed.discard(name)
        self.max = None
        return True

    def collapse(self, name: str) -> bool:
        """Down to its title; refused for the last expanded pane."""
        if name not in self.open_panes() or name in self.collapsed or len(set(self.open_panes()) - self.collapsed) == 1:
            return False
        self.collapsed.add(name)
        self.max = None
        return True

    def expand(self, name: str) -> bool:
        if name not in self.collapsed:
            return False
        self.collapsed.discard(name)
        return True

    def maximize(self, name: str) -> bool:
        if name not in self.open_panes() or self.max == name:
            return False
        self.max = name
        return True

    def restore(self) -> bool:
        was, self.max = self.max, None
        return was is not None

    def _expand_one(self) -> None:
        """Some open pane is expanded: the most important one if none was."""
        if not set(self.open_panes()) - self.collapsed:
            self.collapsed.discard(self.open_panes()[-1])

    # ---------- saving ----------
    def put(self, panes: dict, data, rect: tuple) -> bool:
        """These panes, {name: minimum}, laid out as `data` (to_json's) has them, in `rect`: whether none gives way."""
        self.area = tuple(rect)
        self.roots, self.gone, self.hints = {}, {}, {}
        self._show({n: least(m) for n, m in panes.items()})
        self.from_json(data)
        return not self.layout(rect).hidden

    def own_share(self, name: str) -> float:
        """A pane's share of the split it is in (0.05 to 0.95; a half when it is alone or not there)."""
        for n in walk(self.tree()):
            mine = next((k for k in n.kids if k.name == name), None)
            if mine is not None and (all_ := sum(k.w for k in n.kids)) > 0:
                return max(0.05, min(0.95, mine.w / all_))
        return 0.5

    def to_json(self) -> dict:
        def out(n: Node) -> dict:
            return {"pane": n.name, "w": weight(n.w)} if n.name is not None else {n.axis: [out(k) for k in n.kids], "w": weight(n.w)}
        return {"trees": {k: out(n) for k, n in sorted(self.roots.items())}, "closed": sorted(self.closed),
                "collapsed": sorted(self.collapsed), "max": self.max, "panes": sorted(self.panes)}

    def from_json(self, data) -> None:
        """A saved layout, read leniently: what cannot be read is as in the default layout; never raises. An earlier
        version saved one tree for every width ("tree"): each layout gets it."""
        self.reset(all=True)
        if not isinstance(data, dict):
            return
        names = lambda k: {n for n in data[k] if isinstance(n, str) and n in self.panes} if isinstance(data.get(k), list) else set()
        known, seen = names("panes"), set()

        def read(d, depth: int) -> Node | None:
            if not isinstance(d, dict) or depth > DEPTH:
                return None
            w, n = weight(d.get("w")), d.get("pane")
            if isinstance(n, str):
                if n not in self.panes or n in seen:
                    return None
                seen.add(n)
                return Node(n, w=w)
            axis = next((a for a in ("row", "col") if isinstance(d.get(a), list)), None)
            if axis is None:
                return None
            return Node(axis=axis, kids=[k for v in d[axis] if (k := read(v, depth + 1)) is not None], w=w)
        if isinstance(data.get("closed"), list):   # a pane the saved layout never heard of starts as it would anyway
            self.closed = names("closed") | (self._starts() - known if known else set())
        if not self.open_panes():
            self.closed = self._starts()
        self.collapsed = names("collapsed")
        self._expand_one()
        mx = data.get("max")
        self.max = mx if isinstance(mx, str) and mx in self.open_panes() else None
        trees = data.get("trees")
        for layout in self.defaults:
            seen.clear()
            root = self._tidy(read(trees.get(layout) if isinstance(trees, dict) else data.get("tree"), 0))
            if root is not None:
                self.roots[layout] = self._complete(root, layout, True)

    def _complete(self, root: Node | None, layout: str, own: bool) -> Node:
        """Every pane in the tree; one that is missing goes where add() says (own: a layout arranged by hand)."""
        there = set(root.names()) if root is not None else set()
        missing = [n for n in self.panes if n not in there]
        if not missing:
            return root
        default = self._default(layout) if self.defaults[layout][1] is not TILE else None
        for name in missing:
            leaf = Node(name)
            if root is None:
                root = leaf
                continue
            new = None
            place = self.gone.get(name, ({},))[0].get(layout) if own else None
            if place is not None:
                new = self._return(copy.deepcopy(root), leaf, place)
                if new is not None and name not in self.closed and self._hides(new) - self._hides(root):
                    new = None
            if new is None and (hint := self.hints.get(name)) is not None:
                at = next((n for n in walk(root) if n.name == hint[0]), None)
                new = self._beside(root, at, leaf, *SIDES[hint[1]]) if at is not None else None
            if new is None and default is not None:
                spot = self._default_spot(default, name, set(root.names()))
                if spot is not None:
                    names, axis, after, part = spot
                    new = self._beside(root, self._common(root, names), leaf, axis, after, part)
            if new is None and own:
                new = self._largest(root, leaf)
            root = new if new is not None else self._tidy(self._at_edge(root, leaf, "col", 1))
        return root

    @staticmethod
    def _default_spot(default: Node, name: str, have: set) -> tuple | None:
        """(the panes it is beside in the default layout, axis, after them, its share of the two), nearest first."""
        chain, node = [], default
        while node.name is None:
            k = next((k for k, kid in enumerate(node.kids) if name in kid.names()), None)
            if k is None:
                return None
            chain.append((node, k))
            node = node.kids[k]
        for parent, k in reversed(chain):
            for m in [*range(k - 1, -1, -1), *range(k + 1, len(parent.kids))]:
                there = set(parent.kids[m].names()) & have
                if there:
                    w, o = parent.kids[k].w, parent.kids[m].w
                    return there, parent.axis, int(m < k), w / (w + o)
        return None

    @staticmethod
    def _common(root: Node, names: set) -> Node:
        """The smallest part of the tree that has all these panes."""
        node = root
        while (inner := next((k for k in node.kids if names <= set(k.names())), None)) is not None:
            node = inner
        return node


def walk(node: Node):
    yield node
    for k in node.kids:
        yield from walk(k)


def shape(node: Node | None):
    """The tree without its weights."""
    return None if node is None else node.name if node.name is not None else (node.axis, [shape(k) for k in node.kids])


def inside(r: tuple, x: int, y: int) -> bool:
    return r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]


def _end(s: Splitter, x: int, y: int) -> tuple:
    """The end cell of a shared-mode splitter nearest (x, y): one past its inner cells, on the line it meets."""
    sx, sy, sw, sh = s.rect
    if s.axis == "row":
        return sx, (sy - 1 if y < sy else sy + sh)
    return (sx - 1 if x < sx else sx + sw), sy


# ---------- where lines meet (shared mode's drawing, pure) ----------
N, E, S, W = 1, 2, 4, 8          # a line cell's connections: up, right, down, left
GLYPHS = {E | S: "top_left", W | S: "top_right", N | E: "bottom_left", N | W: "bottom_right",
          E | W: "horizontal", E: "horizontal", W: "horizontal", N | S: "vertical", N: "vertical", S: "vertical",
          E | W | S: "top_divider", E | W | N: "bottom_divider", N | S | E: "row_left", N | S | W: "row_right",
          N | E | S | W: "row_cross"}


def joints(boxes, lines=()) -> dict:
    """{(x, y): mask} for every cell of the lines these boxes draw: each box's perimeter, and each extra horizontal
    line (x, y, width) such as a label line hanging under a title line, its end cells included. A cell where two
    boxes' lines meet ORs their connections, so the drawing can put a tee or a cross there. Pass only the boxes drawn
    (Layout.panes): a pane that gave way, a closed one, or the others while one is maximized leave nothing behind."""
    out: dict = {}

    def add(x, y, m):
        out[x, y] = out.get((x, y), 0) | m

    for x, y, w, h in boxes:
        if w <= 0 or h <= 0:
            continue
        r, b = x + w - 1, y + h - 1
        for cx in range(x, r + 1):
            m = (E if cx < r else 0) | (W if cx > x else 0)
            corner = cx in (x, r) and b > y
            add(cx, y, m | (S if corner else 0))
            add(cx, b, m | (N if corner else 0))
        for cy in range(y + 1, b):
            add(x, cy, N | S)
            add(r, cy, N | S)
    for x, y, w in lines:
        for cx in range(x, x + w):
            add(cx, y, (E if cx < x + w - 1 else 0) | (W if cx > x else 0))
    return out


def glyph(mask: int, table: dict) -> str | None:
    """The glyph for a cell's connections, from a box's glyphs by rich's names (top_left, top_right, bottom_left,
    bottom_right, horizontal, vertical, top_divider ┬, bottom_divider ┴, row_left ├, row_right ┤, row_cross ┼); None
    for a cell with no line."""
    name = GLYPHS.get(mask)
    return None if name is None else table.get(name)


def renamed(data, names: dict):
    """A saved layout (to_json's form) with its panes renamed, {old: new}; the splits and weights kept. Pure: a new
    copy, whatever the data is (from_json reads what it can)."""
    def walk_(v, key=None):
        if isinstance(v, dict):
            return {k: walk_(x, k) for k, x in v.items()}
        if isinstance(v, list):
            return [walk_(x, key) for x in v]
        if isinstance(v, str) and key in ("pane", "max", "closed", "collapsed", "panes"):
            return names.get(v, v)
        return v
    return walk_(data)
