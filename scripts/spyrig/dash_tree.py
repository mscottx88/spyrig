"""The process tree (a window, docked by default at the session's window's left): folding, sort order, the rows."""
from __future__ import annotations

from rich.text import Text
from rich.cells import cell_len
from rich import box
from spyrig.theme import state_icon
from spyrig.model import TREE_METER_CELLS
from spyrig.prefs import SORTS
from spyrig.render import GaugePanel, GridRows, FRAME_CACHE_ON, text_sig
from spyrig.lists import follow_view, range_note


class TreeMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    def tree_ids(self, ns: dict[str, Node]) -> list[str]:
        """The nodes the tree shows: the main session and, under it, everything whose owner is shown."""
        out, todo = [], ["main"] if "main" in ns else []
        while todo:
            nid = todo.pop()
            out.append(nid)
            todo.extend(k.id for k in self.kids(ns, nid))
        return out

    def live_count(self, ns: dict[str, Node]) -> int:
        """The header's "N processes" ("1 process"): the live nodes the tree shows (the main session unless dead, agents working
        or waiting, commands and monitors running, quiet or queued); finished ones shown are not counted."""
        return sum(ns[k].live for k in self.tree_ids(ns))

    def kids(self, ns: dict[str, Node], pid: str) -> list[Node]:
        ks = [n for n in ns.values() if n.owner == pid]
        return sorted(ks, key=lambda n: (n.kind not in ("shell", "monitor"), n.finished, *self.order_key(n)))

    # ---------- folding the tree ----------
    def nav_order(self) -> list[str]:
        """The ids the selection keys step through: the grid's boxes."""
        return self.order

    def unhide_sel(self, ns: dict[str, Node]) -> None:
        """The selection inside a folded node moves to that node (the folded ancestor nearest the main session)."""
        fold, chain, n = self.__dict__.setdefault("_tree_fold", set()), [], ns.get(getattr(self, "sel", ""))
        while n is not None and n.owner and n.owner in ns and n.owner not in chain:
            chain.append(n.owner)
            n = ns[n.owner]
        for a in reversed(chain):
            if a in fold:
                self.sel = a
                return

    def tree_fold_key(self, k: str) -> bool:
        """Sidebar ← →: ← folds the selected node, or (folded, or a leaf) goes to its parent; → unfolds it, or
        (unfolded) goes to its first child."""
        ns = self.__dict__.get("_ns") or {}
        n = ns.get(getattr(self, "sel", ""))
        if n is None:
            return False
        fold, ks = self.__dict__.setdefault("_tree_fold", set()), self.kids(ns, n.id)
        if k == "left":
            if ks and n.id not in fold:
                fold.add(n.id)
            elif n.owner and n.owner in ns:
                self.sel = n.owner
        elif ks and n.id in fold:
            fold.discard(n.id)
        elif ks:
            self.sel = ks[0].id
        return True

    def tree_fold_all(self, collapse: bool) -> None:
        """- folds every node under the main session (main and its agents show); = unfolds everything. All or nothing,
        like help, settings and info's - / =: a second - no longer folds the main session too."""
        ns = self.__dict__.get("_ns") or {}
        fold = self.__dict__.setdefault("_tree_fold", set())
        if not collapse:
            fold.clear()
            return
        fold |= {n.id for n in ns.values() if n.id != "main" and self.kids(ns, n.id)}
        self.unhide_sel(ns)

    def tree_fold_toggle(self, nid: str) -> None:
        """A click on a node's ▾/▸ mark."""
        fold = self.__dict__.setdefault("_tree_fold", set())
        fold.symmetric_difference_update({nid})
        self.unhide_sel(self.__dict__.get("_ns") or {})

    def sort_mode(self) -> str:
        """Sort setting: "started" (default) keeps each process where it first appeared, oldest first, so the boxes
        and the cursor stay put; "activity" puts the most recently active first (they move as they write)."""
        v = getattr(getattr(self, "a", None), "sort", "started")
        return v if v in SORTS else "started"

    def order_key(self, n: Node) -> tuple:
        """Where a process sorts among its own group (live or finished): its start, or its last activity; the id breaks
        ties, so equal times sort the same way on every refresh."""
        return (n.age, n.id) if self.sort_mode() == "activity" else (n.started, n.id)

    def toggle_wrap(self) -> bool:
        """u (superseding "Alt+Z is used in VS Code for this": "go without an Alt+Z combo, that also
        does not collide with existing keybindings"): the e viewer in front wraps or unwraps its lines (w there too); anywhere else the details panes do (a process window's: the Wrap details setting, saved). Unwrapped, ←→ and the bar along the bottom scroll them sideways."""
        if self.overlay_name() == "viewer" and self.__dict__.get("viewer") is not None:
            v = self.viewer
            v["wrap"], v["dx"] = not v["wrap"], 0
            return True
        self.a.wrap_details = not self.opt("wrap_details")   # (as the settings row would, without rebuilding the boxes)
        for r in (self.__dict__.get("_procs") or {}).values():
            r["z"]["dx"] = 0
        self.flash("details: " + ("lines wrapped" if self.opt("wrap_details") else "whole lines, ←→ scroll"))
        self.remember()
        return True

    def wrap_shown(self) -> bool:
        """Whether the text u acts on wraps: the viewer's in front, else the details' (the View menu's check)."""
        if self.overlay_name() == "viewer" and self.__dict__.get("viewer") is not None:
            return bool(self.viewer["wrap"])
        return self.opt("wrap_details")

    def hscroll(self, state: dict, k: str, cols: int | None = None) -> bool:
        """← / → in an unwrapped text pane (`state`: a process window's z or the viewer's, as it was last drawn: dw its width, dxmax
        how far it goes): a quarter of the pane sideways, or `cols` (the wheel). False when the pane does not scroll
        sideways (wrapped, or every line fits), so the key does what it did before."""
        if not state.get("dxmax"):
            return False
        step = cols or max(1, state.get("dw", 40) // 4)
        state["dx"] = max(0, min(state["dxmax"], state.get("dx", 0) + (step if k == "right" else -step)))
        return True

    def tree_rows(self, ns: dict[str, Node]) -> None:
        """The tree's rows (id, label, details), the selection kept on one of them."""
        rows: list[tuple[str, Text, Text]] = []
        lead_of: dict[str, str] = {}
        short: dict[str, tuple] = {}   # row -> (where its title starts and ends in the label, its details without the gauge)
        fold = self.__dict__.setdefault("_tree_fold", set())   # folded node ids: kept across refreshes, never saved
        gap = " " * (cell_len(self.ic("fold_open")) + 1)
        def hidden(nid: str) -> int:
            return sum(1 + hidden(k.id) for k in self.kids(ns, nid))
        def walk(n: Node, prefix: str, last: bool, root: bool):
            lead = "" if root else prefix + self.ic("tree_last" if last else "tree_branch")
            lead_of[n.id] = lead
            label = Text(lead, style=self.th["dim"])
            ks = self.kids(ns, n.id)
            folded = bool(ks) and n.id in fold
            # a node with children folds (▾ open, ▸ folded with how many it hides); a click on the
            # mark toggles it, ← → fold and unfold, - / = all. Leaves keep the mark's room, so titles line up.
            if ks:
                label.append(self.ic("fold_closed" if folded else "fold_open"), style=self.row_style(self.th["dim"], ("fold", n.id)))
                label.append(" ")
            else:
                label.append(gap)
            spin = self.spin_mark(n)
            label.append(f"{spin or state_icon(n.state, self.icon_set(), n.kind)} {n.title}", style=self.th[self.role(n)])
            titled = (len(label) - len(n.title), len(label))
            if folded:
                label.append(f" ({hidden(n.id)})", style=self.th["dim"])
            if n.perm:
                label.append(f"  {self.ic('permission')} " + ("" if n.perm.startswith("MCP input") else "permission: ") + n.perm,
                             style=self.wait_style([n.perm_key], self.th["warn"]))
            if n.unread:
                label.append(f"  {self.ic('unread')} {n.unread if n.kind == 'main' else ''}".rstrip() + " unread", style=self.th["warn"])
            if n.idle:
                label.append(f"  {self.ic('your_turn')} your turn", style=self.th["dim"])
            if n.turn_failed:
                label.append(f"  {self.ic('failed')} turn failed: {n.turn_failed}", style=self.th["fail"])
            if n.compacting:
                label.append(f"  {self.ic('compacted')} compacting…", style=self.th["warn"])
            if (em := self.error_mark(n)) is not None:
                label.append("  ")
                label.append_text(em)
            info = Text.assemble((n.sub(self.icon_set(), spin), self.th[self.role(n)]))
            self.style_bar(info, n, self.th[self.role(n)], at=0)   # the tree's bar shades like the box's
            short[n.id] = (*titled, info)
            if self.has_gauge(n):   # the ctx gauge, short: the same bar as the box's
                info = Text.assemble(self.ctx_text(n, TREE_METER_CELLS), (" · ", self.th["dim"]), info)
            rows.append((n.id, label, info))
            if folded:
                return
            for i, k in enumerate(ks):
                walk(k, "" if root else prefix + ("   " if last else self.ic("tree_pipe")), i == len(ks) - 1, False)
        walk(ns["main"], "", True, True)
        self.tree_order = [r[0] for r in rows]
        if self.sel not in self.tree_order:
            self.unhide_sel(ns)          # inside a folded node: the folded node takes the selection
        if self.sel not in self.tree_order and self.sel in ns:   # (the selection may be a box that has no row: finished agents)
            self.sel = self.tree_order[0]
        self._tree_rows, self._tree_lead, self._tree_short = rows, lead_of, short

    def tree_row_fit(self, rid: str, label: Text, info: Text, room: int) -> Text:
        """A tree row of `room` cells, its details at the right: what does not fit goes, the gauge first, then details
        past 16 cells, then the title past 16, then the rest of both; the mark and what waits on you stay longest. The
        rows are built again every frame (a spinner turns in them), so a row already fitted is reused when its text,
        its styles and its room are the same: the fitting is most of what the sidebar costs a frame."""
        a, b, short = self._tree_short[rid]
        key = (rid, room, text_sig(label), text_sig(info), a, b, text_sig(short)) if FRAME_CACHE_ON else None
        memo = self.__dict__.setdefault("_tree_fits", {})
        if key is not None and (got := memo.get(key)) is not None:
            return got.copy()
        row = self._tree_row_fit(rid, label, info, room)
        if key is not None:
            if len(memo) >= 512:
                memo.clear()
            memo[key] = row.copy()
        return row

    def _tree_row_fit(self, rid: str, label: Text, info: Text, room: int) -> Text:
        if label.cell_len + info.cell_len >= room:
            a, b, info = self._tree_short[rid]
            info = info.copy()
            for least in (16, 0):
                over = label.cell_len + 1 + info.cell_len - room
                if over > 0:
                    info.truncate(max(least, info.cell_len - over), overflow="ellipsis")
                over = label.cell_len + 1 + info.cell_len - room
                if over > 0 and b > a:
                    title = label[a:b]
                    title.truncate(max(least or 1, title.cell_len - over), overflow="ellipsis")
                    label, b = label[:a] + title + label[b:], a + len(title)
            if info.cell_len < 2:
                info = Text()
        row = Text(no_wrap=True, overflow="ellipsis")
        row.append_text(label)
        row.append(" " * max(0, room - label.cell_len - info.cell_len))
        row.append_text(info)
        return row

    def tree_panel(self, width: int, tree_h: int) -> Panel:
        rows, lead_of = self._tree_rows, self._tree_lead
        room = self._tree_room = max(1, tree_h - 2)   # PgUp / PgDn move the selection a page (the rows in view less one)
        si = self.tree_order.index(self.sel) if self.sel in self.tree_order else 0
        top = self._tree_top = follow_view(self.__dict__.get("_tree_top", 0), si, si, room, len(rows))
        shown = []   # drawn row by row (GridRows): a frame where a spinner turned redraws only its rows
        for rid, label, info in rows[top:top + room]:
            if rid == self.sel:   # past the tree's lines: a reversed dim "└─ " lit as a second block (contrast theme)
                self.lit(label, len(lead_of[rid]))
            shown.append((self.tree_row_fit(rid, label, info, width - 4), self.row_style(None, ("trow", rid))))
        table = GridRows(shown, self.frame_cache("tree:rows"), ratio=1, no_wrap=True, overflow="ellipsis")
        more = f" {range_note(top, room, len(rows))} " if len(rows) > room else ""
        tborder = self.frame(self.th["main"])   # (the sidebar with the keys carries the comet: painters)
        tree = GaugePanel(self.with_bar(table, ("tree",), room, len(rows), top, self.th["main"]), title=Text(" Process tree ", style=self.th["title"]), title_align="left",
                          subtitle=Text(more, style=self.th["dim"]), border_style=tborder, box=getattr(box, self.th["box"]), style=self.base,
                          painters=self.frame_painters(tborder, "tree"), cache=self.frame_cache("tree"))
        return tree
