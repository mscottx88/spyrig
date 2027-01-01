"""The menu bar: its menus, their items and what they do."""
from __future__ import annotations

from spyrig import keyset
from spyrig import menu as menus
from spyrig.theme import THEMES
from spyrig.keyboard import KEYS, Mouse, Pressed, Typed, TEXT_ENTRY


class MenusMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # ---------- the menu bar ----------
    # spyrig.menu draws and drives it; here: its items. An item's action says which key it is and where that key goes:
    # ("main", k) the main view's, ("ov", k) the dialog's in front, ("any", k) the dialog's when one is in front, else the
    # main view's, ("win", k) window mode's, or a callable. So an item does what its key does.
    def menu_bar(self) -> "menus.MenuBar":
        bar = self.__dict__.get("_menu")
        look = (self.theme, self.icon_set())
        if bar is not None and self.__dict__.get("_menu_rev") != keyset.ACTIVE.rev:
            bar.menus = self.menus()   # another keyset: the keys the items show
        self._menu_rev = keyset.ACTIVE.rev
        if bar is None:
            bar = self._menu = menus.MenuBar(self.menus(), self.th, look[1], brackets=look[1] == "ascii", tags=self.mouse_on())
            self._menu_look = look
        elif self.__dict__.get("_menu_look") != look:
            bar.look(self.th, look[1], brackets=look[1] == "ascii")
            self._menu_look = look
        bar.tags = self.mouse_on()
        return bar

    def menu_event(self, ev) -> bool | None:
        """A key or a mouse event for the menu bar, None when it is not the menu's. Its open menu has every key, the
        letters typed (TEXT_ENTRY), until it closes."""
        typed = isinstance(ev, Typed)   # typed text: the open menu's letters, never "f10" or an Alt key's name
        if self.__dict__.get("filter_edit") is not None or (not typed and ev in ("resize", "focus_in", "focus_out")):
            return None
        if not isinstance(ev, Mouse) and (an := self.__dict__.get("_anim")) is not None and an.saver is not None:
            return None
        bar, got = self.__dict__.get("_menu"), None
        if (bar is None or not bar.active) and not isinstance(ev, Mouse) and (typed or (ev != "f10" and not ev.startswith("alt_"))):
            return None
        bar = self.menu_bar()
        if not isinstance(ev, Mouse) and len(ev) > 1 and isinstance(ev, Typed):   # several letters in one read
            for ch in ev:
                got = bar.handle(Typed(ch))
                if isinstance(got, menus.Item):
                    break
        else:
            got = bar.handle(ev)
        if bar.active:
            self.menu_opened()
        elif self.__dict__.pop("_menu_typing", False):
            TEXT_ENTRY.clear()
        if isinstance(got, menus.Item):
            return self.menu_do(got.action)
        if got is None and str(ev).startswith("alt_") and not bar.active:   # no menu's: Esc and a letter, as it came
            if not self.take_key("esc"):
                return False
            k = ev[4:]
            return self.take_key(self.command_of(Pressed(KEYS[k.encode()], k) if k.encode() in KEYS else k))
        return True if got is not None else None

    def menu_opened(self) -> None:
        """An open menu has every key: letters arrive as letters (TEXT_ENTRY) until it closes."""
        self.end_search_typing()
        TEXT_ENTRY.set()
        self._menu_typing = True

    def all_windows(self) -> None:
        """The Window menu open on its list of every window (the window list's +N): the first one selected, the list
        from the menu's top row down."""
        bar = self.menu_bar()
        if not bar.open_title("w") or not bar.levels:
            return
        lv = bar.levels[-1]
        lv.sel = lv.top = len(lv.items) - len(self.window_rows())
        self.menu_opened()

    def menu_do(self, action) -> bool:
        """What a chosen item does."""
        if callable(action):
            action()
            return True
        where, k = action
        ov = self.overlay_name()
        if where == "win":
            self.window_key(k)
            return True
        if where == "ov" or (where == "any" and ov is not None):
            if ov is None:
                return True
            return self.docked_key(ov, k) if self.docked_dialog(ov) else self.screen_key(ov, k)
        if k == "R":
            return self.toggle_record()
        if k == "?":
            return self.open_help()
        if k == "W":
            self.winmode = True
            return True
        if k == "z" and ov is not None:   # Process > Zoom on a dialog's row: what its Enter does (it opens the row)
            return self.docked_key(ov, "enter") if self.docked_dialog(ov) else self.screen_key(ov, "enter")
        if k not in ("q", "Q") and (pw := self.front_proc()) is not None:
            if k == "z":   # Process > Zoom: the line opened (as Enter does; a kept find has Enter for its next match)
                self.open_details(pw)
                return True
            if (got := self.proc_key(pw, k)) is not None:
                return got   # a process window has the keys: as its key does there (File > Quit quits)
        return self.main_key(k)

    def menus(self) -> list:
        """The menu bar's menus. Labels, marks and what is enabled are read when a menu opens."""
        I, SEP = menus.Item, menus.SEP
        name = lambda key, at="grid": keyset.shown(f"«{key}@{at}»" if key != "space" else "«Space|space»")
        main = lambda label, key, k=None, **kw: I(label, name(key), ("main", k or KEYS.get(key.encode(), key)), **kw)
        any_ = lambda label, key, k=None, **kw: I(label, name(key), ("any", k or KEYS.get(key.encode(), key)), **kw)
        win = lambda label, key, k=None, **kw: I(label, f"{name('W')} {name(key, keyset.WINDOWS)}", ("win", k or key), **kw)
        front = lambda *names: (lambda: self.overlay_name() in names)
        tree = lambda: self.side_active()   # (fold all / unfold all act on the sidebar's rows while it has the keys)
        free = lambda: self.overlay_name() is None or self.overlay_name() in ("help", "settings", "info")

        def themes():
            def pick(name):
                def go():
                    self.set_theme(name)
                    self.remember()
                return go
            return [I(name, action=pick(name), radio=lambda name=name: self.theme == name) for name in THEMES]

        return [
            menus.Menu("&File", [
                main("&Sessions…", "s"), main("&Overview…", "m"), main("&Next session", "]"), main("&Previous session", "["),
                main("&Last session", "`"), any_("Show / hide &dead sessions", "d", enabled=front("picker")), SEP,
                main("&Transcript or log…", "e"), any_("Open in &VS Code", "E", enabled=front("viewer")),
                any_("&Copy", "y"), any_("Copy output pat&h", "Y", enabled=front("info")), SEP,
                I("&Record the screen", name("R"), ("main", "R"), check=lambda: self.__dict__.get("recorder") is not None), SEP,
                main("&Quit", "q")]),
            menus.Menu("&View", lambda: [
                I("Process &tree", name("v"), ("main", "v"), check=lambda: bool(self.__dict__.get("sidebar"))),
                SEP,
                I("&Panes", submenu=self.pane_menu), SEP,
                any_("&Find or filter…", "/"), main("Hide f&inished", "f", check=lambda: bool(self.__dict__.get("active_only"))),
                any_("Fold &all", "-", enabled=lambda: tree() or free()), any_("&Unfold all", "=", enabled=lambda: tree() or free()),
                I("W&rap lines", name("u"), self.toggle_wrap, check=self.wrap_shown), SEP,
                I("T&heme", submenu=themes), main("Ne&xt theme", "t"), main("To&ken gauge", "g"), SEP,
                main("Paus&e", "space", " ", check=lambda: bool(getattr(self, "paused", False))), main("Refresh no&w", "r"),
                main("Refresh fa&ster", "}"), main("Refresh s&lower", "{")]),
            menus.Menu("&Process", [
                main("&Next", "Tab", "next"), main("&Previous", "Shift+Tab", "prev"), main("&First", "Home", "home"),
                main("&Last", "End", "end"), main("Next pa&ge", "n", "pgdn", enabled=lambda: len(self.__dict__.get("per_page") or []) > 1),
                main("P&revious page", "p", "pgup", enabled=lambda: len(self.__dict__.get("per_page") or []) > 1), SEP,
                main("&Zoom", "Enter", "z"), main("&Transcript or log…", "e"),
                main("&Copy its path", "y"), SEP,
                main("Next &waiting on you", "!"), main("&Acknowledge", "a")]),
            menus.Menu("&Tools", [
                main("&Settings…", "o"), main("&Info…", "i"), main("&Waiting on you…", "w"), main("&History…", "H"),
                main("&Keysets…", "K"), SEP, main("Screensa&ver", "Z")]),
            # the window commands (plan 4.11), for the session's window alone too (the count rule of
            # plan 4.10, a c s with two or more windows on screen, is dropped); e on a stack; Dock left / right the pane with the keys (a one-pane window: the window), Dock the window
            # left / right the window with the keys; Arrange panes the panes of the session's window, whatever is open
            menus.Menu("&Window", lambda: [
                I("&Window mode", name("W"), ("main", "W"), check=lambda: bool(self.__dict__.get("winmode"))), SEP,
                *[win(label, key, enabled=self.window_enabled(key)) for key, label in self.WINDOW_ITEMS], SEP,
                win("Dock into the &previous window", "d", enabled=lambda: self.previous_child(self.front_child()) is not None),
                win("&Undock", "u", enabled=lambda: self.undockable(self.undock_target()) is not None),
                I("Put &back in its window", action=lambda: self.flash(self.put_back(self.front_child())),
                  enabled=lambda: self.front_child() in (self.__dict__.get("_parts") or {})), SEP,
                I("Dock l&eft", name("Ctrl+←"), lambda: self.take_key("ctrl_left")), I("Dock r&ight", name("Ctrl+→"), lambda: self.take_key("ctrl_right")),
                I("Dock the window le&ft", f"{name('W')} {name('Ctrl+←', keyset.WINDOWS)}", lambda: self.flash(self.dock_the_window("left")), enabled=self.many),
                I("Dock the window rig&ht", f"{name('W')} {name('Ctrl+→', keyset.WINDOWS)}", lambda: self.flash(self.dock_the_window("right")), enabled=self.many), SEP,
                I("Sa&ved layouts", submenu=self.layout_items), I("Save the la&yout as…", action=self.layout_save_as), SEP,
                I("Arran&ge panes", submenu=self.arrange_items), I("Restore &all", action=self.restore_all),
                win("&Next pane", "Tab", "next"), SEP, *self.pane_items()]),
            menus.Menu("&Help", [main("&Keys", "?"), SEP, main("&About spyrig…", "A")]),
        ]

    def pane_items(self) -> list:
        """The Window menu's panes and windows (window_rows: a window docked into a group under its host), checked when
        they show: choosing one shows it (a closed one opens)."""
        show = lambda p: (lambda: self.show_pane(p))
        return [menus.Item(self.entry_label(w), action=show(w["on"]), check=w["state"] not in ("closed", "min"))
                for w in self.window_rows()]

    def entry_label(self, w: dict) -> str:
        """A window_rows entry as a menu item's label: its mark and name (a stack's tabs joined), indented when it is
        docked into a group."""
        return ("  " if w.get("member") else "") + self.pane_mark(w["on"]) + \
            " + ".join(self.pane_name(p) for p in w["panes"]).replace("&", "&&")

    def pane_menu(self) -> list:
        """View > Panes (plan 4.11): the panes of the session's window, then every other window, each with a submenu:
        Show (as the window list's click), Collapse or expand / Maximize or restore (as Ctrl+↓ ↑ on it; a window not
        docked into another: Minimize, Maximize or restore), Close, Undock. The menu path to collapse, maximize and
        close a pane."""
        I = menus.Item

        def sub(w: dict) -> list:
            p, shown = w["on"], w["state"] != "closed"
            pane = w.get("doc") or w.get("member")
            return [I("&Show", action=lambda: self.show_pane(p)),
                    I("&Collapse or expand" if pane else "&Minimize", keyset.shown("Ctrl+↓" if pane else "«W» «m@windows:many»"),
                      lambda: self.flash(self.entry_op("min", p)), enabled=shown),
                    I("Ma&ximize or restore", keyset.shown("Ctrl+↑" if pane else "«W» «x@windows:many»"), lambda: self.flash(self.entry_op("max", p)),
                      enabled=shown),
                    # (W w closes the window with the keys, and a box of the session's window with the keys: REQ-26)
                    I("C&lose", keyset.shown("«W» «w@windows:many»"), lambda: self.close_pane(p), enabled=shown),
                    I("&Undock", keyset.shown("«W» «u@windows:many»"), lambda: self.flash(self.undock(p)), enabled=lambda: self.undockable(p) is not None),
                    I("Put &back in its window", action=lambda: self.flash(self.put_back(p)),
                      enabled=lambda: p in (self.__dict__.get("_parts") or {}))]
        rows = []   # (a process window's listing and details under it, as a group's members)
        for w in self.window_rows():
            rows += [w, *(self.proc_part_rows(w["on"]) if self.proc_of(w["on"]) == w["on"] else [])]
        return [I(self.entry_label(w), submenu=lambda w=w: sub(w), check=w["state"] not in ("closed", "min"))
                for w in rows]

    def arrange_items(self) -> list:
        """Window > Arrange panes: Tile, Columns, Rows and Reset for the panes of the session's window, also while other
        windows are open (W r resets them with the windows; W t v o arrange the windows, the session's alone too)."""
        def go(k):
            def run():
                with self.one_undo():
                    self.flash(self.arrange_panes(k))
            return run
        # (no key shown: W t v o r do it only while it is alone; the tree with the keys is the session's too, as it
        # was while a region of that window)
        mine = lambda: self.front_child() in (self.DOC, self.TREE)
        return [menus.Item(label, "", go(k), enabled=mine)
                for k, label in (("t", "&Tile"), ("v", "&Columns"), ("o", "R&ows"), ("r", "&Reset"))]

    def window_enabled(self, k: str):
        """Whether the Window menu's command k is enabled (read when the menu opens): a c C s while there is a window
        (the session's alone too), e on a window that is a stack (critique fix 4), the rest always."""
        if k in ("a", "c", "C", "s"):
            return self.many
        if k == "e":
            return lambda: len(getattr(self.desk().win_of(self.front_child()), "tabs", ())) >= 2
        return True

    def undock_target(self) -> str:
        """What W u acts on: the pane with the keys in the session's window, else the part chosen in the window with the
        keys (chosen_part), else that window."""
        me = self.front_child()
        return self.active_pane() if me == self.DOC else self.chosen_part() or me

    WINDOW_ITEMS = [("a", "&Layouts…"), ("t", "&Tile"), ("v", "&Columns"), ("o", "R&ows"), ("c", "Casca&de"), ("C", "Cascade all"),
                    ("s", "&Stack"), ("e", "Unstac&k"), ("m", "&Minimize"), ("x", "Ma&ximize or restore"), ("w", "Close"),
                    ("M", "Minimize all"), ("z", "Undo"), ("r", "&Reset")]
