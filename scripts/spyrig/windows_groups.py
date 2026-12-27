"""The Desk's groups (split out of windows.py, redesign phase 2.0): windows docked into one another, laid out
by a shared-mode panes.Grid per group (Desk.groups), and the docked dialogs saved and put back. Pure."""
from __future__ import annotations

import copy

from spyrig import panes
from spyrig.windows_base import MIN_W, MIN_H, OPPOSITE, Win


class DeskGroupsMixin:
    """Part of windows.Desk: methods only; the state is the Desk's own (Desk.__init__)."""

    def _regroup(self, here: set) -> None:
        """Groups after panes came and went: a group whose host is not there now is handed to a member that is, the
        host staying in it as a member, so nothing there is hidden behind it; members not there now (a docked dialog
        closed too: it opens there again, G4) are closed in the group's grid until they come back. A group with no
        window, or of one, is no group."""
        for host in list(self.groups):
            if host in self.groups and self._win(host) is None:
                self._dissolve(host)
        for host in list(self.groups):
            g = self.groups[host]
            if host not in here and (new := self._heir(host, here)) is not None:
                self._rehost(host, new, keep=True)
                host, g = new, self.groups[new]
            if any(m in here for m in g.panes):
                g.closed = {m for m in g.panes if m not in here} | self._stood(g, here)
                g.max = None if g.max in g.closed else g.max
                g._expand_one()

    def _stood(self, g, here: set) -> set:
        """The members of group grid `g` hidden by a stand-in (stand_in): each whose stand-in is in the group and there
        now."""
        return {h for h, s in self.stands.items() if h in g.panes and s in g.panes and s in here} if self.stands else set()

    def _heir(self, host, here=None) -> str | None:
        """Who takes a group over from its host: a member in `hosts` first, then the first in the grid's reading order
        (of those there now, when `here` is given)."""
        rest = [n for n in self.groups[host].tree().names() if n != host and (here is None or n in here)]
        return next((n for n in rest if self.is_host(n)), rest[0] if rest else None)

    def _rehost(self, old, new, keep: bool = False) -> None:
        """The group of `old` is `new`'s now, in the same window (its place, its state); `old` stays in it as a member
        when `keep`, else the caller takes it out. The host gives way last."""
        g = self.groups[new] = self.groups.pop(old)
        g.panes = {**{k: v for k, v in g.panes.items() if k != new}, new: g.panes[new]}
        w = self._win(old)
        if w is None:
            return
        w.members = ([old] if keep else []) + [m for m in w.members if m != new]
        w.panes, w.on, w.tabs = [new], new, [new] if new in w.docked else []
        w.docked = [m for m in w.docked if m != new]

    def _dissolve(self, host) -> None:
        """No group any more: its members (if any are left) are windows of their own again, wherever the caller's
        layout and floats put them."""
        self.groups.pop(host, None)
        w = self._win(host)
        if w is not None:
            w.members, w.docked = [], []

    def _ungroup(self, pane) -> None:
        """A pane out of its group: a host hands the group on (_heir); a group left with one is dissolved."""
        host = self.host_of(pane)
        if host is None:
            return
        if self.stands and pane in self.stands.values():          # a stand-in that leaves stands in no more
            self.stands = {h: s for h, s in self.stands.items() if s != pane}
        if pane == host:
            new = self._heir(host)
            if new is None:
                self._dissolve(host)
                return
            self._rehost(host, new)
            host = new
        g, w = self.groups[host], self._win(host)
        g.remove(pane)
        if w is not None:
            w.members = [m for m in w.members if m != pane]
            w.docked = [m for m in w.docked if m != pane]
        if len(g.panes) < 2:
            self._dissolve(host)

    def member_at(self, x: int, y: int) -> str | None:
        """The member of a group drawn at a cell (its host's included), None: no group there. A line between two members
        belongs to the one right of it or under it, the group's own right and bottom border to the one inside it."""
        for w in reversed(self.view):
            l, t, ww, hh = w.rect
            if l <= x < l + ww and t <= y < t + hh:
                g = self.groups.get(self.group_host(w)) if w.docked else None
                h = g.hit(x, y) if g is not None else None
                return h.pane if h is not None else None
        return None

    def move_member(self, m, target, side: str, before: tuple | None = None) -> bool:
        """A docked member to another place in its own group: beside the member `target`, or on that side of the whole
        group (None). Refused when anything would have to give way. Remembered (as of `before`)."""
        host = self.host_of(m)
        if host is None or side not in OPPOSITE:
            return False
        before = before if before is not None else self._snapshot()
        if not self.groups[host].dock(m, target, side):
            return False
        self.active = m
        self.remember(before)
        self._touch()
        return True

    def preview_member(self, m, target, side: str) -> list | None:
        """The rect move_member would give the member, None when refused."""
        host = self.host_of(m)
        w = self.win_of(host) if host is not None else None
        if w is None or side not in OPPOSITE:
            return None
        got = self.groups[host].preview(m, target, side)
        return list(got) if got is not None else None

    # ---------- groups: windows docked into one another ----------
    def _min(self, pane) -> tuple:
        return panes.least(self.mins.get(pane, (MIN_W, MIN_H)))

    def least_w(self, w: Win) -> int:
        """The least width that keeps each member of a window's group that shows now on screen, the host as narrow as it
        can be laid out (`slim`): the process tree gives way in a window under 47 columns. MIN_W for a window alone."""
        g = self.groups.get(self.group_host(w)) if w.docked else None
        if g is None:
            return MIN_W
        g = copy.copy(g)                                             # (only its minimums differ)
        g.panes = {n: (min(m[0], self.slim.get(n, m[0])), m[1]) for n, m in g.panes.items()}
        return min(self.W, max(MIN_W, g.need()[0]))

    def _alone(self, pane) -> panes.Grid:
        """The grid of a window in no group: its one leaf, which a window docking into it splits."""
        return panes.Grid({pane: self._min(pane)}, {"g": (0, panes.TILE)}, shared=True)

    def _plan(self, wid, onto, target, side):
        """What dock(wid, onto, target, side) would do: (the host, the window going in, its group grid as it would
        be, the ids that go in, the host window's rect), or None when it is refused. The window going in is `wid`, or,
        when `wid` is in `hosts` and `onto` is not, `onto` (the session's window dropped on a dialog hosts the group:
        the dialog goes in on the other side; a drag of a maximized window shrank it, so one with no room for the
        dialog as it floats grows to what both need)."""
        w = self.win_of(wid)
        new = w is None and wid not in self.all                    # a window not opened yet (a part being torn off)
        host = self.host_of(onto) or onto
        h = self.win_of(host)
        if (h is None or h not in self.view or side not in OPPOSITE or len(h.panes) > 1 or host not in h.tabs
                or (not new and (w is None or w is h or w not in self.view or len(w.panes) > 1))):
            return None                                            # a stack never docks, nor takes one (one with a
        if not new and wid not in w.tabs and wid not in w.docked:  # tab not there now is still a stack)
            return None
        base, going, target, grow = host, wid if new or wid in w.docked else w.on, target, False
        if self.is_host(going) and not self.is_host(base):
            base, going, target, side = going, base, None, OPPOSITE[side]
            grow = True
        bw = self.win_of(base)
        g = copy.deepcopy(self.groups[base]) if base in self.groups else self._alone(base)
        rect = tuple(bw.rect)
        g.layout(rect)
        grow = grow and bw.free is not None and not (bw.max or bw.dock)
        if not new and going in self.groups and self.win_of(going) is not bw:   # a group goes in whole, its splits kept
            sub = self.groups[going]
            node, mins, shut, folded = copy.deepcopy(sub.tree()), dict(sub.panes), set(sub.closed), set(sub.collapsed)
        else:
            node, mins, shut, folded = panes.Node(going), {going: self._min(going)}, set(), set()
        if not g.insert(node, mins, target, side):
            if not grow:
                return None
            g.layout((0, 0, self.W, self.H))
            if not g.insert(node, mins, target, side):
                return None
            need = g.need()
            rect = tuple(self.fit([*rect[:2], max(rect[2], need[0]), max(rect[3], need[1])]))
        g.closed |= shut
        g.collapsed |= folded
        return base, going, g, node.names(), rect

    def dock(self, wid, onto, target=None, side: str = "right", before: tuple | None = None) -> bool:
        """Dock a window (its shown pane `wid`, or a member of another group) into the window `onto` (or the group it is
        in): beside the member `target`, or on that side of the whole group (None). `onto` becomes a group's host if it
        was alone; a group docked goes in whole, its members joining. Refused, with nothing changed, when anything would
        have to give way, for a stack, or into its own group. Remembered (as of `before`, a drag's snapshot from before
        it moved anything, else now)."""
        plan = self._plan(wid, onto, target, side)
        if plan is None:
            return False
        base, going, g, _, rect = plan
        before = before if before is not None else self._snapshot()
        self.fly = self.assist = None                              # a new arrangement: the last snap's offer is moot
        if self.host_of(going) not in (None, going):                 # a member of another group leaves it
            self._ungroup(going)
        gw = self.win_of(going)
        joining = [going, *(gw.members if going in self.groups else ())]
        self.groups.pop(going, None)
        self.wins = [v for v in self.wins if v is not gw]
        self._lone.pop(going, None)
        bw = self.win_of(base)
        if bw not in self.wins:
            self.wins.append(bw)
            self._lone.pop(base, None)
        bw.default = False
        if tuple(rect) != tuple(bw.rect):
            bw.free = list(rect)
        bw.members += [m for m in joining if m not in bw.members]
        self.groups[base] = g
        self.remember(before)
        self._touch()
        self.raise_(wid)                                             # the group in front, the keys on what docked
        return True

    def join(self, wid, host, side: str = "left", share: float | None = None) -> bool:
        """`wid`, a window alone that nobody placed, into the group `host` is in (one made with `host` alone) at that
        side of the whole group, with `share` of the host's room when given (taken from the host beside it, the
        others as they were; else of the whole group's). Unlike dock() it is never
        refused for room: what has none gives way, the newest first, as in any group (the process tree, which the
        caller docks by default). Not
        remembered: it takes back nothing the user did. False, nothing changed: `host` is not alone in its window
        (a stack), or `wid` is not alone in its own."""
        base = self.host_of(host) or host
        bw, w = self.win_of(base), self.win_of(wid)
        if (bw is None or w is None or w is bw or len(bw.panes) > 1 or base not in bw.tabs or w.panes != [wid]
                or w.members or self.host_of(wid) is not None or side not in OPPOSITE):
            return False
        g = copy.deepcopy(self.groups[base]) if base in self.groups else self._alone(base)
        g.layout((0, 0, 10 ** 4, 10 ** 4))                       # (room for all: arrange's layout has each give way)
        was = [(k, k.w) for k in panes.walk(g.own())]
        if not g.insert(panes.Node(wid), {wid: self._min(wid)}, None, side):
            return False
        for k, v in was:                                         # the others' splits as they were, to the digit (a
            k.w = v                                              # group saved without it reads back the same)
        root = g.own()
        leaf = next((k for k in root.kids if k.name == wid), None) if root.kids else None
        if share is not None and leaf is not None and 0 < share < 1:
            mine = next((k for k in root.kids if k.name == base), None)
            if mine is not None:                                 # beside the host: a share of the host's room
                leaf.w, mine.w = mine.w * share, mine.w * (1 - share)
            else:
                leaf.w = sum(k.w for k in root.kids if k is not leaf) * share / (1 - share)
        self.fly = self.assist = None
        self.wins = [v for v in self.wins if v is not w]
        self._lone.pop(wid, None)
        if bw not in self.wins:
            self.wins.append(bw)
            self._lone.pop(base, None)
        bw.default = False
        bw.members += [wid] if wid not in bw.members else []
        self.groups[base] = g
        self._touch()
        return True

    def undock(self, wid, rect) -> bool:
        """A docked window out of its group, floating at `rect`: a member leaves; the host leaves the rest a group under
        the next member (_heir), which keeps the group's window. A pane in `hosts` never leaves the group it hosts.
        A group left with one is no group. Remembered."""
        host = self.host_of(wid)
        if host is None or (wid == host and self.is_host(wid)):
            return False
        if self.groups[host].max == wid:                           # maximized in its group: out at its own size (at
            own = self.own_rect(wid)                               # its own place for W u), the group un-maximized
            if own is not None:
                at = list(rect) == list(self.member_rects.get(wid) or ())
                rect = own if at else [rect[0], rect[1], own[2], own[3]]
        before = self._snapshot()
        self.fly = self.assist = None
        self._ungroup(wid)
        self._settle()
        self._keep(Win([wid], free=self.fit(list(rect))))
        self.active = wid
        self.remember(before)
        self._touch()
        return True

    def take_apart(self, wins) -> list[Win]:
        """Every group and stack of `wins` (windows on screen, back to front) taken apart (Cascade all): each member and
        each tab there now a window of its own, a stack's shown tab in front of the others, a member after its host.
        A part whose home is in the same group (`home`: info's details) stays docked in its home. What is not there now
        (closed) keeps its place. Returns the windows there are then, back to front; where they float is the caller's
        to say. Not remembered."""
        self.fly = self.assist = None
        out = []
        for v in wins:
            if len(v.panes) > 1:
                self._keep(v)
                out += [*self._tabs_out(v), v]
            else:
                out += [v, *(self._members_out(v) if v.docked else ())]
        self._touch()
        return out

    def _members_out(self, v: Win) -> list[Win]:
        """The members of a group there now, out as windows of their own, in the grid's reading order (take_apart)."""
        host, here = v.panes[0], {*v.docked, v.panes[0]}
        rects = {m: self.own_rect(m) for m in here}
        parts = {m: self._part_of(m) for m in v.docked if self._part_of(m) in here}
        out = []
        for m in [n for n in self.groups[host].tree().names() if n in v.docked]:
            if parts.get(m) == host:
                continue
            self._ungroup(m)
            if m not in parts:
                out.append(self._keep(Win([m], free=list(v.rect))))
        self._touch()
        for m, home in parts.items():
            if home != host:                                       # both came out: together again, as they sat
                a, b = rects[home] or [0, 0, 1, 1], rects[m] or [0, 1, 1, 1]
                ax = 0 if a[1] == b[1] else 1
                side = ("left", "right") if ax == 0 else ("top", "bottom")
                self.join(m, home, side[b[ax] > a[ax]], b[2 + ax] / (a[2 + ax] + b[2 + ax]))
        return out

    def own_rect(self, m) -> list | None:
        """A member's rect in its group as it is when nothing in the group is maximized (its own size, where it sits
        beside the others), None: not drawn in a group."""
        host = self.host_of(m)
        w = self.win_of(host) if host is not None else None
        if w is None or not w.rect:
            return None
        g = copy.deepcopy(self.groups[host])
        g.max = None
        r = g.layout(tuple(w.rect)).panes.get(m)
        return list(r) if r is not None else None

    # zoom on a docked process window maximizes it alone; Esc puts it back docked
    def lift(self, wid, rect) -> dict | None:
        """A member out of its group, maximized alone over the frame (its window floats at `rect` when restored), for
        put_back: where it was (its host, the group's grid as it was, its side and neighbor there). None, nothing
        changed: not a member (alone, or a group's host). Not remembered: zoom is no undo step."""
        host = self.host_of(wid)
        if host is None or host == wid:
            return None
        g = self.groups[host]
        place = {"host": host, "grid": copy.deepcopy(g), **dict(zip(("target", "side"), _side_of(g.tree(), wid)))}
        stood = next((h for h, s in self.stands.items() if s == wid), None)
        if stood is not None:                                        # a stand-in: its host shows meanwhile
            del self.stands[stood]
            place["stands"] = stood
        self.fly = self.assist = None
        self._ungroup(wid)
        self._settle()
        w = self._keep(Win([wid], free=self.fit(list(rect))))
        w.max = True
        self._touch()
        self.raise_(w)
        return place

    def put_back(self, wid, place: dict) -> bool:
        """The member lift took out, docked into its host again where it was: the group's grid as it was (the same
        side, the same size) while the group holds the same windows; else beside the same neighbor (or on that side of
        the group). False, nothing changed: its host is gone or not shown, or the dock is refused. Not remembered."""
        host, saved = place["host"], place["grid"]
        hw, w = self.win_of(host), self.win_of(wid)
        if hw is None or w is None or w is hw or hw not in self.view or len(hw.panes) > 1 or w.panes != [wid]:
            return False
        now = set(self.groups[host].panes) if host in self.groups else {host}
        stood = place.get("stands")                                  # (it stood in for that member: it does again)
        if stood is not None and (self.stands.get(stood) not in (None, wid) or stood not in now):
            stood = None
        if now | {wid} == set(saved.panes) and wid not in now:
            self.fly = self.assist = None
            self.wins = [v for v in self.wins if v is not w]
            self._lone.pop(wid, None)
            if hw not in self.wins:
                self.wins.append(hw)
                self._lone.pop(host, None)
            hw.default = False
            hw.members += [wid] if wid not in hw.members else []
            self.groups[host] = copy.deepcopy(saved)
            if stood is not None:
                self.stands[stood] = wid
            self._touch()
            self.raise_(wid)
            return True
        if stood is not None:
            return self.stand_in(wid, stood)
        target = place.get("target") if place.get("target") in now else None
        return self._quiet(lambda: self.dock(wid, host, target, place.get("side") or "right"))

    def _quiet(self, change) -> bool:
        """A change made by a call that remembers (dock), not remembered: no undo step (as zoom). Its result."""
        undo, told, self.on_change = list(self.undo), self.on_change, None
        try:
            if not change():
                return False
        finally:
            self.on_change = told
        self.undo = undo
        return True

    # ---------- a member standing in for another (the tree drill-in, design tree-drill §3.4 (c)) ----------
    # the process
    # window docks into the session window's group in the session window's place, the boxes hidden while it is there.
    # `stands` {member hidden: its stand-in}; the hidden one is closed in its group's grid (_regroup) while its stand-in
    # is in the group and there.
    def stand_in(self, wid, host, squeeze: bool = False) -> bool:
        """`wid` (a window alone, or a member of another group) docks into the group `host` is in (one made with
        `host` alone) in `host`'s place, and `host` is hidden while it is there: nested beside `host` across the split
        `host` is in, so it takes exactly `host`'s room and gives it back when it goes. Not remembered (as zoom).
        `squeeze`: not refused for room (a layout put back has it so): what has none gives way, as in any group.
        False, nothing changed: `host` has a stand-in already, or the dock is refused."""
        if self.stands.get(host) not in (None, wid) or wid == host:
            return False
        if self.stands.get(host) == wid:
            return True
        g = self.groups.get(self.host_of(host) or host)
        across = _side_of(g.tree(), host)[1] if g is not None else None
        side = "right" if across in ("top", "bottom") else "bottom"   # (alone: under it, so a window docked beside the
        #                                                                two later takes its share of the whole)
        # (the others' splits as they were, to the digit: a dock evens every split's weights, and what is saved of the
        # group, unstood, must be what it was)
        was = {frozenset(k.names()): k.w for k in panes.walk(g.tree())} if g is not None else {}
        # (the host is hidden at once: its own least size does not refuse the dock, only the stand-in's own)
        least, had = (MIN_W, MIN_H), self.mins.get(host)
        kept = g.panes.get(host) if g is not None else None
        self.mins[host] = least
        if kept is not None:
            g.panes[host] = least
        hw, big = self.win_of(host), g.max if g is not None else None
        small = squeeze and hw is not None and hw.min
        if small:
            hw.min = False
            self._touch()
        if squeeze and hw is not None:
            hw.rect = [0, 0, 10 ** 4, 10 ** 4]                       # (only while it docks: _seam has its own again)
        try:
            ok = self._quiet(lambda: self.dock(wid, host, host, side))
        finally:
            if had is None:
                self.mins.pop(host, None)
            else:
                self.mins[host] = had
            gg = self.groups.get(self.host_of(host) or host)
            if gg is not None and host in gg.panes:
                gg.panes[host] = panes.least(had or (MIN_W, MIN_H))
        if not ok:
            self._touch()
            return False
        g = self.groups[self.host_of(host)]                          # it gives way last, as the host it stands in for
        g.panes = {**{k: v for k, v in g.panes.items() if k != wid}, wid: g.panes[wid]}
        for k in panes.walk(g.own()):
            names = set(k.names())
            if names != {wid} and (w := was.get(frozenset(names - {wid}))) is not None:
                k.w = w
        self.stands[host] = wid
        if squeeze:                                                  # (and as it was: a member maximized, minimized)
            g.max = wid if big == host else big if big in g.panes else None
            self.win_of(host).min = small
        self._touch()
        return True

    def stand_out(self, host, rect=None) -> str | None:
        """`host`'s stand-in leaves: `host` shows again, the stand-in floats at `rect` (else where it was drawn) as a
        window of its own, for the caller to close or put elsewhere. Not remembered. Its id, None: none."""
        wid = self.stands.pop(host, None)
        if wid is None:
            return None
        if self.host_of(wid) is not None:
            rect = list(rect or self.member_rects.get(wid) or (self.W // 10, self.H // 10, self.W * 4 // 5, self.H * 4 // 5))
            self.fly = self.assist = None
            self._ungroup(wid)
            self._settle()
            self._keep(Win([wid], free=self.fit(rect)))
        self._touch()
        return wid

    def stand_in_for(self, host) -> str | None:
        """The member standing in for `host`, None: none."""
        return self.stands.get(host)

    def dock_zone(self, x: int, y: int, exclude=None) -> tuple | None:
        """Where a window dragged to this cell would dock: (the host, the member beside which or None, side), None for
        no dock. The window under the cell (but `exclude`, the one dragged, a Win or a pane) is asked with its group's
        grid (a lone window with a grid of one) for an edge band: the outer 2 columns or row dock at that side of the
        whole window, a member's quarter beside it. A title line stacks instead, a stack is never docked into, and a
        stack dragged offers no dock."""
        ex = exclude if isinstance(exclude, Win) or exclude is None else self.win_of(exclude)
        if ex is not None and len(ex.panes) > 1:
            return None
        for v in reversed(self.view):
            l, t, ww, hh = v.rect
            if v is ex or not (l <= x < l + ww and t <= y < t + hh):
                continue
            if y == t or len(v.panes) > 1:
                return None
            host = v.panes[0]
            g = self.groups.get(host) if v.docked else None
            g = g if g is not None else self._alone(host)
            g.layout(tuple(v.rect))
            z = g.zone(x, y, ex.on if ex is not None else "", band=True)
            return (host, z[0], z[1]) if z is not None else None
        return None

    def preview_dock(self, wid, onto, target=None, side: str = "right") -> list | None:
        """The rect the window `wid` would take if docked so (the frost while it is dragged), None when refused."""
        plan = self._plan(wid, onto, target, side)
        if plan is None:
            return None
        base, going, g, names, rect = plan
        names = [base] if base == wid else names                     # the session's window hosts: it is where it goes
        rects = [r for n, r in g.layout(tuple(rect)).panes.items() if n in names]
        if not rects:
            return None
        x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
        return [x0, y0, max(r[0] + r[2] for r in rects) - x0, max(r[1] + r[3] for r in rects) - y0]

    def _group_at(self, x: int, y: int) -> str | None:
        """The host of the group drawn at a cell."""
        for w in reversed(self.view):
            l, t, ww, hh = w.rect
            if l <= x < l + ww and t <= y < t + hh:
                return self.group_host(w) if w.docked else None
        return None

    def group_press(self, x: int, y: int) -> bool:
        """A press on a line between members of a group: it is held (group_pull drags it live)."""
        self.group_cancel()
        host = self._group_at(x, y)
        if host is None:
            return False
        before = self._snapshot()
        if not self.groups[host].press(x, y):
            return False
        self._gdrag = host, before
        return True

    def group_pull(self, x: int, y: int) -> bool:
        """The held line follows the mouse; True when a size changed."""
        if self._gdrag is None or self._gdrag[0] not in self.groups:
            return False
        if self.groups[self._gdrag[0]].drag(x, y):
            self._seam()
            return True
        return False

    def group_drop(self) -> bool:
        """The line let go: remembered when anything moved; whether it did."""
        if self._gdrag is None:
            return False
        host, before = self._gdrag
        self._gdrag = None
        g = self.groups.get(host)
        if g is None:
            return False
        g.release()
        old = before[2].get(host)
        if old is not None and g.to_json() == old.to_json():
            return False
        self.remember(before)
        return True

    def group_cancel(self) -> bool:
        """Esc: the held line back where it was."""
        if self._gdrag is None:
            return False
        host, _ = self._gdrag
        self._gdrag = None
        if host in self.groups and self.groups[host].cancel():
            self._seam()
        return True

    def group_even(self, x: int, y: int) -> bool:
        """A double-click on a line between members: both sides the same size. Remembered."""
        host = self._group_at(x, y)
        if host is None:
            return False
        before = self._snapshot()
        if not self.groups[host].equal(x, y):
            return False
        self.remember(before)
        self._seam()
        return True

    # ---------- saving ----------
    # The Desk itself is never saved (places, stacks, cascades). The caller saves the dialogs that are docked (owner
    # "DIALOGS ARE WINDOWS": "only a docked one is saved"): into its own window's group (group_json) and at
    # a frame edge (edge_docked), and puts them back at the next start (load_group, place_edge), after it opened them;
    # it saves the places of the pulled-out boxes and the process windows too, and puts them back the same way (G7).
    def group_json(self, host, keep, to_host=()) -> tuple | None:
        """The group `host` hosts with only the members in `keep` (and the host): (its grid's to_json(), those members
        in reading order), None when there is no such group or none of `keep` is in it. The room of a member in
        `to_host` beside the host goes back to the host (as it was before that member took it: join's share), the
        others' to their neighbors by weight. The live group is not changed."""
        g = self.unstood(host)
        if g is None:
            return None
        for k in panes.walk(g.own()):
            kids = {c.name: c for c in k.kids if c.name is not None}
            if host in kids:
                for n in to_host:
                    if n in kids and n not in keep:
                        kids[host].w += kids[n].w
                        kids[n].w = 0.0
        for n in list(g.panes):
            if n != host and n not in keep:
                g.remove(n)
        names = [n for n in g.tree().names() if n != host]
        return (g.to_json(), names) if names else None

    def unstood(self, host) -> panes.Grid | None:
        """A copy of the group `host` hosts as it is without its stand-ins (stand_in): each out of it, the member it
        stands in for open in its place with its room, as when the stand-in goes; what is saved of a group (a stand-in
        is never saved). None: no such group."""
        g = self.groups.get(host)
        if g is None:
            return None
        g = copy.deepcopy(g)
        for h, s in self.stands.items():
            if s in g.panes and h in g.panes:
                g.remove(s)
                g.closed.discard(h)
        return g

    def edge_docked(self, keep) -> dict:
        """{pane: its dock fractions} of each pane in `keep` alone in a window docked at a frame edge (by Ctrl+arrows, a
        drag to the edge, the layouts bar or Tile; maximized or minimized from there too): not stacked, not hosting a
        group."""
        return {w.panes[0]: list(w.dock) for w in self.wins
                if len(w.panes) == 1 and w.panes[0] in keep and w.tabs and w.dock and not w.members}

    def load_group(self, host, data, members) -> bool:
        """A group saved by group_json back: each of `members` that is there, alone in its window and in no group, docked
        into `host`'s window, laid out by the saved grid (`data`; what it cannot place goes where docking would put it).
        Not remembered: it takes back nothing the user did. False: no group made (the host is not there, is in a group
        or a stack already, or none of `members` can go in)."""
        hw = self.win_of(host)
        if hw is None or len(hw.panes) > 1 or host not in hw.tabs or self.host_of(host) is not None:
            return False
        ok = []
        for m in dict.fromkeys(members):
            w = self.win_of(m)
            if m != host and w is not None and w is not hw and w.panes == [m] and not w.members and self.host_of(m) is None:
                ok.append(m)
        if not ok:
            return False
        g = panes.Grid({**{m: self._min(m) for m in ok}, host: self._min(host)}, {"g": (0, panes.TILE)}, shared=True)
        g.from_json(data)                                          # (the host last: it gives way last)
        for m in ok:
            gone = self.win_of(m)
            self.wins = [v for v in self.wins if v is not gone]
            self._lone.pop(m, None)
        if hw not in self.wins:
            self.wins.append(hw)
            self._lone.pop(host, None)
        hw.default = False
        hw.members += [m for m in ok if m not in hw.members]
        self.groups[host] = g
        self._touch()
        return True

    # ---------- a whole layout, saved under a name and put back ----------
    # The caller names the panes for the file (`name`: None for one it leaves out) and reads them back, opens what the
    # layout has and closes nothing: a window the layout does not name stays as it is.
    def layout_json(self, name) -> dict:
        """Every window there is now, back to front, each {"panes", "on", "members"} with "dock" or "free" (its rect as
        fractions of the area), "max", "min" and "default" when so, and {"groups": {host: its grid}}. A stand-in is not
        in it (the member it hides has its place), nor a pane `name` gives None for."""
        named = lambda ps: [n for p in ps if p not in stand and (n := name(p)) is not None]
        stand, rows, groups = set(self.stands.values()), [], {}
        held = self._held()
        lone = [w for p, w in self._lone.items() if p in self.panes and p not in held]
        for w in [*lone, *self.wins]:
            tabs = named(w.tabs)
            if not tabs:
                continue
            here = [p for p in w.members if p in self.panes]
            row = {"panes": tabs, "on": name(w.on) if name(w.on) in tabs else tabs[0], "members": named(here)}
            if w.dock:
                row["dock"] = list(w.dock)
            elif w.free and not w.default:
                row["free"] = [round(v / d, 5) for v, d in zip(w.free, (self.W, self.H, self.W, self.H))]
            row.update({k: True for k, v in (("max", w.max), ("min", w.min), ("default", w.default)) if v})
            rows.append(row)
        for host in self.groups:
            g, place = copy.deepcopy(self.groups[host]), {}
            for h, s in self.stands.items():                       # (a stand-in's place is the hidden one's: as drawn)
                if h in g.panes and s in g.panes:
                    g.remove(h)
                    place[s] = h
            for n in list(g.panes):
                if n not in self.panes or name(place.get(n, n)) is None:
                    g.remove(n)
            if len(g.panes) > 1 and name(host) is not None:
                groups[name(host)] = panes.renamed(g.to_json(), {n: name(place.get(n, n)) for n in g.panes})
        return {"wins": rows, "groups": groups}

    def layout_step(self) -> tuple:
        """The windows as they are, for the undo step of place_layout, taken before anything opens for it (_undo's
        items: the floating dialogs and the stand-ins too)."""
        snap = self._snapshot()
        return (*snap, {v.panes[0] for v in snap[0] if self.floating_dialog(v)}, dict(self.stands), True)

    def place_layout(self, rows: list, groups: dict, before: tuple) -> None:
        """The windows put where a layout has them: `rows` and `groups` as layout_json gives them, with the panes' ids
        here. What is not there is skipped. A window not in `rows` stays as it is and in front of the others: one docked
        into a window that moved is docked beside the same neighbor again. Remembered, as of `before`."""
        self.cancel()
        self.fly = self.assist = None
        plan, used = [], set()
        for row in rows:                                           # (each pane once: its first place)
            tabs, mem = ([p for p in dict.fromkeys(row.get(k) or ()) if p in self.panes and p not in used]
                         for k in ("panes", "members"))
            mem = [m for m in mem if m not in tabs]
            if not tabs and mem:                                   # its host is not there: the next member hosts
                tabs = [next((m for m in mem if self.is_host(m)), mem[0])]
                mem = [m for m in mem if m not in tabs]
            used.update(tabs, mem)
            if tabs:
                plan.append((row, tabs, mem))
        strays = self._layout_out(used)
        others, placed = list(self.wins), []
        self.wins = placed
        for row, tabs, mem in plan:
            placed.append(self._layout_win(row, tabs, mem, groups))
        self.wins = placed + others
        self._settle()
        self._touch()
        for wid, place in strays:
            self._layout_back(wid, place)
        self._touch()
        self.remember(before)

    def _layout_out(self, used: set) -> list:
        """The panes a layout places taken out of every window and group; the windows docked beside them that it does not
        place, for _layout_back: [(pane, where it was)]."""
        strays = []
        for host, g in list(self.groups.items()):
            if host not in used:
                continue
            for m in [n for n in g.tree().names() if n not in used and n != host]:
                w = self._win(host)
                r = g.own_share(m)
                target, side = _side_of(g.tree(), m)
                near = target if target in used else None
                strays.append((m, {"host": near or host, "target": near, "side": side or "right", "share": r,
                                   "rect": self.own_rect(m) or (list(w.rect) if w is not None else [0, 0, MIN_W, MIN_H])}))
        for m, _place in strays:
            self._ungroup(m)
        for p in used:
            self._ungroup(p)
            self._lone.pop(p, None)
            self.closed.pop(p, None)
            w = self._win(p)
            if w is not None:
                w.panes.remove(p)
                w.on = w.on if w.on != p else (w.panes or [p])[0]
                if not w.panes:
                    self.wins = [v for v in self.wins if v is not w]
        for m, place in strays:
            if self._win(m) is None:
                self.wins.append(Win([m], free=self.fit(place["rect"])))
        return strays

    def _layout_win(self, row: dict, tabs: list, mem: list, groups: dict) -> Win:
        """One window of a layout, its group laid out as saved."""
        host = tabs[0]
        if row.get("default") and len(tabs) == 1 and host in self.floats and not mem:
            return Win(tabs, free=list(self.floats[host]), default=True)
        f = row.get("free")
        free = self.fit([round(v * d) for v, d in zip(f, (self.W, self.H, self.W, self.H))]) if f else None
        if free is None and row.get("default"):
            free = self.fit(list(self.floats.get(host) or (0, 0, self.W, self.H)))
        w = Win(tabs, row.get("dock"), free, row.get("on") if row.get("on") in tabs else host, members=mem)
        w.max, w.min = bool(row.get("max")), bool(row.get("min"))
        left = list(mem)
        for t in tabs:                                             # (a stack: each tab's own parts)
            mine = [m for m in left if len(tabs) == 1 or self._part_of(m) == t]
            if not mine:
                continue
            left = [m for m in left if m not in mine]
            g = panes.Grid({**{m: self._min(m) for m in mine}, t: self._min(t)}, {"g": (0, panes.TILE)}, shared=True)
            saved = next((js for h, js in groups.items() if h == t or t in (js.get("panes") or ())), None)
            g.from_json(saved)
            self.groups[t] = g
        w.members = [m for m in w.members if m not in left]        # (one no tab can take floats at its own place)
        return w

    def _layout_back(self, wid, place: dict) -> None:
        """A window a layout does not place, docked again beside the neighbor it had with the share it had, the
        others' sizes as the layout has them; its host not there: it floats where it was."""
        host = self.host_of(place["host"]) or place["host"]
        hw, w = self.win_of(host), self.win_of(wid)
        if hw is None or w is None or hw is w or len(hw.panes) > 1 or w.panes != [wid]:
            return
        g = copy.deepcopy(self.groups[host]) if host in self.groups else self._alone(host)
        was, area = {frozenset(k.names()): k.w for k in panes.walk(g.own())}, g.area
        g.layout((0, 0, 10 ** 4, 10 ** 4))                         # (room for all: the layout has each give way)
        folded, big = set(g.collapsed), g.max
        if not any(g.insert(panes.Node(wid), {wid: self._min(wid)}, t, place["side"]) for t in (place["target"], None)):
            return
        g.area, g.collapsed, g.max = area, folded, big
        for k in panes.walk(g.own()):
            names = set(k.names())
            if names != {wid} and (v := was.get(frozenset(names - {wid}))) is not None:
                k.w = v
            leaf = next((c for c in k.kids if c.name == wid), None)
            if leaf is not None:
                for c in k.kids:
                    c.w = was.get(frozenset(c.names()), c.w)
                leaf.w = sum(c.w for c in k.kids if c is not leaf) * place["share"] / (1 - place["share"])
        self.wins = [v for v in self.wins if v is not w]
        self._lone.pop(wid, None)
        if hw not in self.wins:
            self.wins.insert(0, hw)
            self._lone.pop(host, None)
        hw.default = False
        hw.members.append(wid)
        self.groups[host] = g
        self._touch()


def _side_of(root: panes.Node, name: str) -> tuple:
    """(target, side): where a pane is in a grid's tree, for Desk.dock: beside its neighbor in its split (the first
    pane of it), or on that side of the whole grid when its split is the root. (None, None): not in it."""
    for node in panes.walk(root):
        names = [k.name for k in node.kids]
        if name in names:
            i = names.index(name)
            j = i + 1 if i + 1 < len(node.kids) else i - 1
            if j < 0:
                return None, None
            sides = ("left", "right") if node.axis == "row" else ("top", "bottom")
            side = sides[0] if i < j else sides[1]
            return (None if node is root else node.kids[j].names()[0]), side
    return None, None
