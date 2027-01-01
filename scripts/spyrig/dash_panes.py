"""The panes of the session's window: saved layouts and groups, undo, focus, show and close."""
from __future__ import annotations

import contextlib, time
from pathlib import Path
from rich.cells import cell_len
from spyrig import keyset
from spyrig import panes
from spyrig import windows
from spyrig.common import one_line
from spyrig.theme import state_icon
from spyrig.keyboard import DOUBLE_CLICK


class Page(dict):
    """A page's layout as the undo list keeps it (Grid.to_json), with every page's of that moment (`pages`) and what the
    session's window asked for in its group then (`need`: (need_key, its size), None: in no group)."""

    def __init__(self, layout: dict, pages: list, need: tuple | None = None):
        super().__init__(layout)
        self.pages, self.need = pages, need


class PanesMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # ---------- the panes of the session's window ----------
    # spyrig.panes has the rules: one Grid per process window, one per page of the grid's boxes.
    # Here: what is in them, their keys and mouse, and drawing them. The first pane of a Grid gives way first when it
    # does not all fit.
    PANE_MIN, BOX_MIN = (24, 4), (24, 4)

    def saved_panes(self, key: str) -> dict:
        """One entry of the saved layout (a.windows[key], prefs.SAVED_WINDOWS); {} when there is none or it is unreadable."""
        saved = getattr(getattr(self, "a", None), "windows", None)
        got = saved.get(key) if isinstance(saved, dict) else None
        return got if isinstance(got, dict) else {}

    def save_panes(self, owner: str | None = None) -> None:
        """A layout changed: into prefs.json with the other settings (write_prefs: not with --fresh or --once), under the
        key of the one saved layout that `owner` has: a process window's is saved as the split of the next one ("zoom",
        its parts named as zoom's were; details in a window of their own, or closed there, are at home in the next one's),
        else the first page of boxes as "grid" (the tree's width: save_group)."""
        a, key = getattr(self, "a", None), "grid"   # (a.windows: prefs.SAVED_WINDOWS)
        g = (self.__dict__.get("box_grids") or [None])[0]
        if (wid := self.proc_of(owner)) is not None:
            key, g = "zoom", self.grid_of(wid)
        if a is None or g is None:
            return
        shut = list(self.shut())[-windows.KEEP:] if key == "grid" else []
        js = g.to_json() if wid is None else panes.renamed(g.to_json(), {f"{wid}/list": "zoom:list", f"{wid}/detail": "zoom:detail"})
        if wid is not None and any(f"{wid}/detail" in (self.__dict__.get(k) or {}) for k in ("_parts", "_part_shut")):
            js["closed"] = [p for p in js["closed"] if p != "zoom:detail"]
        data = {**({"panes": js} if g.moved() else {}), **({"closed": shut} if shut else {})}
        saved = getattr(a, "windows", None)
        saved = a.windows = saved if isinstance(saved, dict) else {}
        if wid is not None and self.__dict__.get("_desk") is not None:
            self.desk().dirty = True             # (its own split is saved too: save_group, at the next frame)
        if saved.get(key) != data and (data or key in saved):
            a.windows = {**saved, key: data}
            self.together()[0].write_prefs()

    # The dialogs that are docked are saved ("only a docked one is saved in the
    # layout"; plan 4.13): a.windows["group"] = {"panes": the session window's group with only its dialog members (its
    # grid's JSON), "dialogs": those members, "edge": {dialog: its dock fractions} for each docked at a frame edge (Tile
    # docks by fractions too, so a tiled one counts)}, open ones only. The viewer docked counts too, with "viewer":
    # {"file", "what"} (window contract D3). Each box pulled out ("parts": {box: its place}) and each process window
    # ("procs": {window id: its place}) alone in its window is saved wherever it is, its place as the session window's
    # (edge, free, max, min; G7). A floating dialog, a stacked one and a group of dialogs apart from the session's are
    # not. The lead writes it, as every setting (never with --fresh or --once); at the next start
    # the saved windows open where they were, after the first frame's layout, and the session's window keeps the
    # keys. --once loads the settings but opens none of them.
    REOPEN = ("help", "settings", "info", "waits", "timeline", "overview", "picker", "layouts", "keysets")   # dialogs that open with no context

    def group_record(self) -> dict | None:
        """What a.windows["group"] holds now (None: no dialog docked, the session's window as it opens): the docked
        dialogs, the session's window put somewhere of its own ("session": floating at fractions of the workspace,
        or docked at an edge; maximized, minimized): it stays where it was put; the boxes pulled out and the process
        windows, each where it is."""
        desk, out = self.desk(), {}
        w = desk.win_of(self.DOC)
        # (the tree docked in it, process windows and their parts: as alone)
        alone = w is not None and not [m for m in w.members if m != self.TREE and self.proc_of(m) is None and m in desk.panes]
        if w is not None and w.panes == [self.DOC] and alone and (st := self.place_record(self.DOC)):
            out["session"] = st
        open_ = self.open_overlays()
        keep = [n for n in (*self.REOPEN, "viewer", self.DETAILS) if n in open_]   # (a dialog closed is not saved as open)
        got = desk.group_json(self.DOC, keep, (self.TREE,))   # (the tree's room the session's, as saved)
        if got is not None:
            out["panes"], out["dialogs"] = got
        edge = desk.edge_docked(keep)
        iw = desk.win_of("info")                  # info at an edge with its details docked in it (its own part: they
        if "info" in keep and iw is not None and iw.panes == ["info"] and iw.tabs and iw.dock \
                and {m for m in iw.members if m in desk.panes} <= {self.DETAILS}:   # dock into it again on open)
            edge["info"] = list(iw.dock)
        if edge:
            out["edge"] = edge
        v = self.__dict__.get("viewer")
        if v and ("viewer" in out.get("dialogs", ()) or "viewer" in edge):
            out["viewer"] = {"file": str(v["fv"].path), "what": v["what"]}
        parts = {self.part_of(wid): st for wid in self.part_windows() if (st := self.place_record(wid, True))} \
            if self.__dict__.get("_parts") else {}
        if parts:
            out["parts"] = parts
        procs = {wid: st for wid in self.proc_windows() if (st := self.place_record(wid, True))} \
            if self.__dict__.get("_procs") else {}
        for wid, st in procs.items():             # (maximized by zoom from beside the tree: Esc puts it back there)
            if self.proc_zoomed(wid):
                st["beside"] = True
        if procs:
            out["procs"] = procs
        return out or None

    def place_record(self, wid: str, alone: bool = False) -> dict | None:
        """Where a window stored on the desk is, as saved: {"edge": its dock fractions} or {"free": its rect as fractions
        of the workspace}, and "max" / "min" when so. `alone`: only a window that is that pane alone, in no group. None:
        not stored, or nothing to say (the session's window as it opens)."""
        desk = self.desk()
        w = desk.win_of(wid)
        if w is None or w not in desk.wins or w.panes != [wid] or not desk.W or not desk.H:
            return None
        if alone and ([m for m in w.members if m in desk.panes] or desk.host_of(wid) not in (None, wid)):
            return None
        st = {}
        if w.dock:
            st["edge"] = list(w.dock)
        elif w.free:
            st["free"] = [round(v / d, 4) for v, d in zip(w.free, (desk.W, desk.H, desk.W, desk.H))]
        if w.max:
            st["max"] = True
        if w.min:
            st["min"] = True
        return {k: v for k, v in st.items() if v} or None

    def save_group(self) -> None:
        """The docked dialogs changed (one docked, moved in the group or along the edges, or left), or the docked tree's
        width: into prefs.json with the other settings, by the lead (write_prefs: not with --fresh or --once)."""
        a = getattr(self, "a", None)
        if a is None or self.together()[0] is not self:
            return
        rec, saved = self.group_record(), getattr(a, "windows", None)
        saved = saved if isinstance(saved, dict) else {}
        side = self.tree_record()
        side = saved.get("sidebar") if side is None else side
        where = self.tree_where() if self.__dict__.get("sidebar") else saved.get("treewin")   # (closed: as it was)
        where = saved.get("treewin") if self.same_place(where, saved.get("treewin")) else where
        beside = self.beside_saved(saved.get("beside"))
        if saved.get("group") == rec and saved.get("sidebar", {}) == (side or {}) and saved.get("treewin") == where \
                and saved.get("beside", {}) == beside:
            return
        a.windows = {**{k: v for k, v in saved.items() if k not in ("group", "sidebar", "treewin", "beside")},
                     **({"group": rec} if rec else {}), **({"sidebar": side} if side or "sidebar" in saved else {}),
                     **({"treewin": where} if where else {}), **({"beside": beside} if beside else {})}
        self.write_prefs()

    def tree_record(self) -> dict | None:
        """What a.windows["sidebar"] holds for the tree docked into the session's window: its width, as phase 3 saved
        it (the grid JSON of "tree" beside "boxes"), so an older build reads it; {} at the default quarter. None: not
        docked there, or at the width saved (nothing to say: what was saved stays as it is)."""
        desk = self.desk()
        g = desk.unstood(self.DOC)   # (processes beside the tree are in the boxes' place: that room as it is)
        root = g.tree() if g is not None and desk.host_of(self.TREE) == self.DOC else None
        leaf = next((k for k in root.kids if k.name == self.TREE), None) if root is not None and root.axis == "row" else None
        if leaf is None:
            return None
        doc = next((k for k in root.kids if k.name == self.DOC), None)   # (its share of the session's room, as join)
        rest = doc.w if doc is not None else sum(k.w for k in root.kids if k is not leaf)
        share = leaf.w / (leaf.w + rest) if leaf.w + rest > 0 else self.SIDE_SHARE
        if abs(share - self.tree_share()) < 1e-6:
            return None
        if abs(share - self.SIDE_SHARE) < 1e-6:
            return {}
        return {"panes": {"closed": [], "collapsed": [], "max": None, "panes": ["boxes", "tree"],
                          "trees": {"all": {"row": [{"pane": "tree", "w": 4 * share}, {"pane": "boxes", "w": 4 - 4 * share}],
                                            "w": 1.0}}}}

    def open_saved_group(self, ns: dict | None = None) -> dict | None:
        """At the first frame: each dialog saved docked opened (open_dialog; the viewer on its file, when it is still
        there), each box pulled out torn off again while it is listed, each process window opened again while its
        process is listed in this session; the session's window keeping the keys, unless one was maximized. What to place them by once the first
        layout has them ({"members", "panes", "edge", "session", "places"}), None: nothing to do (nothing saved,
        --once, not the lead, or not the first frame)."""
        if "_group_loaded" in self.__dict__:
            return None
        self._group_loaded = True
        a = getattr(self, "a", None)
        if a is None or getattr(a, "once", False) or self.together()[0] is not self:
            return None
        rec = self.saved_panes("group")
        v = rec.get("viewer")
        file = v.get("file") if isinstance(v, dict) else None
        ok = (*self.REOPEN, "viewer") if isinstance(file, str) and file and Path(file).is_file() else self.REOPEN
        ok = (*ok, self.DETAILS)   # (info's details placed of their own: info opens with them)
        got = rec.get("dialogs")
        members = [n for n in dict.fromkeys(n for n in got if isinstance(n, str)) if n in ok] if isinstance(got, list) else []
        got = rec.get("edge")
        edge = {n: v for n, v in got.items() if n in ok and n not in members and windows.read_dock(v)} \
            if isinstance(got, dict) else {}
        sess = rec.get("session") if isinstance(rec.get("session"), dict) else None
        places = self.open_saved_windows(rec, ns)
        if not members and not edge and not sess and not places:
            return None
        was = self.open_overlays()
        opened = [n for n in [*members, *edge] if n not in was and self.open_saved(n, rec)]
        opened += [wid for wid in places if wid not in opened]
        rec_ = self.__dict__.setdefault("_recent", [])   # before the session's window in line: it has the keys
        rec_[:] = [*opened, *(n for n in rec_ if n not in opened)]
        if "" not in rec_:
            rec_.append("")
        if (big := [w for w, st in places.items() if st.get("max") and not st.get("min")]):
            # (a maximized one fills the workspace: it has the keys, else the listing or details pulled out of it, over it)
            led = next((p for p in places if p != big[-1] and self.proc_of(p) == big[-1]), big[-1])
            rec_[:] = [*(n for n in rec_ if n not in (big[-1], led)), *dict.fromkeys((big[-1], led))]
        self._was_open = [*self.__dict__.get("_was_open", []), *opened]   # (not brought to the front as just opened)
        return {"members": members, "panes": rec.get("panes"), "edge": edge, "session": sess, "places": places}

    def open_saved(self, name: str, rec: dict) -> bool:
        """A dialog saved docked, opened: the viewer on its saved file, info's details with info, any other as its key
        opens it."""
        if name == self.DETAILS:
            return self.open_dialog("info") and self.DETAILS in self.open_overlays()
        if name != "viewer":
            return self.open_dialog(name)
        what = rec["viewer"].get("what")
        self.open_viewer_file(Path(rec["viewer"]["file"]), what if isinstance(what, str) else "")
        return True

    def open_saved_windows(self, rec: dict, ns: dict | None = None) -> dict:
        """The boxes pulled out and the process windows saved (rec "parts", "procs"), opened again: a box while it is
        listed and home in the session's window, a process window while its process is listed in this session.
        {window id: its saved place} of those opened. `ns`: this frame's processes (else the last listed)."""
        out = {}
        parts, procs = rec.get("parts"), rec.get("procs")
        ns = ns or self.__dict__.get("_ns_all") or self.__dict__.get("_ns") or {}
        if isinstance(parts, dict) and parts and "main" in ns:
            self.grid_boxes(ns)   # (this frame's boxes: which are listed)
        for p, st in (parts.items() if isinstance(parts, dict) else ()):
            if not isinstance(p, str) or p.startswith(self.PROC):
                continue                  # (a process window's listing: once its window is open, below)
            wid = f"{self.DOC}/{p}"
            order = getattr(self, "order", None) or ()
            listed = p in order or (p == "deploys" and getattr(self, "deploys", None))
            if isinstance(st, dict) and listed and self.part_window(p) is None:   # (the last box too)
                self.__dict__.setdefault("_parts", {})[wid] = "grid"
                self.__dict__.setdefault("_part_rects", {})[wid] = tuple(self.proc_rect())
                out[wid] = st
        sel = getattr(self, "sel", None)
        for wid, st in (procs.items() if isinstance(procs, dict) else ()):
            nid = wid.rsplit(":", 1)[-1] if isinstance(wid, str) else None
            if isinstance(st, dict) and nid in ns and self.proc_wid(nid) == wid and self.proc_of(wid) is None:
                if self.open_proc(nid, place="max" if st.get("max") else None) == wid:
                    out[wid] = st
                    if st.get("beside") is True and st.get("max"):
                        self.proc_from_beside(wid)
        if procs:
            self.sel = sel   # (opening one selects its process: the selection stays as it was)
        for p, st in (parts.items() if isinstance(parts, dict) else ()):   # a listing or details pulled out
            pw = self.proc_of(p) if isinstance(p, str) and p.startswith(self.PROC) else None
            g = self.grid_of(pw) if pw is not None and p != pw else None
            if isinstance(st, dict) and g is not None and self.proc_out(pw) is None:
                g.open(p)                                     # (closed in the split saved from another process window)
                if not g.close(p):
                    continue
                self.__dict__.setdefault("_parts", {})[p] = pw
                self.__dict__.setdefault("_part_rects", {})[p] = tuple(self.proc_rect())
                out[p] = st
        return out

    def dock_saved_group(self, got: dict) -> bool:
        """The dialogs open_saved_group opened, docked where they were saved (what cannot be is left floating). Whether
        anything docked."""
        desk = self.desk()
        done = bool(got["members"]) and desk.load_group(self.DOC, got["panes"], got["members"])
        for n, dock in got["edge"].items():
            done = desk.place_edge(n, dock) or done
        for wid in got.get("places") or {}:   # (opened before the first layout: their rects were for the Desk's default size)
            r = self.proc_rect()
            if wid in (self.__dict__.get("_part_rects") or {}):
                self._part_rects[wid] = tuple(r)
            if wid in (self.__dict__.get("_procs") or {}):
                self._procs[wid]["rect"] = tuple(r)
            if (w := desk._win(wid)) is not None:
                w.free = list(r)
        for wid, st in [(self.DOC, got.get("session") or {}), *(got.get("places") or {}).items()]:
            if st.get("edge"):
                done = desk.place_edge(wid, st["edge"]) or done
                w = desk.win_of(wid)
                if w is not None and (st.get("max") or st.get("min")):
                    w.max, w.min = bool(st.get("max")), bool(st.get("min"))
            elif st.get("free") or st.get("max") or st.get("min"):
                frac = st.get("free") or [0, 0, 1, 1]   # (maximized or minimized from filling the workspace)
                done = desk.place_free(wid, frac, st.get("max"), st.get("min")) or done
        return done

    def shut(self) -> dict:
        """The grid's closed boxes (ids, the latest last): hidden, never their process."""
        got = self.__dict__.get("_shut")
        if got is None:
            closed = self.saved_panes("grid").get("closed")
            got = self._shut = {p: None for p in closed if isinstance(p, str)} if isinstance(closed, list) else {}
        return got

    def doc_grid(self) -> "panes.Grid | None":
        """The page of boxes on screen (None: none yet)."""
        pages = self.__dict__.get("box_grids") or []
        return pages[min(getattr(self, "page", 0), len(pages) - 1)] if pages else None

    def has_parts(self, wid) -> bool:
        """Whether a window is split into parts by a grid of its own (grid_of): the session's, a process window."""
        return wid == self.DOC or (wid is not None and self.proc_of(wid) == wid)

    def grid_of(self, wid) -> "panes.Grid | None":
        """The grid a window's parts are laid out by (has_parts): the session's, its boxes' page (doc_grid); a process
        window's own."""
        if wid == self.DOC:
            return self.doc_grid()
        rec = (self.__dict__.get("_procs") or {}).get(wid)
        return rec["grid"] if rec is not None else None

    def owner_of(self, p) -> str | None:
        """The window whose grid holds part `p` (None: no window's)."""
        if (wid := self.proc_of(p)) is not None:
            return wid if p != wid else None
        g = self.doc_grid()
        return self.DOC if g is not None and p in g.panes else None

    def doc_pane(self) -> str:
        """The pane the session window's own focus is on (the tree, or the selected box), whether it is drawn or not."""
        return "tree" if self.side_active() else getattr(self, "sel", "main")

    def doc_layout(self, ns: dict[str, Node], rect: tuple, top: int | None = None) -> "panes.Layout":
        """Where the session window's panes go in its `rect` (x, y, w, h cells), its top row the window's
        title line. The grid's boxes hang one row under it (every box needs its name, open question
        3's default); a process window's listing has the title line for its top line. `top`: the window's top row
        (default: rect's own); a rect below it (under a member docked on the top band) starts on the line between
        them, which the boxes' names go on: they do not hang, or that line would be drawn twice."""
        x, y, w, h = rect
        if self.__dict__.get("sidebar"):   # the process tree's rows (its window: SidebarMixin), before the boxes
            self.tree_rows(ns)
        hang = top is None or top == y
        g = self.box_pages(ns, (x, y + 1, w, max(1, h - 1)) if hang else (x, y, w, h))
        # one box on the page: it has the title line for its top line, its name a label there, as the tree's top
        # panes and a process window's listing do
        alone = (g.open_panes() or [None])[0] if len(g.open_panes()) == 1 else None
        self._grid_alone = alone if hang else None   # (on the title line: the title shows its figures)
        self._doc_hang = hang
        if alone is None and hang:
            rect = (x, y + 1, w, max(1, h - 1))
        else:
            rect = (x, y, w, h)
        self._strip = (x, y, w, 1) if alone is None and hang else None   # the line under the title line, over the boxes
        at = "deploys" if self.__dict__.get("_deploys_on") else self.doc_pane()
        if g.max is not None and at != g.max and at in g.open_panes():   # maximized: the one with the keys is
            g.max = at
        return g.layout(tuple(rect))

    def box_pages(self, ns: dict[str, Node], rect: tuple) -> "panes.Grid":
        """The grid's boxes on pages (per_page), equal tiles until they are moved, laid out in `rect` wherever it is (the
        session's window need not start at the workspace's corner); the page with the selected one."""
        self.grid_boxes(ns)
        shut = self.shut()
        ids = [*self.order, *(["deploys"] if getattr(self, "deploys", None) and "deploys" not in shut else [])]
        if self.__dict__.get("_parts"):   # a box torn off into its own window is drawn there, not tiled
            ids = [i for i in ids if self.part_window(i) is None]
        ids = ids or [self.NO_BOX]   # every box in a window of its own or closed: one page saying so
        # (a filter leaving only boxes in windows of their own: one page saying so, never the last page's grid, whose
        # boxes the filter took away; random play seed 127, main torn off and "/ W" matching nothing)
        rect = self._box_rect = tuple(rect)   # (what screen_boxes lays the other pages out in)
        W, H = rect[2], rect[3]
        cols = max(1, min(3, W // 70))
        grids = self.__dict__.setdefault("box_grids", [])
        key = (tuple(ids), W, H, self.__dict__.get("_grid_rev", 0))   # the size: paging does not move with the window
        if key != (was := self.__dict__.get("_pages_key")):
            self.per_page, at = [], 0
            stood = self.__dict__.setdefault("_pages_stood", {})
            if was is not None and was[:3] == key[:3]:       # the boxes were moved: how they stood before is over
                stood.clear()
            put = self.__dict__.pop("_layout_pages", None)   # a layout chosen: each page as it has it
            chosen = put is not None
            put = stood.get(key[:3]) if put is None else put
            while at < len(ids):
                k, rest = len(self.per_page), {i: self.BOX_MIN for i in ids[at:]}
                if k == len(grids):
                    grids.append(panes.Grid({ids[at]: self.BOX_MIN}, {"all": (0, panes.TILE)}, columns=cols, shared=True))
                    if k == 0 and put is None and (saved := self.saved_panes("grid").get("panes")):
                        grids[0].tile(rest, rect)
                        grids[0].from_json(saved)
                grids[k].columns = cols
                n = self.page_put(grids[k], put[k] if k < len(put) else None, rest, rect) if put is not None else \
                    self.page_kept(grids[k], list(rest), rect)
                n = n or max(1, grids[k].tile(rest, rect))
                self.per_page.append(ids[at:at + n])
                at += n
            self._pages_key = key
            stood.pop(key[:3], None)
            stood[key[:3]] = [g.to_json() for g in grids[:len(self.per_page)]]
            while len(stood) > self.PAGES_STOOD:
                del stood[next(iter(stood))]
            if chosen:                        # (as they stood before is saved already, if it was ever the user's)
                self.save_panes()
        at = "deploys" if self.__dict__.get("_deploys_on") else self.sel
        self.page = next((k for k, pg in enumerate(self.per_page) if at in pg), min(getattr(self, "page", 0), len(self.per_page) - 1))
        self.cols = cols
        return grids[self.page]

    # {(the boxes, the room's size): each page's layout}, the latest last: the same boxes in the same room again (one closed
    # and reopened, or pulled out and put back; a window beside them minimized and restored) stand as they did, until
    # the user moves one.
    PAGES_STOOD = 16

    def page_kept(self, g: "panes.Grid", ids: list, rect: tuple) -> int:
        """How many boxes a page keeps: those it has, while they are the next ones and its room is the same (a box moved
        on it lands where the preview showed, and none comes from the next page to share its place). 0: tile it anew."""
        n = len(g.panes)
        if set(ids[:n]) != set(g.panes) or not g.moved() or g.area is None or tuple(g.area[2:]) != tuple(rect[2:]):
            return 0
        return 0 if set(g.layout(rect).hidden) - g.closed else n

    def page_put(self, g: "panes.Grid", js: dict | None, rest: dict, rect: tuple) -> int:
        """A page of boxes as a layout has it (None: tiled, as nobody moved it), of the boxes `rest` still to place: how
        many it takes. 0: other boxes than it had, or no room for them here, so the page takes what fits."""
        had = {n for n in js["panes"] if isinstance(n, str) and n in rest} if js and isinstance(js.get("panes"), list) else set()
        first = dict(list(rest.items())[:len(had)])
        if had and set(first) == had and g.put(first, js, rect):
            return len(had)
        g.tile(rest, rect)
        g.from_json(js)
        return 0

    def pane_state(self, p: str) -> str:
        """Of a pane of the view: closed, min (collapsed), max or auto."""
        g = self.doc_grid()
        if p in self.shut():
            return "closed"
        w = self.desk().win_of(self.DOC)
        if w is not None and w.min:
            return "min"
        if g is None or p not in g.panes:
            return "auto"
        return "max" if g.max == p else "min" if p in g.collapsed else "auto"

    def doc_panes(self) -> list[str]:
        """Every pane of the session's window, closed ones too, in order."""
        out = list(self.__dict__.get("_boxes") or {})
        out += ["deploys"] if getattr(self, "deploys", None) else []
        return [p for p in out if self.part_window(p) is None] if self.__dict__.get("_parts") else out   # (listed as its window)

    def pane_undo(self, snap: tuple | None = None, owner: str | None = None) -> tuple:
        """What undo goes back to: the panes as they are now (`owner`: a process window's, its own grid); `snap`: kept
        (a drag's, from before it)."""
        if snap is None and self.proc_of(owner) is not None:
            g = self.grid_of(owner)
            return owner, 0, g.to_json() if g is not None else None, None
        if snap is None:
            g = self.doc_grid()
            pages = [pg.to_json() for pg in (self.__dict__.get("box_grids") or [])[:len(self.__dict__.get("per_page") or [])]]
            held = self.doc_needs().get(key := self.need_key())
            return "grid", getattr(self, "page", 0), Page(g.to_json(), pages, (key, held) if held is not None else None) \
                if g is not None else None, dict(self.shut())
        self.__dict__.setdefault("_pane_undos", []).append(snap)
        del self._pane_undos[:-windows.UNDO]
        self.undo_step("panes")
        return snap

    # One undo list for the windows and the panes (plan 4.9; W z): _undo_kinds says, newest last, whose step each is:
    # "desk" (the Desk's own undo list, on_change), "panes" (_pane_undos) or "both" (one of each, taken back by one z:
    # a part torn off, W r, Restore all). one_undo() makes a change of several steps one.
    def undo_step(self, kind: str) -> None:
        batch = self.__dict__.get("_undo_batch")
        if batch is not None:
            batch[kind] += 1
            return
        kinds = self.__dict__.setdefault("_undo_kinds", [])
        kinds.append(kind)
        del kinds[:-2 * windows.UNDO]
        self._undo_n = self.__dict__.get("_undo_n", 0) + 1   # (steps made: the list's length stops at its cap)

    def desk_changed(self) -> None:
        """The Desk remembered a change (its on_change)."""
        self.undo_step("desk")
        self.procs_restored()

    @contextlib.contextmanager
    def one_undo(self):
        """The changes made inside are one undo step: of each list only the first step they made is kept (the state
        from before them all)."""
        if self.__dict__.get("_undo_batch") is not None:   # (inside another: that one is the step)
            yield
            return
        batch = self._undo_batch = {"desk": 0, "panes": 0}
        try:
            yield
        finally:
            self._undo_batch = None
            desk, undos = self.desk(), self.__dict__.get("_pane_undos") or []
            if batch["desk"] > 1:
                steps = desk.undo[len(desk.undo) - batch["desk"]:]   # (the dialogs any of them took: Desk._undo)
                if took := {p for step in steps if len(step) > 3 for p in step[3]}:
                    first = steps[0]
                    desk.undo[-batch["desk"]] = (*first[:3], took | set(first[3] if len(first) > 3 else ()), *first[4:])
                del desk.undo[len(desk.undo) - batch["desk"] + 1:]
            if batch["panes"] > 1:
                del undos[len(undos) - batch["panes"] + 1:]
            if batch["desk"] or batch["panes"]:
                self.undo_step("both" if batch["desk"] and batch["panes"] else "desk" if batch["desk"] else "panes")

    def undo(self) -> str:
        """W z: the last change of the windows or the panes taken back, one step (both, when it changed both)."""
        kinds = self.__dict__.get("_undo_kinds") or []
        desk, did, fronts = self.desk(), False, {}
        while kinds and not did:   # (a step its list no longer has, past either list's length, is skipped)
            kind = kinds.pop()
            if kind == "both" and self.__dict__.get("_pane_undos") and len(step := self._pane_undos[-1]) > 4:
                back = [*step[4][0], *([self.TREE] if len(step) > 6 and step[6]["tree"] else [])]
                desk.all = [*desk.all, *(w for w in back if w not in desk.all)]   # (there again, before their places are)
            if kind in ("desk", "both") and desk.undo:
                fronts = {tuple(w.panes): w.on for w in desk.undo[-1][0] if len(w.panes) > 1}
                desk.command("z")
                did = True
            if kind in ("panes", "both") and self.__dict__.get("_pane_undos"):
                self.pane_back(self._pane_undos.pop())
                did = True
        if not did:
            return "nothing to undo"
        for w in desk.wins:   # (a stack's tab that was away until now is in front again, as it was)
            if (on := fronts.get(tuple(w.panes))) is not None and on in desk.all:
                w.on = on
                top = next((v for v in reversed(desk.wins) if not v.min), None)
                if w is top or not w.min and desk.active in w.tabs:   # (minimized or behind, it stays so)
                    desk.active = on
        front = self.front_child()
        self._tree_host = desk.host_of(self.TREE)   # (docked again as it was, its width too: no dock of now, tree_joined)
        self.after_desk()
        top = next((w for w in reversed(desk.wins) if not w.min), None)
        if top is not None and top.max and not top.back and self.front_child() not in (*top.panes, *top.members):
            self.focus_pane(top.on)               # (back maximized, it covers the one with the keys: it has them)
        elif self.front_child() == front:
            desk.active = None                    # (any other: the one with the keys is in front at the next frame)
        return "undone"

    def pane_back(self, step: tuple) -> None:
        """The panes as an undo step had them (a part torn off: the part windows as they were too)."""
        was, page, data, shut, *both = step
        if both:                              # a part torn off, or W r: the part windows as they were
            self._parts, self._part_rects, self._part_shut = (dict(v) for v in both[0])
        for wid, js in (both[1] if len(both) > 1 else {}).items():   # W r: the process windows' parts too
            if (pg := self.grid_of(wid)) is not None:
                pg.from_json(js)
        if isinstance(was, str) and was.startswith(self.PROC):   # a process window's (gone since: nothing)
            if (g := self.grid_of(was)) is not None:
                g.from_json(data)
                self.panes_changed(owner=was)
            return
        self._shut = shut                     # (the boxes: "grid", pane_undo)
        pages = self.__dict__.get("box_grids") or []
        g = pages[page] if page < len(pages) else None
        if g is not None:
            g.from_json(data)
            if len(both) < 3 and getattr(data, "pages", None):
                self._layout_pages = data.pages   # (every page as it was, with the boxes that have left it since)
                self._need_back = data.need       # (and the room they had: in less, they would be paged anew)
        if len(both) > 2:                     # a layout chosen: what it opened, the tree, every page
            self.layout_back(both[2])
        self.panes_changed()

    def panes_changed(self, before: tuple | None = None, owner: str | None = None) -> None:
        self._grid_rev = self.__dict__.get("_grid_rev", 0) + 1
        if before is not None:
            pages, g = self.__dict__.get("_layout_pages"), self.doc_grid()
            if pages and g is not None and (at := getattr(self, "page", 0)) < len(pages):   # (an undo or a layout not
                self._layout_pages = [*pages[:at], g.to_json(), *pages[at + 1:]]            # drawn yet: this goes on top)
            self.pane_undo(before)
            owner = owner or (before[0] if self.proc_of(before[0]) is not None else None)
        self.save_panes(owner)

    def pane_op(self, op: str, p: str) -> str:
        """min (collapse or expand), max (maximize or restore) or close a pane: what was done."""
        owner = self.owner_of(p)
        g = self.grid_of(owner) if owner is not None else self.doc_grid()
        if g is None or p not in g.panes:
            return "no pane"
        if op == "close" and self.proc_part(p) == "list":
            self.close_proc(owner)   # a process window's listing: the whole window, wherever it is (maximized, beside
            return "closed"          # the tree, restored, or the listing pulled out into a window of its own); the
            #                          details alone close alone
        before, did = self.pane_undo(owner=owner), True
        if op == "min":
            did = g.expand(p) if p in g.collapsed else g.collapse(p)
            said = "expanded" if p not in g.collapsed else "collapsed"
        elif op == "max":
            self.focus_pane(p)                    # the maximized pane is the one with the keys
            did = g.restore() if g.max == p else g.maximize(p)
            said = "maximized" if g.max == p else "restored"
        else:
            said = "closed"
            if owner == self.DOC:   # the last box too: the session's window then says it has none (NO_BOX)
                self.part_place_gone(p)
                self.shut()[p] = None
                if self.__dict__.get("sidebar") and p == getattr(self, "sel", None) and (rest := [b for b in self.order if b != p and b not in self.shut()]):
                    self.sel = rest[0]   # (the tree open, where a process with no box may stay selected: grid_boxes)
            else:
                did = g.close(p)
        if not did:
            return "the last one stays"
        self.panes_changed(before)
        self.pane_focus_kept(g)
        return said

    def pane_focus_kept(self, g: "panes.Grid") -> None:
        """The keys of a pane that was closed go to one that is there."""
        for rec in (self.__dict__.get("_procs") or {}).values():   # a process window's details closed: its listing
            if rec["grid"] is g and rec["z"].get("focus") == "detail" and any(p.endswith("/detail") for p in g.closed):
                rec["z"]["focus"] = "list"
        if self.__dict__.get("_deploys_on") and ("deploys" in g.closed or "deploys" in self.shut()):
            self._deploys_on = False

    def arrange_panes(self, k: str) -> str:
        """Window mode's t, v, o (tiles, columns, rows), r (the default layout; the parts torn off come home), z (undo,
        of the windows too: undo())."""
        if k == "z":
            return self.undo()
        g = self.doc_grid()
        if g is None:
            return "no pane"
        before = self.pane_undo()
        self._pages_stood = {}   # (arranged anew: how the boxes stood in another room before is over)
        if k == "r":
            procs = {wid: r["grid"] for wid, r in (self.__dict__.get("_procs") or {}).items()}
            # the part windows and the process windows' parts as they were: one undo step with the boxes
            before = (*before, self.parts_now(), {wid: pg.to_json() for wid, pg in procs.items()})
            for pg in {id(g): g, **{id(pg): pg for pg in self.__dict__.get("box_grids") or []}}.values():
                pg.reset()                 # (every page: the boxes may stand on others in the room they get back)
            for wid, pg in procs.items():   # each process window's parts as a new one has them (the split saved for
                pg.reset(all=True)           # the next one too)
                self.save_panes(wid)
            a = getattr(self, "a", None)   # the tree's width back to a quarter: it docks afresh (the Desk was reset)
            if isinstance(getattr(a, "windows", None), dict) and a.windows.get("sidebar"):
                a.windows = {**a.windows, "sidebar": {}}
            self.shut().clear()
            self._part_shut = {}
            for wid in list(self.__dict__.get("_parts") or {}):   # every part torn off goes home (plan 4.10); z brings
                self.close_part(wid, home=True)                   # the windows back
        else:
            names = [p for p in self.doc_panes() if p in g.open_panes()]
            cols = {"t": max(1, round(len(names) ** .5 + .2)), "v": len(names), "o": 1}[k]
            rows, at = [], 0
            for n in panes.row_counts(len(names), cols):
                rows.append({"row": names[at:at + n]})
                at += n
            keep = [p for p in g.panes if p not in names]
            g.max = None
            g.collapsed.clear()
            g.root = g._complete(g._tidy(panes.build({"col": rows + keep})), g.default_name(), True)
            if g.layout(g.area).hidden:
                g.from_json(before[2])
                return "no room"
        self.panes_changed(before)
        return {"t": "tiled", "v": "columns", "o": "rows", "r": "reset"}[k]

    def restore_all(self) -> None:
        """Every minimized window and collapsed pane back, nothing maximized (what is closed stays closed): one undo
        step."""
        with self.one_undo():
            self.desk().restore_all()
            g, before = self.doc_grid(), self.pane_undo()
            if g is not None and (g.collapsed or g.max is not None):
                g.collapsed.clear()
                g.max = None
                self.panes_changed(before)

    # The one focus order (Tab is the ring, not a toggle):
    # the tree when it is on screen, then the boxes as drawn (page by page, within a page top to bottom, then left to
    # right, the arrows and Tab agree after boxes were moved too), then round to the sidebar. Tab and
    # Shift+Tab, Process > Next and Previous (they send them), window mode's Tab and the keys row all read these three.
    def screen_boxes(self) -> list[str]:
        """The boxes as drawn: page by page, each page top to bottom, then left to right (a closed box is not in it;
        the deploys box is no stop; a box torn off into a window of its own comes last)."""
        rect, grids, out = self.__dict__.get("_box_rect"), self.__dict__.get("box_grids") or [], []
        for k, page in enumerate(self.__dict__.get("per_page") or []):
            ids, at = [i for i in page if i in self.order], {}
            if rect is not None and k < len(grids):
                g, area, mx = grids[k], grids[k].area, grids[k].max
                g.max = None                      # (the order is the same while one is maximized)
                at = g.layout(rect).panes
                g.area, g.max = area, mx          # (laying a page out for its order must not move it)
            ids.sort(key=lambda i: (at[i][1], at[i][0]) if i in at else (10 ** 6, 0))
            out += ids
        return out + [i for i in self.order if i not in out]

    def part_shows(self, wid: str, p: str) -> bool:
        """Whether a process window shows its listing or details `p`: not closed, nor under the other one maximized."""
        g = self._procs[wid]["grid"]
        return p not in g.closed and g.max in (None, p)

    def focus_ring(self) -> list[str]:
        """Every stop of Tab, in order: "tree" (the process tree, when it is on screen), then screen_boxes(); while
        process windows are beside the tree (in the boxes' place), each one's listing and details instead of the boxes, as
        they are on screen."""
        tree = ["tree"] if self.side_shown() else []
        if stands := [w for w in self.proc_stands() if not self.desk().behind(w)]:
            return [*tree, *(p for wid in stands for p in (f"{wid}/list", f"{wid}/detail")
                             if self.part_shows(wid, p))]
        w = self.desk().win_of(self.DOC)
        if w is not None and w.min:   # (minimized: its boxes are not on screen)
            return tree
        return [*tree, *(p for p in self.screen_boxes() if self.part_window(p) is None)]   # (pulled out: tab_ring's)

    def focus_stop(self) -> str:
        """The stop the keys are at: "tree" while the process tree has them, the part with the keys of a process window
        beside it, else the selected box."""
        if self.side_active():
            return "tree"
        wid = self.front_window()
        return self.proc_focus(wid) if wid in self.proc_stands() else self.sel

    # Tab's ring reaches every window in view (window contract C1): the session window's stops (focus_ring), then each
    # other window shown, in the window list's order (a group's members after their host; a process window's listing
    # and details, each a stop; a stack's shown tab), round at both ends. Minimized and closed ones are not in it. With
    # nothing else open it is the session window's own, as before; a dialog's own Tab (a grouped one's, through its
    # groups) hands on to it at the dialog's end, and a plain list's Tab is the ring's.
    def tab_ring(self) -> list[str]:
        """Every stop of Tab, in order (above)."""
        ring, desk = list(self.focus_ring()), self.desk()
        standing = self.proc_stands()
        for w in desk.windows():
            win = desk.win_of(w["on"])
            if w["state"] in ("min", "closed") or win is None or win not in desk.view:
                continue
            g_ = desk.groups.get(w["on"])   # (a member collapsed in its group is skipped, as a minimized window is)
            folded = set(g_.collapsed) - {g_.max} if g_ is not None else set()
            for n in (w["on"], *w["members"]):
                if n in (self.DOC, self.TREE) or n in standing or n in ring or n in folded:   # (the tree: focus_ring's, when
                    continue                                                       # it shows)
                if self.proc_of(n) == n:   # a process window: its parts at home in it
                    g = self.grid_of(n)
                    drawn = g.tree().names() if g else []   # (as drawn: the listing over its details, or where moved)
                    ring += [p for p in sorted(g.panes, key=lambda p: drawn.index(p) if p in drawn else len(drawn))
                             if self.part_shows(n, p) and self.part_window(p) is None] if g else [n]
                elif self.proc_of(n) is not None and self.part_window(n) != n:
                    continue
                else:
                    ring.append(n)
        return ring

    def tab_stop(self) -> str:
        """The stop of tab_ring the keys are at."""
        fw = self.front_window()
        if not fw or fw == self.TREE or fw in self.proc_stands():
            return self.focus_stop()
        if self.proc_of(fw) == fw:
            return self.proc_focus(fw)
        if fw == "info" and (self.__dict__.get("info") or {}).get("focus") == "details":
            return "info:details"
        return fw

    def focus_step(self, back: bool = False) -> None:
        """Tab / Shift+Tab: the next (previous) stop of the ring, round at both ends; a box's page comes forward. It
        clears the chosen parts (chosen_part): after Tab the window commands act on the window, as before the ring,
        until a part is clicked."""
        (self.__dict__.get("_chosen") or set()).clear()
        ring = self.tab_ring()
        if not ring:
            return
        stop = self.tab_stop()
        at = ring.index(stop) if stop in ring else 0
        p = ring[(at + (-1 if back else 1)) % len(ring)]
        self.focus_pane(p)

    def next_pane(self, back: bool = False) -> None:
        """Window mode's Tab (plan 4.9): the session's panes drawn, then each other window and each window docked into
        a group (the part windows), then the dialogs; the one it stops on gets the keys."""
        rects = self.__dict__.get("_rects", {})
        stops = [*self.focus_ring(), *(["deploys"] if "deploys" in self.doc_panes() else [])]
        stands = self.proc_stands()
        names = [p for p in stops if p in rects] + \
            [w for w in self.desk().panes if (self.part_of(w) is not None or self.proc_of(w) == w) and w in rects
             and w not in stands] + \
            [n for n in self.open_overlays() if n in rects or self.desk().win_of(n) is None]
        if names:
            p = self.active_pane()
            i = names.index(p) if p in names else 0
            self.focus_pane(names[(i + (-1 if back else 1)) % len(names)])

    def active_pane(self) -> str:
        """The pane the window keys act on: the dialog or the part window with the keys (its id), else the main view's
        focused pane."""
        if fw := self.front_window():
            return self.proc_focus(fw) if self.proc_of(fw) == fw else fw
        if self.__dict__.get("_deploys_on") and getattr(self, "deploys", None):
            return "deploys"
        return self.doc_pane()

    def focus_pane(self, p: str | None) -> None:
        """Give a pane the keys (it was clicked, moved, or chosen)."""
        if p is None:
            return
        if p in self.OVERLAYS:
            if p in self.open_overlays() and self.front_window() != p:
                self.front(p)
            if p in ("info", self.DETAILS) and self.__dict__.get("info") is not None:   # (info's or its details' keys)
                self.info["focus"] = "details" if p == self.DETAILS and p in self.open_overlays() else "list"
            return
        if (wid := self.proc_of(p)) is not None:   # a process window or a part of it: the window, that part's keys
            rec = self._procs[wid]
            if rec["tasks"] != self.__dict__.get("tasks"):
                return                                # (parked with its session)
            if p != wid and self.part_window(p) == p:   # its listing pulled out: that window
                wid = p
            self.desk().raise_(wid)
            if self.front_window() != wid:
                self.front(wid)
            if (part := self.proc_part(p)) is not None:
                rec["z"]["focus"] = part
            self.sel = rec["nid"]
            return
        if (part := self.part_of(p)) is not None:   # a part window: the keys go to its part, at home (plan 4.12)
            if p not in (self.__dict__.get("_parts") or {}):
                return                                # (closed since: nothing there to take them)
            self.desk().raise_(p)
            if self.front_window() != p:
                self.front(p)
            p = part
        elif self.front_window():
            self.front("")                            # the session's window (DOC), or a pane of it
        if p == self.DOC:
            return
        self._deploys_on = p == "deploys"
        if p == "deploys":
            return
        if p == self.TREE and self.__dict__.get("sidebar"):
            self.side_focus = True                # the process tree (a click on it, or the ring's stop)
            return
        self.sel, self.side_focus = p, False

    def show_pane(self, p: str) -> None:
        """The window list's click (and View, Windows): a closed, collapsed or minimized one back, any to the front, with
        the keys. A pane torn off: its part window (shown again if parked: plan 4.12). One undo step."""
        with self.one_undo():
            self._show_pane(p)

    def _show_pane(self, p: str) -> None:
        if p == self.DETAILS and self.__dict__.get("info") is not None:   # info's details closed: open again (where
            self.info.pop("shut", None)                                    # they were, docked into info)
            self.info_targets()
        if self.proc_part(p) == "detail" and self.part_window(p) is None and p in self.grid_of(self.proc_of(p)).closed:
            pw = self.proc_of(p)                       # a process window's details closed: open again where they were,
            before = (*self.pane_undo(owner=pw), self.parts_now())   # in a window of their own or in their window
            if self.part_back(p) is None:
                self.grid_of(pw).open(p)
            self.panes_changed(before)
            self.focus_pane(p)
            return
        if (wid := self.part_window(p) or (p if self.part_of(p) is not None else None)) is not None:
            if wid in (self.__dict__.get("_parked") or ()):
                self._parked.discard(wid)
                self.__dict__.setdefault("_show", []).append(wid)   # (back in the Desk's panes at the next frame)
            desk = self.desk()
            if (host := desk.host_of(wid)) not in (None, wid) and wid in desk.groups[host].collapsed:
                desk.step("up", wid)                # docked and collapsed in its group: expanded
            desk.activate(wid)                      # torn off: its window, in front
            self.focus_pane(wid)
            return
        if p in (self.__dict__.get("_part_shut") or {}) and p in self.shut():   # closed as a window of its own: open
            before = (*self.pane_undo(), self.parts_now())                         # again there, in front
            wid = self.part_back(p)
            self.panes_changed(before)
            self.focus_pane(wid)
            return
        sw = self.desk().win_of(self.DOC)
        if sw is not None and sw.min and p in self.doc_panes() and self.proc_standing() is not None:
            self.desk().activate(self.DOC)   # minimized: its group back whole, the processes in the boxes' place too
            return                           # (window contract G3)
        if p in self.doc_panes() and p in (self.__dict__.get("_ns_all") or self.__dict__.get("_ns") or {}) \
                and p != "finished" and self.proc_standing() is not None:
            if p in self.shut():             # a box chosen while process windows are in the boxes' place: its process
                before = self.pane_undo()    # shows there with them (a closed box is open again when the boxes are back)
                self.shut().pop(p, None)
                self.panes_changed(before)
            self.drill(p)
            return
        if p in self.doc_panes() and self.proc_standing() is not None:
            self.show_apart(p)               # (the finished agents, the deploys: no process to show in its place)
            return
        desk = self.desk()
        host = desk.host_of(p)
        if host not in (None, p) and host in desk.groups and p in desk.groups[host].collapsed:
            desk.step("up", p)                    # a member collapsed in its group: expanded
        if p not in self.OVERLAYS and (w := desk.win_of(self.DOC)) is not None and w.min:
            desk.activate(self.DOC)               # (first: a dialog stacked with it, back too, would take the keys)
        self.focus_pane(p)
        if p in self.OVERLAYS:
            self.__dict__.setdefault("_show", []).append(p)
            return
        g, state = self.doc_grid(), self.pane_state(p)
        if state == "closed":
            before = self.pane_undo()
            self.shut().pop(p, None)
            self.panes_changed(before)
        elif state == "min" and g is not None and p in g.collapsed:
            self.pane_op("min", p)
        if g is not None and g.max is not None and p in g.open_panes():
            g.max = p

    def show_apart(self, p: str) -> None:
        """A box with no process window of its own, chosen while process windows are in the boxes' place: pulled out into
        a window of its own over them, so it shows and they stay."""
        desk, before = self.desk(), self.pane_undo()
        self.shut().pop(p, None)
        w, h = max(windows.MIN_W, desk.W * 3 // 5), max(windows.MIN_H, desk.H * 3 // 5)
        self.tear_off(p, ("float",), desk.fit([(desk.W - w) // 2, (desk.H - h) // 2, w, h]), before)

    # The window list's entries (plan 4.11; the prototype's chip rule): a click shows one and gives it the keys; a click
    # on the one that has them collapses that pane (a docked window: in its group) or minimizes that window; a
    # double-click maximizes or restores it. It never closes anything: View > Panes, W w and q do.
    NO_ROOM = "no room for it in its window: make the window larger"

    def list_click(self, p: str) -> None:
        """A click on the window list's entry `p` (a pane of the session's window, or another window's id)."""
        now, last = time.time(), self.__dict__.get("_list_click")
        state = lambda: next((w["state"] for w in self.window_rows() if w["on"] == p), None)
        if last is not None and last[0] == p and 0 <= now - last[1] <= DOUBLE_CLICK:
            self._list_click = None
            with self.one_undo():
                if last[2] is not None and last[2] == self.__dict__.get("_undo_n"):
                    self.undo()                   # what the first click did (collapsed it), taken back
                self._show_pane(p)
                # maximized, or restored when it was before the first click (a click on a pane while another is
                # maximized maximizes it instead: then there is nothing more to do)
                said = "maximized" if state() == "max" and last[3] != "max" else self.entry_op("max", p)
            self.flash(said)
            return
        was, n = state(), self.__dict__.get("_undo_n")
        w = next((w for w in self.window_rows() if w["on"] == p), None)
        act = self.active_pane()   # (a part of a window with the keys, at home there: that window has them)
        if w is not None and (act in w["panes"] or self.part_window(act) is None and self.proc_of(act) in w["panes"]) \
                and w["state"] not in ("min", "closed"):
            self.flash(self.entry_op("min", p))
        else:
            self.show_pane(p)
            if p == self.TREE and was not in ("closed", "min") and p not in self.__dict__.get("_rects", {}):
                self.flash(self.NO_ROOM)
        done = self.__dict__.get("_undo_n")
        self._list_click = (p, now, done if done != n else None, was)

    def entry_op(self, op: str, p: str) -> str:
        """min or max on a pane or a window, as the window list and View > Panes have them (what was done): a pane of the
        session's window collapses or expands (a maximized one restores), or maximizes or restores (a collapsed one
        expands), as Ctrl+arrows do; a window docked into a group the same within its group; any other window
        minimizes, or maximizes or restores."""
        desk = self.desk()
        if p in self.doc_panes() or (self.proc_part(p) is not None and self.part_window(p) is None):
            g = self.grid_of(self.owner_of(p)) if self.proc_part(p) is not None else self.doc_grid()
            if g is None or p not in g.panes:
                return "no pane"
            if len(g.open_panes()) < 2 and p in g.open_panes():   # alone in its window: the window
                said = desk.command("m" if op == "min" else "x", self.owner_of(p))
                self.after_desk()
                return said or ""
            if op == "min":
                return self.pane_op("max" if g.max == p else "min", p)
            return self.pane_op("min" if p in g.collapsed else "max", p)
        host = desk.host_of(p)
        if host is not None and host != p:
            g = desk.groups[host]
            # (Ctrl+↓ and Ctrl+↑ there: ↓ restores a maximized one, else collapses; ↑ expands a collapsed one, else
            # maximizes)
            way = ("up" if p in g.collapsed else "down") if op == "min" else "down" if g.max == p else "up"
            if not desk.step(way, p):
                return "no room" if way == "up" else "nothing to do"
            self.after_desk()
            return "maximized" if g.max == p else "collapsed" if p in g.collapsed else "restored"
        said = desk.command("m" if op == "min" else "x", p)
        self.after_desk()
        return said or ""

    def member_op(self, op: str, p: str) -> str:
        """A docked window's own - and □ (own_marks): min collapses it in its group (a maximized one too: it does not take
        two presses), or shows a collapsed one again; max maximizes it there or restores it. The others stay, and - leaves
        the keys where they are unless they were on it. Process details at home in their window: as entry_op."""
        desk = self.desk()
        g = desk.groups.get(desk.host_of(p))
        if g is None or self.proc_part(p) is not None and self.part_window(p) is None:
            return self.entry_op(op, p)
        if op == "max" or p in g.collapsed:
            did = desk.member_step(p, "down" if g.max == p else "up")
            self.after_desk()
            return ("maximized" if g.max == p else "restored") if did else "no room"
        me = self.active_pane()
        with self.one_undo():
            if g.max == p:
                desk.member_step(p, "down")
            did = desk.member_step(p, "down")
        if me != p and self.proc_of(me) != p and me in self.__dict__.get("_rects", {}):
            self.focus_pane(me)
        else:
            self.after_desk()
        return "collapsed" if did else "the last one stays"

    def close_pane(self, p: str | None) -> None:
        """A window's X (or window mode's w): a dialog closes, a process window closes; any other pane is only hidden
        (never the process), and the window list, View, Reset or a question on it bring it back."""
        if p == self.DOC and (m := self.group_keys()) != self.DOC:
            self.close_pane(m)     # the group's X: the member with the keys closes, never the session's window (window
            #                        contract D6)
        elif p in self.OVERLAYS:
            self.close_overlay(p)
        elif p == self.DOC and (wid := self.proc_standing()) is not None:
            self.close_proc(wid)   # the X on the session's title line while a process stands in: that process, never
            #                        the session (Q4: "closes the process (never the session)")
        elif p == self.DOC and (b := self.lone_box()) is not None:
            self.close_pane(b)     # its one box on its title line: that box (the session's window shows it has none)
        elif p == self.DOC:
            self.flash(keyset.shown("the session window stays: «q» quits"))
        elif p == self.TREE:                         # the process tree: closed, as v closes it (v opens it again)
            if self.__dict__.get("sidebar"):
                self.toggle_sidebar()
                self.remember()
        elif p is not None and self.proc_of(p) == p:   # a process window: it closes
            self.close_proc(p)
        elif p is not None and (self.part_of(p) is not None or self.part_window(p) is not None):
            self.close_part(self.part_window(p) or p)   # torn off: its window closes, the part goes home closed
        elif p is not None and (said := self.pane_op("close", p)) not in ("closed", "back"):
            self.flash(said)

    def group_keys(self) -> str:
        """The member of the session window's group with the keys, or that had them last while another window has
        them (the tree, a docked dialog, a process window in the boxes' place); DOC: the session's own boxes, or no
        member."""
        desk = self.desk()
        mine = desk.win_of(self.DOC)
        if mine is None or not mine.docked:
            return self.DOC
        for n in [self.front_child(), *reversed(self.__dict__.get("_recent") or [])]:
            n = n or self.DOC
            if desk.win_of(n) is mine:
                return n
        return self.DOC

    def pane_name(self, p: str) -> str:
        """A window's name in the window list and on a tab (a part window's: its part's; a process window's: its
        process's, its parts "listing" and "details"; its listing pulled out into a window of its own: the process's,
        its details there: "details" and the process's, as those windows' titles say)."""
        if (wid := self.proc_of(p)) is not None:
            if p != wid and self.part_window(p) != p:
                return "listing" if self.proc_part(p) == "list" else "details"
            n = self.proc_node(wid)
            name = n.title if n is not None else self._procs[wid]["nid"]
            name = f"details · {name}" if self.proc_part(p) == "detail" else name
            return name if cell_len(name) <= self.LABEL_CELLS else one_line(name, self.LABEL_CELLS)
        p = self.part_of(p) or p
        if p in self.PANE_NAMES:
            return self.PANE_NAMES[p]
        n = (self.__dict__.get("_boxes") or {}).get(p) or (self.__dict__.get("_ns") or {}).get(p)
        name = n.title if n is not None else p
        return name if cell_len(name) <= self.LABEL_CELLS else one_line(name, self.LABEL_CELLS)

    def pane_mark(self, p: str) -> str:
        """A process box's state mark ahead of its name on a tab and in the window list (the spinner while it runs), so
        one that is minimized, closed or behind another still shows it; none for the other panes (a process window's: its process's)."""
        if (wid := self.proc_of(p)) is not None:
            n = self.proc_node(wid) if p == wid or self.part_window(p) == p else None
            return "" if n is None else f"{self.spin_mark(n) or state_icon(n.state, self.icon_set(), n.kind)} "
        p = self.part_of(p) or p
        n = None if p in self.PANE_NAMES else (self.__dict__.get("_boxes") or {}).get(p) or (self.__dict__.get("_ns") or {}).get(p)
        return "" if n is None else f"{self.spin_mark(n) or state_icon(n.state, self.icon_set(), n.kind)} "
