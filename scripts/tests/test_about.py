"""The about screen (A, Help > About spyrig): a boot log types itself out with this run's figures, then the big logo
takes the screen with the version, license, repo and figures under it; animated with Motion full, still otherwise; any
key or click returns (_bmad-output/plan-about-screen.md, rows A1 to A6)."""
import re, statistics, sys, time, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
from spyrig import about as ab, common, motion as m
from test_motion import busy_dash, frame

REPO = "github.com/mscottx88/spyrig"


def opened(**kw):
    dash = busy_dash(**kw)
    dash.key("A")
    return dash


def at(dash, t, w=160, h=45, color=None):
    """The screen's text `t` seconds after the about screen opened."""
    t0 = dash.animator().about.start
    with unittest.mock.patch.object(d.time, "time", lambda: t0 + t):
        return frame(dash, w, h, color).export_text()


def settled():
    """Seconds into the about screen when the logo has settled and the info is typed (Motion full)."""
    boot, _ = opened().about_text()
    return ab.About(0.0)._boot(boot)[1] + ab.ABOUT_STEP * (ab.ABOUT_ASSEMBLE + 1) + 1.0


class Opens(unittest.TestCase):
    def test_a_plays_the_boot_then_the_big_logo(self):   # A1
        dash = opened()
        early = at(dash, 0.4)
        self.assertIn(f"spyrig {d.plugin_version()} starting", early)
        self.assertIn("[ ok ]", at(dash, 1.0))
        self.assertNotIn(REPO, early)
        late = at(dash, settled())
        self.assertIn("██████", late)
        for text in (REPO, f"v{d.plugin_version()}", "MIT License", "python", "rich", "processes", "agents", "up "):
            self.assertIn(text, late)
        self.assertNotIn("starting", late)   # the boot log cleared: the logo has the screen

    def test_it_keeps_moving_and_the_tick_runs_while_it_shows(self):   # A1
        dash = opened()
        at(dash, settled())
        self.assertIn("about", dash.animator().drawn)
        self.assertIsNotNone(dash.frame_tick())

    def test_the_help_menu_opens_it(self):
        dash = busy_dash()
        helps = next(mn for mn in dash.menus() if mn.title == "&Help").items
        about = next(i for i in helps if not i.sep and i.label.replace("&", "").startswith("About spyrig"))
        self.assertEqual(about.key, "A")
        dash.menu_do(about.action)
        self.assertIsNotNone(dash.animator().about)

    def test_the_version_comes_from_the_manifest(self):   # A5
        self.assertEqual(d.plugin_version(), __import__("json").loads(
            (HERE.parent / ".claude-plugin" / "plugin.json").read_text())["version"])
        with unittest.mock.patch.object(common, "_MANIFEST", []), \
                unittest.mock.patch.object(common.Path, "read_text", side_effect=OSError):
            self.assertEqual(common.plugin_version(), "?")


class StillAndClose(unittest.TestCase):
    def test_reduced_and_off_show_the_finished_screen_still(self):   # A2, INV-14
        for motion in ("reduced", "off"):
            dash = opened(motion=motion)
            text = at(dash, 0.0)
            self.assertIn("██████", text, motion)
            self.assertIn(REPO, text, motion)
            self.assertNotIn("about", dash.animator().drawn, motion)
            uptime = lambda x: re.sub(r"up \d+[hm] \d+[ms]", "up", x)   # a figure, redrawn at a refresh: no motion
            self.assertEqual(uptime(text), uptime(at(dash, 7.3)), motion)

    def test_any_key_closes_it_and_does_nothing_else(self):   # A3
        dash = opened()
        theme = dash.theme
        dash.key("t")
        self.assertIsNone(dash.animator().about)
        self.assertEqual(dash.theme, theme)
        frame(dash)
        self.assertNotIn("about", dash.animator().drawn)

    def test_a_click_closes_it(self):   # A3
        dash = opened()
        dash.key(d.Mouse("press", 10, 10))
        self.assertIsNone(dash.animator().about)


class Fits(unittest.TestCase):
    def test_a_small_screen_drops_the_logo_and_cuts_long_lines(self):   # A4
        dash = opened()
        text = at(dash, settled(), 50, 14)
        self.assertNotIn("██", text)
        self.assertIn("S P Y R I G", text)
        self.assertIn("…", text)
        self.assertTrue(all(len(row) <= 50 for row in text.splitlines()))
        for w, h in ((8, 4), (3, 2), (60, 20), (59, 19)):
            at(dash, 0.5, w, h)
            at(dash, settled(), w, h)

    def test_solid_themes_and_ascii_icons_still_show_it(self):   # A6
        for theme, icons in (("mono", "ascii"), ("terminal", "symbols"), ("mono", "emoji")):
            dash = opened(theme=theme, icons=icons, truecolor=False)
            text = at(dash, settled())
            self.assertIn(REPO, text, theme)
            if icons == "ascii":
                self.assertIn("######", text)
                self.assertNotIn("█", text)
            else:
                self.assertIn("██████", text)


class Limits(unittest.TestCase):
    def changes(self, look, ascii_only=False, w=100, h=30):
        """Each inner cell's change times over the boot and two lights across the logo."""
        boot, info = opened().about_text()
        a, prev, out = ab.About(0.0), None, {}
        end = settled() + 2 * ab.ABOUT_SWEEP
        k = 0
        while k * 0.02 < end:
            t = k * 0.02
            rows = a.lines(w, h, look, boot, info, t, True, ascii_only)
            cells = [[(seg.text, seg.style) for seg in row] for row in rows]
            flat = []
            for row in cells:
                line = []
                for text, st in row:
                    line.extend((ch, st) for ch in text)
                flat.append(line)
            if prev is not None:
                for y in range(1, h - 1):   # the frame's comet laps as the screensaver's does
                    for x in range(1, w - 1):
                        if flat[y][x] != prev[y][x]:
                            out.setdefault((y, x), []).append(t)
            prev, k = flat, k + 1
        return out

    def test_no_cell_changes_more_than_3_times_a_second(self):   # INV-20
        th = d.THEMES["phosphor"]
        for look, ascii_only in ((ab.AboutLook(m.palette("phosphor", th), th), False),
                                 (ab.AboutLook(None, d.THEMES["mono"]), True)):
            for cell, ts in self.changes(look, ascii_only).items():
                for i, t in enumerate(ts):
                    self.assertLessEqual(len([x for x in ts[i:] if x - t < 1.0]), 3, (cell, ts))

    def test_frame_time_stays_in_the_passable_band(self):   # INV-22: a loose local check; the bench is the gate
        dash = opened()
        t0 = dash.animator().about.start
        took = []
        for k in range(40):
            with unittest.mock.patch.object(d.time, "time", lambda: t0 + k * 0.2):
                s = time.perf_counter()
                frame(dash)
                took.append(time.perf_counter() - s)
        self.assertLess(statistics.median(took), m.FRAME_BUDGET)


if __name__ == "__main__":
    unittest.main()
