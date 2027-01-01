"""The frame: style helpers, the frame cache, R (record), the title line, render() and draw_frame()."""
from __future__ import annotations

import json, os, time
from datetime import datetime
from pathlib import Path
from rich.console import Group
from rich.style import Style
from rich.text import Text
from rich.cells import cell_len
from rich import box
from spyrig import keyset
from spyrig import motion as motion_fx
from spyrig import record as spyrig_record
from spyrig.common import dash_dir, ago, tilde, one_line
from spyrig.theme import SESSION_LABEL, SESSION_ROLE
from spyrig.usage import money
from spyrig.sessions import project_slug
from spyrig.render import FrameCache, FRAME_CACHE_ON, GaugePanel, Frame, part_painter, Tag
from spyrig.helptext import SETTINGS
from spyrig.lists import keys_row

# The window state report's file (SPYRIG_STATE), for the window contract proof (scripts/tests/contract_proof.py):
# read once; unset, no frame writes anything.
STATE_FILE = os.environ.get("SPYRIG_STATE") or None


class FrameMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # ---------- the mouse: what a frame tags (hit_at reads it back) and what a click or the wheel does ----------
    def mouse_on(self) -> bool:
        """Mouse reporting is on: the Mouse setting (--no-mouse: off for the run), on main()'s live screen, with a
        keyboard to read (stdin a TTY). A --once frame, the text outputs and a test's Dashboard never tag or show
        close marks, so they draw exactly as before."""
        a = getattr(self, "a", None)
        return bool(getattr(a, "mouse", False) and getattr(a, "animate", False) and getattr(a, "mouse_tty", False))

    def tagged(self, renderable, **meta):
        """`renderable` tagged for clicks (Tag) while the mouse is on; as it is otherwise (no cost per frame)."""
        return Tag(renderable, **meta) if self.mouse_on() else renderable

    def group_head(self, name: str, folded: bool, n: int) -> Text:
        """A group's heading, drawn the same on help, settings and info: the
        fold mark (▾ open, ▸ folded), the name, and how many rows it hides when folded; bold in the title color."""
        return Text(f"{self.ic('fold_closed' if folded else 'fold_open')} {name}" + (f" ({n})" if folded else ""),
                    style=f"bold {self.th['title']}")

    def lit_style(self, role: str = "fg") -> Style:
        """The selected row's one color (lit): the theme's `role` color on its background, reversed. Also a lit row's
        row style where a column has a style of its own (help's key column), so its padding is lit the same."""
        th = self.th
        return Style(color=Style.parse(th[role]).color, bgcolor=Style.parse(th["bg"]).color, reverse=True, dim=False)

    def lit(self, t: Text, start: int = 0, role: str = "fg", end: int | None = None) -> Text:
        """Light a selected row's cell as one color. The row's reverse alone showed each cell reversed in its own role
        color (state, warn, dim: stripes, found by the render checker); this span, laid last over the cell, sets the
        theme's `role` color on its background before reversing, so the highlight is one color end to end. Bold and
        underline (the search's letter marks) and click targets stay; dim and a cell's own reverse are undone.
        With `end`, only t[start:end] is lit (a list's name, not the padding past it)."""
        st = self.lit_style(role)
        t.stylize(st, start, end)
        if not start and end is None:   # the cell's padding past its text takes the base style: lit the same
            t.style = (Style.parse(t.style) if isinstance(t.style, str) else t.style) + st
        return t

    def lit_name(self, t: Text, start: int = 0) -> Text:
        """A list's selected row: only its name lit (as the tree does), from `start` (past a tree's lines or a leading mark) to the text's end, not the padding."""
        start = max(start, len(t.plain) - len(t.plain.lstrip()))   # not an indent before it either
        return self.lit(t, start, end=max(start + 1, len(t.plain.rstrip())))

    def row_style(self, style: str | None, hit: tuple):
        """A table row's style with its click target (a row of the tree, settings, the session list, ...)."""
        if not self.mouse_on():
            return style
        return (Style.parse(style) if style else Style()) + Style(meta={"hit": hit})

    def setting_value_width(self) -> int:
        """The widest value any settings row can show (its current value included: a flag's value off the list), so
        every › sits in one column and never moves as a value changes. The choices' width is kept until what they are
        drawn with changes (the icons, the refresh choices): open, settings asks for it several times a frame."""
        key = (self.icon_set(), tuple(self.intervals()))
        got = self.__dict__.get("_choices_w")
        if got is None or got[0] != key:
            got = self._choices_w = (key, max(cell_len(str(self.setting_text(k, c))) for k, *_ in SETTINGS
                                              for c in self.setting_choices(k)))
        return max(got[1], *(cell_len(str(self.setting_text(k, self.setting_value(k)))) for k, *_ in SETTINGS))

    def setting_value_text(self, n: int, key: str, vw: int | None = None) -> Text:
        """A settings row's `‹ value ›`, the value padded to setting_value_width (`vw`: that width, when the caller
        already has it); with the mouse on, a click on ‹ steps back, on the value (or its padding) or › forward."""
        v = Text(style=self.th["main"])
        step = (lambda d: Style(meta={"hit": ("set", n, d)})) if self.mouse_on() else (lambda d: None)
        v.append(self.ic("value_open"), style=step(-1))
        v.append(" ")
        val = str(self.setting_text(key, self.setting_value(key)))
        v.append(val, style=step(1))
        vw = self.setting_value_width() if vw is None else vw
        v.append(" " * (1 + max(0, vw - cell_len(val))), style=step(1))
        v.append(self.ic("value_close"), style=step(1))
        return v

    def overlay_box(self, body, win: str = "", rate_of: str | None = None, **kw) -> Panel:
        """An open screen's panel (dress() puts the window's buttons on it), its border shaded (gradient) and, while it
        is the active window (`win`), the comet round it."""
        return GaugePanel(body, painters=self.frame_painters(kw.get("border_style"), win, rate_of), cache=self.frame_cache(), **kw)

    def frame_cache(self, which: str = "boxes") -> "FrameCache":
        """The rendered panels this Dashboard reuses between frames (FrameCache: keyed by what they draw). The header
        has a small one of its own: its clock and spinner change most frames, and its misses would crowd the boxes'. So
        has the sidebar's panel ("tree"), and so has a details pane ("text"); the sidebar's rows ("tree:rows",
        GridRows) have one sized for a few screens of rows: a spinner turning misses the tree's panel every frame but
        only the rows it is in."""
        caches = self.__dict__.get("_frame_caches")
        if caches is None:
            caches = self._frame_caches = {}
        c = caches.get(which)
        if c is None:
            c = caches[which] = FrameCache({"header": 24, "tree": 24, "text": 24, "tree:rows": 512}.get(which))
        return c

    # ---------- R: record the screen (spyrig.record: an asciicast file of what the terminal received) ----------
    def toggle_record(self) -> bool:
        """R: start recording to <agent-dashboard>/recordings/<time>.cast.gz, or stop and say where it went. Only
        main()'s live screen records: Screen copies each frame's bytes to self.recorder."""
        if self.__dict__.get("recorder") is not None:
            self.stop_record()
        elif not self.live_screen():
            self.flash("recording needs the live screen")
        else:
            self.start_record(spyrig_record.default_path(dash_dir()))
        return True

    def start_record(self, path: Path, mark: bool = True, size: tuple | None = None) -> None:
        """Open a recording; `mark` draws ● REC and its time in the header (R). --record passes False: a filmed run."""
        w, h = size or self.__dict__.get("_size") or (80, 24)
        try:
            self.recorder, self.rec_mark = spyrig_record.Recorder(path, w, h), mark
        except OSError as e:
            if not mark:
                raise
            self.flash(f"cannot record: {e.strerror or e}", 8)
            return
        if mark:
            self.flash(f"recording: {tilde(str(path))}" + keyset.shown(" · «R» stops"), 4)

    def stop_record(self) -> Path | None:
        """Close the recording (R again, or quitting); None when none was open."""
        rec, self.recorder = self.__dict__.get("recorder"), None
        if rec is None:
            return None
        secs, path = int(rec.elapsed()), rec.close()
        what = f"recording cut short ({rec.error})" if rec.error else f"recorded {secs // 60}:{secs % 60:02d}"
        self.flash(f"{what}: {tilde(str(path))}", 8)
        return path

    def rec_text(self) -> str | None:
        """The header's mark while R records: "● REC 1:05"; None when not recording or recording unmarked."""
        rec = self.__dict__.get("recorder")
        if rec is None or not self.__dict__.get("rec_mark"):
            return None
        secs = int(rec.elapsed())
        return f"{self.ic('recording')} REC {secs // 60}:{secs % 60:02d}"

    def project_name(self) -> str:
        """The session's project folder: its name from the transcript's cwd, else from the projects folder slug."""
        main = self.__dict__.get("main")
        cwd = getattr(main, "start_cwd", "") or getattr(main, "cwd", "")
        if main is not None and cwd:
            return os.path.basename(cwd.rstrip("/")) or cwd
        slug = self.tasks.parent.parent.name.replace(project_slug(str(Path.home())), "~")
        return slug.removeprefix("~-") or slug

    def branch_name(self) -> str:
        """The session's git branch, from its transcript (Claude Code records gitBranch on each entry); "" if none."""
        main = self.__dict__.get("main")
        return getattr(main, "branch", "") or ""

    def top_title(self, width: int) -> Text:
        """The title bar, left: the project name (the wordmark) and the git branch, the branch cut to
        fit beside the buttons."""
        pal = self.pal()
        name = self.project_name()
        if pal is not None:   # the wordmark: a static gradient (no frames)
            t = motion_fx.gradient_text(name, pal.wordmark, self.th["title"])
        else:
            t = Text(name, style=self.th["title"])
        if br := self.branch_name():
            room = width - 4 - 2 - t.cell_len - 3 - 2 - (9 if self.mouse_on() else 0)   # corners, padding, " · ", the buttons
            if room >= 6:
                t.append(" · ", style=self.th["dim"])
                t.append(br if len(br) <= room else br[:room - 1] + "…", style=self.th["fg"])
        t.append(" ")   # a gap before the border's line runs on (without it rich pads the title)
        return Text.assemble(t)   # its style as the first span: rich's panel would lay it over the gradient

    def title_forms(self) -> list[Text]:
        """The title bar, right (the session's title): the longest that fits beside the project."""
        out = []
        for limit in (80, 64, 48, 36, 24, 16, 8):
            t = self.session_title(limit)
            if t and (not out or out[-1].plain.strip() != t):
                out.append(Text(f" {t}" + (" " if self.mouse_on() else ""), style=self.th["title"]))
        return out

    def frame_buttons(self) -> Text | None:
        """The frame's - + X: every window minimized, every one restored, quit."""
        if not self.mouse_on():
            return None
        held = self.held_button()
        key = (self.th["title"], self.ic("close"), held)   # drawn again only when one of these changes, not every frame
        memo = self.__dict__.get("_frame_buttons") if FRAME_CACHE_ON else None
        if memo is not None and memo[0] == key:
            return memo[1].copy()   # a copy: the frame's panel puts it on its title (GaugePanel._draw)
        t = Text()
        for mark, hit in (("-", ("frame", "min")), ("+", ("frame", "max")), (self.ic("close"), ("quit",))):
            t.append(f" {mark} ", style=Style.parse(self.th["title"]) + Style(meta={"hit": hit}, reverse=hit == held))
        t.right_crop(1)
        self._frame_buttons = (key, t.copy())
        return t

    def session_title(self, limit: int = 48) -> str:
        """The session's title (a /rename title, Claude Code's own, else its first prompt), cut to `limit`."""
        main = self.__dict__.get("main")
        if main is None or not hasattr(main, "title"):
            return ""
        # drawn twice a frame (the frame's title and the session window's), from a first prompt that can be a whole
        # document: cut once per title string
        raw = main.title()
        memo = self.__dict__.get("_session_title")
        if memo is None or memo[0] is not raw:
            memo = self._session_title = (raw, {})
        got = memo[1].get(limit)
        if got is None:
            got = memo[1][limit] = one_line(raw, limit)
        return got

    def render(self, width: int, height: int, fresh: bool = True):
        """fresh=False redraws from the last data (a key press, paused, or an animation frame)."""
        size, self._drawn_size = self.__dict__.get("_drawn_size"), (width, height)
        if size is not None and size != (width, height):
            self.let_go()   # resized: a held drag's place and preview are gone, even when this frame comes before the
                            # "resize" key does (a frost at the old size, sliced at the new width, crashed it)
        # what one frame works out more than once, kept for that frame only (a box's forms and a wait's style: its
        # panel's and the session window's title line's, the 1.3 bench gate); never across frames, nor outside one
        self._frame_memo = {} if FRAME_CACHE_ON else None
        try:
            return self.draw_frame(width, height, fresh)
        finally:
            self._frame_memo = None
            if STATE_FILE:
                self.write_state(STATE_FILE)

    def window_state(self) -> dict:
        """The windows as a test reads them (SPYRIG_STATE): each desk window's panes, state, rect and whether it is
        active, the session window's panes with theirs, the pane with the keys and the window in front. Rects are the
        workspace's (its first row is `ws`)."""
        desk, rects = self.desk(), self.__dict__.get("_rects") or {}
        wins = []
        for w in desk.windows():
            win = desk.win_of(w["on"])
            wins.append({**w, "rect": list(win.rect) if win is not None and win in desk.view else None})
        panes = [{"pane": r["on"], "state": r["state"], "member": r.get("member"), "doc": bool(r.get("doc")),
                  "rect": list(rects[r["on"]]) if r["on"] in rects else None} for r in self.window_rows(desk)]
        parts = [{"pane": r["on"], "state": r["state"], "home": wid, "member": None,   # a process window's parts at
                  "rect": list(rects[r["on"]]) if r["on"] in rects and r["state"] not in ("closed", "min") else None}
                 for wid in (self.proc_windows() if self.__dict__.get("_procs") else [])   # home ("home": that window)
                 for r in self.proc_part_rows(wid)]
        return {"keys": self.active_pane(), "front": self.front_window(), "ws": list(self.__dict__.get("_ws") or ()),
                "windows": wins, "panes": panes, "parts": parts}

    def write_state(self, path: str) -> None:
        """Write window_state() to `path` when it differs from the last one written (whole: a reader never sees half)."""
        try:
            text = json.dumps(self.window_state(), sort_keys=True, default=str)
        except Exception as e:   # (a report that cannot be made says why, rather than stopping the frame)
            text = json.dumps({"error": f"{type(e).__name__}: {e}"})
        if text == self.__dict__.get("_state_written"):
            return
        tmp = f"{path}.{os.getpid()}.tmp"
        try:
            with open(tmp, "w") as f:
                f.write(text)
            os.replace(tmp, path)
        except OSError:   # (a file that cannot be written never stops the frame; the next frame tries again)
            return
        self._state_written = text

    def draw_frame(self, width: int, height: int, fresh: bool):
        an = self.animator()
        self._size = (width, height)   # a recording started by R opens at this size
        ticking = self.frame_tick() is not None   # the tick runs (from the last frame's drawing): a rotating gradient turns
        an.begin(time.time())   # what this frame draws that moves registers itself (an.drawn): the tick runs on that
        if self.gradient_mode() == "rotating":
            an.rotate(ticking and self.live_screen())
        if fresh or getattr(self, "_ns", None) is None:
            if fresh:
                self.poll()
            self._ns = self.nodes()   # box text is styled here, so a theme change rebuilds it
            if fresh and not getattr(getattr(self, "a", None), "once", False):
                self.observe_motion(self.__dict__.get("_ns_all") or self._ns, an.now)
        ns = self._ns
        if an.about is not None:   # the about screen: over everything, until a key or a click
            return self.about_view()
        if an.saver is not None and not getattr(self, "help", False) and getattr(self, "picker", None) is None \
                and getattr(self, "settings", None) is None:
            return self.saver_view()
        icons = self.icon_set()
        pal = self.pal()
        info = Text()   # the status bar's state text; the project, the branch and the session title are on the title bar
        if (rec := self.rec_text()) is not None:   # R is recording: first, so it is never cut off
            info.append(rec, style="bold " + self.th["fail"])
            info.append(" · ", style=self.th["dim"])
        st = getattr(self, "state", "active")
        mark = self.ic(st)
        if st == "active" and self.anim_on("anim_spinner"):   # spins like a running box
            an.drawn.add("spinner")
            mark = an.spin(icons)
        elif st == "idle":
            mark = self.snooze_mark("main") or mark
        info.append(f"{mark} {SESSION_LABEL[st]}", style=self.th[SESSION_ROLE[st]] if st != "active" else self.th["main"])
        if waits := self.waiting_count():
            info.append(" · ", style=self.th["dim"])
            info.append(f"{self.ic('permission')} waiting on you: {waits}", style=self.wait_style(self.wait_keys(), self.th["warn"]))
            if bell := self.ic("bell_on" if self.bell_rings() else "bell_off"):   # 🔔 rings / 🔕 silent (emoji only)
                info.append(f" {bell}", style=self.th["warn"])
        if errs := self.loud_errors(ns):
            info.append(" · ", style=self.th["dim"])
            info.append(f"{self.ic('errors')} {errs} error{'s' if errs > 1 else ''}", style=self.th["fail"])
        live = self.live_count(ns)
        info.append(f" · {datetime.now():%H:%M:%S} · {live} process{'' if live == 1 else 'es'} · ", style=self.th["dim"])
        if self.opt("cost") and (total := self.session_cost()) is not None:
            info.append(f"{money(total, icons)} · ", style=self.th["dim"])
        if self.opt("usage_window") and (rl := getattr(self, "_rl", None)):
            for label, pct, left in rl:
                info.append(f"{label} {pct:.0f}%", style=self.th["fail" if pct >= 95 else "warn" if pct >= 80 else "fg"])
                info.append(f" {self.ic('resets')}{ago(left)} · ", style=self.th["dim"])
        # the theme's name, where it was before the readable header took it out (missed it): only
        # when the refresh segment and the full system figures still fit after it, so a short header drops it first
        every = f"{self.ic('paused')} {keyset.shown('paused («Space|space» resumes)')}" if self.paused else f"every {self.interval:g}s"
        # ahead of the system figures, which shorten to what is left; only a header too short for it and the refresh segment leaves it out
        if width - 6 - info.cell_len - len(every) - 3 >= len(self.theme) + 3:
            info.append(f"{self.theme} · ", style=self.th["dim"])
        info.append(every, style=self.th["warn"] if self.paused else self.th["dim"])
        if self.system_level() != "off" and (st := self.__dict__.get("sys")) is not None:
            room = width - 6 - info.cell_len - 3 - 14   # the frame's corners and padding, the " · " joint, a page number
            fit = next((f for f in st.forms(self.th, icons, self.setting_value("system_style"), self.sys_meter)
                        if f.cell_len <= room), None)
            if fit is not None:
                info.append(" · ", style=self.th["dim"])
                info.append_text(fit)
        foot = []
        if (note := an.note_text(time.time())) is not None:   # said once: motion was reduced for this run
            foot.append(Text(note, style=self.th["warn"]))
        if (fl := self.filter_line()) is not None:   # the / filter, over the window list
            foot.append(fl)
        # e / y / t: what happened, ahead of the key hints for a moment with Messages: keys (else message_marks)
        note = self.flash_text() if self.messages_style() == "keys" else None
        lead = Text()
        if note is not None:   # styled spans, not the line's base style, so the key hints keep their own colours
            lead.append(f"{note} ", style="reverse " + self.th["warn"])
            lead.append(" ", style=self.th["dim"])
        ov = None if self.__dict__.get("winmode") else self.overlay_name()
        screen = self.screen_name()
        if screen in ("grid", "grid:tree") and self.no_boxes():
            screen += ":empty"
        keys = keys_row(screen, icons, max(10, width - 4 - lead.cell_len), self.th["dim"], self.mouse_on(),
                        self.held_button(), ov is not None and self.docked_dialog(ov))
        bar = self.menu_bar()
        bar.place(2, 1, max(1, width - 4), width, height)
        header = [bar.row(memo=FRAME_CACHE_ON)]
        header[0].end = "\n"   # rows may follow it
        others = getattr(self, "others_asking", [])
        if self.asking() or others:   # its own row, blinking, so it is never cut off by the key list
            flash = self.wait_style(self.wait_keys(), self.th["warn"]) if self.attn_level() != "off" else self.th["warn"]
            ask, mark = Text(), self.ic("asking")
            if self.asking():
                ask.append(f" {mark} QUESTION FOR YOU: this session is waiting for your answer in Claude Code ", style=flash)
            if others:
                ask.append(("   " if self.asking() else "") + f" {mark} also waiting on you: session {', '.join(others)} " + keyset.shown("(«s» to switch) "), style=flash)
            header.insert(1, ask)
        if (toast := self.toast_line()) is not None:   # a finish alert, for TOAST_SECONDS
            header.insert(1, toast)
        if (lk := self.lock_line()) is not None and self.opt("lock_line"):   # (read either way: info lists it)
            header.append(lk)
        avail = height - 2 - len(header) - len(foot) - 2   # the frame's borders, the window list and the keys
        ws = self.workspace(ns, width, max(1, avail), fresh)
        self._ws = (1 + len(header), avail)
        if (pages := len(self.per_page)) > 1:
            info.append(f" · page {self.page + 1}/{pages}", style=self.th["title"])
        foot.append(self.window_list(width - 4, self.desk()))
        foot.append(lead + keys if note is not None else keys)   # the status bar: the keys now, each a click too
        for h in (*header, *foot):   # one row each, so the frame's rows are exact
            h.no_wrap, h.overflow = True, "ellipsis"
        info.truncate(max(1, width - 6), overflow="ellipsis")
        hb = self.frame(self.th["main"])
        kw = dict(box=getattr(box, self.th["box"]), border_style=hb, style=self.base, padding=(0, 1), cache=self.frame_cache("header"))
        paint = self.frame_painters(hb)
        top = GaugePanel(Group(*header), title=self.top_title(width), title_align="left", gauge=self.title_forms(), gauge_at="top",
                         painters=[part_painter(f, 0, height) for f in paint], **kw)
        top.buttons = self.frame_buttons()
        top.filler = self.title_name_fill()   # the spyrig name along the title bar's own line (Title name row)
        bottom = GaugePanel(Group(*foot), subtitle=info, subtitle_align="left",
                            painters=[part_painter(f, height - len(foot) - 2, height) for f in paint], **kw)
        return Frame(top, ws, bottom, len(header), len(foot), bar.drops(),
                     edges=(self.th["box"], hb, self.base, paint, self.icon_set() == "ascii",
                            self.th["bg"] != "default" and not getattr(getattr(self, "a", None), "no_color", False)),
                     marks=self.message_marks(width, height, len(header), len(foot)))

    # ---------- messages: what a key did, for a moment (the Messages setting; motion_fx has their clock) ----------
    def messages_style(self) -> str:
        """The Messages setting: rise (the default), toast, marquee or keys; an unknown value is rise."""
        v = getattr(getattr(self, "a", None), "messages", motion_fx.MESSAGES_DEFAULT)
        return v if v in motion_fx.MESSAGES else motion_fx.MESSAGES_DEFAULT

    def message_moves(self) -> bool:
        """A message may move and fade: main()'s live screen with Motion full. A --once frame, a test's Dashboard and
        Motion reduced or off show it still, where its style puts it, for as long as it shows."""
        return self.live_screen() and self.motion() == "full"

    def message_due(self) -> float | None:
        """Seconds until the message showing starts to move or fade (the loop wakes then: keyboard.next_wait); None
        when none waits to (flash_left wakes the loop when it goes)."""
        style = self.messages_style()
        if style == "keys" or not self.message_moves() or (m := self.flash_now()) is None:
            return None
        return motion_fx.message_due(style, m[1], m[2], self.truecolor())

    def message_strip(self, fade: float = 0.0) -> Style:
        """A message's strip: bold, the background's color on the title's, blended toward the background by `fade`
        (truecolor); the solid themes (and no truecolor) get the title style in reverse video, as bold alone is lost
        on text that is already bold."""
        th = self.th
        c, b = motion_fx.rgb(th["title"]), motion_fx.rgb(th["bg"])
        if not self.truecolor() or c is None or b is None:
            return Style.parse(th["title"]) + Style(bold=True, reverse=True)
        return Style(color=motion_fx.hexs(b), bgcolor=motion_fx.faded(c, b, fade), bold=True)

    def message_marks(self, width: int, height: int, head: int, foot: int) -> list:
        """The message showing, as Frame's marks ([(x, y, Text, lo, hi)]), where the Messages setting puts it; [] for
        none, and for keys (the keys row draws it). `head` / `foot`: the frame's rows between its borders.
        rise: on a strip (message_strip), centered, from the workspace's last row (just above the window list) up
        RISE_ROWS rows, fading (truecolor). toast: a small rounded box at the workspace's bottom right, inside the
        windows (its bottom line just above theirs), fading over its last TOAST_FADE seconds (truecolor). marquee:
        across the status line (the frame's bottom row) once; the line is as before after it. Still (where each starts; the marquee at the status line's left) unless message_moves().
        Cut with … to the frame; drawn only: each cell keeps the click of the cell under it, and no window moves."""
        style = self.messages_style()
        an = self.animator()
        m = self.flash_now(an.now) if style != "keys" else None
        if m is None:
            return []
        said, age, life = m
        moves = self.message_moves()
        fades = moves and self.truecolor()
        if moves and motion_fx.message_moving(style, age, life, fades):
            an.drawn.add("message")   # the animation tick runs while it moves (frame_tick), and stops once it is gone

        def cut(n: int) -> str:
            t = Text(" ".join(str(said).split()))
            t.truncate(max(1, n), overflow="ellipsis")
            return t.plain

        room = max(0, height - head - foot - 2)        # the workspace's rows
        last = head + room if room else max(1, head)   # its last row: just above the window list
        if style == "rise":
            got = motion_fx.rise_at(age, life, min(motion_fx.RISE_ROWS, max(0, room - 1))) if moves else (0, 0.0)
            if got is None:
                return []   # its last moment: faded out
            up, fade = got
            t = Text(f" {cut(width - 6)} ", style=self.message_strip(fade if fades else 0.0))
            return [((width - t.cell_len) // 2, last - up, t, 1, width - 1)]
        if style == "marquee":
            t = Text(f" {cut(width - 6)} ", style=self.message_strip())
            x = 1 + motion_fx.marquee_x(age, life, width - 2, t.cell_len) \
                if moves and life <= motion_fx.MARQUEE_LONGEST else 2
            return [(x, height - 1, t, 1, width - 1)]
        # toast
        th, fade = self.th, motion_fx.toast_fade(age, life) if fades else 0.0
        b = box.ASCII if self.icon_set() == "ascii" or th["box"] == "ASCII" else box.ROUNDED
        bg = motion_fx.rgb(th["bg"])
        if fades and bg is not None:
            line = Style(color=motion_fx.faded(motion_fx.rgb(th["title"]) or bg, bg, fade), bgcolor=motion_fx.hexs(bg))
            word = Style(color=motion_fx.faded(motion_fx.rgb(th["fg"]) or bg, bg, fade), bgcolor=motion_fx.hexs(bg), bold=True)
        else:
            base = Style.parse(self.base) if self.base else Style()
            line, word = base + Style.parse(th["title"]) + Style(bold=False), base + Style.parse(th["fg"]) + Style(bold=True)
        msg = cut(width - 8)
        n = cell_len(msg) + 2
        mid = Text(b.mid_left, style=line)
        mid.append(f" {msg} ", style=word)
        mid.append(b.mid_right, style=line)
        x = width - 2 - (n + 2)
        if room < 3:   # no room for its lines: the message alone, between its sides
            return [(x, last, mid, 1, width - 1)]
        # its bottom line one row above the workspace's last (the windows' bottom line), inside the windows (owner
        # default, pending the owner); on the last row itself when the workspace has no room for that
        end = last - 1 if room >= 4 else last
        top = Text(b.top_left + b.top * n + b.top_right, style=line)
        bottom = Text(b.bottom_left + b.bottom * n + b.bottom_right, style=line)
        return [(x, end - 2, top, 1, width - 1), (x, end - 1, mid, 1, width - 1), (x, end, bottom, 1, width - 1)]

    def box_lines(self, ns: dict[str, Node], n: Node) -> tuple[list, list]:
        """A box shows its own output only: commands are boxes of their own (with output) or rows in the sidebar.
        (A Claude transcript's token gauge sits in the box's top border, right-aligned: see gauge_forms.)"""
        return [], n.lines

    def session_cost(self) -> float | None:
        """≈ dollars over the main session and every agent read so far; None before any priced reply."""
        us = [u for u in (self.__dict__.get("usage") or {}).values() if u.messages]
        return sum(u.cost for u in us) if us else None
