"""Gradient borders and the comet as a focus indicator (track G): every gradient cell stays readable, a static gradient
costs no tick, a rotating one turns only while the tick already runs, the comet lights the letters on a border without
filling them or breaking their clicks, and it runs round whichever window is active."""
import io, sys, time, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
from spyrig import motion as m
from rich import box
from rich.console import Console
from rich.segment import Segment
from rich.style import Style
from rich.text import Text
from test_motion import busy_dash, idle_dash, frame, old_wait
from test_mouse import opened, draw, press, close_marks, OVERLAYS
from test_icons import _frame_dash
import render_check                                                    # noqa: E402
from proc_help import shown, zpart

ROLES = ("main", "agent", "cmd", "wait", "done", "fail", "title", "warn", "dim", "fg")


def lines_of(renderable, width=40, height=6):
    con = Console(file=io.StringIO(), width=width, height=height, force_terminal=True, color_system="truecolor")
    return con.render_lines(renderable, con.options.update(width=width, height=height), pad=True)


def styles_of(lines):
    return [(s.text, s.style) for line in lines for s in line if not s.control]


def gradient_dash(mode="static", **kw):
    dash = idle_dash()
    dash.a.gradient = mode
    for k, v in kw.items():
        setattr(dash.a, k, v)
    return dash


class Contrast(unittest.TestCase):
    def test_every_cell_of_every_rich_themes_gradient_reaches_3_to_1(self):
        for name, th in d.THEMES.items():
            p = m.Palette(th)
            if not p.rich:
                continue
            for role in ROLES:
                base = m.rgb(th[role].replace("reverse ", ""))
                if base is None:
                    continue
                with self.subTest(theme=name, role=role):
                    stops = m.border_stops(p, base)
                    self.assertEqual(stops[0][1], stops[-1][1])                  # a closed loop: no seam when it turns
                    for P in (20, 97, 360):
                        for c in m.gradient_colours(stops, P, p.bg, p.away):
                            self.assertGreaterEqual(m.contrast(c, p.bg), m.NON_TEXT_CONTRAST, (P, c))
                        self.assertGreater(len(set(m.gradient_colours(stops, P, p.bg, p.away))), 1)   # it shades

    def test_the_accent_differs_from_the_border_even_for_the_selected_box(self):
        for name, th in d.THEMES.items():
            p = m.Palette(th)
            if not p.rich:
                continue
            with self.subTest(theme=name):
                self.assertNotEqual(p.accent_for(p.title), p.title)


class Fallback(unittest.TestCase):
    def test_solid_without_truecolor_for_mono_and_terminal_off_and_highlighted_borders(self):
        dash = gradient_dash()
        self.assertIsNotNone(dash.gradient_of(dash.frame(dash.th["main"])))
        for theme in ("mono", "terminal"):
            dash.set_theme(theme)
            self.assertIsNone(dash.gradient_of(dash.frame(dash.th["main"])), theme)
        dash.set_theme("phosphor")
        dash.a.truecolor = False
        self.assertIsNone(dash.gradient_of(dash.frame(dash.th["main"])))      # a 16- or 256-colour terminal
        dash.a.truecolor = True
        dash.a.gradient = "off"
        self.assertIsNone(dash.gradient_of(dash.frame(dash.th["main"])))
        dash.a.gradient = "static"
        self.assertIsNone(dash.gradient_of("reverse " + dash.th["warn"]))      # a wait's highlight stays as it is
        self.assertIsNone(dash.gradient_of(Style.parse(dash.th["warn"]) + m.pulse_style(dash.pal(), 0.5)))
        dash.set_theme("contrast")
        self.assertIsNone(dash.gradient_of(dash.frame(dash.th["fail"])))       # white on red: its own background

    def test_mono_and_terminal_frames_draw_no_truecolor(self):
        for theme in ("mono", "terminal"):
            dash = gradient_dash()
            ns = dash._ns
            dash.set_theme(theme)
            dash._ns = ns
            out = frame(dash, color="truecolor").export_text(styles=True)
            self.assertNotIn("38;2;", out, theme)


class StaticCostsNoTick(unittest.TestCase):
    def test_a_static_gradient_adds_no_tick_with_motion_off_or_on_and_nothing_moving(self):
        for motion in ("off", "reduced", "full"):
            with self.subTest(motion=motion):
                # (the title name off: its random due time wakes the loop too, and that is no gradient's tick)
                dash = gradient_dash(motion=motion, anim_comet=False, anim_title=False)
                con = frame(dash, color="truecolor")
                self.assertIn("38;2;", con.export_text(styles=True))
                self.assertEqual(dash.animator().drawn, set())
                self.assertIsNone(dash.frame_tick())
                now = time.time()
                for last in (now, now - 1, now - 4.9):
                    self.assertEqual(d.next_wait(dash, last, now), old_wait(dash, last, now))

    def test_a_static_gradient_is_the_same_every_frame_and_its_rows_are_looked_up(self):
        dash = gradient_dash(anim_comet=False)
        m._PAINTED.clear()   # a rich Style keeps the color system it was first drawn in: not another test's rows
        # one instant for all three frames: the header clock and time.time (a wait's blink phase, an age crossing a
        # threshold); patching datetime alone failed about half the full-file runs on a highlighted (solid) border
        with render_check.frozen(time.time()):
            a = frame(dash, color="truecolor").export_text(styles=True)
            m._PAINTED.clear()
            dash.__dict__.pop("_frame_caches", None)   # else the whole panel is reused (d.FrameCache) and nothing paints
            b = frame(dash, color="truecolor").export_text(styles=True)
            filled = len(m._PAINTED)
            self.assertGreater(filled, 0)
            c = frame(dash, color="truecolor").export_text(styles=True)
        self.assertEqual(len(m._PAINTED), filled)                              # the second frame only looked rows up
        self.assertEqual(a, b)
        self.assertEqual(b, c)

    def test_the_cached_rows_match_painting_them_afresh(self):
        dash = gradient_dash(anim_comet=False)
        m._PAINTED.clear()
        frame(dash, color="truecolor")
        cached = frame(dash, color="truecolor").export_text(styles=True)
        with unittest.mock.patch.object(m, "PAINTED_MAX", 0):
            m._PAINTED.clear()
            fresh = frame(dash, color="truecolor").export_text(styles=True)
        self.assertEqual(cached, fresh)


class Rotating(unittest.TestCase):
    def turns(self, dash, frames=3, step=0.1):
        out, t = [], 5000.0
        for _ in range(frames):
            t += step
            with unittest.mock.patch.object(d.time, "time", return_value=t):
                frame(dash, color="truecolor")
            out.append(dash.animator().turn)
        return out

    def test_it_turns_while_the_tick_runs(self):
        dash = gradient_dash("rotating")                                       # the focus comet keeps the tick going
        dash.a.comet_on = "focus"
        frame(dash, color="truecolor")
        t = self.turns(dash)
        self.assertLess(t[0], t[1])
        self.assertLess(t[1], t[2])
        self.assertAlmostEqual(t[2] - t[1], 0.1 / m.GRADIENT_LAP, places=6)

    def test_it_never_keeps_the_tick_alive_and_holds_while_there_is_none(self):
        cases = {"nothing else moves": dict(anim_comet=False), "motion reduced": dict(motion="reduced"),
                 "motion off": dict(motion="off"), "unfocused": dict(anim_unfocused=False)}
        for why, kw in cases.items():
            with self.subTest(why):
                dash = gradient_dash("rotating", **kw)
                if why == "unfocused":
                    dash.set_focus(False)
                frame(dash, color="truecolor")
                self.assertEqual(len(set(self.turns(dash))), 1)
                self.assertIsNone(dash.frame_tick())
                self.assertNotIn("gradient", dash.animator().drawn)

    def test_static_never_turns(self):
        dash = gradient_dash("static")
        frame(dash, color="truecolor")
        self.assertEqual(set(self.turns(dash)), {0.0})


class Letters(unittest.TestCase):
    def panel(self, painter, title_style="bold #99ffbb"):
        title = Text(" main ", style=title_style)
        title.stylize(Style(meta={"hit": ("box", "main")}))
        return d.GaugePanel(Text("body"), title=title, title_align="left", subtitle=Text(" ✕ ok ", style="#33ff66"),
                            subtitle_align="right", border_style="#33ff66 on #071207", box=box.SQUARE, painters=[painter])

    def test_a_painter_over_title_and_badge_cells_lights_each_character_without_changing_it(self):
        p = m.palette("phosphor", d.THEMES["phosphor"])
        everywhere = lambda w, h: ({}, {i: (p.comet, 1.0, True) for i in range(m.perimeter(w, h))})
        plain = lines_of(self.panel(lambda w, h: {}))
        lit = lines_of(self.panel(everywhere))
        self.assertEqual(["".join(s.text for s in l) for l in plain], ["".join(s.text for s in l) for l in lit])
        for line in lit:
            self.assertEqual(Segment.get_line_length(line), 40)
        got = {ch: st for text, st in styles_of(lit) for ch in text}
        for ch in "main✕ok":
            st = got[ch]
            self.assertEqual(st.color.get_truecolor()[:3], p.comet, ch)       # lit: the comet's colour, bold
            self.assertTrue(st.bold, ch)
            self.assertFalse(st.reverse, ch)                                    # never a filled cell
            self.assertEqual(st.bgcolor.get_truecolor()[:3], p.bg, ch)          # the theme's background, as before
        self.assertEqual(got["m"].meta.get("hit"), ("box", "main"))           # its click target is kept
        self.assertEqual(got["─"].color.get_truecolor()[:3], (0x33, 0xff, 0x66))   # the line itself: not a letter

    def test_the_tail_fades_from_the_comet_into_the_letters_own_colour(self):
        p = m.palette("phosphor", d.THEMES["phosphor"])
        half = lambda w, h: ({}, {i: (p.comet, 0.5, False) for i in range(m.perimeter(w, h))})
        got = {ch: st for text, st in styles_of(lines_of(self.panel(half))) for ch in text}
        own = m.rgb("#99ffbb")
        self.assertEqual(got["m"].color.get_truecolor()[:3], m.mix(own, p.comet, 0.5))

    def test_reverse_text_is_left_alone_the_light_passes_behind_it(self):
        p = m.palette("phosphor", d.THEMES["phosphor"])
        everywhere = lambda w, h: ({}, {i: (p.comet, 1.0, True) for i in range(m.perimeter(w, h))})
        plain = styles_of(lines_of(self.panel(lambda w, h: {}, "reverse bold #99ffbb on #071207")))
        lit = styles_of(lines_of(self.panel(everywhere, "reverse bold #99ffbb on #071207")))
        self.assertEqual([s for s in plain if "main" in s[0]], [s for s in lit if "main" in s[0]])

    def test_the_comet_lights_letters_on_the_selected_box_in_every_rich_theme_and_without_truecolor(self):
        for theme, tc in (("phosphor", True), ("paper", True), ("terminal", True), ("phosphor", False)):
            with self.subTest(theme=theme, truecolor=tc):
                dash = busy_dash(theme=theme, truecolor=tc)
                dash.a.anim_spinner = dash.a.anim_shimmer = False
                ns, n = dash._ns, dash._ns["b2"]
                dash.sel = "b2"
                pnt = dash.border_painters(ns, n, dash.th["cmd"])
                self.assertEqual(len(pnt), 1)
                glyphs, letters = pnt[0](60, 8)
                self.assertTrue(letters)
                self.assertEqual(set(letters) - set(glyphs), set())            # the letters under the comet's own cells
                for v in letters.values():
                    st = v if isinstance(v, Style) else None
                    if st is not None:                                         # no truecolor: bold in the title colour
                        self.assertTrue(st.bold)
                        self.assertIsNone(st.bgcolor)
                        self.assertFalse(st.reverse)

    def test_without_truecolor_the_comet_visibly_changes_the_text_it_passes_in_terminal_and_mono(self):
        # bold in the title colour alone changed nothing: both themes' titles are already bold, colourless
        for theme in ("terminal", "mono"):
            with self.subTest(theme=theme):
                dash = busy_dash(theme=theme)
                dash.a.anim_spinner = dash.a.anim_shimmer = False
                dash.sel = "b2"
                _, letters = dash.border_painters(dash._ns, dash._ns["b2"], dash.th["cmd"])[0](60, 8)
                title = Style.parse(dash.th["title"])
                for st in letters.values():
                    self.assertIsInstance(st, Style)
                    self.assertNotEqual(title + st, title)                     # the lit letter differs from the plain one
                    self.assertFalse(st.reverse)                               # still never a fill
                    self.assertIsNone(st.bgcolor)
                    if theme == "terminal":                                    # a theme colour, not the title's or border's
                        self.assertIsNotNone(st.color)
                        self.assertNotIn(m._hue(st), {m._hue(dash.th["title"]), m._hue(dash.th["cmd"])})
                    else:
                        self.assertTrue(st.underline)                          # mono has no colours: underlined

    def test_the_letter_colour_skips_the_border_hue_even_in_its_bright_variant(self):
        th = d.THEMES["terminal"]
        self.assertEqual(m._hue("bold bright_yellow"), m._hue("yellow"))
        self.assertNotEqual(m._hue(m.letter_style(th, th["warn"])), "yellow")   # a warn-coloured border: not yellow

    def test_the_ascii_box_comet_is_a_trail_of_ascii_glyphs_and_leaves_a_titles_hyphen(self):
        title = Text(" spyrig ", style="bold")
        heavy_all = lambda w, h: ({i: (Style(bold=True), True) for i in range(m.perimeter(w, h))}, {})
        panel = d.GaugePanel(Text("body"), title=title, title_align="left", border_style="none", box=box.ASCII,
                             painters=[heavy_all])
        rows = ["".join(s.text for s in l) for l in lines_of(panel)]
        self.assertIn("spyrig", rows[0])                                      # the title's own - is not a line
        self.assertTrue(rows[0].startswith("#="), rows[0])                      # + -> #, - -> =
        self.assertTrue(rows[1].startswith("#") and rows[1].endswith("#"), rows[1])   # | -> #
        for r in rows:
            self.assertEqual(len(r), 40)

    def test_on_a_real_box_the_comet_head_draws_its_trail_on_the_line_after_the_title(self):
        # the filler after a box's title comes as one segment ending in a space ("──── "): it is still the line
        for theme, tc, trail in (("phosphor", True, "━━━"), ("terminal", False, "━━━"), ("mono", False, "===")):
            with self.subTest(theme=theme):
                dash = busy_dash(theme=theme, truecolor=tc)
                dash.a.anim_spinner = dash.a.anim_shimmer = False
                dash.sel = "b2"
                with unittest.mock.patch.object(m.Animator, "comet_head", lambda self, nid, P=96, rate_of=None: 40.0):
                    rows = frame(dash, 160, 45, color="standard").export_text(styles=False).splitlines()
                self.assertTrue(any(trail in r for r in rows), theme)

    def test_a_click_on_the_close_mark_still_closes_while_the_comet_lights_it(self):
        lit_all = lambda P, head, pal, bright, border=None: {i: (pal.comet, 1.0, True) if pal else bright for i in range(P)}
        for name in OVERLAYS:
            with self.subTest(overlay=name), unittest.mock.patch.object(m, "comet_letters", lit_all):
                dash = opened(name, "symbols")
                dash.a.motion, dash.a.truecolor, dash.a.comet_on = "full", True, "focus"
                lines = draw(dash, 130, 45)
                marks = close_marks(lines, "symbols")
                self.assertEqual(len(marks), 1)
                x, y = marks[0]
                mark = next(s.style for s in lines[y] if d.icon("close", "symbols") in s.text)
                self.assertTrue(mark.bold)                                     # lit by the comet...
                self.assertEqual(mark.color.get_truecolor()[:3], dash.pal().comet)
                press(dash, lines, x, y)                                       # ...and its click still closes
                self.assertIsNone(dash.overlay_name())


class ActiveWindow(unittest.TestCase):
    def comets(self, dash, width=160, height=45):
        """The windows that drew a comet this frame (their comet keys)."""
        dash.animator().comets.clear()
        frame(dash, width, height, color="truecolor")
        return set(dash.animator().comets)

    def test_the_selected_box_carries_it_in_the_grid(self):
        dash = busy_dash()
        dash.sel = "b2"
        self.assertEqual(self.comets(dash), {"b2"})

    def test_an_open_overlay_takes_it_and_the_box_under_it_stops(self):
        for name in OVERLAYS:
            with self.subTest(overlay=name):
                dash = opened(name, "symbols")
                dash.a.motion, dash.a.truecolor, dash.a.comet_on = "full", True, "focus"
                self.assertEqual(dash.active_window(), name)
                self.assertEqual(self.comets(dash), {"@" + name})
                dash.close_overlay(name)
                self.assertEqual(self.comets(dash), {dash.sel})

    def test_the_sidebar_carries_it_while_it_has_the_keys_else_the_selected_box(self):
        dash = busy_dash()
        dash.sidebar, dash.side_focus, dash.sel = True, True, "b2"
        self.assertEqual(self.comets(dash), {"@tree"})
        dash.side_focus = False
        self.assertEqual(self.comets(dash), {"b2"})

    def test_zoom_gives_it_to_the_focused_pane(self):
        dash = busy_dash()
        dash.key("enter")
        self.assertEqual(shown(dash), "zoom")
        self.assertEqual(self.comets(dash), {"@"+zpart(dash)})
        dash.key("next")
        self.assertEqual(self.comets(dash), {"@"+zpart(dash, "detail")})

    def test_comet_trace_off_takes_it_off_every_window(self):
        dash = opened("settings", "symbols")
        dash.a.motion, dash.a.truecolor, dash.a.anim_comet = "full", True, False
        self.assertEqual(self.comets(dash), set())


if __name__ == "__main__":
    unittest.main()
