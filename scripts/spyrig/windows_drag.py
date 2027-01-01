"""The Desk's layouts bar, fill offer and mouse (split out of windows.py, redesign phase 2.0): a title or border
pressed, pulled and dropped; snapping to an edge, a layout or into a window; Esc taking a drag back. Pure."""
from __future__ import annotations

from spyrig.windows_base import MIN_W, MIN_H, EPS, BAR_W, BAR_H, SLIP, LEFT, RIGHT, TOP, BOTTOM, TR, BR, LAYOUTS, \
    over, Win


# The workspace's top rows: rows 0 and 1, where the pointer maximizes or opens the layouts bar (BAR_ROWS), and row 2,
# the rest of the session window's top band (TOP_ROWS). A title drag of a floating window that starts in them moves it
# sideways or a row down there: the top edge counts only once the pointer has left rows 0 and 1, and a dock into a
# window's top band only once it has left rows 0 to 2 (window contract G9, G10). A docked or maximized window grabbed
# there comes off under the pointer, and the top edge maximizes it again at once, as in Windows.
BAR_ROWS, TOP_ROWS = 2, 3


class DeskDragMixin:
    """Part of windows.Desk: methods only; the state is the Desk's own (Desk.__init__)."""

    # ---------- the layouts bar and the fill offer ----------
    def _others(self, w: Win) -> list[Win]:
        """The other windows on screen, dialogs too (they act like all windows): the moved ones from
        the top, then the auto ones in order."""
        rest = [v for v in self.view if v is not w]
        return [v for v in reversed(rest) if not v.flows or v.max] + [v for v in rest if v.flows and not v.max]

    def layouts(self, w: Win) -> list:
        """The layouts bar: [(docks, {zone number: the Win that will fill it})], suggestions first; those that fit."""
        others = self._others(w)

        def ok(zones):
            return all(self.place(z)[2] >= MIN_W and self.place(z)[3] >= MIN_H for z in zones)
        base = [(z, {}) for z in LAYOUTS if ok(z)]
        more = [(z, dict(enumerate(others[:len(z) - 1], 1))) for z in ([LEFT, RIGHT], [TOP, BOTTOM], [LEFT, TR, BR])
                if len(others) >= len(z) - 1 and ok(z)]
        room = (self.W - 2) // BAR_W if self.H >= 14 else 0
        return (more[:max(0, room - len(base))] + base)[:room]

    def bar(self, w: Win | None = None) -> tuple[int, int, int, int] | None:
        """The layouts bar's rect for a window (default: the one it is open for); None: too small an area."""
        w = w or (self.fly["win"] if self.fly else None)
        n = len(self.layouts(w)) if w is not None else 0
        return ((self.W - BAR_W * n - 2) // 2, 1, BAR_W * n + 2, BAR_H) if n else None

    def bar_cells(self, w: Win | None = None) -> list:
        """The bar's zones to draw: (layout, zone, (x, y, w, h), the Win that will fill it or None)."""
        w = w or (self.fly["win"] if self.fly else None)
        box, out = self.bar(w), []
        for i, (zones, fill) in enumerate(self.layouts(w) if box else ()):
            for z, (x0, y0, x1, y1) in enumerate(zones):
                a, b, c, d = round(x0 * 12), round(x1 * 12) - 1, round(y0 * 6), round(y1 * 6) - 1
                out.append((i, z, (box[0] + 2 + BAR_W * i + a, box[1] + 1 + c, b - a, d - c), fill.get(z)))
        return out

    def bar_zone(self, w: Win, x: int, y: int) -> tuple | None:
        return next((("lay", i, z) for i, z, (a, b, ww, hh), _ in self.bar_cells(w)
                     if a <= x < a + ww + 1 and b <= y < b + hh + 1), None)      # the gap right of and below it counts

    def _zones(self, w: Win, i: int, z: int) -> list | None:
        """Layout i's zones and filling windows when it (still) has a zone z."""
        lays = self.layouts(w)
        return lays[i] if i < len(lays) and z < len(lays[i][0]) else None

    def apply(self, w: Win, i: int, z: int) -> bool:
        """Snap a window into zone z of layout i, and the windows the layout suggests into theirs; offer the rest."""
        lay = self._zones(w, i, z)
        if lay is None:
            return False
        zones, fill = lay[0], dict(lay[1])
        if z in fill:                                              # on a filled zone: that window takes the empty one
            fill[next(j for j in range(len(zones)) if j not in fill)] = fill.pop(z)
        for j, v in fill.items():
            self.snap(v, zones[j])
            self.raise_(v)
        self.snap(w, zones[z])
        self.raise_(w)
        sit = [v for v in self.seated(w) if v.dock in zones]
        taken = {v.dock for v in sit}
        self._offer(w, [q for j, q in enumerate(zones) if j != z and q not in taken], sit)
        return True

    def _beside(self, w: Win, zones) -> None:
        """After an edge snap: offer what is still empty of `zones`."""
        sit = [v for v in self.seated(w) if not over(v.dock, w.dock)]
        slots = []
        for q in zones:
            x0, y0, x1, y1 = q
            mid = (y0 + y1) / 2
            for part in [q] if not any(over(q, v.dock) for v in sit) else [(x0, y0, x1, mid), (x0, mid, x1, y1)]:
                if not any(over(part, v.dock) for v in sit):
                    slots.append(part)
        self._offer(w, slots, sit)

    def _offer(self, w: Win, slots, sit) -> None:
        wins = [v for v in self._others(w) if v not in sit] + list(self.minimized)
        self.assist = {"slots": slots, "wins": wins, "by": w} if slots and wins else None

    def offer_rows(self) -> list[tuple[int, int, int, int]]:
        """The fill offer's clickable rows, in the first empty slot: (first cell, end, row, number)."""
        if not self.assist:
            return []
        l, t, ww, hh = self.place(self.assist["slots"][0])
        return [(l + 2, l + ww - 2, t + 2 + i, i) for i in range(min(9, max(0, hh - 3), len(self.assist["wins"])))]

    def choose(self, n: int) -> bool:
        """Fill the first empty slot with the offer's window n."""
        a = self.assist
        if not a or not 0 <= n < len(a["wins"]):
            return False
        self.remember()
        w = a["wins"].pop(n)
        self.snap(w, a["slots"].pop(0))
        self.raise_(w)
        if not (a["slots"] and a["wins"]):
            self.assist = None
        return True

    def digit(self, n: int) -> bool:
        """A digit key (1-9): a window of the fill offer, else a layout and then a zone of the open layouts bar."""
        if self.drag or n < 1:
            return False
        if self.assist:
            return self.choose(n - 1)
        if self.fly:
            w, pick = self.fly["win"], self.fly["pick"]
            if pick is None:
                if n <= len(self.layouts(w)):
                    self.fly["pick"] = n - 1
            elif self._zones(w, pick, n - 1):
                self.fly = None
                self.remember()
                self.apply(w, pick, n - 1)
            return True
        return False

    def open_layouts(self, w: Win) -> bool:
        self.assist = None
        self.fly = {"win": w, "pick": None} if self.bar(w) else None
        return self.fly is not None

    # ---------- the mouse ----------
    def press(self, x: int, y: int, name: bool = True, tab: str | None = None) -> str:
        """A left press: "done" (the layouts bar, the fill offer, - or + took it), "close" (an X: `last_closed` is the
        pane), "grab" (a title or border: a drag may follow; nothing has changed yet, and drop() says "click" if none
        did) or "" (not the desk's: content, or nothing). A press elsewhere closes the bar and the offer; on an open bar
        that is all it does. `name`: the cell is on the window's name (the caller drew it): on a line shared with the window
        above, only the name moves the window; the rest of the line is the border between the two (_start). `tab`: the name there
        is this one's, behind the one in front (tabs_drawn off)."""
        self.drag = self.hover = None                              # a lost release: start over
        fly, assist, self.fly, self.assist = self.fly, self.assist, None, None
        if fly:
            hit = self.bar_zone(fly["win"], x, y)
            if hit and fly["win"] in self.view:
                self.remember()
                self.apply(fly["win"], *hit[1:])
            return "done"
        if assist:
            self.assist = assist
            n = next((n for a, b, row, n in self.offer_rows() if row == y and a <= x < b), None)
            if n is not None:
                self.choose(n)
                return "done"
            self.assist = None
        at = self.hit(x, y)
        if at is None or at[1] == "in":
            return ""
        w, g = at
        if g == "close":
            self.close(w.on)
            return "close"
        if g in ("min", "max"):
            self.command("m" if g == "min" else "x", w.on)
            return "done"
        tab_, tab = tab, self.tab_at(w, x) if g == "tab" else None
        if not self.tabs_drawn and len(w.tabs) > 1:                # (a name takes its own window out, the line all of them)
            tab = (tab_ if tab_ in w.tabs else w.on if name else None) if g in ("move", "tab") else None
        self.drag = {"win": w, "grip": "move" if g == "tab" else g, "x": x, "y": y, "rect": list(w.base), "tab": tab,
                     "moved": False, "name": name, "before": self._snapshot(), "win0": w, "home": (list(w.base), list(w.rect))}
        if w.free is not None and not (w.dock or w.max):           # floating: the top rows' edge waits (TOP_ROWS)
            self.drag.update(edge=y < BAR_ROWS, band=y < TOP_ROWS)
        return "grab"

    def right(self, x: int, y: int) -> bool:
        """A right press: on a window's top border or + it opens the layouts for that window."""
        at = self.hit(x, y)
        if at is None or at[1] not in ("max", "move", "tab"):
            return False
        self.cancel()
        return self.open_layouts(at[0])

    def _adopt(self) -> None:
        """Dock every window that is not floating where it is (before it shares a line), so the borders between them
        can be moved."""
        for w in list(self.view):
            if not w.max and (w.flows or w.dock):
                x, y, ww, hh = w.base
                self._keep(w)
                w.dock = (x / self.W, y / self.H, (x + ww) / self.W, (y + hh) / self.H)

    def _inner(self, w: Win, x: int, y: int) -> bool:
        """Whether a cell of a placed window's title line is on the line it shares with a window placed above it."""
        return y == w.rect[1] and not w.max and bool(w.dock or w.flows) and any(
            v is not w and not v.max and (v.dock or v.flows) and v.base[1] + v.base[3] == w.base[1]
            and v.rect[0] <= x < v.rect[0] + v.rect[2] for v in self.view)

    def crossing(self, x: int, y: int) -> bool:
        """Whether a line between placed windows side by side and one between windows one over the other meet here."""
        there = [v for v in self.view if not v.max and (v.dock or v.flows)
                 and v.rect[0] <= x < v.rect[0] + v.rect[2] and v.rect[1] <= y < v.rect[1] + v.rect[3]]
        return 0 < x < self.W and 0 < y < self.H and any(x in (v.base[0], v.base[0] + v.base[2]) for v in there) \
            and any(y in (v.base[1], v.base[1] + v.base[3]) for v in there)

    def _lines_at(self, w: Win, grip: str, x: int, y: int) -> list:
        """The lines a press at a cell takes: [(axis, its place as a dock's part of the area, its cell)]: those of `w`'s
        `grip`, and at a joint every other placed window's line through that cell, so a joint moves both ways and all
        the windows round it, whichever of them the cell is part of."""
        got = []
        for v in [w] + [v for v in self.view if v is not w and v.dock and not v.max]:
            l, t, ww, hh = v.rect
            if v is not w and not (l <= x < l + ww and t <= y < t + hh):
                continue
            bx, by, bw, bh = v.base
            for j, (g, cell, size) in enumerate((("L", bx, self.W), ("T", by, self.H), ("R", bx + bw, self.W), ("B", by + bh, self.H))):
                if (g in grip if v is w else cell == (x, y)[j % 2]) and 0 < cell < size \
                        and not any(a == j % 2 and abs(at - v.dock[j]) < EPS for a, at, _c in got):
                    got.append((j % 2, v.dock[j], cell))
        return got

    def hold(self, w: Win, x: int, y: int, rect, before: tuple, edge: bool = False, band: bool = False) -> None:
        """A window put under the pointer by its caller (a part torn off, a process pulled out of the tree) and dragged
        from there, floating at `rect`, as if its title were held at (x, y). `before`: what a drop's undo step goes back
        to; `edge`, `band`: the top rows wait (TOP_ROWS)."""
        w.free, w.dock, w.max, w.min = list(rect), None, False, False
        self._keep(w)
        self._touch()                                              # (as _start: over what is left of its stack)
        self.raise_(w)
        self.drag = {"win": w, "grip": "move", "x": x, "y": y, "rect": list(rect), "tab": None, "moved": True, "name": True,
                     "before": before, "win0": None, "home": None, "edge": edge, "band": band}
        self.pull(x, y)

    def take_out(self, pane) -> Win:
        """The window of `pane` alone, for a drag of it that starts elsewhere: a docked member out of its group, a tab out
        of its stack; a group's host with its whole window. Not remembered (the drag's drop is)."""
        if self.host_of(pane) not in (None, pane):
            self._quiet(lambda: self.undock(pane, self.own_rect(pane) or self.fit([0, 0, *self._least_out(pane)])))
        w = self.win_of(pane)
        if len(w.panes) > 1:
            size = w.free or self._loose(w)
            w.panes.remove(pane)
            w.tabs = [p for p in w.tabs if p != pane]
            if w.on == pane:
                w.on = next(iter(w.tabs or w.panes))
            w = Win([pane], free=list(size), members=self._parts_off(w, pane))
            self._settle()
        return w

    def _parts_off(self, w: Win, tab) -> list:
        """The members of a stack that are parts of `tab` (info's details), which leave it with that tab."""
        off = [m for m in w.members if self._part_of(m) == tab]
        w.members = [m for m in w.members if m not in off]
        return off

    def _least_out(self, pane) -> tuple:
        """The size a window with no rect of its own floats at (a member hidden in its group)."""
        return self.floats.get(pane, (0, 0, MIN_W, MIN_H))[2:]

    def _start(self, d: dict) -> None:
        """The drag's first motion: what was grabbed leaves its stack, its dock or the view's layout; a line between
        placed windows moves, off a window's name, and they stay where they are."""
        w = d["win"]
        d["moved"] = True
        if d["grip"] == "move" and not d["name"] and d["tab"] is None and self._inner(w, d["x"], d["y"]):
            d["grip"] = "T"
        if d["grip"] == "move":
            if d["tab"] is not None and len(w.tabs) > 1:           # a tab pulled out of its stack
                _, _, ww, hh = w.free or self._loose(w)
                y = w.rect[1]
                w.panes.remove(d["tab"])
                if w.on == d["tab"]:
                    w.on = next(p for p in w.tabs if p != d["tab"])
                w.tabs = [p for p in w.tabs if p != d["tab"]]
                d["win"] = w = Win([d["tab"]], free=[max(0, d["x"] - 4), y, ww, hh], members=self._parts_off(w, d["tab"]))
                self._settle()
            else:
                self._come_off(w, d["x"], d["y"])
            self._keep(w)
            self._touch()                                          # (what is left of its stack is there first: under it)
            self.raise_(w)
            d["rect"] = list(w.base)
            return
        if w.max:                                                  # resized: no longer maximized
            w.max, w.dock, w.free = False, None, list(w.base)
        elif w.dock or w.flows:
            edges = {"L": w.base[0], "T": w.base[1], "R": w.base[0] + w.base[2], "B": w.base[1] + w.base[3]}
            inner = "".join(g for g in d["grip"] if 0 < edges[g] < (self.W if g in "LR" else self.H))
            if inner:                                              # a border between windows (at a corner on the area's
                d["grip"] = inner                                  # edge: the one that is)
                self._adopt()
                self.raise_(w)
                d["docks"] = [(v, v.dock) for v in self.view if v.dock and not v.max]
                d["lines"] = self._lines_at(w, d["grip"], d["x"], d["y"])
                d["rect"] = list(w.base)
                return
            w.dock, w.free = None, list(w.base)                    # the area's edge: no longer docked
        else:
            w.free = list(w.base)
        self._keep(w)
        self.raise_(w)

    def _come_off(self, w: Win, x: int, y: int) -> None:
        """A window about to move floats: a docked one comes off at its old size, one filling the area (maximized, or
        alone in the view's layout) at a loose one, else it could not move at all; its title at row y, its middle at
        column x (a drag's pointer). One already floating stays where it is."""
        if w.dock or w.max or (w.flows and w.base[2] >= self.W and w.base[3] >= self.H):
            ww, hh = (w.free or self._loose(w))[2:]
            ww, hh = min(self.W, max(self.least_w(w), ww)), min(self.H, max(MIN_H, hh))
            w.dock, w.max, w.free = None, False, [max(0, x - ww // 2), y, ww, hh]
        else:
            w.free = list(w.base)

    def _loose(self, w: Win) -> list:
        """The rect a window with no place of its own floats at: as it is, at most three fifths of the area (more where
        its docked members need it: least_w)."""
        x, y, ww, hh = w.base
        return [x, y, max(self.least_w(w), min(ww, self.W * 3 // 5)), max(MIN_H, min(hh, self.H * 3 // 5))]

    def pull(self, x: int, y: int) -> bool:
        """The grabbed window follows the mouse; True when anything changed."""
        d = self.drag
        if not d:
            return False
        if not any(p in self.panes for p in d["win"].tabs):        # its pane went away meanwhile
            self.cancel()
            return True
        x, y = max(0, min(self.W - 1, x)), max(0, min(self.H - 1, y))
        if y >= BAR_ROWS:                                          # out of the top rows: their edges count from now on
            d["edge"] = False
        if y >= TOP_ROWS:
            d["band"] = False
        dx, dy = x - d["x"], y - d["y"]
        if not d["moved"]:
            if abs(dx) < (SLIP if d["grip"] == "move" else 1) and not dy:   # a hand's slip during a click moves nothing
                return False
            self._start(d)
        w = d["win"]
        l, t, ww, hh = d["rect"]
        if d["grip"] == "move":
            w.free = [max(0, min(self.W - ww, l + dx)), max(0, min(self.H - hh, t + dy)), ww, hh]
            self._touch()
            self._aim(w, x, y)
            return True
        if "lines" in d:
            self._shift(d, dx, dy)
            return True
        r, b = l + ww, t + hh
        if "L" in d["grip"]:
            l = max(0, min(r - MIN_W, l + dx))
        if "R" in d["grip"]:
            r = min(self.W, max(l + MIN_W, r + dx))
        if "T" in d["grip"]:
            t = max(0, min(b - MIN_H, t + dy))
        if "B" in d["grip"]:
            b = min(self.H, max(t + MIN_H, b + dy))
        w.free = [l, t, r - l, b - t]
        self._touch()
        return True

    def _aim(self, w: Win, x: int, y: int) -> None:
        """What a drop here would do: `hover`, and whether the layouts bar is open. A dialog aims as any window does;
a group is never stacked and nothing stacks onto one (but for one of its own parts: stackable). A drag of a floating window that started in the top rows and has
not left them (BAR_ROWS, TOP_ROWS) neither maximizes, opens the bar, stacks onto a label on the top row, nor docks into
a top band; the frame's side edges and corners still count."""
        d = self.drag or {}
        top, band = bool(d.get("edge")), bool(d.get("band"))
        onto = None
        for v in reversed(self.view):
            if v is not w and v.rect[0] <= x < v.rect[0] + v.rect[2] and v.rect[1] <= y < v.rect[1] + v.rect[3]:
                title = self.grip(v, x, y) in ("move", "tab") and self.stackable(v) and self.stackable(w)
                if title and (y > 0 or (not top and self.tab_at(v, x) is not None)):   # at the very top only a label:
                    onto = v                                       # the rest maximizes (a drag along the top row from
                    #                                                there: neither, it moves sideways)
                break
        zone, box = self.zone(x, y), self.bar(w)
        if top and zone == "max":
            zone = None
        side = zone is not None and zone != "max"
        inside = not top and box is not None and box[0] <= x < box[0] + box[2] and not side and \
            (y == 0 or (y == 1 and onto is None) or (self.fly is not None and y <= box[1] + box[3]))
        self.fly = {"win": w, "pick": None} if inside else None
        self.hover = self.bar_zone(w, x, y) if inside and y > 0 else onto if onto is not None and not side else zone
        if self.hover is None and not inside:                      # another window's edge band: docks into it
            dz = self.dock_zone(x, y, exclude=w)
            if dz is not None and not (band and dz[2] == "top") and self._preview_into(w, dz) is not None:
                self.hover = ("dock", *dz)

    def _shift(self, d: dict, dx: int, dy: int) -> None:
        """Move a border between docked windows: every one on that line moves with it."""
        docks = {id(v): list(dock) for v, dock in d["docks"]}
        for axis, was, edge in d["lines"]:
            off, size = self._base[axis], self._base[axis + 2]
            least = ((MIN_W, MIN_H)[axis] + 1) / size
            at = (edge + (dx, dy)[axis] - off) / size
            low = [dock[axis] for _, dock in d["docks"] if abs(dock[axis + 2] - was) < EPS]
            high = [dock[axis + 2] for _, dock in d["docks"] if abs(dock[axis] - was) < EPS]
            lo, hi = max(low + [0]) + least, min(high + [1]) - least
            if lo > hi:
                continue
            at = max(lo, min(hi, at))
            for v, dock in d["docks"]:
                for e in (axis, axis + 2):
                    if abs(dock[e] - was) < EPS:
                        docks[id(v)][e] = at
        for v, _ in d["docks"]:
            v.dock = tuple(docks[id(v)])
        self._touch()

    def preview(self) -> list | None:
        """The rect a drop would snap the dragged window to (None: it would stay or stack)."""
        w = self.drag["win"] if self.drag else None
        if w is None or self.hover is None or isinstance(self.hover, Win):
            return None
        if self.hover[0] == "dock":
            return self._preview_into(w, self.hover[1:])
        if self.hover == "max":
            return [0, 0, self.W, self.H]
        if isinstance(self.hover, str):
            return self.place_with(w, self.edge(self.hover, w)[0])
        lay = self._zones(w, *self.hover[1:])
        return self.place(lay[0][self.hover[2]]) if lay else None

    def _go_home(self, d: dict, onto: str | None = None) -> None:
        """The window dragged back at its place from before the drag, for a dock it hosts; `onto`: the host of the window
        that goes into it, whose own dock it leaves: the window dragged has that room too. One that came out of a stack
        has no place of its own from before: the room the docked windows leave."""
        w = d["win"]
        was = next((v for v in d["before"][0] if v.panes == w.panes), None)
        w.dock, w.free, w.max = (was.dock, was.free, was.max) if was is not None else (None, None, False)
        self._settle()
        self._touch()
        if w is d["win0"] and w.flows and not w.max:               # back in the view's layout, which the next arrange
            w.base, w.rect = (list(r) for r in d["home"])          # has: the room it had there, not the drag's
        inside = self.win_of(onto) if onto is not None else None
        if w.flows and not w.max and inside is not None and (inside.dock or was is None) and not any(v.flows for v in self._shown() if v is not w):
            w.base = self._room_without(inside)
            w.rect = list(w.base)

    def home_rect(self, gone: Win) -> list:
        """Where the window dragged was before the drag, once `gone` is no more (its panes are in it: dock_home)."""
        d = self.drag
        was = next((v for v in d["before"][0] if v.panes == d["win"].panes), None)
        if was is not None and was.max:
            return [0, 0, self.W, self.H]
        if was is not None and (was.free or was.dock):
            return self.place(was.dock) if was.dock else list(was.free)
        return self._room_without(gone)

    def _room_without(self, w: Win) -> list:
        """The room of the view's own layout once `w` is docked no more."""
        was = self._strip, self._base, self._free
        self._share_out([v.dock for v in self._shown() if v.dock and v is not w], True)
        got = list(self._free)
        self._strip, self._base, self._free = was
        return got

    def _preview_into(self, w: Win, at: tuple) -> list | None:
        """The rect a drop into another window gives the window dragged (None: refused): one that would host the group
        does so at its place from before the drag (_go_home), so the frost shows it there."""
        d, onto = self.drag, self.host_of(at[0]) or at[0]
        if not d or d["win"] is not w or not self.is_host(w.on) or self.is_host(onto):
            return self.preview_dock(w.on, *at)
        live, view = self._snapshot(), list(self.view)
        lone, places = dict(self._lone), {id(v): (v, list(v.base), list(v.rect), v.dock, v.free, v.max) for v in (*self.wins, *self.view)}
        wins, member_rects = list(self.wins), dict(self.member_rects)
        try:
            self._go_home(d, onto)
            return self.preview_dock(w.on, *at)
        finally:
            self.wins, self._lone, self.groups = wins, lone, live[2]
            for v, base, rect, dock, free, mx in places.values():
                v.base, v.rect, v.dock, v.free, v.max = base, rect, dock, free, mx
            self._lay()
            self.view, self.member_rects = view, member_rects

    def drop(self) -> str:
        """The button went up: "" (no drag), "click" (it never moved), "moved", "resized", "docked" or "stacked"."""
        d, hover = self.drag, self.hover
        self.drag = self.hover = None
        if not d:
            return ""
        self.fly = None
        if not d["moved"]:
            w, tab = d["win"], d["tab"]
            if tab is not None and tab in w.tabs and w.on != tab:      # a click on a tab shows it
                w.on, self.active, self.dirty = tab, tab, True
                self._touch()
            return "click"
        w, what = d["win"], "moved" if d["grip"] == "move" else "resized"
        if isinstance(hover, tuple) and hover[0] == "dock":       # into another window: one border, one title line
            onto = self.host_of(hover[1]) or hover[1]
            hosts = self.is_host(w.on) and not self.is_host(onto)
            if hosts:                                              # (the session's window stays put; any other leaves
                self._go_home(d, onto)                             # its dock, as the frost had it)
            if self.dock(w.on, *hover[1:], before=d["before"]):
                return "docked"
            self._restore(d["before"])                             # refused after all: everything as it was
            self._touch()
            return "moved"
        if isinstance(hover, (str, tuple)):
            if self.snap_to(w, hover, self._returns(d)):
                what = "docked"
        elif isinstance(hover, Win) and hover is not w and hover.tabs and not hover.min and self.stackable(hover) \
                and self.stackable(w):
            self._keep(hover)
            hover.panes += [p for p in w.panes if p not in hover.panes]
            hover.members += [m for m in w.members if m not in hover.members]   # (its own parts go with it)
            hover.on = w.on
            self.wins = [v for v in self.wins if v is not w]
            self.raise_(hover)
            what = "stacked"
        self._touch()
        self.remember(d["before"], hover if what == "stacked" else w)    # a dialog stacked is placed: undone too
        return what

    def snap_to(self, w: Win, hover, back=None) -> bool:
        """Snap a window where a drop on `hover` puts it: "max", a frame edge or corner (beside what is docked there,
        offering the rest), or a ("lay", layout, zone) of the layouts bar; `back`: where it floats when it comes off.
        Whether it was placed."""
        if hover == "max":
            self._keep(w)
            w.max, w.free = True, back
            return True
        if isinstance(hover, str):
            parts = self.edge(hover, w)
            self.snap(w, parts[0])
            w.free = back
            self._touch()
            self._beside(w, parts[1:])
            return True
        if self.apply(w, *hover[1:]):
            w.free = back
            return True
        return False

    def _returns(self, d: dict) -> list | None:
        """Where a window snapped by a drag goes back to: the place it floated at, or the view's layout (None)."""
        was = next((v for v in d["before"][0] if v.panes == d["win"].panes), None)
        if was is not None:
            return list(was.free) if was.free else None
        held = any(p in v.panes for v in d["before"][0] for p in d["win"].panes)
        return list(d["rect"]) if held else None                   # a tab pulled out of a stack keeps its loose place

    def cancel(self) -> bool:
        """Esc: closes the bar and the offer and takes back a drag (of a window, or of a line between members);
        whether there was any of these."""
        had, d = bool(self.fly or self.assist or self.drag), self.drag
        self.fly = self.assist = self.drag = self.hover = None
        if d and d["moved"]:
            self._restore(d["before"])
            self._touch()
        return self.group_cancel() or had
