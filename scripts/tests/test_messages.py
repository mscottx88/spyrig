"""Messages (the
default the owner chose: rise and fade). The Messages setting: rise (floats up from just above the window list and
fades), toast (a small box at the workspace's bottom right), marquee (crosses the status line once), keys (ahead of the
key hints, as before the setting). Each is drawn only: it never takes a click, never moves a window, and is cut to
the frame. The clock is driven by the note's own times (say())."""
import argparse, contextlib, datetime, io, json, sys, tempfile, time, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
from spyrig import motion as m
from rich.cells import cell_len
from rich.console import Console
from test_motion import busy_dash, idle_dash

W, H = 160, 45
SAID = "the session window stays: q quits"
LONG = "copied: " + "/a/very/long/path/to/a/file/that/goes/on" * 10


class Noon(datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 14, 12, 0, 0)


def frozen():
    """The status line's clock held still, so two frames drawn a moment apart are alike."""
    return unittest.mock.patch.object(d, "datetime", Noon)


def say(dash, text, age, life=3.0):
    """The note `text`, said `age` seconds ago, shown for `life` seconds in all."""
    now = time.time()
    dash._flash = (text, now + life - age, now - age)


def draw(dash, w=W, h=H):
    con = Console(file=io.StringIO(), width=w, height=h, force_terminal=True, color_system="truecolor")
    fr = dash.render(w, h, fresh=False)
    return fr.rows(con, con.options.update(width=w, height=h))


def draw_plain(dash, w=W, h=H):
    """The frame with no message (the note put back after)."""
    keep = dash.__dict__.get("_flash")
    dash._flash = None
    try:
        return draw(dash, w, h)
    finally:
        dash._flash = keep


def text(row) -> str:
    return "".join(s.text for s in row if not s.control)


def cells(row, x0, x1) -> str:
    """The characters in columns x0..x1 of a row (a wide one counts where it starts)."""
    out, at = [], 0
    for ch in text(row):
        if x0 <= at < x1:
            out.append(ch)
        at += cell_len(ch)
    return "".join(out)


def where(rows, what):
    """(column, row) where `what` starts on the frame, else None."""
    for y, r in enumerate(rows):
        t = text(r)
        i = t.find(what)
        if i >= 0:
            return cell_len(t[:i]), y
    return None


def style_at(row, x):
    at = 0
    for s in row:
        if s.control:
            continue
        n = cell_len(s.text)
        if at <= x < at + n:
            return s.style
        at += n
    return None


def dist(a, b) -> int:
    return sum(abs(p - q) for p, q in zip(a, b))


def rgb(c) -> tuple:
    t = c.get_truecolor()
    return (t.red, t.green, t.blue)


def dash_with(style, **kw):
    dash = busy_dash(**kw)
    dash.a.messages = style
    return dash


class Setting(unittest.TestCase):
    def test_its_values_in_order_rise_by_default_in_the_motion_section(self):
        row = [r for r in d.SETTINGS if r[0] == "messages"]
        self.assertEqual([r[1] for r in row], ["Messages"])
        self.assertEqual(d.SETTING_SECTION["messages"], "Motion")
        self.assertEqual(d.PREF_DEFAULTS["messages"], "rise")
        dash = busy_dash()
        self.assertEqual(dash.setting_choices("messages"), ["rise", "toast", "marquee", "keys"])
        self.assertEqual(dash.setting_value("messages"), "rise")
        self.assertEqual(dash.messages_style(), "rise")
        dash.change_setting("messages", 1)
        self.assertEqual(dash.setting_value("messages"), "toast")

    def test_it_is_saved_and_an_unknown_saved_value_falls_back_to_rise(self):
        self.assertIn("messages", d.SIGNAL_PREFS)
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            p.write_text(json.dumps({"messages": "marquee"}))
            self.assertEqual(d.load_prefs(p).get("messages"), "marquee")
            p.write_text(json.dumps({"messages": "sparkle"}))
            saved = d.load_prefs(p)
            self.assertNotIn("messages", saved)
            a = argparse.Namespace()
            d.resolve_prefs(a, saved)
            self.assertEqual(a.messages, "rise")
        dash = dash_with("sparkle")
        self.assertEqual(dash.messages_style(), "rise")


class Rise(unittest.TestCase):
    def test_it_starts_just_above_the_window_list_in_the_middle_and_moves_up(self):
        dash = dash_with("rise")
        ys = []
        for age in (0.0, 0.5, 1.0, 2.0):
            say(dash, SAID, age)
            rows = draw(dash)
            got = where(rows, SAID)
            self.assertIsNotNone(got, age)
            ys.append(got[1])
            self.assertEqual(got[0], (W - len(SAID) - 2) // 2 + 1, age)   # centered, its strip one space wider each side
            self.assertNotIn(SAID, text(rows[H - 2]))                    # never on the keys row
            self.assertIn("message", dash.animator().drawn)               # the tick runs while it moves
        self.assertIn("main session", text(rows[H - 3]))                  # the window list
        self.assertEqual(ys[0], H - 4)                                    # the row just above it
        self.assertEqual(ys, sorted(ys, reverse=True))
        self.assertEqual(ys[-1], H - 4 - m.RISE_ROWS)

    def test_it_fades_toward_the_background_in_truecolor_and_is_gone_before_its_end(self):
        dash = dash_with("rise")
        bg = m.rgb(dash.th["bg"])
        seen = []
        for age in (0.0, 1.5, 2.5):
            say(dash, SAID, age)
            rows = draw(dash)
            x, y = where(rows, SAID)
            st = style_at(rows[y], x)
            self.assertTrue(st.bold)
            seen.append(dist(rgb(st.bgcolor), bg))
        self.assertEqual(seen, sorted(seen, reverse=True))
        self.assertGreater(seen[0], 2 * seen[-1])
        say(dash, SAID, 2.95)
        self.assertIsNone(where(draw(dash), SAID))

    def test_the_solid_themes_rise_in_reverse_video_without_fading(self):
        for theme in ("mono", "terminal"):
            dash = dash_with("rise", theme=theme)
            got = []
            for age in (0.0, 1.0, 2.5):
                say(dash, SAID, age)
                rows = draw(dash)
                x, y = where(rows, SAID)
                st = style_at(rows[y], x)
                self.assertTrue(st.reverse and st.bold, theme)
                got.append((y, st))
            self.assertEqual(len({st for _, st in got}), 1, theme)      # never faded
            self.assertLess(got[-1][0], got[0][0], theme)               # it rises

    def test_motion_off_or_reduced_or_a_once_frame_shows_it_still(self):
        for how in ("off", "reduced", "once"):
            dash = dash_with("rise", motion="full" if how == "once" else how)
            if how == "once":
                dash.a.animate = False
            got = set()
            for age in (0.0, 1.5, 2.9):
                say(dash, SAID, age)
                rows = draw(dash)
                x, y = where(rows, SAID)
                got.add((x, y, style_at(rows[y], x)))
                self.assertNotIn("message", dash.animator().drawn, how)
            self.assertEqual(len(got), 1, how)
            self.assertEqual(got.pop()[1], H - 4, how)
            say(dash, SAID, 3.1)
            self.assertIsNone(where(draw(dash), SAID), how)

    def test_a_long_lived_message_stands_still_until_its_last_seconds_and_the_tick_stops_when_it_is_gone(self):
        dash = idle_dash()
        dash.interval = 10.0
        draw(dash)
        self.assertIsNone(dash.frame_tick())                              # nothing else moves
        say(dash, SAID, 1.0, life=8.0)
        rows = draw(dash)
        self.assertEqual(where(rows, SAID)[1], H - 4)
        self.assertIsNone(dash.frame_tick())
        now = time.time()
        self.assertAlmostEqual(d.next_wait(dash, now - 1, now), 8.0 - m.RISE_SECS - 1.0, delta=0.1)   # wakes to rise
        say(dash, SAID, 6.0, life=8.0)
        draw(dash)
        self.assertAlmostEqual(dash.frame_tick(), 1 / dash.animator().fps(dash.fps_setting()))
        say(dash, SAID, 8.5, life=8.0)
        draw(dash)
        self.assertIsNone(dash.frame_tick())

    def test_a_new_message_replaces_the_one_showing_and_starts_over(self):
        dash = dash_with("rise")
        say(dash, SAID, 2.0)
        self.assertLess(where(draw(dash), SAID)[1], H - 4)
        dash.flash("maximized")
        rows = draw(dash)
        self.assertIsNone(where(rows, SAID))
        self.assertEqual(where(rows, "maximized")[1], H - 4)


class Toast(unittest.TestCase):
    def test_a_rounded_box_at_the_workspace_bottom_right_that_stays_put_and_fades_at_its_end(self):
        dash = dash_with("toast")
        bg = m.rgb(dash.th["bg"])
        seen = []
        for age in (0.0, 1.5, 2.8):
            say(dash, SAID, age)
            rows = draw(dash)
            x, y = where(rows, SAID)
            self.assertEqual(y, H - 6, age)                                # inside the windows: its bottom line just
            self.assertEqual(x + len(SAID) + 1, W - 3, age)               # above theirs; its right side one column in
            self.assertEqual(cells(rows[H - 7], x - 2, x + len(SAID) + 2), "╭" + "─" * (len(SAID) + 2) + "╮")
            self.assertEqual(cells(rows[H - 5], x - 2, x + len(SAID) + 2), "╰" + "─" * (len(SAID) + 2) + "╯")
            self.assertEqual(cells(rows[H - 4], x - 2, x + len(SAID) + 2), cells(draw_plain(dash)[H - 4], x - 2, x + len(SAID) + 2))
            self.assertNotIn(SAID, text(rows[H - 2]))
            seen.append(dist(rgb(style_at(rows[y], x).color), bg))
        self.assertEqual(seen[0], seen[1])                                # still and solid ...
        self.assertLess(seen[2], seen[1] / 2)                             # ... until its last half second

    def test_ascii_corners_and_no_fade_in_mono(self):
        dash = dash_with("toast", theme="mono", icons="ascii")
        styles = set()
        for age in (0.0, 2.8):
            say(dash, SAID, age)
            rows = draw(dash)
            x, y = where(rows, SAID)
            self.assertEqual(cells(rows[y - 1], x - 2, x - 1), "+")
            styles.add(style_at(rows[y], x))
        self.assertEqual(len(styles), 1)


class Marquee(unittest.TestCase):
    def test_it_crosses_the_status_line_once_then_the_line_is_as_before(self):
        dash = dash_with("marquee")
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(frozen())
        before = draw(dash)[H - 1]
        xs = []
        for age in (0.3, 1.0, 1.5, 2.0, 2.6):
            say(dash, SAID, age)
            rows = draw(dash)
            got = where(rows, SAID)
            self.assertIsNotNone(got, age)
            self.assertEqual(got[1], H - 1, age)                          # on the status line (the frame's bottom row)
            self.assertTrue(style_at(rows[H - 1], got[0]).bold)
            xs.append(got[0])
        self.assertEqual(xs, sorted(xs, reverse=True))
        self.assertEqual(len(set(xs)), len(xs))
        self.assertLess(abs(xs[2] - (W - len(SAID)) // 2), 4)              # the middle of its life: the middle of the line
        say(dash, SAID, 2.97)
        self.assertNotIn(SAID, text(draw(dash)[H - 1]))                   # out past the left end
        say(dash, SAID, 3.1)
        self.assertEqual(draw(dash)[H - 1], before)                       # gone: the status line as before

    def test_motion_off_shows_it_still_at_the_status_lines_start(self):
        dash = dash_with("marquee", motion="off")
        for age in (0.0, 1.5, 2.9):
            say(dash, SAID, age)
            self.assertEqual(where(draw(dash), SAID), (3, H - 1), age)


class Keys(unittest.TestCase):
    def test_keys_draws_the_note_ahead_of_the_key_hints_and_nothing_else_changes(self):
        dash = dash_with("keys", motion="off")   # (nothing else changes from frame to frame)
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(frozen())
        plain = draw(dash)
        say(dash, SAID, 1.0)
        rows = draw(dash)
        self.assertTrue(text(rows[H - 2]).startswith("│ " + SAID + "  "))
        st = style_at(rows[H - 2], 2)
        self.assertTrue(st.reverse)
        self.assertEqual(rows[:H - 2] + rows[H - 1:], plain[:H - 2] + plain[H - 1:])
        self.assertEqual(dash.render(W, H, fresh=False).marks, [])


class Every(unittest.TestCase):
    def test_a_long_message_is_cut_with_an_ellipsis_to_the_frame_at_any_width(self):
        for style in ("rise", "toast", "marquee"):
            for w, h in ((160, 45), (78, 24), (46, 24)):
                dash = dash_with(style, motion="off")
                say(dash, LONG, 1.0)
                rows = draw(dash, w, h)
                self.assertEqual({cell_len(text(r)) for r in rows}, {w}, (style, w))
                fr = dash.render(w, h, fresh=False)
                self.assertTrue(fr.marks, (style, w))
                for x, _y, t, lo, hi in fr.marks:
                    self.assertGreaterEqual(x, lo)
                    self.assertLessEqual(x + t.cell_len, hi, (style, w))
                hit = [r for r in rows if "…" in text(r) and "/a/very" in text(r)]
                self.assertTrue(hit, (style, w))

    def test_a_click_on_the_message_reaches_what_is_under_it(self):
        wide = "a message wide enough to reach over the boxes at the left: " + SAID   # (the deploys box has no clicks)
        for style, age, said in (("rise", 1.0, SAID), ("toast", 1.0, wide), ("marquee", 1.5, SAID)):
            dash = dash_with(style, motion="off" if style == "marquee" else "full")
            dash.a.mouse, dash.a.mouse_tty = True, True
            say(dash, said, 99, life=1)                                    # (gone)
            plain = draw(dash)
            say(dash, said, age)
            rows = draw(dash)
            x0, y0 = where(rows, said)
            hits = 0
            for y in (y0 - 1, y0, y0 + 1) if style == "toast" else (y0,):   # (a toast: its lines too)
                for x in range(x0 - 2, x0 + len(said) + 2):
                    got, want = d.hit_at(rows, x, y), d.hit_at(plain, x, y)
                    self.assertEqual(got, want, (style, x, y))
                    hits += bool(want)
            if style != "marquee":   # (the status line has no click targets: there it only must not add one)
                self.assertGreater(hits, 0, style)

    def test_it_never_moves_or_resizes_a_window(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(frozen())
        for style in ("rise", "toast", "marquee"):
            dash = dash_with(style, motion="off")   # (nothing else changes from frame to frame)
            plain = draw(dash)
            say(dash, SAID, 1.0)
            fr = dash.render(W, H, fresh=False)
            rows = draw(dash)
            covered = {(x + k, y) for x, y, t, lo, hi in fr.marks for k in range(t.cell_len)}
            for y in range(H):
                a, b = text(rows[y]), text(plain[y])
                for x in range(W):
                    if (x, y) not in covered:
                        self.assertEqual(style_at(rows[y], x), style_at(plain[y], x), (style, x, y))
                if not any(cy == y for _, cy in covered):
                    self.assertEqual(a, b, (style, y))


if __name__ == "__main__":
    unittest.main()
