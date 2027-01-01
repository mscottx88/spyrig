"""The window rules of spyrig: which panes sit where, and what a drag, a key or a resize does to them. Pure: no
terminal, no file, no clock, no drawing. One Desk per session; the dashboard draws what arrange() returns and hands it the
mouse and the keys, in cells counted from the top left of the desk's own area (its workspace, not the terminal).

A pane is an id (a process box, a screen's name) that comes and goes. A window holds one or more panes
(tabs) and is in one of these states:
- auto: nobody moved it (or it was reset): the view's own layout places it, beside whatever is docked. A lone auto pane
  is not stored at all; a stack of tabs can be auto too (its first pane stands for it in the layout).
- dock: a part of the area, in fractions, so it follows a resize; it keeps its space, and auto panes flow beside it.
- float: a rectangle in cells, over everything behind it; kept on the area, its stored size untouched by a resize.
- max (over any of these, which it goes back to) and min (not drawn, listed in `minimized`).
A closed pane is treated as not there until reopen(), activate(), reset or undo. Panes that are not there keep their
stored place for when they come back.
A dialog (`dialogs`: a pane the caller opens over the others) opens floating, centered, in front; once docked (into a
window or at an edge), tiled or stacked it is a window like any other (superseding "never docked, tabbed or saved"). A
floating one (floating_dialog: alone in its window, floating, or maximized from a float) dragged about by the mouse is not
undone, so a dialog moved over the windows never fills the undo list; a move by the keys (W, then an arrow) is one undo
step, for every window alike (move). It opens in front, and a window raised after it covers it, as any
window covers another (window contract D2). Closing a floating dialog forgets its place; a placed
one keeps it, as any pane does, and opens there again (window contract G4). to_json() never holds a dialog: the caller
saves the docked ones itself.
Windows dock into one another (windows docked together form one window with one border and
one title line): a group is the window of its host (the first one) holding other windows, its members, laid out by a
shared-mode panes.Grid (`groups`). A member is not a tab: it is never in a window's `panes`, so stacks, tabs and the tab
pull-out never see it; a stack does not dock and a group is never stacked, nor stacked onto, since its members
would have no window while another tab is in front, but for a window whose members are all parts of its own (`home`:
info with its details), which is one window to the user: it stacks as a tab and takes tabs, its parts going with it
(docked while its tab is in front, hidden while another is: stackable, group_host). A pane in `hosts` (the session's window)
hosts any group that holds it, so the group keeps its title and its place. Windows placed edge to edge (docked, tiled,
or flowing beside a dock) share the line between them (seams()); a float never does.
Here: the Desk's core (arranging, finding, changing, the keys, saving). Its pieces: windows_base (the sizes, buttons(),
seams(), Win), windows_drag (the mouse, the layouts bar, the fill offer), windows_groups (the groups),
windows_stands (members in the place of another).
"""
from __future__ import annotations

import copy

from spyrig import panes
# the pieces (redesign phase 2.0):
# every name stays readable as windows.X
from spyrig.windows_base import (   # noqa: F401
    MIN_W, MIN_H, EPS, UNDO, KEEP, BAR_W, BAR_H, BUTTON_W, SLIP, LEFT, RIGHT, TOP, BOTTOM, TL, TR, BL, BR, DOCKS, LAYOUTS, STEPS,
    COMMANDS, FIXED, OPPOSITE, over, buttons, seams, largest_free, Win, _test, _numbers, _dock, _rect, read_dock)
from spyrig.windows_drag import DeskDragMixin
from spyrig.windows_groups import DeskGroupsMixin
from spyrig.windows_stands import DeskStandsMixin


class Desk(DeskDragMixin, DeskGroupsMixin, DeskStandsMixin):
    """The windows of one view. After arrange(): `view` (what is drawn, back to front), `minimized`, `closed` (panes),
    `active` (a pane), `drag`, `hover` (a zone name, a ("lay", layout, zone) of the layouts bar, the Win it would stack
    onto, or None), `fly` (the layouts bar is open: {"win", "pick"}) and `assist` (the fill offer: {"slots", "wins"}).
    `fixed`: more ids always saved. `transient`: panes whose X the caller handles (a screen it opens by a key, a window
    it opens and closes itself), a set or a predicate: close() names them but does not remember them as closed.
    `dialogs`: transient panes that are dialogs (above). `on_change()`: called after each change remembered for undo.
    `keep`: panes never closed (the session's window): no X unless they show a member (closable), close() refuses
    them. `hosts`: panes that host any group they are in (the session's window). `groups` {host: panes.Grid of its
    members, the host's included} and, after arrange(), `member_rects` {member: rect} (the hosts' too)."""

    def __init__(self, fixed=(), transient=(), dialogs=(), on_change=None, keep=(), hosts=(), closes=None, home=None,
                 over=None):
        self.dialogs = frozenset(dialogs)
        self.closes = closes   # (pane) -> whether a `keep` window has an X all the same (its caller says what it closes)
        self.home = home       # (pane) -> the dialog a member is a part of (it opens docked into it), else None
        self.over = over       # (pane) -> the pane whose window it stays over (raised, that one takes it along), else None
        self.needs = None      # (pane, its rect, its group's) -> the least size it asks for there, None: its own (mins)
        self.shares = None     # (pane, host) -> the share of the host's room it docks with at its left, None: any's
        self.fixed = FIXED | frozenset(fixed)
        self.transient = transient if callable(transient) else frozenset(transient)
        self._transient, self._kept, self._hosts = _test(transient), _test(keep), _test(hosts)
        self.on_change = on_change
        self.groups: dict[str, panes.Grid] = {}
        self.member_rects: dict[str, tuple] = {}
        self.mins: dict[str, tuple] = {}   # a member's least size in a group when not MIN_W x MIN_H (arrange's `mins`)
        self.slim: dict[str, int] = {}     # a host's least width of all, when `mins` asks for its layout as it is now
        self.tabs_drawn = True             # False: the caller draws a stack's names, and says which one a press is on (press)
        self._gdrag: tuple | None = None   # a line between members held: (host, the snapshot before)
        self.wins: list[Win] = []          # the stored windows, back to front
        self.all: list[str] = []           # the panes there are, closed ones too
        self.panes: list[str] = []         # those not closed
        self.closed: dict[str, None] = {}  # closed panes, the latest last (some may not be there now)
        self.floats: dict[str, tuple] = {}
        self.W, self.H = 80, 24
        self.view: list[Win] = []
        self.minimized: list[Win] = []
        self.undo: list[tuple] = []
        self.active: str | None = None
        self.last_closed: str | None = None
        self.drag: dict | None = None
        self.hover = self.fly = self.assist = None
        self.seen: dict[str, None] = {}    # placed panes, least recently there first
        self.dirty = False                 # something to save changed; the caller clears it
        self._lone: dict[str, Win] = {}    # the windows of auto panes, kept between frames
        self._base = (0, 0, 80, 24)        # the part of the area docks divide
        self._free: list = [0, 0, 80, 24]  # where auto panes flow
        self._free_key = self._strip = None
        self._labels = None

    # ---------- arranging ----------
    def arrange(self, panes, W: int, H: int, auto, floats=None, label=None, mins=None) -> list[Win]:
        """The windows to draw, back to front, in an area of W x H cells. `panes`: the ids there are, in order, docked
        members too. auto(ids, (x, y, w, h)) -> {id: (x, y, w, h)} lays out the windows nobody moved in that rectangle
        (an id it leaves out, on another page, is not drawn). floats: {id: (x, y, w, h)}, the floating place of a pane
        with none of its own. label(id) -> the cells a tab's label takes (default: the id and a space each side).
        mins: {id: (w, h)}, the least room of a window that needs more than MIN_W x MIN_H when docked into a group
        (the session's window: what its boxes' grid needs)."""
        if mins is not None:
            self.mins = dict(mins)
        panes = list(dict.fromkeys(panes))
        if panes != self.all:
            self.all = panes
            for p in panes:
                if p in self.seen:
                    self.seen[p] = self.seen.pop(p)
        self.floats, self._labels = dict(floats or {}), label
        W, H = max(1, W), max(1, H)
        if (W, H) != (self.W, self.H):
            self.W, self.H = W, H
            self.cancel()
        self._lay()
        flowing = self._order([w for w in self._shown() if w.flows and not w.max])
        rects = auto([w.tabs[0] for w in flowing], tuple(self._free)) if flowing else {}
        back = []
        for w in flowing:
            if (r := rects.get(w.tabs[0])) is not None:
                w.rect, w.base = list(r), list(r)
                back.append(w)
        rest = [w for w in self._shown() if not w.flows or w.max]
        self.view = [w for w in rest if w.back and w.max] + back + [w for w in rest if not (w.back and w.max)]
        self._seam()
        return self.view

    def _shown(self) -> list[Win]:
        """The windows with a pane there now that are not minimized: auto ones nobody stored, then the stored."""
        held, known = self._held(), self._lone
        # (a Win made only for a pane that has none: this runs three times a frame)
        lone = [known[p] if p in known else known.setdefault(p, Win([p])) for p in self.panes if p not in held]
        shown = lone + [w for w in self.wins if w.tabs and not w.min]
        if any(w.back and w.max for w in shown):   # (a stable sort: the rest as they were)
            shown.sort(key=lambda w: not (w.back and w.max))
        return shown

    def _held(self) -> set:
        """The panes the stored windows hold: their tabs and their members."""
        return {p for w in self.wins for p in (*w.panes, *w.members)}

    def _lay(self) -> None:
        """The panes there now, every window's present tabs and members, the rects of those that do not flow, and where
        the auto panes may flow."""
        self.panes = [p for p in self.all if p not in self.closed]
        here = set(self.panes)
        self._lone = {p: w for p, w in self._lone.items() if p in here}
        self._regroup(here)
        # a floating dialog not there now is closed: its place goes; a placed one keeps it, as any pane does (G4)
        self.wins = [w for w in self.wins if not (w.panes[0] not in here and self.floating_dialog(w))
                     and (not w.default or w.panes[0] in self.floats) and (w.panes[0] in here or not w.default)]
        held = self._held()
        self.wins += [Win([p], free=list(self.floats[p]), default=True) for p in self.panes if p in self.floats and p not in held]
        for w in self.wins:
            w.tabs = [p for p in w.panes if p in here]
            if w.tabs and w.on not in w.tabs:
                w.on = w.tabs[0]
            # (a stack's members are its tabs' own parts: those of the tab in front are docked, the others hidden)
            w.docked = [p for p in w.members if p in here and (len(w.panes) < 2 or self._part_of(p) == w.on)]
            if w.default:
                w.free = list(self.floats[w.panes[0]])
        shown = self._shown()
        self.minimized = [w for w in self.wins if w.tabs and w.min]
        docks = [w for w in shown if w.dock]
        flows = any(w.flows and not w.max for w in shown)
        key = (self.W, self.H, flows, tuple(w.dock for w in docks))
        if key != self._free_key:
            self._free_key = key
            self._share_out([w.dock for w in docks], flows)
        for w in shown:
            if w.max:
                w.rect = [0, 0, self.W, self.H]
            elif w.dock:
                w.rect = self.fit(self.place(w.dock))
            elif w.free:
                w.rect = self.fit(w.free)
            if not w.flows or w.max:
                w.base = list(w.rect)
        if self.active not in here or any(self.active in w.tabs or self.active in w.docked for w in self.minimized):
            self.active = None
        if self.assist:                                            # (a window offered that was since docked into
            live = {id(w) for w in (*self.wins, *self._lone.values())}   # another, or taken back, is not one now)
            self.assist["wins"] = [w for w in self.assist["wins"] if here.intersection(w.tabs) and id(w) in live]
            by = self.assist.get("by")                             # (the window snapped closed: nothing to fill beside)
            if not self.assist["wins"] or (by is not None and not here.intersection(by.panes)):
                self.assist = None
        if self.fly and not any(w is self.fly["win"] for w in shown):
            self.fly = None

    def _share_out(self, docks: list, flows: bool) -> None:
        """The part of the area these docks divide (_base) and what they leave the view's own layout (_free)."""
        self._strip, self._base, free = None, (0, 0, self.W, self.H), None
        if docks and flows:
            free = largest_free(self.W, self.H, [self.place(dock) for dock in docks])
            if free is None:               # no room beside the docks: they make some, so a new pane is never hidden
                sw, sh = self.W // 4, self.H // 4
                if sw >= MIN_W:
                    self._strip, free = (0, 0, self.W - sw, self.H), [self.W - sw, 0, sw, self.H]
                elif sh >= MIN_H:
                    self._strip, free = (0, 0, self.W, self.H - sh), [0, self.H - sh, self.W, sh]
        self._free = free or [0, 0, self.W, self.H]
        self._base = self._strip or self._base

    def place_with(self, w: "Win", dock) -> list:
        """Where `w` would be docked at `dock`: beside the windows docked now, which may all have to make room for the
        view's own layout (_share_out)."""
        was = self._strip, self._base, self._free
        rest = [v for v in self._shown() if v is not w]
        self._share_out([*(v.dock for v in rest if v.dock), dock], any(v.flows and not v.max for v in rest))
        got = self.place(dock)
        self._strip, self._base, self._free = was
        return got

    def room_key(self) -> tuple:
        """What the room of the view's own layout depends on: another one now, and arrange is due."""
        return self._free_key

    def _touch(self) -> None:
        """After a change: rects and the drawing order, without the view's layout (the next arrange has it)."""
        self._lay()
        shown, known = self._shown(), {id(w) for w in self.view}
        under = [w for w in shown if w.back and w.max]
        self.view = under + [w for w in shown if w.flows and not w.max and (id(w) in known or w in self.wins)] + \
                    [w for w in shown if (not w.flows or w.max) and w not in under]
        self._seam()

    def _seam(self) -> None:
        """The drawn rects: placed windows that touch share their line (seams), the auto ones apart from each other
        (the view's own layout placed them); floats and maximized windows keep theirs. Then each group's members are
        laid out in their host's drawn rect."""
        for w in self.view:
            w.rect = list(w.base)
        lined = [w for w in self.view if not w.max and (w.dock or w.flows)]
        if len(lined) > 1:   # (one alone shares no line: every frame draws that case)
            got = seams({id(w): tuple(w.base) for w in lined}, {id(w) for w in lined if w.flows})
            for w in lined:
                w.rect = list(got[id(w)])
        self.member_rects = {}
        for w in self.view:
            if w.docked:
                g = self.groups[self.group_host(w)]
                for n in g.panes:
                    g.panes[n] = panes.least(self.mins.get(n, (MIN_W, MIN_H)))
                if g.stands:
                    self.stands_fit(g, tuple(w.rect), {*w.docked, self.group_host(w)})
                self.member_rects.update(g.layout(tuple(w.rect)).panes)

    def place(self, dock) -> list:
        """A dock's rect in cells."""
        x, y, w, h = self._base
        x0, y0, x1, y1 = round(w * dock[0]), round(h * dock[1]), round(w * dock[2]), round(h * dock[3])
        return [x + x0, y + y0, x1 - x0, y1 - y0]

    def fit(self, rect) -> list:
        """A rect kept on the area and to the least size."""
        x, y, w, h = rect
        w, h = min(self.W, max(MIN_W, w)), min(self.H, max(MIN_H, h))
        return [max(0, min(self.W - w, x)), max(0, min(self.H - h, y)), w, h]

    # ---------- finding ----------
    def dialog(self, w: Win) -> bool:
        return bool(w.panes) and w.panes[0] in self.dialogs

    def floating_dialog(self, w: Win) -> bool:
        """A dialog alone in its window, floating (or maximized from a float): the only kind whose mouse moves are not
        undone (its moves by the keys are: move) and that forgets its place when it closes. Docked, tiled, stacked or hosting a group, it is placed (a member closed,
        kept in the group to open there again, hosts nothing meanwhile); a part of its own docked into it (`home`) does
        not count."""
        return len(w.panes) == 1 and w.panes[0] in self.dialogs and w.dock is None \
            and not [m for m in w.members if m in self.panes and (self.home is None or self.home(m) != w.panes[0])]

    def is_transient(self, pane) -> bool:
        return pane in self.dialogs or self._transient(pane)

    def kept(self, pane) -> bool:
        """Never closed: it has an X only while it shows a member (closable), which closes that member."""
        return pane is not None and self._kept(pane)

    def closable(self, w: Win) -> bool:
        """Whether a window has an X: not a `keep` one (the session's), unless it shows a member there: the group's X
        closes the member with the keys, never the session's window (window contract D6). Alone, or with its members
        given way in a small terminal, it has none (D1); but while `closes` says it has one (what it closes is its
        caller's: the session's one box on its title line)."""
        return not self.kept(w.on) or any(m in self.member_rects for m in w.docked) or \
            (self.closes is not None and bool(self.closes(w.on)))

    def is_host(self, pane) -> bool:
        """Hosts any group that holds it."""
        return pane is not None and self._hosts(pane)

    def forget(self, pane) -> None:
        """A pane closed for good (a dialog, a window the caller closes): what was known of its place goes too. It leaves
        its group (a host hands the group on) and its stack (the shown tab moves to a neighbor; an empty window goes),
        is no longer closed or placed, and leaves every undo step, so an undo never brings back an empty window."""
        self._drop(pane)
        self._settle()
        self._lone.pop(pane, None)
        self.seen.pop(pane, None)
        if self.active == pane:
            self.active = None
        live = self.wins, self.closed, self.groups
        for i, snap in enumerate(self.undo):
            self.wins, self.closed, self.groups = snap[:3]
            self._drop(pane)
            self.undo[i] = (self.wins, self.closed, self.groups, *snap[3:])
        self.wins, self.closed, self.groups = live

    def _drop(self, pane) -> None:
        """A pane out of the stored windows, its group and the closed ones (of the live state, or of an undo step put in
        its place)."""
        self._ungroup(pane)
        self.wins = [w for w in self.wins if w.panes != [pane]]   # a window that goes keeps its panes: a stale view
        for w in [w for w in self.wins if pane in w.panes]:       # still holding it must not find it empty
            i = w.panes.index(pane)
            w.panes.remove(pane)
            w.tabs = [p for p in w.tabs if p != pane]
            if w.on == pane and w.panes:
                w.on = w.panes[min(i, len(w.panes) - 1)]
        self.wins = [w for w in self.wins if w.panes]
        self.closed.pop(pane, None)

    def win_of(self, pane) -> Win | None:
        """The window that holds a pane there now (shown or minimized); a docked member's is its group's (its host's)."""
        w = next((w for w in self.wins if pane in w.tabs or pane in w.docked), None)
        return w or (self._lone.get(pane) if pane in self.panes else None)

    def _part_of(self, pane) -> str | None:
        """The window a member is a part of (`home`), None: none."""
        return self.home(pane) if self.home is not None else None

    def stackable(self, w: Win) -> bool:
        """Whether a window stacks (as a tab, or taking tabs): one in no group, or one whose members are all parts of
        its own tabs (`home`: they go with it)."""
        return not w.members or all(self._part_of(m) in w.panes for m in w.members)

    def group_host(self, w: Win) -> str:
        """The host whose group a window draws: its first pane; in a stack, the tab in front (whose parts are docked)."""
        return w.on if len(w.panes) > 1 else w.panes[0]

    def _win(self, pane) -> Win | None:
        """The stored window holding a pane as a tab, there or not."""
        return next((w for w in self.wins if pane in w.panes), None)

    def host_of(self, pane) -> str | None:
        """The host of the group a pane is in (as its host or a member), None: in none."""
        return next((h for h, g in self.groups.items() if pane in g.panes), None)

    def top(self) -> Win | None:
        return self.view[-1] if self.view else None

    def active_win(self) -> Win | None:
        """The active window: that of the last activate(), move or command, else the top one."""
        w = self.win_of(self.active) if self.active is not None else None
        return w if w in self.view else self.top()

    def _target(self, pane) -> Win | None:
        w = self.win_of(pane) if pane is not None else None
        return w if w in self.view else self.active_win()

    def windows(self) -> list[dict]:
        """Every window in the panes' order (a status bar, a Window menu): {"panes", "on", "state", "active", "members"};
        state as Win.state, "closed" for each closed pane that is there; members: those docked into it there now (a
        group is one window)."""
        out, done, act = [], set(), self.active_win()
        for p in self.all:
            if p in self.closed:
                out.append({"panes": [p], "on": p, "state": "closed", "active": False, "members": []})
            elif (w := self.win_of(p)) is not None and id(w) not in done:
                done.add(id(w))
                out.append({"panes": list(w.tabs), "on": w.on, "state": w.state, "active": w is act, "members": list(w.docked)})
        return out

    def tab_spans(self, w: Win) -> list[tuple[int, int, str]]:
        """Where a window's tab labels are on its top border: (first cell, end, pane); cut to equal shares when they
        do not all fit left of the buttons."""
        tabs = w.tabs if self.tabs_drawn or len(w.tabs) < 2 else [w.on]
        want = [(self._labels(p) if self._labels else len(p) + 2) for p in tabs]
        ends = [a for a, _ in buttons(w.rect[0], w.rect[2], close=self.closable(w)).values()]
        room = max(0, min(ends, default=w.rect[0] + w.rect[2] - 1) - 1 - (w.rect[0] + 2))
        if want and sum(want) + len(want) - 1 > room:
            share = max(1, (room - len(want) + 1) // len(want))
            want = [min(n, share) for n in want]
        out, at = [], w.rect[0] + 2
        for n, p in zip(want, tabs):
            out.append((at, at + n, p))
            at += n + 1
        return out

    def tab_at(self, w: Win, x: int) -> str | None:
        return next((p for a, b, p in self.tab_spans(w) if a <= x < b), None)

    def grip(self, w: Win, x: int, y: int) -> str:
        """What of a window the cell is: move, tab (a label of a stack), min, max, close, an edge or corner (L R B TL TR
        BL BR), "in" (its content) or "" (not on it)."""
        l, t, ww, hh = w.rect
        if not (l <= x < l + ww and t <= y < t + hh):
            return ""
        side = "L" if x == l else "R" if x == l + ww - 1 else ""
        if y == t:
            for name, (a, b) in buttons(l, ww, close=self.closable(w)).items():
                if a <= x < b:
                    return name
            if side:
                return "T" + side
            return "tab" if len(w.tabs) > 1 and self.tab_at(w, x) is not None else "move"
        return ("B" if y == t + hh - 1 else "") + side or "in"

    def drawn(self) -> list[Win]:
        """The windows in the order they are drawn, back to front: `view`'s, but a placed window over the one placed above
        it, whichever is in front, so the line they share shows the lower one's title and buttons. It is moved past the
        windows between them that it does not touch (else the upper one is); neither can be: as in `view`."""
        lined = [w for w in self.view if not w.max and (w.dock or w.flows)]
        if len(lined) < 2:
            return self.view
        out, mine = list(self.view), {id(w) for w in lined}
        under = [(a, b) for a in lined for b in lined if a.base[1] + a.base[3] == b.base[1] and a.rect[3] > a.base[3]
                 and a.base[0] < b.base[0] + b.base[2] and b.base[0] < a.base[0] + a.base[2]]

        def clear(w, between):
            x, y, ww, hh = w.rect
            return not any(id(v) not in mine and v.rect[0] < x + ww and x < v.rect[0] + v.rect[2]
                           and v.rect[1] < y + hh and y < v.rect[1] + v.rect[3] for v in between)
        for _ in lined:                      # (a column of them: each pass settles one more)
            was = list(out)
            for a, b in under:
                i, j = out.index(b), out.index(a)
                if i > j:
                    continue
                if clear(b, out[i + 1:j]):
                    out.insert(j, out.pop(i))
                elif clear(a, out[i + 1:j]):
                    out.insert(i, out.pop(j))
            if out == was:
                break
        return out

    def hit(self, x: int, y: int) -> tuple[Win, str] | None:
        """The window drawn at a cell and its grip there."""
        for w in reversed(self.drawn()):
            if g := self.grip(w, x, y):
                return w, g
        return None

    def dashed(self) -> list[Win]:
        """The windows being moved or resized right now."""
        d = self.drag
        if not d or not d["moved"]:
            return []
        return [d["win"]] + [w for w, was in d.get("docks", ()) if w is not d["win"] and w.dock != was]

    # ---------- changing ----------
    def remember(self, before: tuple | None = None, of: Win | None = None) -> None:
        """A change (of window `of`, when it is one's): to undo, and to save. A floating dialog moved about by the mouse
        is neither; one that was placed before the change (`before`) and floats now is both, since the windows beside it
        move. A move by the keys passes no `of`: every window's is undone (move)."""
        if of is not None and self.floating_dialog(of) and not self._placed_in(of.panes[0], before) and not any(
                m in v.panes and not self.floating_dialog(v) for v in (before or [()])[0] for m in of.members):
            return                                                 # (nor one of its parts, in it now, placed elsewhere)
        before = before if before is not None else self._snapshot()
        if of is not None and len(before) == 3:                    # (a floating dialog it docked or stacked: back there)
            before = (*before, {v.panes[0] for v in before[0] if v.panes[0] in (*of.panes, *of.members) and self.floating_dialog(v)})
        self.undo = self.undo[-(UNDO - 1):] + [before]
        self.dirty = True
        if self.on_change is not None:
            self.on_change()

    def _placed_in(self, pane, snap: tuple | None) -> bool:
        """Whether a snapshot had the pane placed: in a window that is no floating dialog, or docked into a group."""
        return snap is not None and any((pane in v.panes and not self.floating_dialog(v)) or pane in v.members
                                        for v in snap[0])

    def _snapshot(self) -> tuple:
        """The stored windows, the closed panes and the groups (with their members' layout)."""
        return [w.copy() for w in self.wins], dict(self.closed), copy.deepcopy(self.groups)

    def _restore(self, snap: tuple) -> None:
        self.wins, self.closed, self.groups, self._lone = snap[0], snap[1], snap[2], {}

    def _keep(self, w: Win) -> Win:
        """Store a window (an auto one nobody moved until now), its panes the most recently placed."""
        if w not in self.wins:
            self.wins.append(w)
            self._lone.pop(w.panes[0], None)
        w.default = False
        for p in w.panes:
            self.seen.pop(p, None)
            self.seen[p] = None
        return w

    def _settle(self) -> None:
        """Drop the stored windows that are plain auto panes again (a group's host stays: it holds the members)."""
        for w in [w for w in self.wins if len(w.panes) == 1 and w.flows and not w.max and not w.min and not w.members]:
            self.wins.remove(w)
            self._lone[w.panes[0]] = w

    def release(self, pane) -> bool:
        """A window the caller wants back in the view's own layout (the lone session window, which fills the area): the
        pane leaves its stored window, which goes when empty; a group's host takes its whole window back to auto. Not a
        dialog's, nor a minimized window's. Not remembered: it undoes nothing the user did. Whether anything changed."""
        w = self._win(pane)
        if w is None or w.min or pane in self.dialogs:
            return False
        if w.members:
            if w.flows and not w.max:
                return False
            w.dock = w.free = None
            w.max = w.default = False
        else:
            i = w.panes.index(pane)
            w.panes.remove(pane)
            if w.on == pane and w.panes:
                w.on = w.panes[min(i, len(w.panes) - 1)]
            if not w.panes:
                self.wins.remove(w)
            self._settle()                                         # what is left of an auto stack: the caller's again
        self._touch()                                              # (a dialog floats at its own place, not unseen)
        return True

    def maxed(self, w: "Win") -> bool:
        """Whether a window shows as maximized: maximized, or laid out filling the area (the session's, alone), so its
        maximize button is a restore button."""
        return w.max or (w.flows and w.base[2] >= self.W and w.base[3] >= self.H)

    def raise_(self, what) -> None:
        """Bring a window (a Win or a pane id) to the front and make it the active one (a docked member: that member);
        an auto one stays behind the others, which its place keeps clear of, but for the maximized ones, which would cover
        it: they go behind it (Win.back) until they are raised. A floating dialog goes behind it too: the
        window raised covers it, as any window covers another (window contract D2); but the windows that stay over it
        (`over`) come along, unless maximized: they would hide it."""
        w = what if isinstance(what, Win) else self.win_of(what)
        if w is None:
            return
        w.back = False
        if w.flows and not w.max:
            for v in self.wins:
                v.back = v.back or v.max
        if w in self.wins:
            was = self.wins
            on = [v for v in was if v is not w and not v.max and self.over(v.on) in (*w.panes, *w.docked)] if self.over else []
            self.wins = [v for v in was if v is not w and v not in on] + [w, *on]
            self.dirty = self.dirty or (self.wins != was and not self.floating_dialog(w))
        self.active = what if isinstance(what, str) and what in w.docked else w.on
        self.tab_front(self.active)
        self._touch()

    def surface(self, pane) -> None:
        """A pane's window in view, not minimized and in front, the active one left as it is (the caller's: a wait's
        window opens by itself, and takes no keys). A docked member hidden in its group shows there too."""
        w, active = self.win_of(pane), self.active
        if w is None:
            return
        if w.min:
            w.min, self.dirty = False, True
        if pane in w.tabs and active != w.on:      # (a tab in front with the keys keeps its place)
            w.on = pane
        if (g := self.groups.get(self.host_of(pane))) is not None:
            g.expand(pane)
            g.max = g.max if g.max == pane else None
            self.tab_front(pane)
        self.raise_(w)
        self.active = active

    def activate(self, pane) -> bool:
        """Show a pane: reopened, restored, its window's shown tab, in front and active (a docked member: its group in
        front, the member active). False: no such pane."""
        if pane not in self.all:
            return False
        w = self.win_of(pane)
        if pane in self.closed or (w is not None and w.min):
            self.remember()
            self.closed.pop(pane, None)
            self._lay()
            w = self.win_of(pane)
            if w is not None:
                w.min = False
                self._settle()
                self._touch()
                w = self.win_of(pane)
        if w is None:
            return False
        if pane in w.tabs and w.on != pane:
            w.on, self.dirty = pane, True
        self.raise_(pane if pane in w.docked else w)
        return True

    reopen = activate

    def close(self, pane=None) -> str | None:
        """Close the shown tab of a window (of `pane`, else the active one), or a docked member (`pane`, else the active
        one when it is a member): the pane closed. Its place is kept; a member leaves its group first (a host hands it
        on). A `transient` pane is only named: the caller takes it out of the panes (and forgets it). A `keep` pane is
        never closed: None."""
        w = self.win_of(pane) if pane is not None else None
        w = w if w is not None else self.active_win()
        if w is None:
            return None
        if pane is not None and (pane in w.tabs or pane in w.docked):
            p = pane
        else:
            p = self.active if pane is None and self.active in w.docked else w.on
        if self.kept(p):
            return None
        self.cancel()
        self.last_closed = p
        if self.is_transient(p):
            return p
        self.remember()
        if self.host_of(p) is not None:
            self._ungroup(p)
            self._settle()
            self.closed[p] = None
            self.seen.pop(p, None)
            self.seen[p] = None
            self.active = None
            self._touch()
            return p
        i = w.tabs.index(p)
        rest = [t for t in w.tabs if t != p]
        if rest and w.on == p:
            w.on = rest[min(i, len(rest) - 1)]
        self.closed[p] = None
        self.seen.pop(p, None)
        self.seen[p] = None
        self.active = w.on if rest else None
        self._touch()
        return p

    def snap(self, w: Win, dock) -> None:
        self._keep(w)
        w.dock, w.max, w.min = tuple(dock), False, False

    def seated(self, w: Win) -> list[Win]:
        """The other docked windows on screen, the top one first."""
        return [v for v in reversed(self.view) if v is not w and v.dock and not v.max]

    def zone(self, x: int, y: int) -> str | None:
        side = "L" if x <= 0 else "R" if x >= self.W - 1 else ""
        if side:
            return ("T" if y < self.H // 4 else "B" if y >= self.H - self.H // 4 else "") + side
        return "max" if y <= 0 else None

    def edge(self, name: str, w: Win) -> list:
        """The docks an edge or corner means, the window's own first: beside what is already docked."""
        left, xs, ys = "L" in name, .5, .5
        for v in reversed(self.seated(w)):                         # the top one is last, so it decides
            x0, y0, x1, y1 = v.dock
            if left and x1 == 1 and x0 > 0:
                xs = x0
            if not left and x0 == 0 and x1 < 1:
                xs = x1
        for v in reversed(self.seated(w)):
            x0, y0, x1, y1 = v.dock
            if x0 == 0 if left else x1 == 1:
                if name[0] == "T" and y1 == 1 and y0 > 0:
                    ys = y0
                if name[0] == "B" and y0 == 0 and y1 < 1:
                    ys = y1
        sides = [(0, xs), (xs, 1)] if left else [(xs, 1), (0, xs)]
        if name in ("L", "R"):
            return [(a, 0, b, 1) for a, b in sides]
        rows = [(0, ys), (ys, 1)] if name[0] == "T" else [(ys, 1), (0, ys)]
        return [(a, c, b, d) for a, b in sides for c, d in rows]

    def leave_group(self, wid) -> None:
        """A window that is not there now out of the group that kept its place, for one that comes back elsewhere: else
        it would be there twice, docked and as a window of its own. Not remembered (the caller's step has it)."""
        if self.host_of(wid) not in (None, wid):
            self._ungroup(wid)
            self._settle()
            self._touch()

    def add(self, wid, rect) -> Win:
        """A window the caller opens now (a part torn off its window), floating at `rect`, in front and active, and there
        at once, before the next arrange; the caller names it in arrange's panes from then on."""
        if wid not in self.all:
            self.all.append(wid)
        self.closed.pop(wid, None)
        self.leave_group(wid)
        w = self._win(wid) or Win([wid])
        w.free, w.dock, w.max, w.min = self.fit(list(rect)), None, False, False
        self._keep(w)
        self._touch()
        if w not in self.view:
            self.view.append(w)
        self.raise_(w)
        return w

    # ---------- keys ----------
    def command(self, k: str, pane: str | None = None) -> str | None:
        """A window command (COMMANDS) on the window of `pane` (else the active one; a docked member's is its group's):
        what it did, None for another key. Every window takes part, dialogs too; a cascaded floating dialog stays floating, a tiled or stacked one is placed. "close" on
        a transient pane only names it (last_closed)."""
        names = dict(COMMANDS)
        if k not in names:
            return None
        shown = self.fly
        self.cancel()
        w, wins = self._target(pane), list(self.view)
        # the docked member it is for (`pane`, else the active one), which stays active: the group is what changes
        member = None if w is None else pane if pane in w.docked else self.active if pane is None and self.active in w.docked \
            else None
        if k == "a":
            if w is None or shown:
                return "layouts closed" if shown else "no window"
            return "pick a layout" if self.open_layouts(w) else "too small for the layouts"
        if k == "z":
            if not self.undo:
                return "nothing to undo"
            self._undo(self.undo.pop())
            return "undone"
        if k == "w":
            if w is None:
                return "no window"
            p = pane if pane in w.docked else self.active if pane is None and self.active in w.docked else w.on
            return "closed" if self.close(p) else "no window"
        before, said = self._snapshot(), names[k]
        if k not in ("m", "x"):                                    # (undone, the dialogs that floated are back too: _undo)
            before = (*before, {v.panes[0] for v in before[0] if self.floating_dialog(v)})
        if k == "M":
            if wins:
                for v in wins:
                    self._keep(v).min = True
                said = "minimized all"
            elif self.minimized:
                for v in self.minimized:
                    v.min = False
                said = "restored all"
            else:
                return "no window"
        elif k == "r":                                             # groups too: docked dialogs float again
            self.wins, self._lone, self.closed, self.groups = [], {}, {}, {}
        elif w is None:
            return "no window"
        elif k == "t":
            self._tile(wins, max(1, round(len(wins) ** .5 + .2)))
        elif k in ("v", "o"):
            self._tile(wins, len(wins) if k == "v" else 1)
        elif k == "c":
            self._cascade(wins, w)
        elif k == "C":                                             # every group and stack apart first, then as c
            me = member or w.on
            wins = self.take_apart(wins)
            w = self.win_of(me)
            self._cascade(wins, w)
            self.active = me
        elif k == "s":
            wins = [v for v in wins if self.stackable(v)]           # a group is never stacked, nor stacked onto
            if len(wins) < 2 or w not in wins:                     # (but for one of its own parts: stackable)
                return "nothing to stack"
            self._keep(w)
            for v in self._order(wins):
                if v is not w:
                    w.panes += v.panes
                    w.members += [m for m in v.members if m not in w.members]
            gone = {id(v) for v in wins if v is not w}
            self.wins = [v for v in self.wins if id(v) not in gone]
        elif k == "e":
            if len(w.tabs) < 2:
                return "nothing to unstack"
            x, y, ww, hh = self._loose(w)
            self._keep(w)
            for i, v in enumerate(self._tabs_out(w), 1):
                v.free = self.fit([x + 4 * i, y + 2 * i, ww, hh])
            self.raise_(w)
        elif k == "m":
            self._keep(w).min = True
        elif k == "x":
            if not w.max and self.maxed(w):
                # a window the view's layout has fill the area (the session's, alone) looks maximized already: x
                # restores it to a window of its own, floating, that moves and sizes like any other (owner
                # "if a person wants to pop out a single window so be it"); x again maximizes it
                self._keep(w)
                w.free, said = self.fit([self.W // 10, self.H // 10, self.W * 4 // 5, self.H * 4 // 5]), "restored"
            else:
                self._keep(w)
                w.max = not w.max
            self.raise_(w)
        self._settle()
        self._touch()
        if member is not None and not w.min and member in w.docked:
            self.active = member
        self.remember(before, w if k in ("m", "x") else None)
        return said

    def _cascade(self, wins, front: Win) -> None:
        """The windows `wins` floating one behind the other, each title line in view: `front` in front, the others
        behind it as they were (an auto window kept now would otherwise land in front at offset 0 and cover every
        caption); the offset wraps on a small area."""
        cw, ch = self.W * 3 // 5, self.H * 3 // 5
        wrap = max(1, min((self.W - cw) // 3, (self.H - ch) // 2) + 1)
        order = [v for v in wins if v is not front] + [front]
        for i, v in enumerate(order):
            self._keep(v)
            v.max, v.dock = False, None
            v.free = self.fit([3 * (i % wrap), 2 * (i % wrap), cw, ch])
        self.wins = [v for v in self.wins if v not in order] + order

    def _tabs_out(self, w: Win) -> list[Win]:
        """The tabs of a stack but the one shown, out as windows of their own behind it, each with its own parts; where
        they float is the caller's to say."""
        rest = [p for p in w.tabs if p != w.on]
        w.panes = [p for p in w.panes if p not in rest]
        parts = {p: [m for m in w.members if self._part_of(m) == p] for p in rest}
        w.members = [m for m in w.members if self._part_of(m) not in rest]
        out = [Win([p], free=list(w.base), members=parts[p]) for p in rest]
        at = self.wins.index(w)                                    # its own window stays in front of them
        self.wins[at:at] = out
        return out

    def _undo(self, snap: tuple) -> None:
        """Back to an undo step: the windows, the closed panes and the groups (docked and undocked dialogs too). A
        dialog floating now stays where it is, unless the step had it placed; one the step had floating, or that is
        closed since, is not brought back from it, but for the ones the step itself took from where they floated (its
        fourth item: the keys moved, sized or arranged them, or it docked or stacked them; a fifth: place_layout's). A stand-in that came since stays among the others (stand_again)."""
        wins, closed, groups = snap[:3]
        crew = self.stands
        moved = {p for p in (snap[3] if len(snap) > 3 else ()) if p in self.all}   # (open: it may be docked or stacked now)
        back = [v for v in wins if not self.floating_dialog(v) or v.panes[0] in moved]
        placed = {p for v in back for p in (*v.panes, *v.members)}
        now = [v for v in self.wins if self.floating_dialog(v) and v.panes[0] not in placed]
        homes = {v.panes[0] for v in now}                          # (a part of one of them goes with it, not alone)
        docked = lambda p: (g := groups.get(self._part_of(p))) is not None and p in g.panes
        now = [v for v in now if self._part_of(v.panes[0]) not in homes or not docked(v.panes[0])]   # (if it was in it then)
        for v in now:   # (one hosting a part of its own, `home`: its members as the step's group has them)
            g = groups.get(v.panes[0])
            if v.members:
                v.members = [m for m in v.members if g is not None and m in g.panes and m not in placed]
            if g is not None:                                      # (its own part pulled out since is back in it)
                v.members += [m for m in g.panes if m not in (*v.members, *v.panes, *placed) and self._part_of(m) == v.panes[0]]
        self._restore((back + now, closed, groups))
        self.dirty = True
        self._touch()
        self.stand_again(crew, placed)

    def _step_member(self, m: str, arrow: str) -> bool:
        """Ctrl+arrow on a docked member: ← → to that side of its group, ↑ expands a collapsed one, else maximizes it in
        the group; ↓ restores a maximized one, else collapses it. Remembered; False when nothing changed."""
        host = self.host_of(m)
        g, before = self.groups[host], self._snapshot()
        if arrow in ("left", "right"):
            did = g.dock(m, None, arrow)
        elif arrow == "up":
            did = g.expand(m) if m in g.collapsed else g.maximize(m)
        elif arrow == "down":
            did = g.restore() if g.max == m else g.collapse(m)
        else:
            return False
        if did:
            self.cancel()
            self.active = m
            self.remember(before)
            self._touch()
        return did

    def can_step(self, pane) -> bool:
        """Whether a docked window collapses and maximizes alone in its group: a member does; its host too, but for the
        session's window, and one with nothing beside it but its own parts (`home`: they are one window)."""
        host = self.host_of(pane)
        return host is not None and (pane != host or not self.is_host(host) and self._other_host(host) is not None)

    def _other_host(self, host) -> str | None:
        """Who takes a group over while its host collapses: the first member shown there that is no part of the host's."""
        g = self.groups[host]
        return next((n for n in g.tree().names() if n != host and n in g.open_panes() and n not in g.collapsed
                     and self._part_of(n) != host), None)

    def member_step(self, m, arrow: str) -> bool:
        """Ctrl+↑ ↓ on one docked window, the group's host too: one that collapses hands the group on first (the host has
        the title line)."""
        host = self.host_of(m)
        if self.drag or host is None:
            return False
        if m != host or arrow != "down" or self.groups[host].max == m:
            return self._step_member(m, arrow)
        new = self._other_host(host) if self.can_step(m) else None
        if new is None:
            return False
        self.cancel()
        before = self._snapshot()
        self._rehost(host, new, keep=True)
        if not self.groups[new].collapse(m):
            self._restore(before)
            return False
        self.active = m
        self._touch()
        self.remember(before)
        return True

    def restore_all(self) -> bool:
        """Every minimized window back; whether there was one."""
        if not self.minimized:
            return False
        self.cancel()
        before = self._snapshot()
        for w in self.minimized:
            w.min = False
        self._settle()
        self._touch()
        self.remember(before)
        return True

    def _order(self, wins) -> list[Win]:
        order = {p: i for i, p in enumerate(self.panes)}
        return sorted(wins, key=lambda w: order[w.tabs[0]])

    def _tile(self, wins, cols: int) -> None:
        wins = self._order(wins)
        rows = -(-len(wins) // cols)
        for i, w in enumerate(wins):
            r, c = divmod(i, cols)
            n = cols if r < rows - 1 else len(wins) - cols * (rows - 1)                # the last row shares the width
            at = [k / n for k in range(n + 1)]
            least = [self.least_w(v) for v in wins[r * cols:r * cols + n]]
            if any(m > self.W // n for m in least) and sum(least) <= self.W:   # a group too wide for an equal share
                sizes = panes.share(self.W, [1] * n, least)                    # (its tree would give way): what it needs
                at = [sum(sizes[:k]) / self.W for k in range(n + 1)]
            self.snap(w, (at[c], r / rows, at[c + 1], (r + 1) / rows))

    def step(self, arrow: str, pane: str | None = None) -> bool:
        """Ctrl+arrow ("left", "right", "up", "down"): snap, maximize, come off or minimize, as Win+arrow does; dialogs
        too. A docked member (`pane`, else the active one when it is a member) moves within its group instead: to that
        side of it, maximized (a collapsed one expands), restored or collapsed."""
        if self.drag:
            return False
        w = self._target(pane)
        if w is None:
            return False
        m = pane if pane in w.docked else self.active if pane is None and self.active in w.docked else None
        if m is not None:
            return self._step_member(m, arrow)
        at = "max" if w.max else next((n for n, d in DOCKS.items() if d == w.dock), None)
        to = STEPS.get((at, arrow))
        if to is None:
            return False
        self.cancel()
        before, name = self._snapshot(), w.on
        self._keep(w)
        self.active = name
        if to == "min":
            w.min = True
        elif to == "":                                             # out of maximize, else out of its dock
            w.max, w.dock = False, w.dock if w.max else None
            self._settle()
        elif to == "max":
            w.max = True
            self.raise_(w)
        else:
            parts = [DOCKS[to]] if at not in (None, "max") else self.edge(to, w)
            self.snap(w, parts[0])
            self.raise_(w)
            if at in (None, "max"):
                self._beside(w, parts[1:])
        self._touch()
        self.remember(before, w)
        return True

    def resize(self, dx: int, dy: int, pane: str | None = None) -> bool:
        """Keyboard resize: the window's right and bottom borders (of one against the area's edge there, its left or
        top), shared borders included. A window that fills a direction does not change in it."""
        w = self._target(pane)
        if w is None or self.drag or w.max:
            return False
        self.cancel()
        before, did, was = self._snapshot(), False, [(id(v), tuple(v.base)) for v in self.view]
        for delta, axis, near, far in ((dx, 0, "L", "R"), (dy, 1, "T", "B")):
            if not delta:
                continue
            g, d = far, delta
            if w.dock or w.flows:
                if w.base[axis] + w.base[axis + 2] >= (self.W, self.H)[axis]:
                    if w.base[axis] <= 0:
                        continue
                    g, d = near, -delta
            drag = {"win": w, "grip": g, "x": 0, "y": 0, "rect": list(w.base), "tab": None, "moved": False, "before": before}
            self._start(drag)
            l, t, ww, hh = drag["rect"]
            if "lines" in drag:
                self._shift(drag, d if axis == 0 else 0, d if axis else 0)
            else:
                w.free = [l, t, max(MIN_W, min(self.W - l, ww + (d if axis == 0 else 0))),
                          max(MIN_H, min(self.H - t, hh + (d if axis else 0)))]
                self._touch()
            did = True
        if did and [(id(v), tuple(v.base)) for v in self.view] == was:   # (as small, or as large, as it goes)
            self._restore(before)
            self._touch()
            return False
        if did:                                                    # (a floating dialog's too, as move)
            self.remember((*before, {w.panes[0]}) if self.floating_dialog(w) else before)
        return did

    def move(self, dx: int, dy: int, pane: str | None = None) -> bool:
        """Keyboard move (W, then an arrow): the window `dx` columns and `dy` rows over, kept on the area. A docked or
        maximized one (or one filling the area) comes off first, at its own top left, as a drag of its title takes it
        off. One undo step, a floating dialog's too (its mouse moves are not undone); False: nothing moved."""
        w = self._target(pane)
        if w is None or self.drag:
            return False
        self.cancel()
        before, was = self._snapshot(), list(w.base)
        x, y = w.base[:2]
        self._come_off(w, x + min(self.W, max(MIN_W, (w.free or self._loose(w))[2])) // 2, y)
        fx, fy, fw, fh = w.free
        w.free = self.fit([fx + dx, fy + dy, fw, fh])
        self._keep(w)
        self.raise_(w)
        self._touch()
        if list(w.base) == was:                                   # (against the area's edge already)
            self._restore(before)
            self._touch()
            return False
        self.remember((*before, {w.panes[0]}) if self.floating_dialog(w) else before)
        return True

    def next_window(self, pane: str | None = None, back: bool = False) -> str | None:
        """The pane shown in the next window (in the panes' order, wrapping), which comes to the front, active."""
        wins = self._order(self.view)
        if not wins:
            return None
        w = self.win_of(pane) if pane is not None else self.active_win()
        i = wins.index(w) if w in wins else (0 if back else -1)
        w = wins[(i + (-1 if back else 1)) % len(wins)]
        self.raise_(w)
        return w.on

    # ---------- saving (the groups' own: windows_groups.py) ----------
    def place_edge(self, pane, dock) -> bool:
        """A window put back at a frame edge (edge_docked's fractions), not remembered. False: not a valid dock, or the
        pane is not alone in a window of its own (a group's host is: the group goes there whole)."""
        dock, w = _dock(dock), self.win_of(pane)
        if dock is None or w is None or w.panes != [pane] or self.host_of(pane) not in (None, pane):
            return False
        self.snap(w, dock)
        self._touch()
        return True

    def place_free(self, pane, frac, max_: bool = False, min_: bool = False) -> bool:
        """A window put back floating where it was saved: `frac` its rect as fractions of the area (x, y, w, h), fitted
        to it; maximized or minimized as it was. Not remembered. False: not four fractions, or the pane is not alone in
        a window of its own (a group's host is: the group goes there whole)."""
        w = self.win_of(pane)
        ok = isinstance(frac, (list, tuple)) and len(frac) == 4 and all(isinstance(v, (int, float)) and 0 <= v <= 1
                                                                       for v in frac)
        if not ok or w is None or w.panes != [pane] or self.host_of(pane) not in (None, pane):
            return False
        self._keep(w)
        w.free = self.fit([round(frac[0] * self.W), round(frac[1] * self.H), round(frac[2] * self.W), round(frac[3] * self.H)])
        w.dock, w.max, w.min = None, bool(max_), bool(min_)
        self._touch()
        return True

    def to_json(self) -> dict:
        """Plain data for prefs.json: the stored windows back to front and the closed panes; of the process panes only
        the newest KEEP."""
        wins = [w for w in self.wins if not w.default]
        held = list(dict.fromkeys([p for w in wins for p in w.panes if p not in self.dialogs] + list(self.closed)))
        seen = [p for p in held if p not in self.seen] + [p for p in self.seen if p in set(held)]
        keep = [p for p in seen if p not in self.fixed][-KEEP:]
        ok, rows = self.fixed.union(keep), []
        for w in wins:
            panes = [p for p in w.panes if p in ok and p not in self.dialogs]
            if panes:
                rows.append({"panes": panes, "on": w.on if w.on in panes else panes[0], "dock": list(w.dock) if w.dock else None,
                             "free": list(w.free) if w.free else None, "max": w.max, "min": w.min})
        return {"wins": rows, "closed": [p for p in self.closed if p in ok], "seen": keep}

    @classmethod
    def from_json(cls, data, fixed=(), transient=(), dialogs=(), **kw) -> "Desk":
        """A Desk from to_json()'s data; what cannot be read is dropped, never raised. A window that holds a dialog
        (layouts saved before then could) is dropped too: what else it held is back in the view's own layout."""
        desk, used = cls(fixed, transient, dialogs, **kw), set()

        def rows(key):
            got = data.get(key) if isinstance(data, dict) else None
            return got if isinstance(got, list) else []

        def names(got):
            return [p for p in got if isinstance(p, str) and p] if isinstance(got, list) else []
        wins = []
        for row in rows("wins"):
            if not isinstance(row, dict):
                continue
            panes = [p for p in dict.fromkeys(names(row.get("panes"))) if p not in used]
            used.update(panes)
            if panes and not desk.dialogs.intersection(panes):
                on = row.get("on")
                w = Win(panes, _dock(row.get("dock")), _rect(row.get("free")), on if isinstance(on, str) and on in panes else None)
                w.max, w.min = row.get("max") is True, row.get("min") is True
                wins.append(w)
        closed = [p for p in names(rows("closed")) if not desk.is_transient(p)]
        held = list(dict.fromkeys([p for w in wins for p in w.panes] + closed))
        listed = [p for p in dict.fromkeys(names(rows("seen"))) if p in set(held)]
        seen = [p for p in held if p not in listed] + listed
        ok = desk.fixed.union([p for p in seen if p not in desk.fixed][-KEEP:])
        desk.seen = dict.fromkeys(p for p in seen if p in ok)
        desk.closed = dict.fromkeys(p for p in closed if p in ok)
        for w in wins:
            w.panes = [p for p in w.panes if p in ok]
            w.tabs = list(w.panes)
            if w.panes:
                w.on = w.on if w.on in w.panes else w.panes[0]
                desk.wins.append(w)
        desk._settle()
        desk._lone = {}
        return desk
