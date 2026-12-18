"""Dragging windows, labels and members: press, pull, drop, tear off."""
from __future__ import annotations

from spyrig import panes
from spyrig import windows


class DragMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # The mouse on the parts of a window and on a group's members (plan 4.8). `doc_drag` is what is held: a line (a
    # splitter of the session's parts, or of a group's members: "split") or a label ("label"), with the grid it acts
    # on, its owner and its level ("part": the session's own parts; "member": a window docked into a group), "before"
    # (that grid's undo snapshot, from before anything moved), the press's "x", "y", "moved", and while a label is
    # dragged "hover" and "rect" (where a drop would put it: re-docked in its own window, docked into another, at a
    # frame edge, or floating as a window of its own).
    def doc_press(self, ev: "Mouse", at: tuple, owner: str | None = None) -> bool:
        """A left press on a window with parts (the session's; `owner`, default DOC) off its labels and title line: a
        line between two parts (a splitter; where two cross, both), a collapsed strip (opens), or a part's content (its
        keys, then click())."""
        owner = owner or self.DOC
        g, hit = self.grid_of(owner), ev.hit or {}
        h = g.hit(*at) if g is not None else None
        if h is None:
            return True
        p, (x, y, w, hh) = h.pane, g.layout(g.area).panes[h.pane]
        if p in g.collapsed and g.max != p and w <= panes.RAIL:   # a collapsed strip: opens
            self.pane_op("min", p)
            return True
        if not h.splitters:
            self.focus_pane(p)
            if "region" in hit:
                hit["_top"] = self._ws[0] + y
            return self.click(ev)
        if self.double(("split", h.splitters[0].path, h.splitters[0].i)):
            before = self.pane_undo(owner=owner)
            if g.equal(*at):
                self.panes_changed(before)
            return True
        if g.press(*at):
            sides = {n for s in h.splitters for n in (*s.before, *s.after)}
            self.doc_drag = {"pane": p, "x": at[0], "y": at[1], "moved": False, "split": True, "before": self.pane_undo(owner=owner),
                             "sides": sides, "level": "part", "grid": g, "owner": owner}
        return True

    def member_line_press(self, at: tuple, w) -> bool:
        """A press on the line between two members of a group (the group's own splitter, before the parts' inside a
        member): held, it drags live; a double-click evens it. False: not such a line."""
        desk = self.desk()
        g = desk.groups.get(w.panes[0]) if w.docked else None
        h = g.hit(*at) if g is not None else None
        if h is None or not h.splitters:
            return False
        if self.double(("msplit", w.panes[0], h.splitters[0].path, h.splitters[0].i)):
            if not self.tree_width_reset(at):   # the docked tree's line: back to a quarter; any other: even
                desk.group_even(*at)
            return True
        if desk.group_press(*at):
            self.doc_drag = {"pane": h.pane, "x": at[0], "y": at[1], "moved": False, "split": True,
                             "level": "member", "grid": g, "owner": w.panes[0], "before": None}
        return True

    def label_press(self, ev: "Mouse", at: tuple, qid: str, back: bool = False) -> bool:
        """A left press on a label (plan 4.8): its part (or docked member) gets the keys and click() acts on the tags
        there (a box's label selects the box); a second press within DOUBLE_CLICK is the label's double-click (one
        detector per press: click() does not look for its own): on a grid box's what Enter does (zoom), on another part
        maximize or restore it in its window (a collapsed one expands), on a member the same in its group. Held, it
        may be dragged: doc_pull. `back`: its window had not the keys: it gets them and nothing else, though a drag
        may still follow (a click on a window without the keys brings it to the front)."""
        desk, hit = self.desk(), ev.hit or {}
        owner = self.owner_of(qid)
        g = self.grid_of(owner) if owner is not None else None
        if g is not None and qid in g.panes:                  # a part of a window with parts (the session's)
            if back:
                self._click = None
                self.raise_keys(owner)
            else:
                self.focus_pane(qid)
            if not back and self.double(("label", qid)):
                self.doc_drag = None
                if qid in (self.__dict__.get("_boxes") or {}) and qid != "deploys":
                    self.sel = qid
                    self.drill(qid)                           # a box's label: what Enter does there
                    return True
                said = self.pane_op("min" if qid in g.collapsed and g.max != qid else "max", qid)
                if said == "the last one stays":
                    self.flash(said)
                return True
            if "region" in hit:
                hit["_top"] = self._ws[0] + g.layout(g.area).panes[qid][1]
            self.doc_drag = {"pane": qid, "x": at[0], "y": at[1], "moved": False, "split": False, "label": True,
                             "before": self.pane_undo(owner=owner), "level": "part", "grid": g, "owner": owner}
            return True if back else self.click(ev, detect=False)
        host = desk.host_of(qid)
        if host is None or qid == host:                       # (a host has no label of its own: its title line)
            return True
        if back:
            self._click = None
            self.raise_keys(qid)
        else:
            self.focus_pane(qid)
        if not back and self.double(("label", qid)):
            gg = desk.groups[host]
            desk.step("down" if gg.max == qid else "up", qid)
            self.after_desk()
            return True
        self.doc_drag = {"pane": qid, "x": at[0], "y": at[1], "moved": False, "split": False, "label": True,
                         "before": desk._snapshot(), "level": "member",
                         "grid": desk.groups[host], "owner": host}
        return True

    def title_press(self, ev: "Mouse", at: tuple, w) -> bool:
        """A left press on a window's title line off its labels and buttons (plan 4.8): the window gets the keys; held,
        it may be dragged (the Desk's: onto an edge or another window's edge band docks it, onto a title stacks it); a
        double-click maximizes or restores it: the session's window alone too, which opens filling the workspace and is
        then restored to a window of its own (it was the one
        window whose title line only took the keys)."""
        desk = self.desk()
        self.focus_pane(w.on)
        if self.double(("wtitle", w.on)):
            self.flash(desk.command("x", w.on) or "")
            self.after_desk()
            return True
        desk.press(*at)
        return True

    def doc_pull(self, x: int, y: int) -> bool:
        """The line held follows the pointer; a label held shows where a drop would put its part (or member): a frost
        of the place, or the dashed outline of the window it would float as. True: redraw."""
        d = self.doc_drag
        if d["level"] == "member":
            return self.member_pull(d, x, y)
        g = self.grid_of(d["owner"])
        if g is None or d["pane"] not in g.panes:
            self.doc_cancel()
            return True
        if d["split"]:
            if not g.drag(x, y):
                return False
            d["moved"], self._click = True, None
            self._grid_rev = self.__dict__.get("_grid_rev", 0) + 1
            return True
        if not d["moved"] and abs(x - d["x"]) < windows.SLIP and y == d["y"]:
            return False
        d["moved"], self._click = True, None
        d["hover"], d["rect"] = self.tear_hover(d, g, x, y)
        return True

    def window_under(self, x: int, y: int):
        """The window drawn at a workspace cell (the front one), and its member there (None: no group)."""
        desk = self.desk()
        for w in reversed(desk.view):
            l, t, ww, hh = w.rect
            if l <= x < l + ww and t <= y < t + hh:
                return w, desk.member_at(x, y) if w.docked else None
        return None, None

    def tear_hover(self, d: dict, g, x: int, y: int) -> tuple:
        """Where a drop of the label held at (x, y) would put its part (plan 4.8), in this order: a frame edge (a part
        window docked there); its own window (re-docked: the pointer on a part's edge band, or the outer two columns or
        row; past the grid's edge within the window counts as on it); another window's edge band (docked into it);
        else floating as a window of its own at the pointer. A process window's parts only re-dock. Returns
        (hover, the rect to show)."""
        desk, p, owner = self.desk(), d["pane"], d["owner"]
        zoom = owner != self.DOC   # a process window's parts
        wid = f"{owner}/{p}"
        if not zoom and (z := desk.zone(x, y)) is not None:
            return ("edge", z), [0, 0, desk.W, desk.H] if z == "max" else desk.place(desk.edge(z, windows.Win([wid]))[0])
        w, m = self.window_under(x, y)
        home = w is not None and (w.on == owner or owner in w.docked) and m in (None, owner)
        if home or zoom:
            gx, gy, gw, gh = g.area   # past the grid's edge counts as on it: its own area, wherever it is laid out
            zone = g.zone(max(gx, min(gx + gw - 1, x)), max(gy, min(gy + gh - 1, y)), p, band=True)
            if zone is not None:
                rect = g.preview(p, *zone)
                return (("grid", zone), rect) if rect is not None else (None, None)
            if zoom:
                return None, None
        elif (dz := desk.dock_zone(x, y)) is not None and (rect := desk.preview_dock(wid, *dz)) is not None:
            return ("dock", *dz), rect
        return ("float",), self.loose_rect(p, x, y)

    def loose_rect(self, p: str, x: int, y: int) -> list:
        """Where a part torn off at (x, y) floats: as big as it is, at most three fifths of the workspace, its title
        under the pointer."""
        desk = self.desk()
        _x, _y, w, h = self.__dict__.get("_rects", {}).get(p, (0, 0, windows.MIN_W, windows.MIN_H))
        w = max(windows.MIN_W, min(w, desk.W * 3 // 5))
        h = max(windows.MIN_H, min(h, desk.H * 3 // 5))
        return desk.fit([x - min(4, w // 2), y, w, h])

    def member_pull(self, d: dict, x: int, y: int) -> bool:
        """A group's line held follows the pointer; a member's label held shows where it would go: a frame edge, its
        own group (moved there), another window's edge band (docked into it), else floating at the pointer."""
        desk = self.desk()
        if d["split"]:
            if not desk.group_pull(x, y):
                return False
            d["moved"], self._click = True, None
            return True
        m = d["pane"]
        host = desk.host_of(m)
        if host is None or host != d["owner"]:                # it left its group meanwhile (closed): nothing to drag
            self.doc_cancel()
            return True
        if not d["moved"] and abs(x - d["x"]) < windows.SLIP and y == d["y"]:
            return False
        d["moved"], self._click = True, None
        hover = rect = None
        if (z := desk.zone(x, y)) is not None:
            hover, rect = ("edge", z), [0, 0, desk.W, desk.H] if z == "max" else desk.place(desk.edge(z, windows.Win([m]))[0])
        else:
            w, _m = self.window_under(x, y)
            if w is not None and w is desk.win_of(host):
                l, t, ww, hh = w.rect
                zone = d["grid"].zone(max(l, min(l + ww - 1, x)), max(t, min(t + hh - 1, y)), m, band=True)
                if zone is not None:
                    hover, rect = ("grid", zone), desk.preview_member(m, *zone)
                    hover = hover if rect is not None else None
                else:
                    hover, rect = ("float",), self.loose_rect(m, x, y)
            elif (dz := desk.dock_zone(x, y)) is not None and (rect := desk.preview_dock(m, *dz)) is not None:
                hover = ("dock", *dz)
            else:
                hover, rect = ("float",), self.loose_rect(m, x, y)
        d["hover"], d["rect"] = hover, rect
        return True

    def doc_drop(self) -> bool:
        """The button went up."""
        d, self.doc_drag = self.doc_drag, None
        if d["level"] == "member":
            return self.member_drop(d)
        g, held = self.grid_of(d["owner"]), self.__dict__.get("held")
        hover = d.get("hover")
        if d["split"]:
            g.release()
            if d["moved"]:
                self.panes_changed(d["before"])
            else:                                 # a click on a border: its pane
                self.focus_pane(d["pane"])
        elif d["moved"]:
            if hover is None or d.get("rect") is None:
                return True
            if hover[0] == "grid":
                if g.dock(d["pane"], *hover[1]):
                    self.panes_changed(d["before"])
            else:
                self.tear_off(d["pane"], hover, d["rect"], d["before"])
        return True

    def member_drop(self, d: dict) -> bool:
        """A group's line or a member's label let go: the line stays where it is (remembered), the member goes where the
        hover said (one undo step, from before the drag)."""
        desk = self.desk()
        if d["split"]:
            desk.group_drop()
            return True
        hover, m = d.get("hover"), d["pane"]
        if not d["moved"] or hover is None or d.get("rect") is None or desk.host_of(m) != d["owner"]:
            return True
        if hover[0] == "grid":
            desk.move_member(m, *hover[1], before=d["before"])
        elif hover[0] == "dock":
            desk.dock(m, *hover[1:], before=d["before"])
        elif desk.undock(m, d["rect"]):          # (it remembers the windows as they were: a label drag moves
            if hover[0] == "edge" and (w := desk.win_of(m)) is not None:   # nothing before its drop)
                desk.snap_to(w, hover[1], list(w.free) if w.free else None)
        self.after_desk()
        return True

    def tear_off(self, p: str, hover: tuple, rect, before: tuple) -> bool:
        """A part out of the session's window, as a window of its own (`<home>/<part>`): it
        leaves its grid (closed there, a box no longer tiled), then floats at `rect`, docks into the window the hover
        names, or snaps to a frame edge. The last box stays. One undo step takes it all back (W z)."""
        desk = self.desk()
        wid = f"{self.DOC}/{p}"
        parts = self.__dict__.setdefault("_parts", {})
        if wid in parts or self.proc_of(p) is not None:
            return False
        snap, was = desk._snapshot(), (dict(parts), dict(self.__dict__.get("_part_rects", {})))
        if not [i for i in self.order if i != p and self.part_window(i) is None and i not in self.shut()]:
            self.flash("the last one stays")
            return False
        with self.one_undo():                     # one W z takes it all back (plan 4.9: "both")
            desk.remember(snap)                   # (the windows as they were: first, so it is the step kept)
            parts[wid] = "grid"                 # (the layout it was torn off: the boxes')
            self.__dict__.setdefault("_part_rects", {})[wid] = tuple(rect)
            w = desk.add(wid, rect)
            if hover[0] == "dock":
                desk.dock(wid, *hover[1:])
            elif hover[0] == "edge":
                desk.snap_to(w, hover[1], list(w.free))
            self.panes_changed((*before, was))    # (kind, page, grid, closed boxes, then the part windows as they were)
        self.focus_pane(wid)
        return True

    def close_part(self, wid: str, home: bool = False) -> None:
        """A part window closed: its part goes home, closed (the window list, View or Reset bring it back). `home`:
        W r's reset, which lays every part out at home again (the Desk's windows are reset with it, and an undo of it
        brings this window back)."""
        p, parts = self.part_of(wid), self.__dict__.get("_parts") or {}
        torn = parts.pop(wid, None) is not None
        self.__dict__.get("_part_rects", {}).pop(wid, None)
        (self.__dict__.get("_parked") or set()).discard(wid)
        if home:
            return
        self.desk().forget(wid)
        if torn:
            self.shut()[p] = None
        self.panes_changed()

    def doc_cancel(self) -> bool:
        """Esc: a line or a label being dragged goes back where it was (nothing moved for a label until its drop)."""
        d, self.doc_drag = self.__dict__.get("doc_drag"), None
        if d is None:
            return False
        if d["level"] == "member":
            self.desk().group_cancel()
            return True
        g = self.grid_of(d["owner"])
        if d["split"] and g is not None:
            g.cancel()
            self._grid_rev = self.__dict__.get("_grid_rev", 0) + 1
        return True
