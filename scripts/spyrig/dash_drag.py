"""Dragging windows, labels and members: press, pull, drop, tear off."""
from __future__ import annotations

from spyrig import panes
from spyrig import windows
from spyrig.windows_drag import BAR_ROWS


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
            self.choose_part(owner)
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
        host = desk.group_host(w)
        g = desk.groups.get(host) if w.docked else None
        h = g.hit(*at) if g is not None else None
        if h is None or not h.splitters:
            return False
        if self.double(("msplit", host, h.splitters[0].path, h.splitters[0].i)):
            if not self.tree_width_reset(at):   # the docked tree's line: back to a quarter; any other: even
                desk.group_even(*at)
            return True
        if desk.group_press(*at):
            self.doc_drag = {"pane": h.pane, "x": at[0], "y": at[1], "moved": False, "split": True,
                             "level": "member", "grid": g, "owner": host, "before": None}
        return True

    def label_press(self, ev: "Mouse", at: tuple, qid: str, back: bool = False) -> bool:
        """A left press on a label (plan 4.8): its part (or docked member) gets the keys and click() acts on the tags
        there (a box's label selects the box); a second press within DOUBLE_CLICK is the label's double-click (one
        detector per press: click() does not look for its own): on a part, a box too, it maximizes or restores it in
        its window (a collapsed one expands; one alone there: its window), as a window's title does (Enter zooms a
        box); on a member the same in its group. Held, it may be dragged: doc_pull (a docked process window's name takes the whole window,
        its listing with it). `back`: its window had not the keys: it gets them and nothing else, though a drag may still
        follow (a click on a window without the keys brings it to the front)."""
        desk, hit = self.desk(), ev.hit or {}
        owner = self.owner_of(qid)
        g = self.grid_of(owner) if owner is not None else None
        if g is not None and qid in g.panes and self.part_window(qid) != qid:   # a part at home in its window (one out of it
            #                                              and docked somewhere is a member there: below)
            host = desk.host_of(owner) if self.proc_part(qid) == "list" else None
            docked = host is not None and host != owner       # docked, a process window has no title line of its own: the
            #    listing's label there is the process's name (proc_list) and stands for the window
            self.choose_part(owner, not docked)               # (the window commands act on it: chosen_part)
            if back:
                self._click = None
                self.raise_keys(owner)
            else:
                self.focus_pane(qid)
            if not back and self.double(("label", qid)):
                self.doc_drag = None
                if docked and owner in self.proc_stands():    # beside the tree: the window, in its group
                    desk.step("down" if desk.groups[host].max == owner else "up", owner)
                    self.after_desk()
                    return True
                if len(g.open_panes()) < 2:                   # alone in its window: the window
                    self.flash(desk.command("x", owner) or "")
                    self.after_desk()
                    return True
                said = self.pane_op("min" if qid in g.collapsed and g.max != qid else "max", qid)
                if said == "the last one stays":
                    self.flash(said)
                return True
            if "region" in hit:
                hit["_top"] = self._ws[0] + g.layout(g.area).panes[qid][1]
            if docked:                                        # (dragged, it pulls the window out)
                self.doc_drag = {"pane": owner, "x": at[0], "y": at[1], "moved": False, "split": False, "label": True,
                                 "before": desk._snapshot(), "level": "member", "grid": desk.groups[host], "owner": host}
            else:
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
            lead = desk.stand_in_for(w.on) if w.on == self.DOC and "name" in (ev.hit or {}) else None
            if lead is not None:                              # (the first process beside the tree: its name is there)
                desk.step("down" if desk.groups[w.on].max == lead else "up", lead)
                self.after_desk()
                return True
            self.flash(desk.command("x", w.on) or "")
            self.after_desk()
            return True
        desk.press(*at, name="name" in (ev.hit or {}))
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
        if self.to_the_top(d, x, y):
            return True
        d["hover"], d["rect"] = self.tear_hover(d, g, x, y)
        return True

    # A label dragged up to the workspace's top row, once it has been below the top rows (as a window's title drag:
    # BAR_ROWS), takes its part out as a window of its own there, and the drag goes on as that window's: the
    # layouts bar opens, as for any window's title (window contract C11).
    def to_the_top(self, d: dict, x: int, y: int) -> bool:
        """Whether the label held went to the top row and its part is now a window dragged (the Desk's drag)."""
        if y >= BAR_ROWS:
            d["left"] = True
        if y > 0 or not d.get("left") or d.get("split"):
            return False
        desk, p = self.desk(), d["pane"]
        rect = self.loose_rect(p, x, y)
        if d["level"] == "member":
            if desk.host_of(p) != d["owner"] or not desk.undock(p, rect):
                return False
            wid = p
        elif self.tear_off(p, ("float",), rect, d["before"]):
            wid = self.part_window(p)
        else:
            return False
        w = desk.win_of(wid)
        self.doc_drag = None
        if w is None:
            return True
        w.free = desk.fit([max(0, x - min(4, w.free[2] // 2)), 0, w.free[2], w.free[3]]) if w.free else w.free
        desk.drag = {"win": w, "grip": "move", "x": x, "y": y, "rect": list(w.free or rect), "tab": None,
                     "moved": True, "before": desk._snapshot(), "edge": False, "band": False}
        desk._touch()
        desk._aim(w, x, y)
        return True

    # Three kinds of line meet on the screen: between placed windows (the Desk's), between the members of a group (its
    # grid's) and between a window's parts (its own grid's). Each is dragged by its owner; where one ends on a line of
    # another kind, the joint is one to the user, so a drag of that line there takes the ones ending on it along:
    # `joint` [(the window whose parts they are, None for a group's members; the grid; its undo step from before)].
    def join_lines(self, at: tuple, host: str | None = None) -> None:
        """Hold every line that ends at cell `at` on the line pressed there: on one between placed windows, those of
        the groups and of the parts in them; on one between the members of `host`'s group, those of their parts."""
        self.joint_cancel()
        self.joint = [(m, g, self.pane_undo(owner=m) if m is not None else None) for m, g in self.grids_in(host) if g.join(*at)]

    def grids_in(self, host: str | None = None) -> list:
        """The grids inside the placed windows, [(None, a group's) or (the window whose parts it lays out, its grid)];
        `host`: only those of the parts in that group's members."""
        desk, got = self.desk(), []
        for w in desk.view:
            group = desk.group_host(w) if w.docked else None
            if (group != host) if host is not None else (w.max or not (w.dock or w.flows)):
                continue
            if host is None and group is not None:
                got.append((None, desk.groups[group]))
            for m in (w.on,) if group is None else [n for n in desk.groups[group].panes if n in desk.member_rects]:
                if self.has_parts(m) and (g := self.grid_of(m)) is not None:
                    got.append((m, g))
        return got

    def at_joint(self, at: tuple) -> bool:
        """Whether lines of any kind meet at a cell so that a drag there moves both. A name or a label can lie over
        the cell: the joint has it all the same (the rest of the name moves the window)."""
        desk = self.desk()
        if (over := desk.hit(*at)) is None:   # (as drawn: on a shared line the lower window)
            return False
        w = over[0]
        if desk._inner(w, *at) and (desk.crossing(*at) or any(g.ends(*at) for _m, g in self.grids_in())):
            return True
        host = desk.group_host(w) if w.docked else None
        if host is not None and (h := desk.groups[host].hit(*at)) is not None and h.splitters:
            return len(h.splitters) > 1 or any(g.ends(*at) for _m, g in self.grids_in(host))
        m = desk.member_at(*at) if w.docked else w.on
        g = self.grid_of(m) if m is not None and self.has_parts(m) else None
        return g is not None and (h := g.hit(*at)) is not None and len(h.splitters) > 1

    def joint_pull(self, x: int, y: int) -> bool:
        """The lines held with the one dragged follow the pointer too; whether any moved."""
        held = self.__dict__.get("joint") or ()
        if not any([g.drag(x, y) for m, g, _was in held if m is None or self.grid_of(m) is g]):
            return False
        self.desk()._seam()
        self._grid_rev = self.__dict__.get("_grid_rev", 0) + 1
        return True

    def joint_drop(self) -> None:
        """Let go with the line dragged: the parts' step to undo (a group's is in the Desk's own; inside one_undo)."""
        held, self.joint = self.__dict__.get("joint") or (), None
        for _m, g, _was in held:
            g.release()
        moved = [(m, was) for m, g, was in held if m is not None and g.to_json() != was[2]]
        if not moved:
            return
        moved.sort(key=lambda v: v[0] != self.DOC)            # (a step is the boxes' or one process window's, with
        (_m, step), *more = moved                             # the other process windows' beside it: pane_back)
        self.panes_changed((*step, self.parts_now(), {m: was[2] for m, was in more}) if more else step)
        for m, _was in more:
            self.save_panes(m)

    def joint_cancel(self) -> None:
        """Back where they were, with the line dragged."""
        held, self.joint = self.__dict__.get("joint") or (), None
        if any([g.cancel() for _m, g, _was in held]):
            self._grid_rev = self.__dict__.get("_grid_rev", 0) + 1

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
        else floating as a window of its own at the pointer. A process window's listing and its details go
        anywhere a box goes while the other is beside them; alone there, a part only re-docks. Returns (hover, the rect to show)."""
        desk, p, owner = self.desk(), d["pane"], d["owner"]
        g_ = self.grid_of(owner)
        zoom = owner != self.DOC and (g_ is None or len(g_.open_panes()) < 2)
        wid = f"{self.DOC}/{p}" if owner == self.DOC else p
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
        # another window's edge band (over its own window off its bands: a window that one covers, as a window dragged
        # over it docks into one under it; a maximized process window covers a dialog its label's press raised it over)
        if (dz := desk.dock_zone(x, y, w if home else None)) is not None and \
                (rect := desk.preview_dock(wid, *dz)) is not None:
            return ("dock", *dz), rect
        return ("float",), self.loose_rect(p, x, y)

    def loose_rect(self, p: str, x: int, y: int) -> list:
        """Where a part torn off at (x, y) floats: as big as it is, at most three fifths of the workspace and down to the
        workspace's bottom, its title under the pointer."""
        desk = self.desk()
        _x, _y, w, h = self.__dict__.get("_rects", {}).get(p, (0, 0, windows.MIN_W, windows.MIN_H))
        w = max(windows.MIN_W, min(w, desk.W * 3 // 5))
        h = max(windows.MIN_H, min(h, desk.H * 3 // 5, desk.H - y))
        return desk.fit([x - min(4, w // 2), y, w, h])

    def member_pull(self, d: dict, x: int, y: int) -> bool:
        """A group's line held follows the pointer; a member's label held shows where it would go: a frame edge, its
        own group (moved there), another window's edge band (docked into it), else floating at the pointer."""
        desk = self.desk()
        if d["split"]:
            if not d["moved"]:
                self.join_lines((d["x"], d["y"]), d["owner"])
            if not any([desk.group_pull(x, y), self.joint_pull(x, y)]):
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
        if self.to_the_top(d, x, y):
            return True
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
            with self.one_undo():
                desk.group_drop()
                self.joint_drop()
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
        """A part out of its window, as a window of its own (`<home>/<part>`): it leaves its grid (closed there, a box
        no longer tiled), then floats at `rect`, docks into the window the hover names, or snaps to a frame edge. A box
        of the session's window, the last one too (the session's window then says it has none: NO_BOX); a process
        window's listing or details while the other is beside it (alone, it is the window: its title line moves it). One undo
        step takes it all back (W z)."""
        desk = self.desk()
        home = self.owner_of(p)
        if home is None and self.proc_of(p) is None and p in self.order:
            home = self.DOC                       # (a box on another page of the session's window)
        if home is None:
            return False
        wid = f"{self.DOC}/{p}" if home == self.DOC else p
        parts = self.__dict__.setdefault("_parts", {})
        g = self.grid_of(home)
        if wid in parts or (home != self.DOC and (g is None or len(g.open_panes()) < 2 or p not in g.open_panes())):
            return False
        self.part_place_gone(p)                   # (closed as a window once and home since: that place is old)
        snap, was = desk._snapshot(), self.parts_now()
        with self.one_undo():                     # one W z takes it all back (plan 4.9: "both")
            desk.remember(snap)                   # (the windows as they were: first, so it is the step kept)
            parts[wid] = "grid" if home == self.DOC else home   # (the layout it was torn off: the boxes', or its window's)
            self.__dict__.setdefault("_part_rects", {})[wid] = tuple(rect)
            if home != self.DOC:
                g.close(p)                        # (its window keeps the other part)
                self._procs[home]["z"]["focus"] = self.proc_part(p)
            w = desk.add(wid, rect)
            if hover[0] == "dock":
                desk.dock(wid, *hover[1:])
            elif hover[0] == "edge":
                desk.snap_to(w, hover[1], list(w.free))
            self.panes_changed((*before, was))    # (kind, page, grid, closed boxes, then the part windows as they were)
        self.focus_pane(wid)
        return True

    def part_to_edge(self, p: str, way: str, before: tuple) -> bool:
        """Ctrl+← → on a part with no room at that side of its window (a window too narrow for two side by side): out, as
        a window of its own at that edge of the frame. False: it is at that side already (where it sits with nothing
        maximized: maximized, it fills its window), or cannot go."""
        owner = self.owner_of(p)
        g = self.grid_of(owner) if owner is not None else None
        if g is None or len(g.open_panes()) < 2:
            return False
        big, g.max = g.max, None
        r = g.layout(g.area).panes.get(p)
        g.max = big
        if r is None:
            return False
        (x, y, w, h), (gx, gy, gw, gh) = r, g.area
        at = x == gx if way == "left" else x + w == gx + gw
        if at and w < gw and y == gy and h == gh:
            return False
        return self.tear_off(p, ("edge", "L" if way == "left" else "R"), self.loose_rect(p, x, y), before)

    def close_part(self, wid: str, home: bool = False) -> None:
        """A part window closed: a box's keeps its place (`_part_shut` {box: where its window floats by default}; the
        Desk keeps the rest, as for any window not there now), and the window list or View opens it there again
        (part_back); Reset brings it home. A process window's details closed do the same, and a line opened brings them
        back there; its listing closed closes the process window. `home`: W r's reset, which lays every part out at home again (the Desk's
        windows are reset with it, and an undo of it brings this window back)."""
        p, parts = self.part_of(wid), self.__dict__.get("_parts") or {}
        torn = parts.pop(wid, None) is not None
        rect = self.__dict__.get("_part_rects", {}).pop(wid, None)
        (self.__dict__.get("_parked") or set()).discard(wid)
        if (pw := self.proc_of(wid)) is not None and pw != wid:   # a process window's listing or details
            if home:
                if (g := self.grid_of(pw)) is not None and wid in g.closed:
                    g.open(wid)                   # (W r: back in its window)
                return
            if self.proc_part(wid) == "detail":   # only them: the process window stays, its listing alone
                self.__dict__.setdefault("_part_shut", {})[wid] = tuple(rect or self.proc_rect())
                self._procs[pw]["z"]["focus"] = "list"
                self.panes_changed(owner=pw)
                return
            self.close_proc(pw)                   # closing the listing closes its process window
            return
        if home:
            return
        if torn:
            self.shut()[p] = None
            self.__dict__.setdefault("_part_shut", {})[p] = tuple(rect or self.proc_rect())
        self.panes_changed()

    def parts_now(self) -> tuple:
        """The part windows as they are, for an undo step (pane_back): those open, where each floats by default, and the
        boxes closed as windows of their own."""
        return tuple(dict(self.__dict__.get(k) or {}) for k in ("_parts", "_part_rects", "_part_shut"))

    def part_back(self, p: str) -> str | None:
        """A box (or a process window's details) closed while in a window of its own, open again in that window, where it
        was. Its window's id, None: it was closed at home."""
        rect, pw = (self.__dict__.get("_part_shut") or {}).pop(p, None), self.proc_of(p)
        if rect is None or (pw is None and p not in self.shut()):
            return None
        wid = f"{self.DOC}/{p}" if pw is None else p
        if pw is None:
            del self.shut()[p]
        self.__dict__.setdefault("_parts", {})[wid] = pw or "grid"
        self.__dict__.setdefault("_part_rects", {})[wid] = rect
        return wid

    def part_place_gone(self, p: str) -> None:
        """A box closed or torn off at home: the place its window had before is forgotten."""
        if (self.__dict__.get("_part_shut") or {}).pop(p, None) is not None:
            self.desk().forget(f"{self.DOC}/{p}" if self.proc_of(p) is None else p)

    def doc_cancel(self) -> bool:
        """Esc: a line or a label being dragged goes back where it was (nothing moved for a label until its drop)."""
        self.joint_cancel()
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
