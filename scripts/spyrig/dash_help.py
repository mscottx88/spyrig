"""Help (?): its groups, search, keys and panel."""
from __future__ import annotations

from rich.console import Group
from rich.table import Table
from rich.style import Style
from rich.text import Text
from rich.cells import cell_len
from rich import box
from spyrig.theme import WRAP_CONSOLE, icon
from spyrig.render import FRAME_CACHE_ON, Lines
from spyrig.keyboard import Typed, TEXT_ENTRY
from spyrig import keyset
from spyrig.helptext import help_rows, legend
from spyrig.lists import (
    follow_view, grouped_entries, grouped_stops, grouped_step, grouped_wraps, fit_keys, range_note, SCROLL_KEYS, scroll_delta)


class HelpMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    def help_groups(self) -> list[tuple[str, list]]:
        """Help's groups, in screen order: HELP's, then the legend of marks."""
        return [*help_rows(), ("Legend", legend(self.icon_set()))]

    def help_search(self) -> "Search":
        """Help's / search (Search, as every screen's): every word in a key row's key, its description or its group."""
        return self.search_of(self.__dict__.setdefault("help_state", {}))

    def help_listed(self) -> list[tuple[int, list]]:
        """Help's groups for grouped_entries / grouped_step: (gi, its key rows as ("item", gi, ri)); a / search keeps
        the matching rows only (every word in the key, its description or its group's name) and drops a group with
        none."""
        words = self.help_search().q.lower().split()
        out = []
        for gi, (group, rows) in enumerate(self.help_groups()):
            idx = [ri for ri, (k, what) in enumerate(rows) if all(w in f"{group} {k} {what}".lower() for w in words)]
            if words and not idx:
                continue
            out.append((gi, [("item", gi, ri) for ri in idx]))
        return out

    def help_folded(self) -> set[int]:
        """The folded groups by index (help's fold set holds their names)."""
        fold = self.__dict__.setdefault("_help_fold", set())
        return {gi for gi, (g, _) in enumerate(self.help_groups()) if g in fold}

    def help_entries(self) -> list[tuple]:
        """What help lists, top to bottom: ("head", gi) before each group's rows, ("item", gi, ri) for each key row; a
        folded group lists its heading alone, and a / search lists the matching rows only, unfolded."""
        return grouped_entries(self.help_listed(), self.help_folded(), self.help_search().active)

    def help_stops(self) -> list[tuple]:
        """Where ↑↓ stop in help: every key row, and a folded group's heading in its place (never an open heading)."""
        return grouped_stops(self.help_listed(), self.help_folded(), self.help_search().active)

    def close_help(self) -> None:
        """Help closes (any key it does not take, its window's X): its search goes, and letters are keys again."""
        self.help = False
        self.help_search().clear()
        TEXT_ENTRY.clear()

    def help_wraps(self, k: str) -> bool:
        """Whether Tab (Shift+Tab) would go round help's groups: the ring goes on to the next window then."""
        return grouped_wraps(self.help_listed(), self.help_folded(), self.__dict__.get("help_at"), k,
                             self.help_search().active)

    def help_key(self, k: str) -> bool:
        """Keys while help is open: it navigates like settings and info (grouped_step; the model beside KEY_SCREENS).
        Each key row is an item with a visible cursor (▶, the row lit as one run): ↑↓ (k/j) go item to item (an open heading is never a
        stop, a folded one is), PgUp/PgDn a page, Home/End the first / last row, and the view follows the cursor;
        Tab / Shift+Tab go to the next / previous group's heading (wrapping; while a search shows its matches, a row);
        on a heading ← folds, → unfolds (open: into its first row), Space or Enter toggle; on a row ← or Space fold its
        group onto the heading; - / = (or +) fold / unfold every group; a click on a heading toggles it and puts the
        cursor there, a click on a row selects it. / searches as you type (Search; the arrows and Tab still move).
        In a room of a few lines ↑↓ also scroll a line at a time through a row taller than the view and toward lines a
        move would jump past, and ↑ PgUp Home on the first row (↓ PgDn End on the last) scroll on to the table's end,
        so every line is reachable by the keys.
        Esc, q and ? (its own key) close it: q closes every open screen and quits only from the main screen. Floating,
        it ignores the other keys, as settings does (window contract D2); docked, it passes them back to the window
        that had the keys, where they act."""
        s = self.help_search()
        before = s.q
        # a key ends a view the wheel or the scroll bar left (help_panel): the view follows the cursor again, unless
        # the key itself scrolls a line (the small-room cases further down in this method)
        self.__dict__.pop("_help_free", None)
        if self.list_search_key(self.help_state, k):   # / and its typing; Esc clears a kept search first
            if s.q != before:
                self.help_at = None                    # the cursor on the first match
            return True
        if isinstance(k, str) and not isinstance(k, Typed):   # h j k l as the arrows (KeyDecoder does this on screen)
            k = {"k": "up", "j": "down", "h": "left", "l": "right"}.get(k, k)
        shown, top = self.__dict__.get("_help_lines"), self.__dict__.get("help_top", 0)
        room = self.__dict__.get("_help_room", 11)
        span = shown[2].get(self.__dict__.get("help_at")) if shown is not None else None
        if k in ("up", "down") and span is not None and span[1] - span[0] + 1 > room and span[0] < top + room \
                and span[1] >= top and (span[1] >= top + room if k == "down" else span[0] < top):
            # a row taller than the view (wrapped, in a room of a few lines): ↑↓ scroll through it a line at a time
            # before they move to the next row, so its every line is reachable (follow_view keeps a view inside it)
            self.help_top, self._help_free = top + (1 if k == "down" else -1), True
            return True
        groups, fold, foldi = self.help_groups(), self.__dict__.setdefault("_help_fold", set()), self.help_folded()
        page = max(1, room - 1)
        cur = grouped_step(self.help_listed(), foldi, self.__dict__.get("help_at"), k, page, s.active)
        if k == "-":                                   # every group, the ones a search hides too
            fold.update(g for g, _ in groups)
        elif k in ("=", "+"):
            fold.clear()
        else:
            fold.difference_update(g for g, _ in groups)
            fold.update(groups[gi][0] for gi in foldi)
        if cur is None:
            if k not in ("right", "enter"):
                if self.docked_dialog("help") and k not in ("?", "q", "Q"):
                    # docked, it stays (plan 4.6 [C20]): Esc gives the keys back, another key goes back and acts there
                    # (help still in front: no other window can take the keys, every one minimized or parked)
                    had, open_ = list(self.__dict__.get("_recent") or ()), self.open_overlays()
                    self.give_back("help")
                    if k == "esc" or self.front_window() == "help":
                        return True
                    got, rec = self.take_key(k), self.__dict__.get("_recent") or []
                    if new := [n for n in rec if n in self.open_overlays() and n not in open_]:   # (it opened a dialog:
                        rec[:] = [*(n for n in had if n not in new), *new]                       # closed, help has the
                    return got                                                                   # keys again)
                if k in ("esc", "?", "q", "Q"):        # floating: these close it; a key it does not use does nothing
                    self.close_help()
            return True
        was = self.__dict__.get("help_at")
        at = shown[2] if shown is not None else {}
        if k in ("up", "down") and cur != was and cur in at and was in at \
                and (at[was][0] < top + room if k == "down" else at[was][1] >= top):   # the cursor not past the view
            # The view would jump past lines it has not shown (in a room of a few lines, the blank and the heading
            # between two groups, where neither row fits beside them): ↑↓ scroll a line toward them first, a view
            # with no cursor in it if need be (_help_free keeps it), so every line is reachable by the keys.
            n = len(shown[1])
            to = self.help_follow(top, cur, self.help_stops(), at, room, n)
            if (to > top + room) if k == "down" else (to + room < top):
                self.help_top, self._help_free = top + (1 if k == "down" else -1), True
                return True
        if cur == was and k in SCROLL_KEYS and shown is not None:
            # ↑ PgUp Home on the first stop (↓ PgDn End on the last) scroll the view on, past the cursor: the lines
            # beyond the end stops (the hooks line over the first group) are reachable by keys in any room, also where
            # the cursor and they do not fit together
            top += scroll_delta(k, room, len(shown[1]))
            self.help_top, self._help_free = max(0, min(top, len(shown[1]) - room)), True
        self.help_at = cur
        self.help_cur = cur[1]
        return True

    @staticmethod
    def help_follow(top: int, cur: tuple, stops: list, at: dict, room: int, total: int) -> int:
        """The view's first line once it follows the cursor (follow_view, as every screen; `at` is each entry's first
        and last line): on the first stop it shows the lines above it too when they fit (the hooks line over the first
        group), on the last stop the ones below it."""
        y0, y1 = at[cur]
        if stops and cur == stops[0] and y1 < room:
            y0 = 0
        if stops and cur == stops[-1] and total - y0 <= room:
            y1 = total - 1
        return follow_view(top, y0, y1, room, total)

    def help_panel(self, width: int | None = None, h: int | None = None) -> Panel:
        """The key help. Given the room (width × h), it shows the rows from help_top on (↑↓ PgUp PgDn and the wheel
        scroll it when it is taller than that); without, the whole table."""
        srch = self.help_search()
        # the key rows are items with a cursor, like settings and info (help_key; the model beside KEY_SCREENS)
        groups = self.help_groups()
        fold = self.__dict__.setdefault("_help_fold", set())
        q, typing, searching = srch.q, srch.typing, srch.active
        entries, stops = self.help_entries(), self.help_stops()
        cur = self.__dict__.get("help_at")
        if cur not in entries:   # a row inside a folded group: its heading; else the first stop
            cur = ("head", cur[1]) if cur and ("head", cur[1]) in entries and not searching else (stops[0] if stops else None)
        self.help_at = cur
        if cur is not None:
            self.help_cur = cur[1]
        total = sum(len(r) for _, r in groups)
        hits = sum(1 for e in entries if e[0] == "item")

        def build():
            """The whole table (and the search line over it): built only when its lines are not the cached ones, since
            an animation frame redraws help without anything in it changing (it was most of an open help's frame)."""
            t = Table.grid(padding=(0, 2))
            t.add_column(style=self.th["title"], no_wrap=True)
            t.add_column(style=self.th["fg"])
            if not searching:   # (a search shows its matches only)
                # first, so a short terminal never cuts it off
                t.add_row(Text("Attention hooks", style=self.th["main"]),
                          "installed: permission prompts, your turn and unread reports are shown" if self.hooks_installed()
                          else "hooks not installed: only questions are shown · see SKILL.md (Attention hooks)")
                t.add_row("", "")
            # arrows and Enter in the icon set (Up Down … / up/down … with ascii): each key, and the key hints
            # inside a description (↑↓ choose, ⏎ to switch); other arrows in the prose (⇄) stay
            keys_in_set = str.maketrans({icon(m, "symbols"): self.ic(m) for m in ("up", "down", "left", "right", "enter", "close")})

            def hints_in_set(s: str) -> str:
                for m in ("arrows", "updown", "leftright", "enter", "close"):
                    s = s.replace(icon(m, "symbols"), self.ic(m))
                return s
            pointer = self.ic("pointer")
            pad = " " * (cell_len(pointer) + 1)
            for e in entries:
                gi = e[1]
                group, rows = groups[gi]
                lit = e == cur
                where = Style(meta={"hrow": e})   # where each entry's lines start (the view follows the cursor)
                if e[0] == "head":
                    folded = group in fold and not searching
                    if t.row_count > (0 if searching else 2):
                        t.add_row("", "")
                    ht = self.mark(self.group_head(group, folded, len(rows)), q)
                    if st := self.row_style(None, ("hgroup", gi)):   # a click chooses and folds / unfolds it
                        ht.stylize(st)
                    cells = [ht, Text("")]
                else:
                    k_, what = rows[e[2]]
                    key_t = self.mark((f"{pointer} " if lit else pad) + (k_.translate(keys_in_set) if group != "Legend" else k_), q)
                    cells = [key_t, self.mark(hints_in_set(what) if group != "Legend" else what, q)]
                    cells = [c if isinstance(c, Text) else Text(c) for c in cells]
                    if st := self.row_style(None, ("hitem", gi, e[2])):   # a click selects the row
                        for c in cells:
                            c.stylize(st)
                if lit:   # the name only: the key (or the heading), as the tree lights its label
                    cells[0] = self.lit_name(cells[0])
                t.add_row(*cells, style=where)
            if q.split() and not hits:
                t.add_row(Text("no key matches", style=self.th["dim"]), "")
            if searching:   # the search line on top: what you typed (a cursor while typing) and how many rows match
                t = Group(self.search_line(srch, f"{hits if q.split() else total} of {total}"), Text(""), t)
            return t
        ud, lr = self.ic("updown"), self.ic("leftright")
        # the footer's wording, as settings' and info's (fit_keys: the least useful dropped first, the Esc hint last)
        if typing:
            parts = ["type to search", f"{ud} move", f"{self.ic('enter')} done"]
        elif searching:   # (Tab moves a row while a search shows its matches: no heading is a stop then)
            parts = [f"{ud} move", "«/» search", "PgUp/PgDn page"]
        else:
            parts = [f"{ud} move", "Tab group", f"{lr} fold", "«/» search", "PgUp/PgDn page", "«Space» fold", "«-»/«=» all"]
        esc = "Esc clear" if searching else self.esc_close("help")
        foot_room = (width - 8) if width is not None else 10 ** 6
        body, sub = None, f" {fit_keys('', parts, esc, foot_room, 'help')} "
        if width is not None and h is not None:
            inner, room = max(10, width - 6), max(1, h - 4)   # the borders and the padding (1 row, 2 columns a side)
            self._help_room = room
            # a view the wheel or the bar left is kept only while the lines it counts in are laid out the same: a resize
            # (or another icon set or theme) wraps them anew, and its line number then shows other rows
            layout = (inner, room, self.theme, self.icon_set())
            if self.__dict__.get("_help_layout") != layout:
                self.__dict__.pop("_help_free", None)
            self._help_layout = layout
            # rendered once per change, not per animation frame: the lines depend on these alone
            ck = (inner, cur, frozenset(fold), q, typing, self.theme, self.icon_set(), self.hooks_installed(), self.mouse_on(), keyset.ACTIVE.rev)
            cached = self.__dict__.get("_help_lines") if FRAME_CACHE_ON else None   # off: built afresh, as the tests compare
            if cached is not None and cached[0] == ck:
                lines, at, token = cached[1], cached[2], cached[3]
            else:
                t = build()
                # taller than the room: one column less for a scroll bar, like info and zoom (known from the last draw)
                lines = WRAP_CONSOLE.render_lines(t, WRAP_CONSOLE.options.update(
                    width=inner - (1 if self.__dict__.get("_help_scrolls") else 0), height=None), pad=True)
                if len(lines) > room and not self.__dict__.get("_help_scrolls"):
                    lines = WRAP_CONSOLE.render_lines(t, WRAP_CONSOLE.options.update(width=inner - 1, height=None), pad=True)
                elif len(lines) <= room and self.__dict__.get("_help_scrolls"):
                    lines = WRAP_CONSOLE.render_lines(t, WRAP_CONSOLE.options.update(width=inner, height=None), pad=True)
                at = {}             # entry -> (first line, last line)
                for y, line in enumerate(lines):
                    for seg in line:
                        e = seg.style.meta.get("hrow") if seg.style is not None and seg.style.meta else None
                        if e is not None:
                            a, b = at.get(e, (y, y))
                            at[e] = (min(a, y), max(b, y))
                            break
                # these lines' identity for the panel's frame cache (Lines.sig): a new one per drawing, never equal to an
                # older one, so a cached panel is reused only while it shows these very lines
                token = object()
                self._help_lines = (ck, lines, at, token)
            if len(lines) > room:
                self._help_scrolls = True
                top = max(0, min(self.__dict__.get("help_top", 0), len(lines) - room))
                if self.__dict__.pop("_help_wheel", False):
                    # The wheel or the scroll bar scrolled: the view stays where they put it until a key moves the
                    # cursor (_help_free; help_key). It used to follow the cursor again on the next frame, so a view
                    # with no stop in it (the hooks line and the first heading, a blank and a heading in a 2-row
                    # room) sprang back and the lines in it could not be reached.
                    self._help_free = True
                    if cur is not None and cur in at and (at[cur][1] < top or at[cur][0] >= top + room):
                        # the cursor stays in view, moved to the nearest stop the view shows; with none in view, to
                        # the stop nearest it on the cursor's side, so the next ↑↓ starts from the view
                        y1 = at[cur][1]
                        seen = [e for e in stops if e in at and top <= at[e][0] and at[e][1] < top + room]
                        # with follow_view's line to spare, so the next ↑↓ does not scroll the view back
                        seen = [e for e in seen if top < at[e][0] and at[e][1] < top + room - 1] or seen
                        if seen:
                            near = seen[0] if y1 < top else seen[-1]
                        elif y1 < top:
                            near = max((e for e in stops if e in at and at[e][1] < top), key=lambda e: at[e][1],
                                       default=cur)
                        else:
                            near = min((e for e in stops if e in at and at[e][0] >= top + room), key=lambda e: at[e][0],
                                       default=cur)
                        if near != cur:
                            self.help_at, self.help_top = near, top
                            return self.help_panel(width, h)
                elif cur is not None and cur in at and not self.__dict__.get("_help_free"):
                    top = self.help_follow(top, cur, stops, at, room, len(lines))
                self.help_top = top
                body = self.with_bar(Lines(lines[top:top + room], ("lines", token, top, room)), ("help",), room, len(lines), top,
                                     self.th["title"])
                sub = f" {fit_keys(range_note(top, room, len(lines)) + ' · ', parts, esc, foot_room, 'help')} "
            else:
                self.help_top, self._help_scrolls = 0, False
                self.__dict__.pop("_help_wheel", None)
                self.__dict__.pop("_help_free", None)
                body = Lines(lines, ("lines", token, 0, len(lines)))
        if body is None:   # no room given: the whole table
            body = build()
        return self.overlay_box(body, win="help", title=Text(" help ", style=self.th["title"]), title_align="left",
                                subtitle=Text(sub, style=self.th["dim"]), subtitle_align="right",
                                border_style=self.frame(self.th["main"]),
                                box=getattr(box, self.th["box"]), style=self.base, padding=(1, 2))
