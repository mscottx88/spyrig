"""Dragging windows, labels and members: press, pull, drop, tear off."""
from __future__ import annotations

import copy

from spyrig import panes
from spyrig import windows
from spyrig.windows_drag import BAR_ROWS, TOP_ROWS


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
            alone = self.proc_part(qid) is not None and len(g.open_panes()) < 2   # the other one out or closed: its label
            #                                                                       stands for the window, as the name does
            host = desk.host_of(owner) if alone or self.proc_part(qid) == "list" else None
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
            elif alone:                                       # (dragged, it moves the window: the Desk's drag)
                self.doc_drag = None
                desk.press(*at)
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
        self.focus_pane(self.shows(w))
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
        if d["level"] == "row":
            return self.row_pull(d, x, y)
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
        rect = w.free or rect
        desk.hold(w, x, y, desk.fit([max(0, x - min(4, rect[2] // 2)), 0, *rect[2:]]), desk._snapshot())
        self._lifted = self.undo_lists()
        return True

    # A part or member the drag itself took out (to_the_top): taking it out is an undo step already, so the drop adds none
    # (one W z puts it back home) and Esc takes that step back too. `_lifted`: the undo lists with that step the last.
    def undo_lists(self) -> tuple:
        return list(self.desk().undo), list(self.__dict__.get("_pane_undos") or ()), list(self.__dict__.get("_undo_kinds") or ())

    def lift_dropped(self) -> None:
        """A window dragged was let go: what the drag took out and where it landed are one undo step."""
        lifted, self._lifted = self.__dict__.get("_lifted"), None
        if lifted is not None:
            self.desk().undo, self._pane_undos, self._undo_kinds = lifted

    def desk_cancel(self) -> bool:
        """The Desk's drag, layouts bar or fill offer taken back; whether there was one. What a drag took out of its
        window goes home."""
        desk = self.desk()
        lifted, self._lifted = self.__dict__.get("_lifted") if desk.drag is not None else None, None
        dragged, tab = desk.drag is not None and desk.drag["moved"], (desk.drag or {}).get("tab")
        did = desk.cancel()
        if dragged:
            desk.active = None   # (the window with the keys is in front again at the next frame)
            if tab is not None and (w := desk.win_of(tab)) is not None and w.on != tab:
                self.focus_pane(w.on)   # (pulled from behind another in its stack: that one is in front again)
        if lifted is not None:
            self.undo()
        return did

    # A row of the process tree held and pulled off the tree is its process's window dragged: the Desk's drag, so it
    # shows, snaps and docks as any window dragged by its title. The press acted already, as a click does; the drag
    # first takes that back, and over the tree (or after Esc) every window is as it was before the press. `doc_drag`
    # has level "row", "was" (row_state), "out" (off the tree now, its window dragged) and "edge", "band" (the press was
    # in the top rows, which the pointer has not left).
    def row_state(self) -> dict:
        """The windows, the undo steps and the keys as they are, for a row's drag to put back."""
        desk, procs, g = self.desk(), self.__dict__.get("_procs") or {}, self.doc_grid()
        return {"boxes": tuple(g.area) if g is not None and g.area else None, "tasks": self.__dict__.get("tasks"), "snap": desk._snapshot(), "undo": list(desk.undo), "active": desk.active,
                "mins": dict(desk.mins), "kinds": list(self.__dict__.get("_undo_kinds") or ()), "recent": list(self.__dict__.get("_recent") or ()),
                "procs": {w: ({k: r.get(k) for k in ("born_max", "docked")}, r["z"].get("focus")) for w, r in procs.items()}}

    def row_hold(self, ev: "Mouse", nid: str, was: dict) -> None:
        """A press on the tree row of process `nid` has acted; held, it may be dragged. Not the finished agents' heading,
        which has no window, nor in a terminal that loses releases, where every click would pick its row up."""
        at = self.on_desk(ev)
        if at is not None and nid != "finished" and not self.__dict__.get("whole_clicks"):
            self.doc_drag = {"pane": self.proc_wid(nid), "nid": nid, "x": at[0], "y": at[1], "moved": False, "split": False,
                             "level": "row", "was": was, "out": False, "edge": at[1] < BAR_ROWS, "band": at[1] < TOP_ROWS}

    def row_back(self, d: dict) -> None:
        """Every window as it was before the press on the row held."""
        desk, was = self.desk(), d["was"]
        desk.drag = desk.hover = desk.fly = desk.assist = None
        if d["pane"] in (self.__dict__.get("_procs") or {}) and d["pane"] not in was["procs"]:
            self.close_proc(d["pane"])
        for wid, (rec, focus) in was["procs"].items():
            if wid in (self.__dict__.get("_procs") or {}):
                self._procs[wid].update(rec)
                self._procs[wid]["z"]["focus"] = focus
        desk._restore(copy.deepcopy(was["snap"]))
        desk.undo, desk.mins, desk.active, desk.dirty = list(was["undo"]), dict(was["mins"]), was["active"], True
        self._undo_kinds, self._recent = list(was["kinds"]), list(was["recent"])
        self._show = [n for n in self.__dict__.get("_show") or [] if n != d["pane"]]
        if was["boxes"] and (g := self.doc_grid()) is not None:   # (the boxes ask for the room they had, not for what
            g.layout(was["boxes"])                            # they were given meanwhile: doc_mins)
        desk._touch()
        d["out"] = False

    def on_tree(self, x: int, y: int, but=None) -> bool:
        """Whether the process tree is what shows at a workspace cell (`but`: a window not counted, the one dragged)."""
        desk = self.desk()
        for w in reversed(desk.view):
            l, t, ww, hh = w.rect
            if w is not but and l <= x < l + ww and t <= y < t + hh:
                return (desk.member_at(x, y) if w.docked else w.on) == self.TREE
        return False

    def row_pull(self, d: dict, x: int, y: int) -> bool:
        """The row held follows the pointer: off the tree its process's window does; on it nothing is out."""
        desk = self.desk()
        if d["was"]["tasks"] != self.__dict__.get("tasks"):   # another session is shown meanwhile
            self.doc_cancel()
            return True
        if not d["moved"]:
            if abs(x - d["x"]) < windows.SLIP and y == d["y"]:
                return False
            d["moved"], self._click = True, None
            self.row_back(d)
        d["edge"], d["band"] = d["edge"] and y < BAR_ROWS, d["band"] and y < TOP_ROWS
        bar = desk.bar() if desk.fly else None                # (the layouts bar lies over the tree)
        on_bar = bar is not None and bar[0] <= x < bar[0] + bar[2] and y <= bar[1] + bar[3]
        if not on_bar and self.on_tree(x, y, desk.drag["win"] if desk.drag else None):
            if d["out"]:
                self.row_back(d)
            return True
        if not d["out"]:
            d["out"] = self.row_out(d, x, y)
        else:
            desk.pull(x, y)
        if d["out"] and desk.drag is not None:
            self.focus_pane(d["pane"])
        return True

    def row_out(self, d: dict, x: int, y: int) -> bool:
        """The window of the row's process under the pointer, dragged: a new one, or the one open out of where it is.
        False: the process is no longer listed."""
        desk, wid = self.desk(), d["pane"]
        new = wid not in (self.__dict__.get("_procs") or {})
        if new and self.open_proc(d["nid"], place=None) is None:
            return False
        desk.mins.pop(wid, None)
        self._procs[wid].update(born_max=False, docked=None)
        w = desk.win_of(wid)
        loose = not new and w.free and not (w.dock or w.max) and desk.host_of(wid) in (None, wid)
        w = desk.take_out(wid)
        ww, hh = (w.free or desk._loose(w))[2:]
        if not loose:                                         # (it filled a tile or the frame: as a part torn off)
            ww, hh = min(ww, desk.W * 3 // 5), min(hh, desk.H * 3 // 5)
        ww, hh = min(desk.W, max(desk.least_w(w), ww)), min(desk.H, max(windows.MIN_H, hh))
        rect = [max(0, min(desk.W - ww, x - min(4, ww // 2))), y, ww, hh]
        d["new"] = new
        desk.hold(w, x, y, rect, copy.deepcopy(d["was"]["snap"]), d["edge"], d["band"])
        if new:                                               # (opening is no undo step: one of a dock goes back to it
            desk.drag["before"] = desk._snapshot()            # floating here)
        return True

    def row_drop(self, d: dict) -> bool:
        """The row let go: off the tree its window lands there; on it, or never moved, nothing more happens."""
        desk = self.desk()
        if d["out"] and desk.drag is not None:
            floats = d["new"] and desk.hover is None
            undo, kinds = list(desk.undo), list(self.__dict__.get("_undo_kinds") or ())
            desk.drop()
            if floats:
                desk.undo, self._undo_kinds = undo, kinds
            self.after_desk()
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
        anywhere a box goes while the other is beside them; alone there, a part is its window, which its label moves
        (label_press). Returns (hover, the rect to show)."""
        desk, p, owner = self.desk(), d["pane"], d["owner"]
        g_ = self.grid_of(owner)
        zoom = owner != self.DOC and (g_ is None or len(g_.open_panes()) < 2)
        wid = f"{self.DOC}/{p}" if owner == self.DOC else p
        if not zoom and (z := desk.zone(x, y)) is not None:
            return ("edge", z), [0, 0, desk.W, desk.H] if z == "max" else desk.place_with(windows.Win([wid]), desk.edge(z, windows.Win([wid]))[0])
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
        if (dz := desk.dock_zone(x, y, w if home else None)) is not None and self.stays_home(p, dz[0]):
            return None, None
        if dz is not None and \
                (rect := desk.preview_dock(wid, *dz)) is not None:
            return ("dock", *dz), rect
        return ("float",), self.loose_rect(p, x, y)

    def stays_home(self, p: str, onto: str) -> bool:
        """Whether `p` is the only box of the session's window and `onto` is in that window's group: docked there it would
        stand beside its own empty window, and go home (dock_home), so it does not leave."""
        host = self.desk().host_of(onto)
        return host is not None and host == self.desk().host_of(self.DOC) \
            and [b for b in self.doc_panes() if b not in self.shut()] == [p]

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
            hover, rect = ("edge", z), [0, 0, desk.W, desk.H] if z == "max" else desk.place_with(windows.Win([m]), desk.edge(z, windows.Win([m]))[0])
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
        if d["level"] == "row":
            return self.row_drop(d)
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
            with self.one_undo():
                desk.dock(m, *hover[1:], before=d["before"])
                if self.dock_home(m):
                    return True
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
        if home is None and self.proc_of(p) is None and (p in self.order or p == "deploys"):
            home = self.DOC                       # (a box on another page of the session's window)
        if home is None:
            return False
        wid = f"{self.DOC}/{p}" if home == self.DOC else p
        parts = self.__dict__.setdefault("_parts", {})
        g = self.grid_of(home)
        if wid in parts or (home != self.DOC and (g is None or len(g.open_panes()) < 2 or p not in g.open_panes())):
            return False
        if hover[0] == "dock" and self.stays_home(p, hover[1]):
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

    def no_boxes(self) -> bool:
        """Whether the session's window shows no box while one of its boxes is in a window of its own: Enter or a
        double-click there puts them back."""
        g = self.doc_grid()
        return g is not None and self.NO_BOX in g.panes and self.proc_standing() is None and bool(self.boxes_out())

    def boxes_out(self) -> list[str]:
        """The windows on screen that hold a box pulled out of the session's window."""
        return [w for w in self.part_windows() if w.startswith(self.DOC + "/")]

    def put_back(self, *wids: str) -> str:
        """Parts pulled out, back in the window they came from (the other windows stay where they are): what was done.
        One undo step."""
        parts = self.__dict__.get("_parts") or {}
        wids = [w for w in wids if w in parts]
        if not wids:
            return "nothing to put back"
        desk, last = self.desk(), wids[-1]
        p, owner = self.part_of(last), self.proc_of(last)
        before = (*self.pane_undo(owner=owner), self.parts_now())
        with self.one_undo():
            desk.remember(desk._snapshot())
            for wid in wids:
                self.close_part(wid, home=True)
                desk.leave_group(wid)             # (docked somewhere: that place is not kept)
            self.panes_changed(before)
        self.focus_pane(p)
        return "put back"

    def dock_home(self, wid: str) -> str:
        """A window just docked (`wid`) that brought a box into the group of its session's window, which has no box left
        (the box dropped there, or the session's window dropped on it): back in that window, never beside an empty
        page. What was done, "": it stays as it is docked."""
        desk = self.desk()
        host = desk.host_of(self.DOC)
        if host is None or desk.host_of(wid) != host or not self.no_boxes():
            return ""
        beside = [w for w in self.boxes_out() if desk.host_of(w) == host]
        return self.put_back(*beside) if beside else ""

    def drop_rect(self) -> list | None:
        """Where a drop puts the window dragged (Desk.preview): a box and its session's window with none left go home to
        each other (dock_home), so there the frost is that window whole."""
        desk = self.desk()
        rect, hover = desk.preview(), desk.hover
        if rect is None or not isinstance(hover, tuple) or hover[0] != "dock" or not self.no_boxes():
            return rect
        w, onto = desk.drag["win"], desk.win_of(hover[1])
        both = (*w.panes, *w.members, *onto.panes, *onto.members) if onto is not None else ()
        if self.DOC not in both or not any(b in both for b in self.boxes_out()):
            return rect
        return desk.home_rect(onto) if self.DOC in (*w.panes, *w.members) else list(onto.rect)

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
        if d["level"] == "row":
            if d["out"]:
                self.row_back(d)
            return d["moved"]                     # (only pressed: a click, done already)
        if d["level"] == "member":
            self.desk().group_cancel()
            return True
        g = self.grid_of(d["owner"])
        if d["split"] and g is not None:
            g.cancel()
            self._grid_rev = self.__dict__.get("_grid_rev", 0) + 1
        return True
