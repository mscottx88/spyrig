"""The Desk's stand-ins (split out of windows_groups.py): members of a group shown in the place of another member, which
is hidden while any of them is there: the process windows beside the process tree, in the place of the session's boxes.
What stands in for what is kept on the group's own grid (panes.Grid: `stands`, `tabs`, `laid`, `led`), so an undo step, a
group handed on and a reset have it with the group. Pure."""
from __future__ import annotations

import copy

from spyrig import panes
from spyrig.windows_base import MIN_W, MIN_H, Win


class DeskStandsMixin:
    """Part of windows.Desk: methods only; the state is the Desk's own (Desk.__init__) and its groups' grids'.

    The stand-ins of a member tile its room, side by side: up to three in one row while they fit, more in rows of about
    the same shape. None gets less than its least size (Desk.mins): with no room for one more tile, the last tile holds
    the rest as tabs, one of them shown (`tabs` {hidden: the one shown in its tile}). They are laid out again when one
    comes or goes and when their room changes, while nobody arranged them by hand: their part of the grid is as
    stands_tile left it (`laid`). Arranged by hand it stays so: a new one takes half of the largest tile."""

    # ---------- finding ----------
    @property
    def stands(self) -> dict:
        """{a member hidden in its group: its stand-ins, in the order they came}, those not there now too."""
        return {h: list(s) for g in self.groups.values() for h, s in g.stands.items() if s}

    def standing(self, host, tabs: bool = True) -> list:
        """`host`'s stand-ins there now, in reading order as drawn (tabs: each one hidden in a tile after the one shown
        there; without: only those shown)."""
        g = self.groups.get(self.host_of(host)) if self.groups else None
        if g is None or not g.stands.get(host):
            return []
        at = lambda s: (r[1], r[0]) if (r := self.member_rects.get(s)) is not None else (10 ** 6, 0)
        shown = sorted((s for s in g.stands[host] if s in self.panes and s not in g.tabs), key=at)
        return shown if not tabs else [n for s in shown for n in (s, *(h for h, t in g.tabs.items() if t == s))]

    def stand_in_for(self, host) -> str | None:
        """The first of `host`'s stand-ins (its place on the title line is the host's), None: none."""
        return next(iter(self.standing(host, tabs=False)), None)

    def stand_room(self, host) -> tuple | None:
        """The rect `host`'s stand-ins take together, as drawn; None: none drawn."""
        rs = [r for s in self.standing(host, tabs=False) if (r := self.member_rects.get(s)) is not None]
        if not rs:
            return None
        x, y = min(r[0] for r in rs), min(r[1] for r in rs)
        return x, y, max(r[0] + r[2] for r in rs) - x, max(r[1] + r[3] for r in rs) - y

    def tabbed(self, pane) -> list:
        """The stand-ins in the tile `pane` is shown in, hidden behind it, in the order they came."""
        g = self.groups.get(self.host_of(pane)) if self.groups else None
        return [h for h, s in g.tabs.items() if s == pane] if g is not None and g.tabs else []

    def behind(self, pane) -> bool:
        """Whether `pane` is hidden behind another stand-in in its tile."""
        g = self.groups.get(self.host_of(pane)) if self.groups else None
        return g is not None and pane in g.tabs

    def _stood(self, g, here) -> set:
        """The members of group grid `g` hidden now: each with a stand-in there, each behind another in its tile."""
        return {h for h, ss in g.stands.items() if h in g.panes and any(s in g.panes and s in here for s in ss)} | \
            {h for h, s in g.tabs.items() if s in g.panes and s in here}

    # ---------- coming and going ----------
    def stand_in(self, wid, host, squeeze: bool = False) -> bool:
        """`wid` (a window alone, or a member of another group) docks into the group `host` is in (one made with `host`
        alone) in `host`'s place, beside the stand-ins there already; `host` is hidden while one is there. Not remembered
        (as zoom). `squeeze`: not refused for room (a layout put back has it so): what has none gives way, as in any
        group. False, nothing changed: no such window, a stack, or there is no room for it."""
        base = self.host_of(host) or host
        hw, w = self.win_of(base), self.win_of(wid)
        if wid == host or hw is None or len(hw.panes) > 1 or (w is None and wid not in self.all):
            return False
        if base in self.groups and wid in self.groups[base].stands.get(host, ()):
            return True
        if w is hw or (w is not None and len(w.panes) > 1) or self.host_of(wid) == wid or (hw not in self.view and not squeeze):
            return False
        g = copy.deepcopy(self.groups[base]) if base in self.groups else self._alone(base)
        rect = tuple(hw.rect) if hw in self.view else (0, 0, self.W, self.H)
        big, g.max = g.max, None
        g.layout(rect)
        gave = set(g.layout(rect).hidden) - {host}
        here = {*self.panes, wid}
        if not self._stand_add(g, host, wid, rect, here) and not squeeze:
            return False
        g.closed = {m for m in g.panes if m not in here} | self._stood(g, here)
        if not squeeze and (hid := set(g.layout(rect).hidden)) and (wid in hid or hid - gave):
            return False
        g.max = (wid if big == host else big if big in g.panes else None) if squeeze else None
        self.fly = self.assist = None
        if self.host_of(wid) is not None:                            # a member of another group leaves it
            self._ungroup(wid)
        gone = self.win_of(wid)
        self.wins = [v for v in self.wins if v is not gone]
        self._lone.pop(wid, None)
        if hw not in self.wins:
            self.wins.append(hw)
            self._lone.pop(base, None)
        hw.default = False
        hw.members += [wid] if wid not in hw.members else []
        self.groups[base] = g
        self._touch()
        return True

    def stand_free(self, wid) -> None:
        """`wid`'s window alone, so it can stand in: a stack unstacked, or the windows docked into it left a group of
        their own. One undo step; none when it was alone, or a member."""
        w = self.win_of(wid)
        if w is not None and len(w.panes) > 1:
            self.command("e", wid)
        elif self.host_of(wid) == wid:
            self.undock(wid, self.own_rect(wid) or list(w.rect))

    def stand_out(self, wid, rect=None) -> bool:
        """A stand-in leaves: it floats at `rect` (else where it was drawn) as a window of its own, for the caller to
        close or put elsewhere. Not remembered. False: it stands in for nothing."""
        g = self.groups.get(self.host_of(wid))
        if g is None or not any(wid in ss for ss in g.stands.values()):
            return False
        rect = list(rect or self.member_rects.get(wid) or (self.W // 10, self.H // 10, self.W * 4 // 5, self.H * 4 // 5))
        self.fly = self.assist = None
        self._ungroup(wid)
        self._settle()
        self._keep(Win([wid], free=self.fit(rect)))
        self._touch()
        return True

    def stand_again(self, crew: dict, placed: set) -> None:
        """After an undo: each stand-in there was (`crew`: `stands` before it) that the step knew nothing of is back
        among the others; one the step has a place for (`placed`) stays there."""
        for host, ss in crew.items():
            for s in ss:
                if s in self.all and s not in placed:
                    self.stand_in(s, host, squeeze=True)

    def tab_front(self, pane) -> None:
        """A stand-in hidden behind another in its tile is the one shown there."""
        g = self.groups.get(self.host_of(pane)) if self.groups else None
        if g is None or not any(pane in ss for ss in g.stands.values()):
            return
        g.led = pane
        if (was := g.tabs.pop(pane, None)) is not None:
            g.tabs = {**{h: pane if s == was else s for h, s in g.tabs.items()}, was: pane}
            g.closed = (g.closed - {pane}) | {was}

    def _stand_gone(self, g, pane) -> None:
        """A pane that left grid `g` stands in for nothing there; the tab behind it last shown takes its tile."""
        g.stands = {h: left for h, ss in g.stands.items() if h != pane and (left := [s for s in ss if s != pane])}
        g.led = None if g.led == pane else g.led
        g.tabs.pop(pane, None)
        behind = [h for h, s in g.tabs.items() if s == pane]
        if behind:
            new = behind.pop()
            del g.tabs[new]
            g.tabs.update({h: new for h in behind})

    # ---------- laying them out ----------
    @staticmethod
    def _stand_node(g, host, more=()) -> tuple:
        """(the largest part of grid `g`'s tree with `host` and stand-ins of it only (and the panes `more`), its parent or
        None, the parts of the parent it is: neighbors in one split, after what was between them and it left, count as
        one part)."""
        crew, node, up, own = {host, *more, *g.stands.get(host, ())}, g.own(), None, lambda k: set(k.names()) <= crew
        while node.name is None and not own(node):
            up, node = node, next(k for k in node.kids if host in k.names())
        if up is None:
            return node, None, [node]
        a = b = next(i for i, k in enumerate(up.kids) if k is node)
        while a and own(up.kids[a - 1]):
            a -= 1
        while b + 1 < len(up.kids) and own(up.kids[b + 1]):
            b += 1
        run = up.kids[a:b + 1]
        return (node if a == b else panes.Node(axis=up.axis, kids=run, w=sum(k.w for k in run))), up, run

    @staticmethod
    def _stand_put(g, host, new, more=()) -> panes.Node:
        """The tree with `new` where `host` and its stand-ins (and `more`) are, with their room."""
        node, up, run = DeskStandsMixin._stand_node(g, host, more)
        new.w = node.w
        if up is None:
            return new
        i = next(i for i, k in enumerate(up.kids) if k is run[0])
        up.kids[i:i + len(run)] = [new]
        return g.own()

    def _by_hand(self, g, host) -> bool:
        """Whether the stand-ins were arranged by hand since they were laid out (none yet: no)."""
        return bool(g.stands.get(host)) and _sign(self._stand_node(g, host)[0]) != g.laid

    def _stand_area(self, g, host, rect) -> tuple | None:
        """The room `host`'s stand-ins share in grid `g` laid out in `rect`: what `host` would have at a stand-in's
        least size; None: no room for one."""
        lone, one = self.unstood_grid(g, host), next(iter(g.stands.get(host, ())), host)
        lone.closed.discard(host)
        lone.max = None
        lone.panes = {**{n: m for n, m in lone.panes.items() if n != host}, host: panes.least(self._min(one))}
        return lone.layout(tuple(rect)).panes.get(host)

    def _stand_add(self, g, host, wid, rect, here) -> bool:
        """`wid` into grid `g` (its caller's copy) as a stand-in of `host`. False: no room for it, though it is in."""
        hand, least = self._by_hand(g, host), self._min(wid)
        shown = [s for s in g.stands.get(host, ()) if s in here and s not in g.tabs]
        g.stands.setdefault(host, []).append(wid)
        g.led, was = wid, g.led
        g.collapsed.discard(wid)
        g.hints.pop(wid, None)
        g.gone.pop(wid, None)
        if not hand:
            g.panes[wid] = least                                     # (last: it gives way last, as the host would)
            g.order.append(wid)
            return self.stands_tile(g, host, rect, here)
        g.closed = {m for m in g.panes if m not in here} | self._stood(g, here) | {host}
        at = g.layout(rect).panes
        for s in sorted((s for s in shown if s in at), key=lambda s: -at[s][2] * at[s][3]):
            wide = at[s][2] >= 2 * at[s][3]                          # (a cell is about twice as high as it is wide)
            if any(g.insert(panes.Node(wid), {wid: least}, s, side) for side in (("right", "bottom") if wide else ("bottom", "right"))):
                g.panes[wid] = g.panes.pop(wid)
                return True
        g.panes[wid] = least
        g.order.append(wid)
        area = self._stand_area(g, host, rect)
        if area is None or not shown or _room(area, least) >= sum(s in here for s in g.stands[host]):
            return self.stands_tile(g, host, rect, here)             # (they fit as tiles, but not as they were put)
        front = was if was in shown else shown[-1]                   # a tab of the tile that had the keys last
        root = g.own()
        leaf = next(n for n in panes.walk(root) if n.name == front)
        up = panes.Grid._parent(root, leaf)
        room = leaf.w
        g.root = panes.Grid._beside(root, leaf, panes.Node(wid), "col" if up is not None and up.axis == "row" else "row", 1)
        panes.Grid._parent(g.root, leaf).w = room
        g.tabs = {**{h: wid if s == front else s for h, s in g.tabs.items()}, front: wid}
        return True

    def stands_tile(self, g, host, rect, here) -> bool:
        """`host`'s stand-ins there (`here`) tiled anew in its room in grid `g` laid out in `rect`. False: no room for
        one (they are in the tree all the same, and give way)."""
        area, crew = self._stand_area(g, host, rect), [s for s in g.stands[host] if s in here]
        ok = area is not None
        if not crew:
            return ok
        least = tuple(max(v) for v in zip(*(self._min(s) for s in crew)))
        area = area or (0, 0, *least)
        tiles, rest = crew[:_room(area, least)], crew[_room(area, least):]
        stack = [tiles[-1], *rest] if rest else []
        front = next((s for s in (g.led, *(s for s in stack if s not in g.tabs)) if s in stack), None) if stack else None
        if stack:
            front = front or stack[-1]
        g.tabs = {s: front for s in stack if s != front}
        cols = _columns(len(tiles), area, least)
        # (the shape of a tile's tabs, of the rows and of the whole alternates, so no split is one with the next)
        rows, at = [], 0
        for n in panes.row_counts(len(tiles), cols):
            rows.append(panes.Node(axis="row", kids=[
                panes.Node(axis="col", kids=[panes.Node(m) for m in stack]) if stack and s == tiles[-1] else panes.Node(s)
                for s in tiles[at:at + n]]))
            at += n
        self._stand_set(g, host, panes.Node(axis="col", kids=rows), crew)
        g.closed = {m for m in g.panes if m not in here} | self._stood(g, here)
        g.laid = _sign(self._stand_node(g, host)[0])
        g.asked = self._stand_key(g, host, rect, crew)
        return ok

    def _stand_set(self, g, host, body, crew, more=()) -> None:
        """`body`, the stand-ins `crew` as they are laid out (with the panes `more` among them), in the room of grid `g`
        `host` has: `host` and those not there now, hidden, are beside the stand-ins, across the split these are in, so
        that together they take its room."""
        away = [panes.Node(s) for s in (host, *(s for s in g.stands[host] if s not in crew))]
        node, up, _run = self._stand_node(g, host, more)
        across = lambda up: "row" if up is not None and up.axis == "col" else "col"
        if more:
            sub = panes.Grid({n: g.panes[n] for n in body.names()}, {"g": (0, panes.TILE)}, shared=True)
            sub.root, sub.stands = body, {crew[0]: list(crew[1:])}
            part, over, _run = self._stand_node(sub, crew[0])
            new = self._stand_put(sub, crew[0], panes.Node(axis=across(over), kids=[part, *away]))
        else:
            new = panes.Node(axis=across(up), kids=[body, *away])
        others = {*g.stands[host], *more} - set(node.names())        # (some put elsewhere in the group: back here)
        root = self._stand_put(g, host, new, more)
        if others:
            root = _without(root, new, others)
        g.root = panes.Grid._tidy(root)

    def _stand_key(self, g, host, rect, crew) -> tuple:
        """What the tiles depend on: the window's size, the stand-ins there and their least size, the others' splits."""
        node, _up, run = self._stand_node(g, host)
        mine = {id(k) for k in run}

        def around(n):
            if id(n) in mine:
                return round(node.w, 6) if n is run[0] else None
            return (n.name, round(n.w, 6)) if n.name is not None else (n.axis, round(n.w, 6), tuple(around(k) for k in n.kids))
        return tuple(rect[2:]), tuple(crew), tuple(self._min(s) for s in crew[:1]), around(g.own()), \
            frozenset(g.closed - set(node.names())), frozenset(g.collapsed - set(node.names()))

    def stands_fit(self, g, rect, here) -> None:
        """Before grid `g` is laid out in `rect`: its stand-ins tiled anew when one came or went or their room changed,
        but for those arranged by hand."""
        for host in g.stands:
            crew = [s for s in g.stands[host] if s in here]
            if g.max is None and crew and not self._by_hand(g, host) and self._stand_key(g, host, rect, crew) != g.asked:
                self.stands_tile(g, host, rect, here)

    # ---------- left and back ----------
    # The stand-ins of one owner (`crew`: a session's process windows) as they are laid out, kept while another owner's
    # are there or the app is not running (stands_left), and laid out so again (stands_back).
    def stands_left(self, host, crew, parts=()) -> dict | None:
        """How `host`'s stand-ins among `crew` are laid out, as JSON; None: none is there. {"stands": in the order they
        came, "parts": the panes of `parts` docked in the group too, "tree": their splits and shares, "tabs", "tiled": laid out
        by stands_tile, not by hand, "led", "collapsed", "max"}. With parts, or one of them all put elsewhere in the
        group ("apart"): "whole" too, the splits of every pane there."""
        g = self.groups.get(self.host_of(host)) if self.groups else None
        mine = [s for s in g.stands.get(host, ()) if s in crew and s in g.panes] if g is not None else []
        if not mine:
            return None
        more = [n for n in parts if n in g.panes and n not in mine]
        there, (node, _up, run) = {*mine, *more}, self._stand_node(g, host, more)
        out = {"stands": mine, "tree": _tree_json(panes.Grid._tidy(panes.Grid._only(g.own(), there))),
               "tabs": {h: s for h, s in g.tabs.items() if h in there and s in there}, "tiled": not self._by_hand(g, host),
               "collapsed": sorted(g.collapsed & there), "max": g.max if g.max in there else None,
               "led": g.led if g.led in there else None}
        if more:
            out["parts"] = more
        out["apart"] = len(run) > 1 or not there <= set(node.names())   # (parts of the split the tree is in: it shares)
        if more or out["apart"]:
            stay = set(g.panes) - {s for s in g.stands[host] if s not in mine}
            out["whole"] = _tree_json(panes.Grid._tidy(panes.Grid._only(g.own(), stay)))
        return out

    def stands_now(self, host) -> tuple:
        """What tells that `host`'s stand-ins changed though nothing was remembered (one maximized by zoom, a tab shown,
        a strip opened): those there, as drawn, the group's strips and the one maximized."""
        g = self.groups.get(self.host_of(host)) if self.groups else None
        return (self.standing(host), sorted(g.collapsed), g.max) if g is not None else ([], [], None)

    def stands_back(self, host, js: dict) -> bool:
        """`host`'s stand-ins laid out as stands_left had them; read leniently. One not there now is skipped, the others
        with its room; one that came since stays among them. The other panes of the group keep the sizes they have, unless
        the stand-ins are new there (a start) or are spread among them. Not remembered. False: none of them is there."""
        new = not {s for ss in self.stands.values() for s in ss} & set(self.all)
        names = lambda k: [n for n in dict.fromkeys(js[k]) if n in self.all] if isinstance(js.get(k), list) \
            and all(isinstance(n, str) for n in js[k]) else []
        crew = [s for s in names("stands") if self.stand_in(s, host, squeeze=True)]
        if not crew:
            return False
        base = self.host_of(host)
        g, hw = self.groups[base], self.win_of(base)
        more = [p for p in names("parts") if p in g.panes or self._stand_part(g, hw, p)]
        late = [s for s in g.stands[host] if s in self.panes and s not in crew]
        if late:                                       # (opened there meanwhile: laid out with them, as any that comes)
            crew += late
        sub = panes.Grid({n: self._min(n) for n in (*crew, *more)}, {"g": (0, panes.TILE)}, shared=True)
        sub.from_json({"max": js.get("max"), "trees": {"g": js.get("tree")}})
        g.stands[host] = [*crew, *(s for s in g.stands[host] if s not in crew)]
        there, tabs = set(crew), js.get("tabs") if isinstance(js.get("tabs"), dict) else {}
        for was in {s for h, s in tabs.items() if h in there and isinstance(s, str) and s not in there}:
            behind = [h for h, s in tabs.items() if s == was and h in there]     # (the tab shown is gone: the last one)
            tabs = {h: behind[-1] if s == was else s for h, s in tabs.items() if h != behind[-1]}
        g.tabs = {h: s for h, s in tabs.items() if h in there and isinstance(s, str) and s in there - {h} and s not in tabs}
        g.led = js["led"] if isinstance(js.get("led"), str) and js["led"] in there else g.led
        now = lambda names: _sign(panes.Grid._tidy(panes.Grid._only(g.own(), set(names))))
        if isinstance(js.get("whole"), dict) and not late and (new or js.get("apart") is True):
            full = panes.Grid({n: m for n, m in g.panes.items() if n in self.panes}, {"g": (0, panes.TILE)}, shared=True)
            full.from_json({"trees": {"g": js["whole"]}})
            if now(full.panes) != _sign(full.own()):
                gone = [panes.Node(s, w=1e-6) for s in g.panes if s not in full.panes]
                g.root = panes.Grid._tidy(panes.Node(axis="col", kids=[full.own(), *gone])) if gone else full.own()
        elif now(sub.panes) != _sign(sub.own()):
            self._stand_set(g, host, sub.own(), crew, more)
        g.collapsed = (g.collapsed - {*crew, *more}) | ({*names("collapsed")} & {*crew, *more})   # (the last one open too)
        g.max = sub.max or (g.max if g.max in self.panes else None)
        g.closed = {m for m in g.panes if m not in self.panes} | self._stood(g, set(self.panes))
        tiled = js.get("tiled") is True
        g.laid, g.asked = _sign(self._stand_node(g, host)[0]) if tiled else None, None
        self._touch()
        return True

    def _stand_part(self, g, hw, p) -> bool:
        """A window alone, docked into the group of window `hw` (grid `g`) for stands_back to place. False: it is not
        alone."""
        w = self.win_of(p)
        if w is None or w is hw or w.panes != [p] or w.members:
            return False
        self.wins = [v for v in self.wins if v is not w]
        self._lone.pop(p, None)
        hw.members.append(p)
        g.panes = {p: self._min(p), **g.panes}
        g.order.insert(0, p)
        return True

    # ---------- saving ----------
    @staticmethod
    def unstood_grid(g, host=None) -> panes.Grid:
        """A copy of grid `g` without its stand-ins (`host`'s): each member they hide open in its place with its room, as
        when they are gone."""
        g = copy.deepcopy(g)
        for h in [h for h in g.stands if host in (None, h)]:
            crew = set(g.stands[h])
            root = DeskStandsMixin._stand_put(g, h, panes.Node(h))   # the part they share is its own
            g.stands.pop(h)
            g.panes = {n: m for n, m in g.panes.items() if n not in crew}
            g.order = [n for n in g.order if n not in crew]
            g.root = panes.Grid._tidy(panes.Grid._only(root, set(g.panes)))   # (one put elsewhere in the group too)
            g.closed = g.closed - crew - {h}
            g.collapsed -= crew
            g.tabs = {n: s for n, s in g.tabs.items() if n not in crew}
            g.max = None if g.max in crew else g.max
        return g

    def unstood(self, host) -> panes.Grid | None:
        """A copy of the group `host` hosts as it is without its stand-ins: what is saved of a group with the settings.
        None: no such group."""
        g = self.groups.get(host)
        return self.unstood_grid(g) if g is not None else None

    @staticmethod
    def stands_json(g, name) -> dict:
        """What a saved layout has of a grid's stand-ins ({} for none), its panes named by `name`."""
        got = {name(h): [n for s in ss if s in g.panes and (n := name(s)) is not None] for h, ss in g.stands.items()}
        if not any(got.values()):
            return {}
        host = next(iter(g.stands))
        return {"stands": got, "tabs": {name(h): name(s) for h, s in g.tabs.items() if name(h) and name(s)},
                "tiled": _sign(DeskStandsMixin._stand_node(g, host)[0]) == g.laid}

    @staticmethod
    def stands_named(js: dict, names: dict) -> dict:
        """A group of a saved layout with its panes renamed ({old: new}), its stand-ins too; read leniently."""
        n = lambda v: names.get(v, v) if isinstance(v, str) else v
        out = panes.renamed(js, names)
        for k in ("stands", "tabs"):
            if k in js:
                out[k] = {n(h): [n(x) for x in v] if isinstance(v, list) else n(v) for h, v in js[k].items()} \
                    if isinstance(js[k], dict) else {}
        return out

    def stands_from(self, g, js) -> None:
        """A grid read from a saved layout has its stand-ins again, those that are in it."""
        js = js if isinstance(js, dict) else {}
        table = lambda k: js[k] if isinstance(js.get(k), dict) else {}
        g.stands = {h: ss for h, v in table("stands").items() if h in g.panes and isinstance(v, list)
                    and (ss := [s for s in dict.fromkeys(x for x in v if isinstance(x, str)) if s in g.panes and s != h])}
        crew = {s for ss in g.stands.values() for s in ss}
        g.tabs = {h: s for h, s in table("tabs").items() if h in crew and isinstance(s, str) and s in crew and h != s}
        g.tabs = {h: s for h, s in g.tabs.items() if s not in g.tabs}   # (a tab shown is behind no other)
        if g.stands and js.get("tiled") is True:
            g.laid = _sign(self._stand_node(g, next(iter(g.stands)))[0])


def _sign(node: panes.Node):
    """A part of a tree as it is laid out: its splits and each one's share."""
    if node.name is not None:
        return node.name
    s = sum(k.w for k in node.kids) or 1.0
    return node.axis, tuple((_sign(k), round(k.w / s, 4)) for k in node.kids)


def _tree_json(node: panes.Node) -> dict:
    """A part of a tree as panes.Grid.to_json has one: Grid.from_json reads it."""
    if node.name is not None:
        return {"pane": node.name, "w": panes.weight(node.w)}
    return {node.axis: [_tree_json(k) for k in node.kids], "w": panes.weight(node.w)}


def _most(area: tuple, least: tuple) -> tuple:
    """(columns, rows) of tiles of the least size that fit a room, neighbors sharing a line; one at least."""
    return max(1, (area[2] - 1) // max(1, least[0] - 1)), max(1, (area[3] - 1) // max(1, least[1] - 1))


def _room(area: tuple, least: tuple) -> int:
    cols, rows = _most(area, least)
    return cols * rows


def _columns(n: int, area: tuple, least: tuple) -> int:
    """The columns `n` tiles take: one row for up to three, else what leaves them the largest and evenest (a cell is about
    twice as high as it is wide)."""
    cols, rows = _most(area, least)
    if n <= min(3, cols):
        return n
    fits = [c for c in range(1, min(n, cols) + 1) if -(-n // c) <= rows]
    return max(fits, key=lambda c: (min(area[2] / c / 2, area[3] / -(-n // c)), c))


def _without(root: panes.Node, keep: panes.Node, names: set) -> panes.Node:
    """The tree without these panes but where they are in `keep`."""
    def cut(n):
        if n is keep or n.name is not None:
            return n if n is keep or n.name not in names else None
        n.kids = [k for kid in n.kids if (k := cut(kid)) is not None]
        return n if n.kids else None
    return cut(root)
