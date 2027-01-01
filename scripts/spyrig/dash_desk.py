"""The Dashboard's windows: the dialogs open, the front one, the Desk and its part windows, the window list."""
from __future__ import annotations

from rich.style import Style
from rich.text import Text
from rich.cells import cell_len
from spyrig import keyset
from spyrig import windows
from spyrig.common import one_line
from spyrig.render import FRAME_CACHE_ON
from spyrig.keyboard import TEXT_ENTRY


class DeskMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # ---------- windows (since the workspace redesign: zoom a process window; the tree is a window, docked as a sidebar by default, and a drill-in shows
    # the process beside it) ----------
    # The child windows are spyrig.windows's: one Desk (desk()) with this session's window, which opens filling the
    # workspace ("fullscreen within the MDI": maximized, ❐ restores it to a window) under its own title line (the session's title; it was borderless, its title the frame's), the dialogs, and the part windows torn
    # off it. Inside it are panes, spyrig.panes's (doc_grid). Here: how a pane is drawn (draw_pane) and dressed
    # (dress), and which one has the keys. The window with the keys (front_window, plan 4.12) is the last of _recent
    # that is there: "" the session's window, a dialog, or a part window; in the session's window the active pane
    # (active_pane) follows the session window's own focus (the selected box, or the process tree docked into it).
    # info's details are a dialog of their own, "info:details", open while info is and lists a task (unless closed:
    # info["shut"]), docked at info's bottom when they open (details_place): a part of info, as a process window's
    # details are of it. Their keys and mouse are info's (overlay_name: info, its "focus" on its details).
    DETAILS = "info:details"
    OVERLAYS = ("help", "viewer", "settings", "info", "waits", "picker", "timeline", "overview", "layouts", "keysets", DETAILS)
    PANE_NAMES = {"help": "help", "viewer": "file", "settings": "settings", "info": "info", "waits": "waiting", "picker": "sessions",
                  "timeline": "history", "overview": "overview", "layouts": "layouts", "keysets": "keysets", "tree": "Process tree", "deploys": "deploys",
                  "grid:none": "no box", DETAILS: "details"}
    NO_BOX = "grid:none"   # the grid's page when every box it would show is in a window of its own (a filter on)
    LABEL_CELLS = 22   # a tab's or the window list's longest name
    # panes whose top line is their window's title line and need no name there:
    # none of their own now (the process tree, phase 3's labelless sidebar, is a window: docked, its label is its grip);
    # a process window's listing is one while it is alone in its window of its own (labelless)
    LABELLESS = ()

    def labelless(self, p: str) -> bool:
        """A part whose window's title line names it: it draws no label there (LABELLESS; a process window's listing
        alone in that window while it is its own, not docked into another: its title line is the process's; the first
        one beside the tree, whose title is on the session's title line). With its details beside it the listing has its
        label, "listing", the grip that pulls it out of its window."""
        if self.proc_part(p) == "list" and self.part_window(p) is None:
            wid = self.proc_of(p)
            own = self.desk().host_of(wid) in (None, wid)
            return (own and self.proc_alone(wid)) or self.desk().stand_in_for(self.DOC) == wid
        return p in self.LABELLESS

    def open_overlays(self) -> list[str]:
        return [n for n in self.OVERLAYS
                if (getattr(self, "help", False) if n == "help" else self.details_open() if n == self.DETAILS
                    else self.__dict__.get(n) is not None)]

    def details_open(self) -> bool:
        """Whether info's details are open: info is, it has listed a task since it opened (a search with no match,
        every section folded or a heading click leaves them open: they say "no task"), and they were not closed."""
        v = self.__dict__.get("info")
        if v is None or v.get("shut"):
            return False
        if self.__dict__.get("_info_rows"):
            v["seen"] = True                  # (once shown, they stay while info is open: their place is kept)
        return bool(v.get("seen"))

    def front_window(self, hidden: bool = False) -> str:
        """The window with the keys (plan 4.12): "" the session's, a dialog's name, a part window's or a process
        window's id, or the process tree's ("tree": a window). _recent
        lists them in the order they had the keys, the last one first in line; one closed, minimized, or (a part
        window) parked or not drawn has none. A part window keeps the keys while its part is the session window's
        focus (a box: the selected one): a key that moved that focus (Tab, an
        arrow in the grid) took them back to the session's window. A dialog opened since is first in line. The tree,
        open but with no room on screen, has none (hidden: it counts, as the one the keys are meant for)."""
        open_ = self.open_overlays()
        rec = self.__dict__.setdefault("_recent", [])
        parts, procs = self.__dict__.get("_parts"), self.__dict__.get("_procs")
        tree = bool(self.__dict__.get("sidebar"))
        if not open_ and not parts and not procs and not (tree and self.TREE in rec):   # (with a part window it is
            rec.clear()                                                  # not cleared: the order is what W d docks into)
            return ""
        rec[:] = [n for n in rec if not n or n in open_ or (parts and n in parts) or (procs and n in procs)
                  or (tree and n == self.TREE)]
        for n in reversed(open_):
            if n == self.DETAILS and n not in rec and "info" in rec:   # (shown again, a fold or a search undone:
                rec.insert(rec.index("info"), n)                       # under info, not in front)
            elif n not in rec:
                rec.append(n)
        desk = self.desk()
        mine = set(self.proc_windows()) if procs else set()
        away = (w := desk.win_of(self.DOC)) is not None and w.min   # (minimized: the next one on screen has them)
        for n in reversed(rec):
            if not n:
                if away:
                    continue
                return self.boxes_front()
            if n == self.TREE:
                if hidden or self.side_shown():
                    return n
                continue
            if n == self.DETAILS and desk.win_of(n) is None and desk.host_of(n) is not None:
                continue   # (info's details while another tab of info's stack is in front: hidden, no keys)
            w = desk.win_of(n)
            if procs and n in procs:   # a process window: this session's, shown (another session's waits, parked)
                if n in mine and w is not None and not w.min and not desk.behind(n):   # (nor one hidden as a tab)
                    return n
                continue
            if parts and n in parts:
                if w is None or w.min or n not in self.part_windows():
                    continue
                return n if away or self.home_focus(n) else self.boxes_front()
            if w is None or not w.min:
                return n
        return self.boxes_front()

    def boxes_front(self) -> str:
        """The session's window having the keys: "", or while process windows are in its boxes' place the one of them that
        had them last (the boxes are hidden, and hidden panes have no keys)."""
        w = self.desk().win_of(self.DOC) if self.__dict__.get("_procs") else None
        return "" if w is None or w.min else self.proc_standing() or ""

    def sel_home(self) -> None:
        """The session's window has the keys: its selected box is one that is in it, not one pulled out into a window
        that is minimized or behind (the keys would be on nothing that shows)."""
        if self.side_active() or self.__dict__.get("_deploys_on") or self.part_window(getattr(self, "sel", "main")) is None:
            return
        w = self.desk().win_of(self.DOC)
        if w is not None and w.min:               # (minimized, another box chosen would page them anew for its return)
            return
        pages, at = self.__dict__.get("per_page") or [], getattr(self, "page", 0)
        g = self.doc_grid()
        near = [*([g.max] if g is not None and g.max else []), *(pages[at] if at < len(pages) else ()), *self.order]
        self.sel = next((p for p in near if p in self.order and self.part_window(p) is None), self.sel)

    def home_focus(self, wid: str) -> bool:
        """Whether a part window's part is the session window's focus (so the window has the keys); a process window's
        listing pulled out has keys of its own."""
        p = self.part_of(wid)
        if self.proc_of(wid) is not None:
            return True
        if p == "deploys":
            return bool(self.__dict__.get("_deploys_on"))
        return getattr(self, "sel", "main") == p   # (not doc_pane: the tree is a window with keys of its own, in _recent)

    def overlay_name(self) -> str | None:
        """The dialog that takes the keys: the one last opened or clicked, None when the session's window (the main
        view), a process window or a part window has them. A minimized one has no keys."""
        n = self.front_window()
        if n in ("info", self.DETAILS):   # info's details are info's: its keys, its "focus" on them
            self.info["focus"] = "details" if n == self.DETAILS else "list"
            return "info"
        return n if n in self.OVERLAYS else None

    def front_child(self) -> str:
        """The child window with the keys: the session's (DOC), a dialog, or a part window (a docked one too)."""
        return self.front_window() or self.DOC

    def docked_dialog(self, name: str) -> bool:
        """A dialog that is placed: docked into a window, at a frame edge, tiled or stacked (plan 4.6). It stays on
        Esc (which gives the keys back) and passes back a key help does not use; a floating one closes on Esc and
        ignores such a key (window contract D2)."""
        desk = self.desk()
        w = desk.win_of(name)
        return w is not None and not desk.floating_dialog(w)

    def give_back(self, name: str) -> None:
        """A window gives the keys back to the one that had them before it (Esc in a docked dialog, plan 4.6): it goes
        to the far end of _recent; with nothing before it, the session's window has them (not minimized: front_window). Info
        gives them back with its details (its window's part)."""
        rec = self.__dict__.setdefault("_recent", [])
        names = [name, self.DETAILS] if name == "info" else [name]
        for n in names:
            if n in rec:
                rec.remove(n)
        rec[:0] = [n for n in names[::-1] if n == name or n in self.open_overlays()]
        if rec[-1] in names:
            rec.append("")

    def close_overlay(self, name: str) -> None:
        """A dialog closed (its X, W w, Window > Close): a floating one forgets its place; a docked one keeps it and
        opens there again (window contract G4)."""
        docked = self.docked_dialog(name)
        if name == "help":
            self.close_help()
        elif name == self.DETAILS:           # only them: info stays, its list alone (the window list opens them again)
            self.info["shut"], self.info["focus"] = True, "list"
        else:
            setattr(self, name, None)
        TEXT_ENTRY.clear()   # closed with the mouse: a search being typed ends too
        if not docked:
            self.desk().forget(name)
            if name == "info" and self.desk().host_of(self.DETAILS) in (None, "info"):
                self.desk().forget(self.DETAILS)   # (its details go with it: they open docked into it again)

    def front(self, name: str = "") -> None:
        """An open screen (or the main view, "", or a part window) to the front, with the keys; minimized, it comes
        back."""
        self.front_window()
        rec = self.__dict__["_recent"]
        if name in rec:
            rec.remove(name)
        if name or rec:
            rec.append(name)
        self._deploys_on = False
        if name:
            self.__dict__.setdefault("_show", []).append(name)

    DOC = "session"   # this session's window on the desk: it opens filling the workspace, its title line the session's
    # (maximized, it keeps that title line, with its - ❐ and its drag handle, not dropped as
    # a maximized MDI window's is; the frame's sides run its whole height and its lines meet them in tees)

    def desk(self) -> "windows.Desk":
        """The child windows: this session's (never closed; the host of any group that holds it, whose X closes the member with the keys), the dialogs over
        it, and the parts torn off it (part windows, which this class opens and closes: transient)."""
        desk = self.__dict__.get("_desk")
        if desk is None:
            desk = self._desk = windows.Desk(dialogs=self.OVERLAYS, keep=(self.DOC,), hosts=(self.DOC,),
                                             transient=self.desk_transient, on_change=self.desk_changed,
                                             closes=self.lone_box_x, home=self.part_home,
                                             over=self.stays_over)
            desk.tabs_drawn = False   # (stack_names)
            desk.slim = {self.DOC: self.BOX_MIN[0]}   # (in one column of boxes)
            desk.needs = self.need_in
            desk.shares = lambda p, host: self.tree_share() if p == self.TREE and host == self.DOC else None   # (tree_joined)
        return desk

    def part_home(self, wid) -> str | None:
        """The dialog a dialog is a part of (info's details: info), None: none."""
        return "info" if wid == self.DETAILS else None

    def stays_over(self, wid) -> str | None:
        """The window a window stays over: a process's details out of their process window, over that one, which would
        hide them maximized while its cursor picks the line they show. None: none."""
        return self.proc_of(wid) if self.proc_part(wid) == "detail" else None

    def lone_box(self, wid=None) -> str | None:
        """The session window's one box on its title line (its X closes that box: the session's never closes), None:
        none (the boxes hang under the title line, or process windows are in their place)."""
        if wid not in (None, self.DOC) or self.proc_standing() is not None:
            return None
        b = self.__dict__.get("_grid_alone")
        return b if b is not None and b in self.doc_panes() and self.pane_state(b) != "closed" else None

    def lone_box_x(self, wid) -> bool:
        """Whether that box's X is on the title line, for the drawing and the clicks alike: not in a window under 46
        columns, where the session's title and the box's name need the room (W w closes the box there)."""
        w = self.desk().win_of(wid)
        return w is not None and w.rect[2] >= 46 and self.lone_box(wid) is not None

    def desk_transient(self, wid) -> bool:
        """A window this class opens and closes itself (the Desk's `transient`): a part window, a process window, the
        process tree (closed as v closes it)."""
        return wid == self.TREE or self.part_of(wid) is not None or self.proc_of(wid) is not None

    # A part torn off its window by its label (plan 4.8) is a window of its own, a part window, "<home>/<part>"
    # ("undock by dragging the label away"): its part is closed in its grid meanwhile (`_parts` {window: the layout it
    # was torn off, "grid": the boxes', else the process window it is a part of}); closing the window sends a box home,
    # closed. A box of the session's window is `session/<box>`; a process window's listing is `<window>/list`, its own
    # name (the part and the window it is pulled out into are one id), and closing it closes its process window; its
    # details are `<window>/detail`, and closing them closes only them, off the window list as well (`_part_shut`: a line
    # opened, or View > Panes, opens them again where they were). One of the two at a time is out: the other stays in the process window.
    def part_of(self, wid) -> str | None:
        """The part a part window holds (None: not a part window)."""
        if isinstance(wid, str) and wid.startswith(self.DOC + "/"):
            return wid[len(self.DOC) + 1:]
        parts = self.__dict__.get("_parts")
        return wid if parts and wid in parts and self.proc_of(wid) not in (None, wid) else None

    def part_window(self, p: str) -> str | None:
        """The part window a part is torn off into (a box of the session's window, a process window's listing or
        details), None:
        it is home."""
        parts = self.__dict__.get("_parts") or {}
        if isinstance(p, str) and p.startswith(self.PROC):
            return p if p in parts and self.proc_of(p) not in (None, p) else None
        wid = f"{self.DOC}/{p}"
        return wid if wid in parts else None

    def part_windows(self) -> list[str]:
        """The part windows drawn: a box's while its process is listed (not another session's), the deploys box's while
        there are deploys (torn off, it vanished until W r), not one in `_parked` (which nothing fills
        since the tree's details went, redesign phase 3); a listing's or details' while their process window is this
        session's."""
        shown = set(getattr(self, "order", None) or ()) | ({"deploys"} if getattr(self, "deploys", None) else set())
        parked = self.__dict__.get("_parked") or ()
        mine = set(self.proc_windows()) if self.__dict__.get("_procs") else set()
        return [w for w in (self.__dict__.get("_parts") or {}) if w not in parked and
                (self.part_of(w) in shown if w.startswith(self.DOC + "/") else self.proc_of(w) in mine)]

    def child_count(self) -> int:
        """The child windows on screen (plan 4.10): a stack's tabs one each, a group one, dialogs and part windows
        too; minimized ones not."""
        return sum(max(1, len(w.tabs)) for w in self.desk().view)

    def window_rows(self, desk: "windows.Desk | None" = None) -> list[dict]:
        """The session window's panes, then every other window (plan 4.11: the dialogs and the panes undocked), each
        window docked into a group right after its host ("member": that host; the session's window is its panes), as
        the window list and the menus have them."""
        desk = desk or self.desk()
        out = [{"panes": [p], "on": p, "state": self.pane_state(p), "doc": True} for p in self.doc_panes()]
        for w in desk.windows():
            if w["on"] != self.DOC:
                out.append(w)
            elif rest := [p for p in w["panes"] if p != self.DOC]:   # stacked behind the session's tab: an entry of
                out.append({**w, "panes": rest, "on": rest[0], "active": False, "members": []})   # their own
            for m in w["members"]:   # (a member's state is its own in the group: collapsed or maximized there)
                g = desk.groups.get(w["on"])
                state = "min" if w["state"] == "min" else "auto" if g is None else \
                    "max" if g.max == m else "min" if m in g.collapsed else "auto"
                out.append({"panes": [m], "on": m, "state": state, "member": w["on"]})
            if "info" in (w["on"], *w["members"], *w.get("panes", ())) and (self.__dict__.get("info") or {}).get("shut"):
                # info's details closed: listed after info's window (info its own, docked into it or a tab of it), ✕
                out.append({"panes": [self.DETAILS], "on": self.DETAILS, "state": "closed", "member": "info"})
        return out

    def window_list(self, width: int, desk: "windows.Desk") -> Text:
        """The status bar's window list: every pane of the view with its process's state mark, then (after a │) every
        other window, the active one lit, a collapsed or minimized one after -, a maximized one after +, a closed one
        after the X; a click shows it (list_click). Long names shorten, then the last are counted: +N, whose click opens
        the Window menu on its list of every window (all_windows)."""
        wins = self.window_rows(desk)
        act = self.active_pane()
        # the session's panes apart from the other windows (plan 4.11)
        apart = next((i for i, w in enumerate(wins) if not w.get("doc")), None) if wins and wins[0].get("doc") else None
        sep = " | " if self.icon_set() == "ascii" else " │ "
        mark = {"min": "- ", "max": "+ ", "closed": f"{self.ic('close')} "}
        ahead = [f" {mark.get(w['state'], '')}{self.pane_mark(w['on'])}" for w in wins]
        names = [" + ".join(self.pane_name(p) for p in w["panes"]) for w in wins]
        # the same list as the last frame's while nothing it is drawn from changed (every frame: up to four tries below)
        mouse, held, th = self.mouse_on(), self.held_button(), self.th
        key = (width, act, tuple((w["on"], tuple(w["panes"]), w["state"]) for w in wins), tuple(ahead), tuple(names),
               th["title"], th["dim"], th["fg"], mouse, held, apart, sep)
        memo = self.__dict__.get("_window_list") if FRAME_CACHE_ON else None
        if memo is not None and memo[0] == key:
            return memo[1].copy()   # a copy: the status bar's Text is the caller's to change
        cells, base = [cell_len(x) for x in names], sum(cell_len(x) + 1 for x in ahead) + (len(sep) if apart else 0)

        # an entry's look, made once (a Style's meta is pickled when it is made); none kept with the frame cache off
        styles = self.__dict__.setdefault("_window_styles", {}) if FRAME_CACHE_ON else {}

        def build(limit: int, n: int) -> Text:
            t = Text()
            for i, (w, lead, name) in enumerate(zip(wins[:n], ahead, names)):
                if i == apart:
                    t.append(sep, style=self.th["dim"])
                on = (act in w["panes"] or self.proc_of(act) in w["panes"]) and w["state"] not in ("min", "closed")
                sk = (on, w["state"] in ("min", "closed"), w["on"] if mouse else None, mouse and held == ("win", w["on"]),
                      th["title"], th["dim"], th["fg"])
                st = styles.get(sk)
                if st is None:
                    st = Style.parse(self.th["title"]) + Style(reverse=True) if on else \
                        Style.parse(self.th["dim" if w["state"] in ("min", "closed") else "fg"])
                    if mouse:
                        st += Style(meta={"hit": ("win", w["on"])})
                        if held == ("win", w["on"]):   # held down: lit, or the lit one not
                            st += Style(reverse=not on)
                    if len(styles) >= 256:
                        styles.clear()
                    styles[sk] = st
                t.append(f"{lead}{one_line(name, limit)} ", style=st)
            if n < len(wins):
                st = Style.parse(self.th["dim"])
                if mouse:                          # (a click: the Window menu on its list of every window)
                    st += Style(meta={"hit": ("winmore",)}, reverse=held == ("winmore",))
                t.append(f" +{len(wins) - n}", style=st)
            return t

        def cells_of(limit: int, n: int) -> int:   # build(limit, n).cell_len, without building it
            return sum(cell_len(lead) + cell_len(one_line(name, limit)) + 1 for lead, name in zip(ahead[:n], names[:n])) \
                + (cell_len(f" +{len(wins) - n}") if n < len(wins) else 0) + (len(sep) if apart and apart < n else 0)
        # the first that fits, measured before it is built: a spinner in a mark changes the list most frames
        for limit in (self.LABEL_CELLS * 2, self.LABEL_CELLS, 12, 8):
            if base + sum(min(c, limit) for c in cells) - 2 * len(wins) <= width:
                pick = (limit, len(wins))
                if cells_of(*pick) <= width:
                    break
        else:
            n = len(wins)
            while n > 1:
                pick = (8, n)
                if cells_of(*pick) <= width:
                    break
                n -= 1
        t = build(*pick)
        self._window_list = (key, t.copy())
        return t

    def many(self) -> bool:
        """The window commands act on the windows: whenever one is on screen, the session's alone too (owner
        "if a person wants to pop out a single window so be it", "a window is a window is a window";
        before, with fewer than two (plan 4.10), they acted on the panes of the one there). Every one minimized, they
        still do: W m or W x brings the one with the keys back, never a pane of a window not drawn."""
        return self.child_count() >= 1 or bool(self.desk().minimized)

    MOVE_STEPS = {"left": (-2, 0), "right": (2, 0), "up": (0, -1), "down": (0, 1)}   # W, then an arrow (window contract D7)

    # A part chosen in its window (its label or its content clicked; Tab and Shift+Tab clear it) is what the window commands act
    # on while it shares that window with another part (`_chosen`: the windows that have one so chosen): W x maximizes
    # or restores it there, W Shift+arrows size it, W Ctrl+← → dock it at that side, W d docks it into the previous
    # window, W u pulls it out, W w closes it. A part alone in its window is the window: they act on the window. A press
    # on the window's title line chooses the window again, as a window freshly opened is.
    def choose_part(self, wid, on: bool = True) -> None:
        chosen = self.__dict__.setdefault("_chosen", set())
        (chosen.add if on else chosen.discard)(wid)

    def chosen_part(self, alone: bool = False) -> str | None:
        """The part the window commands act on (above), None: they act on the window with the keys. `alone`: a box
        alone in the session's window too (W d takes it out, as any box)."""
        me = self.front_child()
        if me not in (self.__dict__.get("_chosen") or ()) or not self.has_parts(me):
            return None
        p, g = self.active_pane(), self.grid_of(me)
        return p if g is not None and p in g.open_panes() and (len(g.open_panes()) > 1 or alone and me == self.DOC) \
            else None

    def member_keys(self) -> str | None:
        """The window with the keys when it is docked into a group (a member, not its host), None: not."""
        me, desk = self.front_child(), self.desk()
        host = desk.host_of(me)
        return me if host not in (None, me) and host in desk.groups else None

    def member_grow(self, m: str, way: str) -> bool:
        """W Shift+arrow on a member: its share of its group, two columns or a row that way (Desk.resize's steps).
        False: no room that way in the group."""
        desk = self.desk()
        axis, by = {"left": ("row", -2), "right": ("row", 2), "up": ("col", -1), "down": ("col", 1)}[way]
        before = desk._snapshot()
        if not desk.groups[desk.host_of(m)].grow(m, axis, by):
            return False
        desk._touch()
        desk.remember(before)
        return True

    def window_step(self, way: str, me: str) -> bool:
        """W Ctrl+arrow (Window > Dock the window left / right): the window `me` at that edge of the frame; a member
        leaves its group for that edge, unless it is at that edge already (then it moves to that side of its group)."""
        desk = self.desk()
        r = desk.member_rects.get(me)
        host = desk.host_of(me)
        if way in ("left", "right") and host not in (None, me) and r is not None and \
                (r[0] > 0 if way == "left" else r[0] + r[2] < desk.W):
            with self.one_undo():
                if not desk.undock(me, list(r)):
                    return False
                desk.step(way, me)
            return True
        return desk.step(way, me)

    def dock_part(self, p: str) -> str:
        """W d on a part chosen: out of its window, docked into the window that had the keys before (at its right)."""
        onto = self.previous_child(self.front_child())
        if onto is None:
            return "nothing to dock into"
        rect = (self.__dict__.get("_rects") or {}).get(p) or self.loose_rect(p, 0, 0)
        if not self.tear_off(p, ("dock", onto, None, "right"), rect, self.pane_undo(owner=self.owner_of(p))):
            return "no room to dock there"
        return "docked"

    def window_key(self, k: str) -> bool:
        """A key in window mode (W): a command (windows.COMMANDS), d docks the window with the keys into the previous
        one, u undocks, Tab the next pane or window, the arrows move it a step (Desk.move: 2 columns, 1 row, as
        Shift+arrows size it; window mode stays on); Esc, W or q leave. False: not one of these. a c C s t v o m x w e
        act on the windows (the one with the keys), the session's alone too (the count rule of plan 4.10 had them act on its
        panes while it was alone). r resets the windows and the panes, one step; z undoes."""
        desk, p = self.desk(), self.active_pane()
        if k in ("esc", "W", "q", "Q"):
            self.winmode = False
        elif k in ("next", "prev"):
            self.next_pane(back=k == "prev")
        elif k == "d":
            self.flash(self.dock_part(cp) if (cp := self.chosen_part(alone=True)) is not None else self.dock_window())
        elif k == "u":
            if said := self.undock_pane():   # (a part that cannot go said why itself)
                self.flash(said)
        elif k in self.MOVE_STEPS:            # move: the window with the keys (a box: the session's window, as
            if not desk.move(*self.MOVE_STEPS[k], self.front_child()):   # Shift+arrows size it); the keys stay where
                self.flash("at the edge already")                        # they are
        elif k in ("a", "c", "C", "s", "e", "t", "v", "o"):
            self.flash(desk.command(k, self.front_child()))
            self.after_desk()
        elif k == "M":
            self.flash(desk.command("M"))
            self.after_desk()
        elif k in ("r", "z"):
            if k == "r":                      # (the windows and the panes, one step; the Default layout)
                self.reset_layout()
                top = next((w for w in reversed(desk.wins) if not w.min), None)
                if top is not None and self.front_child() not in (*top.panes, *top.members):
                    desk.raise_(self.front_child())   # (a dialog back from minimized is not over the one with the keys)
            else:
                self.flash(self.arrange_panes(k))
        elif k == "w":                        # the window with the keys closes; the session's never does: its box with
            me = self.front_child()           # the keys closes (the window list marks it closed; it brings it back)
            if me == self.DOC and (b := self.doc_pane()) in self.doc_panes() and self.pane_state(b) != "closed":
                self.close_pane(b)
            elif me == self.DOC:
                self.flash(keyset.shown("the session window stays: «q» quits"))
            else:
                self.close_pane(self.chosen_part() or self.proc_details_front(me) or me)   # (only the details, focused)
        elif k == "x" and (cp := self.chosen_part()) is not None:
            self.flash(self.pane_op("max", cp))   # the part chosen: maximized or restored in its window
        elif k in ("m", "x") and (mw := desk.win_of(self.front_child())) is not None and mw.min:
            desk.activate(mw.on)              # minimized (every window is, or the keys would be on one shown): back,
            said = "restored"                 # x maximized too (the session's alone fills the workspace: as it is)
            back = desk.win_of(mw.on)
            if k == "x" and back is not None and not (back.max or back.rect[2:] == [desk.W, desk.H]):
                said = desk.command("x", mw.on) or said
            elif k == "x":
                said = "maximized"
            self.flash(said)
            self.after_desk()
        elif k == "m" and (det := self.details_keys()) is not None:   # details in a window with others: only they
            self.flash(self.entry_op("min", det))                     # collapse (again: they show), as their -
        elif k == "x" and (mk := self.member_keys()) is not None:   # a member: maximized or restored in its group
            desk.step("down" if desk.groups[desk.host_of(mk)].max == mk else "up", mk)
            self.flash("maximized" if desk.groups[desk.host_of(mk)].max == mk else "restored")
            self.after_desk()
        elif k in ("m", "x"):                 # the window with the keys (a group whole)
            self.flash(desk.command(k, self.front_child()))
            self.after_desk()
        else:
            return False
        return True

    def procs_home(self) -> None:
        """After W r: each open process window back to its default place (window contract section 2, G8): beside the tree
        while it is open and has room, in the order they were opened, else maximized. The tree docks at the next frame,
        and they beside it then (procs_beside_tree)."""
        desk = self.desk()
        for wid in (self.proc_windows() if self.__dict__.get("_procs") else []):
            self._procs[wid].update(docked=None, born_max=False)
            desk.place_free(wid, [0, 0, 1, 1], max_=True)
            self.focus_pane(wid)                   # (it covers the session's window: the keys are on what shows)
            self._procs_next = bool(self.__dict__.get("sidebar"))

    def procs_beside_tree(self) -> bool:
        """At the frame after W r, the tree docked again: the process windows beside it. Not an undo step (the reset
        is). Whether one went there."""
        if not self.__dict__.pop("_procs_next", False) or not self.side_shown():
            return False
        return any([self.proc_place(p) for p in self.proc_windows() if self.proc_maxed(p)])

    def previous_child(self, me: str) -> str | None:
        """The child window that had the keys before `me` (W d docks into it, plan 4.9): the last of _recent that is
        there and not in me's own window; else the session's window; else the top other window. None: no other."""
        desk = self.desk()
        mine = desk.win_of(me)
        shown = [w for w in desk.view if w is not mine]
        here = {p for w in shown for p in (*w.tabs, *w.docked)}
        for n in reversed(self.__dict__.get("_recent") or []):
            n = n or self.DOC
            if n != me and n in here:
                return n
        if self.DOC in here:
            return self.DOC
        return shown[-1].on if shown else None

    def dock_window(self) -> str:
        """W d: the window with the keys docks into the one that had them before it, at its right (the process tree into
        the session's window: at its left; the session's window hosts any group it is in: docked to a dialog, the
        dialog goes in at its left). One undo step."""
        desk, me = self.desk(), self.front_child()
        onto = self.previous_child(me)
        if onto is None:
            return "nothing to dock into"
        desk.mins = self.doc_mins(desk.H, now=True)   # (else one its window has no room for goes in, and is not seen)
        with self.one_undo():
            # (the process tree goes back to its own side, the left: the sidebar's shape, SidebarMixin.tree_joined)
            done = desk.dock(me, onto, None, "left" if me == self.TREE and onto == self.DOC else "right")
            if done and (said := self.dock_home(me)):
                return said
        if not done:
            return "no room to dock there"
        self.focus_pane(me)
        return "docked"

    def dock_the_window(self, way: str) -> str:
        """The Window menu's Dock the window left / right (W Ctrl+← →, plan 4.11): the window with the keys at that edge
        of the frame, or at that side of the group it is docked into."""
        if not self.many():
            return "no window"
        if self.window_step(way, self.front_child()):
            self.after_desk()
            return f"docked {way}"
        return "there already"

    def undock_pane(self) -> str:
        """W u (plan 4.9): the pane with the keys, when it has a label (it is not on its window's title line), out as a
        window of its own where it is (a process window's: the part chosen there); else the window with the keys, when it is
        docked into another, out at its place there; else nothing."""
        return self.undock(self.undock_target())

    def undockable(self, p: str) -> str | None:
        """What W u (or View > Panes' Undock) would do to a pane or window: "part" (a pane of the session's window with
        a label: out as a window of its own), "member" (a window docked into another: out at its place), else None."""
        desk, rect, home = self.desk(), (self.__dict__.get("_rects") or {}).get(p), self.__dict__.get("_doc_home")
        if p in self.doc_panes() and not self.labelless(p) and rect is not None and home is not None:
            return "part"   # (a box alone on its page too: its label is on the session's title line)
        if self.proc_part(p) is not None and self.part_window(p) is None and not self.labelless(p) and rect is not None \
                and not self.proc_alone(self.proc_of(p)):
            return "part"   # a process window's listing or details with the other beside it
        host = desk.host_of(p)
        if host is not None and not (p == host and desk.is_host(p)) and desk.member_rects.get(p) is not None:
            return "member"
        return None

    def undock(self, p: str) -> str:
        """Undock a pane or a window (undockable): what was done ("" when a part could not go: it said why)."""
        how, desk = self.undockable(p), self.desk()
        if how == "part":
            return "undocked" if self.tear_off(p, ("float",), self._rects[p], self.pane_undo(owner=self.owner_of(p))) \
                else ""
        if how == "member" and desk.undock(p, desk.member_rects[p]):
            self.focus_pane(p)
            return "undocked"
        return "nothing to undock"

    def after_desk(self) -> None:
        """After the windows changed other than by a key of a pane: the keys go to the window the Desk made active (a
        docked member: that member; the session's window: the pane it had), else to the top one."""
        desk = self.desk()
        if desk.active is not None:
            self.focus_pane(desk.active)
        elif not self.front_window() and desk.top() is not None:
            self.focus_pane(desk.top().on)
