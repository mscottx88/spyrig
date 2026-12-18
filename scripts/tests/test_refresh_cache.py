"""The data refresh's caches: formatted transcript
steps, one shared walk of /proc, the remembered transcript-tail answers and one sessions() read per refresh. Each must
draw exactly what the uncached code draws, and notice a change within one refresh."""
import io, os, subprocess, sys, tempfile, time, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "demo"))
import stage                               # noqa: E402
import dashboard as d                      # noqa: E402
from rich.console import Console          # noqa: E402
from rich.text import Text                 # noqa: E402


def frame(dash, w=160, h=45, fresh=True):
    con = Console(file=io.StringIO(), width=w, height=h, force_terminal=True, color_system="truecolor",
                  legacy_windows=False)
    rows = con.render_lines(dash.render(w, h, fresh=fresh), con.options.update(width=w, height=h), pad=True)
    return [[(s.text, str(s.style or "")) for s in row] for row in rows]


import contextlib, unittest.mock   # noqa: E402


@contextlib.contextmanager
def uncached():
    """The code as if it had no refresh caches: every step formatted on each call, the tail readers reading, sessions()
    walked by each caller, /proc walked again."""
    d._proc_walk.clear()
    with unittest.mock.patch.object(d.Dashboard, "steps_text",
                                    lambda self, t: [self.step_line(ts, k, tx) for ts, k, tx, _ in t.steps]), \
            unittest.mock.patch.object(d.Dashboard, "sessions_now", lambda self: d.sessions()), \
            unittest.mock.patch.object(d, "pending_question", d.pending_question.__wrapped__), \
            unittest.mock.patch.object(d, "last_turn_ended", d.last_turn_ended.__wrapped__):
        yield
    d._proc_walk.clear()


class SameFrames(unittest.TestCase):
    def test_the_staged_busy_world_draws_the_same_with_and_without_the_caches(self):
        """Refresh after refresh (new lines arriving, a theme change, an icon change, the tree): the cached frame
        equals the frame rebuilt from the same data with every cache emptied."""
        for view in ("grid", "sidebar"):
            with self.subTest(view=view), stage.open_scenario("busy-deep", view="grid") as sc:
                sc.dash.sidebar = view == "sidebar"           # (the tree is a sidebar since phase 3)
                frame(sc.dash, fresh=True)                    # (a first frame has no rects yet: the keys row follows the last frame's)
                for step in range(6):
                    sc.clock.advance(1.0)
                    if step == 1:
                        sc.sess.say(f"Next: **tighten** the `burst` window ({step})")
                        sc.sess.tool("Bash", "ok", command="npm test", description="Run unit tests again")
                    if step == 3:
                        sc.dash.set_theme("dracula")
                    if step == 4:
                        sc.dash.a.icons = "ascii"
                    cached = frame(sc.dash, fresh=True)
                    with uncached():
                        sc.dash._ns = None                   # rebuild the boxes from the same data, uncached
                        self.assertEqual(frame(sc.dash, fresh=False), cached, f"{view} refresh {step}")


class StepsText(unittest.TestCase):
    def dash(self, theme="phosphor", icons="symbols"):
        from test_dashboard import _settings_dash
        dsh = _settings_dash(theme, icons=icons)
        return dsh

    def transcript(self, steps):
        t = d.Transcript(Path("/nonexistent"))
        t.steps = [list(s) for s in steps]
        return t

    def plain_style(self, lines):
        return [(l.plain, [(s.start, s.end, str(s.style)) for s in l.spans], str(l.style)) for l in lines]

    def test_cached_lines_equal_freshly_formatted_ones_and_follow_every_change(self):
        dsh = self.dash()
        t = self.transcript([("10:00:00", "you", "go **now**", ""), ("10:00:01", "tool", "Bash: npm test", ""),
                             ("10:00:02", "say", "done, see `x.py` and [docs](u)", ""), ("10:00:03", "event", "↻ context compacted", "")])
        fresh = lambda: [dsh.step_line(ts, k, tx) for ts, k, tx, _ in t.steps]
        first = dsh.steps_text(t)
        self.assertEqual(self.plain_style(first), self.plain_style(fresh()))
        again = dsh.steps_text(t)
        self.assertIs(again[2], first[2])                                   # not formatted again
        t.steps[1][1] = "tool_error"                                        # its result was an error
        self.assertEqual(self.plain_style(dsh.steps_text(t)), self.plain_style(fresh()))
        t.steps.append(["10:00:04", "say", "more *words*", ""]); del t.steps[0]   # new at the end, trimmed at the front
        self.assertEqual(self.plain_style(dsh.steps_text(t)), self.plain_style(fresh()))
        dsh.set_theme("nord")                                               # the theme: every line again
        self.assertEqual(self.plain_style(dsh.steps_text(t)), self.plain_style(fresh()))
        dsh.a.icons = "ascii"                                               # the icon set too
        lines = dsh.steps_text(t)
        self.assertEqual(self.plain_style(lines), self.plain_style(fresh()))
        self.assertIn(">", lines[0].plain)                                  # the ascii tool mark

    def test_each_transcript_keeps_its_own_cache(self):
        dsh = self.dash()
        a = self.transcript([("10:00:00", "say", "alpha", "")])
        b = self.transcript([("10:00:00", "say", "beta", "")])
        self.assertIn("alpha", dsh.steps_text(a)[0].plain)
        self.assertIn("beta", dsh.steps_text(b)[0].plain)
        self.assertIn("alpha", dsh.steps_text(a)[0].plain)


class ProcWalk(unittest.TestCase):
    def setUp(self):
        d._proc_walk.clear()

    def tearDown(self):
        d._proc_walk.clear()

    @unittest.skipUnless(Path("/proc/self/fd").is_dir(), "needs /proc")
    def test_open_files_and_commands_are_seen_and_lost_within_one_refresh(self):
        with tempfile.NamedTemporaryFile(prefix="spyrig-walk-") as f:
            path = os.path.realpath(f.name)
            self.assertIn(os.getpid(), d.open_files().get(path, []))
        time.sleep(d.PROC_TTL + 0.05)                                     # the next refresh reads again
        self.assertNotIn(path, d.open_files())
        p = subprocess.Popen(["bash", "-c", "eval 'sleep 5; true'"])
        try:
            time.sleep(0.2)
            d._proc_walk.clear()
            self.assertIn(p.pid, d.command_pids("sleep 5; true", d.proc_cmdlines()))
        finally:
            p.kill(); p.wait()
        time.sleep(d.PROC_TTL + 0.05)
        self.assertNotIn(p.pid, d.proc_cmdlines())

    @unittest.skipUnless(Path("/proc/self/fd").is_dir(), "needs /proc")
    def test_one_walk_serves_a_refresh_and_matches_a_walk_of_its_own(self):
        held = d.open_files()
        self.assertIs(d.open_files(), held)                                 # shared within PROC_TTL
        mine = {os.readlink(f"/proc/self/fd/{fd}") for fd in os.listdir("/proc/self/fd")
                if os.path.exists(f"/proc/self/fd/{fd}")}
        seen = {p for p, pids in held.items() if os.getpid() in pids}
        self.assertTrue({m for m in mine if m.startswith("/")} - {"/proc/self/fd"} <= seen | {f"/proc/{os.getpid()}/fd"})


class TailMemo(unittest.TestCase):
    def test_the_answer_follows_the_file_and_is_not_read_again_while_unchanged(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.jsonl"
            ask = '{"message": {"role": "assistant", "content": [{"type": "tool_use", "id": "q1", "name": "%s"}]}}\n' % d.ASK_TOOL
            p.write_text(ask)
            self.assertTrue(d.pending_question(p))
            calls = []
            inner = d.pending_question.__wrapped__
            d.pending_question.cache_clear()
            orig_open = Path.open
            try:
                Path.open = lambda self, *a, **k: (calls.append(1), orig_open(self, *a, **k))[1]
                d.pending_question(p); d.pending_question(p)
            finally:
                Path.open = orig_open
            self.assertEqual(len(calls), 1)                                  # read once, then remembered
            with p.open("a") as f:
                f.write('{"message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "q1"}]}}\n')
            self.assertFalse(d.pending_question(p))                          # answered: the size changed
            self.assertEqual(inner(p), d.pending_question(p))


if __name__ == "__main__":
    unittest.main()
