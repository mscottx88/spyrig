"""The mouse: clicks, holds, buttons, scroll bars and the wheel."""
from __future__ import annotations

import time
from spyrig.keyboard import WHEELS, Mouse, DOUBLE_CLICK, WHEEL_LINES
from spyrig.helptext import SETTINGS
from spyrig.lists import bar_thumb, bar_first, HBAR_PANES, WHEEL_COLS


class MouseMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    def double(self, target: tuple) -> bool:
        """Whether this press is the second on the same target within DOUBLE_CLICK seconds (a third starts over).
        The clock can be set back between two presses: then they are two clicks."""
        now, last = time.time(), self.__dict__.get("_click")
        if last is not None and last[0] == target and 0 <= now - last[1] <= DOUBLE_CLICK:
            self._click = None
            return True
        self._click = (target, now)
        return False

    def mouse(self, ev: "Mouse") -> bool:
        """A mouse event, matched against the frame on screen (ev.hit: hit_at). Left press: a button (button_at), which
        acts when it is let go; a title or border or content: its window gets the keys and click() acts (a drag of the
        title or border may follow: mouse_hold); a window without the keys, a floating dialog's too, only comes to the
        front with them (back_press). The same target again within DOUBLE_CLICK: what Enter does there. Other
        buttons do nothing (the layouts are W a and Window > Layouts…). The wheel scrolls the window under the pointer
        (mouse_wheel). Everything here has a key too. A press while the / filter is typed keeps it (as Enter) and then
        acts; the wheel leaves it typing."""
        if ev.kind in ("release", "drag"):   # mouse_hold follows them
            if self.__dict__.get("btn") is not None:
                return self.button_up(ev) if ev.kind == "release" else True
            return got if (got := self.menu_event(ev)) is not None else True
        an = self.__dict__.get("_anim")
        if an is not None:
            an.idle_since = time.time()
            if an.saver is not None or an.about is not None:   # like a key: ends the screensaver or the about
                an.saver = an.about = None                      # screen and does nothing else
                return True
        if ev.kind == "press" and self.__dict__.get("filter_edit") is not None:
            self.filter_key("enter")    # a click keeps the / filter, as Enter does, then acts: a window drags, a box selects
        if (got := self.menu_event(ev)) is not None:
            return got
        hit = ev.hit or {}
        if ev.kind in ("wheel_left", "wheel_right") or (ev.kind in WHEELS and ev.mods & 4 and self.hwheel_state(hit)):
            if (st := self.hwheel_state(hit)) is not None:   # sideways, or Shift+wheel: an unwrapped pane sideways
                self.hscroll(st, "right" if ev.kind in ("wheel_right", "wheel_down") else "left", WHEEL_COLS)
            return True
        if ev.kind in ("wheel_up", "wheel_down"):
            return self.mouse_wheel(1 if ev.kind == "wheel_down" else -1, hit)
        at = self.on_desk(ev)
        if ev.button != 0:
            return True
        self.held = ev                             # what a drag would start from (mouse_hold)
        self.bar_drag = None                       # a lost release: start over
        self.end_search_typing()                   # a click ends a / search being typed (it stays, kept)
        desk = self.desk()
        if at is not None and (desk.fly or desk.assist):   # the layouts bar or the fill offer, drawn over the windows,
            did = desk.press(*at)                          # takes the press first (the session's window under it
            if did == "close":                             # took it, so the offer stayed up): on
                self.close_pane(desk.last_closed)          # it, it chooses; elsewhere it closes and the press acts
                return True
            if did == "done":
                self.after_desk()
                return True
        # who gets a press, the first that matches (plan 4.8): a button; a scroll bar (on a window without the keys:
        # that window to the front, nothing scrolled); a label; a window's title line; its outer border (while it can
        # be resized); a line between two members or two parts; content. A click outside a floating dialog is one of
        # these on the window clicked, which comes in front of the dialog with the keys; the dialog stays open behind
        # it (window contract D2)
        if (b := self.button_at(ev)) is not None:  # acts when it is let go (button_up)
            self.btn, self.held, self._click = {"id": b, "on": True}, None, None
            if b[0] == "pane" and b[2] != self.DOC and b[1] == "max":   # (its - or ✕ leave the keys where they are: a
                self.focus_pane(b[2])                  # back window given them came back at the next frame, minimized)
            return True
        desk = self.desk()
        over = desk.hit(*at) if at is not None else None
        if over is None:
            return self.bar_press(ev, *hit["bar"]) if "bar" in hit else self.click(ev)
        w, grip = over
        if ("name" in hit or "label" in hit or "tab" in hit) and self.at_joint(at):   # a name over a joint: the joint's cell
            hit = ev.hit = {k: v for k, v in hit.items() if k not in ("name", "label", "tab")}
        session = w.on == self.DOC or self.DOC in w.docked
        back = w is not self.keys_win()            # a window without the keys (a docked group is one window)
        if "bar" in hit:                           # a scroll bar, before moving or resizing its window
            if back:
                return self.back_press(at, w)      # (a first click only focuses: nothing scrolled)
            return self.bar_press(ev, *hit["bar"])
        if "tab" in hit and at[1] == w.rect[1]:    # the name of a window stacked behind this one: shown, or dragged out
            return self.window_press(ev, at, w, back)
        if "label" in hit and not (hit["label"] == w.on and self.grid_of(w.on) is None):   # (a host's own name on
            return self.label_press(ev, at, hit["label"], back)                            # its title line: the title)
        if at[1] == w.rect[1] and grip in ("move", "tab", "TL", "TR"):   # its title line (the window chosen again,
            for m in (w.on, *w.docked):                                  # not a part of it: chosen_part)
                self.choose_part(m, False)
            if grip == "tab" or not session:
                return self.window_press(ev, at, w, back)
            return self.title_press(ev, at, w)
        if grip != "in" and not (w.flows or w.max):   # its outer border: resizes a floating or placed window (one that
            return self.window_press(ev, at, w, back)  # fills the workspace has the cell belong to the part it bounds)
        row = hit.get("hit") or ("",)
        if back and row[0] == "trow" and self.__dict__.get("_click") is not None \
                and self.double(row):              # a double-click on a row of the tree floating: its first click gave
            self._click = None                     # the keys to the process, open already
            was = self.row_state()
            self.drill(row[1])
            self.row_hold(ev, row[1], was)
            return True
        if back:                                   # its content (a line between its parts or members too): to the front
            self.back_press(at, w)                 # with the keys, nothing else (a drag of a tree row may follow)
            if row[0] == "trow":
                self.double(row)                   # (a second press on the row opens its process: a double-click)
                self.row_hold(ev, row[1], self.row_state())
            return True
        if w.docked and self.member_line_press(at, w):
            return True
        m = desk.member_at(*at) if w.docked else w.on
        if self.member_strip(m):                   # a member collapsed to a strip: opens, as a pane's does (doc_press)
            self.flash(self.entry_op("min", m))
            return True
        if self.has_parts(m):
            return self.doc_press(ev, at, m)
        self.focus_pane(m)                         # a dialog's or a part window's content
        if "region" in hit:                        # its top border's row
            hit["_top"] = self._ws[0] + (desk.member_rects.get(m) or w.rect)[1]
        return self.click(ev)

    # A press on a window without the keys (windows docked together are one) brings it to the
    # front with the keys and does nothing else: no line opened, no row selected, no fold, no cursor moved. Its chrome
    # acts as on any desktop: its title line's buttons, a drag of its title or a label (past windows.SLIP), a drag of its
    # border; a double-click on its title still maximizes. A press there again (the window has the keys now) is a
    # click, a single one: the first press of a double-click only brought the window forward. Not on a row of the process
    # tree: a double-click there opens its process, whichever window had the keys.
    def keys_win(self):
        """The window on screen with the keys (a docked member's: its group's), None: none is."""
        desk = self.desk()
        w = desk.win_of(self.front_window() or self.DOC)
        return w if w is not None and w in desk.view else None

    def back_press(self, at: tuple, w) -> bool:
        """A press on window `w`, which has not the keys: it comes to the front with them (the member pressed, when it
        is a group), and nothing else."""
        m = self.desk().member_at(*at) if w.docked else w.on
        self._click = None                         # (the next press there is a click, not this one's double)
        self.raise_keys(m or w.on)
        return True

    def raise_keys(self, m: str) -> None:
        """Window (or docked member) `m` to the front with the keys, as it was: the session's window keeps its selected
        box (process windows in its boxes' place: the one that had the keys last), a process window its focused pane."""
        if m == self.DOC:
            m = self.proc_standing() or self.DOC
        self.focus_pane(m)

    def window_press(self, ev: "Mouse", at: tuple, w, back: bool = False) -> bool:
        """A press the Desk takes: a window's title (a drag moves it), a tab, an edge (a drag resizes it), or its
        content (its keys, then click(); `back`: the window had not the keys, so only them)."""
        desk, hit = self.desk(), ev.hit or {}
        did = desk.press(*at, name="name" in hit or hit.get("label") == w.on, tab=hit.get("tab"))   # (its label on its title line is its name)
        if did == "close":                         # (the fill offer or the layouts bar was open: button_at)
            self.close_pane(desk.last_closed)
            return True
        if did == "done":
            self.after_desk()
            return True
        if back:
            self.raise_keys(self.shows(w))
        else:
            self.focus_pane(self.shows(w))
        if did == "grab" and self.double(("wtitle", w.on)) and at[1] == w.rect[1]:
            desk.drag = None                       # a double-click on its title: maximize or restore
            self.flash(desk.command("x", w.on) or "")
            self.after_desk()
            return True
        if "region" in hit:                        # its top border's row
            hit["_top"] = self._ws[0] + w.rect[1]
        if back:                                   # (its content: the next press there is a single click)
            if did != "grab":
                self._click = None
            return True
        return self.click(ev) if did == "" else True

    # Buttons and key hints act as in Windows: on the release, over the button that was pressed. While it is held it is
    # drawn pressed; off it, it is not, and a release there (or Esc) does nothing. `btn`: {"id": button_at's, "on": the
    # pointer is over it}. Rows, boxes and lines act on the press.
    def button_at(self, ev: "Mouse") -> tuple | None:
        """The button at an event: ("quit",), ("key", key) a hint, ("frame", "min" | "max"), ("win", pane) of the window
        list, ("winmore",) its +N, or ("pane", "min" | "max" | "close", pane) of a window, a dialog or a pane."""
        target = (ev.hit or {}).get("hit")
        if target and target[0] in ("quit", "key", "frame", "win", "winmore", "pclose", "pmin", "pmax"):   # (a part's own: own_marks)
            return tuple(target)
        at, desk = self.on_desk(ev), self.desk()
        over = desk.hit(*at) if at is not None and not desk.fly and not desk.assist else None
        if over is None or not self.mouse_on():
            return None
        # every window has - + X on its title line, where windows.buttons puts them (the session's alone has no X: it
        # is never closed); a part has none. Every window's act, whichever has the keys (window contract D5)
        w, grip = over
        return ("pane", grip, w.on) if grip in ("min", "max", "close") else None

    def held_button(self) -> tuple | None:
        """The button drawn pressed."""
        b = self.__dict__.get("btn")
        return b["id"] if b is not None and b["on"] else None

    def button_up(self, ev: "Mouse") -> bool:
        """The button went up: over the one pressed, it acts."""
        b, self.btn = self.btn, None
        if self.button_at(ev) != b["id"]:
            return True
        kind, *arg = b["id"]
        if kind == "quit":                         # the title bar's ✕: quits, whatever is open
            return False
        if kind == "key":                          # a key hint: its key (q quits, as the hint says)
            return self.key(arg[0])
        if kind == "frame":                        # the title bar's - and +: every window away, every window back
            if arg[0] == "max":
                self.restore_all()
            elif self.desk().view:
                self.desk().command("M")
        elif kind == "win":                        # the status bar's window list
            self.list_click(arg[0])
        elif kind == "winmore":                    # its +N, the windows with no room there: the menu that lists them all
            self.all_windows()
        elif kind == "pclose":                     # a box's X on its label's line: the box closes
            self.close_pane(arg[0])
        elif kind in ("pmin", "pmax"):             # a docked window's - (+) and □ (❐), details' -: it alone, in its group
            self.flash(self.member_op(kind[1:], arg[0]))
        elif arg[0] == "close":                    # a window's X: a dialog closes, a part window sends its part home,
            #                                            a group's closes its member with the keys (close_pane)
            self.close_pane(arg[1])
        else:                                      # - and □ / ❐: the session's too, alone (❐ restores it to a window)
            self.flash(self.desk().command("m" if arg[0] == "min" else "x", arg[1]) or "")
            self.after_desk()
        return True

    def button_cancel(self) -> bool:
        """Esc while a button is held: letting it go does nothing."""
        held, self.btn = self.__dict__.get("btn"), None
        return held is not None

    def on_desk(self, ev: "Mouse") -> tuple | None:
        """An event's cell on the workspace as last drawn; None outside it."""
        ws = self.__dict__.get("_ws")
        return (ev.x, ev.y - ws[0]) if ws is not None and 0 <= ev.y - ws[0] < ws[1] else None

    def click(self, ev: "Mouse", detect: bool = True) -> bool:
        """A left press on content, a title or a border. detect=False: the caller looks for the double-click itself (a
        label's: one detector per press, plan 4.8)."""
        hit = ev.hit or {}
        target = hit.get("hit")
        double = self.double(target) if target and detect else False
        ov = hit.get("area")
        if ov == "help":
            self.__dict__.pop("_help_free", None)   # the view follows the cursor again (help_panel)
            if target and target[0] == "hgroup":    # a group's heading: chooses and folds / unfolds it
                self.help_cur, self.help_at = target[1], ("head", target[1])
                self.__dict__.setdefault("_help_fold", set()).symmetric_difference_update({self.help_groups()[target[1]][0]})
            elif target and target[0] == "hitem":   # a key row: selects it, like a settings row (the navigation model)
                self.help_cur, self.help_at = target[1], ("item", target[1], target[2])
            return True
        if ov is not None:
            return self.overlay_click(ov, target, hit, double)
        kind = target[0] if target else None
        reg = hit.get("region") or ("",)
        if (wid := self.proc_of(reg[2] if reg[0] == "zlist" and len(reg) > 2 else
                                target[1] if kind == "zdetail" and len(target) > 1 else None)) is not None:
            z = self._procs[wid]["z"]   # a process window's listing or details (its tags carry the window)
            if reg[0] == "zlist":      # a line: selected; a double-click opens it (its details come out)
                double = self.zlist_click(z, ev, hit) and detect and self.double(("zline", wid, z["cursor"]))
            else:
                z["focus"] = "detail"
            self.focus_pane(f"{wid}/{z['focus']}")
            if double:
                self._click = None
                self.open_details(wid)
            return True
        if kind == "nobox":                        # the session's window with no box: a double-click puts them back
            if double and self.no_boxes():
                self.flash(self.put_back(*self.boxes_out()))
            return True
        if kind == "fold":                         # a tree node's ▾/▸ mark: folds or unfolds it
            self._click = None
            self.tree_fold_toggle(target[1])
            return True
        if kind == "trow":                         # a row of the process tree: a click selects it, and an open process
            was = self.row_state()                 # comes forward with the keys; only a double-click opens one that is
            self.sel = nid = target[1]             # not, so a look round the tree opens no windows (held, the row may
            self.focus_pane("tree")                # be dragged off the tree: row_pull)
            if double:
                self._click = None
                self.drill(nid)
            elif self.proc_wid(nid) in (self.__dict__.get("_procs") or {}):
                self.proc_beside(nid)
            self.row_hold(ev, nid, was)
            return True
        if kind in ("node", "detail") and (line := self.clicked_line(target[1], ev.y, hit)) is not None:
            # a line in a grid box: the box selected, that line lit; a double-click (or Enter) opens its process window,
            # the cursor on that line (superseding the earlier "a line in a grid box: drill into
            # it, the zoom cursor on that line")
            self.sel, self._box_line = target[1], (target[1], line)
            if double:
                self._click = None
                self.drill(target[1], line)   # its process window, the cursor on that line (the finished box: the tree)
            return True
        if kind in ("node", "detail"):
            if kind == "node" and target[1] in (self.nav_order() or [target[1]]):
                self.sel = target[1]
            if double:
                self.drill(self.sel)
        return True

    def zlist_click(self, z: dict, ev: "Mouse", hit: dict) -> bool:
        """A click on a process window's listing (`z` its state): the row clicked, past the border, the
        header and the search line (z["lead"]); with a search the rows are the lines it leaves (z["idx"]). A click on
        the header, its rule or the search line only gives the list the keys (it moved the cursor to a line above the
        view: step-4 review). Whether a line was clicked."""
        off = ev.y - hit.get("_top", ev.y) - 1 - z.get("lead", 0)
        if off < 0:
            z["focus"] = "list"
            return False
        i = hit["region"][1] + off
        rows = z.get("idx")
        if rows is not None:
            i = rows[i] if 0 <= i < len(rows) else -1
        if 0 <= i < z.get("total", 0):
            last = rows[-1] if rows else z["total"] - 1
            z.update(cursor=i, follow=i == last, dscroll=0, focus="list")
            return True
        return False

    def mouse_hold(self, ev: "Mouse") -> bool:
        """A release or a drag, before key() (run_screen): whether it needs a redraw. The left press a drag starts from
        is `held` (the event, its `hit` what was under it) until the button's release; a lost focus and a resize drop it
        too. A grabbed title or border: the window follows the pointer, and lands where it is let go; let go where it
        was grabbed, it is a click. The menu's, while it is open: mouse() gives it them."""
        if ev.kind == "move":                            # a drag picked up follows the pointer (take_key)
            if not self.picked_up():
                return False
            ev = Mouse("drag", ev.x, ev.y, 0, ev.mods)
        if ev.kind == "release":                         # (run_screen sends some releases no further)
            self.saw_release(ev)
        if (b := self.__dict__.get("btn")) is not None:   # a button: button_up acts on its release
            if ev.kind == "release":
                return True
            on = self.button_at(ev) == b["id"]
            changed, b["on"] = on != b["on"], on
            return changed
        bar = self.menu_bar()
        if bar.active or bar.pressed is not None:
            return True
        desk = self.desk()
        ws = self.__dict__.get("_ws")
        # the pointer past the workspace (over the menu bar, the window list, or off the screen) counts as on its edge
        at = (max(0, min(desk.W - 1, ev.x)), max(0, min(ws[1] - 1, ev.y - ws[0]))) if ws is not None else None
        if self.__dict__.get("doc_drag") is not None:   # a splitter, or a pane's name (its label)
            if ev.kind == "drag":
                return at is not None and self.doc_pull(*at)
            if ev.button not in (0, 3):
                return False
            go = self.doc_drop()
            self.held = None
            return go
        if self.__dict__.get("bar_drag") is not None:   # a scroll bar's thumb
            if ev.kind == "drag":
                return self.bar_pull(ev.x if self.bar_drag.get("side") else ev.y)
            self.bar_drag = self.held = None
            return False
        if ev.kind == "drag":
            if desk.drag is None or at is None:
                return False
            if not desk.drag["moved"]:
                self.join_lines((desk.drag["x"], desk.drag["y"]))
            pulled = desk.pull(*at)
            if desk.drag is not None and "lines" in desk.drag:   # a line between windows, not a window
                self.joint_pull(*at)
            else:
                self.joint_cancel()
            if not pulled:
                return False
            if desk.drag is not None:
                self.focus_pane(self.shows(desk.drag["win"]))
                self._click = None
            return True
        if ev.button not in (0, 3):   # 3: a terminal that does not say which button
            return False
        self.held = None
        if desk.drag is None:
            return False
        if self.__dict__.get("joint"):
            with self.one_undo():
                desk.drop()
                self.joint_drop()
            self.after_desk()
        else:
            on = desk.drag["win"].on
            tab = desk.drag["tab"] not in (None, on)          # (pressed on a name behind the one in front)
            with self.one_undo():
                did = desk.drop()
                home = did == "docked" and self.dock_home(on)
            self.lift_dropped()
            if (did != "click" or tab) and not home:   # (a press has acted already, but for a tab's: shown now)
                self.after_desk()
        return True

    def let_go(self) -> None:
        """A held press that will never be released here (the terminal lost the focus, or was resized): a drag under
        way is taken back."""
        self.held = self.bar_drag = self.btn = None   # (a scroll bar's view stays where it was dragged)
        self.doc_cancel()
        desk = self.desk()
        if desk.drag or desk._gdrag is not None:
            self.desk_cancel()                    # (what the drag took out of its window goes home too)

    def end_stale_drag(self) -> bool:
        """A press while a drag is still held: its release was lost (let go outside the terminal, or never reported),
        so the drag is taken back as let_go does before the press acts as a fresh one (a bug the owner reported
        a window let go off the screen left its docking preview up, and every click and drag after it did
        nothing). The layouts bar and the fill offer, which are not drags, stay for the press to choose from. Whether
        there was one."""
        desk = self.desk()
        stale = any(self.__dict__.get(k) is not None for k in ("doc_drag", "bar_drag", "btn")) \
            or bool(desk.drag) or desk._gdrag is not None
        if stale:
            self.let_go()
        return stale

    # Scroll bars drag:
    # a press on the thumb and the content follows every motion; on the track above or below it, a page; Esc puts the
    # view back. Each pane keeps its own rule for a scroll (scroll_to).
    def bar_press(self, ev: "Mouse", pane: tuple, row: int) -> bool:
        """A left press on a pane's scroll bar, at the bar's row `row`."""
        self._click = None
        desk = self.desk()
        desk.cancel()   # the layouts bar or the fill offer: a press elsewhere closes it
        at = self.on_desk(ev)
        if at is not None and (over := desk.hit(*at)) is not None:
            m = desk.member_at(*at) if over[0].docked else over[0].on
            g = self.grid_of(m) if self.has_parts(m) else None
            h = g.hit(*at) if g is not None else None
            self.focus_pane(h.pane if h is not None else m)
        if (shown := self.__dict__.get("_bars", {}).get(pane)) is None:
            return True
        height, total, first = shown
        pos, thumb = bar_thumb(height, total, first)
        if pos <= row < pos + thumb:   # (a sideways bar, HBAR_PANES: its column for a row, the pointer's x for its y)
            side = pane[0] in HBAR_PANES
            self.bar_drag = {"pane": pane, "y0": ev.x if side else ev.y, "at": pos, "was": self.bar_state(pane),
                             "first0": first, "size0": (height, total), "side": side}
        else:
            step = max(1, height - 1)   # as PgUp / PgDn (scroll_delta)
            self.scroll_to(pane, max(0, min(total - height, first + (step if row >= pos else -step))))
        return True

    def bar_pull(self, y: int) -> bool:
        """The thumb follows the pointer, whatever column it is in: True when the view moved."""
        d = self.bar_drag
        if (shown := self._bars.get(d["pane"])) is None:   # it all fits by now
            return False
        height, total, first = shown
        pos = max(0, min(height - bar_thumb(height, total, first)[1], d["at"] + y - d["y0"]))
        # The line, not the thumb's row: on a short bar one row stands for several lines, so a thumb drawn at the top
        # can still be lines from the top, and a drag there must reach line 0. Back on the row it was pressed on, the
        # view goes back to the line it started from, unless the content changed size meanwhile: a box following new
        # output keeps following.
        if y == d["y0"] and d["size0"] == (height, total):
            target = d["first0"]
        elif y == d["y0"] and pos == bar_thumb(height, total, first)[0]:
            return False   # the content grew since the press (a box following its output): leave it as it is
        else:
            target = bar_first(height, total, pos)
        if target == first:
            return False
        self.scroll_to(d["pane"], target)
        return True

    def bar_cancel(self) -> bool:
        """Esc during a scroll bar's drag: the view (and the selection it moved) back where it was."""
        d, self.bar_drag = self.__dict__.get("bar_drag"), None
        if d is None:
            return False
        for state, key, had, value in d["was"]:
            if had:
                state[key] = value
            else:
                state.pop(key, None)
        if d["pane"] == ("picker",) and self.picker is not None and self.picker["i"] < len(self.picker["rows"]):
            self.preview_session(self.picker["rows"][self.picker["i"]]["tasks"])
        return True

    # what scroll_to changes
    BAR_STATE = {"tree": ("_tree_top", "sel"), "help": ("help_top", "help_at", "help_cur", "_help_free"),
                 "settings": ("top", "i", "head"), "info": ("top", "i", "head", "dback"), "waits": ("top", "i"),
                 "picker": ("top", "i"), "overview": ("top", "i"), "layouts": ("top", "i"), "keysets": ("top", "i"), "timeline": ("top", "i", "held"), "viewer": ("top", "follow"),
                 "zoom": ("top", "cursor", "follow", "dscroll"), "text": ("dscroll",), "htext": ("dx",), "hviewer": ("dx",)}

    def bar_state(self, pane: tuple) -> list[tuple]:
        if pane[0] == "box":
            parts = [(self.__dict__.setdefault("box_back", {}), (pane[1],))]
        else:
            state = {"tree": self.__dict__, "help": self.__dict__, "text": None, "htext": None,
                     "hviewer": self.__dict__.get("viewer"), "zoom": None}.get(pane[0], self.__dict__.get(pane[0]))
            if (wid := self.bar_proc(pane)) is not None:   # a process window's bar: its own state
                state = self._procs[wid]["z"]
            parts = [(state, self.BAR_STATE[pane[0]])] if state is not None else []
        return [(d, k, k in d, d.get(k)) for d, keys in parts for k in keys]

    def bar_proc(self, pane: tuple) -> str | None:
        """The process window a scroll bar is in (its id after the bar's kind), None: none's."""
        return self.proc_of(pane[1]) if pane[0] in ("zoom", "text", "htext") and len(pane) > 1 else None

    def scroll_to(self, pane: tuple, first: int) -> None:
        """Show a pane from line `first` on, as its own scrolling does: a box's or a listing's lines follow new output again
        at the bottom only; a list keeps its selection in view, moved no further than follow_view needs."""
        kind = pane[0]
        height, total, was = self._bars[pane]

        def kept(at: int) -> int:
            m = max(0, min(1, (height - 1) // 2))   # follow_view's margin, none at the ends
            return max(first + m if first > 0 else 0, min(at, first + height - 1 - m if first + height < total else total - 1))

        def nearest(stops: list, at) -> object:
            """Of a grouped list's stops, (its key, its line), the one to select: at's, while it is in view."""
            if at is None or kept(at) == at or not stops:
                return None
            seen = [s for s in stops if kept(s[1]) == s[1]]
            return min(seen, key=lambda s: abs(s[1] - at))[0] if seen else None
        if kind == "box":
            self.__dict__.setdefault("box_back", {})[pane[1]] = max(0, total - height - first)
        elif kind == "tree":
            if self.sel in (rows := (self.__dict__.get("tree_order") or self.nav_order())):
                self._tree_top, self.sel = first, rows[kept(rows.index(self.sel))]
        elif kind == "zoom":
            z = self._procs[wid]["z"] if (wid := self.bar_proc(pane)) is not None else None
            if z is None:
                return
            rows, last = z.get("idx"), first + height >= total
            at = z["cursor"] or 0
            p = (rows.index(at) if at in rows else 0) if rows is not None else at
            p = total - 1 if last else kept(p)
            cur = rows[p] if rows is not None else p
            z.update(top=first, follow=last, cursor=cur, dscroll=z["dscroll"] if cur == at else 0)
        elif kind == "text":
            if (wid := self.bar_proc(pane)) is not None:
                self._procs[wid]["z"]["dscroll"] = first
        elif kind in HBAR_PANES:   # sideways: the details' or the viewer's first column
            if (wid := self.bar_proc(pane)) is not None:
                z = self._procs[wid]["z"]
            else:
                z = None if kind == "htext" else self.__dict__.get("viewer")
            if z is not None:
                z["dx"] = first
        elif kind == "help":
            self.help_top, self._help_wheel = first, True   # the view stays where the bar puts it (help_panel)
        elif self.__dict__.get(kind) is None:   # closed since
            return
        elif kind == "viewer":
            self.viewer_scroll(first - was)
        elif kind == "settings":
            st = self.settings
            st["top"] = first
            rows, searching = self.settings_rows(), self.settings_searching()
            entries = self.settings_entries(rows, searching)
            fold = self.__dict__.setdefault("_set_fold", set())
            stops = [(e, n) for n, e in enumerate(entries) if e[0] == "row" or (e[0] == "head" and e[1] in fold and not searching)]
            head = st.get("head") if not searching else None
            cur = ("head", head) if head else ("row", st.get("i", 0))
            if (e := nearest(stops, entries.index(cur) if cur in entries else None)) is not None:
                st.update({"head": e[1]} if e[0] == "head" else {"i": e[1], "head": None})
        elif kind == "info":
            v = self.info
            v["top"] = first
            stops, heads = self.__dict__.get("_info_nav") or [], self.__dict__.get("_info_heads") or {}
            rows = self.__dict__.get("_info_rows") or []
            at = heads.get(v.get("head")) if v.get("head") else rows[v["i"]][0] if v.get("i", 0) < len(rows) else None
            if (e := nearest(stops, at)) is not None:
                v.update({"head": e[1]} if e[0] == "head" else {"i": e[1], "head": None, "dback": 0})
        else:   # a plain list: the waits, the session list, the overview, history
            v = getattr(self, kind)
            listed = self.waits_listed(self.wait_items()) if kind == "waits" else getattr(self, kind + "_listed")()
            v["top"] = first
            if listed:
                p = kept(listed.index(v["i"]) if v["i"] in listed else 0)
                v["i"] = listed[max(0, min(p, len(listed) - 1))]
                if kind == "timeline":
                    self.timeline_hold(v["i"])
                if kind == "picker":   # a move previews the session, as with ↑ / ↓
                    self.preview_session(v["rows"][v["i"]]["tasks"])

    def overlay_click(self, ov: str, target, hit: dict, double: bool) -> bool:
        """A press inside an open overlay: select the row under it; a double press does what Enter does there."""
        if not target:
            return True
        kind, arg = target[0], target[1] if len(target) > 1 else None
        # Enter on the row: as the key does it (a docked dialog stays open: docked_key)
        enter = lambda: self.docked_key(ov, "enter") if self.docked_dialog(ov) else self.screen_key(ov, "enter")
        if ov == "settings" and kind == "shead":   # a section's heading: folds / unfolds it
            fold = self.__dict__.setdefault("_set_fold", set())
            fold.symmetric_difference_update({arg})
            self.settings["head"] = arg            # the cursor goes to the heading, as on help and info
        elif ov == "settings" and kind == "set":
            self.settings["i"], self.settings["head"] = arg, None
            if len(target) > 2:                    # its ‹ or › (or the value): one step per click
                self.change_setting(SETTINGS[arg][0], target[2])
            elif double:
                self.change_setting(SETTINGS[arg][0], 1)
        elif ov == "waits" and kind == "wait":
            self.waits["i"] = arg
            if double:
                return enter()
        elif ov == "info" and kind == "info":     # a task row: select it (its details show below); double: ⏎
            if self.info.get("i") != arg:
                self.info["dback"] = 0
            self.info["i"], self.info["head"] = arg, None
            self.info_keys_to("list")
            if double:
                return enter()
        elif ov == "info" and kind == "ihead":     # a section's heading: folds / unfolds it
            fold = self.__dict__.setdefault("_info_fold", set())
            fold.symmetric_difference_update({arg})
            self.info["head"] = arg                # the cursor goes to the heading, as on help and settings
            self._info_rows = None
        elif ov == "info" and kind == "idetail":  # the details pane: focus it (the keys scroll its output); double:
            if self.info_targets():               # ⏎ there (its task's window)
                self.info_keys_to("details")
                if double:
                    return enter()
        elif ov == "picker" and kind == "pick":   # a click selects a session; a double-click (or Enter) chooses it (owner
            self.picker["i"] = arg                # "Select; double-click opens", superseding the earlier "one
            if double:                            # click chooses"). Not previewed on a click: loading it behind took
                return enter()   # long enough that the second press of a double-click came too late
        elif ov == "overview" and kind == "ov":   # a click selects a session, a double-click chooses it, as in the list
            self.overview["i"] = arg
            if double:
                return enter()
        elif ov == "layouts" and kind == "layout":   # a click selects a layout, a double-click uses it
            self.layouts["i"] = arg
            self.layouts.pop("sure", None)
            if double:
                return enter()
        elif ov == "keysets" and kind == "keyset":   # a click selects a keyset, a double-click uses it
            self.keysets["i"] = arg
            if double:
                return enter()
        elif ov == "timeline" and kind == "hist":   # a click selects an event, a double-click opens its process
            self.timeline_hold(arg)
            if double:
                return enter()
        return True

    def clicked_line(self, nid: str, y: int, hit: dict) -> int | None:
        """The index (into the box's lines) of the body line drawn at screen row y, from the box's last render; None
        on its border, a nested command row, or an empty row."""
        reg, rows = hit.get("region"), (self.__dict__.get("_box_rows") or {}).get(nid)
        if not reg or reg[0] != "box" or rows is None or "_top" not in hit:
            return None
        kids, first, count = rows
        r = y - hit["_top"] - 1 - kids   # the row under the top border, past the nested command rows
        return first + r if 0 <= r < count else None

    def box_scroll(self, nid: str) -> int:
        """Lines a box is scrolled back from its newest line by the wheel (0: it follows its output)."""
        return (self.__dict__.get("box_back") or {}).get(nid, 0)

    def box_anchor(self, n: "Node") -> int:
        """A box scrolled back stays on the lines it shows as new ones are appended: its offset from the newest line grows by the lines added
        since it was last drawn (n.base + len(n.lines) only grows: lines trimmed off the front do not count). The lines
        it added."""
        end, ends = n.base + len(n.lines), self.__dict__.setdefault("box_end", {})
        grown, ends[n.id] = end - ends.get(n.id, end), end
        back = self.__dict__.get("box_back")
        if grown > 0 and back and back.get(n.id, 0) > 0:
            back[n.id] += grown
            return grown
        return 0

    def hwheel_state(self, hit: dict) -> dict | None:
        """The unwrapped pane under the pointer that scrolls sideways (the viewer, or a process window's details), else None."""
        if hit.get("area") == "viewer" or (hit.get("area") is None and "hit" not in hit and self.overlay_name() == "viewer"):
            st = self.__dict__.get("viewer")
        elif (hit.get("hit") or ("",))[0] == "zdetail" and self.overlay_name() is None:
            st = self._procs[wid]["z"] if (wid := self.proc_of((hit["hit"][1:] or (None,))[0])) is not None else None
        else:
            st = None
        return st if st is not None and st.get("dxmax") else None

    def wheel_proc(self, hit: dict) -> str | None:
        """The process window whose listing or details are under the pointer (their tags carry it), None: none's."""
        reg, tgt = hit.get("region") or ("",), hit.get("hit") or ("",)
        return reg[2] if reg[0] == "zlist" and len(reg) > 2 else tgt[1] if tgt[0] == "zdetail" and len(tgt) > 1 else None

    def mouse_wheel(self, step: int, hit: dict) -> bool:
        """The wheel (step +1 down, -1 up): scrolls the open overlay (WHEEL_LINES a notch where it scrolls text, one
        row where it moves a selection), a process window's part under the pointer, the tree's selection, the grid's pages."""
        if (hit.get("hit") or ("",))[0] == "wtitle":
            return True                            # over a window's title line: nothing (critique fix 11)
        ov = hit.get("area") or (None if "hit" in hit or "region" in hit else self.overlay_name())
        if ov == "help":
            # no more than the room a notch, so a room of a line or two skips no line
            notch = min(WHEEL_LINES, self.__dict__.get("_help_room", WHEEL_LINES))
            self.help_top = max(0, self.__dict__.get("help_top", 0) + step * notch)
            self._help_wheel = True   # the wheel scrolls; the view stays where it puts it (help_panel)
        elif ov == "viewer":
            self.viewer_scroll(step * WHEEL_LINES)
        elif ov == "info" and hit.get("pane") == "details":   # over the details: scroll its output (up: older)
            self.info["dback"] = max(0, self.info.get("dback", 0) - step * WHEEL_LINES)
        elif ov == "info" and self.__dict__.get("_info_nav"):   # a list: the wheel moves the selection, as ↑ / ↓ do
            return self.info_key("down" if step > 0 else "up")
        elif ov == "info":
            self.info["top"] = max(0, self.info["top"] + step * WHEEL_LINES)
        elif ov is not None:
            return self.screen_key(ov, "down" if step > 0 else "up")
        elif (wid := self.proc_of(self.wheel_proc(hit))) is not None:   # a process window's part under the pointer
            z = self._procs[wid]["z"]
            if (hit.get("hit") or ("",))[0] == "zdetail":
                z["dscroll"] = max(0, z["dscroll"] + step * WHEEL_LINES)
            else:
                self.list_wheel(z, step * WHEEL_LINES)
        elif (tgt := hit.get("hit") or ("",))[0] == "trow" or (hit.get("region") or ("",))[0] == "side":   # over the sidebar: its selection, whoever has the keys
            self.side_step(step)
            self.proc_follow()                     # (its window comes forward when it is open)
        elif tgt[0] in ("detail", "node"):
            # over a process box: scroll that box's lines. Up goes back in
            # time; down returns towards the newest line, where the box follows its output again.
            nid = tgt[1]
            back = self.__dict__.setdefault("box_back", {})
            back[nid] = max(0, back.get(nid, 0) - step * WHEEL_LINES)
        else:   # (a list): the wheel moves the selection, as ↑ / ↓ do
            return self.main_key("down" if step > 0 else "up")
        return True
