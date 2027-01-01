"""Motion and delight (motion.py draws it): the bell, animation, spinners, pulse, gradients, the comet, the screen
saver."""
from __future__ import annotations

import sys, time
from rich.style import Style
from rich.text import Text
from rich import box
from spyrig import keyset
from spyrig import motion as motion_fx
from spyrig.about import About, AboutLook, AboutView
from spyrig.common import BLINK, plugin_manifest, plugin_version
from spyrig.model import METER_CELLS
from spyrig.prefs import INTERVALS, UNCAPPED_INTERVALS, MOTION_SECONDS, FOCUS_CLICK_SECONDS, WHEEL_GRANTS_SECONDS
from spyrig.render import FRAME_CACHE_ON
from spyrig.keyboard import WHEELS

RUN_START = time.time()   # this run's start: the about screen's uptime
_RICH: list = []


def rich_version() -> str:
    """The installed rich's version, looked up once (the about screen draws every frame); "?" without metadata."""
    if not _RICH:
        try:
            from importlib.metadata import version
            _RICH.append(version("rich"))
        except Exception:   # (an install without its metadata)
            _RICH.append("?")
    return _RICH[0]


class MotionMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    def bell_rings(self) -> bool:
        """Whether a new question or permission prompt rings the bell (the header's 🔔 / 🔕)."""
        return bool(getattr(getattr(self, "a", None), "bell", False)) and self.attn_level() != "off"

    def waiting_count(self) -> int:
        """Blinking waits: the question (unless attention is off) and permission prompts (attention: all)."""
        level = self.attn_level()
        att = self.__dict__.get("attn")
        perms = len(att.perm) if att is not None and level == "all" else 0
        return (1 if self.asking() and level != "off" else 0) + perms

    def blinking(self) -> bool:
        """Whether the loop redraws every BLINK seconds: only while some wait is in its full-motion blink (and one
        frame past it, so the steady highlight is drawn at once)."""
        if self.motion() != "full":
            return False
        now, seen, acked = time.time(), self.__dict__.get("_wait_seen", {}), self.__dict__.get("_acked", set())
        return any(k not in acked and now - seen.get(k, now) < MOTION_SECONDS + 2 * BLINK for k in self.wait_keys())

    # ---------- motion and delight (spyrig.motion): frames drawn from the cached model, never a file read ----------
    def animator(self) -> "motion_fx.Animator":
        an = self.__dict__.get("_anim")
        if an is None:
            an = self._anim = motion_fx.Animator()
        # the Spinner style setting, read here so every spin() (boxes, tree, header, overlays) draws it
        an.spin_style = getattr(getattr(self, "a", None), "spinner_style", motion_fx.SPINNER_STYLE_DEFAULT)
        an.uncapped = self.uncapped()   # Resource limits: no frame-time safety net, the screensaver at the full rate
        return an

    def uncapped(self) -> bool:
        """Resource limits: uncapped."""
        return getattr(getattr(self, "a", None), "limits", "capped") == "uncapped"

    def intervals(self) -> list:
        """The refresh choices (the settings row, { / }): 0.25 and 0.5 s only with Resource limits: uncapped."""
        return UNCAPPED_INTERVALS if self.uncapped() else INTERVALS

    def truecolor(self) -> bool:
        """Whether gradients, fades and the pulse may use 24-bit colour: the terminal says so (main() reads COLORTERM
        once into a.truecolor; a Dashboard built without it, a test's, has none) and the theme has its own colours
        (mono and terminal use the terminal's palette: solid colours)."""
        a = getattr(self, "a", None)
        return bool(getattr(a, "truecolor", False)) and not getattr(a, "no_color", False) and self.th["bg"] != "default"

    def pal(self) -> "motion_fx.Palette | None":
        """The theme's motion palette when truecolor applies, else None (solid colours)."""
        return motion_fx.palette(self.theme, self.th) if self.truecolor() else None

    def live_screen(self) -> bool:
        """Whether this is main()'s live screen (a.animate): a --once frame, a text output, an overview probe and a test's
        Dashboard draw the static marks, so a snapshot never catches a spinner mid-turn."""
        return bool(getattr(getattr(self, "a", None), "animate", False))

    def anim_on(self, kind: str) -> bool:
        """An animation (motion_fx.ANIMATIONS) is drawn: the live screen, Motion full and its own settings row on."""
        return self.motion() == "full" and self.opt(kind) and self.live_screen()

    def fps_setting(self) -> int:
        v = getattr(getattr(self, "a", None), "fps", motion_fx.FPS_DEFAULT)
        return v if v in motion_fx.FPS_CHOICES else motion_fx.FPS_DEFAULT

    def frame_tick(self) -> float | None:
        """Seconds to the next animation frame, or None for no tick at all: only with Motion full, the terminal
        focused, the refresh not paused, and something animated drawn in the last frame."""
        an = self.__dict__.get("_anim")
        if an is None or not an.drawn or not self.anim_focused() or self.motion() != "full" or getattr(self, "paused", False):
            return None
        if an.drawn <= {"snooze", "title"}:   # nothing else moves: one frame per stage or step, not the frame rate
            return min((an.snooze_due() if "snooze" in an.drawn else 3600.0),
                       (an.title.due(an.now) if "title" in an.drawn else 3600.0))
        return 1.0 / an.fps(self.fps_setting(), saver=bool(an.drawn & {"saver", "about"}))

    # ---------- the title name (motion_fx.TitleName): "spyrig" comes and goes along the title bar's own line ----------
    def title_running(self) -> bool:
        """The title name's clock runs: the terminal has focus (or "Animate unfocused" is on) and nothing is paused."""
        return self.anim_focused() and not getattr(self, "paused", False)

    def title_due(self) -> float | None:
        """Seconds until the hidden title name appears (the loop wakes then); None while it shows (the tick has it) or
        while it cannot run (the row off, Motion not full, not the live screen, its clock held)."""
        if not self.anim_on("anim_title") or not self.title_running():
            return None
        an = self.animator()
        tn = an.title
        tn.every(motion_fx.TITLE_EVERY[self.title_every()], time.time())
        if tn.phase == "new":
            tn.advance(time.time())
        return None if tn.shown() else tn.due(time.time())

    def title_name_fill(self):
        """The frame's top border filler (GaugePanel.filler): the title bar's own line with the name on it while it
        shows, else None (the plain line). The name keeps TITLE_MARGIN cells from the text either side, and with no
        room for it this appearance is skipped (motion_fx.TitleName.cells)."""
        if not self.anim_on("anim_title"):
            return None
        an = self.animator()
        tn = an.title
        tn.every(motion_fx.TITLE_EVERY[self.title_every()], an.now)
        tn.advance(an.now, self.title_running())
        if not tn.shown():
            return None
        an.drawn.add("title")
        now, line, pal = an.now, getattr(box, self.th["box"]).top, self.pal()
        word = motion_fx.TITLE_NAME
        plain = Style.parse(self.th["title"])
        if pal is not None:   # the wordmark's gradient, letter by letter; the light a step toward white
            shades = [motion_fx.at(pal.wordmark, (i + 0.5) / len(word)) for i in range(len(word))]
            letters = [Style(color=motion_fx.hexs(c), bold=True) for c in shades]
            lit = [Style(color=motion_fx.hexs(motion_fx.mix(c, motion_fx.WHITE, 0.5)), bold=True) for c in shades]
        else:                 # solid colors: the letters and their case carry every effect (the light is uppercase)
            letters = lit = [plain + Style(bold=True)] * len(word)
        ghost = Style.parse(self.th["dim"])

        def fill(n: int):
            cells = tn.cells(n, now)
            if cells is None:
                return None
            t, k = Text(), 0
            for cell in cells:
                if cell is None:
                    t.append(line)
                    continue
                ch, kind = cell
                i = word.find(ch.lower())
                i = k % len(word) if i < 0 else i
                t.append(ch, style=ghost if kind == "ghost" else (lit if kind == "lit" else letters)[i])
                k += 1
            return t
        return fill

    def set_focus(self, focused: bool) -> None:
        """The terminal gained or lost focus (xterm focus reporting). With "Animate unfocused" off the animation tick
        pauses while it is away."""
        an = self.animator()
        if not focused:
            self.let_go()                          # the release may never reach us
        if focused and not an.focused:
            self._focus_at = time.monotonic()   # Mouse needs focus: the press that follows is the focusing click
        an.focused = focused

    def mouse_has_focus(self, ev: "Mouse") -> bool:
        """Mouse needs focus: a click acts only while the terminal has the focus, and not the press that gave it the
        focus (the terminal reports the focus just before that press). The wheel always acts, and a click within
        WHEEL_GRANTS_SECONDS of it acts too. A terminal without focus reporting always counts as focused."""
        if ev.kind in WHEELS:
            self._wheel_at = time.monotonic()
            return True
        if time.monotonic() - self.__dict__.get("_wheel_at", -1e9) < WHEEL_GRANTS_SECONDS:
            return True                   # just scrolled the dashboard: this click is meant for it
        if not self.animator().focused:
            return False
        return not (ev.kind == "press" and time.monotonic() - self.__dict__.get("_focus_at", -1e9) < FOCUS_CLICK_SECONDS)

    def anim_focused(self) -> bool:
        """Animations may run: the terminal has focus, or "Animate unfocused" is on (the default,
        in VS Code the dashboard is watched while typing in another panel, and a pause froze the comet)."""
        return self.animator().focused or bool(self.opt("anim_unfocused"))

    def spin_mark(self, n: Node) -> str:
        """The spinner's frame for a running box, the snooze's for an inactive one ("" when that is off, or for others)."""
        if n.state == "idle":
            return self.snooze_mark(n.id)
        if n.state not in motion_fx.LIVE_STATES or not self.anim_on("anim_spinner"):
            return ""
        an = self.animator()
        an.drawn.add("spinner")
        return an.spin(self.icon_set())

    def snooze_mark(self, nid: str) -> str:
        """The snooze's frame for an inactive box or session ("" when the Snooze row is off or nothing animates)."""
        if not self.anim_on("anim_snooze"):
            return ""
        an = self.animator()
        an.drawn.add("snooze")
        return an.snooze(nid, self.icon_set())

    def pulse_level(self, keys) -> float | None:
        """The breathing level (0..1) of a wait in full motion's first MOTION_SECONDS, when the pulse is on, the
        terminal focused and truecolor; None otherwise (highlight() then blinks or holds as before)."""
        if not self.anim_on("anim_pulse") or not self.truecolor() or not self.anim_focused():
            return None
        now = time.time()
        seen, acked = self.__dict__.get("_wait_seen", {}), self.__dict__.get("_acked", set())
        ages = [now - seen.get(k, now) for k in keys if k and k not in acked]
        ages = [x for x in ages if x < MOTION_SECONDS]
        if not ages:
            return None
        self.animator().drawn.add("pulse")
        return motion_fx.pulse_level(min(ages))

    def wait_style(self, keys, style: str) -> Style | str:
        """A wait's highlighted style: the pulse while it applies, else reverse video while highlight() says so."""
        memo = self.__dict__.get("_frame_memo")
        key = ("wait", tuple(keys), style) if memo is not None else None
        if key is not None and key in memo:
            return memo[key]
        lv = self.pulse_level(keys)
        if lv is not None:
            got = Style.parse(style) + motion_fx.pulse_style(self.pal(), lv)
        else:
            got = ("reverse " if self.highlight(keys) else "") + style
        if key is not None:
            memo[key] = got
        return got

    def solid_sweep(self, ok: bool) -> Style:
        """A finish sweep's colour without truecolor: the theme's green (named green for the terminal's palette) or
        its failure style."""
        if not ok:
            return Style.parse(self.th["fail"])
        p = motion_fx.palette(self.theme, self.th)
        return Style(color=motion_fx.hexs(p.ok), bold=True) if p.rich else Style.parse("bold green")

    def gradient_mode(self) -> str:
        v = getattr(getattr(self, "a", None), "gradient", motion_fx.GRADIENT_DEFAULT)
        return v if v in motion_fx.GRADIENT_MODES else motion_fx.GRADIENT_DEFAULT

    def gradient_of(self, border) -> tuple | None:
        """(stops, turn) of a border's gradient, or None for a solid border: Gradient borders off, no truecolor (the
        mono and terminal themes, 16- and 256-colour terminals), or a border that is a highlight (reverse video, a
        background of its own, a pulse). `turn` (0..1 of a lap) moves only when rotating (Animator.rotate)."""
        mode = self.gradient_mode()
        if mode == "off" or not self.truecolor():
            return None
        st = border if isinstance(border, Style) else Style.parse(border) if isinstance(border, str) and border else None
        if st is None or st.reverse or st.color is None or st.color.is_default \
                or (st.bgcolor is not None and motion_fx.rgb(self.th["bg"], "color") != st.bgcolor.get_truecolor()[:3]):
            return None
        t = st.color.get_truecolor()
        turn = self.animator().turn if mode == "rotating" else 0.0
        return motion_fx.border_stops(self.pal(), (t.red, t.green, t.blue)), turn

    def gradient_painter(self, grad):
        """The gradient as a painter (cached per theme, colour and box size: a static border is a lookup)."""
        if grad is None:
            return None
        pal = self.pal()
        stops, turn = grad
        def paint(w, h):
            P = motion_fx.perimeter(w, h)
            return motion_fx.gradient_cells(stops, P, pal.bg, pal.away, int(turn * P))
        paint.key = (stops, turn)
        return paint

    def under(self, grad, P: int):
        """index -> the gradient's colour there, or None without a gradient."""
        if grad is None:
            return None
        pal = self.pal()
        # lru_cache'd: switched off with the frame cache, as the tests compare cached frames with ones drawn afresh
        under_of = motion_fx.under_of if FRAME_CACHE_ON else motion_fx.under_of.__wrapped__
        return under_of(grad[0], P, pal.bg, pal.away, int(grad[1] * P))

    def comet_painter(self, key: str, border_style, grad, rate_of: str | None = None):
        """The comet round a border, its letters lit as it passes (`key`: its place on the border is kept per
        window; `rate_of`: the box whose output speeds it up)."""
        an, pal = self.animator(), self.pal()
        border = motion_fx.rgb(border_style) if pal and isinstance(border_style, str) else None
        if pal and isinstance(border_style, Style) and border_style.color is not None and not border_style.color.is_default:
            t = border_style.color.get_truecolor()
            border = (t.red, t.green, t.blue)
        bright = Style.parse("bold " + self.th["title"].replace("reverse ", ""))
        letter = bright if pal else motion_fx.letter_style(self.th, border_style)
        an.drawn.add("comet")
        speed = getattr(getattr(self, "a", None), "comet_speed", motion_fx.COMET_SPEED_DEFAULT)
        an.comet_laps = motion_fx.COMET_SPEEDS.get(speed, motion_fx.COMET_SPEEDS[motion_fx.COMET_SPEED_DEFAULT])
        def paint(w, h):
            P = motion_fx.perimeter(w, h)
            head = an.comet_head(key, P, rate_of)
            letters = motion_fx.comet_letters(P, head, pal, letter, border)
            paint.lit = (w, h, letters)   # (kept: a window's title line drawn over this top line lights them too)
            return (motion_fx.comet_cells(P, head, pal, border, bright, self.under(grad, P), cached=FRAME_CACHE_ON),
                    letters)
        self.__dict__.setdefault("_comets", {})[key] = paint   # (this frame's: comets_round)
        return paint

    def active_window(self) -> str:
        """The window the comet marks: the overlay on top while
        one is open (render()'s order), else a process window's focused part, the process tree sidebar with the keys, or the grid
        (its selected box)."""
        ov = self.overlay_name()
        if ov is not None:
            return "info:details" if ov == "info" and self.info.get("focus") == "details" else ov
        if self.__dict__.get("_deploys_on"):
            return "deploys"
        if self.__dict__.get("_procs") and (pw := self.front_proc()) is not None:
            return self.proc_focus(pw)   # a process window's part with the keys
        return "tree" if self.side_active() else "grid"

    def title_every(self) -> str:
        v = getattr(getattr(self, "a", None), "title_every", motion_fx.TITLE_EVERY_DEFAULT)
        return v if v in motion_fx.TITLE_EVERY else motion_fx.TITLE_EVERY_DEFAULT

    def comet_on(self) -> str:
        v = getattr(getattr(self, "a", None), "comet_on", motion_fx.COMET_ON_DEFAULT)
        return v if v in motion_fx.COMET_ON else motion_fx.COMET_ON_DEFAULT

    def producing(self, nid: str | None) -> bool:
        """Whether box `nid` is producing output now (the "Comet on: output" test)."""
        n = (self.__dict__.get("_ns") or {}).get(nid) if nid else None
        return n is not None and self.animator().producing(n.id, n.state)

    def comet_here(self) -> bool:
        return self.motion() == "full" and self.live_screen() and self.opt("anim_comet")

    def frame_painters(self, border_style, win: str = "", rate_of: str | None = None) -> list:
        """A window's border painters (an overlay, the tree panel, a process window's parts, the header and footer): its gradient,
        and the comet while it is the active window."""
        grad = self.gradient_of(border_style)
        out = [self.gradient_painter(grad)]
        if win and self.comet_here() and win == self.active_window():
            # Comet on output: only a process window's active part while its process produces output, and the tree panel while
            # the selected process does; overlays never (they produce nothing)
            src = rate_of or (getattr(self, "sel", None) if win == "tree" else None)
            if self.comet_on() == "focus" or self.producing(src):
                out.append(self.comet_painter("@" + win, border_style, grad, rate_of))
        return [f for f in out if f is not None]

    def border_painters(self, ns: dict[str, Node], n: Node, border_style: str, grad=None) -> list:
        """The finish sweep (else the comet, on the selected box while the grid is the active window) as GaugePanel
        painters. `grad`: the gradient under them (gradient_of), which the comet's tail and the sweep fade into."""
        if self.motion() != "full" or not self.live_screen():
            return []
        an, pal = self.animator(), self.pal()
        border = motion_fx.rgb(border_style) if pal else None
        cel = None
        if self.opt("anim_celebrate"):
            cel = an.celebration(n.id)
            if cel is None and n.id == "finished":   # an agent that finished folds into this box at once
                cel = next((c for c in (an.celebration(k) for k, m in ns.items() if m.state == "reported") if c), None)
        if cel is not None:
            t, ok = cel
            colour, solid = ((pal.ok if ok else pal.bad) if pal else None), self.solid_sweep(ok)
            an.drawn.add("celebrate")
            def sweep(w, h):
                P = motion_fx.perimeter(w, h)
                return (motion_fx.sweep_cells(P, t, colour, pal, border, solid, self.under(grad, P)),
                        motion_fx.sweep_letters(P, t, colour, pal, solid))
            self.__dict__.setdefault("_comets", {})[n.id] = sweep   # (round the lines it shares too: comets_round)
            return [sweep]
        # the comet is a focus indicator:
        # it runs round the selected box whatever its state; more output only makes it faster. An overlay, the sidebar
        # or a process window takes it (frame_painters).
        # Comet on output (the default now): round every box while it produces output instead.
        if not self.comet_here():
            return []
        if self.comet_on() == "output":
            return [self.comet_painter(n.id, border_style, grad)] if an.producing(n.id, n.state) else []
        if n.id == getattr(self, "sel", None) and self.active_window() == "grid":
            return [self.comet_painter(n.id, border_style, grad)]
        return []

    def style_bar(self, t: Text, n: Node, role: str, at: int = 1) -> None:
        """A progress bar (progress_text, from `at` in t): like the ctx gauge, each filled cell shades along one scale
        over the whole bar (truecolor), from the box's color to the theme's green at 100% (its failure color when tests
        failed), and the percentage takes the tip's color; while it advances, the shimmer's light crosses it."""
        if not n.prog or not n.prog[1]:
            return
        filled = round(max(0.0, min(1.0, n.prog[0] / n.prog[1])) * METER_CELLS)
        pal, an = self.pal(), self.animator()
        failed = bool(n.prog[2]) or getattr(n, "state", "") == "failed"
        styles = motion_fx.ramp(motion_fx.bar_stops(pal, role, failed), METER_CELLS)[:filled] if pal else ()
        for i, st in enumerate(styles):
            t.stylize(st, at + i, at + i + 1)
        if styles and (pct := t.plain.find("%", at + METER_CELLS)) > 0:
            t.stylize(styles[-1], at + METER_CELLS + 1, pct + 1)
        if not (self.anim_on("anim_shimmer") and getattr(n, "live", False) and an.advancing(n.id)):
            return
        an.drawn.add("shimmer")
        phase = (an.now % motion_fx.SHIMMER_PERIOD) / motion_fx.SHIMMER_PERIOD
        bright = Style.parse("bold " + self.th["title"].replace("reverse ", ""))
        for i, b in motion_fx.shimmer_boost(filled, phase).items():
            if pal:
                base = tuple(styles[i].color.triplet) if styles[i].color and styles[i].color.triplet else pal.fg
                t.stylize(Style(color=motion_fx.hexs(motion_fx.mix(base, motion_fx.WHITE, 0.75 * b)), bold=True), at + i, at + i + 1)
            elif b > 0.5:
                t.stylize(bright, at + i, at + i + 1)

    def observe_motion(self, ns: dict[str, Node], now: float) -> None:
        """At a data refresh: output rates, progress, finishes; the screensaver starts after the idle minutes with
        nothing running (Motion full) and ends on any activity."""
        an = self.animator()
        keys = set(self.wait_keys())
        waits = bool(keys)
        running = an.observe(ns, now, self.interval)
        if running or waits or an.idle_since is None:
            an.idle_since = now
        # something waiting on you ends the idle screensaver, running work too; Z's ends only on a wait that was not
        # there when Z was pressed (with
        # another session at its turn, as there nearly always is, Z was refused)
        new_wait = bool(keys - an.saver_waits) if an.saver_manual else waits
        if new_wait or (running and not an.saver_manual):
            an.saver = None
        mins = getattr(getattr(self, "a", None), "screensaver", 0) or 0
        if an.saver is None and mins and self.motion() == "full" and self.live_screen() and now - an.idle_since >= mins * 60:
            an.saver, an.saver_manual = motion_fx.Rain(chars=motion_fx.rain_chars(self.icon_set())), False

    def start_saver(self) -> bool:
        """Z: the screensaver now (Motion full, the live screen), even with something waiting on you (you asked for it);
        any key or click ends it, and so does anything new waiting on you (observe_motion)."""
        if self.motion() != "full":
            self.flash(keyset.shown("the screensaver needs Motion: full («o» settings)"))
        elif self.live_screen():
            an = self.animator()
            an.saver, an.saver_manual = motion_fx.Rain(chars=motion_fx.rain_chars(self.icon_set())), True
            an.saver_waits = set(self.wait_keys())
        return True

    # ---------- the about screen (about.About): A or Help > About spyrig; any key or click returns ----------
    def open_about(self) -> bool:
        self.animator().about = About(time.time())
        return True

    def about_text(self) -> tuple[list[str], list[str]]:
        """The boot log's lines and the info under the logo, from the last refresh and this run (no file but the
        plugin manifest, read once)."""
        rich_v = rich_version()
        v, py = plugin_version(), ".".join(map(str, sys.version_info[:3]))
        who = plugin_manifest().get("author")
        author = who.get("name", "") if isinstance(who, dict) else ""
        ns = getattr(self, "_ns", None) or {}
        procs = sum(1 for n in ns.values() if n.kind != "finished")
        agents = sum(1 for n in ns.values() if n.kind == "agent")
        live = len(getattr(self, "live", None) or ())
        up = int(time.time() - RUN_START)
        up_s = f"{up // 3600}h {up // 60 % 60:02d}m" if up >= 3600 else f"{up // 60}m {up % 60:02d}s"
        theme, icons = self.theme, self.icon_set()
        boot = [f"spyrig {v} starting", f"python {py} · rich {rich_v}", f"theme {theme} · icons {icons}",
                f"sessions: {live} live", f"watching: {procs} processes · {agents} agents", f"up {up_s}",
                "license MIT"]
        info = ["a live terminal dashboard for Claude Code sessions",
                f"v{v} · MIT License" + (f" · {author}" if author else ""), "github.com/mscottx88/spyrig", "",
                f"python {py} · rich {rich_v} · theme {theme} · icons {icons}",
                f"{live} live sessions · {procs} processes · {agents} agents · up {up_s}"]
        return boot, info

    def about_view(self) -> AboutView:
        """The about screen, over the whole frame: it moves (and the tick runs) only with Motion full."""
        an = self.animator()
        animate = self.motion() == "full"
        if animate:
            an.drawn.add("about")
        key = (self.theme, self.truecolor())
        if self.__dict__.get("_about_key") != key:
            self._about_key = key
            self._about_look = AboutLook(motion_fx.palette(self.theme, self.th) if key[1] else None, self.th)
        boot, info = self.about_text()
        return AboutView(an.about, self._about_look, boot, info, an.now, animate, self.icon_set() == "ascii")

    def saver_view(self) -> "motion_fx.RainView":
        an = self.animator()
        an.drawn.add("saver")
        key = (self.theme, self.truecolor())
        if self.__dict__.get("_rain_key") != key:
            self._rain_key = key
            self._rain_look = motion_fx.SaverLook(motion_fx.palette(self.theme, self.th) if key[1] else None, self.th)
        mins = getattr(self.a, "screensaver", 0)
        label = "screensaver · any key returns" if an.saver_manual else f"idle {mins:g} min · any key returns"
        return motion_fx.RainView(an.saver, self._rain_look, an.now, label)

    def frame_took(self, dur: float) -> None:
        """An animation frame took `dur` seconds: over budget, halve the frame rate, then reduce motion for the run."""
        if self.motion() != "full":   # only animation frames count (a blink under reduced or off never degrades)
            return
        an = self.animator()
        now = time.time()
        if an.record(dur, now) != "reduce":
            return
        a = self.a
        ro = getattr(a, "run_only", None)
        if ro is None:
            ro = a.run_only = {}
        ro.setdefault("motion", getattr(a, "motion", "full"))   # not saved: the next start tries full again
        a.motion = "reduced"
        an.note = (f"Motion reduced for this run: animation frames took {an.last_median * 1000:.0f} ms "
                   f"(budget {motion_fx.FRAME_BUDGET * 1000:.0f} ms)", now + motion_fx.NOTE_SECONDS)
