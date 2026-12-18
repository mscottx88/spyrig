"""The "Resource limits" setting: capped (default) keeps today's caps, uncapped lifts them."""
import argparse, json, sys, tempfile, time, unittest, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from spyrig import motion as m
from test_dashboard import _settings_dash


def steps_file(folder: Path, n: int) -> Path:
    """A transcript of n assistant replies, each its own step."""
    p = folder / "t.jsonl"
    rows = [{"type": "assistant", "timestamp": f"2026-12-01T10:{k // 60 % 60:02d}:{k % 60:02d}Z",
             "message": {"role": "assistant", "content": [{"type": "text", "text": f"reply number {k}"}]}} for k in range(n)]
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return p


class Limits(unittest.TestCase):
    def setUp(self):
        d.set_limits("capped")
        self.addCleanup(d.set_limits, "capped")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    # -- the animation safety net and the frame rate --
    def test_the_safety_net_degrades_capped_and_never_uncapped(self):
        for uncapped, want in ((False, ["halve", "reduce"]), (True, [])):
            with self.subTest(uncapped=uncapped):
                an = m.Animator()
                an.uncapped = uncapped
                got = []
                for k in range(200):                          # 0.1 s frames for 20 s: far over the 40 ms budget
                    r = an.record(0.1, 1000.0 + k * 0.1)
                    if r:
                        got.append(r)
                self.assertEqual(got, want)

    def test_60_and_120_fps_are_choices_and_uncapped_ticks_at_them_with_no_halving_or_saver_cap(self):
        self.assertEqual(m.FPS_CHOICES[-2:], (60, 120))
        an = m.Animator()
        self.assertEqual(an.fps(120), 120.0)                  # listed: not the default's 20
        self.assertEqual(an.fps(120, saver=True), m.SAVER_FPS)
        an.stage = 1
        self.assertEqual(an.fps(60), 30.0)                    # capped: the safety net's halving holds
        an.uncapped = True
        self.assertEqual((an.fps(60), an.fps(120, saver=True)), (60.0, 120.0))
        dash = _settings_dash(limits="uncapped", fps=120, motion="full")
        dash.a.animate = True
        an = dash.animator()
        an.drawn = {"spinner"}
        self.assertAlmostEqual(dash.frame_tick(), 1 / 120)

    def test_slow_frames_never_reduce_motion_uncapped(self):
        for limits, motion in (("capped", "reduced"), ("uncapped", "full")):
            with self.subTest(limits=limits):
                dash = _settings_dash(limits=limits, motion="full")
                clock = [1000.0]
                with unittest.mock.patch.object(d.time, "time", lambda: clock[0]):
                    for _ in range(200):
                        clock[0] += 0.1
                        dash.frame_took(0.1)
                self.assertEqual(dash.a.motion, motion)

    # -- the refresh --
    def test_sub_second_refresh_only_uncapped_and_capping_raises_it(self):
        dash = _settings_dash()
        self.assertNotIn(0.5, dash.setting_choices("interval"))
        dash.interval = 1
        dash.key("}"); self.assertEqual(dash.interval, 1)      # capped: 1 s is the fastest
        dash.change_setting("limits", 1)
        self.assertEqual(dash.a.limits, "uncapped")
        self.assertEqual(dash.setting_choices("interval")[:2], [0.25, 0.5])
        dash.key("}"); self.assertEqual(dash.interval, 0.5)
        dash.key("}"); self.assertEqual(dash.interval, 0.25)
        self.assertEqual(dash.setting_text("interval", 0.25), "0.25 s")
        dash.change_setting("limits", 1)                        # capped again
        self.assertEqual(dash.interval, 1)
        p = self.dir / "prefs.json"
        p.write_text(json.dumps({"interval": 0.5, "limits": "uncapped"}))
        self.assertEqual(d.load_prefs(p), {"interval": 0.5, "limits": "uncapped"})
        p.write_text(json.dumps({"interval": 0.3, "limits": "lots"}))
        self.assertEqual(d.load_prefs(p), {})

    # -- the line caps --
    def test_a_box_keeps_300_lines_capped_and_every_line_uncapped(self):
        log = self.dir / "x.log"
        log.write_text("".join(f"line {k}\n" for k in range(1000)))
        for mode, want in (("capped", 300), ("uncapped", 1000)):
            with self.subTest(mode=mode):
                d.set_limits(mode)
                t = d.LogTail(log); t.poll()
                self.assertEqual((len(t.lines), t.lines[-1]), (want, "line 999"))
                tr = d.Transcript(steps_file(self.dir, 400)); tr.poll()
                self.assertEqual(len(tr.steps), {"capped": 300, "uncapped": 400}[mode])

    def test_the_viewer_and_the_token_count_have_no_cap_uncapped(self):
        log = self.dir / "v.log"
        log.write_text("".join(f"line {k}\n" for k in range(100)))
        big = steps_file(self.dir, 50)
        with unittest.mock.patch.object(d, "VIEW_KEEP", 40), unittest.mock.patch.object(d.Usage, "CHUNK", 64):
            for mode, lines, caught_up in (("capped", 40, False), ("uncapped", 100, True)):
                with self.subTest(mode=mode):
                    d.set_limits(mode)
                    v = d.FileView(log); v.poll()
                    self.assertEqual(len(v.lines), lines)
                    u = d.Usage(big); u.poll()
                    self.assertEqual(u.caught_up, caught_up)    # capped: 64 bytes a poll; uncapped: the whole file

    def test_info_lists_every_task_uncapped(self):
        from test_icons import _frame_dash
        for limits, want in (("capped", 40), ("uncapped", 60)):
            with self.subTest(limits=limits):
                dash = _frame_dash("symbols")
                dash.a.limits = limits
                dash.info = {"top": 0, "i": 0}
                rows = [(1000.0 - k, "main", f"bq{k:03d}", "Bash", f"task {k}", "done", "") for k in range(60)]
                with unittest.mock.patch.object(d.Dashboard, "bg_rows", lambda self, now: rows):
                    text = "\n".join(l.plain for l in dash.info_lines(time.time()))
                self.assertEqual(sum(f"bq{k:03d}" in text for k in range(60)), want)

    # -- switching it, and the flag --
    def test_switching_re_reads_the_session_so_dropped_lines_come_back(self):
        dash = _settings_dash()
        dash.tasks = self.dir / "sess" / "tasks"
        dash.main, dash.agents, dash.logs = d.Transcript(steps_file(self.dir, 400)), {}, {}
        dash.main.poll()
        self.assertEqual(len(dash.main.steps), 300)
        with unittest.mock.patch.object(d, "live_session_ids", lambda: {"sess"}):
            dash.change_setting("limits", 1)
        dash.main.poll()
        self.assertEqual(len(dash.main.steps), 400)
        self.assertTrue(d.UNCAPPED)

    def test_uncapped_brings_back_motion_the_safety_net_reduced(self):
        dash = _settings_dash(motion="full")
        clock = [1000.0]
        with unittest.mock.patch.object(d.time, "time", lambda: clock[0]):
            for _ in range(200):
                clock[0] += 0.1
                dash.frame_took(0.1)
        self.assertEqual(dash.a.motion, "reduced")
        dash.change_setting("limits", 1)
        self.assertEqual((dash.a.motion, dash.animator().stage), ("full", 0))

    def test_the_flag_is_for_one_run_and_the_row_is_in_performance(self):
        a = argparse.Namespace(limits="uncapped")
        for k in d.PREF_DEFAULTS:
            if k != "limits":
                setattr(a, k, None)
        d.resolve_prefs(a, {})
        self.assertEqual((a.limits, a.run_only.get("limits")), ("uncapped", "capped"))   # the saved value stays capped
        self.assertEqual(d.SETTING_FLAG["limits"], "--uncapped")
        self.assertEqual(d.SETTING_SECTION["limits"], "Performance")
        self.assertEqual(d.PREF_DEFAULTS["limits"], "capped")


if __name__ == "__main__":
    unittest.main()
