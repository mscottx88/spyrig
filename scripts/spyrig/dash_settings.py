"""Settings (o): the rows, their values, changing and applying them."""
from __future__ import annotations

import math
from rich.console import Group
from rich.table import Table
from rich.text import Text
from rich.cells import cell_len
from rich import box
from spyrig import motion as motion_fx
from spyrig.common import set_limits, _number
from spyrig.theme import THEMES, ICON_SETS
from spyrig.usage import context_file, compact
from spyrig.readers import Transcript
from spyrig.attention import ring
from spyrig.procs import live_session_ids
from spyrig.system import rate_file, SYSTEM
from spyrig.prefs import (
    INTERVALS, STALE_MINUTES, CONTEXT_WINDOWS, BOOL_PREFS, PREF_DEFAULTS, ATTENTION, SIGNAL_CHOICES, MOTION_NUMBERS,
    ANIM_PREFS, GAUGE_AT)
from spyrig.render import text_sig
from spyrig.keyboard import Typed, TEXT_ENTRY
from spyrig import keyset
from spyrig.helptext import SETTINGS, SETTINGS_KEYED, SETTING_FLAG, SETTING_SECTIONS, SETTING_SECTION, SETTINGS_DESC_LINES
from spyrig.lists import follow_view, grouped_entries, grouped_stops, grouped_step, grouped_wraps, fit_keys, range_note, Search


class SettingsMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # ---------- settings (o) ----------
    def setting_choices(self, key: str) -> list:
        if key == "comet":
            return ["off", *motion_fx.COMET_ON[::-1]]   # off | focus | output
        if key == "title":
            return ["off", *motion_fx.TITLE_EVERY]       # off | often | sometimes | rarely
        if key == "hide":
            return [0, *STALE_MINUTES]                    # at once | after 5 … 60 min | never
        if key in SIGNAL_CHOICES:
            return list(SIGNAL_CHOICES[key])
        return {"theme": list(THEMES), "tree_sidebar": [True, False], "gauge_at": list(GAUGE_AT), "interval": self.intervals(),
                **{b: [True, False] for b in (*BOOL_PREFS, *ANIM_PREFS)},
                "active_only": [True, False], "bell": [True, False], "mouse": [True, False], "mouse_focus": [True, False],
                "wrap_details": [True, False], "stale": STALE_MINUTES,
                "context_window": CONTEXT_WINDOWS, "attention": list(ATTENTION), "system": list(SYSTEM),
                "icons": list(ICON_SETS), **{k: list(v) for k, v in MOTION_NUMBERS.items()}}[key]

    def setting_value(self, key: str):
        if key == "theme":
            return self.theme
        if key == "tree_sidebar":
            return bool(self.__dict__.get("sidebar"))
        if key == "gauge_at":
            return getattr(self, "gauge_at", "top")
        if key in ("interval", "active_only"):
            return getattr(self, key)
        if key == "hide":
            return 0 if self.active_only else getattr(getattr(self, "a", None), "stale", PREF_DEFAULTS["stale"])
        if key == "icons":
            return self.icon_set()
        if key == "comet":
            return self.comet_on() if self.opt("anim_comet") else "off"
        if key == "title":
            return self.title_every() if self.opt("anim_title") else "off"
        return getattr(getattr(self, "a", None), key, PREF_DEFAULTS[key])

    def setting_text(self, key: str, v) -> str:
        if key == "finish_alerts":
            return {"failures": "failures only"}.get(v, str(v))
        if key == "fps":
            return f"{v:g} fps"
        if key == "screensaver":
            return f"{v:g} min" if v else "off"
        if key == "interval":
            return f"{v:g} s"
        if key == "bell":   # 🔔 on / 🔕 off with the emoji
            return self.icp("bell_on" if v else "bell_off") + ("on" if v else "off")
        if key in ("active_only", "tree_sidebar", "mouse", "mouse_focus", "wrap_details", *BOOL_PREFS, *ANIM_PREFS):
            return "on" if v else "off"
        if key == "stale":
            return "never" if v == math.inf else f"{v:g} min"
        if key == "hide":
            return "at once" if not v else "never" if v == math.inf else f"after {v:g} min"
        if key == "context_window":
            return compact(int(v)) if v else "auto"
        if key == "attention":
            return {"questions": "questions only"}.get(v, str(v))
        if key == "system":
            return {"all": "header + boxes", "header": "header only"}.get(v, str(v))
        if key == "spinner_style":   # its name and a frame as these icons draw it (a fallback shows the default's)
            frames, rate = motion_fx.spinner_frames(self.icon_set(), v)
            frame = frames[0]
            # the chosen style spins in its row while the settings screen is open; it registers as drawn, so the frame tick keeps running even
            # when no box is running. Static where spinners are not drawn (Motion not full, Spinners off, --once).
            if getattr(self, "settings", None) is not None and v == self.setting_value(key) and self.anim_on("anim_spinner"):
                an = self.animator()
                an.drawn.add("spinner")
                frame = frames[int(an.now * rate) % len(frames)]
            return f"{v} {frame}"
        return str(v)

    def change_setting(self, key: str, step: int) -> None:
        """Step a setting to the next (+1) or previous (-1) value, wrapping. A flag's value that is
        not on the list (--stale 7) moves to the nearest listed value in that direction."""
        choices, cur = self.setting_choices(key), self.setting_value(key)
        if cur in choices:
            new = choices[(choices.index(cur) + step) % len(choices)]
        elif cur is None or _number(cur):
            rank = lambda v: -1 if v is None else v
            above = [c for c in choices if rank(c) > rank(cur)]
            below = [c for c in choices if rank(c) < rank(cur)]
            new = (above[0] if above else choices[0]) if step > 0 else (below[-1] if below else choices[-1])
        else:
            new = choices[0]
        self.apply_setting(key, new)

    def apply_setting(self, key: str, v) -> None:
        """Apply at once (the screen behind previews it) and save."""
        if key == "theme":
            self.set_theme(v)
        elif key == "tree_sidebar":   # (a process window in front stays: the window behind it changes)
            if v:
                self.show_sidebar()
            elif self.__dict__.get("sidebar"):
                self.toggle_sidebar()
        elif key in ("gauge_at", "interval", "active_only"):
            setattr(self, key, v)
        elif key == "hide":    # at once: f's toggle on; a delay: f's toggle off and that many minutes
            self.active_only = not v
            if v:
                self.a.stale = float(v)
                getattr(self.a, "run_only", {}).pop("stale", None)   # changed here: saved from now on
        elif key == "comet":   # off clears the comet's on/off; focus/output switch it on and say where
            self.a.anim_comet = v != "off"
            if v != "off":
                self.a.comet_on = v
        elif key == "title":   # the same for the title name: off, or on and how often
            self.a.anim_title = v != "off"
            if v != "off":
                self.a.title_every = v
        else:
            setattr(self.a, key, float(v) if key == "stale" else v)
            getattr(self.a, "run_only", {}).pop(key, None)   # changed here: saved from now on
        if key == "limits":
            self.apply_limits()
        self._ns = None
        self.remember()
        if key == "bell" and v and self.live_screen():   # switched on: one ring, so you hear what you enabled
            ring()                                         # switched off stays silent

    def apply_limits(self) -> None:
        """Resource limits changed: the readers' caps switch at once and the session's transcripts
        and logs are read again, so lifting the caps brings back the lines they had dropped (and capping drops them).
        Capped again, a sub-second refresh goes up to 1 s; uncapped, motion the safety net reduced this run comes back."""
        up = self.uncapped()
        set_limits("uncapped" if up else "capped")
        if getattr(self, "interval", 1) < INTERVALS[0] and not up:
            self.interval = INTERVALS[0]
        an = self.__dict__.get("_anim")
        if up and an is not None:
            ro = getattr(self.a, "run_only", None) or {}
            if an.stage >= 2 and "motion" in ro:   # reduced by the safety net (frame_took), not by you
                self.a.motion = ro.pop("motion")
            an.stage, an.note = 0, None
            an.samples.clear()
        for m in self.together():
            m.read_again(up)

    def read_again(self, up: bool) -> None:
        """Forget what was read of the session: the next refresh reads it all, with the limits of now."""
        main = self.__dict__.get("main")
        if main is not None:
            tasks = self.__dict__.get("tasks")
            ended = tasks is not None and tasks.parent.name not in live_session_ids()
            self.main = Transcript(main.path, tail_bytes=4 * 1024 * 1024 if ended and not up else None)
            self.agents = {aid: Transcript(t.path) for aid, t in (self.__dict__.get("agents") or {}).items()}
            self.logs = {}

    def settings_search(self) -> "Search | None":
        """The settings screen's / search (Search, as every screen's), None while the screen is closed or has none."""
        return (getattr(self, "settings", None) or {}).get("search")

    def settings_rows(self) -> list[int]:
        """The rows the settings screen lists (indexes into SETTINGS): every row, or those matching the / search,
        every word of it in the row's label, section, description, shortcut or value text."""
        s = self.settings_search()
        q = (s.q if s is not None else "").lower().split()
        if not q:
            return list(range(len(SETTINGS)))
        out = []
        for n, (key, label, short, desc) in enumerate(SETTINGS):
            desc = keyset.shown(SETTINGS_KEYED[key])
            hay = f"{label} {SETTING_SECTION.get(key, '')} {desc} {self.setting_text(key, self.setting_value(key))}".lower()
            if all(w in hay for w in q):
                out.append(n)
        return out

    def settings_groups(self, rows: list[int]) -> list[tuple[str, list]]:
        """The listed rows by section, for grouped_entries / grouped_step: (section, [("row", n), ...]), in order."""
        out: list[tuple[str, list]] = []
        for n in rows:
            sec = SETTING_SECTION.get(SETTINGS[n][0], "Other")
            if not out or out[-1][0] != sec:
                out.append((sec, []))
            out[-1][1].append(("row", n))
        return out

    def settings_entries(self, rows: list[int], searching: bool = False) -> list[tuple[str, object]]:
        """What the screen lists, top to bottom: ("head", section name) before each section's rows, ("row", n); a
        folded section lists its heading alone (groups fold), except while a / search shows its
        matches; ("gap", section) is the blank line above every heading but the first, as help has."""
        out: list[tuple[str, object]] = []
        for e in grouped_entries(self.settings_groups(rows), self.__dict__.setdefault("_set_fold", set()), searching):
            if e[0] == "head" and out:
                out.append(("gap", e[1]))
            out.append(e)
        return out

    def settings_searching(self) -> bool:
        s = self.settings_search()
        return s is not None and s.active

    def settings_wraps(self, k: str) -> bool:
        """Whether Tab (Shift+Tab) would go round the settings' sections: the ring goes on to the next window then."""
        st, searching = self.settings, self.settings_searching()
        cur = ("head", st["head"]) if st.get("head") and not searching else ("row", st.get("i", 0))
        return grouped_wraps(self.settings_groups(self.settings_rows()), self.__dict__.setdefault("_set_fold", set()),
                             cur, k, searching)

    def settings_key(self, k: str) -> bool:
        st = self.settings
        if self.list_search_key(st, k):          # / and its typing (Search); Esc clears a kept search first
            if k == "/":
                st["head"] = None
            rows = self.settings_rows()
            if rows and st.get("i") not in rows:  # the selection stays on a listed row
                st["i"] = rows[0]
            return True
        if k in ("esc", "o", ",", "q", "Q"):     # q closes the screen; it never quits from here
            self.settings = None
            TEXT_ENTRY.clear()
            return True
        return self.settings_move(k)

    def settings_stops(self, rows: list[int], searching: bool) -> list[tuple[str, object]]:
        """Where ↑↓ stop: every row listed, and a folded section's heading in its place. An open heading is never a
        stop."""
        return grouped_stops(self.settings_groups(rows), self.__dict__.setdefault("_set_fold", set()), searching)

    def settings_move(self, k: str) -> bool:
        """The grouped screens' model (grouped_step, beside KEY_SCREENS): ↑↓ (k/j), Home/End (< G),
        PgUp/PgDn go row to row (a folded section's heading is a stop in its place; an open one never is); Tab /
        Shift+Tab go to the next / previous section's heading (Shift+Tab on a row: its own; while a search shows its
        matches, a row); on a heading ← folds, → unfolds (open: into its first row), Space or Enter toggle; on a row
        ←→ (h/l, Enter) change it (the one exception) and Space folds its section (the cursor goes to its heading);
        - / = (or +) fold / unfold every section; a click on a heading toggles it and puts the cursor there. While a /
        search shows its matches the folds are ignored."""
        st, rows = self.settings, self.settings_rows()
        searching = self.settings_searching()
        fold = self.__dict__.setdefault("_set_fold", set())
        if isinstance(k, str) and not isinstance(k, Typed):
            k = {"k": "up", "j": "down", "h": "left", "l": "right"}.get(k, k)
        groups = self.settings_groups(rows)
        cur = ("head", st["head"]) if st.get("head") and not searching else ("row", st.get("i", 0))
        if cur[0] == "row" and k in ("left", "right", "enter") and cur in grouped_entries(groups, fold, searching):
            self.change_setting(SETTINGS[cur[1]][0], -1 if k == "left" else 1)   # a listed row: change its value
            return True
        cur = grouped_step(groups, fold, cur, k, max(1, st.get("room", 10) - 1), searching)
        if cur is None:
            return True
        if cur[0] == "head":
            st["head"] = cur[1]
        else:
            st.pop("head", None)
            st["i"] = cur[1]
        return True

    def setting_hint(self, key: str) -> str:
        """A settings row's note (the third column): why it does nothing now, or that a flag set it for this run. The
        main screen's key for a row is not shown (keys like t or f do nothing while settings is open)."""
        run_only = getattr(getattr(self, "a", None), "run_only", {}) or {}
        rk = "stale" if key == "hide" else key           # the row's flag: --stale sets Hide finished's delay
        hint = f"{SETTING_FLAG[rk]} · this run only" if rk in run_only else ""
        if key == "attention" and not self.hooks_installed():
            hint = "hooks not installed · see SKILL.md"
        if key == "usage_window" and not rate_file().exists() and not context_file("x").parent.is_dir():
            hint = "status line not installed · see SKILL.md"
        if (key in motion_fx.ANIMATIONS or key in MOTION_NUMBERS or key in ("comet", "comet_speed", "comet_on", "spinner_style", "title")) \
                and self.motion() != "full":
            hint = f"needs Motion full (now {self.motion()})"
        if key == "gradient" and self.setting_value(key) != "off":
            if not self.truecolor():
                hint = "needs truecolor and a theme with its own colors"
            elif self.setting_value(key) == "rotating" and self.motion() != "full":
                hint = f"turns only with Motion full (now {self.motion()})"
        if key == "motion" and getattr(self.__dict__.get("_anim"), "stage", 0) >= 2:
            hint = "reduced for this run: frames too slow"
        return hint

    def settings_size(self, max_h: int | None = None, max_w: int | None = None) -> tuple[int, int]:
        """Width and height of the settings panel: borders, padding, the rows and their section headings, the search
        line (while there is one), a gap and the description (up to SETTINGS_DESC_LINES lines); cut to max_h (the
        rows then scroll with the selection). Sized for every row, so a search does not shrink it as you type."""
        h = len(SETTINGS) + 2 * len(SETTING_SECTIONS) - 1 + 1 + 5 + SETTINGS_DESC_LINES   # rows, headings, gaps
        # responsive width: wide enough for the longest note any row shows now, at least 74, at most max_w (the screen)
        lw, vw = self.settings_columns()
        notes = max((cell_len(self.setting_hint(k)) for k, *_ in SETTINGS), default=0)
        want = max(74, 6 + lw + 2 + vw + 2 + notes + 3)   # border + padding, the columns and their gaps, the bar
        return (want if max_w is None else max(40, min(want, max_w))), (h if max_h is None else max(8, min(h, max_h)))

    def settings_columns(self) -> tuple[int, int]:
        """The label and value columns' widths, from every row and every value it can take (static across pages); worked
        out once a frame (its place and its drawing both ask)."""
        memo = self.__dict__.get("_frame_memo")
        if memo is not None and "settings" in memo:
            return memo["settings"]
        pointer = self.ic("pointer")
        count = {name: sum(1 for k, *_ in SETTINGS if SETTING_SECTION.get(k) == name) for name in set(SETTING_SECTION.values())}
        lw = max(2 + cell_len(pointer) + 1 + max(cell_len(label) for _, label, *_ in SETTINGS),   # rows sit under their heading
                 max(cell_len(self.ic("fold_closed")) + len(f" {name} ({n})") for name, n in count.items()))
        got = lw, self.setting_value_width() + 4
        if memo is not None:
            memo["settings"] = got
        return got

    def settings_panel(self, h: int | None = None, w: int | None = None) -> Panel:
        s = getattr(self, "settings", None) or {}
        srch = self.settings_search() or Search()
        q, typing = srch.q, srch.typing
        rows = self.settings_rows()
        i = s.get("i", 0)
        if rows and i not in rows:
            i = rows[0]
            if s:
                s["i"] = i
        searching = srch.active
        entries = self.settings_entries(rows, searching)
        fold = self.__dict__.setdefault("_set_fold", set())
        head = s.get("head") if not searching and s.get("head") else None   # a heading holds the cursor (Tab, or folded)
        cur = ("head", head) if head else ("row", i)
        if cur not in entries and cur[0] == "row":   # inside a folded section: its heading shows the place
            cur = ("head", SETTING_SECTION.get(SETTINGS[i][0], "Other"))
        body_h = len(entries) if h is None else max(1, h - 5 - SETTINGS_DESC_LINES - (1 if searching else 0))
        room = min(len(entries), body_h)
        at = entries.index(cur) if cur in entries else 0
        first = follow_view(s.get("top", 0) if s else 0, at, at, room, len(entries))   # no recentering on every move
        if s:
            s["top"] = first
        shown = entries[first:first + room]
        if first and len(shown) > 1 and shown[0][0] == "row" and shown[1][0] == "row" and at != first:
            shown[0] = ("head", SETTING_SECTION.get(SETTINGS[shown[1][1]][0], "Other"))   # a cut section keeps its heading
        top = first   # (a blank line may sit at the top: the view moves as on every screen, follow_view)
        if s:
            s["room"] = room
        # every column sized from all the rows, not the page showing, so nothing shifts as the rows scroll

        pointer = self.ic("pointer")
        count = {name: sum(1 for k, *_ in SETTINGS if SETTING_SECTION.get(k) == name) for name in set(SETTING_SECTION.values())}
        heading = lambda name: self.group_head(name, name in fold and not searching, count.get(name, 0))
        lw, vw = self.settings_columns()
        value_w = vw - 4   # (setting_value_width, not measured again for each row)
        t = Table.grid(expand=True, padding=(0, 2))
        t.add_column(no_wrap=True, width=lw)
        t.add_column(no_wrap=True, width=vw)
        t.add_column(no_wrap=True, overflow="ellipsis", ratio=1)
        # what the table draws (body_sig, through with_bar), so the panel's rows come from the frame cache while no row
        # changed: rich lays a three-column table out at every draw. The columns are fixed above (lw, vw); each row is
        # its cells' Texts and its row style
        drawn = []

        def add_row(*cells, style=None):
            t.add_row(*cells, style=style)
            drawn.append((tuple(text_sig(c) for c in cells), style))
        for kind, what in shown:
            if kind == "gap":
                add_row(Text(""), Text(""), Text(""))
                continue
            if kind == "head":   # a section's heading: ← → Space or a click fold and unfold it
                lit = cur == ("head", what)
                hc = [heading(what), Text(""), Text("")]
                if lit:   # the name only, as on every list
                    hc[0] = self.lit_name(hc[0])
                add_row(*hc, style=self.row_style(None, ("shead", what)))
                continue
            n = what
            key, label, short, _ = SETTINGS[n]
            sel = cur == ("row", n)
            hint = self.setting_hint(key)
            sc = [self.mark(Text("  " + (f"{pointer} " if sel else " " * (cell_len(pointer) + 1)) + label,   # the letters / matched
                                 style=self.th["title"] if sel else self.th["fg"]), q),
                  self.mark(self.setting_value_text(n, key, value_w), q),
                  self.mark(Text(hint, style=self.th["dim"]), q)]
            if sel:   # the name only: the setting's label, as the tree lights its label
                sc[0] = self.lit_name(sc[0])
            add_row(*sc, style=self.row_style(None, ("set", n)))
        if not rows:
            add_row(Text("no setting matches", style=self.th["dim"]), Text(""), Text(""))
        t.sig = ("settings", lw, vw, tuple(drawn))
        if cur[0] == "head":
            folded = cur[1] in fold
            desc = Text(f"{cur[1]}: {count.get(cur[1], 0)} settings" + keyset.shown(
                        (f", folded · {self.ic('right')} «Space» or {self.ic('enter')} unfold · «=» all · Tab next group" if folded else
                         f" · {self.ic('left')} «Space» or {self.ic('enter')} fold · {self.ic('right')} its first row · «-» all · Tab next group"), "settings"),
                        style=self.th["dim"])
        else:
            desc = Text(keyset.shown(SETTINGS_KEYED[SETTINGS[i][0]]) if rows else "", style=self.th["dim"])
        saved = getattr(getattr(self, "a", None), "remember", False)   # (on the title: the footer has no room for it)
        # the shared wording (KEY_SCREENS' model) and position (range_note: the rows in view), fitted to the panel:
        # the least useful dropped first, the Esc hint last
        ud, lr = self.ic("updown"), self.ic("leftright")
        if typing:
            hints = ["type to search", f"{ud} move", f"{lr} change", f"{self.ic('enter')} done"]
        elif searching:   # (Tab moves a row while a search shows its matches: no heading is a stop then)
            hints = [f"{ud} move", f"{lr} change", "«/» search"]
        else:
            hints = [f"{ud} move", "Tab group", f"{lr} change", "«/» search", "«Space» fold", "«-»/«=» all"]
        seen = [rows.index(e[1]) for e in shown if e[0] == "row" and e[1] in rows]   # the setting rows in view
        note = range_note(seen[0], seen[-1] - seen[0] + 1, len(rows)) if seen and room < len(entries) else ""
        foot = fit_keys(f"{note} · " if note else "", hints, "Esc clear" if searching else self.esc_close("settings"),
                        (w or self.settings_size()[0]) - 8, "settings")
        # a scroll bar when the rows do not all fit, as help, info and zoom have
        parts = [self.with_bar(t, ("settings",), len(shown), len(entries), min(top, max(0, len(entries) - len(shown))),
                               self.th["title"]), Text(""), desc]
        if searching:   # the search line on top: what you typed (a cursor while typing) and how many rows match
            parts.insert(0, self.search_line(srch, f"{len(rows)} of {len(SETTINGS)}"))
        title = Text(" settings ", style=self.th["title"])
        title.append("· saved automatically " if saved else "· not saved (--fresh) ", style=self.th["dim"])
        return self.overlay_box(Group(*parts), win="settings", title=title, title_align="left",
                     subtitle=Text(f" {foot} ", style=self.th["dim"]), subtitle_align="right",
                     border_style=self.frame(self.th["main"]), box=getattr(box, self.th["box"]),
                     style=self.base, padding=(1, 2))
