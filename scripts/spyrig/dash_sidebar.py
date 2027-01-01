"""The process tree as a window: the Desk window "tree", docked by default into the
session's window at its left, a quarter of it (redesign phase 3's sidebar, which was a region of that window). Whether
it is open, where it goes, whether it is on screen, and its keys: it has them as any window does, the window with them
being the last of _recent (DeskMixin.front_window); side_focus says so."""
from __future__ import annotations

from spyrig import panes
from spyrig.lists import half_page


class SidebarMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state (`sidebar`, and "tree" in
    `_recent`) is the Dashboard's own (SessionMixin.open_state); the class attributes are what a Dashboard built without
    it reads."""
    sidebar = False      # the process tree is open (its window is named on the Desk: docked, floating or minimized)

    TREE = "tree"        # its Desk window (and pane) id
    SIDE_MIN = (24, 4)   # its least size; docked beside the boxes it gives way below this and the boxes' (47 cells)
    SIDE_SHARE = 0.25    # docked by default: a quarter of the session's window

    def tree_share(self) -> float:
        """The share of the session's window the tree docks with by default: the width saved (a.windows["sidebar"],
        the grid of "tree" beside "boxes" that phase 3 saved, so an older build reads it), else a quarter."""
        g = panes.Grid({"tree": self.SIDE_MIN, "boxes": self.BOX_MIN},
                       {"all": (0, {"row": [("tree", 1), ("boxes", 3)]})}, shared=True)
        g.from_json(self.saved_panes("sidebar").get("panes"))
        root = g.tree()
        w = {k.name: k.w for k in root.kids} if root.axis == "row" else {}
        t, b = w.get("tree"), w.get("boxes")
        return t / (t + b) if t and b and 0.05 < t / (t + b) < 0.95 else self.SIDE_SHARE

    def tree_float(self, W: int, H: int) -> tuple:
        """Where the tree window floats when nothing placed it (it docks at once: this is only its window's default)."""
        w = min(W, max(self.SIDE_MIN[0], W // 4))
        return (0, 0, w, max(1, H))

    def tree_place(self) -> bool:
        """At a frame, the tree window open and placed by nobody (just opened, or after W r): docked into the session's
        window at its left (at the left of its whole group, the dialogs docked there too), with its share. Not an undo
        step. Whether it docked."""
        desk = self.desk()
        w = desk.win_of(self.TREE)
        if w is None or not w.default or desk.host_of(self.TREE) is not None:
            return False
        desk.mins[self.TREE] = self.SIDE_MIN
        if "_tree_loaded" not in self.__dict__:   # (the first time: where it was saved, a.windows["treewin"])
            self._tree_loaded = True
            if self.tree_load(self.saved_panes("treewin")):
                return True
        return desk.join(self.TREE, self.DOC, "left", self.tree_share())

    TREE_SIDES = ("top", "right", "bottom")   # docked into the session's window other than at its left (treewin "side")

    def tree_load(self, rec: dict) -> bool:
        """The tree where a.windows["treewin"] says it was (tree_where): docked into the session's window at another
        side, with its share of the session's room; floating at fractions of the workspace; at a frame edge; minimized
        (a window of its own). Not an undo step. False: nothing (readable) saved there: it docks at the left."""
        desk = self.desk()
        if rec.get("side") in self.TREE_SIDES:
            share = rec.get("share")
            share = share if isinstance(share, (int, float)) and 0 < share < 1 else None
            return desk.join(self.TREE, self.DOC, rec["side"], share)
        ok = desk.place_free(self.TREE, rec["free"]) if "free" in rec else \
            desk.place_edge(self.TREE, rec["edge"]) if "edge" in rec else False
        if ok and rec.get("min"):                  # minimized as it was: the keys (given it at the start) not its
            desk.win_of(self.TREE).min = True
            show = self.__dict__.get("_show") or []
            show[:] = [n for n in show if n != self.TREE]
            self.side_focus = False
        return ok

    @staticmethod
    def same_place(a, b) -> bool:
        """Two treewin records that say the same place, to the cell (fractions read back through a fitted rect differ in
        the last digits: a start must not write the file again)."""
        if not isinstance(a, dict) or not isinstance(b, dict) or set(a) != set(b):
            return a == b
        for k in a:
            x, y = a[k], b[k]
            if isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
                if any(not isinstance(u, (int, float)) or not isinstance(v, (int, float)) or abs(u - v) > 0.01
                       for u, v in zip(x, y)):
                    return False
            elif isinstance(x, float) and isinstance(y, (int, float)):
                if abs(x - y) > 0.01:
                    return False
            elif x != y:
                return False
        return True

    def tree_where(self) -> dict | None:
        """What a.windows["treewin"] holds for the open tree (design tree-drill 2.4): None docked into the session's
        window at its left (the default, its width in "sidebar"); {"side", "share"} docked into it at another side;
        {"free": fractions} floating, {"edge": fractions} at a frame edge, "min" when minimized. An older build drops
        the key (it docks the tree at the left again). Anywhere else (docked into another window): as docked."""
        desk = self.desk()
        w, host = desk.win_of(self.TREE), desk.host_of(self.TREE)
        if w is None:
            return None
        if host is not None:
            ms = desk.member_rects   # (processes beside the tree are in the boxes' place, together)
            t, s = ms.get(self.TREE), ms.get(self.DOC) or desk.stand_room(self.DOC)
            if host != self.DOC or t is None or s is None or t[0] < s[0]:
                return None
            side = "top" if t[1] < s[1] else "bottom" if t[1] > s[1] else "right"
            ax = 1 if side != "right" else 0
            return {"side": side, "share": round(t[2 + ax] / max(1, t[2 + ax] + s[2 + ax]), 4)}
        out = {}
        if w.dock:
            out["edge"] = list(w.dock)
        elif w.free and desk.W and desk.H:
            out["free"] = [round(v / d, 4) for v, d in zip(w.free, (desk.W, desk.H, desk.W, desk.H))]
        if w.min:
            out["min"] = True
        return out or None

    @property
    def side_focus(self) -> bool:
        """The keys are meant for the tree: it is the window with them (front_window), or would be if it were on screen
        (the intent is kept while a narrow window hides it, so it has them again when the room is back)."""
        return self.front_window(hidden=True) == self.TREE

    @side_focus.setter
    def side_focus(self, on: bool) -> None:
        """Give the tree the keys (in front of every window, as a click gives a window them), or take them from it: to
        the session's window when it had them, else it only leaves the line of windows that had them."""
        rec = self.__dict__.setdefault("_recent", [])
        if on:
            self.front(self.TREE)
            return
        if self.TREE in rec:
            had = rec[-1] == self.TREE
            rec.remove(self.TREE)
            if had:
                rec.append("")

    def tree_joined(self) -> bool:
        """At a frame: the tree docked since the last one at the left of the session's window (dragged onto its left
        band, W d), as a member of its own beside the rest: back to the sidebar's shape, its share (tree_share: the
        width saved, else a quarter). Not an undo step (the dock is). Whether it changed."""
        desk = self.desk()
        host, was = desk.host_of(self.TREE), self.__dict__.get("_tree_host", self.DOC)
        self._tree_host = host
        g = desk.groups.get(self.DOC) if host == self.DOC and was != self.DOC else None
        root = g.own() if g is not None else None
        if root is None or root.axis != "row" or not root.kids or root.kids[0].name != self.TREE:
            return False
        self.tree_shape(root, self.tree_share())
        desk._touch()
        return True

    def side_shown(self) -> bool:
        """Whether the tree is on screen: open, and room for it (side_room)."""
        return bool(self.__dict__.get("sidebar")) and self.side_room()   # (by the window's width, not by the last frame's rects: the keys row of the first frame, or of the one after `v`, must already be right)

    def side_room(self) -> bool:
        """Whether the tree window has room: docked into the session's window (or about to be, at the next frame), the
        group is wide enough for it (it gives way first: 47 cells, its 24 and the boxes' sharing a line); placed by
        the user elsewhere, it is not minimized."""
        desk = self.desk()
        tw, host = desk.win_of(self.TREE), desk.host_of(self.TREE)
        if host is None and tw is not None and not tw.default:
            return not tw.min
        w = desk.win_of(self.DOC) if host is None else desk.win_of(host)
        if w is not None and w.min:
            return host is None and tw is not None and tw in desk.view   # (minimized with the window it is docked into;
            #                                        never docked, it floats there)
        rect = tuple(int(v) for v in w.rect) if w is not None and w.rect else None
        if not rect or not rect[2]:
            return True
        memo = self.__dict__.get("_frame_memo")   # (asked several times a frame, by the keys row, focus and drawing)
        key = ("side_room", rect, host)
        if memo is not None and (got := memo.get(key)) is not None:
            return got
        g = desk.groups.get(host) if host is not None else None
        if g is None:
            got = rect[2] >= self.SIDE_MIN[0] + self.BOX_MIN[0] - 1
        else:
            area, closed = g.area, set(g.closed)
            g.closed.discard(self.TREE)            # (closed in its group while it was not open: back at the next frame)
            got = self.TREE in g.layout(rect).panes
            g.area, g.closed = area, closed        # (asking must not move it)
        if memo is not None:
            memo[key] = got
        return got

    def show_sidebar(self) -> None:
        """Open the tree with the keys in it (the setting stays on when the window is too narrow, and says so); a
        window with the keys (a dialog, a process window: the settings, View > Process tree over a maximized process
        window: the key v no longer reaches here from a process window, take_one) keeps them,
        the tree has them next, as the window behind it."""
        keep = self.front_window()
        self.sidebar = self.side_focus = True
        if keep and keep != self.TREE:
            self.front(keep)
            # process windows maximized over the frame would hide the tree opened behind them: they move beside it, as a
            # drill-in with the tree on screen shows them (the key v there: tree_from_proc)
            if self.proc_of(keep) == keep and self.proc_maxed(keep):
                self.procs_beside()
        if not self.side_room():
            self.flash("no room for the process tree: it shows when the window is wider")

    def tree_from_proc(self) -> None:
        """v in a maximized process window: the tree beside it, with the keys, and every maximized process window back in
        the boxes' place; no room for the tree: it says so and nothing changes."""
        if self.procs_beside():
            self.side_focus = True
        else:
            self.flash("no room for the process tree: it shows when the window is wider")

    def toggle_sidebar(self) -> None:
        """v: open the tree (with the keys) where it was last put, or close it (the keys go to the boxes); minimized
        (alone, or with the window it is docked into), it comes back with the keys."""
        w = self.desk().win_of(self.TREE)
        if self.__dict__.get("sidebar") and w is not None and w.min:
            self.desk().activate(self.TREE)
            self.side_focus = True
        elif self.__dict__.get("sidebar"):
            self.sidebar = self.side_focus = False
        else:
            self.show_sidebar()

    def side_active(self) -> bool:
        """Whether the keys are in the tree: open, on screen, and it has them (side_focus is the intent: kept while a
        narrow window hides it, so it has them again when the room is back)."""
        return bool(self.__dict__.get("sidebar")) and self.front_window() == self.TREE

    def side_step(self, by: int) -> None:
        """The selection `by` rows along the tree, clamped (↑ ↓, the wheel over the tree)."""
        rows = self.__dict__.get("tree_order") or []
        if rows:
            at = rows.index(self.sel) if self.sel in rows else 0
            self.sel = rows[max(0, min(len(rows) - 1, at + by))]

    def side_key(self, k: str) -> bool:
        """A key while the tree has the keys; False: not one of its own (the main screen's keys follow)."""
        k, page = half_page(k, max(1, self.__dict__.get("_tree_room", 11) - 1))
        was = getattr(self, "sel", None)
        if k in ("up", "down"):
            self.side_step(-1 if k == "up" else 1)
        elif k in ("pgup", "pgdn"):
            self.side_step(-page if k == "pgup" else page)
        elif k in ("home", "end"):
            self.side_step(-10 ** 6 if k == "home" else 10 ** 6)
        elif k in ("left", "right"):
            self.tree_fold_key(k)   # ← folds (or goes to the parent), → unfolds (or goes to the first child)
        elif k in ("enter", "z"):
            self.drill(self.sel)   # the process in a window of its own (redesign phase 2)
        elif k == "esc" and (wid := self.proc_standing()) is not None:
            self.focus_pane(wid)       # the keys go to the process window beside it that had them last
        elif k == "esc":
            self.side_focus = False    # the keys go back to the boxes
        else:
            return False
        if self.sel != was:
            self.proc_follow()         # its window comes forward when it is open; none opens
        return True

    def tree_shape(self, root, share: float) -> None:
        """The docked tree's leaf in `root` (a row, it first or among its kids) at `share` of the session's room beside
        it (Desk.join's share), the others as they are; no session beside it: of the whole row."""
        leaf = next(k for k in root.kids if k.name == self.TREE)
        doc = next((k for k in root.kids if k.name == self.DOC), None)
        if doc is not None:
            both = leaf.w + doc.w
            leaf.w, doc.w = both * share, both * (1 - share)
        else:
            leaf.w = sum(k.w for k in root.kids if k is not leaf) * share / (1 - share)

    def tree_width_reset(self, at: tuple) -> bool:
        """A double-click on the line between the docked tree and what it is docked beside: the tree back to its
        default share, a quarter (any other line between members evens its two sides). Remembered
        (W z). False: not the tree's line."""
        desk = self.desk()
        host = desk.host_of(self.TREE)
        g = desk.groups.get(host) if host is not None else None
        h = g.hit(*at) if g is not None else None
        if h is None or not h.splitters or self.TREE not in (*h.splitters[0].before, *h.splitters[0].after):
            return False
        root = g.own()
        leaf = next((k for k in root.kids if k.name == self.TREE), None) if root.axis == "row" else None
        if leaf is None:
            return False
        before = desk._snapshot()
        self.tree_shape(root, self.SIDE_SHARE)
        desk.remember(before)
        desk._touch()
        return True
