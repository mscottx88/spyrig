"""Motion and delight (track E): spinners, gradients, pulse, comet, celebrations, shimmer, wordmark, screensaver, and the
cheapness rules: Motion off costs nothing, the tick runs only while something moves, frames never read files, frames
stay within budget (and degrade when they do not), the terminal's focus pauses it, gradients fall back to solid."""
import argparse, builtins, io, json, os, statistics, sys, tempfile, time, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
from spyrig import motion as m
from rich.cells import cell_len
from rich.console import Console
from rich.segment import Segment
from rich.style import Style
from rich.text import Text
from test_attention import SessionCase, ev, PERM
from test_icons import _frame_dash

SPIN_GLYPHS = sorted({ch for frames in m.SPINNERS.values() for ch in frames})


def busy_dash(icons="emoji", motion="full", truecolor=True, theme="phosphor", comet_on="focus"):
    """The benchmark's busy fixture: 8 boxes (main, 3 commands, 3 agents, finished agents), 2 progress bars, 1 attention
    item (the session's question), on the live screen (a.animate) with output flowing in two boxes."""
    dash = _frame_dash(icons)
    ns = dash._ns
    dash.set_theme(theme)                                                # (it drops the cached boxes: put them back)
    dash._ns = ns
    del ns["a4"]
    ns["a2"].perm = ""                                                   # one attention item: the question
    ns["b1"].state, ns["b1"].prog = "running", (3, 10, 1)
    ns["b2"].prog = (40, 100, 0)
    dash.a.animate, dash.a.truecolor, dash.a.motion = True, truecolor, motion
    dash.a.comet_on = comet_on                                           # these tests pin the focus comet; Output: CometOnOutput
    an = dash.animator()
    now = time.time()
    an.observe(ns, now - 5, 5.0)
    ns["b2"].lines.append(Text("✓ 2 b")); ns["a1"].lines.append(Text("step"))
    ns["b2"].prog = (45, 100, 0)
    an.observe(ns, now, 5.0)
    dash._wait_seen = {k: now for k in dash.wait_keys()}
    return dash


def idle_dash(motion="full"):
    """Nothing running, nothing waiting: every box finished."""
    dash = _frame_dash("emoji")
    dash.state = "input"
    keep = {"main", "b3", "r1", "r2"}
    dash._ns = {k: n for k, n in dash._ns.items() if k in keep}
    dash._ns["main"].state = "input"
    dash._ns["main"].lines = [Text("done")]
    dash.sel = "main"
    dash.a.animate, dash.a.truecolor, dash.a.motion = True, True, motion
    dash.animator().observe(dash._ns, time.time(), 5.0)
    return dash


def frame(dash, width=160, height=45, color=None):
    con = Console(file=io.StringIO(), width=width, height=height, force_terminal=True, color_system=color, record=True)
    con.print(dash.render(width, height, fresh=False), height=height)
    return con


def old_wait(dash, last, now):
    """The loop's wait before track E (the refresh interval, a blink, a note going)."""
    wait = max(0.05, dash.interval - (now - last)) if not dash.paused else 3600
    if dash.blinking():
        wait = min(wait, d.BLINK)
    if (gone := dash.flash_left()) is not None:
        wait = min(wait, gone)
    return wait


class Snooze(unittest.TestCase):
    def test_the_mark_cycles_through_every_face_again_and_again_and_starts_over_after_work(self):
        self.assertFalse(set("🙂😐") & set(m.SNOOZES["emoji"]))      # no open-eyes face
        for icons, want in (("emoji", "😑😪🥱😌😴💤"), ("symbols", "◉◒○–z"), ("ascii", "Oo0-z")):
            an, got = m.Animator(), []
            for k in range(3 * len(want) + 2):
                an.begin(100.0 + k * m.SNOOZE_STEP + (0.01 if k else 0))   # its clock starts at the first call
                got.append(an.snooze("a1", icons))
            self.assertEqual("".join(got), want * 3 + want[:2])       # round and round, never stuck on the last two
            self.assertEqual(len(set(want)), len(want))
            self.assertEqual({d.cell_len(c) for c in want}, {d.cell_len(d.icon("idle", icons))})
            n = d.Node("a1", "agent", "t", "main", "running", 1)
            an.observe({"a1": n}, 120.0, 1.0)                              # it works again
            self.assertEqual(an.snoozed, {})
            an.begin(200.0)
            self.assertEqual(an.snooze("a1", icons), want[0])

    def test_an_inactive_box_snoozes_one_frame_a_stage_and_not_when_off_or_reduced(self):
        for icons in d.ICON_SETS:
            dash = idle_dash(); dash.a.icons = icons
            n = d.Node("a9", "agent", "Quiet agent", "main", "idle", 300, [Text("x")])
            dash.animator().begin(1000.0)
            self.assertEqual(dash.spin_mark(n), m.SNOOZES[icons][0])
            self.assertTrue(n.sub(icons, dash.spin_mark(n)).startswith(m.SNOOZES[icons][0] + " inactive"))
            self.assertEqual(dash.animator().drawn, {"snooze"})
            self.assertAlmostEqual(dash.frame_tick(), m.SNOOZE_STEP)       # not the frame rate
            dash.animator().begin(1000.0 + 1.0)
            dash.spin_mark(n)
            self.assertAlmostEqual(dash.frame_tick(), m.SNOOZE_STEP - 1.0)
            dash.animator().begin(1002.0)
            dash.a.anim_snooze = False
            self.assertEqual(dash.spin_mark(n), "")
            self.assertTrue(n.sub(icons, "").startswith(d.icon("idle", icons) + " inactive"))
            dash.a.anim_snooze, dash.a.motion = True, "reduced"
            self.assertEqual(dash.spin_mark(n), "")
            self.assertEqual(dash.animator().drawn, set())


class Glyphs(unittest.TestCase):
    def test_every_icon_set_has_spinner_frames_one_cell_wide_in_rich_and_vs_code(self):
        self.assertEqual(set(m.SPINNERS), set(d.ICON_SETS))
        self.assertEqual(m.SPINNERS["ascii"], "|/-\\")
        for icons, frames in m.SPINNERS.items():
            self.assertGreaterEqual(len(frames), 4, icons)
        for ch in SPIN_GLYPHS:
            with self.subTest(glyph=ch, cp=hex(ord(ch))):
                if ch.isascii():
                    continue
                self.assertEqual(d.XTERM_WIDTH.get(ch), 1)
                self.assertEqual(cell_len(ch), 1)

    def test_no_vs16_in_the_motion_module_and_the_rain_is_plain_ascii(self):
        self.assertNotIn("️", (HERE / "spyrig" / "motion.py").read_text(encoding="utf-8"))
        self.assertTrue(m.RAIN_CHARS.isascii())


class MotionOffCostsNothing(unittest.TestCase):
    def test_motion_off_draws_nothing_animated_and_waits_exactly_as_before(self):
        for motion in ("off", "reduced"):
            with self.subTest(motion=motion):
                dash = busy_dash(motion=motion)
                text = frame(dash).export_text()
                self.assertEqual(dash.animator().drawn, set())
                self.assertIsNone(dash.frame_tick())                    # no animation tick at all
                now = time.time()
                for last in (now, now - 2, now - 4.99):
                    self.assertEqual(d.next_wait(dash, last, now), old_wait(dash, last, now))
                self.assertNotIn(m.SPINNERS["emoji"][0], text)
                self.assertIn("🏃", text)                                # the static running mark

    def test_a_snapshot_never_animates(self):
        dash = busy_dash()
        dash.a.animate = False                                          # --once, --plain, a session peek
        frame(dash)
        self.assertEqual(dash.animator().drawn, set())
        self.assertIsNone(dash.frame_tick())


class Tick(unittest.TestCase):
    def test_full_motion_ticks_at_the_frame_rate_only_while_something_moves(self):
        dash = busy_dash()
        frame(dash)
        self.assertTrue({"spinner", "comet", "shimmer", "pulse"} <= dash.animator().drawn)
        self.assertAlmostEqual(dash.frame_tick(), 1 / 20)
        for fps in (10, 30):
            dash.a.fps = fps
            self.assertAlmostEqual(dash.frame_tick(), 1 / fps)
        self.assertLessEqual(d.next_wait(dash, time.time(), time.time()), 1 / 10 + 1e-9)
        idle = idle_dash()
        frame(idle)
        self.assertEqual(idle.animator().drawn, set())                   # Comet on output (default): nothing produces
        idle.a.comet_on = "focus"
        frame(idle)
        self.assertEqual(idle.animator().drawn, {"comet"})               # the focus comet: on the selected box always
        idle.a.anim_comet = False
        idle.a.anim_title = False                                        # (its random due time wakes the loop too)
        frame(idle)
        self.assertEqual(idle.animator().drawn, set())
        self.assertIsNone(idle.frame_tick())                             # nothing moves: no tick, not polling
        now = time.time()
        self.assertEqual(d.next_wait(idle, now - 1, now), old_wait(idle, now - 1, now))

    def test_by_default_losing_focus_keeps_animating(self):
        """defaults on; typing in the Claude panel must not freeze the comet."""
        dash = busy_dash()
        self.assertTrue(d.PREF_DEFAULTS["anim_unfocused"])
        frame(dash)
        self.assertTrue(dash.key("focus_out"))
        frame(dash)
        self.assertAlmostEqual(dash.frame_tick(), 1 / 20)

    def test_losing_focus_stops_the_tick_and_regaining_it_resumes(self):
        self.assertEqual(d.KeyDecoder().feed(b"\x1b[O\x1b[Ix"), ["focus_out", "focus_in", "x"])
        dash = busy_dash()
        dash.a.anim_unfocused = False                                    # the setting off: pause while unfocused
        frame(dash)
        self.assertTrue(dash.key("focus_out"))
        self.assertIsNone(dash.frame_tick())
        frame(dash)
        self.assertNotIn("pulse", dash.animator().drawn)                 # the wait blinks instead (no tick needed)
        self.assertTrue(dash.key("focus_in"))
        frame(dash)
        self.assertAlmostEqual(dash.frame_tick(), 1 / 20)

    def test_paused_stops_the_tick(self):
        dash = busy_dash()
        frame(dash)
        dash.paused = True
        self.assertIsNone(dash.frame_tick())

    def test_the_screen_turns_focus_reporting_on_and_off(self):
        out = io.StringIO()
        con = Console(file=out, width=20, height=3, force_terminal=True)
        with d.Screen(con):
            pass
        self.assertIn("\x1b[?1004h", out.getvalue())
        self.assertTrue(out.getvalue().rstrip().find("\x1b[?1004l") > out.getvalue().find("\x1b[?1004h"))


class FramesNeverReadFiles(unittest.TestCase):
    def test_animation_frames_render_from_the_cached_model(self):
        dash = busy_dash()
        frame(dash)                                                     # the data refresh's caches are warm
        calls = []
        real_open, real_stat = builtins.open, os.stat

        def spy(name, real):
            def f(*a, **k):
                calls.append((name, a[:1]))
                return real(*a, **k)
            return f
        with unittest.mock.patch.object(builtins, "open", spy("open", real_open)), \
             unittest.mock.patch.object(os, "stat", spy("stat", real_stat)), \
             unittest.mock.patch.object(os, "scandir", spy("scandir", os.scandir)), \
             unittest.mock.patch.object(os, "listdir", spy("listdir", os.listdir)), \
             unittest.mock.patch.object(Path, "read_text", spy("read_text", Path.read_text)), \
             unittest.mock.patch.object(Path, "read_bytes", spy("read_bytes", Path.read_bytes)), \
             unittest.mock.patch.object(Path, "stat", spy("Path.stat", Path.stat)):
            for _ in range(30):
                frame(dash)
        self.assertEqual(calls, [])


class Budget(unittest.TestCase):
    def test_slow_frames_halve_the_rate_then_reduce_motion_for_the_run_and_say_so_once(self):
        dash = busy_dash()
        dash.a.run_only = {}
        frame(dash)
        t0 = time.time()
        clock = [t0]
        with unittest.mock.patch.object(d.time, "time", side_effect=lambda: clock[0]):
            for i in range(50):                                        # 2.5 s of 60 ms frames
                clock[0] = t0 + i * 0.05
                dash.frame_took(0.060)
            self.assertEqual(dash.animator().stage, 1)
            self.assertEqual(dash.motion(), "full")
            frame(dash)
            self.assertAlmostEqual(dash.frame_tick(), 1 / 10)            # halved
            for i in range(50, 100):
                clock[0] = t0 + i * 0.05
                dash.frame_took(0.060)
            self.assertEqual(dash.motion(), "reduced")
            self.assertEqual(dash.a.run_only["motion"], "full")          # not saved: the next start tries full again
            con = frame(dash)
            self.assertIn("Motion reduced for this run", con.export_text())
            dash.settings = {"i": [k for k, *_ in d.SETTINGS].index("motion")}
            panel = Console(file=io.StringIO(), width=100, height=40, record=True)
            panel.print(dash.settings_panel())
            self.assertIn("reduced for this run: frames too slow", panel.export_text())
            dash.settings = None
            self.assertIsNone(dash.frame_tick())
            clock[0] += m.NOTE_SECONDS + 1
            self.assertNotIn("Motion reduced", frame(dash).export_text())   # said once, then gone

    def test_only_full_motion_frames_count(self):
        dash = busy_dash(motion="off")
        dash.a.run_only = {}
        for i in range(100):
            with unittest.mock.patch.object(d.time, "time", return_value=1000 + i * 0.05):
                dash.frame_took(0.5)
        self.assertEqual((dash.motion(), dash.animator().stage), ("off", 0))

    def test_fast_frames_change_nothing(self):
        an = m.Animator()
        for i in range(200):
            self.assertIsNone(an.record(0.004, i * 0.05))
        self.assertEqual(an.stage, 0)


class Benchmark(unittest.TestCase):
    """200 animation frames of the busy fixture, rendered and diffed onto a screen, as the live loop draws them."""

    def test_mean_frame_time_stays_under_budget(self):
        dash = busy_dash()
        out = io.StringIO()
        con = Console(file=out, width=160, height=45, force_terminal=True, color_system="truecolor")
        screen = d.Screen(con)
        times = []
        for _ in range(200):                                            # back to back: well inside the 5 s pulse
            s = time.perf_counter()
            screen.update(dash.render(160, 45, fresh=False), 160, 45)
            times.append(time.perf_counter() - s)
        mean, p95 = statistics.mean(times), sorted(times)[int(len(times) * 0.95)]
        if os.environ.get("SPYRIG_BENCH"):
            print(f"\nframe mean {mean * 1000:.2f} ms, p95 {p95 * 1000:.2f} ms, bytes/frame {len(out.getvalue()) / 200:.0f}",
                  file=sys.stderr)
        self.assertTrue({"spinner", "comet", "shimmer", "pulse"} <= dash.animator().drawn)
        self.assertLess(mean, m.FRAME_BUDGET)                           # the budget is a safety net; frames run far under it


class Fallback(unittest.TestCase):
    def test_truecolor_needs_the_terminal_and_a_theme_with_its_own_colours(self):
        self.assertTrue(m.truecolor_env({"COLORTERM": "truecolor"}))
        self.assertTrue(m.truecolor_env({"COLORTERM": "24bit"}))
        self.assertFalse(m.truecolor_env({}))
        self.assertFalse(m.truecolor_env({"COLORTERM": "yes"}))
        for theme, want in (("phosphor", True), ("terminal", False), ("mono", False)):
            dash = busy_dash(theme=theme)
            self.assertEqual(dash.truecolor(), want, theme)
        self.assertFalse(busy_dash(truecolor=False).truecolor())

    def test_without_truecolor_gauges_and_waits_use_solid_colours(self):
        for theme, tc in (("terminal", True), ("phosphor", False)):
            with self.subTest(theme=theme, truecolor=tc):
                dash = busy_dash(theme=theme, truecolor=tc)
                n = dash._ns["main"]
                n.usage.last = int(dash.ctx(n).compact_at * 0.8)
                bar = dash.ctx_text(n, 10)
                self.assertEqual(len({str(sp.style) for sp in bar.spans if sp.start >= 4}), 1)   # one solid style
                self.assertIsNone(dash.pulse_level(dash.wait_keys()))
                self.assertIsNone(dash.pal())
                frame(dash, color="256")                                 # and it still draws

    def test_the_comet_without_truecolor_is_a_solid_segment(self):
        bright = Style(bold=True)
        cells = m.comet_cells(100, 10, None, None, bright)
        self.assertEqual(set(cells), {10, 9, 8})
        self.assertEqual(set(cells.values()), {(bright, True)})          # drawn heavy: visible without colour

    def test_the_comet_is_a_lit_line_never_a_filled_block(self):
        """the filled-block head ("this blocky thing") was terrible. No comet cell has a background;
        the head stands out from the theme background at 3:1 or more (paper darkens instead of lightening)."""
        for name, th in d.THEMES.items():
            p = m.Palette(th)
            if not p.rich:
                continue
            with self.subTest(theme=name):
                border = m.rgb(th["main"]) or p.fg
                cells = m.comet_cells(200, 50, p, border, Style(bold=True))
                styles = [c[0] if isinstance(c, tuple) else c for c in cells.values()]
                self.assertTrue(all(c.bgcolor is None and not c.reverse for c in styles))
                head, heavy = cells[50]
                self.assertTrue(heavy and head.bold)
                self.assertGreaterEqual(m.contrast(p.comet, p.bg), 3.0)

    def test_the_comet_head_stands_apart_from_its_border_in_every_theme(self):
        """On every border colour a theme uses, the head's
        colour is a clearly different colour (CIE76 delta E 40 or more) and keeps 3:1 against the background; the
        head and the next cells are drawn with heavy lines (a shape change, whatever the colours)."""
        for name, th in d.THEMES.items():
            p = m.Palette(th)
            if not p.rich:
                continue
            for role in ("main", "agent", "cmd", "dim", "warn", "fail", "done"):
                border = m.rgb(th.get(role, "")) if th.get(role) else None
                if border is None:
                    continue
                with self.subTest(theme=name, role=role):
                    lit = m.comet_colour(p, border)
                    self.assertGreaterEqual(m.delta_e(lit, border), 40)
                    self.assertGreaterEqual(m.contrast(lit, p.bg), 3.0)
                    cells = m.comet_cells(200, 50, p, border, Style(bold=True))
                    self.assertEqual(sorted(i for i, c in cells.items() if isinstance(c, tuple)), [47, 48, 49, 50])

    def test_heavy_lines_swap_only_the_box_drawing_under_the_head(self):
        line = [Segment("┌──┐", Style(color="green")), Segment(" ab", None)]
        out = m._paint_line(line, {0: (Style(bold=True), True), 1: (Style(bold=True), True), 2: Style(bold=True)},
                            set("┌─┐"))
        self.assertEqual("".join(s.text for s in out), "┏━─┐ ab")


class Gradients(unittest.TestCase):
    def test_the_ctx_gauge_shades_green_to_amber_to_red_along_the_bar(self):
        dash = busy_dash()
        n = dash._ns["main"]
        n.usage.last = dash.ctx(n).compact_at                            # full
        bar = dash.ctx_text(n, 10)
        cols = [sp.style.color.triplet for sp in bar.spans if isinstance(sp.style, Style) and sp.style.color]
        pal = dash.pal()
        self.assertEqual(len(cols), 10)
        self.assertEqual(tuple(cols[0]), m.at(pal.gauge, 0.05))
        dist = lambda a, b: sum((x - y) ** 2 for x, y in zip(a, b))
        self.assertLess(dist(cols[0], pal.gauge[0][1]), dist(cols[0], pal.gauge[2][1]))     # starts green
        self.assertLess(dist(cols[-1], pal.gauge[2][1]), dist(cols[-1], pal.gauge[0][1]))   # ends red

    def test_gradients_and_palettes_are_cached(self):
        pal = m.palette("neon", d.THEMES["neon"])
        self.assertIs(m.palette("neon", d.THEMES["neon"]), pal)
        self.assertIs(m.ramp(pal.gauge, 8), m.ramp(pal.gauge, 8))
        before = m.ramp.cache_info().hits
        dash = busy_dash(theme="neon")
        frame(dash); frame(dash)
        self.assertGreater(m.ramp.cache_info().hits, before)

    def test_every_theme_has_a_palette_and_the_wordmark_is_a_gradient(self):
        for name, th in d.THEMES.items():
            p = m.palette(name, th)
            self.assertEqual(p.rich, th["bg"] != "default", name)
        dash = busy_dash()
        con = frame(dash, color="truecolor")
        head = dash.render(160, 45, fresh=False)
        info = dash.project_name()
        t = m.gradient_text(info, dash.pal().wordmark)
        self.assertEqual(len({str(sp.style) for sp in t.spans}), len(info) if len(info) > 1 else 1)
        self.assertIn(info, con.export_text())

    def test_progress_bar_shades_to_the_themes_green_and_never_red_unless_tests_failed(self):
        pal = m.palette("dracula", d.THEMES["dracula"])
        ok, bad = m.bar_stops(pal, d.THEMES["dracula"]["cmd"]), m.bar_stops(pal, d.THEMES["dracula"]["cmd"], True)
        self.assertEqual(ok[0][1], m.rgb(d.THEMES["dracula"]["cmd"]))     # from the box's color
        self.assertEqual(ok[-1][1], pal.ok)                                 # to green at 100%, like the ctx gauge's start
        self.assertEqual(bad[-1][1], pal.bad)
        self.assertNotEqual(ok[-1][1], pal.bad)


class Pulse(SessionCase):
    def test_the_pulse_stays_under_three_luminance_changes_a_second(self):
        pal = m.palette("phosphor", d.THEMES["phosphor"])
        lum = [m.luminance(m.rgb(str(m.pulse_style(pal, m.pulse_level(i / 60)).bgcolor.name)))
               for i in range(int(d.MOTION_SECONDS * 60))]
        turns = [i for i in range(1, len(lum) - 1) if (lum[i] - lum[i - 1]) * (lum[i + 1] - lum[i]) < 0]
        for start in range(0, len(lum) - 60, 6):                         # every 1-second window
            self.assertLess(len([t for t in turns if start <= t < start + 60]), 3)
        self.assertGreater(max(lum) - min(lum), 0.05)                    # it does breathe

    def test_full_motion_pulses_for_five_seconds_then_holds_the_steady_highlight(self):
        s = self.session()
        s.dash.a.animate, s.dash.a.truecolor, s.dash.a.motion = True, True, "full"
        s.event(ev("Notification", 3, **PERM))
        s.nodes()
        t0 = next(iter(s.dash._wait_seen.values()))
        keys = s.dash.wait_keys()
        with unittest.mock.patch.object(d.time, "time", return_value=t0 + 1):
            st = s.dash.wait_style(keys, s.dash.th["warn"])
            self.assertIsInstance(st, Style)
            self.assertIsNotNone(st.bgcolor)                             # breathing background, not a blink
        with unittest.mock.patch.object(d.time, "time", return_value=t0 + d.MOTION_SECONDS + 0.1):
            self.assertIsNone(s.dash.pulse_level(keys))
            self.assertEqual(s.dash.wait_style(keys, s.dash.th["warn"]), "reverse " + s.dash.th["warn"])
        s.dash.key("a")                                                  # acknowledged: no pulse either
        with unittest.mock.patch.object(d.time, "time", return_value=t0 + 1):
            self.assertIsNone(s.dash.pulse_level(keys))
        s.dash.a.anim_pulse = False                                      # the pulse row off: it blinks as before
        s.dash._acked = set()
        with unittest.mock.patch.object(d.time, "time", return_value=t0 + 1):
            self.assertIsInstance(s.dash.wait_style(keys, s.dash.th["warn"]), str)


class Spinner(unittest.TestCase):
    def test_running_boxes_spin_with_their_icon_sets_frames(self):
        for icons in d.ICON_SETS:
            with self.subTest(icons=icons):
                dash = busy_dash(icons=icons)
                frames = m.SPINNERS[icons]
                seen = set()
                for i in range(len(frames)):
                    dash.animator().begin(1000 + i / m.SPIN_RATE + 0.01)
                    seen.add(dash.spin_mark(dash._ns["b2"]))
                self.assertEqual(seen, set(frames))
                self.assertEqual(dash.spin_mark(dash._ns["b3"]), "")     # failed: no spinner
                dash.a.anim_spinner = False
                self.assertEqual(dash.spin_mark(dash._ns["b2"]), "")

    def test_frames_stay_aligned_with_every_animation_running(self):
        for icons in d.ICON_SETS:
            for view in ("grid", "tree"):
                with self.subTest(icons=icons, view=view):
                    dash = busy_dash(icons=icons)
                    dash.sidebar = view == "tree"
                    lines = frame(dash, 140, 45).export_text().splitlines()
                    self.assertTrue(all(cell_len(line) == 140 for line in lines))


class Comet(unittest.TestCase):
    def test_it_runs_on_boxes_producing_output_faster_with_more_output_up_to_the_cap(self):
        dash = busy_dash()
        an = dash.animator()
        self.assertTrue(an.producing("b2", "running"))
        self.assertFalse(an.producing("b3", "failed"))
        speeds, P = {}, 360   # a 140x40 box's border
        for rate in (0.0, 1.0, 10.0, 1e9):
            a = m.Animator()
            a.rates["x"] = rate
            a.now = 100.0; p0 = a.comet_head("x", P)
            a.now = 100.1; speeds[rate] = (a.comet_head("x", P) - p0) / 0.1
        self.assertAlmostEqual(speeds[0.0], P / m.COMET_LAP_SLOW)       # one lap in 4 s for a trickle
        self.assertLess(speeds[1.0], speeds[10.0])
        self.assertAlmostEqual(speeds[1e9], P / m.COMET_LAP_FAST)        # capped at one lap in 1.5 s
        a.now = 200.0                                                    # a long pause: no jump
        before = a.comets["x"][0]
        self.assertLessEqual(a.comet_head("x", P) - before, P / m.COMET_LAP_FAST * 0.25 + 1e-9)

    def test_the_comet_keeps_running_between_bursts_of_output(self):
        """with a 2 s hold it showed for a split second; it now runs COMET_HOLD s past the
        last output, long enough to bridge a working session's steps."""
        a = m.Animator()
        node = type("N", (), {"id": "x", "kind": "main", "base": 0, "lines": [1], "state": "active", "age": 0.0, "live": True, "prog": None})()
        a.observe({"x": node}, 100.0, 5.0)
        a.now = 100.0 + 5.0 + m.COMET_HOLD - 1
        self.assertTrue(a.producing("x", "active"))
        a.now = 100.0 + 5.0 + m.COMET_HOLD + 1
        self.assertFalse(a.producing("x", "active"))

    def test_it_paints_only_the_border_and_moves_between_frames(self):
        dash = busy_dash()
        dash.a.anim_spinner = dash.a.anim_shimmer = False                 # only the comet moves here
        ns = dash._ns
        n = ns["b2"]
        dash.sel = "b2"                                                  # the comet marks the selected box
        renders = []
        for t in (1000.0, 1000.2):
            with unittest.mock.patch.object(d.time, "time", return_value=t):
                dash.animator().begin(t)
                con = Console(file=io.StringIO(), width=60, height=6, force_terminal=True, color_system="truecolor", record=True)
                con.print(dash.panel(ns, n, 6))
                renders.append(con)
        self.assertIn("comet", dash.animator().drawn)
        plain = [c.export_text(clear=False) for c in renders]
        light = {v: k for k, v in m.HEAVY.items() if k not in "╭╮╰╯"}
        plain = ["".join(light.get(ch, ch) for ch in s) for s in plain]
        self.assertEqual(plain[0], plain[1])                             # the same characters (heavy under the head)...
        styled = [c.export_text(styles=True) for c in renders]
        self.assertNotEqual(styled[0], styled[1])                        # ...lit in a different place
        self.assertEqual(m.perimeter(60, 6), 2 * 60 + 2 * 4)
        self.assertEqual([m.cell_at(i, 5, 4) for i in (0, 4, 5, 6, 7, 11, 12, 13)],
                         [(0, 0), (0, 4), (1, 4), (2, 4), (3, 4), (3, 0), (2, 0), (1, 0)])


class SpinnerDirection(unittest.TestCase):
    def test_every_spinner_turns_clockwise(self):
        """(the symbols set's gap ran counter-clockwise).
        Braille: the angle of the lit dots' centre (or of the gap's, when most dots are lit) about the cell's
        centre, on screen (y down: a growing angle is clockwise), must grow every frame. ASCII: | / - \\ in turn."""
        import math
        pos = {1: (0, 0), 2: (0, 1), 3: (0, 2), 7: (0, 3), 4: (1, 0), 5: (1, 1), 6: (1, 2), 8: (1, 3)}
        for name, frames in m.SPINNERS.items():
            with self.subTest(icons=name):
                if name == "ascii":
                    self.assertEqual(frames, "|/-\\")
                    continue
                dots = lambda ch: [k for k in pos if (ord(ch) - 0x2800) >> (k - 1) & 1]
                rows = 4 if any(k in (7, 8) for ch in frames for k in dots(ch)) else 3
                cell = [k for k in pos if pos[k][1] < rows]
                angles = []
                for ch in frames:
                    on = dots(ch)
                    pts = on if len(on) < len(cell) - 1 else [k for k in cell if k not in on]   # the gap, when one dot is out
                    cx = sum(pos[k][0] for k in pts) / len(pts) - 0.5
                    cy = sum(pos[k][1] for k in pts) / len(pts) - (rows - 1) / 2
                    angles.append(math.atan2(cy, cx))
                steps = [(b - a + math.pi) % (2 * math.pi) - math.pi for a, b in zip(angles, angles[1:] + angles[:1])]
                self.assertTrue(all(s > 0 for s in steps), (name, steps))
                self.assertAlmostEqual(sum(steps), 2 * math.pi)                 # one full turn a cycle


class SpinnerStyles(unittest.TestCase):
    """The Spinner style row; `default` is each icon set's own spinner."""
    STYLES = list(m.SPINNER_STYLES)

    def test_the_default_draws_each_icon_sets_frames_exactly_as_before(self):
        self.assertEqual((d.PREF_DEFAULTS["spinner_style"], self.STYLES[0]), ("default", "default"))
        for icons, frames in m.SPINNERS.items():
            with self.subTest(icons=icons):
                an = m.Animator()
                for i in range(4 * len(frames)):
                    t = 1000 + i / 37
                    an.begin(t)
                    self.assertEqual(an.spin(icons), frames[int(t * 10.0) % len(frames)])

    def test_every_style_keeps_one_width_on_every_frame_in_rich_and_vs_code(self):
        from test_icons import xterm_width
        for name, (frames, rate, sets) in m.SPINNER_STYLES.items():
            if name == "default":
                continue
            with self.subTest(style=name):
                self.assertGreaterEqual(len(frames), 3)
                self.assertTrue(0 < rate <= m.SPIN_RATE)                 # never faster than the default spinner
                widths = {cell_len(f) for f in frames}
                self.assertEqual(len(widths), 1, frames)
                self.assertEqual({xterm_width(f) for f in frames}, widths)
                for ch in frames:
                    self.assertEqual(d.XTERM_WIDTH.get(ch), cell_len(ch), ch)
                self.assertNotIn("ascii", sets)                          # the ASCII icons draw plain ASCII only
                self.assertEqual(widths == {2}, sets == ("emoji",))      # two-cell glyphs: the emoji icons only
                self.assertNotIn("️", frames)

    def test_the_braille_orbit_turns_clockwise(self):
        import math
        pos = {1: (0, 0), 2: (0, 1), 3: (0, 2), 7: (0, 3), 4: (1, 0), 5: (1, 1), 6: (1, 2), 8: (1, 3)}
        angles = []
        for ch in m.SPINNER_STYLES["orbit"][0]:
            (k,) = [k for k in pos if (ord(ch) - 0x2800) >> (k - 1) & 1]
            angles.append(math.atan2(pos[k][1] - 1.5, pos[k][0] - 0.5))
        steps = [(b - a + math.pi) % (2 * math.pi) - math.pi for a, b in zip(angles, angles[1:] + angles[:1])]
        self.assertTrue(all(s > 0 for s in steps), steps)

    def test_a_style_the_icon_set_cannot_show_draws_that_sets_default(self):
        for style in self.STYLES:
            self.assertEqual(m.spinner_frames("ascii", style), ("|/-\\", m.SPIN_RATE), style)
        for style in ("moon", "clock", "earth"):
            self.assertEqual(m.spinner_frames("symbols", style), (m.SPINNERS["symbols"], m.SPIN_RATE))
            self.assertEqual(m.spinner_frames("emoji", style)[0], m.SPINNER_STYLES[style][0])
        self.assertEqual(m.spinner_frames("emoji", "no such style"), (m.SPINNERS["emoji"], m.SPIN_RATE))
        for theme in ("mono", "terminal"):                               # the theme never matters, the icon set does
            for icons, want in (("emoji", set("◜◠◝◞◡◟")), ("ascii", set("|/-\\"))):
                with self.subTest(theme=theme, icons=icons):
                    dash = busy_dash(icons=icons, theme=theme, truecolor=False)
                    dash.a.spinner_style = "arc"
                    seen = set()
                    for i in range(12):
                        dash.animator().begin(1000 + i / 10 + 0.01)
                        seen.add(dash.spin_mark(dash._ns["b2"]))
                    self.assertEqual(seen, want)

    def test_the_header_and_boxes_spin_in_the_chosen_style(self):
        dash = busy_dash(icons="emoji")
        dash.a.spinner_style = "moon"
        dash.animator().begin(1000.01)
        self.assertEqual(dash.spin_mark(dash._ns["b2"]), "🌑")
        dash.state = "active"
        with unittest.mock.patch.object(m.Animator, "begin", lambda self, now: setattr(self, "now", 1000.01)):
            text = frame(dash).export_text()
        self.assertIn("🌑 active", text)

    def test_the_setting_cycles_through_every_style_shows_the_drawn_frame_and_is_saved(self):
        from test_dashboard import _settings_dash
        dash = _settings_dash(icons="symbols", spinner_style="default")
        self.assertIn("spinner_style", [k for k, *_ in d.SETTINGS])
        seen = []
        for _ in self.STYLES:
            dash.change_setting("spinner_style", 1)
            seen.append(dash.a.spinner_style)
        self.assertEqual(seen, self.STYLES[1:] + ["default"])           # wraps back to the default
        self.assertEqual(dash.setting_text("spinner_style", "arc"), "arc ◜")
        self.assertEqual(dash.setting_text("spinner_style", "moon"), "moon " + m.SPINNERS["symbols"][0])  # the fallback
        dash.a.icons = "emoji"
        self.assertEqual(dash.setting_text("spinner_style", "moon"), "moon 🌑")
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            dash.a.remember, dash.theme, dash.a.spinner_style = True, "phosphor", "clock"
            with unittest.mock.patch.object(d, "PREFS", p):
                dash.remember()
            self.assertEqual(json.loads(p.read_text())["spinner_style"], "clock")
            self.assertEqual(d.load_prefs(p)["spinner_style"], "clock")
            p.write_text(json.dumps({"spinner_style": "nope"}))
            self.assertNotIn("spinner_style", d.load_prefs(p))           # an unknown style is ignored (the default)

    def test_one_comet_row_off_focus_output_drives_both_saved_prefs(self):
        """One row; the saved
        prefs stay anim_comet (on/off) and comet_on (where), so old settings files load unchanged."""
        from test_dashboard import _settings_dash
        keys = [k for k, *_ in d.SETTINGS]
        self.assertIn("comet", keys); self.assertNotIn("anim_comet", keys); self.assertNotIn("comet_on", keys)
        dash = _settings_dash()
        self.assertEqual(dash.setting_choices("comet"), ["off", "focus", "output"])
        self.assertEqual(dash.setting_value("comet"), "output")                     # the default
        for want, on, where in (("off", False, "output"), ("focus", True, "focus"), ("output", True, "output")):
            dash.change_setting("comet", 1)
            self.assertEqual((dash.setting_value("comet"), dash.a.anim_comet, dash.comet_on()), (want, on, where))
        dash.a.anim_comet, dash.a.comet_on = False, "focus"                       # an old file: trace off, on focus
        self.assertEqual(dash.setting_value("comet"), "off")
        dash.change_setting("comet", 1)
        self.assertEqual((dash.a.anim_comet, dash.a.comet_on), (True, "focus"))

    def test_the_chosen_style_spins_in_its_settings_row(self):
        """The row's frame turns with the
        clock while the screen is open and keeps the tick alive (no box need be running); static without full motion."""
        from test_dashboard import _settings_dash
        dash = _settings_dash(icons="symbols", spinner_style="arc")
        dash.a.animate, dash.a.motion = True, "full"
        dash.key("o")
        an = dash.animator()
        frames = []
        for k in range(6):                                             # arc: 10 frames a second, 6 frames
            an.begin(600.0 + k / 10)                                    # 600 s: a whole number of laps
            frames.append(dash.setting_text("spinner_style", "arc"))
            self.assertIn("spinner", an.drawn)                          # it keeps the animation tick running
        self.assertEqual(frames, [f"arc {c}" for c in "◜◠◝◞◡◟"])
        self.assertEqual(dash.setting_text("spinner_style", "moon"), "moon " + m.SPINNERS["symbols"][0])   # another value: still
        for motion in ("reduced", "off"):
            dash.a.motion = motion
            an.begin(1000.3)
            self.assertEqual(dash.setting_text("spinner_style", "arc"), "arc ◜")
            self.assertNotIn("spinner", an.drawn)
        dash.a.motion = "full"; dash.key("esc")                          # closed: the row is not on screen
        an.begin(1000.3)
        self.assertEqual(dash.setting_text("spinner_style", "arc"), "arc ◜")

    def test_boxes_stay_aligned_with_a_two_cell_style(self):
        from test_icons import Alignment
        checker = Alignment()
        for style in ("moon", "clock", "arc"):
            for view in ("grid", "tree"):
                with self.subTest(style=style, view=view):
                    dash = busy_dash(icons="emoji")
                    dash.sidebar, dash.a.spinner_style = view == "tree", style
                    for i in range(3):
                        with unittest.mock.patch.object(d.time, "time", return_value=time.time() + i / 7):
                            text = frame(dash, 140, 45).export_text()
                        checker.assert_aligned(text, 140, f"{style} {view} {i}")


class CometOnOutput(unittest.TestCase):
    """once the comet was easy to see: "only work with production" (the default), or a setting."""
    def painted(self, dash, n):
        return dash.border_painters(dash._ns, n, dash.th["main"])

    def test_by_default_it_runs_round_every_box_producing_output_and_no_other(self):
        dash = busy_dash(comet_on="output")
        self.assertEqual(d.PREF_DEFAULTS["comet_on"], "output")
        an, ns = dash.animator(), dash._ns
        busy = {k for k, n in ns.items() if an.producing(k, n.state)}
        self.assertTrue(busy and busy != set(ns))
        for k, n in ns.items():
            with self.subTest(box=k):
                self.assertEqual(bool(self.painted(dash, n)), k in busy)
        dash.sel = next(k for k in ns if k not in busy)                   # the selection alone carries none
        self.assertEqual(self.painted(dash, ns[dash.sel]), [])

    def test_overlays_carry_none_and_focus_brings_the_focus_comet_back(self):
        dash = busy_dash(comet_on="output")
        dash.key("o")
        an, ns = dash.animator(), dash._ns
        busy = {k for k, n in ns.items() if an.producing(k, n.state)}
        an.comets.clear(); frame(dash, 160, 45, color="truecolor")
        self.assertEqual(set(an.comets), busy)                               # the boxes still producing; not "@settings"
        dash.a.comet_on = "focus"
        an.comets.clear(); frame(dash, 160, 45, color="truecolor")
        self.assertEqual(set(an.comets), {"@settings"})

    def test_the_comet_speed_setting_sets_the_lap_and_slow_is_the_default(self):
        self.assertEqual(d.PREF_DEFAULTS["comet_speed"], "slow")
        P = 100
        laps = {}
        for speed in m.COMET_SPEEDS:
            dash = busy_dash()
            dash.a.comet_speed = speed
            dash.comet_painter("x", dash.th["main"], None)                # sets the animator's laps
            a = dash.animator(); a.rates["x"] = 0.0
            a.now = 100.0; p0 = a.comet_head("x", P)
            a.now = 100.1; laps[speed] = P / ((a.comet_head("x", P) - p0) / 0.1)
        self.assertAlmostEqual(laps["slow"], m.COMET_SPEEDS["slow"][0])
        self.assertLess(laps["fast"], laps["medium"]); self.assertLess(laps["medium"], laps["slow"])


class FocusComet(unittest.TestCase):
    def test_the_comet_follows_the_selection_whether_or_not_the_box_produces_output(self):
        """Output only speeds it up."""
        dash = busy_dash()
        ns = dash._ns
        quiet = next(k for k, n in ns.items() if not dash.animator().producing(k, n.state))
        for sel in ("main", quiet):
            dash.sel = sel
            with self.subTest(sel=sel):
                self.assertTrue(dash.border_painters(ns, ns[sel], dash.th["main"]))
                others = [k for k in ns if k != sel]
                self.assertTrue(all(not dash.border_painters(ns, ns[k], dash.th["main"]) or dash.animator().celebration(k)
                                    for k in others))


class Celebrate(unittest.TestCase):
    def test_a_finish_sweeps_once_green_or_red_then_stops(self):
        dash = busy_dash()
        an, ns = dash.animator(), dash._ns
        now = time.time()
        ns["b2"].state, ns["a1"].state = "done", "failed"
        an.observe(ns, now, 5.0)
        self.assertEqual(an.celebrations["b2"], (now, True))
        self.assertEqual(an.celebrations["a1"], (now, False))
        an.begin(now + 0.5)
        self.assertEqual(an.celebration("b2"), (0.5, True))
        an.begin(now + m.CELEBRATE_SECONDS)
        self.assertIsNone(an.celebration("b2"))                         # about a second, then nothing
        cells = m.sweep_cells(100, 0.35, (0, 255, 0), m.palette("phosphor", d.THEMES["phosphor"]), (0, 80, 0), Style())
        self.assertEqual(len(cells), 2 * (int(50 * 0.5) + 1) - 1)       # two arms from the top-left corner
        self.assertEqual(len(m.sweep_cells(100, 0.8, None, None, None, Style())), 100)   # the whole ring
        self.assertEqual(m.sweep_cells(100, 1.0, None, None, None, Style()), {})

    def test_nothing_sweeps_on_the_first_look_or_without_a_change(self):
        an = m.Animator()
        n = d.Node("x", "shell", "x", "main", "done", 1, [])
        an.observe({"x": n}, 1.0, 5.0)
        an.observe({"x": n}, 2.0, 5.0)
        self.assertEqual(an.celebrations, {})

    def test_an_agent_that_folds_into_finished_sweeps_that_box(self):
        dash = busy_dash()
        an, ns = dash.animator(), dash._ns
        an.celebrations["r1"] = (time.time(), True)
        an.begin(time.time())
        fin = d.Node("finished", "finished", "finished agents", None, "done", 0, [])
        self.assertTrue(dash.border_painters(ns, fin, dash.th["done"]))
        self.assertIn("celebrate", an.drawn)
        dash.a.anim_celebrate = False
        self.assertEqual(dash.border_painters(ns, fin, dash.th["done"]), [])


class Shimmer(unittest.TestCase):
    def test_an_advancing_bar_shimmers_and_a_still_one_does_not(self):
        dash = busy_dash()
        an = dash.animator()
        an.begin(time.time())
        self.assertTrue(an.advancing("b2"))
        self.assertFalse(an.advancing("b1"))                             # 3/10 never moved
        an.now += m.SHIMMER_HOLD + 1
        self.assertFalse(an.advancing("b2"))
        boost = m.shimmer_boost(8, 0.5)
        self.assertTrue(0 < len(boost) <= 3)
        self.assertEqual(m.shimmer_boost(0, 0.5), {})


class Screensaver(unittest.TestCase):
    def test_it_starts_after_the_idle_minutes_with_nothing_running_and_any_key_ends_it(self):
        dash = idle_dash()
        dash.a.screensaver = 5
        an = dash.animator()
        now = time.time()
        an.idle_since = now - 4 * 60
        dash.observe_motion(dash._ns, now)
        self.assertIsNone(an.saver)
        an.idle_since = now - 5 * 60 - 1
        dash.observe_motion(dash._ns, now)
        self.assertIsNotNone(an.saver)
        con = frame(dash, 80, 20)
        self.assertEqual(an.drawn, {"saver"})
        self.assertAlmostEqual(dash.frame_tick(), 1 / m.SAVER_FPS)
        self.assertIn("any key returns", con.export_text())
        self.assertTrue(all(cell_len(line) == 80 for line in con.export_text().splitlines()))
        self.assertTrue(dash.key("q"))                                   # consumed: q does not quit from the rain
        self.assertIsNone(an.saver)

    def test_activity_ends_it_and_off_or_reduced_motion_never_start_it(self):
        dash = busy_dash()
        dash.a.screensaver = 5
        an = dash.animator()
        an.saver = m.Rain()
        dash.observe_motion(dash._ns, time.time())
        self.assertIsNone(an.saver)                                      # something is running
        for setting, motion in ((0, "full"), (5, "reduced"), (5, "off")):
            idle = idle_dash(motion=motion)
            idle.a.screensaver = setting
            idle.animator().idle_since = 0
            idle.observe_motion(idle._ns, time.time())
            self.assertIsNone(idle.animator().saver, (setting, motion))

    def test_the_rain_is_theme_tinted_and_solid_without_truecolor(self):
        bg, head, trail = m.rain_styles(m.palette("phosphor", d.THEMES["phosphor"]), d.THEMES["phosphor"])
        g = trail[0].color.triplet
        self.assertGreater(g[1], max(g[0], g[2]))                        # phosphor: green
        bg, head, trail = m.rain_styles(None, d.THEMES["terminal"])
        self.assertTrue(all(st.color is None or st.color.triplet is None for st in trail))
        r = m.Rain(seed=1)
        r.step(30, 10, 0.0); r.step(30, 10, 0.1)
        lines = r.lines(30, 10, m.SaverLook(None, d.THEMES["terminal"]))
        self.assertEqual([sum(cell_len(s.text) for s in line) for line in lines], [30] * 10)

    def test_the_rain_is_matrix_katakana_and_ascii_with_the_ascii_icons(self):
        """half-width katakana and digits, each one cell in rich and in
        xterm.js, so the columns stay put; the ascii icon set keeps plain ASCII."""
        from test_icons import xterm_width
        self.assertEqual(m.rain_chars("ascii"), m.RAIN_CHARS)
        for icons in ("emoji", "symbols"):
            self.assertEqual(m.rain_chars(icons), m.RAIN_MATRIX)
        self.assertTrue(any(0xFF66 <= ord(c) <= 0xFF9D for c in m.RAIN_MATRIX))
        self.assertTrue(all(cell_len(c) == 1 and xterm_width(c) == 1 for c in m.RAIN_MATRIX))
        r = m.Rain(seed=1, chars=m.rain_chars("emoji"))
        r.step(40, 12, 0.0); r.step(40, 12, 0.1)
        lines = r.lines(40, 12, m.SaverLook(None, d.THEMES["phosphor"]))
        drawn = "".join(s.text for line in lines for s in line)
        self.assertTrue(any(0xFF66 <= ord(c) <= 0xFF9D for c in drawn))
        self.assertEqual([sum(cell_len(s.text) for s in line) for line in lines], [40] * 12)

    def saver_lines(self, theme, w=90, h=24, steps=60):
        pal = m.palette(theme, d.THEMES[theme])
        look = m.SaverLook(pal if pal.rich else None, d.THEMES[theme])
        r = m.Rain(seed=3)
        for i in range(steps):
            r.step(w, h, i / 15)
        return r, r.lines(w, h, look, "screensaver · any key returns")

    def test_the_screensaver_is_a_gradient_rain_in_a_frame_with_a_comet_shooting_comets_and_the_wordmark(self):

        r, lines = self.saver_lines("neon")
        text = ["".join(s.text for s in line) for line in lines]
        self.assertEqual([cell_len(t) for t in text], [90] * 24)
        self.assertEqual((text[0][0], text[0][-1], text[-1][0], text[-1][-1]), ("╭", "╮", "╰", "╯"))
        self.assertIn("s p y r i g", text[12])
        self.assertIn("screensaver · any key returns", text[-1])
        frame = text[0] + text[-1] + "".join(t[0] + t[-1] for t in text)
        self.assertTrue(set(frame) & set("━┃┏┓┗┛"), "the comet laps the frame in heavy lines")
        bg = m.rgb(d.THEMES["neon"]["bg"])
        rain = set()
        for line in lines[1:-1]:
            for s in line:
                self.assertFalse(s.style.reverse)                               # lit, never filled
                self.assertEqual(s.style.bgcolor.get_truecolor()[:3], bg)       # on the theme's background
                if s.text.strip() and s.style.color:
                    rain.add(s.style.color.get_truecolor()[:3])
        self.assertGreaterEqual(len(rain), 12)                                  # hues across the screen, not one tint
        while not r.stars:
            r.step(90, 24, r.t + 0.2)
        self.assertTrue(r.stars)                                                # shooting comets come and go

    def test_the_screensaver_is_solid_in_mono_and_terminal(self):
        for theme in ("mono", "terminal"):
            with self.subTest(theme=theme):
                _, lines = self.saver_lines(theme)
                for line in lines:
                    for s in line:
                        self.assertTrue(s.style.color is None or s.style.color.triplet is None, theme)

    def test_Z_starts_it_now_running_work_does_not_end_it_and_a_wait_does(self):
        dash = idle_dash()
        an = dash.animator()
        self.assertTrue(dash.key("Z"))
        self.assertIsNotNone(an.saver)
        self.assertIn("screensaver · any key returns", frame(dash, 80, 20).export_text())
        with unittest.mock.patch.object(an, "observe", return_value=True):     # something is running
            dash.observe_motion(dash._ns, time.time())
        self.assertIsNotNone(an.saver)                                          # Z asked for it: it stays
        with unittest.mock.patch.object(dash, "wait_keys", return_value=["q1"]):
            dash.observe_motion(dash._ns, time.time())
        self.assertIsNone(an.saver)                                             # a wait ends it
        dash.key("Z")
        self.assertTrue(dash.key("x"))                                          # any key ends it, and does nothing else
        self.assertIsNone(an.saver)

    def test_Z_is_refused_without_full_motion(self):
        dash = idle_dash(motion="reduced")
        self.assertTrue(dash.key("Z"))
        self.assertIsNone(dash.animator().saver)
        self.assertIn("Motion: full", dash.flash_text())

    def test_Z_starts_with_something_already_waiting_and_only_a_new_wait_ends_it(self):
        # another session at its turn
        # (nearly always the case) refused it
        dash = idle_dash()
        an = dash.animator()
        with unittest.mock.patch.object(dash, "wait_keys", return_value={"other|c72c688c"}):
            self.assertTrue(dash.key("Z"))
            self.assertIsNotNone(an.saver)
            dash.observe_motion(dash._ns, time.time())
            self.assertIsNotNone(an.saver)                                      # the wait it started with: it stays
        with unittest.mock.patch.object(dash, "wait_keys", return_value={"other|c72c688c", "q1"}):
            dash.observe_motion(dash._ns, time.time())
        self.assertIsNone(an.saver)                                             # a new question ends it


class Settings(unittest.TestCase):
    def test_frame_rate_animations_and_screensaver_are_rows_and_saved(self):
        keys = [k for k, *_ in d.SETTINGS]
        for k in ("motion", "fps", *(a for a in m.ANIMATIONS if a not in ("anim_comet", "anim_title")), "comet", "title",
                  "screensaver"):
            self.assertIn(k, keys)              # the comet's on/off is the Comet row, the title name's the Title name row
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            p.write_text(json.dumps({"fps": 30, "screensaver": 20, "anim_comet": False}))
            self.assertEqual(d.load_prefs(p), {"fps": 30, "screensaver": 20, "anim_comet": False})
            for bad in ({"fps": 25}, {"fps": "20"}, {"screensaver": 7}, {"screensaver": True}, {"anim_comet": "no"}):
                p.write_text(json.dumps(bad))
                self.assertEqual(d.load_prefs(p), {}, bad)
        dash = busy_dash()
        self.assertEqual(dash.setting_text("fps", 20), "20 fps")
        self.assertEqual(dash.setting_text("screensaver", 0), "off")
        self.assertEqual(dash.setting_text("screensaver", 10), "10 min")
        dash.a.motion = "off"
        dash.settings = {"i": keys.index("comet")}
        con = Console(file=io.StringIO(), width=100, height=40, record=True)
        con.print(dash.settings_panel())
        self.assertIn("needs Motion full (now off)", con.export_text())


class ScreenDiff(unittest.TestCase):
    def test_only_changed_rows_are_rewritten(self):
        out = io.StringIO()
        con = Console(file=out, width=20, height=4, force_terminal=True, color_system="truecolor")
        screen = d.Screen(con)
        body = lambda s: Text("\n".join(["a", s, "c", "d"]))
        self.assertEqual(screen.update(body("b"), 20, 4), 4)
        self.assertEqual(screen.update(body("b"), 20, 4), 0)             # nothing changed: nothing written
        out.truncate(0); out.seek(0)
        self.assertEqual(screen.update(body("x"), 20, 4), 1)
        self.assertIn("\x1b[2;1H", out.getvalue())
        self.assertNotIn("\x1b[1;1H", out.getvalue())
        self.assertEqual(screen.update(body("x"), 30, 4), 4)             # a resize repaints everything
        screen.invalidate()
        self.assertEqual(screen.update(body("x"), 30, 4), 4)

    def test_a_changed_row_is_rewritten_from_its_first_to_its_last_changed_cell_never_splitting_a_wide_glyph(self):
        out = io.StringIO()
        con = Console(file=out, width=20, height=1, force_terminal=True, color_system="truecolor")
        screen = d.Screen(con)
        screen.update(Text("abcdef 🏃 xyz"), 20, 1)
        out.truncate(0); out.seek(0)
        screen.update(Text("abXdef 🏃 xyz"), 20, 1)
        self.assertIn("\x1b[1;3HX", out.getvalue())
        self.assertNotIn("abX", out.getvalue())
        a = [d.Segment("ab🏃cd", None)]
        b = [d.Segment("ab⠋ cd", None)]                                   # a 2-cell glyph became two 1-cell ones
        self.assertEqual(d.diff_spans(a, b), [(2, [d.Segment("⠋ ", None)])])
        self.assertEqual(d.diff_spans(b, a), [(2, [d.Segment("🏃", None)])])
        self.assertIsNone(d.diff_spans([d.Segment("abc", None)], [d.Segment("ab", None)]))
        self.assertEqual(d.diff_spans(a, a), [])

    def test_changes_far_apart_on_a_row_are_written_as_separate_spans(self):
        a = [d.Segment("x" + "." * 30 + "y", None)]
        b = [d.Segment("X" + "." * 30 + "Y", None)]
        self.assertEqual(d.diff_spans(a, b), [(0, [d.Segment("X", None)]), (31, [d.Segment("Y", None)])])
        near = [d.Segment("X" + "." * d.SPAN_GAP + "Y" + "." * (30 - d.SPAN_GAP) + "y", None)]
        self.assertEqual(d.diff_spans([d.Segment("x" + "." * d.SPAN_GAP + "z" + "." * (30 - d.SPAN_GAP) + "y", None)],
                                      near), [(0, [d.Segment("X" + "." * d.SPAN_GAP + "Y", None)])])
        out = io.StringIO()
        con = Console(file=out, width=32, height=1, force_terminal=True, color_system="truecolor")
        screen = d.Screen(con)
        screen.update(Text("x" + "." * 30 + "y"), 32, 1)
        out.truncate(0); out.seek(0)
        screen.update(Text("X" + "." * 30 + "Y"), 32, 1)
        self.assertEqual(out.getvalue(), "\x1b[1;1HX\x1b[1;32HY")

    def test_a_style_is_sent_where_it_changes_and_only_what_changes(self):
        out = io.StringIO()
        con = Console(file=out, width=8, height=2, force_terminal=True, color_system="truecolor")
        screen = d.Screen(con)
        red, blue = Style(color="#ff0000", bgcolor="#000000"), Style(color="#0000ff", bgcolor="#000000")
        row = [Segment("ab", red), Segment("cd", red + Style(meta={"k": 1})), Segment("ef", blue),
               Segment("g", blue + Style(bold=True)), Segment("h", red)]
        screen.update(d.Lines([row, [Segment("x" * 8, blue)]]), 8, 2)
        self.assertEqual(out.getvalue(), "\x1b[2J\x1b[1;1H\x1b[38;2;255;0;0;48;2;0;0;0mabcd"   # alike: one style
                                         "\x1b[38;2;0;0;255mef"                                   # only the new color
                                         "\x1b[1mg"                                               # only what it adds
                                         "\x1b[0;38;2;255;0;0;48;2;0;0;0mh"                       # bold off: a reset
                                         "\x1b[2;1H\x1b[38;2;0;0;255mxxxxxxxx\x1b[0m")             # reset once, at the end

    def test_a_change_of_meta_alone_is_kept_for_clicks_but_not_written(self):
        out = io.StringIO()
        con = Console(file=out, width=10, height=1, force_terminal=True, color_system="truecolor")
        screen = d.Screen(con)
        red = lambda meta: d.Lines([[d.Segment("abc", Style(color="red", meta=meta)), d.Segment(" " * 7)]])
        screen.update(red({"k": 1}), 10, 1)
        out.truncate(0); out.seek(0)
        self.assertEqual(screen.update(red({"k": 2}), 10, 1), 0)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(d.hit_at(screen.lines, 1, 0), {"k": 2})          # the click map has the new tag
        screen.update(d.Lines([[d.Segment("abc", Style(color="blue", meta={"k": 2})), d.Segment(" " * 7)]]), 10, 1)
        self.assertIn("abc", out.getvalue())                             # a change of look is written


if __name__ == "__main__":
    unittest.main()
