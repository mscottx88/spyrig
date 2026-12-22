"""The frame cache (d.FrameCache, GaugePanel's cached rows, FastLayout, render_rows, the per-box border forms, Screen's
row reuse) draws exactly what drawing every frame from scratch does: the same segments (text, style, click metadata)
on every animation frame (spinners turning, the comet lapping, a shimmer, a finish sweep, a wait's pulse), in every
icon set and in truecolor, mono and terminal themes, on the busy fixture and the staged busy-deep world; and after each
thing that must redraw (another box selected, a scroll, a resize, a theme change, an overlay, a box changed in place).
frames were rich laying out every box again."""
import datetime as _dt
import io
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d                                        # noqa: E402
from rich.console import Console                             # noqa: E402
from rich.text import Text                                   # noqa: E402
from test_motion import busy_dash                            # noqa: E402
import render_check                                          # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "demo"))


class FrozenDT(_dt.datetime):
    """datetime with now() on the test's clock (the header's time)."""
    clock = [1000.0]

    @classmethod
    def now(cls, tz=None):
        return _dt.datetime.fromtimestamp(cls.clock[0], tz)


def segments(dash, w, h, fresh=False):
    con = Console(file=io.StringIO(), width=w, height=h, force_terminal=True, color_system="truecolor",
                  legacy_windows=False)
    return con.render_lines(dash.render(w, h, fresh=fresh), con.options.update(width=w, height=h), pad=True)


def run(cache_on: bool, build, steps, size=(160, 45)) -> list:
    """Build a dashboard and draw a frame after each step (step(dash, k) -> optional (w, h)), on a clock moving 50 ms a
    frame; with the frame cache on or off."""
    old = d.FRAME_CACHE_ON
    d.FRAME_CACHE_ON = cache_on
    clock = FrozenDT.clock
    clock[0] = 1000.0
    try:
        # and no machine-wide test lock: this machine's own holders can change between the cached and uncached runs
        with mock.patch.object(d.time, "time", lambda: clock[0]), mock.patch.object(d, "datetime", FrozenDT), \
                mock.patch.object(d, "scan_test_lock", lambda *a, **k: None):
            dash = build()
            dash.animator().title.rng.seed(5)   # the title name on the same clock in both runs
            out, wh = [], size
            for k, step in enumerate(steps):
                clock[0] = 1000.0 + k * 0.05
                got = step(dash, k) if step else None
                wh = got or wh
                out.append(segments(dash, *wh))
            return out
    finally:
        d.FRAME_CACHE_ON = old


def first_difference(a: list, b: list) -> str | None:
    for k, (x, y) in enumerate(zip(a, b)):
        if x != y:
            for r, (lx, ly) in enumerate(zip(x, y)):
                if lx != ly:
                    return f"frame {k} row {r}:\n off {lx}\n on  {ly}"
            return f"frame {k}: {len(x)} rows against {len(y)}"
    return None if len(a) == len(b) else "a different number of frames"


class SameFrames(unittest.TestCase):
    def assert_same(self, build, steps, size=(160, 45)):
        off, on = run(False, build, steps, size), run(True, build, steps, size)
        self.assertIsNone(first_difference(off, on))

    def test_animation_frames_match_in_every_theme_kind_and_icon_set(self):
        cases = [("phosphor", icons, "focus") for icons in d.ICON_SETS] + [("phosphor", "emoji", "output")]
        cases += [(theme, icons, "focus") for theme, icons in (("neon", "symbols"), ("paper", "emoji"), ("mono", "ascii"),
                                                                ("terminal", "symbols"), ("terminal", "emoji"))]
        for theme, icons, comet_on in cases:
            with self.subTest(theme=theme, icons=icons, comet_on=comet_on):
                self.assert_same(lambda: busy_dash(icons=icons, theme=theme, comet_on=comet_on), [None] * 24)

    def test_a_sweep_and_a_pulse_and_the_mouse_tags_match(self):
        def build():
            dash = busy_dash(theme="neon")
            dash.a.mouse, dash.a.mouse_tty = True, True                   # every box tagged for clicks (Tag rows)
            an = dash.animator()
            an.celebrations["b3"] = (time.time(), False)                  # a red sweep round the failed build
            an.celebrations["a1"] = (time.time() + 0.4, True)
            dash._wait_seen = {k: time.time() for k in dash.wait_keys()}  # the question pulses (its first 5 s)
            return dash
        self.assert_same(build, [None] * 24)
        self.assert_same(build, [None] * 12, size=(220, 55))

    def test_a_change_between_frames_is_drawn(self):
        def select(dash, k):
            if k == 3:
                dash.key("next")
        def scroll(dash, k):
            if k == 3:
                dash.__dict__.setdefault("box_back", {})["a1"] = 2
                dash.sel = "a1"
        def resize(dash, k):
            return (120, 40) if k >= 3 else None
        def theme(dash, k):
            if k == 3:
                ns = dash._ns
                dash.set_theme("dracula")
                dash._ns = ns
        def overlay(dash, k):
            if k == 2:
                dash.key("o")
            if k == 4:
                dash.key("esc"); dash.key("i")
            if k == 6:
                dash.key("esc"); dash.key("?")
        def in_place(dash, k):                                           # a box changed on the same Node (a test, a refresh)
            if k == 3:
                dash._ns["b2"].proc = (12.0, 300 * 2 ** 20)
                dash._ns["a1"].lines.append(Text("a new line"))
                dash._ns["a1"].title = "Renamed agent"
        for name, step in (("select", select), ("scroll", scroll), ("resize", resize), ("theme", theme),
                           ("overlay", overlay), ("in place", in_place)):
            with self.subTest(change=name):
                self.assert_same(busy_dash, [step] * 9)

    def test_the_bars_and_buttons_match_through_a_theme_change_a_held_button_and_the_menus(self):
        """The rows remembered across frames outside the panels (the keys row, the menu bar's row, the window list,
        the frame's - + X buttons, the help's lines) are switched off with the frame cache too, so a stale one shows
        here: with the mouse on, through a theme change, buttons held down, the menus and the overlays."""
        def build():
            dash = busy_dash()
            dash.a.mouse, dash.a.mouse_tty = True, True                   # every bar and button tagged for clicks
            return dash
        def step(dash, k):
            if k == 2:
                ns = dash._ns
                dash.set_theme("dracula")
                dash._ns = ns
            elif k == 3:
                dash.btn = {"id": ("frame", "max"), "on": True}           # the frame's + held down
            elif k == 4:
                dash.btn = {"id": ("win", "b2"), "on": True}              # a window-list entry held down
            elif k == 5:
                dash.btn = None
                dash.key("f10")
            elif k in (6, 7):
                dash.key("right")
            elif k == 8:
                dash.key("esc")
                dash.key("?")
            elif k == 9:
                dash.key("pgdn")
            elif k == 10:
                ns = dash._ns
                dash.set_theme("mono")
                dash._ns = ns
            elif k == 11:
                dash.key("esc")
                dash.key("z")
        self.assert_same(build, [step] * 14)
        self.assert_same(build, [step] * 14, size=(80, 24))

    def test_the_sidebar_matches_while_it_scrolls_and_spins(self):
        """The tree's rows are drawn one by one (GridRows) and its panel is reused while its rows are the same: the
        same frames as rich's whole table, with the scroll bar, the selection moving and the spinners turning."""
        def build():
            dash = busy_dash()
            dash.a.mouse, dash.a.mouse_tty = True, True                   # the rows and the bar tagged for clicks
            dash.sidebar, dash.sel = True, "b2"
            return dash
        keys = {2: "down", 4: "down", 5: "pgdn", 7: "up", 9: "home", 11: "end", 13: "up"}
        def step(dash, k):
            if k in keys:
                dash.key(keys[k])
        for size in ((160, 45), (100, 24), (70, 16)):
            with self.subTest(size=size):
                self.assert_same(build, [step] * 16, size)

    def test_a_box_changed_in_place_shows_its_new_figures(self):
        """Fork H's case: test_system changes n.proc on the same Node within one refresh; the border must follow."""
        dash = busy_dash()
        dash.a.system = "all"
        dash._ns["b2"].proc = (5.0, int(1.2 * 2 ** 30))
        segments(dash, 160, 45)
        dash._ns["b2"].proc = (5.0, 300 * 2 ** 20)
        text = "\n".join("".join(s.text for s in row) for row in segments(dash, 160, 45))
        self.assertIn("300M", text)
        self.assertNotIn("1.2G", text)

    def test_the_staged_world_matches_through_refreshes_and_animation(self):
        try:
            import stage
        except ImportError:
            self.skipTest("demo/stage.py not here")
        for view in ("grid", "tree"):
            with self.subTest(view=view):
                frames = {}
                for on in (False, True):
                    old = d.FRAME_CACHE_ON
                    d.FRAME_CACHE_ON = on
                    try:
                        with stage.open_scenario("busy-deep", view=view) as sc:
                            out = []
                            for k in range(16):
                                fresh = k % 6 == 0                       # a data refresh every 6 frames
                                sc.clock.advance(1.0 if fresh else 0.05)
                                out.append(segments(sc.dash, 160, 45, fresh=fresh))
                            frames[on] = out
                    finally:
                        d.FRAME_CACHE_ON = old
                self.assertIsNone(first_difference(frames[False], frames[True]))


    def test_shared_borders_with_a_docked_help_and_a_tree_match(self):
        """Shared borders: the junctions, tails, title line and focus mark drawn over cropped parts
        give exactly the frames drawn from scratch: with help docked beside the session (one border, one title line),
        in the grid and the tree, as the spinners turn and the comet laps."""
        def build(view):
            def make():
                dash = busy_dash()
                dash.sidebar = view == "tree"
                segments(dash, 160, 45)
                dash.key("?")
                segments(dash, 160, 45)
                assert dash.desk().dock("help", dash.DOC, None, "right")
                return dash
            return make
        for view in ("grid", "tree"):
            with self.subTest(view=view):
                self.assert_same(build(view), [None] * 12)
                self.assert_same(build(view), [None] * 6, size=(80, 24))


class Reuse(unittest.TestCase):
    def frames(self, dash, steps, w=160, h=45, tick=0.05):
        """Draw a frame per step on a clock moving `tick` s a frame (the spinners turn): step(k) runs before frame k."""
        clock = FrozenDT.clock
        clock[0] = 1000.0
        with mock.patch.object(d.time, "time", lambda: clock[0]), mock.patch.object(d, "datetime", FrozenDT), \
                mock.patch.object(d, "scan_test_lock", lambda *a, **k: None):
            for k, step in enumerate(steps):
                clock[0] = 1000.0 + k * tick
                step(k)
                segments(dash, w, h)

    def test_an_unchanged_lower_box_under_a_running_box_is_not_laid_out_again(self):
        """An upper box's status is a tail the window draws on the line it shares with the box under it, not part of
        the lower box's panel: a running box's spinner turning does not lay the box under it out again (plan §4.3)."""
        dash = busy_dash()
        laid: list = []
        rows = d.GaugePanel._rows

        def spy(panel, console, options):
            laid.append(panel.title.plain if isinstance(panel.title, Text) else "")
            return rows(panel, console, options)

        def step(k):
            laid.clear()
        with mock.patch.object(d.GaugePanel, "_rows", spy):
            self.frames(dash, [step] * 4, tick=0.3)
        ps = dash._rects
        upper, lower = ps["b1"], ps["b3"]                                # gate web (running) over build (failed)
        self.assertEqual(upper[1] + upper[3] - 1, lower[1])              # build's label is on gate web's bottom line
        self.assertEqual((dash._ns["b1"].state, dash._ns["b3"].state), ("running", "failed"))
        self.assertTrue(any("gate web" in t for t in laid), laid)       # the spinner turned: gate web drawn again
        self.assertFalse(any("build" in t for t in laid), laid)

    def test_the_join_is_the_same_frame_to_frame(self):
        """The junctions are worked out once per layout: two frames with nothing changed give the same rows, and the
        second works out no junction (panes.joints is not called)."""
        for view, docked in (("grid", False), ("tree", False), ("grid", True)):
            with self.subTest(view=view, docked=docked):
                dash = busy_dash()
                dash.sidebar = view == "tree"
                if docked:
                    segments(dash, 160, 45)
                    dash.key("?")
                    segments(dash, 160, 45)
                    dash.desk().dock("help", dash.DOC, None, "right")
                with render_check.frozen(time.time()):
                    a = segments(dash, 160, 45)
                    with mock.patch.object(d.panes, "joints", wraps=d.panes.joints) as j:
                        b = segments(dash, 160, 45)
                self.assertEqual(a, b)
                self.assertEqual(j.call_count, 0)

    def test_an_unchanged_box_is_not_laid_out_again(self):
        dash = busy_dash(theme="paper")
        with render_check.frozen(time.time()):                         # one instant: no age crosses a second between frames
            segments(dash, 160, 45)
            with mock.patch.object(d.Console, "render_lines", wraps=Console.render_lines, autospec=True) as rl:
                segments(dash, 160, 45)
        bodies = [c for c in rl.call_args_list if isinstance(c.args[1], d.Padding)]
        self.assertEqual(bodies, [])                                     # no box body was rendered: all reused

    def test_the_cache_is_bounded(self):
        c = d.FrameCache(4)
        for k in range(10):
            c.put(k, k)
        self.assertLessEqual(len(c), 4)

    def test_the_screen_turns_only_changed_rows_into_text(self):
        con = Console(file=io.StringIO(), width=40, height=3, force_terminal=True, color_system="truecolor")
        scr = d.Screen(con)
        written = []
        scr.write = written.append
        lines = [[d.Segment("a" * 40)], [d.Segment("b" * 40)], [d.Segment("c" * 40)]]
        scr.update(d.Lines(lines), 40, 3)
        with mock.patch.object(scr, "paint", wraps=scr.paint) as paint:
            scr.update(d.Lines([lines[0], [d.Segment("B" * 40)], lines[2]]), 40, 3)
        self.assertEqual(paint.call_count, 1)                            # the changed row's changed span only
        self.assertEqual(scr.lines[1], [d.Segment("B" * 40)])
        self.assertIn("B" * 40, written[-1])


def run_ticks(cache_on: bool, build, steps, tick: float, size=(160, 45)) -> list:
    """run(), the clock moving `tick` s a frame (long enough for a comet to lap a box in a few dozen frames)."""
    old = d.FRAME_CACHE_ON
    d.FRAME_CACHE_ON = cache_on
    clock = FrozenDT.clock
    try:
        with mock.patch.object(d.time, "time", lambda: clock[0]), mock.patch.object(d, "datetime", FrozenDT), \
                mock.patch.object(d, "scan_test_lock", lambda *a, **k: None):
            clock[0] = 1000.0
            dash = build()
            dash.animator().title.rng.seed(5)   # the title name on the same clock in both runs
            out = []
            for k, step in enumerate(steps):
                clock[0] = 1000.0 + k * tick
                if step:
                    step(dash, k)
                out.append(segments(dash, *size))
            return out
    finally:
        d.FRAME_CACHE_ON = old


class SharedBordersCost(unittest.TestCase):
    """The 1.3 bench gate: shared borders may cost an animation frame no more than the double borders did. What a
    window draws from its layout alone (shared_window's scaffold), its title line, a box's forms within one frame and
    a cropped part's rows its neighbor did not change are worked out once; every frame is still the one drawn from
    scratch."""

    def assert_same(self, build, steps, tick=0.05, size=(160, 45)):
        off, on = run_ticks(False, build, steps, tick, size), run_ticks(True, build, steps, tick, size)
        self.assertIsNone(first_difference(off, on))

    def test_the_focus_mark_follows_the_comet_round_the_part_with_the_keys(self):
        """The part with the keys has its right and bottom lines drawn by its neighbors, in its style (the focus
        mark): as its comet laps it (a slow lap is 10 s), those cells change on some frames and not on others, and the
        neighbor's rows are redone only for the rows whose cell changed."""
        def build(view, sel):
            def make():
                dash = busy_dash()
                dash.sidebar, dash.sel = view == "tree", sel
                return dash
            return make
        for view, sel in (("tree", "b2"), ("grid", "b1"), ("grid", "a2")):
            with self.subTest(view=view, sel=sel):
                self.assert_same(build(view, sel), [None] * 60, tick=0.2)

    def test_a_layout_changed_between_frames_is_drawn(self):
        """A part collapsed and expanded, the keys moving between parts, help opened, docked and undocked, a resize:
        each is a new layout, never the last one's scaffold."""
        def build(view):
            def make():
                dash = busy_dash()
                dash.sidebar = view == "tree"
                return dash
            return make

        def step(dash, k):
            g = dash.doc_grid()
            if k == 2:
                g.collapse("b3")
            elif k == 4:
                g.expand("b3")
            elif k == 5:
                dash.key("tab")
            elif k == 7:
                dash.key("?")
            elif k == 8:
                dash.desk().dock("help", dash.DOC, None, "right")
            elif k == 10:
                dash.desk().undock("help", (10, 5, 60, 20))
            elif k == 12:
                return (120, 40)
            elif k == 13:
                dash.key("esc")

        for view in ("grid", "tree"):
            with self.subTest(view=view):
                off = run(False, build(view), [step] * 15)
                on = run(True, build(view), [step] * 15)
                self.assertIsNone(first_difference(off, on))

    def test_a_box_moved_to_another_place_takes_the_junctions_there(self):
        """A box docked at the left of its window, then at its right, at the same size: its panel's rows are the frame
        cache's same objects in both places, and must take the junctions of the new place, not the last place's (found
        driving the 1.9 checks: after Ctrl+left, Ctrl+right the box's top line kept its old corner, and lost the
        junction where it meets the window's border)."""
        def build(view):
            def make():
                dash = busy_dash()
                dash.sidebar = view == "tree"
                return dash
            return make

        def step(dash, k):   # Ctrl+arrows on the pane with the keys: docked at that side of its window
            keys = {1: "ctrl_left", 3: "ctrl_right", 5: "ctrl_left", 7: "ctrl_right", 9: "ctrl_left", 11: "ctrl_right"}
            if k in keys:
                dash.key(keys[k])

        for view in ("grid", "tree"):
            for size in ((160, 45), (80, 24)):
                with self.subTest(view=view, size=size):
                    off = run(False, build(view), [step] * 13, size)
                    on = run(True, build(view), [step] * 13, size)
                    self.assertIsNone(first_difference(off, on))

    def test_a_still_frame_works_out_nothing_again(self):
        """Two frames at one instant: the second lays out no window, cuts no grid part again and redraws no title line,
        and the title line's row is the same object (Screen.update then writes nothing for it)."""
        for view in ("grid", "tree"):
            with self.subTest(view=view):
                dash = busy_dash()
                dash.sidebar = view == "tree"
                with render_check.frozen(time.time()):
                    segments(dash, 160, 45)
                    first = dash._title_lines[dash.DOC][7]
                    title = dash.doc_title(dash._ns)[0]
                    with mock.patch.object(d.Dashboard, "window_scaffold", wraps=dash.window_scaffold) as sc, \
                            mock.patch.object(d, "cut_last", wraps=d.cut_last) as cut, \
                            mock.patch.object(d, "run_segments", wraps=d.run_segments) as runs:
                        segments(dash, 160, 45)
                self.assertEqual((sc.call_count, runs.call_count), (0, 0))
                # the tree's list is drawn again every frame (its rows are new objects, so its crop is cut again: a
                # slice a row); the grid's parts are kept whole
                self.assertEqual(cut.call_count, 0) if view == "grid" else self.assertLessEqual(cut.call_count, 45)
                self.assertIs(dash._title_lines[dash.DOC][7], first)
                self.assertIs(dash.doc_title(dash._ns)[0], title)

    def test_a_renamed_session_shows_on_the_title_line(self):
        """The session's title is cut once per title string (it can be a whole first prompt), and a rename shows."""
        dash = busy_dash()
        main = dash.__dict__["main"]
        text = lambda: "\n".join("".join(s.text for s in row) for row in segments(dash, 160, 45)[:6])
        self.assertIn("main session", text())
        main.titles["custom-title"] = "Sign-on work"
        self.assertIn("Sign-on work", text())
        main.titles["custom-title"] = "Ship the dashboard"
        self.assertIn("Ship the dashboard", text())
        self.assertNotIn("Sign-on work", text())
        with mock.patch.object(d, "one_line", wraps=d.one_line) as cut:
            dash.session_title(80), dash.session_title(80)
        self.assertEqual(cut.call_count, 0)

    def test_a_boxs_forms_are_worked_out_once_a_frame_and_never_across_frames(self):
        """The main session's forms are its box's and the title line's: worked out once in a frame. Outside a frame,
        and in the next one, they are worked out again (a box changed between frames shows its new figures)."""
        dash = busy_dash()
        segments(dash, 160, 45)
        main = dash._ns["main"]
        with mock.patch.object(d.Dashboard, "gauge_print", autospec=True, side_effect=d.Dashboard.gauge_print) as gp:
            segments(dash, 160, 45)
            in_frame = sum(1 for c in gp.call_args_list if c.args[1] is main)
            gp.reset_mock()
            dash.top_forms(main), dash.top_forms(main)
            outside = sum(1 for c in gp.call_args_list if c.args[1] is main)
        self.assertEqual((in_frame, outside), (1, 2))
        self.assertIsNone(dash.__dict__.get("_frame_memo"))

    def test_cut_last_drops_the_last_cell(self):
        S = d.Segment
        st = d.Style(color="red")
        cases = [([S("ab", st), S("│", st)], "ab"),                     # a border glyph alone, last: the usual row
                 ([S("ab│", st)], "ab"),                                # the glyph in a longer segment
                 ([S("ab", st), S("│", st), S("", None, [(1,)])], "ab"),  # a control segment after it
                 ([S("a", st), S("界", st)], "a ")]                     # a wide last cell: cut in half, as divide does
        for row, want in cases:
            with self.subTest(row=row):
                got = d.cut_last(row)
                self.assertEqual("".join(s.text for s in got if not s.control), want)
                self.assertEqual(d.Segment.get_line_length(got), d.Segment.get_line_length(row) - 1)


if __name__ == "__main__":
    unittest.main()
