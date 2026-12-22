"""The title name: "spyrig" appears at a random place on the title bar's own line, comes in with an entrance, loops,
leaves with an exit, hides for up to 2 minutes, and comes back elsewhere with a different entrance (the backlog story
_bmad-output/backlog/story-spyrig-name-animates-along-the-title-bar.md, REQ-01 to REQ-19)."""
import random, statistics, sys, time, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
from spyrig import motion as m
from test_motion import busy_dash, idle_dash, frame

WORD = m.TITLE_NAME
TITLE = "Refactor the rate limiter so every route shares one token bucket"


def clock(seed=1, start=1000.0):
    """A title name on a fake clock, at its first appearance."""
    tn = m.TitleName(random.Random(seed))
    tn.advance(start)
    while not tn.shown():
        tn.advance(tn.end)
    return tn


def cycles(seed, count):
    """(phase, effect, start, end, place) for each phase of `count` appearances."""
    tn, out = clock(seed), []
    while len([p for p in out if p[0] == "enter"]) < count:
        out.append((tn.phase, tn.effect, tn.start, tn.end, tn.place))
        tn.advance(tn.end)
    return out


def drawn(cells):
    return "".join(c[0] if c else "-" for c in cells) if cells is not None else None


def dash_at(width_title=TITLE, mouse=True, **kw):
    """busy_dash with a session title and the frame's buttons, the name on screen from now (a new seed each)."""
    dash = busy_dash(**kw)
    dash.a.mouse = dash.a.mouse_tty = mouse
    dash.session_title = lambda limit=48: width_title[:limit]
    tn = dash.animator().title
    tn.rng.seed(4)
    now = time.time()
    tn.appear_at(now, now)
    return dash, now


def top_row(dash, now, width=160, color=None):
    with unittest.mock.patch("time.time", return_value=now):
        return frame(dash, width=width, color=color).export_text().splitlines()[0]


class Cycle(unittest.TestCase):
    def test_each_phase_lasts_as_the_owner_set(self):   # REQ-14 to REQ-17
        spans = {"enter": m.TITLE_ENTER, "loop": m.TITLE_LOOP, "exit": m.TITLE_EXIT, "hidden": (0.0, 120.0)}
        order = ("enter", "loop", "exit", "hidden")
        for seed in range(20):
            got = cycles(seed, 6)
            for k, (phase, _e, start, end, _p) in enumerate(got):
                lo, hi = spans[phase]
                self.assertTrue(lo <= end - start <= hi, (seed, phase, end - start))
                if k:
                    self.assertEqual(order.index(phase), (order.index(got[k - 1][0]) + 1) % 4)
                    self.assertAlmostEqual(start, got[k - 1][3])

    def test_the_first_appearance_comes_soon(self):
        tn = m.TitleName(random.Random(2))
        tn.advance(50.0)
        self.assertEqual(tn.phase, "hidden")
        self.assertTrue(m.TITLE_FIRST[0] <= tn.end - 50.0 <= m.TITLE_FIRST[1])

    def test_each_appearance_has_a_new_entrance_and_a_new_place(self):   # REQ-03, REQ-07
        for seed in range(20):
            enters = [(e, p) for phase, e, _s, _t, p in cycles(seed, 12) if phase == "enter"]
            for (e0, p0), (e1, p1) in zip(enters, enters[1:]):
                self.assertNotEqual(e0, e1)
                self.assertGreaterEqual(abs(p1 - p0), m.TITLE_MOVE - 1e-9)
            self.assertGreater(len({e for e, _ in enters}), 1)

    def test_a_held_clock_keeps_the_name_where_it_was(self):
        tn = clock()
        before, phase = drawn(tn.cells(80, tn.start + 1.0)), (tn.phase, tn.start, tn.end)
        tn.advance(tn.start + 1.0)
        tn.advance(tn.start + 31.0, running=False)                    # 30 s unfocused or paused
        self.assertEqual(drawn(tn.cells(80, tn.start + 1.0)), before)
        self.assertEqual(tn.phase, phase[0])
        self.assertAlmostEqual(tn.end - tn.start, phase[2] - phase[1])

    def test_a_long_gap_starts_over_hidden(self):
        tn = clock()
        tn.advance(tn.end + 10 * m.TITLE_CATCH_UP)
        self.assertEqual(tn.phase, "hidden")


class Cells(unittest.TestCase):
    def test_letters_come_in_loop_and_go(self):   # REQ-02, REQ-04, REQ-05, REQ-06
        for seed in range(12):
            tn, n = clock(seed), 60
            first = drawn(tn.cells(n, tn.start))
            self.assertLess(sum(ch.isalpha() for ch in first), len(WORD), (tn.effect, first))
            tn.advance(tn.end)
            self.assertEqual(tn.phase, "loop")
            loop = drawn(tn.cells(n, tn.start))
            self.assertEqual(sum(ch.isalpha() for ch in loop), len(WORD), (tn.effect, loop))
            self.assertEqual(loop.replace("-", "").lower(), WORD)
            tn.advance(tn.end)
            self.assertEqual(tn.phase, "exit")
            last = drawn(tn.cells(n, tn.end - 0.01))
            self.assertLess(sum(ch.isalpha() for ch in last), len(WORD), (tn.effect, last))
            tn.advance(tn.end)
            self.assertIsNone(tn.cells(n, tn.start))

    def test_every_effect_stays_inside_its_margins(self):   # REQ-08
        for name, phase, effects in (("enter", "enter", m.TITLE_ENTRANCES), ("loop", "loop", m.TITLE_LOOPS),
                                     ("exit", "exit", m.TITLE_EXITS)):
            for e in effects:
                for n in (6 + 2 * m.TITLE_MARGIN, 12, 40):
                    for place in (0.0, 0.5, 1.0):
                        tn = clock()
                        tn.phase, tn.effect, tn.place, tn.start, tn.end = phase, e, place, 0.0, 3.0
                        for k in range(int(3.0 / 0.05)):
                            cells = tn.cells(n, k * 0.05)
                            self.assertEqual(len(cells), n)
                            used = [i for i, c in enumerate(cells) if c]
                            if used:
                                self.assertGreaterEqual(min(used), m.TITLE_MARGIN, (e, n, place))
                                self.assertLess(max(used), n - m.TITLE_MARGIN, (e, n, place))

    def test_every_effect_by_name_starts_ends_and_keeps_the_flash_limit(self):   # REQ-02, REQ-06, REQ-12, INV-20
        for phase, effects in (("enter", m.TITLE_ENTRANCES), ("loop", m.TITLE_LOOPS), ("exit", m.TITLE_EXITS)):
            for e in effects:
                tn, n, end = clock(3), 40, 9 * m.TITLE_STEP
                tn.phase, tn.effect, tn.place, tn.start, tn.end = phase, e, 0.5, 0.0, end
                frames = [drawn(tn.cells(n, k * 0.02)) for k in range(int(end / 0.02))]
                letters = [sum(ch.isalpha() for ch in f) for f in frames]
                if phase == "enter":
                    self.assertLess(letters[0], len(WORD), (e, frames[0]))
                    self.assertEqual(frames[-1].replace("-", "").strip("[]"), WORD, (e, frames[-1]))
                elif phase == "exit":
                    self.assertGreaterEqual(letters[0], len(WORD) - 1, (e, frames[0]))   # dissolve: one already going
                    self.assertEqual(letters[-1], 0, (e, frames[-1]))
                else:
                    self.assertTrue(all(c >= len(WORD) - 1 for c in letters), e)   # marquee: one letter in its gap
                changes = [k * 0.02 for k in range(1, len(frames)) if frames[k] != frames[k - 1]]
                for i, t in enumerate(changes):
                    self.assertLessEqual(len([x for x in changes[i:] if x - t < 1.0]), 3, (e, changes))

    def test_brackets_and_spinners_show(self):
        tn = clock(3)
        tn.phase, tn.effect, tn.place, tn.start, tn.end = "enter", "brackets", 0.5, 0.0, 3.0
        self.assertIn("[]", drawn(tn.cells(40, 0.0)))
        tn.effect = "spin"
        self.assertTrue(set(drawn(tn.cells(40, 0.0)).replace("-", "")) <= set(m.TITLE_SPIN))

    def test_no_room_skips_it(self):   # REQ-09
        tn = clock()
        self.assertIsNone(tn.cells(len(WORD) + 2 * m.TITLE_MARGIN - 1, tn.start + 1))
        self.assertIsNotNone(tn.cells(len(WORD) + 2 * m.TITLE_MARGIN, tn.start + 1))

    def test_no_cell_changes_more_than_3_times_a_second(self):   # REQ-12, INV-20
        for seed in range(10):
            tn, n, dt = clock(seed), 40, 0.02
            t0 = tn.start
            changes: dict[int, list[float]] = {}
            prev = tn.cells(n, t0)
            t = t0
            while tn.shown() or t < t0 + 1:
                t += dt
                tn.advance(t)
                cur = tn.cells(n, t) or [None] * n
                for i, (a, b) in enumerate(zip(prev or [None] * n, cur)):
                    if a != b:
                        changes.setdefault(i, []).append(t)
                prev = cur
                if not tn.shown():
                    break
            for i, ts in changes.items():
                for k in range(len(ts)):
                    inside = [x for x in ts[k:] if x - ts[k] < 1.0]
                    self.assertLessEqual(len(inside), 3, (seed, i))


class OnScreen(unittest.TestCase):
    def test_the_name_shows_on_the_title_bar_between_the_project_and_the_title(self):   # REQ-01
        dash, now = dash_at()
        row = top_row(dash, now + 3.5)                                # into the loop
        self.assertIn(WORD, row.lower().replace("─", ""))
        self.assertLess(row.index("tmp"), row.lower().find("s"))

    def test_it_never_covers_text(self):   # REQ-08, REQ-09
        for width in (160, 78, 46):
            for mouse in (True, False):
                dash, now = dash_at(mouse=mouse)
                tn = dash.animator().title
                with unittest.mock.patch.object(dash, "title_name_fill", return_value=None):
                    plain = top_row(dash, now + 3.5, width)
                for dt in (0.4, 1.5, 2.5, 3.5, 5.0, 7.0, 9.0):
                    row = top_row(dash, now + dt, width)
                    self.assertEqual(len(row), len(plain), (width, dt))
                    for a, b in zip(plain, row):
                        if a != b:
                            self.assertIn(a, "─-", (width, mouse, dt, plain, row))
                tn.appear_at(now, now)

    def test_a_long_title_at_46_columns_leaves_no_room(self):   # REQ-09
        dash, now = dash_at(width_title="x" * 30)
        row = top_row(dash, now + 3.5, 46)
        self.assertNotIn("spy", row.lower())

    def test_solid_color_themes_still_show_it(self):   # REQ-11
        for theme in ("mono", "terminal"):
            dash, now = dash_at(theme=theme, truecolor=False)
            row = top_row(dash, now + 3.5, color="standard")
            self.assertIn(WORD, row.lower().replace("─", "").replace("-", ""), theme)

    def test_motion_not_full_and_the_row_off_draw_nothing(self):   # REQ-10, REQ-19, INV-14
        for kw, attr in ((dict(motion="reduced"), None), (dict(motion="off"), None), ({}, "anim_title")):
            dash, now = dash_at(**kw)
            if attr:
                setattr(dash.a, attr, False)
            row = top_row(dash, now + 3.5)
            self.assertNotIn("spy", row.lower(), kw)
            self.assertIsNone(dash.title_due())
            self.assertNotIn("title", dash.animator().drawn)


class Tick(unittest.TestCase):
    def test_hidden_it_adds_no_tick_and_wakes_the_loop_when_due(self):
        dash = idle_dash()
        frame(dash)
        self.assertIsNone(dash.frame_tick())                          # nothing moves: no tick
        due = dash.title_due()
        self.assertIsNotNone(due)
        self.assertLessEqual(due, m.TITLE_FIRST[1])
        self.assertLessEqual(d.next_wait(dash, time.time(), time.time()), due + 0.01)

    def test_shown_alone_it_ticks_at_its_steps(self):
        dash = idle_dash()
        tn = dash.animator().title
        now = time.time()
        tn.appear_at(now, now)
        with unittest.mock.patch("time.time", return_value=now + 0.5):
            frame(dash)
        self.assertEqual(dash.animator().drawn, {"title"})
        self.assertLessEqual(dash.frame_tick(), m.TITLE_STEP)
        self.assertGreaterEqual(dash.frame_tick(), 0.05)
        self.assertIsNone(dash.title_due())                           # the tick has it

    def test_unfocused_it_holds(self):
        dash, now = dash_at()
        dash.a.anim_unfocused = False
        dash.animator().focused = False
        self.assertIsNone(dash.title_due())
        first = top_row(dash, now + 1.0)
        self.assertEqual(top_row(dash, now + 30.0), first)            # the clock held: the same frame

    def test_frame_time_stays_in_the_passable_band(self):   # REQ-13 (OKR-2): a loose local check; the bench is the gate
        dash, now = dash_at()
        frame(dash)
        took = []
        for k in range(40):
            t0 = time.perf_counter()
            top_row(dash, now + 0.5 + k * 0.1)
            took.append(time.perf_counter() - t0)
        self.assertLess(statistics.median(took), m.FRAME_BUDGET)


class Setting(unittest.TestCase):
    def test_the_row_is_on_by_default_in_motion_and_saved(self):   # REQ-18
        keys = [k for k, *_ in d.SETTINGS]
        self.assertIn("title", keys)
        self.assertTrue(d.PREF_DEFAULTS["anim_title"])
        self.assertEqual(d.PREF_DEFAULTS["title_every"], "often")
        self.assertEqual(d.SETTING_SECTION["title"], "Motion")
        dash = busy_dash()
        self.assertEqual(dash.setting_choices("title"), ["off", "often", "sometimes", "rarely"])
        self.assertEqual(dash.setting_value("title"), "often")

    def test_the_row_sets_how_often_and_off(self):
        dash = busy_dash()
        with unittest.mock.patch.object(dash, "remember"):
            for v in ("rarely", "sometimes", "off", "often"):
                dash.apply_setting("title", v)
                self.assertEqual(dash.setting_value("title"), v)
                self.assertEqual(dash.anim_on("anim_title"), v != "off" and dash.anim_on("anim_spinner"))
            dash.apply_setting("title", "off")
            self.assertEqual(dash.a.title_every, "often")   # off keeps how often for when it is on again

    def test_each_frequency_hides_within_its_range(self):
        for name, (lo, hi) in m.TITLE_EVERY.items():
            tn = clock(3)
            tn.every((lo, hi), tn.start)
            for _ in range(30):
                while tn.shown():
                    tn.advance(tn.end)
                self.assertTrue(lo <= tn.end - tn.start <= hi, (name, tn.end - tn.start))
                tn.advance(tn.end)

    def test_a_shorter_setting_cuts_a_long_wait(self):
        tn = m.TitleName(random.Random(4))
        tn.every(m.TITLE_EVERY["rarely"], 0.0)
        tn.advance(0.0)
        tn.phase, tn.end = "hidden", 110.0
        tn.every(m.TITLE_EVERY["often"], 0.0)
        self.assertLessEqual(tn.end, m.TITLE_EVERY["often"][1])


if __name__ == "__main__":
    unittest.main()
