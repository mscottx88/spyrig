"""Searching a list (/) and the filter."""
from __future__ import annotations

from rich.text import Text
from spyrig import keyset
from spyrig.keyboard import Typed, TEXT_ENTRY
from spyrig.lists import Search, mark_matches


class SearchMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # the / search of every screen that has one (Search): the lists, history, the e viewer, a process window, help, settings, info
    def search_of(self, state: dict) -> "Search":
        s = state.get("search")
        if s is None:
            s = state["search"] = Search()
        return s

    def search_line(self, s: "Search", count: str) -> Text:
        """The line on top of a searched screen: / and what is typed (a cursor while typing), then how many match."""
        t = Text("/ ", style=self.th["title"])
        t.append(s.q + ("_" if s.typing else ""), style=self.th["warn"] if s.typing else self.th["fg"])
        if count:
            t.append(f"  {count}", style=self.th["dim"])
        t.no_wrap, t.overflow = True, "ellipsis"
        return t

    def mark(self, text, q) -> Text:
        """`text` with the letters a search (`q`: a Search or the typed string) matched marked: underline and bold in
        the theme's warn role, so mono and terminal and a selected (reversed) row still show them. Unchanged (as a
        Text) when there is no search."""
        q = q.q if isinstance(q, Search) else (q or "")
        if not q.strip():
            return Text(text) if isinstance(text, str) else text
        return mark_matches(text, q.split(), f"bold underline {self.th['warn']}")

    def list_search_key(self, state: dict, k) -> bool:
        """/ and its typing on a list screen (its state dict): True when the key was the search's; False when the screen
        acts on it (a move while typing, or any key while not typing that is not / or the Esc that clears)."""
        s = self.search_of(state)
        if s.typing:
            return s.key(k) != "move"
        if k == "/":
            s.open()
            return True
        if k == "esc" and s.kept:   # Esc clears a kept search first; the next Esc closes the screen
            s.clear()
            return True
        return False

    def search_typing_key(self):
        """The key handler of the screen whose / search is being typed (key() gives it every key, ? and q included), or
        None. The open overlay's search counts; on no overlay, a process window's."""
        ov = self.overlay_name()
        handlers = {"viewer": self.viewer_key, "waits": self.waits_key, "picker": self.picker_key,
                    "timeline": self.timeline_key, "overview": self.overview_key, "settings": self.settings_key,
                    "layouts": self.layouts_key, "keysets": self.keysets_key}
        if ov in handlers:
            if ov == "layouts" and (self.layouts or {}).get("ask") is not None:   # (a name being typed)
                return self.layouts_key
            s = (self.__dict__.get(ov) or {}).get("search")
            return handlers[ov] if s is not None and s.typing else None
        if ov == "help":
            s = (self.__dict__.get("help_state") or {}).get("search")
            return self.help_key if s is not None and s.typing else None
        if ov == "info":   # the list's search or the details pane's find
            v = self.__dict__.get("info") or {}
            return self.info_key if any(s is not None and s.typing for s in (v.get("search"), v.get("dfind"))) else None
        if ov is None and self.__dict__.get("_procs") and (pw := self.front_proc()) is not None:
            z = self._procs[pw]["z"]   # a process window's
            if any(s is not None and s.typing for s in (z.get("search"), z.get("find"))):
                return lambda k: self.text_search_key(z, k)
            return None
        return None

    def end_search_typing(self) -> None:
        """A click ends a search being typed (it stays, kept), or a layout's name (nothing is done): the clicks
        act on the screen again."""
        self.layouts_ask_end()
        for st in (*(self.__dict__.get(n) for n in ("viewer", "waits", "picker", "timeline", "overview", "layouts", "keysets", "info", "settings",
                                                     "help_state")),
               *(r["z"] for r in (self.__dict__.get("_procs") or {}).values())):
            for key in ("search", "find", "dfind"):
                s = (st or {}).get(key)
                if s is not None and s.typing:
                    s.done()

    # the / filter
    def filter_query(self) -> str:
        """The text the boxes are filtered by: what is being typed while the prompt is open, else the kept filter."""
        e = self.__dict__.get("filter_edit")
        return (e if e is not None else self.__dict__.get("filter", "")).strip()

    def apply_filter(self, ns: dict[str, Node]) -> dict[str, Node]:
        """The nodes whose title (an agent's description), command text or id holds the filter (any case), with
        what they sit under (their agent, the main session) so the grid and tree keep their shape."""
        q = self.filter_query().lower()
        self._filter_hits = None
        if not q:
            return ns
        self._filter_total = sum(1 for k in ns if k != "main")   # what it can match: "3 of 12", as the searches count
        hits = {k for k, n in ns.items() if k != "main" and q in f"{n.title}\n{n.cmd}\n{n.id}".lower()}
        keep = hits | ({"main"} if "main" in ns else set())
        for k in hits:
            o = ns[k].owner
            while o and o in ns and o not in keep:
                keep.add(o)
                o = ns[o].owner
        self._filter_hits = len(hits)
        return {k: n for k, n in ns.items() if k in keep}

    def refilter(self) -> None:
        """Re-apply the filter to the last nodes read (no new read, so typing narrows at once)."""
        all_ = self.__dict__.get("_ns_all")
        if all_ is not None and self.__dict__.get("_ns") is not None:   # None: a rebuild is due anyway (a session switch)
            self._ns = self.apply_filter(all_)

    def filter_key(self, k: str) -> bool:
        e = self.filter_edit
        if isinstance(k, Typed):             # typed text first: a pasted "enter" is five letters, not Enter
            self.filter_edit = e + k
        elif k == "esc":                     # clears the filter and closes the prompt
            self.filter, self.filter_edit = "", None
        elif k == "enter":                   # keeps it
            self.filter, self.filter_edit = e.strip(), None
        elif k in ("\x7f", "\x08"):          # Backspace
            self.filter_edit = e[:-1]
        elif len(k) == 1 and k.isprintable():
            self.filter_edit = e + k
        else:
            return True                      # anything else: nothing to do in a one-line prompt (key() moves on the moves)
        if self.filter_edit is None:
            TEXT_ENTRY.clear()
        self.refilter()
        return True

    def filter_line(self) -> Text | None:
        """The footer row: the prompt while typing, else the active filter; None without one."""
        e, q = self.__dict__.get("filter_edit"), self.filter_query()
        if e is None and not q:
            return None
        hits = self.__dict__.get("_filter_hits")
        # the count as every / search shows it: what it leaves of what it searched ("3 of 12")
        count = f"  {hits} of {self.__dict__.get('_filter_total', hits)}" if hits is not None and q else ""
        t = Text("filter ", style=self.th["title"])
        if e is not None:
            t.append(f"/ {e}_", style=self.th["warn"])
            t.append(f"{count} · {self.ic('updown')} move · {self.ic('enter')} done · {keyset.shown('Esc clear')}", style=self.th["dim"])
        else:
            t.append(q, style=self.th["warn"])
            t.append(count + keyset.shown(" · «/» edit · Esc clear"), style=self.th["dim"])
        t.no_wrap, t.overflow = True, "ellipsis"
        return t
