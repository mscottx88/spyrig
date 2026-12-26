"""The views: the multi-session overview (m), the history overlay (H), the / filter, and the progress-bar ETA."""
import argparse, io, json, os, sys, tempfile, time, unittest, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from spyrig import eta
from spyrig import overview as ov
from spyrig import timeline as tl
from rich.console import Console
from rich.text import Text
from test_attention import SessionCase, SID, AID, msg, ev, ts, PERM
from test_dashboard import _reply, _lines
from test_icons import xterm_width
from test_mouse import draw, find, live, press


def _dash(theme="phosphor", icons="symbols", **a_kw):
    dash = d.Dashboard.__new__(d.Dashboard)
    dash.set_theme(theme)
    dash.help, dash.picker, dash.settings, dash.order, dash.sel = False, None, None, [], "main"
    dash.interval, dash.active_only, dash.gauge_at, dash.paused, dash.force = 5.0, False, "top", False, False
    a = dict(remember=False, once=False, bell=False, stale=20.0, context_window=None, run_only={}, attention="all",
             icons=icons, gh=[])
    a.update(a_kw)
    dash.a = argparse.Namespace(**a)
    return dash


def _text(renderable, width=120, height=None) -> list[str]:
    con = Console(width=width, height=height or 30, record=True, file=io.StringIO(), color_system=None)
    con.print(renderable, height=height)
    return con.export_text().splitlines()


# ---------- ETA ----------
class EtaKeysAndHistory(unittest.TestCase):
    def test_run_key_folds_shas_and_timestamps_so_reruns_share_a_key(self):
        self.assertEqual(eta.run_key(Path("/tmp/x/gate-web-bbf7946c.log"), ""), eta.run_key(Path("/y/gate-web-0065441a.log"), ""))
        self.assertEqual(eta.run_key(Path("/a/run-20261130-1412.log"), ""), eta.run_key(Path("/b/run-20261201-0903.log"), ""))
        self.assertNotEqual(eta.run_key(Path("/a/web.log"), ""), eta.run_key(Path("/a/api.log"), ""))
        self.assertEqual(eta.run_key(None, "pnpm  run test:all  > /tmp/gate-1a2b3c4d.log"),
                         eta.run_key(None, "pnpm run test:all > /tmp/gate-99ff00aa.log"))
        self.assertTrue(eta.run_key(None, "x").startswith("cmd:"))
        self.assertNotEqual(eta.run_key(Path("/a/facade.log"), ""), eta.run_key(Path("/a/x.log"), ""))   # a word, not a sha

    def test_history_path_honours_the_overrides(self):
        with unittest.mock.patch.dict(os.environ, {eta.HISTORY_ENV: "/somewhere/h.json"}):
            self.assertEqual(eta.history_path(Path("/p/prefs.json")), Path("/somewhere/h.json"))
        with unittest.mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(eta.HISTORY_ENV, None)
            self.assertEqual(eta.history_path(Path("/p/prefs.json")), Path("/p/eta-history.json"))
            self.assertEqual(eta.history_path(None), Path.home() / ".claude/agent-dashboard/eta-history.json")

    def test_record_dedupes_keeps_the_newest_and_survives_a_reload(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "sub" / "eta.json"
            h = eta.History(p)
            self.assertIsNone(h.last("k"))
            self.assertTrue(h.record("k", 1000.0, 300, 220))
            self.assertFalse(h.record("k", 1000.4, 999, 220))          # the same run seen again
            self.assertFalse(h.record("k", 0, 300, 220))               # unknown start: not usable
            for i in range(1, 8):
                h.record("k", 1000.0 + i * 1000, 300 + i, 220)
            self.assertEqual(len(h.runs["k"]), eta.KEEP)
            self.assertEqual(eta.History(p).last("k")["duration"], 307)    # read back from the file
            self.assertEqual([f for f in os.listdir(p.parent) if f.startswith(".eta-")], [])   # no temp file left
            data = json.loads(p.read_text())
            self.assertEqual(set(data["runs"]["k"][0]), {"started", "duration", "total"})   # numbers only, no output

    def test_a_corrupt_file_reads_as_empty_and_an_unsaved_record_stays_in_memory(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "eta.json"
            p.write_text("{not json")
            self.assertIsNone(eta.History(p).last("k"))
            q = Path(t) / "none.json"
            h = eta.History(q)
            h.record("k", 50.0, 10, 5, save=False)
            self.assertFalse(q.exists())
            self.assertEqual(h.last("k")["total"], 5)

    def test_the_least_recently_run_commands_are_dropped_past_the_cap(self):
        with tempfile.TemporaryDirectory() as t:
            h = eta.History(Path(t) / "eta.json")
            with unittest.mock.patch.object(eta, "MAX_KEYS", 3):
                for i in range(5):
                    h.record(f"k{i}", 100.0 + i, 10, 5, save=False)
            self.assertEqual(sorted(h.runs), ["k2", "k3", "k4"])


class EtaEstimate(unittest.TestCase):
    def rate(self, t0, d0, total):
        r = eta.Rate()
        r.update(t0, d0, total)
        return r

    def test_nothing_early_without_a_count_or_once_finished(self):
        r = self.rate(0, 0, 200)
        self.assertIsNone(eta.estimate(100, 5, 200, 0, r, None))           # 2.5 %: too early
        self.assertIsNone(eta.estimate(100, 0, 200, 0, r, None))
        self.assertIsNone(eta.estimate(100, 200, 200, 0, r, None))         # finished
        self.assertIsNone(eta.estimate(100, 10, 0, 0, r, None))            # no total
        self.assertIsNone(eta.estimate(100, 50, 200, 0, None, None))       # no rate, no history

    def test_the_rate_needs_time_and_items_since_its_first_sample(self):
        r = self.rate(1000, 40, 200)                                       # seen first mid-run at 40/200
        self.assertIsNone(eta.estimate(1010, 60, 200, 0, r, None))         # 10 s: too soon
        self.assertIsNone(eta.estimate(1030, 41, 200, 0, r, None))         # 1 item: too few
        self.assertAlmostEqual(eta.estimate(1060, 100, 200, 0, r, None), 100.0)   # 60 items/60 s, 100 left

    def test_a_new_count_restarts_the_rate(self):
        r = self.rate(0, 150, 200)
        r.update(100, 3, 220)                                              # "Running 220 tests" again
        self.assertEqual((r.t0, r.d0, r.total), (100, 3, 220))

    def test_the_last_run_wins_once_enough_is_done_and_the_rate_takes_over_past_it(self):
        r = self.rate(1000, 0, 200)
        last = {"started": 1, "duration": 600, "total": 200}
        self.assertAlmostEqual(eta.estimate(1100, 40, 200, 1000, r, last), 500)    # 20 % done: 600 - 100 s run
        self.assertIsNone(eta.estimate(1015, 15, 200, 1000, r, last))     # under HIST_FRAC no history, and the rate is too young
        self.assertAlmostEqual(eta.estimate(1700, 190, 200, 1000, r, last), 700 / 190 * 10)  # past the last run: the rate
        self.assertAlmostEqual(eta.estimate(1100, 40, 220, 1000, r, last), 600 * 1.1 - 100)  # scaled to 220 tests
        far = {"started": 1, "duration": 600, "total": 20}
        self.assertAlmostEqual(eta.estimate(1100, 40, 200, 1000, r, far), 160 * 100 / 40)    # 10x the tests: not used
        self.assertAlmostEqual(eta.estimate(1100, 40, 200, 0, r, last), 400)        # start unknown: rate only

    def test_format(self):
        self.assertEqual(eta.fmt(None), "")
        self.assertEqual(eta.fmt(30), "ETA <1m")
        self.assertEqual(eta.fmt(4 * 60 + 10), "ETA ~4m")
        self.assertEqual(eta.fmt(65 * 60), "ETA ~1h05m")


class EtaOnTheBox(unittest.TestCase):
    def test_the_status_line_carries_the_eta_after_the_bar(self):
        n = d.Node("b1", "shell", "gate", "main", "running", 5, prog=(50, 200, 1), eta="ETA ~4m")
        self.assertEqual(n.sub("symbols"), "▓▓░░░░░░ 25% · 50/200 · 1 failed · ETA ~4m · ● 5s ago")
        self.assertEqual(d.Node("b1", "shell", "gate", "main", "running", 5, eta="ETA ~4m").sub("symbols"), "● 5s ago")

    def test_a_running_bar_gets_an_eta_and_a_finished_run_is_remembered(self):
        with tempfile.TemporaryDirectory() as t, \
                unittest.mock.patch.dict(os.environ, {eta.HISTORY_ENV: str(Path(t) / "eta.json")}):
            dash = _dash(remember=True)
            cmd = "pnpm test > /nowhere/gate-abc1234.log"
            done = d.Node("b0", "shell", "gate", "main", "done", 100, prog=(200, 200, 0))
            dash.apply_eta(done, cmd, 10_000.0, 9_000.0)                          # ran 9000 -> 9900: 900 s
            self.assertEqual(eta.History(Path(t) / "eta.json").last(eta.run_key(None, cmd))["duration"], 900)
            run = d.Node("b1", "shell", "gate", "main", "running", 1, prog=(10, 200, 0))
            dash.apply_eta(run, cmd, 20_010.0, 20_000.0)
            self.assertEqual(run.eta, "")                                          # 5 %: too early
            run.prog = (60, 200, 0)
            dash.apply_eta(run, cmd, 20_300.0, 20_000.0)
            self.assertEqual(run.eta, "ETA ~10m")                                  # 900 - 300 s from the last run
            short = d.Node("b2", "shell", "gate", "main", "failed", 1, prog=(20, 200, 1))
            dash.apply_eta(short, "other", 30_000.0, 29_000.0)                     # stopped early: not remembered
            self.assertIsNone(eta.History(Path(t) / "eta.json").last(eta.run_key(None, "other")))

    def test_nothing_is_written_with_fresh_or_once(self):
        for kw in ({"remember": False}, {"remember": True, "once": True}):
            with tempfile.TemporaryDirectory() as t, \
                    unittest.mock.patch.dict(os.environ, {eta.HISTORY_ENV: str(Path(t) / "eta.json")}):
                dash = _dash(**kw)
                dash.apply_eta(d.Node("b0", "shell", "g", "main", "done", 100, prog=(5, 5, 0)), "c", 1000.0, 500.0)
                self.assertFalse((Path(t) / "eta.json").exists(), kw)


# ---------- the / filter ----------
def _ns():
    return {"main": d.Node("main", "main", "main session", None, "active", 0),
            "a1": d.Node("a1", "agent", "Implement story 54-17 · opus", "main", "running", 0),
            "a2": d.Node("a2", "agent", "Review story 54-18", "main", "running", 0),
            "b1": d.Node("b1", "shell", "Run the web gate", "a1", "running", 0, cmd="pnpm run test:all > gate.log"),
            "b2": d.Node("b2", "shell", "Lint", "main", "done", 0, cmd="pnpm lint")}


class Filter(unittest.TestCase):
    def test_slash_opens_a_prompt_that_narrows_as_you_type_and_keeps_owners(self):
        dash = _dash()
        dash._ns_all = dash._ns = _ns()
        dash._ns = dash.apply_filter(dash._ns_all)
        dash.key("/")
        self.assertTrue(d.TEXT_ENTRY.is_set())
        for ch in "TEST:":
            dash.key(ch)
        self.assertEqual(sorted(dash._ns), ["a1", "b1", "main"])   # the command matched; its agent and main stay
        self.assertEqual(dash._filter_hits, 1)
        dash.key("\x7f"); dash.key("\x7f"); dash.key("\x7f"); dash.key("\x7f"); dash.key("\x7f")
        self.assertEqual(sorted(dash._ns), sorted(_ns()))          # empty again: everything
        dash.key(d.Typed("story"))                                  # a burst of typed text
        self.assertEqual(sorted(dash._ns), ["a1", "a2", "main"])
        dash.key("up")                                              # a named key does nothing in the prompt
        self.assertEqual(dash.filter_edit, "story")
        dash.key("q"); dash.key("?")                                # q and ? are text here: no quit, no help
        self.assertEqual((dash.filter_edit, dash.help), ("storyq?", False))
        dash.key("\x7f"); dash.key("\x7f")
        dash.key("enter")
        self.assertEqual((dash.filter, dash.filter_edit), ("story", None))
        self.assertFalse(d.TEXT_ENTRY.is_set())
        self.assertEqual(sorted(dash._ns), ["a1", "a2", "main"])

    def test_esc_clears_it_in_the_prompt_and_in_grid_or_tree_but_closes_a_process_window_first(self):
        dash = _dash()
        dash._ns_all = dash._ns = _ns()
        dash.key("/"); dash.key(d.Typed("lint")); dash.key("esc")
        self.assertEqual((dash.filter, dash.filter_edit), ("", None))
        self.assertFalse(d.TEXT_ENTRY.is_set())
        dash.filter = "lint"; dash.refilter()
        self.assertEqual(sorted(dash._ns), ["b2", "main"])
        self.assertIsNotNone(dash.open_proc("b2"))   # zoom: a process window (redesign phase 2)
        dash.key("esc")
        self.assertEqual((dash.proc_windows(), dash.filter), ([], "lint"))
        dash.key("esc")
        self.assertEqual(dash.filter, "")
        self.assertEqual(sorted(dash._ns), sorted(_ns()))

    def test_the_footer_shows_the_prompt_or_the_active_filter(self):
        dash = _dash()
        self.assertIsNone(dash.filter_line())
        dash._ns_all = dash._ns = _ns()
        dash.key("/"); dash.key(d.Typed("gate"))
        self.assertEqual(str(dash.filter_line()), "filter / gate_  1 of 4 · ↑↓ move · ⏎ done · Esc clear")
        dash.key("enter")
        self.assertEqual(str(dash.filter_line()), "filter gate  1 of 4 · / edit · Esc clear")
        d.TEXT_ENTRY.clear()

    def test_a_filtered_frame_renders_the_footer_through_the_real_path(self):
        with tempfile.TemporaryDirectory() as t:
            from test_attention import Session
            s = Session(t)
            self.addCleanup(s.close)
            s.write(s.main, msg("user", 1, "hi"), msg("assistant", 2, "hello"))
            s.dash.filter = "nothing-matches"
            with unittest.mock.patch.object(s.dash, "lock_line", return_value=None):
                rows = _text(s.dash.render(120, 24), 120, 24)
            self.assertTrue(any("filter nothing-matches  0 of 1" in r for r in rows), rows)
            self.assertEqual(sorted(s.dash._ns), ["main"])


# ---------- the overview (m) ----------
class OverviewHelpers(unittest.TestCase):
    def test_title_prefers_the_custom_title_then_claudes_then_the_last_prompt(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.jsonl"
            self.assertEqual(ov.session_title(p), "")
            rows = [{"type": "last-prompt", "lastPrompt": "fix   the\nbuild"}, {"type": "user", "message": {}}]
            p.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
            self.assertEqual(ov.session_title(p), "fix the build")
            rows += [{"type": "ai-title", "aiTitle": "Old title"}, {"type": "ai-title", "aiTitle": "Build fix"}]
            p.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
            self.assertEqual(ov.session_title(p), "Build fix")                  # the newest ai-title
            rows.insert(0, {"type": "custom-title", "customTitle": "My rename"})
            p.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
            self.assertEqual(ov.session_title(p), "My rename")

    def test_project_name_and_waits(self):
        self.assertEqual(ov.project_name("/srv/u/web/", "-srv-u-web", "-srv-u"), "web")
        self.assertEqual(ov.project_name("", "-srv-u-web", "-srv-u"), "~-web")
        self.assertEqual(ov.waits("asking", ["Bash"], True), ["question", "permission: Bash"])
        self.assertEqual(ov.waits("input", [], True), ["your turn"])
        self.assertEqual(ov.waits("active", [], False), [])
        self.assertEqual(ov.waits("dead", [], True), [])


def _rows(tasks):
    now = time.time()
    return [ov.Row(tasks[0], "web", "S3 editor", "active", [], 2, 1, 72, "warn", 12.5, now - 5, True),
            ov.Row(tasks[1], "api", "AJO offers", "asking", ["question", "permission: Bash"], 0, 0, 95, "fail", None, now - 90),
            ov.Row(tasks[2], "shared", "Release", "input", ["your turn"], 0, 0, None, "fg", 0.4, now - 4000)]


class OverviewView(unittest.TestCase):
    def test_m_toggles_it_and_enter_switches_to_the_selected_session(self):
        dash = _dash()
        tasks = [Path(f"/s/{i}/tasks") for i in range(3)]
        dash.tasks = tasks[0]
        dash.key("m")
        self.assertIsNotNone(dash.overview)
        dash.overview.update(rows=_rows(tasks), at=1.0)
        dash.key("o"); dash.key("i")                         # other screens' keys do nothing while it is open
        self.assertEqual((dash.settings, getattr(dash, "info", None)), (None, None))
        dash.key("down"); dash.key("down"); dash.key("down")
        self.assertEqual(dash.overview["i"], 2)
        dash.key("up")
        with unittest.mock.patch.object(dash, "switch_to") as sw:
            dash.key("enter")
        sw.assert_called_once_with(tasks[1])
        self.assertIsNone(dash.overview)
        dash.key("m"); dash.key("m")
        self.assertIsNone(dash.overview)
        dash.key("m"); dash.overview.update(rows=_rows(tasks), at=1.0)
        with unittest.mock.patch.object(dash, "switch_to") as sw:
            dash.key("3")                                     # a number jumps and opens
        sw.assert_called_once_with(tasks[2])

    def test_the_table_lists_every_column_and_fits_the_width_in_every_icon_set(self):
        tasks = [Path(f"/s/{i}/tasks") for i in range(3)]
        for icons in d.ICON_SETS:
            for width in (90, 160):
                with self.subTest(icons=icons, width=width):
                    dash = _dash(icons=icons, cost=True)
                    dash.tasks = tasks[0]
                    dash.overview = {"i": 1, "rows": _rows(tasks), "at": 1.0}
                    rows = _text(dash.overview_panel(12, fresh=False, width=width), width, 12)
                    text = "\n".join(rows)
                    for want in ("live sessions (3)", "waiting on you", "question, permission: Bash", "72%", "95%",
                                 "your turn", "S3 editor", "QUESTION FOR YOU"):
                        self.assertIn(want, text)
                    if width >= 160:                                  # wide: every column
                        for want in ("project", "1m ago", "web", d.money(12.5, icons), "cmds", "agents"):
                            self.assertIn(want, text)
                    else:                                             # narrow: the least needed columns go first
                        self.assertNotIn("last active", text)
                    for r in rows:
                        self.assertEqual(xterm_width(r), width, r)

    def test_no_live_session_says_so(self):
        dash = _dash()
        dash.tasks = Path("/s/0/tasks")
        dash.overview = {"i": None, "rows": [], "at": 1.0}
        self.assertIn("no live Claude Code session found", "\n".join(_text(dash.overview_panel(8, fresh=False))))


class OverviewRows(SessionCase):
    def test_a_row_per_live_session_with_waits_agents_commands_ctx_and_cost(self):
        s = self.session()
        s.write(s.main, {"type": "ai-title", "aiTitle": "This session"})
        with s.main.open("ab") as f:
            f.write(_lines(_reply("m1", 1000, 50_000, 100_000, 2000)))
        s.write(s.main, msg("assistant", 3, [{"type": "tool_use", "id": "q1", "name": "AskUserQuestion",
                                              "input": {"questions": [{"question": "Ship?"}]}}]))
        # a second live session in another project, read by a probe
        sid2 = "99999999-2222-3333-4444-555555555555"
        tasks2 = s.home / "proj2" / sid2 / "tasks"
        tasks2.mkdir(parents=True)
        t2 = s.home / ".claude/projects/proj2" / f"{sid2}.jsonl"
        t2.parent.mkdir(parents=True)
        t2.write_text(json.dumps({"type": "last-prompt", "lastPrompt": "other work"}) + "\n")
        s.nodes()
        dead = s.home / "proj3" / "dead" / "tasks"
        with unittest.mock.patch.object(d, "sessions", return_value=[s.tasks.parent, tasks2.parent, dead.parent]), \
                unittest.mock.patch.object(d, "live_session_ids", return_value={SID, sid2}):
            rows = s.dash.overview_rows()
        self.assertEqual([r.title for r in rows], ["This session", "other work"])   # the dead one is left out
        me, other = rows
        self.assertTrue(me.current)
        self.assertEqual((me.state, me.waits), ("asking", ["question"]))
        self.assertIsNotNone(me.ctx)
        self.assertIsNotNone(me.cost)
        self.assertEqual(me.project, "proj")                                        # no cwd logged: the folder's slug name
        self.assertFalse(other.current)
        self.assertEqual((other.agents, other.cmds, other.ctx, other.cost), (0, 0, None, None))
        self.assertIn(tasks2, s.dash._ov_probes)
        self.assertFalse(s.dash._ov_probes[tasks2].a.bell)                          # a probe never rings or saves
        self.assertFalse(s.dash._ov_probes[tasks2].a.remember)


# ---------- the history (H) ----------
class TimelineHelpers(unittest.TestCase):
    def test_ordered_is_newest_first_without_repeats_or_untimed_events(self):
        E = tl.Event
        out = tl.ordered([E(10, "cmd_start", "a"), E(30, "error", "x"), E(10.2, "cmd_start", "a"), E(0, "error", "y"),
                          E(20, "nope", "z")])
        self.assertEqual([(e.at, e.kind) for e in out], [(30, "error"), (10.2, "cmd_start")])   # the first of a repeat kept

    def test_question_scan_reads_the_tail_then_only_appended_lines(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.jsonl"
            ask = lambda sec, q, n=1: msg("assistant", sec, [{"type": "tool_use", "id": f"q{sec}", "name": "AskUserQuestion",
                                                             "input": {"questions": [{"question": q}] * n}}])
            p.write_text(json.dumps(ask(1, "Ship it?")) + "\n" + json.dumps(msg("user", 2, "AskUserQuestion is a word")) + "\n")
            sc = tl.QuestionScan(p)
            self.assertEqual([q for _, q in sc.poll()], ["Ship it?"])
            with p.open("a") as f:
                f.write(json.dumps(ask(3, "Which   one?", 2)) + "\n")
            self.assertEqual([q for _, q in sc.poll()], ["Ship it?", "Which one? (+1 more)"])
            p.write_text(json.dumps(ask(4, "Again?")) + "\n")          # rewritten shorter: read again
            self.assertEqual([q for _, q in sc.poll()], ["Again?"])
            with unittest.mock.patch.object(tl, "TAIL", 10):           # started mid-file: the half line is skipped
                big = tl.QuestionScan(p)
                self.assertEqual(big.poll(), [])

    def test_read_events_skips_bad_lines(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "e.jsonl"
            self.assertEqual(tl.read_events(p), [])
            p.write_text('{"event": "Stop"}\nnot json\n[1]\n')
            self.assertEqual(tl.read_events(p), [{"event": "Stop"}])

    def test_every_kind_draws_with_an_existing_icon_and_theme_role(self):
        for kind, (meaning, role, label) in tl.KINDS.items():
            self.assertIn(meaning, d.ICONS, kind)
            self.assertIn(role, d.THEMES["phosphor"], kind)


class Timeline(SessionCase):
    def build(self):
        s = self.session()
        s.write(s.main,
                msg("user", 1, "go"),
                msg("assistant", 2, [{"type": "tool_use", "id": "t1", "name": "Bash",
                                      "input": {"command": "pnpm test", "description": "Run tests", "run_in_background": True}}]),
                msg("user", 3, [{"type": "tool_result", "tool_use_id": "t1",
                                 "content": "Command running in background with ID: bx1. Output is being written to: /nowhere/bx1.output"}]),
                msg("assistant", 4, [{"type": "tool_use", "id": "q1", "name": "AskUserQuestion",
                                      "input": {"questions": [{"question": "Ship it?"}]}}]),
                msg("user", 5, [{"type": "tool_result", "tool_use_id": "q1", "content": "yes"}]),
                {"type": "system", "subtype": "compact_boundary", "timestamp": ts(6),
                 "compactMetadata": {"trigger": "auto", "preTokens": 480000}},
                {"type": "system", "subtype": "api_error", "timestamp": ts(7), "error": {"message": "Overloaded"}},
                msg("user", 8, "<task-notification><task-id>bx1</task-id><status>completed</status>"
                               "<summary>done</summary></task-notification>"))
        s.agent.with_suffix(".meta.json").write_text(json.dumps({"description": "Implement 54-17"}))
        s.write(s.agent, msg("user", 10, "task"), msg("assistant", 11, "working"),
                msg("assistant", 12, [{"type": "tool_use", "id": "h", "name": "SubagentHandback", "input": {"message": "ok"}}]))
        s.event(ev("Notification", 9, **PERM))
        s.nodes()
        return s

    def test_the_session_events_newest_first(self):
        s = self.build()
        evs = s.dash.timeline_events(time.time())
        got = [(e.kind, e.text, e.who) for e in evs]
        self.assertEqual([e.at for e in evs], sorted((e.at for e in evs), reverse=True))
        for want in [("cmd_start", "Run tests", "main"), ("cmd_done", "Run tests", "main"), ("question", "Ship it?", "main"),
                     ("compaction", "context compacted (auto) · 480k tokens before", "main"),
                     ("error", "api: Overloaded", "main"), ("permission", "Bash", "main"),
                     ("agent_start", "Implement 54-17", "main"), ("agent_done", "Implement 54-17", "main")]:
            self.assertIn(want, got)
        self.assertEqual(got[0][0], "agent_done")

    def test_h_opens_a_scrollable_overlay_with_times_and_closes(self):
        s = self.build()
        dash = s.dash
        dash.key("H")
        self.assertIsNotNone(dash.timeline)
        with unittest.mock.patch.object(dash, "lock_line", return_value=None):
            rows = _text(dash.render(120, 14, fresh=False), 120, 14)
        text = "\n".join(rows)
        self.assertIn("history · newest first", text)
        self.assertIn("agent finished", text)
        self.assertIn(d.datetime.fromtimestamp(d.epoch(ts(12))).strftime("%m-%d %H:%M"), text)   # an earlier day: date and time
        dash.key("end")
        with unittest.mock.patch.object(dash, "lock_line", return_value=None):
            dash.render(120, 14, fresh=False)
        self.assertGreater(dash.timeline["top"], 0)
        dash.key("o")                                                # swallowed while it is open
        self.assertIsNone(dash.settings)
        dash.key("esc")
        self.assertIsNone(dash.timeline)
        dash.key("H"); dash.key("H")
        self.assertIsNone(dash.timeline)

    def opened(self):
        """History open and drawn: the dashboard, and the row of each event by its (kind, text)."""
        s = self.build()
        dash = s.dash
        live(dash).lock_line = lambda *a, **k: None
        dash.key("H")
        lines = draw(dash, 120, 30)
        return s, dash, {(e.kind, e.text): n for n, e in enumerate(dash._tl_events)}, lines

    def row_at(self, lines, n):
        return find(lines, lambda m: m.get("hit") == ("hist", n))

    def test_a_click_selects_an_event_and_opens_nothing(self):
        s, dash, rows, lines = self.opened()
        self.assertEqual(dash.timeline["i"], 0)
        n = rows["agent_start", "Implement 54-17"]
        press(dash, lines, *self.row_at(lines, n))
        self.assertEqual((dash.timeline["i"], dash.proc_windows()), (n, []))
        x, y = self.row_at(draw(dash, 120, 30), n)
        lit = [seg.text for seg in draw(dash, 120, 30)[y] if seg.style is not None and seg.style.reverse]
        self.assertIn("Implement 54-17", "".join(lit))

    def test_enter_a_double_click_and_process_zoom_open_the_events_process(self):
        for how in ("enter", "double", "menu"):
            with self.subTest(how):
                s, dash, rows, lines = self.opened()
                n = rows["agent_start", "Implement 54-17"]
                press(dash, lines, *self.row_at(lines, n))
                if how == "enter":
                    dash.key("enter")
                elif how == "double":
                    press(dash, draw(dash, 120, 30), *self.row_at(lines, n))
                else:
                    dash.menu_do(("main", "z"))
                draw(dash, 120, 30)
                self.assertIsNone(dash.timeline)
                self.assertEqual([dash._procs[w]["nid"] for w in dash.proc_windows()], [s.agent.stem[len("agent-"):]])

    def test_letters_that_also_move_are_text_in_the_search_and_move_outside_it(self):
        s, dash, rows, _ = self.opened()
        last = len(rows) - 1
        for k, want in (("j", 1), ("k", 0), ("G", last), ("<", 0)):
            dash.timeline_key(k); draw(dash, 120, 30)
            self.assertEqual(dash.timeline["i"], want, k)
        dash.timeline_key("/")
        for k in "task<Gjk":
            dash.timeline_key(k)
        self.assertEqual(dash.timeline["search"].q, "task<Gjk")

    def test_a_row_with_no_process_says_so_and_opens_nothing(self):
        s, dash, rows, lines = self.opened()
        press(dash, lines, *self.row_at(lines, rows["agent_start", "Implement 54-17"]))
        with unittest.mock.patch.object(dash, "_ns", {"main": dash._ns["main"]}), \
                unittest.mock.patch.object(dash, "_ns_all", None, create=True):
            dash.key("enter")
        self.assertEqual(dash._flash[0], "this event's process is no longer listed")
        self.assertIsNotNone(dash.timeline)
        self.assertEqual(dash.proc_windows(), [])

    def test_a_selection_stays_on_its_event_as_new_ones_come_in(self):
        s, dash, rows, _ = self.opened()
        dash.key("down"); dash.key("down"); draw(dash, 120, 30)
        held = dash._tl_events[dash.timeline["i"]]
        real = dash.timeline_events
        dash.timeline_events = lambda now: [tl.Event(now, "question", "a new one", "main", "main"), *real(now)]
        dash._tl_cache = None
        draw(dash, 120, 30)
        self.assertEqual((dash.timeline["i"], dash._tl_events[3].text), (3, held.text))
        dash.key("home"); dash._tl_cache = None; draw(dash, 120, 30)
        self.assertEqual(dash.timeline["i"], 0)

    def test_docked_it_stays_open_behind_the_process(self):
        s, dash, rows, lines = self.opened()
        press(dash, lines, *self.row_at(lines, rows["agent_start", "Implement 54-17"]))
        for k in ("W", "d", "esc", "enter"):
            dash.key(k)
        draw(dash, 120, 30)
        self.assertIsNotNone(dash.timeline)
        self.assertEqual(len(dash.proc_windows()), 1)

    def test_overlay_lines_fit_the_frame_in_every_icon_set(self):
        s = self.build()
        for icons in d.ICON_SETS:
            with self.subTest(icons=icons):
                s.dash.a.icons = icons
                s.dash.timeline = {"top": 0}
                for r in _text(s.dash.timeline_panel(100, 12), 100, 12):
                    self.assertEqual(xterm_width(r), 100, r)


class HelpAndKeys(unittest.TestCase):
    def test_the_help_screen_and_keys_row_name_the_new_keys(self):
        keys = {k for _, rows in d.HELP for k, _ in rows}
        self.assertTrue({"m", "H", "/"} <= keys)
        self.assertIn("m overview · H history · / filter", d.keys_line("symbols"))
        for k in (b"m", b"H", b"/"):
            self.assertNotIn(k, d.KEYS)   # not taken by a move


if __name__ == "__main__":
    unittest.main()
