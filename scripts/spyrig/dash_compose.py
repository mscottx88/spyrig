"""Composing the screen: window chrome (buttons, labels, titles), dialogs placed, panes drawn, the workspace, shared
seams, frost and marks."""
from __future__ import annotations

import copy

from rich.console import Group
from rich.segment import Segment
from rich.style import Style
from rich.text import Text
from rich.cells import cell_len
from rich import box
from spyrig import keyset
from spyrig import motion as motion_fx
from spyrig import panes
from spyrig import windows
from spyrig.common import one_line
from spyrig.theme import as_border, state_icon
from spyrig.render import (
    text_sig, FRAME_CACHE_ON, GaugePanel, FastLayout, splice, Workspace, line_chars, join_cells, recell, run_segments,
    put_runs, crop_layout, Fixed, Crop, dashed_box, Tag)


class ComposeMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    def window_buttons(self, p: str, w: int, close: bool = True) -> Text | None:
        """The - □ X of a window w cells wide, as its top border carries them (windows.buttons says where; the border's
        own space is the last cell), while the mouse is on: minimize, maximize (❐ restore while it is maximized or fills
        the workspace, as the session's alone does), close. A narrow one drops - first, then □, the X last.
        close=False: a window that is never closed (the session's, while it hosts no member) has - and □ only."""
        if not self.mouse_on():
            return None
        names, held = tuple(windows.buttons(0, w, close)), self.held_button()
        held = held[1] if held is not None and held[0] == "pane" and held[2] == p and held[1] in names else None
        desk = self.desk()
        win = desk.win_of(p)
        maxed = win is not None and desk.maxed(win)
        key = (names, p in self.OVERLAYS, self.theme, self.icon_set(), held, maxed)
        got = self.__dict__.setdefault("_buttons", {}).get(key)
        if got is None:
            marks = {"min": "-", "max": self.ic("restore" if maxed else "maximize"), "close": self.ic("close")}
            got = Text("  ".join(f"{marks[n]}" for n in names), style=self.th["title"])
            got = Text.assemble((" ", self.th["title"]), got) if names else Text()
            if key[1] and names:
                got.stylize(Style(meta={"hit": ("close",)}), got.cell_len - 2)
            if held is not None:
                i = 1 + 3 * names.index(held)
                got.stylize(Style(reverse=True), i, i + 1)
            got.no_wrap, got.end = True, ""
            self._buttons[key] = got
        return got

    NAME_TAG = Style(meta={"name": True})   # a window's name: a drag there moves the window (Desk.press)

    def dress(self, r, p: str, w: int, dashed: bool, part: bool = False, on_title: bool = False, tail: bool = False,
              maxed: bool = False, focused: bool = False, joint: int | None = None) -> tuple:
        """A window's or pane's chrome on what draws it, and dashed borders while it is moved or resized (owner
        "can borders go to a dashed look when dragging or resizing ?"). A window keeps its - □ X on its top
        border. A pane (`part`) has none; on its window's title line
        (`on_title`) it gives up its title and border forms, which the title line carries; when a pane below draws its
        bottom line (`tail`) it gives up its subtitle, which the window draws on that line in its own span (so a running
        box's spinner no longer changes the panel, and the frame cache keeps it). The part with the keys (`focused`)
        has its label in reverse video, which shows without color too (a grid box and the listing light their own).
        A part's label is tagged {"label": p} for the mouse (plan 4.8: a press there takes the part, a drag tears it
        off), wherever it is drawn: on its own top line, or on the title line.
        `joint`: the last junction inside a part's top line (a neighbor's line meets it there): its gauge or badges, right
        of the name, keep to the cells after it (their forms that fit), the X taking its cells first.
        Returns (the label for the title line or None, the tail or None: (subtitle, fit_sub, border style))."""
        def panels(x) -> list:
            while isinstance(x, Tag):
                x = x.renderable
            return [x] if isinstance(x, GaugePanel) else [p for c in x.children for p in panels(c.renderable)] \
                if isinstance(x, FastLayout) else []
        got = panels(r)
        if not got:
            return None, None
        top, label, tails = got[0], None, None
        top.buttons = (None if on_title else self.box_close(p, w)) if part else self.window_buttons(p, w)
        if part and joint is not None and not on_title and top.buttons is not None:
            lim = w - 3 - (top.buttons.cell_len + 1) - joint - 2   # (from the line cell after the junction)
            if top.gauge_at == "top":
                top.gauge = [g for g in top.gauge if g.cell_len <= lim]
            else:
                top.badges = [g for g in top.badges if g.cell_len <= lim]
        if part and on_title:
            t = top.title
            if not self.labelless(p) and isinstance(t, Text) and t.plain.strip():   # it must show its name there
                label = Text.assemble((" ›", self.th["title"]), t) if maxed else t.copy()
            top.title, top.gauge, top.badges = None, [], []
        if part and focused and (p in self.PANE_NAMES or self.proc_part(p)) and not self.labelless(p):
            if label is not None:
                label.stylize(Style(reverse=True))
            elif isinstance(top.title, Text) and top.title.plain.strip():
                top.title = top.title.copy()
                top.title.stylize(Style(reverse=True))
        if part and tail and top.subtitle is not None:
            tails = (top._sub0 if top._sub0 is not None else top.subtitle, top.fit_sub, top.border_style)
            top.subtitle, top.fit_sub = None, None
        if part and self.mouse_on():
            if label is not None:
                label.stylize(self.label_tag(p))
            elif isinstance(top.title, Text) and top.title.plain.strip():
                top.title = top.title.copy()
                top.title.stylize(self.label_tag(p))
        if not part and self.mouse_on() and isinstance(top.title, Text) and top.title.plain.strip():
            top.title = top.title.copy()
            top.title.stylize(self.NAME_TAG)
        if not part and isinstance(top.title, Text) and (both := self.stack_title(p, w, top.title)) is not None:
            top.title = both
        for x in got if dashed else ():
            x.box = dashed_box(x.box, self.icon_set() == "ascii")
        return label, tails

    def stack_title(self, p: str, w: int, own: Text) -> Text | None:
        """The title line's text of a stack, w cells wide: the name of the window in front, `own`, cut where the names of
        those behind it need the room (stack_names). None: no stack."""
        room = max(4, w - 4 - 11)
        behind = self.stack_names(p, room, min(own.cell_len, max(room // 2, 12)))
        if behind is None:
            return None
        own = own.copy()
        own.truncate(max(4, room - behind.cell_len), overflow="ellipsis")
        return Text.assemble(own, behind)

    def stack_names(self, p: str, room: int, used: int) -> Text | None:
        """The names of the windows stacked behind `p`, after its own (`used` cells) on the title line of its window,
        `room` cells for both, as a process window's label has those behind it in its tile (proc_label): a click on one shows it, a
        drag takes it out. In less room they are cut, then their count stands for them (+2), for the first of them, which
        goes to the front; those after it come round. None: no stack."""
        desk = self.desk()
        win = desk.win_of(p)
        if win is None or len(win.tabs) < 2 or win.on != p:
            return None
        i = win.tabs.index(p)
        rest = [*win.tabs[i + 1:], *win.tabs[:i]]
        room, bar = room - used, "| " if self.icon_set() == "ascii" or self.th["box"] == "ASCII" else "│ "
        said = lambda q: (self.session_title(80) or "main session") if q == self.DOC else self.pane_name(q)
        for cells in (self.LABEL_CELLS, 12, 8):
            names = [(one_line(said(q), cells), q) for q in rest]
            if sum(cell_len(n) + 3 for n, _q in names) <= room:
                break
        else:
            names = [(f"+{len(rest)}", rest[0])]
        key = (tuple(names), bar, self.theme, self.mouse_on())
        cache = self.__dict__.setdefault("_stack_names", {})
        if (got := cache.get(key)) is None:
            if len(cache) >= 64:
                cache.clear()
            got = Text()
            for n, q in names:
                got.append(bar, style=self.th["dim"])
                got.append(n, style=Style.parse(self.th["dim"]) + Style(meta={"tab": q}) if self.mouse_on() else self.th["dim"])
                got.append(" ")
            cache[key] = got
        return got

    def own_marks(self, p: str, w: int, title: bool = False, corner: bool = False) -> tuple:
        """The buttons a part has of its own at the right end of its label's line, w cells wide: (whose they are, their
        names, whether it is collapsed, whether it is maximized in its group). A box has an X. A window docked into a
        group has - □ X, for it alone (member_op): - collapses it to its name or a strip (+ shows it again), □ maximizes it in
        the group (❐ restores it); a narrow one drops - first, then □, so its name keeps its room. A process window's
        details have a - and an X wherever they are (own_buttons), a □ too when docked elsewhere. On the group's title line
        (`title`) the one in the corner (`corner`) has the group's buttons beside its name: none of its own there, but for
        an X with other process windows beside it (proc_x), and all of them while it is maximized in the group, or
        nothing would show its ❐. The session's window has none: its boxes do. No names: none."""
        desk, part = self.desk(), self.proc_part(p)
        room, none = w - 4 - (11 if corner else 0), (p, (), False, False)
        if part is not None and self.own_buttons(p) and self.part_window(p) != p:   # details at home
            g = self.grid_of(self.proc_of(p))
            return (p, ("pmin", "pclose"), g is not None and p in g.collapsed, False) if not title or room - 7 >= 8 else none
        if part is None and (p in (self.__dict__.get("_boxes") or {}) or p == "deploys"):
            return (p, ("pclose",), False, False) if not title or not corner and room - 4 >= 8 else none
        q = p if part is None or self.part_window(p) == p else self.proc_of(p)
        host = desk.host_of(q)
        g = desk.groups.get(host)
        if g is None or q == host and not desk.can_step(q):
            return none
        shut, big = q in g.collapsed and g.max != q, g.max == q
        if title and corner and not big:
            if self.own_buttons(p):
                return (q, ("pmin", "pclose"), shut, big) if room - 7 >= 8 else none
            return (q, ("pclose",), shut, big) if part is not None and self.proc_x(self.proc_of(p), room) else none
        names = ("pmin", "pclose") if shut else ("pmin", "pmax", "pclose")
        tabs = part is not None and bool(self.proc_tabbed(self.proc_of(p)))
        keep = 2 + (12 if tabs else min(12, cell_len(self.pane_mark(q) + self.pane_name(q))))   # (its pad and a line cell)
        while len(names) > 1 and room - 1 - 3 * len(names) < keep:
            names = names[1:]
        if title and len(names) == 1 and room - 4 < (12 if tabs else 8):
            return none
        return q, names, shut, big

    def box_close(self, p: str, w: int, title: bool = False, corner: bool = False) -> Text | None:
        """A part's own buttons (own_marks), while the mouse is on. X closes a box (the window list brings it back), as
        W w does while it has the keys, or that window; a process window's listing's closes the process."""
        if not self.mouse_on():
            return None
        q, names, shut, big = self.own_marks(p, w, title, corner)
        if not names:
            return None
        held = self.held_button()
        held = held[0] if held is not None and len(held) == 2 and held[0] in names and held[1] == q else None
        key = (q, names, self.theme, self.icon_set(), held, shut, big)
        cache = self.__dict__.setdefault("_box_close", {})
        got = cache.get(key)
        if got is None:
            if len(cache) >= 256:
                cache.clear()
            marks = {"pmin": "+" if shut else "-", "pmax": self.ic("restore" if big else "maximize"), "pclose": self.ic("close")}
            got = Text(" " + "  ".join(marks[n] for n in names), style=self.th["title"])
            for i, what in enumerate(names):   # (as window_buttons)
                got.stylize(Style(meta={"hit": (what, q)}), 1 + 3 * i, 2 + 3 * i)
                if held == what:
                    got.stylize(Style(reverse=True), 1 + 3 * i, 2 + 3 * i)
            got.no_wrap, got.end = True, ""
            cache[key] = got
        return got

    def member_strip(self, m: str) -> bool:
        """Whether `m` is a window docked into a group and collapsed there to a strip (the group's host has the title
        line: never one)."""
        desk = self.desk()
        host = desk.host_of(m)
        return host not in (None, m) and m in desk.groups[host].collapsed and desk.groups[host].max != m \
            and (desk.member_rects.get(m) or (0, 0, 99))[2] <= panes.RAIL

    def own_buttons(self, p: str) -> bool:
        """Whether a part has a - and an X of its own on its line: a process window's details, beside the listing in it
        (whichever of the two is drawn) or docked into another window."""
        if self.proc_part(p) != "detail":
            return False
        return self.part_window(p) == p or not self.proc_alone(self.proc_of(p))

    def label_tag(self, p: str) -> Style:
        """The mouse's tag on a part's label (made once: a Style's meta is pickled when it is made)."""
        tags = self.__dict__.setdefault("_label_tags", {})
        got = tags.get(p)
        if got is None:
            if len(tags) >= 256:
                tags.clear()
            got = tags[p] = Style(meta={"label": p})
        return got

    def overlay_place(self, name: str, W: int, H: int) -> tuple:
        """Where a dialog nobody moved sits on the workspace: centered, as big as it needs (the session list is low, so the
        session it previews shows round it)."""
        if name == "picker":
            w, h = self.picker_size(H, W)
        elif name in ("viewer", "help", "overview"):
            w, h = max(20, W - 4), max(6, H - 2)
        elif name == "settings":
            w, h = self.settings_size(H, W - 4)
        elif name == "layouts":
            w, h = self.layouts_size(H, W)
        elif name == "keysets":
            w, h = self.keysets_size(H, W)
        else:
            w, h = min(W - 4, 124), max(6, H - 2)
            if name == "waits":
                h = max(6, min(H - 2, len(self.wait_items()) + 4))
        w, h = min(max(1, w), W), min(max(1, h), H)
        return ((W - w) // 2, (H - h) // 2, w, h)

    def draw_overlay(self, name: str, w: int, h: int, fresh: bool):
        if name == "viewer":
            if fresh:   # a data refresh: the file's new lines
                self.viewer["fv"].poll()
            return self.viewer_panel(w, h)
        if name == "settings":
            return self.settings_panel(h, w)
        if name == "picker":
            return self.picker_panel(h, w)
        if name == "overview":
            return self.overview_panel(h, fresh, w)
        if name == "layouts":
            return self.layouts_panel(w, h, fresh)
        if name == "keysets":
            return self.keysets_panel(w, h, fresh)
        return {"help": self.help_panel, "info": self.info_panel, "timeline": self.timeline_panel, "waits": self.waits_panel,
                self.DETAILS: self.details_panel}[name](w, h)

    def deploy_rows(self) -> list[Text]:
        """The deploys window's rows: each repo's latest GitHub Actions runs."""
        rows, role_of = [], {"failed": "fail", "done": "done", "cmd_running": "cmd"}
        for repo, runs in (getattr(self, "deploys", None) or {}).items():
            rows.append(Text(repo, style=self.th["title"]))
            for r in runs[:3]:   # (state, text) per run; a plain string is a message (loading, no runs, gh failed)
                if isinstance(r, tuple):
                    rows.append(Text(f"{self.ic(r[0])} {r[1]}", style=self.th[role_of.get(r[0], "dim")]))
                else:
                    rows.append(Text(r, style=self.th["dim"]))
        return rows

    def deploys_panel(self) -> Panel:
        fb = self.frame(self.th["wait"])
        rows = self.deploy_rows()
        for r in rows:
            r.no_wrap, r.overflow = True, "ellipsis"
        return GaugePanel(Group(*rows), title=Text(" deploys ", style=self.th["title"]), title_align="left", border_style=fb,
                          box=getattr(box, self.th["box"]), style=self.base, painters=self.frame_painters(fb),
                          cache=self.frame_cache())

    def draw_pane(self, p: str, w: int, h: int, ns: dict[str, Node], fresh: bool):
        """What draws pane `p` in a window of w x h cells (a part window: its part)."""
        if self.proc_of(p) is not None:
            return self.draw_proc(p, w, h)
        p = self.part_of(p) or p
        if p in self.OVERLAYS:   # (info's details: info's area, their tags info's)
            return self.tagged(self.draw_overlay(p, w, h, fresh), area="info" if p == self.DETAILS else p)
        if p == "deploys":
            return self.deploys_panel()
        if p == self.TREE:   # the process tree: a window, by default docked at the session's window's left
            return self.tagged(self.tree_panel(w, h), region=("side",))
        if p not in self._boxes:   # (NO_BOX)
            t = Text(" every box is in a window of its own: Enter or a double-click here puts them back"
                     if self.no_boxes() else
                     " no box: each is closed or in a window of its own (the window list brings one back)",
                     style=self.th["dim"])
            return self.tagged(GaugePanel(t, border_style=self.frame(self.th["dim"]), box=getattr(box, self.th["box"]),
                                          style=self.base), hit=("nobox",))   # (no area: that names a dialog, whose keys a wheel over it would get)
        return self.tagged(self.panel(ns, self._boxes[p], h, self.box_scroll(p)), hit=("node", p), region=("box", p))

    def workspace(self, ns: dict[str, Node], W: int, H: int, fresh: bool = False) -> "Workspace":
        """The session's window (its boxes, and the process tree docked into it when it is open) and the dialogs over it,
        in a workspace of W x H cells."""
        beside = self.beside_open(ns)   # (a session's first frame: its process windows beside the tree)
        saved = self.open_saved_group(ns) if "_group_loaded" not in self.__dict__ else None   # (the first frame)
        self.reopen_waiting(ns)
        lay = self.layout_open(ns) if "_layout_next" in self.__dict__ else None   # (a layout chosen: its windows opened)
        desk, open_ = self.desk(), self.open_overlays()
        floats = {n: self.overlay_place(n, W, H) for n in open_}
        if self.__dict__.get("_parts"):
            self.grid_boxes(ns)   # this frame's boxes first: a box torn off from a session switched away from is not drawn
        parts = self.part_windows() if self.__dict__.get("_parts") else []
        floats.update({n: self._part_rects[n] for n in parts if n in self.__dict__.get("_part_rects", {})})
        procs = self.proc_windows() if self.__dict__.get("_procs") else []   # (another session's: parked, not named)
        floats.update({n: self._procs[n]["rect"] for n in procs})
        tree = [self.TREE] if self.__dict__.get("sidebar") else []   # the process tree, open (SidebarMixin)
        if tree:
            floats[self.TREE] = self.tree_float(W, H)
        names = [self.DOC, *tree, *open_, *parts, *procs]
        fill = lambda ids, rect: {i: rect for i in ids}
        desk.arrange(names, W, H, fill, floats, mins=self.doc_mins(H))
        if saved is not None and self.dock_saved_group(saved):   # the dialogs saved docked, where they were
            desk.arrange(names, W, H, fill, floats, mins=self.doc_mins(H))
        if beside is not None and lay is None and tree and self.tree_place():   # (the tree first: they are beside it)
            desk.arrange(names, W, H, fill, floats, mins=self.doc_mins(H))
        if beside is not None and self.beside_place(beside):
            desk.arrange(names, W, H, fill, floats, mins=self.doc_mins(H))
        if lay is not None:   # the layout chosen: every window where it has it
            for put in (self.layout_place, self.layout_keys):
                put(lay)
                desk.arrange(names, W, H, fill, floats, mins=self.doc_mins(H))
        if tree and self.tree_place():   # then the tree, placed by nobody: docked at the left of it all
            desk.arrange(names, W, H, fill, floats, mins=self.doc_mins(H))
        if tree and self.tree_joined():   # docked back at the session's left since the last frame: the sidebar's shape
            desk.arrange(names, W, H, fill, floats, mins=self.doc_mins(H))
        if procs and self.procs_beside_tree():   # after W r: the process windows beside it
            desk.arrange(names, W, H, fill, floats, mins=self.doc_mins(H))
        if self.DETAILS in open_ and self.details_place():   # info's details, placed by nobody: under info
            desk.arrange(names, W, H, fill, floats, mins=self.doc_mins(H))
        # (the session's window alone stays where it was put, as any window does dropped the rule
        # that sent it back to filling the workspace, plan 4.10; W r and reset bring it back)
        # the docked dialogs saved when they changed: a change the Desk remembered (dirty), or a dialog, a box's window
        # or a process window opened or closed, or those beside the tree (Desk.stands_now); never in the middle of a drag (its drop is the change)
        now = (open_, parts, procs, desk.stands_now(self.DOC) if procs else None)
        if (desk.dirty or now != self.__dict__.get("_group_open")) and desk.drag is None and desk._gdrag is None \
                and not self.__dict__.get("doc_drag"):
            desk.dirty, self._group_open = False, now
            self.save_group()
        # a window opened since the last frame (or asked for) is shown and in front: one in _recent that was not open
        # then; the part windows count as open from their tear-off on (plan 4.12: else each would be activated again
        # every frame, so - would never stick, and the order would reshuffle)
        was = self.__dict__.get("_was_open", [])
        self._was_open = [*open_, *(self.__dict__.get("_parts") or ()), *procs, *tree]
        front = self.front_window()   # (_recent: the dialogs opened since are in it)
        show = [n for n in self.__dict__["_recent"] if n and n not in was] + self.__dict__.pop("_show", [])
        if not front and not show:
            self.sel_home()
        room = desk.room_key()
        for n in dict.fromkeys(show):   # opened, or asked for: shown and in front
            desk.activate(n)
        if desk.drag is None:   # the window with the keys in front (a docked member: its group, the member active)
            front = self.front_child()
            w = desk.win_of(front)
            if w is not None and not w.min and front in w.tabs and w.on != front:   # (behind another tab of its stack: it shows)
                w.on, desk.dirty = front, True
            on = front if w is not None and front in w.docked else w.on if w is not None else None
            if w is not None and w in desk.view and desk.active != on:
                desk.raise_(on if on in w.docked else w)
        for n in self.__dict__.pop("_surface", []):   # a waiting box's window: over the one with the keys, without them
            desk.surface(n)
        if desk.room_key() != room:   # (a docked one is back from minimized: the session's window makes room at once)
            desk.arrange(names, W, H, fill, floats, mins=self.doc_mins(H))
        front = self.front_child()
        w = desk.win_of(front) if desk.drag is None else None
        if w is not None and w in desk.view and front in w.docked and front not in desk.member_rects:
            self.focus_pane(w.on)   # (docked, and its window too small for it now: the keys are on one that shows)
            if w.on == self.DOC:
                self.sel_home()
            if front in show:
                self.flash(self.NO_ROOM)
        elif w is not None and w in desk.view and front == w.on == self.DOC and self.shows(w) != front:
            self.focus_pane(self.shows(w))   # (its boxes are under the member maximized in its group: that one has them)
        # the session's window: alone, or the host of the windows docked into it (its member rect then)
        for _ in range(5):                   # (once, but for a new division of its group: need_key)
            dw = next((w for w in desk.view if w.on == self.DOC or self.DOC in w.docked), None)
            home = (desk.member_rects.get(self.DOC) if dw is not None and dw.docked else None) or \
                (tuple(dw.rect) if dw is not None else (0, 0, W, H))
            if dw is None and self.__dict__.get("_doc_home_in") == (W, H):   # minimized: its boxes stay as they are, or what
                home = self._doc_home                                       # is docked beside them would come back narrower
            self._doc_home_in = W, H
            self._doc_home = home   # (W u: a pane under this row has a label, so it can go)
            lay = self.doc_layout(ns, home, dw.rect[1] if dw is not None else None)
            if dw is None or not dw.docked or desk.drag is not None or desk._gdrag is not None or self.need_key() in self.doc_needs():
                break
            mins = self.doc_mins(H)
            if mins is None or mins == desk.mins:
                break
            desk.arrange(names, W, H, fill, floats, mins=mins)
        if dw is not None and dw.docked and desk.drag is None and desk._gdrag is None:
            self.need_settled()
        # (a window docked into it and maximized there, or one standing in for it, hides its panes: none drawn, none to click)
        shown = lay.panes if dw is not None and not (dw.docked and self.group_hides(dw, self.DOC)) else {}
        self._rects = {**shown, **{w.on: tuple(w.rect) for w in desk.view if w.on != self.DOC},
                       **{m: tuple(r) for m, r in desk.member_rects.items() if m != self.DOC}}
        d = self.__dict__.get("doc_drag")
        moving = set() if d is None or not d["moved"] or d.get("level") == "member" and d["split"] else \
            d.get("sides", set()) if d["split"] else {d["pane"]}
        dashed, wins, sets, jb = desk.dashed(), [], [], []
        self._comets = {}   # (the ones of the parts drawn below: comet_painter)
        view = list(desk.drawn())
        for i, w in enumerate(view):
            rect = tuple(w.rect)
            x, y, ww, hh = rect
            front = [tuple(v.rect) for v in view[i + 1:]]
            if any(a <= x and b <= y and a + c >= x + ww and b + e >= y + hh for a, b, c, e in front):
                continue   # wholly behind another window
            dash = any(w is v for v in dashed)
            if w is dw or w.docked or self.has_parts(w.on):   # parts that share their lines
                r, boxes = self.shared_window(w, ns, lay, fresh, moving, dash, front)
            else:
                r, boxes = self.draw_pane(w.on, ww, hh, ns, fresh), (rect,)
                self.dress(r, w.on, ww, dash)
            wins.append((rect, r))
            jb.append((tuple(boxes), tuple(front)))
            if not desk.floating_dialog(w) and not w.max and (w.dock or w.flows):
                sets.append((i, boxes))
        snap = d.get("rect") if d is not None and d["moved"] else None
        if snap is None and desk.drag is not None and desk.drag["moved"]:
            snap = self.drop_rect()   # where a drop would put the window dragged: an edge, a layout, into a window
        loose = d is not None and d["moved"] and (d.get("hover") or ("",))[0] == "float"

        def over(out, w):
            if snap:
                self.draw_frost(out, w, snap, blur=not loose)
            if desk.drag or desk.fly or desk.assist or not wins:
                self.draw_marks(out, w, desk)
        over = over if snap or desk.drag or desk.fly or desk.assist or not wins else None
        joints = self.joint_points(jb, view, sets)
        fp = self.active_pane()
        focus = self._rects.get(fp) if fp in shown or fp in desk.member_rects or self.proc_part(fp) else None
        if len(wins) == 1 and wins[0][0] == (0, 0, W, H) and isinstance(wins[0][1], Workspace):
            alone = wins[0][1]          # the session's window alone, filling the workspace: its parts are the workspace's
            alone.over = over           # (one composition, not one inside another, on every frame)
            alone.joints, alone.focus = joints, focus
            alone.comets, alone.chars = self.comets_round(view, dw), line_chars(self.th["box"], self.icon_set() == "ascii")
            return alone
        got = Workspace(wins, self.base, None, over, post=self.seam_join(view, sets))
        got.joints, got.focus = joints, focus
        got.comets, got.chars = self.comets_round(view, dw), line_chars(self.th["box"], self.icon_set() == "ascii")
        return got

    def comets_round(self, view: list, dw) -> list:
        """This frame's comets (and finish sweeps) for render.trace_comets: [(the part's rect, its painter, the boxes it may share a line
        with, the boxes in front of it)]. Two placed windows share the line between them; any other window in front
        covers what is under it."""
        out, rects = [], self._rects
        placed = lambda w: not w.max and bool(w.dock or w.flows)
        for key, paint in (self.__dict__.get("_comets") or {}).items():
            p = key.removeprefix("@")
            p = p if p in rects else self.part_window(p)
            w = None if p not in rects else dw if p in self.doc_panes() else self.desk().win_of(self.proc_of(p) or p)
            if w is None or w not in view:
                continue
            i, me = view.index(w), tuple(rects[p])
            covers = []
            for v in view[i + 1:]:
                x, y, ww, hh = v.rect
                covers.append((x + 1, y + 1, ww - 2, hh - 2) if placed(v) and placed(w) else (x, y, ww, hh))
            shared = [tuple(r) for q, r in rects.items() if q != p and tuple(r) != me]
            shared += [tuple(v.rect) for v in view if v is not w]
            shared.append((*w.rect[:3], 1))                  # (its window's title line is drawn over its parts)
            out.append((me, paint, shared, covers))
        return out

    JOINT_POINTS: dict = {}

    def joint_points(self, jb: list, view: list, sets: list) -> frozenset:
        """Every (x, y) of the workspace where three or four lines meet: inside each window drawn (its parts, docked
        members), never under a window in front of it, and between placed windows (seam_join's). Cached by layout."""
        name = self.th["box"]
        first = min((i for i, _b in sets), default=None) if len(sets) >= 2 else None
        seam = None
        if first is not None:
            mine = {i for i, _b in sets}
            seam = (tuple(b for _i, bs in sets for b in bs),
                    tuple(tuple(w.rect) for i, w in enumerate(view) if i > first and i not in mine))
        key = (name, tuple(jb), seam)
        got = self.JOINT_POINTS.get(key)
        if got is None:
            pts = set()
            for bx, fr in [*jb, *([seam] if seam else [])]:
                if len(bx) > 1:
                    for y, row in join_cells(bx, name, fr).items():
                        pts.update((x, y) for x in row)
            if len(self.JOINT_POINTS) >= 128:
                self.JOINT_POINTS.clear()
            got = self.JOINT_POINTS[key] = frozenset(pts)
        return got

    # What the session's window asks for in its group depends on how many boxes its page holds, and that on the room it
    # gets: fewer boxes ask for less, less room holds fewer. A new division is settled within its frame, then kept while the
    # same windows stand in the same room (`_doc_needs`), so it never goes on dividing itself frame after frame, and a
    # layout that comes back (undone, or restored) is divided as it was.
    NEEDS_KEPT = 16

    def doc_needs(self) -> dict:
        return self.__dict__.setdefault("_doc_needs", {})

    def need_key(self) -> tuple | None:
        """The windows in the session window's group, their room, and the boxes: what its need was settled for."""
        desk = self.desk()
        w = desk.win_of(self.DOC)
        host = desk.group_host(w) if w is not None and w.docked and not w.min else None
        g = desk.groups.get(host)
        return None if g is None else (host, tuple(sorted(g.panes)), frozenset(g.closed), frozenset(g.collapsed), g.max,
                                       tuple(w.rect[2:]), tuple(self.order), self.__dict__.get("_grid_rev", 0))

    def need_in(self, p: str, rect: tuple, group: tuple) -> tuple | None:
        """What the session's window would ask for in its group if it had `rect` in the group's: the page its boxes would
        stand on in that room, tried and taken back (Desk.needs: a preview shows the division as the drop settles it)."""
        desk = self.desk()
        if p != self.DOC or desk.stands.get(self.DOC) or not self.__dict__.get("box_grids"):
            return None
        key = (tuple(rect[2:]), rect[1] == group[1], self.__dict__.get("_pages_key"), getattr(self, "sel", None))
        if (got := self.__dict__.get("_need_in")) is None or got[0] != key:
            names = ("box_grids", "per_page", "page", "cols", "_pages_key", "_pages_stood", "_layout_pages", "_box_rect",
                     "_grid_alone", "_doc_hang", "_strip")
            was = {n: self.__dict__[n] for n in names if n in self.__dict__}
            self.box_grids, self._pages_stood = copy.deepcopy(was["box_grids"]), dict(was.get("_pages_stood") or {})
            self.__dict__.pop("_layout_pages", None)
            try:
                self.doc_layout(self.__dict__.get("_ns") or {}, tuple(rect), group[1])
                need = self.box_grids[self.page].need()
            finally:
                for n in names:
                    self.__dict__.pop(n, None)
                self.__dict__.update(was)
            got = self._need_in = key, need
        w, h = got[1]
        return w, min(h + 1, max(windows.MIN_H, min(desk.H, group[3])))   # (as doc_mins)

    def need_settled(self) -> None:
        """Keep what the session's window asks for now, for these windows in this room."""
        key, g = self.need_key(), self.doc_grid()
        if key is not None and g is not None and key not in (needs := self.doc_needs()):
            needs[key] = self._doc_need = g.need()
            self._need_back = None
            while len(needs) > self.NEEDS_KEPT:
                del needs[next(iter(needs))]

    def doc_mins(self, H: int, now: bool = False) -> dict | None:
        """Docked into a group, the session's window needs what its boxes' grid needs (and the strip over the boxes),
        the process tree its SIDE_MIN: {DOC: (w, h), "tree": (w, h)}, worked out only while a group is there or may be
        made (not on every animation frame; `now`: a key is about to make one); None: keep the last. The session's height is at most the workspace's H,
        and its window's: on a screen, or in a window, shorter than its boxes need they squeeze, so it frees no room
        for a member BESIDE it to give way (the tree hides below 47 columns only); one stacked under it still does."""
        desk = self.desk()
        if not (now or desk.groups or desk.drag is not None or self.__dict__.get("doc_drag")):
            return None
        g = self.doc_grid()
        w, h = g.need() if g is not None else self.BOX_MIN   # (the first frame: no boxes laid out yet)
        dw = desk.win_of(self.DOC)
        if not now and (held := self.doc_needs().get(self.need_key())) is not None:
            w, h = held                       # (settled for these windows in this room: settle_need)
        elif not now and (back := self.__dict__.get("_need_back")) is not None and back[0][:-1] == (self.need_key() or ())[:-1]:
            w, h = back[1]                    # (undone: as it was settled before the change taken back)
        elif not now and dw is not None and dw.min and self.__dict__.get("_doc_need"):
            w, h = self._doc_need             # (minimized: as it was)
        crew = desk.stands.get(self.DOC, ())   # (the process windows beside the tree: each as a box, at least)
        if (dw := desk.win_of(self.DOC)) is not None and not dw.max:
            H = max(windows.MIN_H, min(H, dw.rect[3] or H))
        return {self.DOC: (w, min(h + 1, H)), self.TREE: self.SIDE_MIN, **{p: self.BOX_MIN for p in crew}}

    def seam_join(self, view: list, sets: list):
        """Placed windows that touch share their line (windows.seams, §4.7): where it meets theirs, or a line inside one
        of them, the junction is drawn over the windows put together; never on a cell a window in front covers (a
        floating dialog keeps its own border). None while fewer than two are placed."""
        if len(sets) < 2:
            return None
        first = min(i for i, _b in sets)
        mine = {i for i, _b in sets}
        skip = tuple(tuple(w.rect) for i, w in enumerate(view) if i > first and i not in mine)
        boxes = tuple(b for _i, bs in sets for b in bs)
        cells, lines = join_cells(boxes, self.th["box"], skip), line_chars(self.th["box"], self.icon_set() == "ascii")

        def post(out, console, W):
            for y, row in cells.items():
                if 0 <= y < len(out):
                    out[y] = recell(out[y], {x: (g, None) for x, g in row.items() if x < W}, lines,
                                    self.icon_set() == "ascii")
        return post

    def shows(self, w) -> str:
        """The part of the window `w` that a press on its title or border gives the keys: the member maximized in its
        group, which hides the others, else the one in front."""
        desk = self.desk()
        g = desk.groups.get(desk.group_host(w)) if w.docked else None
        return g.max if g is not None and g.max in w.docked else w.on

    def group_hides(self, w, m: str) -> bool:
        """Whether member `m` of the group `w` hosts is hidden: by another member maximized there (W Ctrl+↑, a window
        list double-click: the group shows that one alone), by members standing in for it (the session's boxes while
        process windows are beside the tree, Desk.stand_in), or as a tab behind one of those."""
        desk = self.desk()
        g = desk.groups.get(desk.group_host(w)) if w.docked else None
        if g is None:
            return False
        return (g.max is not None and g.max != m) or (bool(g.stands) and m in desk._stood(g, {*w.docked, w.on}))

    def shared_window(self, w, ns: dict[str, Node], lay, fresh: bool, moving: set, dashed: bool,
                      front: list = ()) -> tuple:
        """A window whose parts share their lines: the session's (the panes of its
        view), with the windows docked into it (one border, one title line). Each part is
        drawn whole and cropped of the line its neighbor draws; then, over them: the tails (an upper part's bottom text,
        right in its own span of the line it shares), the title line (the window's title and forms, the labels of the
        parts on it, the buttons), the junctions, and the part with the keys marked on the lines its neighbors draw.
        Returns (what draws it, its boxes for the junctions with the windows beside it)."""
        desk, th = self.desk(), self.th
        X, Y, WW, HH = (int(v) for v in w.rect)
        host = desk.group_host(w) if w.docked else w.on
        # (a member that gave way, the group too small for it, is not drawn: it has no member rect; nor is the host while
        # a member is maximized in the group (W Ctrl+↑): drawn whole under it, the two overlapped, and a process
        # window's tails crossed the host's, which crashed the frame)
        hide = bool(w.docked) and self.group_hides(w, host)
        members = [*(() if hide else (host,)), *(m for m in w.docked if m in desk.member_rects)] if w.docked else [w.on]
        mrect = {m: tuple(desk.member_rects.get(m, w.rect)) for m in members} if w.docked else {w.on: (X, Y, WW, HH)}
        # the members with parts of their own (has_parts): the session's, its boxes' grid laid out as `lay`; any other,
        # its own grid in its member rect (redesign phase 2: a process window)
        grids = {m: self.doc_grid() if m == self.DOC else self.grid_of(m) for m in members if self.has_parts(m)}
        for m, gg in grids.items():   # (a process window too small for both its parts shows the one with the keys)
            if gg is not None and self.proc_of(m) == m:
                gg.keep = self.proc_focus(m)
        lays = {m: lay if m == self.DOC else gg.layout(mrect[m]) for m, gg in grids.items() if m == self.DOC or gg is not None}
        for m, ly in lays.items():   # (a process window's parts: where they are, for the mouse and the keys)
            if m != self.DOC:
                self._rects.update(ly.panes)
        focus = self.active_pane()
        name, plain = th["box"], self.icon_set() == "ascii"
        # Where everything goes depends on the layout alone: worked out once per layout, not on every animation frame
        # (the 1.3 bench gate); a frame only draws the parts and puts them in their places.
        key = (X, Y, WW, HH, tuple(mrect.items()), tuple((m, tuple(ly.panes.items())) for m, ly in lays.items()),
               tuple((m, tuple(sorted(gg.collapsed)), gg.max) for m, gg in grids.items() if gg is not None), focus,
               tuple(front), name, plain, self.__dict__.get("_strip"))
        memo = self.__dict__.setdefault("_scaffolds", {})
        sc = memo.get(key) if FRAME_CACHE_ON else None
        if sc is None:
            sc = self.window_scaffold(w, lays, grids, focus, front, name, plain, (X, Y, WW, HH), host, members, mrect)
            if FRAME_CACHE_ON:
                if len(memo) >= 32:
                    memo.clear()
                memo[key] = sc
        plan, strip, cells, joins, marks, order, lines, flat, span, boxes = sc
        drawn: list = [None] * len(cells)
        labels, put, comet = [], {}, None
        # a part's X on its top line (box_close): an upper part's tail there ends before it, a line cell between (its
        # panel draws the X, rich's pad, a line cell and the corner at its right end)
        line = lambda it: not it[7] or it[2] > panes.RAIL and self.own_buttons(it[1])   # (collapsed, only its own - and X)
        xs = {it[0]: it[2] - 4 - x.cell_len for it in plan if not it[6] and line(it)
              for x in [self.box_close(it[1], it[2])] if x is not None}
        if strip is not None:
            drawn[0] = self.strip_line(strip)
        for k, p, ww, hh, doc, cb, on_title, collapsed, maxed, lx, to in plan:
            if collapsed:
                r = self.collapsed_pane(p, ww, hh)
                label = Text(f" {self.pane_mark(p)}{self.pane_name(p)} ", style=th["title"]) \
                    if on_title and ww > panes.RAIL else None
                if label is not None and self.mouse_on():
                    label.stylize(self.label_tag(p))
                tail = None
            else:
                r = self.draw_pane(p, ww, hh, ns, fresh)
                jx = max((x for x in joins[k].get(0, ()) if 0 < x < ww - 1), default=None)
                label, tail = self.dress(r, p, ww, dashed or p in moving, part=True, on_title=on_title, tail=bool(cb),
                                         maxed=maxed, focused=p == focus, joint=jx)
                if on_title and p == focus:   # the comet round the part with the keys lights the title line's text too
                    comet = (lx, r)
            drawn[k] = r
            if label is not None:
                labels.append((lx, label, ww, p))
            if tail is not None and to is not None:   # in the part that draws the end of its span on that line
                end = min(to[3], xs[to[0]]) if to[0] in xs and to[1] == 0 else to[3]
                put.setdefault(to[0], []).append((to[1], to[2], end, *tail))
        ends = [(it[9], it[2], x) for it in plan if it[6] and line(it)
                and (x := self.box_close(it[1], it[2], True, it[9] + it[2] == WW)) is not None]
        crops, fcrop = [], None
        for k in order:   # the part with the keys first: the others take its line styles
            rect, cr, cb, memo, has_keys, at = cells[k]
            c = Crop(drawn[k], cr, cb, joins[k], marks[k], fcrop, put.get(k), lines, flat, plain, memo, at)
            if has_keys:
                fcrop = c
            crops.append((rect, c))
        title, forms, lit = self.window_title(host, ns)
        if len(w.tabs) > 1 and (title is not None or labels):   # a stack: the others' names after its own
            own = title if title is not None else min(labels, key=lambda v: v[0])[1]
            beside = [x for x, lb, _ww, _p in labels if x > 0 and lb is not own]   # (up to the next part's label)
            if (both := self.stack_title(w.on, min([WW, *(x + 12 for x in beside)]), own)) is not None:
                if title is not None:
                    title = both                         # (a label in the title's own span gives way to the names)
                    labels = [v for v in labels if v[0] > 0 or both.cell_len + v[1].cell_len + 16 <= WW]
                else:
                    labels = [(x, both if lb is own else lb, ww, p) for x, lb, ww, p in labels]
        # the listing's label in its own window ("listing", the grip that pulls it out) gives way to the process's name
        # on a short line: the title never gives up cells for it (docked into another window, its label is that name)
        labels = [(x, lb, ww) for x, lb, ww, p in labels if title is None or self.proc_part(p) != "list"
                  or self.proc_of(p) != host or title.cell_len + lb.cell_len + 14 <= ww]
        close = desk.closable(w)   # (the session's: only while it hosts a member, its X closing the one with the keys,
        #                            or while its one box is on its title line, its X that box's: lone_box_x). Drawn
        #                            whenever closable() says so, the title cut for it on a short line: a click
        #                            finds the buttons where closable() puts them)
        buttons = self.window_buttons(host, WW, close=close)
        return Workspace(crops, self.base, post=self.window_finish(host, title, forms, lit, labels, buttons, span[1],
                                                                   start=span[0], comet=comet, chars=lines, ends=ends)), boxes

    def window_scaffold(self, w, lays: dict, grids: dict, focus: str, front, name: str, plain: bool,
                        rect: tuple, host: str, members: list, mrect: dict) -> tuple:
        """What shared_window draws a window from that depends on its layout alone (`lays`, `grids`: per member with
        parts, its layout and its grid): (plan: per part drawn, (its index, id, width, height, the member whose grid
        holds it (None: a member drawn whole), whether a part below draws its bottom line, on the title
        line, collapsed, maximized, its label's x, where its tail goes: (index of the part, row, first x, end x) or
        None); the grid's strip width or None; per drawn part (its cells less the lines its neighbors draw, right,
        bottom, its Crop's memo, has the keys, its crop_layout); its junctions; its focus marks; the order to make the Crops in (the part
        with the keys first); the line characters; the flat ones; the host's span; the boxes for the junctions with
        the windows beside it)."""
        X, Y, WW, HH = rect
        parts = []   # (id, its whole box, the member whose grid holds it: None for a member drawn whole)
        boxes = [(X, Y, WW, HH), *(mrect.values() if w.docked else ())]
        strip = None
        for m in members:
            if m == self.DOC:   # the boxes hang one row under the title line: that row is a line of its own (a box alone
                strip = self.__dict__.get("_strip")   # on its page is on the title line): the layout says (doc_layout)
            if self.member_strip(m):   # collapsed to a strip: drawn as a pane's, a mark and its name down it
                parts.append((m, mrect[m], None))
            elif m in lays:
                parts += [(p, r, m) for p, r in lays[m].panes.items()]
            else:
                parts.append((m, mrect[m], None))
        boxes += [r for _p, r, _d in parts]
        drawn, plan, ends = [], [], []   # drawn: (id, its cells less the lines its neighbors draw, right, bottom)
        if strip is not None:
            sx, sy, sw, _sh = strip
            cr = int(sx + sw < X + WW)
            drawn.append(("", (sx - X, sy - Y, sw - cr, 1), cr, 0))
        for p, (x, y, ww, hh), doc in parts:
            if any(a <= x and b <= y and a + c >= x + ww and b + e >= y + hh for a, b, c, e in front):
                continue   # wholly behind a window in front
            cr, cb = int(x + ww < X + WW), int(y + hh < Y + HH)
            g = grids.get(doc) if doc is not None else None
            collapsed = bool(g is not None and p in g.collapsed and g.max != p) or doc is None and self.member_strip(p)
            plan.append([len(drawn), p, ww, hh, doc, cb, y == Y, collapsed, bool(g is not None and g.max == p),
                         x - X, None])
            ends.append((y + hh - 1 - Y, x - X, ww) if cb and not collapsed else None)
            drawn.append((p, (x - X, y - Y, ww - cr, hh - cb), cr, cb))
        for it, end_ in zip(plan, ends):   # an upper part's tail: in the part that draws the end of its span
            if end_ is None:
                continue
            ly, ux, uw = end_
            end = min(WW, ux + uw) - 2    # as a panel's subtitle: the text, its pad, then a line cell and the corner
            k = next((k for k, (_p, (dx, dy, dw, dh), _r, _b) in enumerate(drawn) if dy <= ly < dy + dh and dx <= end - 1 < dx + dw), None)
            if k is not None:
                dx, dy = drawn[k][1][:2]
                it[10] = (k, ly - dy, max(0, ux - dx), end - dx)
        rel = tuple((x - X, y - Y, ww, hh) for x, y, ww, hh in boxes)
        at = next(((x - X, y - Y, ww, hh) for p, (x, y, ww, hh), _d in parts if p == focus), None)
        fd = next((dr for dr in drawn if dr[0] == focus), None) if at is not None else None
        joins, marks = self.part_lines(rel, tuple(dr[1] for dr in drawn), at if fd is not None and (fd[2] or fd[3]) else None)
        b = getattr(box, name)
        flat = b.top + b.bottom + "╌╍" + (".-" if plain or b.ascii else "")
        # (the comet's head draws the line heavier: a tail stands on it all the same, or it would go as the comet passes)
        lines, flat = line_chars(name, plain), frozenset(flat + "".join(motion_fx.HEAVY.get(ch, "") for ch in flat))
        order = sorted(range(len(drawn)), key=lambda k: drawn[k][0] != focus)
        tail_rows: dict = {}
        for it in plan:
            if it[10] is not None:
                tail_rows.setdefault(it[10][0], set()).add(it[10][1])
        fw = at[2] if at is not None else 0
        cells = [(r, cr, cb, [None], p == focus, crop_layout(joins[k], marks[k], tail_rows.get(k, ()), fw))
                 for k, (p, r, cr, cb) in enumerate(drawn)]
        # the host's title: in its span (a member docked at its left: the title starts right of it)
        # (its stand-in's span while it is hidden behind one: the title is the stand-in's, window_title)
        own = host if host in mrect else self.desk().stand_in_for(host)
        span = (mrect[own][0] - X, mrect[own][0] + mrect[own][2] - X) if w.docked and own in mrect else (0, WW)
        return ([tuple(it) for it in plan], strip[2] if strip is not None else None, cells, joins, marks, order, lines,
                flat, span, tuple(boxes))

    def strip_line(self, w: int) -> "Fixed":
        """The grid's line under the title line, w cells: drawn once per theme and width (the same row every frame, so
        the title line put on it is kept too)."""
        name, st = self.th["box"], self.frame(self.th["main"])
        memo = self.__dict__.setdefault("_strips", {})
        got = memo.get((name, w, st))
        if got is None:
            b = getattr(box, name)
            if len(memo) >= 16:
                memo.clear()
            got = memo[(name, w, st)] = Fixed(Text(b.top_left + b.top * max(0, w - 2) + b.top_right, style=st))
        return got

    PART_LINES: dict = {}   # (boxes, drawn rects, focus box, box) -> (joins, marks) per drawn part: worked out per layout

    def part_lines(self, boxes: tuple, rects: tuple, focus: tuple | None) -> tuple:
        """Per drawn part (its cells `rects`, the window's parts tiling it): the junctions on its cells, {row: {x:
        glyph}} (panes.joints of the window's boxes, in the theme's glyphs), and its cells on the right and bottom lines
        of the part with the keys (box `focus`), {row: [(x, that part's row, its x)]}: that part's lines are drawn by
        its neighbors there, and take its style. Cached: rects do not move between animation frames."""
        name = self.th["box"]
        key = (boxes, rects, focus, name)
        got = self.PART_LINES.get(key)
        if got is not None:
            return got
        cells = join_cells(boxes, name)

        def owner(x, y):
            return next((k for k, (dx, dy, dw, dh) in enumerate(rects) if dy <= y < dy + dh and dx <= x < dx + dw), None)
        joins: list = [{} for _ in rects]
        for y, row in cells.items():
            for x, g in row.items():
                k = owner(x, y)
                if k is not None:
                    joins[k].setdefault(y - rects[k][1], {})[x - rects[k][0]] = g
        marks: list = [{} for _ in rects]
        if focus is not None:
            fx, fy, fw, fh = focus
            ring = {(fx + fw - 1, y) for y in range(fy, fy + fh)} | {(x, fy + fh - 1) for x in range(fx, fx + fw)}
            for x, y in sorted(ring, key=lambda c: (c[1], c[0])):
                k = owner(x, y)
                if k is not None and rects[k][:2] != (fx, fy):   # not on the part's own cells (its window's border)
                    marks[k].setdefault(y - rects[k][1], []).append((x - rects[k][0], y - fy, x - fx))
        if len(self.PART_LINES) >= 256:
            self.PART_LINES.clear()
        got = self.PART_LINES[key] = (joins, marks)
        return got

    def window_finish(self, wid: str, title, forms, lit, labels: list, buttons, span: int, start: int = 0,
                      comet=None, chars=frozenset(), ends=()):
        """What goes over a window's parts once they are put side by side (Workspace's post): its title line. (The
        junctions, the focus mark and the tails are each part's own: Crop.) `lit`: the style of the form placed (a
        question or a permission), or None. `start` and `span`: where the window's own (its host's) span begins and
        ends, its title in it. `comet`: (x, panel) of the part with the keys on the title line: the letters its comet
        lit on its own top line are lit on the title line too (its title, labels and buttons there are the line's
        text now), `chars` the line characters it leaves to the part's own painting. `ends`: (x, width, them) of each
        part on the title line with buttons of its own there (own_marks), at its right end, before the window's buttons."""
        th = self.th
        tag = Style(meta={"hit": ("wtitle", wid)}) if self.mouse_on() else None
        base = self.frame(th["title"])
        # what the line is drawn from: the title, forms and buttons by identity (doc_title and window_buttons keep
        # them while unchanged), the rest by value
        said = (lit, tuple((x, text_sig(lb), ww) for x, lb, ww in labels), span, base, tag, start,
                tuple((x, ww, text_sig(t)) for x, ww, t in ends))

        def title_runs(console, W) -> list:
            """The title line's texts, [(x, segments, cells)]: the window's title, then the labels of the parts on it,
            each in its own span (after the title where they share one), the forms right before the buttons. Narrow:
            the forms go first, then the title is cut (its mark stays), then the buttons (windows.buttons drops them by
            the width). A label stays in its part's span: cut to end a line cell before the junction that ends it (or
            left out when too little of it is left), so the junction where the next part starts is never covered."""
            bw = buttons.cell_len if buttons is not None else 0
            right = W - 3 - (bw + 1 if bw else 0)        # where the text ends: rich's title pad and a line before the buttons
            stop = right
            # as a panel's title: the corner, a line, rich's pad (a space), the text; [x, text, where its span's text
            # ends, the x it starts at when nothing is before it]
            crosses = [(x, min(right, x + ww - 2) - t.cell_len - 1, t) for x, ww, t in ends]
            limit = lambda x, end: min([end, *(c - 1 for _x, c, _t in crosses if x < c)])   # (a line cell before the next X)
            tt = Text.assemble(" ", title) if title is not None else None
            if tt is not None and tag is not None:
                tt.stylize(self.NAME_TAG)
            items = ([[start + 2, tt, limit(start, stop), start + 2]] if title is not None else []) + \
                [[x + 2, Text.assemble(" ", lb), limit(x, min(right, x + ww - 2)), x + 2] for x, lb, ww in sorted(labels, key=lambda v: v[0])]
            items.sort(key=lambda it: it[3])              # (in place order: the title first where it ties a label)
            ti = next((k for k, it in enumerate(items) if it[1] is tt), 0)
            if title is not None and (span < W or start):   # a group: the host's title in the host's span
                items[ti][1].truncate(max(4, min(items[ti][1].cell_len, span - start - 4)), overflow="ellipsis")

            def lay():
                at = 0
                for k, it in enumerate(items):
                    it[0] = max(it[3], at + 1) if k else it[3]
                    at = it[0] + min(it[1].cell_len, max(0, it[2] - it[0]))
                return at
            at = lay()
            if at > stop and title is not None:
                t = items[ti][1]
                t.truncate(max(min(4, t.cell_len), t.cell_len - (at - stop)), overflow="ellipsis")
                at = lay()
            if title is not None and len(items) > ti + 1 and items[ti + 1][3] < span and items[ti + 1][0] > items[ti + 1][2] - items[ti + 1][1].cell_len:
                # a label sharing the title's span (a part on the title line, docked at its left) is that part's only
                # name on screen: the title gives up cells first, so the label keeps up to 12 of its own
                lb, t = items[ti + 1], items[ti][1]
                short = min(lb[1].cell_len, 12) - (lb[2] - lb[0])
                if short > 0 and t.cell_len > 4:
                    t.truncate(max(4, t.cell_len - short), overflow="ellipsis")
                    at = lay()
            placed = []
            for x, t, end, _x0 in items:
                if x + t.cell_len > end:
                    if end - x < 4:
                        continue
                    t.truncate(end - x, overflow="ellipsis")
                placed.append((x, t))
            at = max((x + t.cell_len for x, t in placed if x < span), default=1)
            fend = limit(at, min(right, span - 3))   # the forms are the host's: right in its span (a group's members follow it)
            for f in forms:
                if at + 1 + f.cell_len <= fend:
                    f = f.copy()
                    if lit is not None:
                        f.stylize(lit)
                    placed.append((fend - f.cell_len, f))
                    break
            runs = []
            for x, t in placed:
                t.stylize_before(base)
                if tag is not None:
                    t.stylize_before(tag)
                runs.append((x, t))
            for _x0, x, t in crosses:
                t = Text.assemble(t, " ")
                t.stylize_before(base)
                if tag is not None:
                    t.stylize_before(tag)
                runs.append((x, t))
            if bw:                                       # (on the window's base too: without it they had no
                bt = Text.assemble(buttons, " ")         # background, the terminal's own showing)
                bt.stylize_before(base)
                runs.append((W - 3 - bw, bt))            # and the pad after them
            return sorted(((x, run_segments(console, t), t.cell_len) for x, t in runs if t.cell_len and 0 <= x and x + t.cell_len <= W),
                          key=lambda v: v[0])

        def finish(out, console, W):
            """Row 0 with the title line on it. Worked out once while the same row is drawn from the same inputs (the
            1.3 bench gate: on every animation frame it cost as much as the junctions): the row's segments are the
            same objects while the parts under the title line are unchanged (the frame cache's rows), and equal ones
            when a part is drawn again each frame (the tree's list; a list compare tries identity first)."""
            if not out:
                return
            row = out[0]
            memo = self.__dict__.setdefault("_title_lines", {})
            got = memo.get(wid) if FRAME_CACHE_ON else None
            if got is not None and got[0] == W and got[1] is title and got[2] is forms and got[3] is buttons \
                    and got[4] == said:
                runs = got[5]
                if got[6] == row:
                    out[0] = got[7]
                    light(out)
                    return
            else:
                runs = title_runs(console, W)
            styled = row if tag is None else list(Segment.apply_style(row, post_style=tag))
            out[0] = put_runs(styled, runs, W)
            if FRAME_CACHE_ON:
                memo[wid] = (W, title, forms, buttons, said, runs, row, out[0])
            light(out)

        def light(out):
            """The comet's letters on the title line (each frame: it moves; the line above is the same without it)."""
            x0, r = comet if comet is not None else (0, None)
            while isinstance(r, Tag):
                r = r.renderable
            got = [f.lit for f in getattr(r, "painters", ()) if getattr(f, "lit", None)]
            if not got:
                return
            w, h, letters = got[-1]
            top = {x0 + i: v for i, v in letters.items() if i < w}   # (perimeter indices below w: the top row)
            if top:
                bs = r.border_style
                bg = (Style.parse(bs) if isinstance(bs, str) else bs).bgcolor if bs else None
                out[0] = motion_fx.paint_letters(out[0], top, chars, bg)
        return finish

    def window_title(self, wid: str, ns: dict[str, Node]) -> tuple:
        """A window's title line drawn by shared_window: (title, forms, lit) as doc_title's; the session's is doc_title,
        a process window's proc_title, a group's member none (its title is its label)."""
        if wid == self.DOC:
            stand = self.desk().stand_in_for(self.DOC) if self.__dict__.get("_procs") else None
            if stand in (self.__dict__.get("_procs") or ()) and stand in self.desk().member_rects:
                return self.proc_title(stand)   # the first process beside the tree: its title in its place (window_finish)
            return self.doc_title(ns)
        return self.proc_title(wid) if self.proc_of(wid) == wid else (None, (), None)

    def doc_title(self, ns: dict[str, Node]) -> tuple:
        """The session window's title line (the session's title, "main session" when it has
        none; the title carries what the listing's title showed: model · cost · ctx): its mark (the main session's
        state, the spinner while it runs) and title, reversed while the window has the keys; and the gauge forms,
        fullest first, of the box alone on its page (the grid's "alone" case) or of the main session,
        lit as the listing's title was for a question or a permission (open question 5's default). Returns (title,
        forms, lit): the title line stylizes only the form it places with `lit` (None: unlit), since a pulse changes
        it every frame."""
        th, icons = self.th, self.icon_set()
        main = ns.get("main")
        mark = (self.spin_mark(main) or state_icon(main.state, icons, main.kind)) if main is not None else ""
        name = self.session_title(80) or "main session"
        keys = self.overlay_name() is None
        alone = self.__dict__.get("_grid_alone")   # a box alone on its page: its figures
        n = ns.get(alone, main) if alone else main
        got = lit = None
        if n is not None:
            got = self.top_forms(n) if getattr(self, "gauge_at", "top") == "top" else self.badge_forms(n)
            if got and (n.state == "asking" or n.perm):   # (a lead alone, with no forms, is never lit)
                keys_ = [self.ask_key() if n.state == "asking" else n.perm_key]
                lit = self.wait_style(keys_, th["warn"]) if n.perm or self.attn_level() != "off" else None
        # built every frame, this was a tenth of an animation frame (the 1.3 bench gate): the same inputs (the forms
        # list is memoized per box, so its identity says its contents) give the same Texts, which nothing changes
        key = (self.theme, id(th), mark, name, keys, n is None, id(got), alone)
        memo = self.__dict__.get("_doc_title") if FRAME_CACHE_ON else None
        if memo is not None and memo[0] == key and memo[1] is got:
            return (*memo[2], lit)
        title = Text(f" {mark} {name} " if mark else f" {name} ", style=("reverse " if keys else "") + th["title"])
        forms = []
        if n is not None:
            forms = list(got)
        if alone == "main" and not self.session_title(80):   # its label says "main session" already
            title = None
        self._doc_title = (key, got, (title, forms))
        return title, forms, lit

    def collapsed_pane(self, p: str, w: int, h: int):
        """A pane collapsed (shared borders: its whole box, so its lines join its neighbors'): its label line and the
        line under it, or a strip 3 cells wide, its two lines and, between them, ▸, its process's mark and its name, top
        to bottom."""
        st, line = Style.parse(self.th["title"]), Style.parse(self.frame_color(p))
        if self.base:
            st, line = Style.parse(self.base) + st, Style.parse(self.base) + line
        mark, name, b = self.pane_mark(p), self.pane_name(p), getattr(box, self.th["box"])
        if w <= panes.RAIL:
            inner = ["+" if self.icon_set() == "ascii" else "▸", *([mark.strip()] if mark.strip() else []), *name]
            inner = [c for c in inner if cell_len(c) == 1]
            rows = [Text(b.top_left + b.top * max(0, w - 2) + b.top_right, style=line)]
            for i in range(max(0, h - 2)):
                t = Text(b.mid_left, style=line)
                t.append((inner[i] if i < len(inner) else " ").center(max(0, w - 2))[:max(0, w - 2)], style=st)
                t.append(b.mid_right, style=line)
                rows.append(t)
            if h > 1:
                rows.append(Text(b.bottom_left + b.bottom * max(0, w - 2) + b.bottom_right, style=line))
            out = Text("\n").join(rows[:h])
            out.no_wrap, out.overflow = True, "crop"
            return out
        t = Text(b.top_left + b.top, style=line)
        own = self.box_close(p, w) if self.own_buttons(p) else None   # (its + and X, at the right end as when it is open)
        room = own.cell_len + 2 if own is not None else 0
        t.append(f" {mark}{one_line(name, max(1, w - 8 - room))} ", style=st + self.label_tag(p) if self.mouse_on() else st)
        t.append(b.top * max(0, w - t.cell_len - 1 - room), style=line)
        if own is not None:
            t.append_text(own).append(" ", style=line).append(b.top, style=line)
        t.append(b.top_right, style=line)
        rows = [t, *[Text(b.mid_left + " " * max(0, w - 2) + b.mid_right, style=line) for _ in range(max(0, h - 2))]]
        if h > 1:
            rows.append(Text(b.bottom_left + b.bottom * max(0, w - 2) + b.bottom_right, style=line))
        out = Text("\n").join(rows[:h])
        out.no_wrap, out.overflow = True, "crop"
        return out

    def frame_color(self, p: str) -> str:
        n = (self.__dict__.get("_boxes") or {}).get(p)
        return str(as_border(self.th[self.role(n)])) if n is not None else self.th["dim"]

    def reopen_waiting(self, ns: dict[str, Node]) -> None:
        """A question or permission wait that starts on a closed box opens it again (once per wait). One closed as a
        window of its own: that window, in view once it is on the desk (workspace), the keys where they are."""
        seen = self.__dict__.setdefault("_reopened", set())
        for n in ns.values():
            key = self.ask_key() if n.state == "asking" else n.perm_key if n.perm else None
            if key and key not in seen:
                seen.add(key)
                if n.id in self.shut():
                    if (wid := self.part_back(n.id)) is None:
                        del self.shut()[n.id]
                    else:
                        self.__dict__.setdefault("_surface", []).append(wid)
                    self.panes_changed()

    def tint(self) -> str:
        """The background of the snap preview and the fill offer: between the theme's background and its text color;
        none where the terminal picks the colors (mono, terminal), whose ░ and dashed border show it alone."""
        pal = motion_fx.palette(self.theme, self.th) if self.th["bg"] != "default" else None
        if pal is None or not pal.rich:
            return ""
        return f" on {motion_fx.hexs(motion_fx.mix(pal.bg, pal.fg, 0.25))}"

    def draw_frost(self, out: list, W: int, rect, blur: bool = True) -> None:
        """Where a drop would put the window: what is behind shows through, blurred, in a dashed border (blur=False:
        the dashed border alone, the outline of a part that would float there). Cut to the screen: a rect from before
        a resize can reach past its edge (the app died there: a resize while a pane was held to be torn off)."""
        x, y, w, h = rect
        if x < 0:
            x, w = 0, w + x
        w = min(w, W - x)
        if w < 2 or h < 1:
            return
        plain, tint = self.icon_set() == "ascii", self.tint()
        look = Style.parse(self.th["dim"].replace("reverse ", "") + tint)
        edge = Style.parse("bold " + self.th["warn"].replace("reverse ", "") + tint)
        c = "+.+:+." if plain else "┏╍┓┇┗┛"
        lines = []
        for i in range(h):
            if not 0 <= y + i < len(out):
                continue
            _, mid, _ = Segment.divide(out[y + i], [x, x + w, W])
            fog = "".join((" " if ch == " " else ":" if plain else "░") * cell_len(ch) for sg in mid if not sg.control for ch in sg.text)
            if i in (0, h - 1):
                a, b = (c[0], c[2]) if i == 0 else (c[4], "+" if plain else c[5])
                lines.append([Segment(a + c[1] * (w - 2) + b, edge)])
            elif blur:
                lines.append([Segment(c[3], edge), Segment(fog[1:w - 1], look), Segment(c[3], edge)])
            else:
                lines.append([Segment(c[3], edge), *list(Segment.divide(mid, [1, w - 1, w]))[1], Segment(c[3], edge)])
        splice(out, x, y, w, lines, W)

    def draw_marks(self, out: list, W: int, desk: "windows.Desk") -> None:
        """Over the windows: the fill offer, the layouts bar (or its peek while a window is moved), and the hint on an
        empty workspace."""
        th, plain = self.th, self.icon_set() == "ascii"
        clean = lambda st: st.replace("reverse ", "")
        if not desk.view and out:
            hint = Text(keyset.shown("every window is closed or minimized: click one in the list below, or «W» then «r@windows:many» resets"), style=th["dim"])
            hint.truncate(W, overflow="ellipsis")
            pad = (W - hint.cell_len) // 2
            splice(out, pad, len(out) // 2, hint.cell_len, [[Segment(hint.plain, Style.parse(self.base) + Style.parse(th["dim"]) if self.base else Style.parse(th["dim"]))]], W)
        if desk.assist:
            for slot in desk.assist["slots"]:
                self.draw_frost(out, W, desk.place(slot))
            l, t, w, _h = desk.place(desk.assist["slots"][0])
            def row(y, text, style):
                text = Text(text)
                text.truncate(max(0, w - 4), overflow="ellipsis", pad=True)
                splice(out, l + 2, y, w - 4, [[Segment(text.plain, Style.parse(style))]], W)
            row(t + 1, keyset.shown("Fill with (Esc: nothing)"), "bold " + clean(th["title"]) + self.tint())
            for _a, _b, y, n in desk.offer_rows():
                v = desk.assist["wins"][n]
                row(y, f" {n + 1} {' + '.join(self.pane_name(p) for p in v.tabs)} ", "reverse " + clean(th["main"]))
        if desk.fly:
            l, t, w, h = desk.bar()
            b = box.ASCII if plain else box.ROUNDED
            grid = [[(b.top_left, "")] + [(b.top, "")] * (w - 2) + [(b.top_right, "")]]
            grid += [[(b.mid_left, "")] + [(" ", "")] * (w - 2) + [(b.mid_right, "")] for _ in range(h - 2)]
            grid += [[(b.bottom_left, "")] + [(b.bottom, "")] * (w - 2) + [(b.bottom_right, "")]]
            pick = desk.fly["pick"]
            for i, z, (zx, zy, zw, zh), fill in desk.bar_cells():
                on = desk.hover == ("lay", i, z)
                st = "bold reverse " + clean(th["title"]) if on else "reverse " + clean(th["main"]) if pick == i else "reverse " + clean(th["dim"])
                mark = str(z + 1) if pick == i else self.pane_name(fill.on)[0].upper() if fill is not None else ("*" if plain else "●") if on else ""
                for yy in range(zy, zy + zh):
                    for xx in range(zx, zx + zw):
                        grid[yy - t][xx - l] = (" ", st)
                if mark and cell_len(mark) == 1:
                    grid[zy + zh // 2 - t][zx + zw // 2 - l] = (mark, st)
            if not desk.drag:
                for i in range(len(desk.layouts(desk.fly["win"]))):
                    for k, ch in enumerate(f" {i + 1} "):
                        grid[h - 1][2 + windows.BAR_W * i + 5 + k] = (ch, "bold")
            look = Style.parse((self.base + " " if self.base else "") + clean(th["fg"]))
            splice(out, l, t, w, [[Segment(ch, look + Style.parse(st) if st else look) for ch, st in r] for r in grid], W)
        elif desk.drag and desk.drag["moved"] and desk.drag["grip"] == "move" and desk.bar(desk.drag["win"]):
            splice(out, W // 2 - 8, 0, 16, [[Segment(("=" if plain else "▔") * 16, Style.parse("bold " + clean(th["title"])))]], W)
