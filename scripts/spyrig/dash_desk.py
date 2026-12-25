"""The Dashboard's windows: the dialogs open, the front one, the Desk and its part windows, the window list."""
from __future__ import annotations

from rich.style import Style
from rich.text import Text
from rich.cells import cell_len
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
    OVERLAYS = ("help", "viewer", "settings", "info", "waits", "picker", "timeline", "overview")
    PANE_NAMES = {"help": "help", "viewer": "file", "settings": "settings", "info": "info", "waits": "waiting", "picker": "sessions",
                  "timeline": "history", "overview": "overview", "tree": "Process tree", "deploys": "deploys",
                  "grid:none": "no box"}
    NO_BOX = "grid:none"   # the grid's page when every box it would show is in a window of its own (a filter on)
    LABEL_CELLS = 22   # a tab's or the window list's longest name
    # panes whose top line is their window's title line and need no name there:
    # none of their own now (the process tree, phase 3's labelless sidebar, is a window: docked, its label is its grip);
    # a process window's listing is one while its window is its own (labelless)
    LABELLESS = ()

    def labelless(self, p: str) -> bool:
        """A part whose window's title line names it: it draws no label there (LABELLESS; a process window's listing
        while that window is its own, not docked into another: its title line is the process's)."""
        if self.proc_part(p) == "list":   # (standing in for the boxes beside the tree: the title line is its own)
            wid = self.proc_of(p)
            return self.desk().host_of(wid) in (None, wid) or self.desk().stand_in_for(self.DOC) == wid
        return p in self.LABELLESS

    def open_overlays(self) -> list[str]:
        return [n for n in self.OVERLAYS
                if (getattr(self, "help", False) if n == "help" else self.__dict__.get(n) is not None)]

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
        rec += [n for n in reversed(open_) if n not in rec]
        desk = self.desk()
        mine = set(self.proc_windows()) if procs else set()
        for n in reversed(rec):
            if not n:
                return ""
            if n == self.TREE:
                if hidden or self.side_shown():
                    return n
                continue
            w = desk.win_of(n)
            if procs and n in procs:   # a process window: this session's, shown (another session's waits, parked)
                if n in mine and w is not None and not w.min:
                    return n
                continue
            if parts and n in parts:
                if w is None or w.min or n not in self.part_windows():
                    continue
                return n if self.home_focus(n) else ""
            if w is None or not w.min:
                return n
        return ""

    def home_focus(self, wid: str) -> bool:
        """Whether a part window's part is the session window's focus (so the window has the keys)."""
        p = self.part_of(wid)
        if p == "deploys":
            return bool(self.__dict__.get("_deploys_on"))
        return getattr(self, "sel", "main") == p   # (not doc_pane: the tree is a window with keys of its own, in _recent)

    def overlay_name(self) -> str | None:
        """The dialog that takes the keys: the one last opened or clicked, None when the session's window (the main
        view), a process window or a part window has them. A minimized one has no keys."""
        n = self.front_window()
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
        to the far end of _recent; with nothing before it, the session's window has them."""
        rec = self.__dict__.setdefault("_recent", [])
        if name in rec:
            rec.remove(name)
        rec.insert(0, name)
        if rec[-1] == name:
            rec.append("")

    def close_overlay(self, name: str) -> None:
        """A dialog closed (its X, W w, Window > Close): a floating one forgets its place; a docked one keeps it and
        opens there again (window contract G4)."""
        docked = self.docked_dialog(name)
        if name == "help":
            self.close_help()
        else:
            setattr(self, name, None)
        TEXT_ENTRY.clear()   # closed with the mouse: a search being typed ends too
        if not docked:
            self.desk().forget(name)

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
                                             transient=self.desk_transient, on_change=self.desk_changed)
        return desk

    def desk_transient(self, wid) -> bool:
        """A window this class opens and closes itself (the Desk's `transient`): a part window, a process window, the
        process tree (closed as v closes it)."""
        return wid == self.TREE or self.part_of(wid) is not None or self.proc_of(wid) is not None

    # A part torn off the session's window by its label (plan 4.8) is a window of its own, a part window, "<home>/<part>"
    # ("undock by dragging the label away"): its part is closed in its grid meanwhile
    # (`_parts` {window: the layout it was torn off, "grid": the boxes'}); closing the window sends the part home, closed.
    def part_of(self, wid) -> str | None:
        """The part a part window holds (None: not a part window)."""
        return wid[len(self.DOC) + 1:] if isinstance(wid, str) and wid.startswith(self.DOC + "/") else None

    def part_window(self, p: str) -> str | None:
        """The part window a part of the session's window is torn off into, None: it is home."""
        wid = f"{self.DOC}/{p}"
        return wid if wid in (self.__dict__.get("_parts") or {}) else None

    def part_windows(self) -> list[str]:
        """The part windows drawn: a box's while its process is listed (not another session's), the deploys box's while
        there are deploys (torn off, it vanished until W r), not one in `_parked` (which nothing fills
        since the tree's details went, redesign phase 3)."""
        shown = set(getattr(self, "order", None) or ()) | ({"deploys"} if getattr(self, "deploys", None) else set())
        parked = self.__dict__.get("_parked") or ()
        return [w for w in (self.__dict__.get("_parts") or {}) if self.part_of(w) in shown and w not in parked]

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
            for m in w["members"]:   # (a member's state is its own in the group: collapsed or maximized there)
                g = desk.groups.get(w["on"])
                state = "min" if w["state"] == "min" else "auto" if g is None else \
                    "max" if g.max == m else "min" if m in g.collapsed else "auto"
                out.append({"panes": [m], "on": m, "state": state, "member": w["on"]})
        return out

    def window_list(self, width: int, desk: "windows.Desk") -> Text:
        """The status bar's window list: every pane of the view with its process's state mark, then (after a │) every
        other window, the active one lit, a collapsed or minimized one after -, a maximized one after +, a closed one
        after the X; a click shows it (list_click). Long names shorten, then the last are counted."""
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
                t.append(f" +{len(wins) - n}", style=self.th["dim"])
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

    def window_key(self, k: str) -> bool:
        """A key in window mode (W): a command (windows.COMMANDS), d docks the window with the keys into the previous
        one, u undocks, Tab the next pane or window, the arrows move it a step (Desk.move: 2 columns, 1 row, as
        Shift+arrows size it; window mode stays on); Esc, W or q leave. False: not one of these. a c s t v o m x w e act
        on the windows (the one with the keys), the session's alone too (the count rule of plan 4.10 had them act on its
        panes while it was alone). r resets the windows and the panes, one step; z undoes."""
        desk, p = self.desk(), self.active_pane()
        if k in ("esc", "W", "q", "Q"):
            self.winmode = False
        elif k in ("next", "prev"):
            self.next_pane(back=k == "prev")
        elif k == "d":
            self.flash(self.dock_window())
        elif k == "u":
            if said := self.undock_pane():   # (a part that cannot go said why itself)
                self.flash(said)
        elif k in self.MOVE_STEPS:            # move: the window with the keys (a box: the session's window, as
            desk.move(*self.MOVE_STEPS[k], self.front_child())   # Shift+arrows size it); the keys stay where they are
        elif k in ("a", "c", "s", "e", "t", "v", "o"):
            self.flash(desk.command(k, self.front_child()))
            self.after_desk()
        elif k == "M":
            self.flash(desk.command("M"))
            self.after_desk()
        elif k in ("r", "z"):
            with self.one_undo():             # (r: the windows and the panes, one step)
                if k == "r":
                    desk.command("r")
                    self.procs_home()
                self.flash(self.arrange_panes(k))
        elif k == "w":                        # the window with the keys closes; the session's never does
            me = self.front_child()
            if me == self.DOC:
                self.flash("the session window stays: q quits")
            else:
                self.close_pane(me)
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
        elif k in ("m", "x"):                 # the window with the keys (a group whole)
            self.flash(desk.command(k, self.front_child()))
            self.after_desk()
        else:
            return False
        return True

    def procs_home(self) -> None:
        """After W r: each open process window back to its default place, maximized (window contract section 2, G8)."""
        desk = self.desk()
        for wid in (self.proc_windows() if self.__dict__.get("_procs") else []):
            desk.place_free(wid, [0, 0, 1, 1], max_=True)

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
        with self.one_undo():
            # (the process tree goes back to its own side, the left: the sidebar's shape, SidebarMixin.tree_joined)
            done = desk.dock(me, onto, None, "left" if me == self.TREE and onto == self.DOC else "right")
        if not done:
            return "no room to dock there"
        self.focus_pane(me)
        return "docked"

    def dock_the_window(self, way: str) -> str:
        """The Window menu's Dock the window left / right (W Ctrl+← →, plan 4.11): the window with the keys at that edge
        of the frame, or at that side of the group it is docked into."""
        if not self.many():
            return "no window"
        if self.desk().step(way, self.front_child()):
            self.after_desk()
            return f"docked {way}"
        return "there already"

    def undock_pane(self) -> str:
        """W u (plan 4.9): the pane with the keys, when it has a label (it is not on its window's title line), out as a
        window of its own where it is (not a process window's: its parts stay); else the window with the keys, when it is
        docked into another, out at its place there; else nothing."""
        return self.undock(self.undock_target())

    def undockable(self, p: str) -> str | None:
        """What W u (or View > Panes' Undock) would do to a pane or window: "part" (a pane of the session's window with
        a label: out as a window of its own), "member" (a window docked into another: out at its place), else None."""
        desk, rect, home = self.desk(), (self.__dict__.get("_rects") or {}).get(p), self.__dict__.get("_doc_home")
        if p in self.doc_panes() and not self.labelless(p) and rect is not None \
                and home is not None and (rect[1] > home[1] or not self.__dict__.get("_doc_hang", True)):
            return "part"
        host = desk.host_of(p)
        if host is not None and not (p == host and desk.is_host(p)) and desk.member_rects.get(p) is not None:
            return "member"
        return None

    def undock(self, p: str) -> str:
        """Undock a pane or a window (undockable): what was done ("" when a part could not go: it said why)."""
        how, desk = self.undockable(p), self.desk()
        if how == "part":
            return "undocked" if self.tear_off(p, ("float",), self._rects[p], self.pane_undo()) else ""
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
