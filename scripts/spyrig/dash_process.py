"""Process windows (redesign phase 2): one window per process,
its listing over its details, opened maximized by zoom; restored, it is a window like any other.
("clicking a process in the tree closes tree, it should just show that process list of output"), superseding
while the process tree is on screen: a drill-in (drill) shows the window beside the tree, standing in for the boxes
(proc_beside); Esc brings the boxes back, z maximizes it and Esc puts it back beside the tree. With the tree closed,
minimized or too narrow it opens maximized as before. Their listing and details panes and their search.
One of the two may be out in a window of its own (proc_out): opening a line brings the details out (open_details)."""
from __future__ import annotations

import textwrap
from rich.text import Text
from rich import box
from spyrig import panes
from spyrig import windows
from spyrig.common import one_line
from spyrig.theme import as_border, MD, WRAP_CONSOLE, md_block, state_icon
from spyrig.render import FRAME_CACHE_ON, GaugePanel
from spyrig.keyboard import TEXT_ENTRY
from spyrig.lists import (
    follow_view, range_note, footer, find_matches, light_found, seek_match, find_count, scrollbar, match_dx, hcut,
    Search, scroll_delta, scroll_key)


class ProcessMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # A process window is a Desk window `proc:<sid>:<nid>` (sid: the session's folder name, nid: the process's node id:
    # the same node id is in every session, and a session switched away from keeps its process windows, parked), its
    # parts `<wid>/list` and `<wid>/detail`, laid out by a grid of its own (has_parts, grid_of). `_procs` {wid: {"nid",
    # "tasks" (its session), "z" (its listing's and details' state, as zoom's was), "grid", "born_max" (opened maximized
    # by zoom and not restored since: Esc and z close it), "rect" (where it floats when restored), "last" (the last
    # node drawn: a process no longer listed keeps its window)}}. The split of a new one is the one saved for zoom
    # (a.windows["zoom"], its parts named zoom:list and zoom:detail there).
    PROC = "proc:"
    PROC_PARTS = ("list", "detail")
    PROC_KEEP = 24   # windows of sessions switched away from kept, at most (the oldest forgotten first)
    # the keys a process window leaves to the main view's own (the dialogs, the settings, the session's commands)
    PROC_PASS = frozenset(("m", "H", "L", "o", ",", "i", "s", "w", "Z", "!", "a", "u", "`", "[", "]", "{", "}", " ", "r",
                           "e", "y", "t", "T", "v", "g", "f"))

    def proc_wid(self, nid: str) -> str:
        """The window of process `nid` of this session."""
        tasks = self.__dict__.get("tasks")
        return f"{self.PROC}{tasks.parent.name if tasks is not None else ''}:{nid}"

    def proc_of(self, wid) -> str | None:
        """The process window an id is (or a part of), None: none."""
        procs = self.__dict__.get("_procs")
        if not procs or not isinstance(wid, str) or not wid.startswith(self.PROC):
            return None
        if wid in procs:
            return wid
        head, _, tail = wid.rpartition("/")
        return head if tail in self.PROC_PARTS and head in procs else None

    def proc_part(self, p) -> str | None:
        """"list" or "detail" for a part of a process window, else None."""
        wid = self.proc_of(p)
        return p.rpartition("/")[2] if wid is not None and p != wid else None

    def proc_out(self, wid) -> str | None:
        """The part of a process window that is out in a window of its own (its listing or its details: the other one
        stays in the process window), None: both are at home (or closed there)."""
        return next((p for k in self.PROC_PARTS if self.part_window(p := f"{wid}/{k}") == p), None)

    def proc_alone(self, wid) -> bool:
        """Whether a process window has one part in it (its details closed, or either part pulled out)."""
        g = self.grid_of(wid)
        return g is None or len(g.open_panes()) < 2

    def proc_part_rows(self, wid) -> list[dict]:
        """A process window's parts at home in it, as window_rows has a group's members ("member": the window): its
        listing and its details, each closed, min (collapsed there, or the window minimized), max or auto. (Details
        closed while they were in a window of their own are listed as that window: window_rows.)"""
        g, w = self.grid_of(wid), self.desk().win_of(wid)
        if g is None:
            return []
        state = lambda p: "closed" if p in g.closed else "min" if (w is not None and w.min) or p in g.collapsed \
            else "max" if g.max == p else "auto"
        return [{"panes": [p], "on": p, "state": state(p), "member": wid}
                for p in g.panes if self.part_window(p) is None and p not in (self.__dict__.get("_part_shut") or {})]

    def proc_maxed(self, wid) -> bool:
        """Whether process window `wid` is maximized (as zoom opens it, or docked and maximized alone)."""
        w = self.desk().win_of(wid) if wid is not None else None
        return w is not None and bool(w.max)

    def proc_windows(self) -> list[str]:
        """This session's process windows (those of a session switched away from are parked: not drawn, not listed)."""
        tasks = self.__dict__.get("tasks")
        return [w for w, r in (self.__dict__.get("_procs") or {}).items() if r["tasks"] == tasks]

    def proc_node(self, wid: str):
        """The node a process window shows: its process as listed now (before the / filter), else the last drawn."""
        rec = self._procs[wid]
        n = (self.__dict__.get("_ns_all") or self.__dict__.get("_ns") or {}).get(rec["nid"])
        if n is not None:
            rec["last"] = n
        return n if n is not None else rec["last"]

    def proc_listed(self, wid: str) -> bool:
        rec = self._procs[wid]
        return rec["nid"] in (self.__dict__.get("_ns_all") or self.__dict__.get("_ns") or {})

    def proc_grid(self, wid: str) -> "panes.Grid":
        """A new process window's parts: the listing over the details, split as zoom's was saved."""
        lst, det = f"{wid}/list", f"{wid}/detail"
        g = panes.Grid({det: self.PANE_MIN, lst: self.PANE_MIN},
                       {"narrow": (0, {"col": [(lst, 11), (det, 9)]}), "wide": (110, {"col": [(lst, 11), (det, 9)]})},
                       shared=True)
        g.from_json(panes.renamed(self.saved_panes("zoom").get("panes"), {"zoom:list": lst, "zoom:detail": det}))
        g.open(lst)   # (saved closed while it was pulled out of its window: it is not closed in a new one, and one
        return g      # saved pulled out is found home by open_saved_windows, which pulls it out again)

    def proc_rect(self) -> tuple:
        """Where a new process window floats when it is restored: centered, four fifths of the workspace, each one more
        open a little lower and to the right (wrapping)."""
        desk = self.desk()
        W, H = desk.W, desk.H
        w, h = max(windows.MIN_W, W * 4 // 5), max(windows.MIN_H, H * 4 // 5)
        k = len(self.proc_windows()) % 5
        return (max(0, (W - w) // 2 + 2 * k), max(0, (H - h) // 2 + k), min(w, W), min(h, H))

    # Every drill-in comes here: Enter / z in the tree or on a box, a second click on a tree row or a double-click on one, a click on
    # a line in a grid box, a double-click on a box or on its label, Process > Zoom, info's Enter, the waiting list's
    # jump from a process window.
    def drill(self, nid: str, line: int | None = None) -> str | None:
        """A drill-in on process `nid` (`line`: the listing's cursor on that line; the keys go to the listing): with the
        process tree on screen, its process window beside the tree, standing in for the boxes (proc_beside); else
        maximized (open_proc), as before the tree was a window. The finished agents' box has no window of its own: the
        process tree shows instead (their rows are there). Returns the window's id, None: none opened."""
        if nid == "finished":
            self.show_sidebar()
            return None
        if self.tree_beside():
            return self.proc_beside(nid, line)
        return self.open_proc(nid, line)


    # with the tree on screen a drill-in shows the process's window in the boxes' place (it stands in for the session's
    # window in its group, Desk.stand_in, design tree-drill §3.4 (c)), the tree where it is. rec["beside"] while it stands
    # in: {"born": opened by the drill (Esc closes it), "was": where it was before (Esc puts it back there), "from": the
    # window that had the keys (Esc gives them back)}. Supersedes, while the tree is on screen, the earlier "zoom =
    # maximize a process window"; with the tree closed, minimized or given way a drill-in maximizes as before.
    def tree_beside(self) -> bool:
        """Whether a drill-in shows the process beside the tree: the tree is on screen (open, not minimized, with room:
        side_shown) and not wholly behind a window in front of it (a maximized one)."""
        if not self.side_shown():
            return False
        desk = self.desk()
        w = desk.win_of(self.TREE)
        if w is None or w not in desk.view:
            return w is None or w.default            # (opened since the last frame: it docks at the next)
        r = desk.member_rects.get(self.TREE) or tuple(w.rect)
        x, y, ww, hh = r
        later = desk.view[desk.view.index(w) + 1:]
        return not any(v.rect[0] <= x and v.rect[1] <= y and v.rect[0] + v.rect[2] >= x + ww and v.rect[1] + v.rect[3] >= y + hh
                       for v in later)

    def proc_standing(self, mine: bool = True) -> str | None:
        """The process window standing in for the boxes (beside the tree): this session's (mine=False: any session's,
        one parked with its session too), None: none."""
        procs = self.__dict__.get("_procs")
        rec = procs.get(self.desk().stand_in_for(self.DOC)) if procs else None
        if rec is None or (mine and rec["tasks"] != self.__dict__.get("tasks")):
            return None
        return self.desk().stand_in_for(self.DOC)

    def proc_beside(self, nid: str, line: int | None = None) -> str | None:
        """Process `nid`'s window in the boxes' place, beside the tree, with the keys (its listing; `line`: its cursor
        on that line): a new one is born there; one open elsewhere is moved in (Esc puts it back); one standing in
        already for another process gives way (closed if born there, else back where it was). No undo step (as zoom).
        Not possible (the dock refused): maximized instead (open_proc)."""
        ns = self.__dict__.get("_ns_all") or self.__dict__.get("_ns") or {}
        if nid not in ns or nid == "finished":
            return None
        wid, desk = self.proc_wid(nid), self.desk()
        procs = self.__dict__.setdefault("_procs", {})
        old, came = self.proc_standing(), self.front_window()
        came = "" if came == wid else came       # (v in it maximized: Esc gives the boxes the keys)
        other = self.proc_standing(mine=False)
        if other is not None and other != old:   # another session's, parked: a window of its own when it is back
            desk.stand_out(self.DOC, procs[other]["rect"])
            procs[other].pop("beside", None)
        if old is not None and old != wid:
            came = procs[old].get("beside", {}).get("from", came)
            self.proc_unstand(old, keys=False)
        rec = procs.get(wid)
        if old != wid:
            if rec is None:
                rec = procs[wid] = {"nid": nid, "tasks": self.__dict__.get("tasks"), "grid": self.proc_grid(wid),
                                    "z": dict(cursor=None, top=0, follow=True, focus="list", dscroll=0,
                                              total=len(getattr(ns[nid], "lines", None) or ())),
                                    "born_max": False, "rect": self.proc_rect(), "last": ns[nid], "docked": None}
                desk.add(wid, rec["rect"])
                born, was = True, None
            else:
                born, was = self.proc_was(wid)
            desk.mins[wid] = self.BOX_MIN
            if not desk.stand_in(wid, self.DOC):
                desk.mins.pop(wid, None)
                if born:
                    self.close_proc(wid)
                elif was is not None:
                    self.proc_return(wid, was)
                return self.open_proc(nid, line)
            rec.update(born_max=False, docked=None, beside={"born": born, "was": was, "from": came})
        if line is not None:
            n = ns[nid]
            rec["z"].update(cursor=line, follow=line >= max(0, len(n.lines) - 1), dscroll=0)
        rec["z"]["focus"] = "list"
        self.sel = nid
        desk.raise_(wid)
        self.front(wid)
        return wid

    # (Q1 = yes, follow): "once a process is shown beside the tree, a click on another row (and ↑↓)
    # shows that process at once; before any drill-in a first click still only selects and brings the box forward"
    def proc_follow(self) -> str | None:
        """The tree's selection moved (a click on a row, ↑↓ and the other moves, the wheel over it) while a process is
        shown beside it: the selected process is shown there instead, the keys staying where they are (the tree).
        Nothing while none is shown beside it, or for a row with no window of its own (the finished agents). Returns
        the window shown beside the tree, None: none changed."""
        wid = self.proc_standing()
        if wid is None or self._procs[wid]["nid"] == getattr(self, "sel", None) or not self.tree_beside():
            return None
        tree = self.front_window() == self.TREE
        got = self.proc_beside(self.sel)
        if got is not None and tree:
            self.side_focus = True
        return got

    def proc_was(self, wid: str) -> tuple:
        """A process window open already, about to stand in: (born there: Esc closes it, where it was: what
        proc_return puts back). Shown first (a minimized one restored); one docked into a group leaves it (where it was
        kept, as zoom keeps it); one maximized by zoom (born so) closes on Esc as before."""
        desk, rec = self.desk(), self._procs[wid]
        w = desk.win_of(wid)
        if w is None or w.min:
            desk.activate(wid)
            w = desk.win_of(wid)
        if rec.get("docked"):                    # lifted out of a group by zoom: that place
            return False, {"place": rec["docked"]}
        if rec.get("born_max") and w is not None and w.max:
            w.max = False
            return True, None
        host = desk.host_of(wid)
        if host is not None and host != wid:
            place = desk.lift(wid, rec["rect"])
            if place is not None:
                desk.win_of(wid).max = False
                return False, {"place": place}
        if w is None:
            return False, None
        was = {"free": list(w.free) if w.free else None, "dock": w.dock, "max": w.max}
        w.max = False
        return False, was

    def proc_return(self, wid: str, was: dict) -> None:
        """A process window back where it was before it stood in (proc_was): docked into its group again, or its own
        place (floating, at an edge, maximized)."""
        desk = self.desk()
        if "place" in was:
            if not desk.put_back(wid, was["place"]):
                w = desk.win_of(wid)
                if w is not None:
                    w.dock, w.max = None, False
            return
        w = desk.win_of(wid)
        if w is None:
            return
        if was.get("free"):
            w.free = desk.fit(was["free"])
        w.dock, w.max = (tuple(was["dock"]) if was.get("dock") else None), bool(was.get("max"))
        desk._touch()

    def proc_unstand(self, wid: str, keys: bool = True) -> None:
        """The process standing in for the boxes leaves (Esc's last step there, another process shown beside the tree,
        a box chosen in the window list): the boxes come back at the same tree width; the window closes when the drill
        opened it, else goes back where it was. `keys`: they go back to where the drill came from (the tree or the
        boxes)."""
        desk, rec = self.desk(), self._procs[wid]
        b = rec.pop("beside", None) or {}
        desk.mins.pop(wid, None)
        if desk.stand_in_for(self.DOC) == wid:
            desk.stand_out(self.DOC, rec["rect"])
        if b.get("born", True):
            self.close_proc(wid)
        else:
            if b.get("was") is not None:
                self.proc_return(wid, b["was"])
            self.give_back(wid)
        came = b.get("from")
        if not keys or came is None:
            return
        if came == self.TREE:
            if self.side_shown():
                self.side_focus = True
        elif not came or came in self.open_overlays() or self.proc_of(came) == came:
            self.front(came)

    def open_proc(self, nid: str, line: int | None = None, place: str = "max") -> str | None:
        """Zoom: process `nid`'s window, maximized (place "max"; None: as it is), in front with the keys. A new one is
        no undo step (as a dialog opened); one there already is shown (a minimized one back) and maximized, and then Esc
        and z put it back where it was. `line`: the listing's cursor on that line. The selection follows it. Returns
        the window's id, None for a process not listed (or "finished", which has no lines of its own)."""
        ns = self.__dict__.get("_ns_all") or self.__dict__.get("_ns") or {}
        if nid not in ns or nid == "finished":
            return None
        wid, desk = self.proc_wid(nid), self.desk()
        procs = self.__dict__.setdefault("_procs", {})
        rec = procs.get(wid)
        if rec is None:
            self.choose_part(wid, False)   # (a window opened: the window commands act on it)
            rec = procs[wid] = {"nid": nid, "tasks": self.__dict__.get("tasks"), "grid": self.proc_grid(wid),
                                "z": dict(cursor=None, top=0, follow=True, focus="list", dscroll=0, total=len(getattr(ns[nid], "lines", None) or ())),
                                "born_max": place == "max", "rect": self.proc_rect(), "last": ns[nid], "docked": None}
            w = desk.add(wid, rec["rect"])
            if place == "max":
                w.max = True
                desk._touch()
        else:
            w = desk.win_of(wid)
            if w is None or w.min:
                desk.activate(wid)
                w = desk.win_of(wid)
            if place == "max" and self.proc_lift(wid):
                pass                     # docked into another window: maximized alone, Esc and z dock it back
            elif place == "max" and w is not None and not w.max:
                desk.command("x", wid)
                rec["born_max"] = False
            desk.raise_(wid)
        if line is not None:
            n = ns[nid]
            rec["z"].update(cursor=line, follow=line >= max(0, len(n.lines) - 1), dscroll=0, focus="list")
        self.sel = nid
        self.front(wid)
        return wid

    def close_proc(self, wid: str) -> None:
        """A process window closed (✕, q, W w, Esc's last step on a zoomed or floating one): it goes, and every undo
        step forgets it; the keys go back to the window that had them before."""
        rec = (self.__dict__.get("_procs") or {}).pop(wid, None)
        if rec is None:
            return
        z = rec["z"]
        if any(s is not None and s.typing for s in (z.get("search"), z.get("find"))):
            TEXT_ENTRY.clear()
        self.desk().forget(wid)
        rec_ = self.__dict__.get("_recent") or []
        parts = [f"{wid}/{k}" for k in self.PROC_PARTS]
        for p in parts:                          # its listing or its details pulled out: that window goes with it
            for kept in ("_parts", "_part_rects", "_part_shut"):   # (forgotten even when close_part took it off _parts)
                (self.__dict__.get(kept) or {}).pop(p, None)
            for step in self.__dict__.get("_pane_undos") or ():   # (nor does an undo bring it back)
                for kept in step[4] if len(step) > 4 else ():
                    kept.pop(p, None)
            self.desk().forget(p)
        for n in (wid, *parts):
            if n in rec_:
                rec_.remove(n)
        (self.__dict__.get("_proc_titles") or {}).pop(wid, None)

    def park_procs(self) -> None:
        """A session switched to (load): the other sessions' process windows wait, parked, as they are (the Desk keeps
        their windows while they are not named), for that session to be shown again; past PROC_KEEP of them, the
        oldest are forgotten."""
        tasks = self.__dict__.get("tasks")
        parked = [w for w, r in (self.__dict__.get("_procs") or {}).items() if r["tasks"] != tasks]
        for wid in parked[:max(0, len(parked) - self.PROC_KEEP)]:
            self.close_proc(wid)

    def proc_floating(self, w) -> bool:
        """A process window alone in its window, floating (no edge, no group, no stack)."""
        return w is not None and len(w.panes) == 1 and not w.members and w.dock is None and not w.max

    def proc_back(self, wid: str) -> None:
        """Esc's last step in a process window (the dialogs' rule, plan-v2 §7): beside the tree (standing in for the
        boxes), it leaves them their place (proc_unstand); maximized by zoom, it closes; maximized from a window, it is
        put back (restored); floating, it closes; placed (at an edge, tiled, in a stack or a group), it gives the keys
        back and stays."""
        desk, rec = self.desk(), self._procs[wid]
        w = desk.win_of(wid)
        if self.proc_standing() == wid:          # beside the tree: the boxes back (closed when the drill opened it)
            self.proc_unstand(wid)
        elif w is not None and w.max and rec.get("docked"):
            self.proc_put_back(wid)
        elif w is None or (w.max and rec["born_max"]) or self.proc_floating(w):
            self.close_proc(wid)
        elif w.max:
            self.flash(desk.command("x", wid) or "")
            self.after_desk()
        else:
            self.give_back(wid)

    # zoom on a docked process window maximizes it alone; Esc puts it back docked
    def proc_lift(self, wid: str) -> bool:
        """Zoom on a process window docked into another window (a member of a group): out of the group, maximized
        alone over the frame; where it was is kept (rec["docked"]) so that Esc and z dock it back the same (host,
        side, size). W x and Ctrl+↑ on a member keep the group's behavior: only zoom's ways in come here. False: not
        a member."""
        rec = self._procs[wid]
        place = self.desk().lift(wid, rec["rect"])
        if place is None:
            return False
        rec.update(docked=place, born_max=False)
        self.after_desk()
        return True

    def proc_put_back(self, wid: str) -> None:
        """Back from a zoom on a docked process window: docked where it was (Desk.put_back); its host gone or the dock
        refused, a normal window instead."""
        desk, rec = self.desk(), self._procs[wid]
        place, rec["docked"] = rec["docked"], None
        if not desk.put_back(wid, place):
            self.flash(desk.command("x", wid) or "")
        self.after_desk()

    def proc_zoom(self, wid: str) -> None:
        """z in a process window: maximized, back as Esc goes (closed when zoom opened it, else restored); not,
        maximized."""
        desk, rec = self.desk(), self._procs[wid]
        w = desk.win_of(wid)
        if self.proc_lift(wid):
            pass                         # docked into another window: maximized alone
        elif w is not None and w.max:
            self.proc_back(wid)
        elif w is not None:
            desk.command("x", wid)
            rec["born_max"] = False
            self.after_desk()

    def open_details(self, wid: str) -> None:
        """A line of process window `wid` opened (Enter, a double-click or Process > Zoom on it, or on the docked
        details): its details come out of the window as a window of their own, with the keys, and follow the listing's
        cursor there; out already, they come forward; closed while out, they open where they were. With the listing out
        the details are alone in the process window already: that one comes forward. One undo step (W z docks them back)."""
        rec, det = self._procs[wid], f"{wid}/detail"
        n = self.proc_node(wid)
        if n is None or not self.list_cursor(n, rec["z"]):
            return                               # no line to open
        out, g = self.proc_out(wid), rec["grid"]
        if out == det or det in (self.__dict__.get("_part_shut") or {}):
            self.show_pane(det)
            return
        if out is not None:
            self.desk().activate(wid)
            self.focus_pane(det)
            return
        before = self.pane_undo(owner=wid)
        g.open(det)                              # (closed in its window: open, to be pulled out)
        self.tear_off(det, ("float",), self.details_rect(wid), before)

    def details_rect(self, wid: str) -> list:
        """Where details brought out by a line float: at the right of their process window, three fifths of its width,
        in the half of it the line opened is not in (the listing fills the window once they are out)."""
        g, z = self.grid_of(wid), self._procs[wid]["z"]
        x, y, w, h = g.area
        rows = z.get("idx")
        listed, at = (z.get("total", 0), z["cursor"]) if rows is None else (len(rows), rows.index(z["cursor"]))
        lead = z.get("lead", 0)
        room = max(1, h - 2 - lead)
        top = max(0, min(z["top"], listed - room))
        ww = max(windows.MIN_W, w * 3 // 5, min(self.desk().W - 4, 44))   # (44: for their title)
        hh = max(windows.MIN_H, h * 2 // 5)
        low = 1 + lead + at - top < h // 2       # the line in the upper half: the details in the lower one
        return self.desk().fit([x + w - ww - 2, y + h - hh - 1 if low else y + 1 + min(lead, h // 2 - hh), ww, hh])

    def procs_restored(self) -> None:
        """After a change of the windows (the Desk's on_change): a process window not maximized now was restored (its ❐,
        W x, a double-click on its title, a drag, W r), so Esc and z no longer close it but put it back. owner
        ❐ makes it a normal window; Esc, z and ✕ are the ways back."""
        desk = self.desk()
        for wid, rec in (self.__dict__.get("_procs") or {}).items():
            if rec["born_max"] or rec.get("docked"):
                w = desk.win_of(wid)
                if w is not None and not w.max:
                    rec["born_max"] = False
                    rec["docked"] = None   # (lifted out of a group: ❐ makes it a normal floating window, undocked)
                    if rec.pop("beside", None) is not None and self.proc_standing() != wid:
                        desk.mins.pop(wid, None)   # (it stood in beside the tree: a window of its own now)

    def proc_key(self, wid: str, k) -> bool | None:
        """A key for the process window with the keys: its listing's and its details' (as zoom's were), Esc back
        (proc_back), z (proc_zoom), Enter opens the line (open_details), q closes it (plan-v2 §5.3: q quits only
        from the session's window). In its details' own window z, q and Esc are that window's: maximized or restored,
        closed, the keys back to the listing. None: a key it leaves to the main view (PROC_PASS: the dialogs, the settings, the
        session's commands), which acts on its process (the selection follows it)."""
        rec = self._procs[wid]
        z = rec["z"]
        out = self.proc_out(wid)                 # its listing or its details pulled out: which of the two has the keys
        if out is not None:
            z["focus"] = self.proc_part(self.proc_focus(wid))
        det = out if out is not None and self.proc_part(out) == z["focus"] == "detail" else None   # the details' window
        if k in ("[", "]") and self.find_kept(z):
            return self.text_search_key(z, k) or True    # ] / [ step through the details' matches (else: sessions)
        if k in self.PROC_PASS:
            return None
        if k in ("q", "Q"):
            self.close_part(det) if det is not None else self.close_proc(wid)
            return True
        if self.text_search_key(z, k):                    # a kept search's Esc clears it; a kept find's Enter goes on
            return True
        sk = scroll_key(k)
        detail = det is not None or z["focus"] == "detail" and f"{wid}/detail" not in rec["grid"].closed
        if k == "esc" and det is not None:
            w = self.desk().win_of(wid)          # back to the listing (the process window minimized: to the window before)
            self.give_back(det) if w is None or w.min else self.focus_pane(f"{wid}/list")
        elif k == "esc" and out is not None and self.proc_part(out) == "list":
            self.give_back(out if z["focus"] == "list" else wid)   # (two windows: each gives the keys back)
        elif k == "esc" and detail:
            z["focus"] = "list"   # Esc steps back one level: the details → the listing (as info's details)
        elif k == "esc":
            self.proc_back(wid)
        elif k == "enter":
            self.open_details(wid)
        elif k == "z" and det is not None:
            self.flash(self.desk().command("x", det) or "")
            self.after_desk()
        elif k == "z":
            self.proc_zoom(wid)
        elif k in ("next", "prev"):   # Tab's ring: listing → details → the next window (beside the tree: the tree
            self.focus_step(back=k == "prev")   # first, focus_ring)
        elif detail:   # the details scroll: a line, a page, Home / End their top and bottom
            if sk in ("left", "right"):
                self.hscroll(z, sk)   # unwrapped: sideways
            elif (step := scroll_delta(sk, z.get("droom", 10), z.get("dtotal", 0) or 10 ** 6)) is not None:
                z["dscroll"] = max(0, z["dscroll"] + step)
        elif sk in ("up", "down", "pgup", "pgdn"):   # the cursor: a line or a page (the lines in view less one)
            self.line_step(z, scroll_delta(sk, z.get("room", 15), z.get("total", 0)))   # on the last line: follow again
        elif sk == "home":
            rows = z.get("idx")
            z.update(follow=False, cursor=rows[0] if rows else 0, top=0, dscroll=0)
        elif sk == "end":                    # the newest line: following new lines again
            z.update(follow=True, dscroll=0)
        return True

    def front_proc(self) -> str | None:
        """The process window with the keys (its listing or its details, pulled out into a window of its own, having them
        too: their keys are the process window's), None: none has them."""
        fw = self.front_window()
        if fw and self.part_of(fw) is not None and (pw := self.proc_of(fw)) is not None:
            return pw
        return fw if fw and self.proc_of(fw) == fw else None

    def proc_focus(self, wid: str) -> str:
        """The part of a process window that has its keys (one pulled out: that one while its own window has them, else
        the one at home)."""
        rec = self._procs[wid]
        det, lst = f"{wid}/detail", f"{wid}/list"
        if (out := self.proc_out(wid)) is not None:
            home = det if out == lst else lst
            return out if self.front_window() == out or home in rec["grid"].closed else home
        return det if rec["z"].get("focus") == "detail" and det not in rec["grid"].closed else lst

    def draw_proc(self, p: str, w: int, h: int):
        """What draws a part of a process window, w x h cells."""
        wid = self.proc_of(p)
        rec = self._procs[wid]
        n = self.proc_node(wid)
        if n is None:
            return GaugePanel(Text(" no longer listed", style=self.th["dim"]), border_style=self.frame(self.th["dim"]),
                              box=getattr(box, self.th["box"]), style=self.base)
        if self.proc_out(wid) is not None:       # two windows: the one with the keys is drawn so
            rec["z"]["focus"] = self.proc_part(self.proc_focus(wid))
        if self.proc_part(p) == "list":
            return self.proc_list(n, w, h, rec["z"], wid)
        return self.proc_detail(n, w, h, rec["z"], wid)

    def proc_title(self, wid: str) -> tuple:
        """A process window's title line, as doc_title's: (title, forms, lit). The process's mark and name (reversed
        while the window has the keys; "no longer listed" after it, once its process is not), and its gauge forms,
        lit as the session's for a question or a permission."""
        th, n, rec = self.th, self.proc_node(wid), self._procs[wid]
        keys = self.front_window() == wid
        listed = self.proc_listed(wid)
        got = lit = None
        if n is not None:
            got = self.top_forms(n) if getattr(self, "gauge_at", "top") == "top" else self.badge_forms(n)
            if got and (n.state == "asking" or n.perm):
                keys_ = [self.ask_key() if n.state == "asking" else n.perm_key]
                lit = self.wait_style(keys_, th["warn"]) if n.perm or self.attn_level() != "off" else None
        mark = (self.spin_mark(n) or state_icon(n.state, self.icon_set(), n.kind)) if n is not None else ""
        name = n.title if n is not None else rec["nid"]
        key = (self.theme, id(th), mark, name, keys, listed, id(got))
        memo = self.__dict__.setdefault("_proc_titles", {})
        m = memo.get(wid) if FRAME_CACHE_ON else None
        if m is not None and m[0] == key and m[1] is got:
            return (*m[2], lit)
        name = one_line(name, 80)
        title = Text(f" {mark} {name} " if mark else f" {name} ", style=("reverse " if keys else "") + th["title"])
        if not listed:
            title = Text.assemble(title, (" no longer listed ", th["dim"]))
        forms = list(got or ())
        memo[wid] = (key, got, (title, forms))
        return title, forms, lit

    # ---------- its listing and details ----------
    def list_cursor(self, n: Node, z: dict) -> list:
        """The lines a listing lists, by index (every one, or those its / search leaves), its cursor (`z`) put on one of
        them: on the newest while it follows, else kept on its line as lines are trimmed off the front."""
        body = n.lines
        details = n.details if len(n.details) == len(body) else [l.plain for l in body]
        total = z["total"] = len(body)
        # Lines trimmed off the front shift every index: keep a parked cursor (and the view)
        # on the same line rather than letting new output slide the text under it.
        if z.get("node") == n.id and not z["follow"] and z["cursor"] is not None:
            shift = n.base - z.get("base", n.base)
            z["cursor"] -= shift
            z["top"] = max(0, z["top"] - shift)
        z["node"], z["base"] = n.id, n.base
        # the lines listed: every line, or those the / search leaves (z["idx"]: their indexes; z["top"] then counts
        # listed lines, not all of them); the cursor is always a listed line's index
        search = z.get("search")
        rows = list(range(total))
        if search is not None and search.kept:
            rows = [i for i in rows if search.matches(f"{body[i].plain}\n{details[i]}")]
        z["idx"] = rows if search is not None and search.kept else None
        if z["follow"] or z["cursor"] is None:
            z["cursor"] = rows[-1] if rows else total - 1
        z["cursor"] = max(0, min(z["cursor"], total - 1))
        if rows and z["cursor"] not in rows:   # the nearest listed line at or after it, else the last
            z["cursor"] = next((i for i in rows if i >= z["cursor"]), rows[-1])
        z["cur_shown"] = z["cursor"] if rows and total else None   # nothing listed: no line in the details
        return rows

    def proc_list(self, n: Node, width: int, list_h: int, z: dict, wid: str):
        """A process window's listing (zoom's lines until redesign phase 2): the search line, the lines and the cursor
        on one. `z`: the state they are drawn from (the window's); `wid`: the window, which their tags, scroll bar and
        comet carry, so a click, the wheel and a bar find that window's state."""
        rows = self.list_cursor(n, z)
        body, total, search, wtag = n.lines, len(n.lines), z.get("search"), (wid,)
        lead = 1 if search is not None and search.active else 0   # on top of the list: the search line
        head = self.listing_head(n, width - 4, list_h - 2 - lead)   # and over it, the header and its rule
        if head:
            bar_ = scrollbar(max(1, list_h - 2 - lead - len(head) - 1), len(rows), 0)
            for r in head if bar_ else ():   # (a scroll bar takes the last column of every row)
                r.truncate(width - 5, overflow="ellipsis")
            head.append(self.listing_rule(width - 4 - bool(bar_), self.th[self.role(n)]))
        lead += len(head)
        z["lead"] = lead
        room = max(1, list_h - 2 - lead)
        z["room"] = room   # PgUp / PgDn move the cursor a page
        cur = z["cursor"]
        listed = len(rows)
        at = rows.index(cur) if cur in rows else 0
        if z["follow"]:
            z["top"] = max(0, listed - room)
        z["top"] = follow_view(z["top"], at, at, room, listed)   # the view follows the cursor, a line to spare
        shown: list[Text] = []
        for i in rows[z["top"]:z["top"] + room]:
            line = self.mark(body[i], search) if search is not None and search.kept else body[i]   # matched letters
            if i == cur:
                line = self.lit(line.copy())   # one color end to end, as every list's selected row
            shown.append(line)
        if search is not None and search.active:
            noun = "line" if total == 1 else "lines"
            shown.insert(0, self.search_line(search, f"{listed} of {total} {noun}" if search.kept else ""))
            if search.kept and not rows:
                shown.append(Text("no line matches", style=self.th["dim"]))
        shown[:0] = head
        txt = Text("\n").join(shown) if shown else Text(" ")
        txt.no_wrap, txt.overflow = True, "ellipsis"
        role = self.th[self.role(n)]
        focus_list = z["focus"] == "list"
        txt = self.with_bar(txt, ("zoom", *wtag), room, listed, z["top"], as_border(role), lead)   # none beside the search line
        ud = self.ic("updown")
        where = " · ".join([range_note(z["top"], room, listed), "following" if z["follow"] else ""])
        if focus_list:
            hint = footer([f"{ud} move", "PgUp/PgDn page", "End newest", "/ search", "Tab details"],
                          "Esc clear" if search is not None and search.active else "Esc back", width - 6, where)
        else:
            hint = " · ".join(p for p in where.split(" · ") if p)
        # its window's title line names the process: the listing's label there is its own name, "listing" (docked into
        # another window, or pulled out into a window of its own, it names the process)
        own = self.part_window(f"{wid}/list") is None and self.desk().host_of(wid) in (None, wid) \
            and not self.proc_alone(wid) and self.desk().stand_in_for(self.DOC) != wid
        title = Text(" listing " if own else f" {n.title} ", style=self.th["title"])
        lst = self.overlay_box(txt, win=f"{wid}/list", rate_of=n.id,
                    title=title, title_align="left",
                    subtitle=Text(f" {hint} ", style=self.th["dim"]) if hint else None,
                    subtitle_align="right", border_style=self.frame(self.th["title"] if focus_list else as_border(role)),
                    box=getattr(box, self.th["box"]), style=self.base)
        if focus_list:   # as a tail on the line it shares, in less room: the footer's own ladder, the Esc hint last
            parts_, last_ = [f"{ud} move", "PgUp/PgDn page", "End newest", "/ search", "Tab details"], \
                "Esc clear" if search is not None and search.active else "Esc back"
            lst.fit_sub = lambda room: Text(f" {footer(parts_, last_, max(1, room - 2), where)} ", style=self.th["dim"])
        lst = self.tagged(lst, region=("zlist", z["top"], *wtag))   # a click picks the line: its row from the top border
        return lst

    def proc_detail(self, n: Node, width: int, h: int, z: dict, wid: str):
        """A process window's details: the cursor's line, in full (`z`, `wid`: as proc_list's). In a window of their own
        their title names the process too, cut short so that the line's number shows."""
        det, name = f"{wid}/detail", ""
        if self.part_window(det) == det:
            self.list_cursor(n, z)               # (drawn before their listing, or without it: on its line all the same)
            rest = f" details ·  · line {(z['cursor'] or 0) + 1}{'' if self.opt('wrap_details') else ' · no wrap'} "
            name = Text(one_line(n.title, 80))
            name.truncate(max(0, width - 16 - len(rest)), overflow="ellipsis")   # (16: the corners and - □ ✕)
            name = name.plain if len(name.plain) > 3 else ""   # (no room for a name: the line's number shows)
        cur = z["cursor"] or 0
        details = n.details if len(n.details) == len(n.lines) else [l.plain for l in n.lines]
        shown = z.get("cur_shown") is not None and cur < len(details)
        return self.detail_pane(z, n, details[cur] if shown else "", cur, h, width, z["focus"] != "list",
                                det, "Tab lines", wtag=(wid,), name=name)

    def detail_pane(self, z: dict, n: Node, detail: str, cur: int, det_h: int, width: int, focused: bool, win: str,
                    tab: str, wtag: tuple = (), name: str = ""):
        """A details pane: line `cur` of `n` in full (its figures are the listing's header), scrolled and searched by `z` (a process window's state);
        `win` names it for the comet, `tab` is its Tab hint; `wtag`: the window it is
        in, carried by its tags and bars (none: the session's); `name`: its process, named in the title of details in a
        window of their own."""
        role, ud = self.th[self.role(n)], self.ic("updown")
        wrap_w, wrap = max(20, width - 6), self.opt("wrap_details")
        lines = self.detail_lines(detail, wrap_w, wrap)
        widest = 0 if wrap else max((l.cell_len for l in lines), default=0)
        sideways = widest > wrap_w   # unwrapped and wider than the pane: ←→ scroll it, a bar along the bottom
        find = z.get("find")
        dlead = 1 if find is not None and find.active else 0   # the find line, on top of the full text
        droom = max(1, det_h - 2 - dlead - sideways)
        z["droom"], z["dtotal"] = droom, len(lines)   # PgUp / PgDn scroll it a page
        z["dw"], z["dxmax"] = wrap_w, max(0, widest - wrap_w)   # ←→ scroll it a quarter of this, up to the widest line
        matches = find_matches(find, lines)
        if z.get("dm_line") != cur:   # another line in full: its matches from its top, from its left edge
            z["dm"], z["dm_line"], z["dorigin"], z["dx"] = None, cur, 0, 0
        if (at := seek_match(z, "d", matches, z.get("dorigin", 0))) is not None:
            z["dscroll"] = max(0, at - droom // 3)
            if sideways:
                z["dx"] = match_dx(lines, matches[z["dm"]], z.get("dx", 0), wrap_w)
        z["dscroll"] = max(0, min(z["dscroll"], max(0, len(lines) - droom)))
        z["dx"] = max(0, min(z.get("dx", 0), z["dxmax"]))
        view = light_found(lines[z["dscroll"]:z["dscroll"] + droom], z["dscroll"], matches, z.get("dm"))
        if sideways:   # (the bar goes on the pane's bottom edge, under the room for lines)
            view = [hcut(l, z["dx"], wrap_w, self.th["dim"]) for l in view] + [Text("")] * (droom - len(view))
        if dlead:
            view.insert(0, self.search_line(find, find_count(find, z, "d")))
        hbar = self.hbar_row(("htext", *wtag), wrap_w, widest, z["dx"], as_border(role))
        if hbar is not None:
            view.append(hbar)
        dbody = Text("\n", style=self.th["fg"]).join(view)
        if not wrap:
            dbody.no_wrap, dbody.overflow = True, "crop"   # join() drops the lines' no_wrap
        more = range_note(z["dscroll"], droom, len(lines))
        dborder = self.frame(self.th["title"] if focused else as_border(role))
        if focused:
            dsub = footer([f"{ud} scroll", f"{self.ic('leftright')} scroll" if sideways else "", *self.find_hints(find),
                           f"u {'unwrap' if wrap else 'wrap'}", "PgUp/PgDn page", tab],
                          "Esc clear" if find is not None and find.active else "Esc back", width - 6, more)
        else:
            dsub = more
        body = self.with_bar(dbody, ("text", *wtag), droom, len(lines), z["dscroll"], as_border(role), dlead)
        kw = dict(title=Text(f" details · {name + ' · ' if name else ''}line {cur + 1}{'' if wrap else ' · no wrap'} ", style=self.th["title"]), title_align="left",
                  subtitle=Text(f" {dsub} ", style=self.th["dim"]) if dsub else None,
                  subtitle_align="right", border_style=dborder, box=getattr(box, self.th["box"]), style=self.base)
        det = GaugePanel(body, painters=self.frame_painters(dborder, win, n.id), cache=self.frame_cache("text"), **kw)
        if focused:   # as a tail on the line it shares, in less room: the footer's own ladder, the Esc hint last
            parts_, last_ = [f"{ud} scroll", *self.find_hints(find), "PgUp/PgDn page", tab], \
                "Esc clear" if find is not None and find.active else "Esc back"
            det.fit_sub = lambda room: Text(f" {footer(parts_, last_, max(1, room - 2), more)} ", style=self.th["dim"])
        return self.tagged(det, hit=("zdetail", *wtag))

    def line_step(self, z: dict, step: int) -> None:
        """Move a listing's cursor `step` lines through the lines listed (every line, or those the / search leaves); on
        the last one it follows new lines again."""
        rows = z.get("idx")
        if rows is None:
            last = max(0, z.get("total", 1) - 1)
            base = last if z["follow"] or z["cursor"] is None else z["cursor"]
            z["cursor"] = max(0, min(last, base + step))
            z["follow"], z["dscroll"] = z["cursor"] == last, 0
            return
        if not rows:
            return
        p = len(rows) - 1 if z["follow"] or z["cursor"] not in rows else rows.index(z["cursor"])
        p = max(0, min(len(rows) - 1, p + step))
        z["cursor"], z["follow"], z["dscroll"] = rows[p], p == len(rows) - 1, 0

    def find_kept(self, z: dict) -> bool:
        """In the details state `z`: the full-text pane has the focus and a find kept."""
        f = z.get("find")
        return z.get("focus") == "detail" and f is not None and f.kept

    def text_search_key(self, z: dict | None, k) -> bool | None:
        """/ in a listing and its details, on the state `z` (a
        process window's): with the lines focused it filters them (every word, any case, in a
        line or its full text), with the details focused it finds in them (find_key: lit; Enter or ] the next match,
        [ the previous: n and p are already page keys). Esc clears the focused pane's search first (then the other
        pane's), and only then goes back. True when the key was the search's, None when the window acts on it (a move
        while typing, or any other key)."""
        if z is None:
            return None
        s = z.get("search")
        if s is not None and s.typing:   # the one being typed takes the keys, whichever pane has the focus
            return None if s.key(k) == "move" else True
        f = z.get("find")
        if f is not None and f.typing:
            return True if self.find_key(z, "find", "d", k) is not None else None
        detail = z.get("focus") == "detail"
        if detail and k in ("/", "enter", "]", "[") and self.find_key(z, "find", "d", k, z.get("dscroll", 0)) is not None:
            if k == "/":
                z["dm_line"] = z.get("cursor")   # matches counted from where the full text is scrolled
            return True
        if k == "/":
            s = z.get("search")
            if s is None:
                s = z["search"] = Search()
            s.open()
            return True
        if k == "esc":
            for nm in (("find", "search") if detail else ("search", "find")):
                s = z.get(nm)
                if s is not None and s.kept:
                    s.clear()
                    if nm == "find":
                        z["dm"] = None
                    return True
            return None
        return None

    def detail_lines(self, detail: str, width: int, wrap: bool = True) -> list[Text]:
        """A details pane's lines: markdown rendered for what was said; tool calls and logs verbatim. Wrapped at
        `width`, or (`wrap` off) each line whole, tabs expanded, for the pane to scroll sideways."""
        if not wrap:
            if isinstance(detail, MD):
                return list(md_block(detail, self.th["fg"], self.th).split("\n", allow_blank=True)) or [Text("")]
            return [Text(l.expandtabs(4)) for l in detail.splitlines()] or [Text("")]
        if isinstance(detail, MD):
            return list(md_block(detail, self.th["fg"], self.th).wrap(WRAP_CONSOLE, width)) or [Text("")]
        out: list[Text] = []
        for para in detail.splitlines() or [""]:
            out.extend(Text(l) for l in textwrap.wrap(para, width, replace_whitespace=False, drop_whitespace=False) or [""])
        return out
