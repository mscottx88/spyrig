"""The keysets: the list window (K, Tools > Keysets), the one in use and the user's own, read from their file."""
from __future__ import annotations

from rich import box
from rich.table import Table
from rich.text import Text
from spyrig import keyset
from spyrig.lists import clamp_listed, follow_view, footer, range_note
from spyrig.named import load_named, named_file, same_name


class KeysetsMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # The user's own keysets are one list for every session: a file beside the settings (named.py), read again when the
    # list opens. The settings hold only the name of the one in use. With --fresh neither is read or written: the run
    # starts with Default. The keyset in use is the app's, not a session's (keyset.ACTIVE).
    KEYSETS = "keysets"
    keysets = None           # the list window, open: {"i", "names", "own", "search"}
    KEYSET_WHAT = {"Default": "built in", "Vim": "built in: g G, Ctrl+D Ctrl+U, n N, : for the menus, H J K L in window mode",
                   "Arrows": "built in: a key without Ctrl or Alt for every command"}

    def keysets_own(self) -> dict | None:
        """{name: keyset as saved}, the user's own; None: their file cannot be read (load_named)."""
        if not getattr(getattr(self, "a", None), "remember", False):
            return {}
        own = load_named(self.KEYSETS)
        return None if own is None else {n: r for n, r in own.items() if same_name(keyset.BUILT_IN, n) is None}

    KEYSETS_BROKEN = "cannot be read: only the built-in keysets are listed. Mend it or move it away"

    def start_keyset(self) -> None:
        """At the start: the keyset the settings name, Default when it is not to be had (it says so). The settings keep
        the name, so a file mended brings the keyset back."""
        name = getattr(self.a, "keyset", keyset.PLAIN)
        own = self.keysets_own()
        if (built := same_name(keyset.BUILT_IN, name)) is not None:
            keyset.use(keyset.BUILT[built])
        elif own and (got := same_name(own, name)) is not None:
            keyset.use(keyset.read_keyset(got, own[got]))
        else:
            keyset.use(keyset.BUILT[keyset.PLAIN])
        if own is None:
            self.flash(f"{named_file(self.KEYSETS).name} {self.KEYSETS_BROKEN}", 10)
        elif keyset.ACTIVE.now.name.casefold() != name.casefold():
            self.flash(f"keyset {name}: no longer there, Default is used", 10)

    def use_keyset(self, name: str) -> None:
        """Switch to a keyset, from the next key on, and save the choice."""
        own = self.keysets_own() or {}
        if name in keyset.BUILT:
            keyset.use(keyset.BUILT[name])
        elif (got := same_name(own, name)) is not None:
            keyset.use(keyset.read_keyset(got, own[got]))
        else:
            self.flash(f"{name}: no longer there")
            return
        self.a.keyset = keyset.ACTIVE.now.name
        self.remember()
        self.flash(f"keyset: {self.a.keyset}")

    # ---------- the list window (K) ----------
    def open_keysets(self) -> None:
        own, now = self.keysets_own(), keyset.ACTIVE.now.name
        if own is None:
            self.flash(f"{named_file(self.KEYSETS).name} {self.KEYSETS_BROKEN}", 8)
        names = [*keyset.BUILT_IN, *(own or {})]
        self.keysets = {"i": names.index(now) if now in names else 0, "names": names, "own": own or {}}

    def keysets_listed(self) -> list[int]:
        """The rows the / search leaves (indexes into its names), every one without a search."""
        v = self.keysets
        s = v.get("search")
        return [n for n, name in enumerate(v["names"]) if s is None or not s.kept or s.matches(name)]

    def keysets_key(self, k) -> bool:
        """The list window's keys (plain_list_key): Enter, 1-9 or a double-click use a keyset."""
        names = self.keysets["names"]
        self.plain_list_key(self.KEYSETS, k, self.keysets_listed, "K", lambda n: self.use_keyset(names[n]))
        return True

    def keyset_what(self, name: str) -> str:
        """What a row says of a keyset: built in, or which one it was made from and how many commands it changes."""
        if name in self.KEYSET_WHAT:
            return self.KEYSET_WHAT[name]
        ks = keyset.read_keyset(name, self.keysets["own"].get(name))
        return f"yours, from {ks.base}: {len(ks.changes)} changed"

    def keysets_size(self, H: int, W: int) -> tuple[int, int]:
        """The list window's size: as low as its rows, with room for a search line."""
        return min(W - 4, 96), max(6, min(H - 2, len(self.keysets["names"]) + 3))

    def keysets_panel(self, w: int, h: int, fresh: bool = False):
        v = self.keysets
        listed, names = clamp_listed(v, self.keysets_listed()), v["names"]
        s, cur, now = v.get("search"), self.ic("current"), keyset.ACTIVE.now.name
        t = Table.grid(expand=True, padding=(0, 2))
        for col in ("#", "name", "what"):
            t.add_column(no_wrap=True, overflow="ellipsis", ratio=1 if col == "what" else None,
                         justify="right" if col == "#" else "left")
        room = max(1, h - 2 - (s is not None and s.active))
        v["room"] = room
        at = listed.index(v["i"]) if v["i"] in listed else 0
        top = v["top"] = follow_view(v.get("top", 0), at, at, room, len(listed))
        pad = " " * (len(cur) + 1)
        for pos, n in enumerate(listed[top:top + room], top):
            name = names[n]
            on = name == now
            label = Text((f"{cur} " if on else pad) + name, style=self.th["main"] if on else self.th["fg"])
            if s is not None:
                label = self.mark(label, s)
            if n == v["i"]:
                label = self.lit_name(label)
            t.add_row(Text(str(pos + 1), style=self.th["dim"]), label,
                      Text(("in use, " if on else "") + self.keyset_what(name), style=self.th["dim"]),
                      style=self.row_style(None, ("keyset", n)))
        body = self.list_body(t, s, len(listed), len(names), "keyset", room, top, self.KEYSETS, header=False)
        sub = footer([f"{self.ic('updown')} move", f"{self.ic('enter')} use", "«/» search", "1–9 use"],
                     self.list_esc(s, self.KEYSETS), w - 6, range_note(top, room, len(listed)), "keysets")
        return self.overlay_box(body, win=self.KEYSETS, title=Text(" keysets ", style=self.th["title"]), title_align="left",
                                subtitle=Text(f" {sub} ", style=self.th["dim"]), subtitle_align="right",
                                border_style=self.frame(self.th["main"]), box=getattr(box, self.th["box"]), style=self.base,
                                padding=(0, 1))
