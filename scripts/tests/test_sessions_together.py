"""Several Dashboards, one per session, in one process (sessions as child windows).

The staged world (demo/stage.py) stands in for the owner's sessions. What is shared (settings, the machine's readings,
deploys, ETA history) must be one object; what is a session's own (view, selection, search, transcripts) must not be.
"""
import json, shutil, sys, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "scripts"), str(ROOT / "demo")]

import dashboard as d                          # noqa: E402
import stage                                   # noqa: E402

W, H = 120, 40


class Together(unittest.TestCase):
    def setUp(self):
        self.w = stage.World()
        self.addCleanup(self.w.close)
        p = stage.patched(self.w)
        p.__enter__()
        self.addCleanup(p.__exit__, None, None, None)
        self.addCleanup(d.set_limits, "uncapped" if d.UNCAPPED else "capped")
        self.addCleanup(d.TEXT_ENTRY.clear)
        d.TEXT_ENTRY.clear()
        self.rung = []
        r = unittest.mock.patch.object(d, "ring", lambda: self.rung.append(1))
        r.start()
        self.addCleanup(r.stop)

    def sess(self, name):
        s = self.w.session(project=f"proj-{name}", title=f"Session {name}")
        s.you("Please do the work.")
        s.tool("Read", "ok", file_path=f"{s.cwd}/a.ts")
        s.agent(f"Agent of {name}", "Do it.").say(f"Working in {name}.")
        return s

    def group(self, *names, **opts):
        self.s = {n: self.sess(n) for n in names}
        lead = stage.dashboard(self.s[names[0]], **opts)
        ds = [lead] + [lead.sibling(self.s[n].tasks) for n in names[1:]]
        for x in ds:
            self.draw(x)
        return ds

    def draw(self, x, fresh=True):
        return x.render(W, H, fresh=fresh)

    def refresh(self, ds, dt=1.0):
        self.w.clock.advance(dt)
        for x in ds:
            x.watch() if x.hidden else self.draw(x)


class Shared(Together):
    def test_a_lone_dashboard_is_its_own_group(self):
        a, = self.group("a")
        self.assertEqual(a.together(), [a])
        self.assertTrue(a.speaks())
        self.assertNotIn("_together", a.__dict__)
        self.assertNotIn("_proc_sys", a.__dict__)
        a.close()                              # the last one stays as it is
        self.assertTrue(a.agents)

    def test_a_sibling_shares_the_app_and_has_its_own_session(self):
        a, b = self.group("a", "b")
        self.assertEqual(a.together(), [a, b])
        self.assertEqual(b.together(), [a, b])
        for k in ("a", "sys", "deploys", "_peers"):
            self.assertIs(a.__dict__[k], b.__dict__[k], k)
        self.assertIs(a.eta_store()["hist"], b.eta_store()["hist"])
        self.assertIs(a.eta_store()["recorded"], b.eta_store()["recorded"])
        self.assertIsNot(a.eta_store()["rates"], b.eta_store()["rates"])
        for k in d.Dashboard.APP_WIDE:
            self.assertEqual(a.__dict__[k], b.__dict__[k], k)
        for k in ("main", "agents", "logs", "attn", "events"):
            self.assertIsNot(a.__dict__[k], b.__dict__[k], k)
        self.assertEqual(b.main.path, d.transcript_of(self.s["b"].dir))
        self.assertFalse(set(a.agents) & set(b.agents))

    def test_sidebar_selection_and_search_are_its_own(self):
        a, b = self.group("a", "b", view="grid")
        self.assertFalse(b.sidebar)
        b.key("v")
        self.assertEqual((a.sidebar, b.sidebar), (False, True))   # (each session's own: the tree is a sidebar since phase 3)
        b.sel = next(iter(b.agents))
        b.filter = "xyz"
        self.draw(a), self.draw(b)
        self.assertEqual(a.sel, "main")
        self.assertFalse(a.__dict__.get("filter"))

    def test_a_theme_set_in_one_shows_in_all(self):
        a, b = self.group("a", "b")
        b.set_theme("mono")
        b.interval, b.active_only, b.gauge_at = 10, True, "bottom"
        b.remember()
        self.assertEqual((a.theme, a.interval, a.active_only, a.gauge_at), ("mono", 10, True, "bottom"))
        self.assertEqual(a.base, b.base)
        self.assertIs(a.th, b.th)
        self.draw(a)                           # redrawn in it, not from the boxes built before

    def test_prefs_have_one_writer_with_the_leads_view(self):
        a, b = self.group("a", "b", view="grid")
        a.a.remember = True
        saved = []
        with unittest.mock.patch.object(d, "save_prefs", saved.append):
            b.key("v")
            b.set_theme("mono")
            b.remember()
        self.assertEqual({p["tree_sidebar"] for p in saved}, {False})   # (the lead's: b's v was only its own)
        self.assertEqual(saved[-1]["theme"], "mono")
        self.assertEqual(len([p for p in saved if p["theme"] == "mono"]), 1)

    def test_the_machine_is_sampled_once_per_refresh(self):
        ds = self.group("a", "b", "c")
        calls, tick = [], [d.time.monotonic()]
        with unittest.mock.patch.object(d.SysStats, "sample", lambda st: calls.append(st)), \
                unittest.mock.patch.object(d.time, "monotonic", lambda: tick[0]):
            for _ in range(3):
                tick[0] += ds[0].interval
                self.refresh(ds)
        self.assertEqual(len(calls), 3)

    def test_peers_are_not_thrashed(self):
        """Each session is another's peer: the one pass must not drop what the next pass reads."""
        ds = self.group("a", "b", "c")
        self.refresh(ds)
        before = {k: id(v) for k, v in ds[0]._peers.items()}
        self.refresh(ds)
        self.assertEqual({k: id(v) for k, v in ds[0]._peers.items()}, before)

    def test_the_limits_apply_to_every_session(self):
        a, b = self.group("a", "b")
        old = b.main
        a.a.limits = "uncapped"
        a.apply_limits()
        self.assertTrue(d.UNCAPPED)
        self.assertIsNot(b.main, old)
        self.draw(b)
        self.assertTrue(d.UNCAPPED)

    def test_an_overview_probe_takes_todays_limits(self):
        a, b = self.group("a", "b")
        probe = a.overview_probe(b.tasks)
        a.a.limits = "uncapped"
        self.assertEqual(a.overview_probe(b.tasks).a.limits, "uncapped")
        self.assertIs(a.overview_probe(b.tasks), probe)


class Keys(Together):
    def test_text_entry_follows_the_active_window(self):
        a, b = self.group("a", "b")
        a.filter_edit = "ab"
        b.take_keys()
        self.assertFalse(d.TEXT_ENTRY.is_set())
        a.take_keys()
        self.assertTrue(d.TEXT_ENTRY.is_set())

    def test_closing_a_window_that_was_typed_in_ends_the_typing(self):
        a, b = self.group("a", "b")
        b.filter_edit = "x"
        b.take_keys()
        b.close()
        self.assertFalse(d.TEXT_ENTRY.is_set())
        self.assertEqual(a.together(), [a])

    def test_closing_the_lead_hands_over(self):
        a, b, c = self.group("a", "b", "c")
        a.close()
        self.assertEqual(b.together(), [b, c])
        self.assertIs(b.together()[0], b)
        self.refresh([b, c])
        self.assertEqual(a.agents, {})


class Bells(Together):
    def test_one_session_in_two_windows_rings_once(self):
        a, = self.group("a")
        a.a.bell = True
        b = a.sibling(self.s["a"].tasks)
        self.draw(b)
        self.assertEqual((a.speaks(), b.speaks()), (True, False))
        self.rung.clear()
        self.s["a"].ask("Which?", "Pick", [("x", "one"), ("y", "two")])
        self.refresh([a, b], 2)
        self.assertEqual(len(self.rung), 1)

    def test_two_sessions_ring_for_themselves(self):
        a, b = self.group("a", "b")
        a.a.bell = True
        self.rung.clear()
        for n in ("a", "b"):
            self.s[n].ask("Which?", "Pick", [("x", "one"), ("y", "two")])
        self.refresh([a, b], 2)
        self.assertEqual(len(self.rung), 2)


class Hidden(Together):
    def setUp(self):
        super().setUp()
        self.a, self.b = self.group("a", "b")
        self.a.a.bell = True
        self.b.set_hidden(True)
        self.b.watch()
        self.w.clock.advance(1)
        self.rung.clear()
        self.assertFalse(self.b.watch(), "nothing happened: no full read")

    def test_work_alone_reads_only_what_was_appended(self):
        seen = self.b.main.last_msg
        self.w.clock.advance(1)
        self.s["b"].tool("Read", "ok", file_path="/x/y.ts")
        with unittest.mock.patch.object(d.Dashboard, "nodes", side_effect=AssertionError("a full read")):
            self.assertFalse(self.b.watch())
        self.assertGreater(self.b.main.last_msg, seen)

    def test_a_question(self):
        self.s["b"].ask("Which?", "Pick", [("x", "one"), ("y", "two")])
        self.w.clock.advance(1)
        self.assertTrue(self.b.watch())
        self.assertEqual(self.b.state, "asking")
        self.assertEqual(len(self.rung), 1)

    def test_a_permission_prompt(self):
        self.s["b"].permission("Bash")
        self.w.clock.advance(1)
        fired = self.b.watch()
        if not fired:                          # a prompt settles a moment later
            self.w.clock.advance(d.Dashboard.HIDDEN_EVERY / 3)
            fired = self.b.watch()
        self.assertTrue(fired)
        self.assertTrue(self.b._ns["main"].perm)
        self.assertEqual(len(self.rung), 1)

    def test_an_agents_failed_turn(self):
        self.s["b"].agents[0].fail()
        self.w.clock.advance(1)
        self.assertTrue(self.b.watch())

    def test_the_main_turn_failed(self):
        self.s["b"].event("StopFailure", error="Overloaded")
        self.w.clock.advance(1)
        self.assertTrue(self.b.watch())
        self.assertTrue(any("turn failed" in t[1] for t in self.b.toasts))

    def test_an_agent_that_reported(self):
        self.s["b"].agents[0].handback("Done.")
        self.w.clock.advance(1)
        self.assertTrue(self.b.watch())
        self.assertTrue(self.b.toasts)
        self.assertEqual(len(self.rung), 1)

    def test_your_turn(self):
        self.s["b"].say("All done.")
        self.s["b"].your_turn()
        self.w.clock.advance(1)
        self.assertTrue(self.b.watch())
        self.assertTrue(self.b._ns["main"].idle)

    def test_the_sessions_end(self):
        self.s["b"].event("SessionEnd", reason="exit")
        self.w.live.discard(self.s["b"].sid)
        self.w.clock.advance(1)
        self.assertTrue(self.b.watch())

    def test_a_command_that_finished(self):
        t = self.s["b"].bg("Build", "npm run build")
        self.w.clock.advance(1)
        self.b.watch()
        self.w.clock.advance(d.Dashboard.HIDDEN_EVERY)
        self.b.watch()                         # seen running
        self.rung.clear()
        t.finish(1)
        self.w.clock.advance(1)
        self.assertTrue(self.b.watch())
        self.assertTrue(any("failed" in x[1] for x in self.b.toasts))

    def test_every_so_often_anyway(self):
        self.w.clock.advance(d.Dashboard.HIDDEN_EVERY)
        self.assertTrue(self.b.watch())

    def test_no_machine_figures_or_peer_reads_while_hidden(self):
        with unittest.mock.patch.object(d.Dashboard, "peer_waits", side_effect=AssertionError), \
                unittest.mock.patch.object(d.Dashboard, "sample_system", side_effect=AssertionError):
            self.w.clock.advance(d.Dashboard.HIDDEN_EVERY)
            self.assertTrue(self.b.watch())

    def test_shown_again_reads_in_full(self):
        self.b.set_hidden(False)
        self.assertTrue(self.b.force)
        self.assertFalse(self.b.hidden)
        self.draw(self.b)


class Vanish(Together):
    def test_an_ended_session_goes_on_drawing(self):
        a, b = self.group("a", "b")
        self.w.live.discard(self.s["b"].sid)
        self.s["b"].event("SessionEnd", reason="exit")
        self.refresh([a, b], 60)
        b.set_hidden(True)
        self.refresh([a, b], 60)
        self.assertTrue(b.session_ended())

    def gone(self, hidden):
        a, b = self.group("a", "b")
        s = self.s["b"]
        s.bg("Build", "npm run build").out("line")
        self.refresh([a, b], 2)
        b.set_hidden(hidden)
        self.w.live.discard(s.sid)
        shutil.rmtree(s.dir)
        shutil.rmtree(s.subagents, ignore_errors=True)
        s.path.unlink()
        s.events_path.unlink()
        for _ in range(3):
            self.refresh([a, b], 20)
        self.draw(b)                           # and drawn as it is

    def test_a_folder_that_vanishes_never_raises(self):
        self.gone(False)

    def test_nor_while_hidden(self):
        self.gone(True)

    def test_deleted_between_stat_and_open(self):
        a, b = self.group("a", "b")
        self.s["b"].tool("Read", "ok", file_path="/x")
        self.s["b"].permission()               # something new in each file, so each is opened
        real = Path.open

        def vanished(path, *args, **kw):
            if self.s["b"].sid in str(path):
                raise FileNotFoundError(2, "gone", str(path))
            return real(path, *args, **kw)

        with unittest.mock.patch.object(Path, "open", vanished):
            self.refresh([a, b], 2)
            b.set_hidden(True)
            self.refresh([a, b], 20)

    def test_a_sibling_on_a_folder_that_is_not_there(self):
        a, = self.group("a")
        ghost = a.sibling(self.w.tmp / "claude-0" / "-x" / stage.uuid_of("ghost") / "tasks")
        self.refresh([a, ghost], 2)
        ghost.set_hidden(True)
        self.refresh([a, ghost], 20)


if __name__ == "__main__":
    unittest.main()
