"""Key routing: key(), take_key() (with the lost-release recovery), screen_key(), main_key(), window_arrow(), docked
dialogs' keys."""
from __future__ import annotations

import time
from spyrig import keyset
from spyrig.theme import THEMES
from spyrig.prefs import GAUGE_AT
from spyrig.keyboard import MOD_ARROWS, Mouse, Typed, is_digit_key, TEXT_ENTRY
from spyrig.lists import Search


class KeysMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # ---------- views ----------
    def screen_name(self, under: bool = False) -> str:
        """Which screen the keys row is for (a KEY_SCREENS name): windows:many (window mode, whatever is on
        screen: the windows' commands act on the session's alone too), help, viewer, sessions, settings, info (info:details),
        waits, timeline, overview, layouts, process (process:detail: a process window, its details focused; process:tree and
        process:tree:detail: one beside the tree, in the boxes' place), part (a part window of its own), tree
        (the sidebar has the keys; tree:process: process windows beside it), grid:tree (the boxes have them, the sidebar
        beside them) or grid. `under`: the screen window mode is over."""
        if self.__dict__.get("winmode") and not under:
            return "windows:many"
        ov = self.overlay_name()
        if ov == "info":
            return "info:details" if self.info.get("focus") == "details" else "info"
        if ov is not None:
            return "sessions" if ov == "picker" else ov
        if (pw := self.front_proc()) is not None:   # a process window (its listing, or its details), beside the tree
            beside = ":tree" if pw in self.proc_stands() and self.side_shown() else ""
            return f"process{beside}:detail" if self.proc_focus(pw).endswith("/detail") else f"process{beside}"
        if self.part_of(self.front_window()) is not None and not self.session_front():
            return "part"   # a part window of its own: its keys, none of the session's window's
        if self.__dict__.get("sidebar"):   # the sidebar: its own keys (a process beside it: Esc goes there), or the boxes'
            if self.side_active():
                return "tree:process" if self.proc_standing() is not None else "tree"
            return "grid:tree" if self.side_shown() else "grid"
        return "grid"

    # ---------- views: overview (m), history (H), filter (/), progress ETA ----------
    def views_key(self, k: str) -> bool:
        """m, H and / from the main screen (a process window's / is its own search); Esc clears an active filter."""
        if k == "m":
            self.open_dialog("overview")
            self.front("overview")
        elif k == "H":
            self.open_dialog("timeline")
            self.front("timeline")
        elif k == "/":
            self.filter_edit = self.__dict__.get("filter", "")
            TEXT_ENTRY.set()
            self.refilter()
        elif k == "esc":
            self.filter = ""
            self.refilter()
        return True

    # ---------- keys ----------
    def press(self, k: str) -> bool:
        """A key as the user pressed it: the command it is in the active keyset (spyrig.keyset), then key(). A key hint
        clicked and a menu's item name a command, so they go to key() and main_key() as they are."""
        return self.key(k if keyset.ACTIVE.now.plain else self.command_of(k))

    PASS = frozenset(("resize", "focus_in", "focus_out"))   # not keys: what the key reader says of the terminal

    def command_of(self, k: str) -> str:
        """The pressed key as the command's own key, on the screen with the keys. Text being typed stays text: there only
        a key that is no text, Enter, Esc or Backspace can be a move."""
        if isinstance(k, (Mouse, Typed)) or k in self.PASS or k.startswith("alt_"):
            return k
        bar = self.__dict__.get("_menu")
        if bar is not None and bar.active:
            return k
        at = self.screen_name()
        under = self.screen_name(under=True) if at == keyset.WINDOWS else at
        if TEXT_ENTRY.is_set():
            raw = getattr(k, "raw", k)
            if len(raw) == 1 and raw.isprintable():
                return Typed(raw)                     # (a letter read together with the key that opened the prompt)
            if k in ("enter", "esc", "\x7f", "\x08"):
                return k
            got = keyset.command(k, at, under)
            return got if got in Search.MOVES else k
        if at in keyset.FINDS and self.match_kept():
            at = under = at + keyset.FIND
        return keyset.command(k, at, under)

    def match_kept(self) -> bool:
        """A find is kept in the process window's details with the keys."""
        pw = self.front_proc()
        return pw is not None and self.find_kept(self._procs[pw]["z"])

    def key(self, k: str) -> bool:
        go = self.take_key(k)
        if "_together" in self.__dict__:
            self.share_app()
        return go

    # A lost release (the owner's VS Code terminal, captured): a button let go outside the terminal, over
    # another panel, sends no release, and after it the terminal sends presses with no release and no motion; re-sending
    # the mouse modes does not cure it (their capture). So a press while an earlier press has had no release:
    # that release was lost; a drag held is taken back (end_stale_drag) and from then on each press is a whole click,
    # its release made here at once, until the terminal reports a release again. Drags pick up and drop meanwhile
    # (pick up, follow, drop): VS Code's terminal reports no motion with a button held then, but
    # under ?1003h it reports motion with none (their capture), so a press that starts a drag (a title, a
    # border, a splitter, a pane's name, a scroll bar's thumb) picks it up, the moves pull it as drags would, and the
    # next press drops it where that press is; Esc puts it back.
    def take_key(self, k: str) -> bool:
        if isinstance(k, Mouse) and k.kind == "move":   # (run_screen gave it to mouse_hold: a drag while one is picked up)
            return True
        if isinstance(k, Mouse) and k.kind == "release":
            self.saw_release(k)
        elif isinstance(k, Mouse) and k.kind == "press" and self.whole_click(k):
            if self.picked_up():                   # the press drops what was picked up, where it is
                self.end_pick()
                up = Mouse("release", k.x, k.y, 0, k.mods)
                up.hit, up.made = k.hit, True
                return self.take_one(up) if self.mouse_hold(up) else True
            go = self.take_one(k)
            if k.button == 0 and self.drag_held():  # a drag starts here: it follows the pointer until the next press
                self._picked = True
                self.flash(keyset.shown(self.PICK_NOTE), 600)
                return go
            up = Mouse("release", k.x, k.y, k.button, k.mods)   # its release, made here, follows at once (the press
            # stays _down: with no release from the terminal before the next press, that press asks for another reset)
            up.hit, up.made = k.hit, True
            if go and self.mouse_hold(up):         # as run_screen delivers a release
                go = self.take_one(up)
            return go
        return self.take_one(k)

    def whole_click(self, ev: "Mouse") -> bool:
        """A press: whether it is a whole click (press and release). True from the first press that comes while an
        earlier one has had no release until a release is reported (saw_release). Only the left button counts: the
        others act on nothing here, and VS Code's context menu may keep a right release (step-4 review)."""
        if ev.button != 0:
            return self.__dict__.get("whole_clicks", False)
        if self.__dict__.get("_down") is not None:   # the press before this one had no release: lost
            if not self.__dict__.get("whole_clicks"):
                self._resets = 0
            self.whole_clicks = True
            if self.__dict__.get("_resets", 0) < self.RESETS and time.monotonic() - self.__dict__.get("_reset_at", -1e9) >= self.RESET_EVERY:
                self._reset_terminal = True        # run_screen hands the terminal back and takes it again (reset_done)
        self._down = ev
        return self.__dict__.get("whole_clicks", False)

    RESETS, RESET_EVERY = 3, 1.0   # terminal resets per lost release at most, and seconds between two (one reset cured it once and not the second time: it may come with the button down)

    def reset_done(self) -> None:
        """run_screen handed the terminal back and took it again: the press before is forgotten (its release, if any, was
        lost with it), so the next press that has had no release asks for another reset."""
        self._resets = self.__dict__.get("_resets", 0) + 1
        self._reset_at = time.monotonic()
        self._down = None

    def drag_held(self) -> bool:
        """Whether a drag is under way: a window's title or border, a group's, a splitter or a pane's name, a scroll
        bar's thumb (not a button, which acts on its release)."""
        desk = self.desk()
        return self.__dict__.get("doc_drag") is not None or self.__dict__.get("bar_drag") is not None \
            or bool(desk.drag) or desk._gdrag is not None

    def picked_up(self) -> bool:
        """A drag picked up by a press while the terminal has lost a release (take_key), still under way (Esc and a
        lost focus put it back)."""
        if self.__dict__.get("_picked") and not self.drag_held():
            self.end_pick()
        return bool(self.__dict__.get("_picked"))

    PICK_NOTE = "the terminal lost a mouse release: this follows the pointer, a click drops it, Esc puts it back"

    def end_pick(self) -> None:
        self._picked = False
        if self.flash_text() == keyset.shown(self.PICK_NOTE):
            self._flash = None

    def wants_any_motion(self) -> bool:
        """Every motion reported (Screen.set_any_motion): while the terminal has lost a release, when a moved pointer
        is the only way a drag can follow it."""
        return bool(self.__dict__.get("whole_clicks")) and self.mouse_on()

    def saw_release(self, ev: "Mouse") -> None:
        """A release the terminal reported (not one made by take_key): the press is up, and presses are presses."""
        if not getattr(ev, "made", False) and ev.button in (0, 3):   # (3: a terminal that does not say which button)
            self._down, self.whole_clicks = None, False

    def take_one(self, k: str) -> bool:
        typed = isinstance(k, Typed)   # text typed at a prompt (a paste too): never a key's name, "ctrl_up" or "enter"
        if not typed and k == "resize":            # the loop redraws at the new size; a held press's place is gone
            self.let_go()
            return True
        if isinstance(k, Mouse) and k.kind == "press":   # a press while a drag is held: its release was lost (let
            self.end_stale_drag()                       # go off the screen); taken back first, whatever it presses
        if not isinstance(k, Mouse) and (typed or k not in ("esc", "focus_in", "focus_out")) and self.drag_held():
            self.end_stale_drag()   # a key acts on the windows as they are: what is held goes back first (else the drop
            #                         would put back a window the key has moved: there twice). Esc only puts it back.
        if (got := self.menu_event(k)) is not None:   # the menu bar: F10, Alt+letter, and every key while it is open
            return got
        if not typed and k in MOD_ARROWS:   # the windows' keys ("With Ctrl+Arrow we could support window
            return self.window_arrow(k)   # \"controls\"."), never "any key"
        if isinstance(k, Mouse):
            if self.opt("mouse_focus") and k.kind not in ("release", "drag", "move") and not self.mouse_has_focus(k):
                return True               # Mouse needs focus: this click only focused the terminal
            return self.mouse(k)
        if not typed and k in ("focus_in", "focus_out"):   # the terminal's focus (CSI ?1004h): the tick pauses while away
            self.set_focus(k == "focus_in")
            return True
        an = self.__dict__.get("_anim")
        if an is not None:
            an.idle_since = time.time()
            if an.saver is not None or an.about is not None:   # any key ends the screensaver or the about screen
                an.saver = an.about = None                      # and does nothing else
                return True
        if getattr(self, "filter_edit", None) is not None and (isinstance(k, Typed) or k not in Search.MOVES):
            return self.filter_key(k)   # the / prompt takes every key, ? and q included, but the moves: they move below
        if (typing := self.search_typing_key()) is not None:
            r = typing(k)                                     # and every screen's / search while you type (Search)
            if r is not None:
                return r                                      # (a listing's gives a move back: it moves the cursor below)
        if typed and len(k) > 1:   # several letters with no prompt left to take them: text, not keys (a pasted "enter")
            return True
        desk = self.desk()
        if k == "esc" and (self.button_cancel() or self.bar_cancel() or self.doc_cancel() or self.desk_cancel()):   # a scroll bar's or a window's drag, the layouts bar or the fill offer
            self._click = None                    # a press Esc took back was no click: the next one is not its double
            return True
        if is_digit_key(k) and desk.digit(int(k)):
            return True
        if self.__dict__.get("winmode"):
            if self.window_key(k):
                return True
        elif k == "W":   # window mode: the panes' commands in the keys row
            self.winmode = True
            return True
        if k == "R":   # record the screen, whatever is open (r is refresh; typed at a / prompt, above)
            return self.toggle_record()
        # Help works on every screen: `?` opens it over whatever is showing (the session list too); Esc, q or ? close
        # it back to that screen (q quits from the main screen only), and floating it ignores a key it does not use.
        ov = self.overlay_name()
        if k == "?" and ov != "help":
            return self.open_help()
        if ov is not None:   # an open screen in front takes every key, q included
            if k in ("next", "prev") and self.tab_passes(ov, k):
                self.focus_step(back=k == "prev")   # Tab's ring: on to the next window (a grouped list at its end)
                return True
            return self.docked_key(ov, k) if self.docked_dialog(ov) else self.screen_key(ov, k)
        if (pw := self.front_proc()) is not None and (got := self.proc_key(pw, k)) is not None:
            return got                                         # a process window's own (q closes it), else the view's
        if k in ("q", "Q") and (fw := self.front_window()) and self.part_of(fw) is not None:
            self.close_part(fw)   # a part window: q closes it, its part goes home closed (plan 7; q quits only from
            return True           # the session's window)
        if k in ("q", "Q") and self.front_window() == self.TREE and self.desk().host_of(self.TREE) is None:
            self.toggle_sidebar()   # the tree in a window of its own (floating, at an edge): q closes it, as a part
            return True             # window's; docked into the session's window, q quits from it (design tree-drill 2.2)
        if k == "esc" and (fw := self.front_window()) and self.part_of(fw) is not None and not self.session_front():
            self.give_back(fw)      # a part window of its own: Esc gives the keys back to the window behind (window
            return True             # contract C12), as a docked dialog's does
        if k == "v" and (fw := self.front_window()) and self.proc_of(fw) == fw and self.proc_maxed(fw):
            self.tree_from_proc()   # (a process window maximized over the frame: beside the tree; its listing or its
            #                         details out in a window of their own are other windows: nothing, as below)
            self.remember()
            return True
        if k in self.SESSION_KEYS and (not self.session_front() or (k == "v" and self.front_proc() is not None)):
            return True             # the session's window's own key, and another window has the keys: nothing (v, the
            #                         tree's, from a process window beside the tree too: window contract C12, G5)
        self._deploys_on = False
        return self.main_key(k)

    # A key
    # acts on the window with the keys, never on another. The session's window's own keys act only while it has them
    # (the windows docked into it are one window with it: the tree, the process windows in its boxes' place (but for v: the
    # tree is another window than the process's), a docked dialog) or the tree out on its own has them: v (the tree), f (active only), / (the filter, and Esc clearing it), the
    # arrows, Home / End and PgUp / PgDn (n / p, G, <: the selection across the boxes, their pages). In a part window, a
    # process window or a dialog of its own they do nothing (a process window's and a dialog's own keys go first:
    # proc_key, screen_key). The app's keys act from any window: ? s i o , m H w L W R Z ! a [ ] ` { } space r t T g e y u
    # Tab and q (as documented: it quits only from the session's window). The menus are the app's too: View > Process
    # tree acts from any window.
    SESSION_KEYS = frozenset(("v", "f", "/", "esc", "up", "down", "left", "right", "home", "end", "pgup", "pgdn", "half_up", "half_down"))

    def session_front(self) -> bool:
        """Whether the session's window has the keys (a window docked into it, the process tree's own window too)."""
        fw = self.front_window()
        if not fw or fw == self.TREE:
            return True
        w = self.keys_win()
        return w is None or w.on == self.DOC or self.DOC in w.docked

    # the keys that open each dialog, which close it too (and q)
    OPENERS = {"help": ("?",), "viewer": ("e",), "settings": ("o", ","), "info": ("i",), "waits": ("w",), "picker": ("s",),
               "timeline": ("H",), "overview": ("m",), "layouts": ("L",), "keysets": ("K",)}

    def docked_key(self, ov: str, k) -> bool:
        """A key for a docked dialog (plan 4.6 and 7: docked into a window or at a frame edge, also tiled or stacked):
        its own keys as when it floats, and q or its own key close it; but where a floating one would close, a docked
        one stays: Esc's last step (after its own, as clearing a search) gives the keys back to the window that had
        them before; a row acted on (Enter on a waiting item or an info task) leaves it open behind what it opened.
        A session chosen closes a list that was for the other one; the waiting list is every session's, and stays.
        Help passes a key it does not use back, which acts there (help_key)."""
        was, tasks = self.__dict__.get(ov), getattr(self, "tasks", None)
        got = self.screen_key(ov, k)
        if ov == "help" or ov in self.open_overlays() or k in ("q", "Q") or k in self.OPENERS[ov] \
                or (ov != "waits" and getattr(self, "tasks", None) != tasks):
            return got
        setattr(self, ov, was)
        self.give_back(ov)
        return got

    # the dialogs whose Tab is their own until it would go round their end: their groups (the grouped lists), their
    # rows (the plain lists: list_step); every other dialog's Tab is the ring's (focus_step)
    GROUPED_TABS = {"help": "help_wraps", "settings": "settings_wraps", "info": "info_wraps"}
    PLAIN_TABS = ("picker", "overview", "waits", "timeline", "layouts", "keysets")

    def tab_passes(self, ov: str, k: str) -> bool:
        """Whether Tab or Shift+Tab in dialog `ov` goes on to the next window (tab_ring) rather than within it."""
        if ov in self.PLAIN_TABS:
            return self.plain_wraps(ov, k)
        wraps = self.GROUPED_TABS.get(ov)
        return True if wraps is None else getattr(self, wraps)(k)

    def plain_wraps(self, name: str, k: str) -> bool:
        """Whether Tab (Shift+Tab) in a plain list would go round its end (list_step), its last row (first) selected:
        it goes on to the next window instead."""
        state = self.__dict__.get(name) or {}
        listed = self.waits_listed(self.wait_items()) if name == "waits" else getattr(self, f"{name}_listed")()
        if not listed:
            return True
        p = listed.index(state.get("i")) if state.get("i") in listed else 0
        return p == (len(listed) - 1 if k == "next" else 0)

    def screen_key(self, ov: str, k) -> bool:
        """A key for an open screen."""
        return {"help": self.help_key,   # its groups fold; it scrolls when taller than the screen; Esc, q or ? close it
                "viewer": self.viewer_key, "settings": self.settings_key, "info": self.info_key, "waits": self.waits_key,
                "picker": self.picker_key, "timeline": self.timeline_key, "overview": self.overview_key,
                "layouts": self.layouts_key, "keysets": self.keysets_key}[ov](k)

    def open_help(self) -> bool:
        self.open_dialog("help")
        self.front("help")
        return True

    def open_dialog(self, name: str) -> bool:
        """Open a dialog as its key does, but without giving it the keys (front() does that; the dialogs saved docked
        open so at start). One open already stays as it is. False: not one that opens without a context (the viewer
        needs a file)."""
        if name in self.open_overlays():
            return True
        if name == "help":
            self.help, self.help_top, self.help_cur = True, 0, 0
            self.__dict__.pop("_help_free", None)
            self.help_state = {"search": Search()}   # its / search, empty
            self.help_at = None   # the first key row
        elif name == "settings":
            self.settings = {"i": 0}
        elif name == "info":
            self.info, self._info_rows = {"top": 0, "i": 0}, None   # its rows are read when drawn (or on a key)
            self.info_targets()   # (now: its details open with it, details_open)
        elif name == "waits":
            self.waits = {"i": 0}
        elif name == "picker":
            self.open_picker()
        elif name == "overview":
            self.overview = {"i": None, "rows": [], "at": 0.0}
        elif name == "timeline":
            self.timeline = {"top": 0, "i": 0}
        elif name == "layouts":
            self.open_layouts()
        elif name == "keysets":
            self.open_keysets()
        else:
            return False
        return True

    THERE = "there already, or no room"

    def size_window(self, way: str, w: str) -> None:
        """Shift+arrow in window mode on the window `w`; one with no border to move that way says so."""
        if not self.desk().resize(*{"left": (-2, 0), "right": (2, 0), "up": (0, -1), "down": (0, 1)}[way], w):
            self.flash("no border to move that way")

    def window_arrow(self, k: str) -> bool:
        """Ctrl+arrow on the pane with the keys (plan 4.9 [C19]): ← → dock it at that side of its window, ↑ maximizes
        (or expands) it, ↓ restores or collapses it. On a window of one pane (a dialog, a part window) they act on the
        window, the Desk's Win+arrow: a free one docks at that edge of the frame (↑ ↓ maximize and minimize), one docked
        into another moves to that side of its group (↑ ↓ maximize or collapse it there). In window mode they act on the
        window with the keys, whatever pane has them, the session's alone too (it was once two or more windows were on screen). Shift+arrow sizes the same one, in window mode only. A plain
        arrow is the content's own, but in window mode, where it moves the window (window_key, Desk.move)."""
        an = self.__dict__.get("_anim")
        if an is not None and an.saver is not None:
            return True
        desk, p = self.desk(), self.active_pane()
        mod, way = k.split("_")
        many = self.__dict__.get("winmode") and self.many()
        if many and (cp := self.chosen_part()) is not None:   # a part chosen in its window: that part there
            many, p = False, cp
        if many or p in self.OVERLAYS or p == self.TREE or self.part_of(p) is not None:
            w = self.front_child() if many else p
            if mod == "ctrl":
                if (self.window_step(way, w) if many else desk.step(way, w)):
                    self.after_desk()
                else:
                    self.flash(self.THERE)
            elif self.__dict__.get("winmode") and not (desk.host_of(w) not in (None, w) and self.member_grow(w, way)):
                self.size_window(way, w)
            return True
        owner = self.owner_of(p)   # (a process window's part: inside its own window, as the session's parts)
        g, before = self.grid_of(owner) if owner is not None else self.doc_grid(), self.pane_undo(owner=owner)
        if g is None or p not in g.panes:
            return True
        if mod == "ctrl" and owner is not None and len(g.open_panes()) < 2:   # alone in its window: the window
            w = desk.win_of(owner)
            if way == "up" and w is not None and desk.maxed(w):
                self.flash("maximized")
            elif way in ("up", "down") and w is not None and desk.maxed(w) != (way == "up"):
                self.flash(desk.command("x", owner) or "")   # maximized, or restored from filling the workspace
            elif not desk.step(way, owner):
                self.flash(self.THERE)
            self.after_desk()
            return True
        if mod == "shift":
            axis, by = {"left": ("row", -2), "right": ("row", 2), "up": ("col", -1), "down": ("col", 1)}[way]
            if self.__dict__.get("winmode") and g.grow(p, axis, by):
                self.panes_changed(before)
            elif self.__dict__.get("winmode"):   # no room in its window that way: the window is sized
                self.size_window(way, self.front_child())
        elif way in ("left", "right"):
            if g.dock(p, None, way):
                self.panes_changed(before)
            elif not self.part_to_edge(p, way, before):
                self.flash(self.THERE)
        elif way == "up":
            self.flash(self.pane_op("min" if p in g.collapsed else "max", p) if g.max != p else "maximized")
        else:
            self.flash(self.pane_op("max" if g.max == p else "min", p) if p not in g.collapsed else "collapsed")
        return True

    def main_key(self, k: str) -> bool:
        """A key for the main screen (a process window's keys it does not take come here too)."""
        if k in ("m", "H", "/") or (k == "esc" and getattr(self, "filter", "")):
            return self.views_key(k)
        # an open screen behind (the main view has the keys) comes to the front as it was
        if k in ("o", ","):   # settings
            self.open_dialog("settings")
            self.front("settings")
            return True
        if k == "i":
            self.open_dialog("info")
            self.front("info")
            return True
        if k == "s":
            self.open_dialog("picker")
            self.front("picker")
            return True
        if k == "w":
            self.open_dialog("waits")
            self.front("waits")
            return True
        if k == "L":   # the saved layouts
            self.open_dialog("layouts")
            self.front("layouts")
            return True
        if k == "K":   # the keysets (not in window mode, where a keyset may have K for a command of its own)
            if not self.__dict__.get("winmode"):
                self.open_dialog("keysets")
                self.front("keysets")
            return True
        if k == "Z":   # the screensaver now (z is zoom)
            return self.start_saver()
        if k == "A":   # the about screen (a acknowledges)
            return self.open_about()
        if k == "!":
            self.jump_next()
            return True
        if k == "a":
            self.acknowledge()
            return True
        if k == "u":   # wrap or unwrap the details, whichever pane has the focus
            return self.toggle_wrap()
        if k in ("[", "]", "`"):
            self.quick_switch(k)
            return True
        if k in ("-", "=", "+") and self.side_active():
            # ("Remap the main screen refresh keys - / + to something else and use them for trees"):
            # - folds and = (or +) unfolds every node, as in help, settings and info; _ / * no longer fold ("Drop the
            # quiet aliases")
            self.tree_fold_all(k == "-")
            return True
        if k in ("{", "}"):   # the refresh rate (moved off - / +, which fold): } faster, { slower
            faster = k == "}"
            steps = self.intervals()   # 0.25 and 0.5 s too with Resource limits: uncapped
            i = min(range(len(steps)), key=lambda j: abs(steps[j] - self.interval))
            self.interval = steps[max(0, i - 1) if faster else min(len(steps) - 1, i + 1)]
            self.remember()
            return True
        if k == " ":
            self.paused = not self.paused
            return True
        if k == "r":
            self.force = True
            return True
        if k in ("e", "y"):   # act on the selected box (in a process window: its process)
            # e shows the
            # file in the viewer; E there opens it in VS Code
            self.open_viewer() if k == "e" else self.copy_selection()
            return True
        if k in ("q", "Q"):
            return False
        if k in ("t", "T"):
            names = list(THEMES); self.set_theme(names[(names.index(self.theme) + 1) % len(names)])
            self.remember()
        elif k == "v":   # the process tree as a sidebar: show it (with the keys) or hide it
            self.toggle_sidebar()
            self.remember()
        elif k == "g":
            self.gauge_at = GAUGE_AT[(GAUGE_AT.index(getattr(self, "gauge_at", "top")) + 1) % len(GAUGE_AT)]
            self.remember()
        elif k == "f":
            self.active_only, self._ns = not self.active_only, None
            self.remember()
        elif k in ("next", "prev"):   # Tab / Shift+Tab: the ring (focus_ring), sidebar on or off
            self.focus_step(k == "prev")
        elif self.side_active() and self.side_key(k):
            pass
        elif k == "enter" and self.no_boxes():   # every box pulled out: back in the session's window
            self.flash(self.put_back(*self.boxes_out()))
        elif k in ("enter", "z"):   # zoom: the process in a window of its own, maximized (redesign phase 2); the
            self.drill(self.sel, self.box_line(self.sel))   # finished agents' box: their rows are in the process tree;
            # a line clicked in the box (lit): the cursor on it
        elif order := self.nav_order():
            k = {"half_down": "down", "half_up": "up"}.get(k, k)   # half a page of boxes: a row of them
            i = order.index(self.sel) if self.sel in order else 0
            if k in ("next", "prev"):   # Tab / Shift+Tab cycle focus, wrapping at both ends
                self.sel = order[(i + (1 if k == "next" else -1)) % len(order)]
                return True
            if k in ("up", "down", "left", "right") and self.grid_move(k):
                return True
            step = getattr(self, "cols", 1)
            if k in ("pgdn", "pgup") and self.per_page:
                pg = (self.page + (1 if k == "pgdn" else -1)) % len(self.per_page)
                self.focus_pane(self.per_page[pg][0])
                return True
            move = {"down": step, "up": -step, "right": 1, "left": -1, "next": 1, "prev": -1, "pgdn": 10, "pgup": -10,
                    "home": -10 ** 6, "end": 10 ** 6}.get(k, 0)
            self.sel = order[max(0, min(len(order) - 1, i + move))]
        return True
