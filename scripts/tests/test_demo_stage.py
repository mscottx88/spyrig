"""The demo film's staged world (demo/stage.py): every scenario builds and renders, shows the states it is there to
show, takes mouse presses and motion like the live screen, and never touches the real home folder."""
import io, os, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "demo"))
import stage
import dashboard as d

REAL_HOME = os.path.expanduser("~")


def tree_text(sc, nid: str, width: int = stage.W, height: int = stage.H) -> str:
    """The sidebar's panel (the process tree) with process nid selected, drawn 200 wide so no row is cut. Since the
    shared borders, a grid box's bottom-border state sits on the line it shares with
    the box below, where the lower box's name and badges win (plan 4.1, open question 3): in a busy grid an upper box's
    state can be off the screen. The tree shows them: each process's state on its row."""
    from rich.console import Console
    dash = sc.dash
    dash.sel = nid
    dash.tree_rows(dash._ns)
    out = io.StringIO()
    Console(file=out, width=200, height=height, force_terminal=False).print(dash.tree_panel(200, height))
    return out.getvalue()


class Scenarios(unittest.TestCase):
    def test_every_scenario_renders_at_the_panel_size_and_three_columns_wide(self):
        for name in stage.SCENARIOS:
            for width, height in ((stage.W, stage.H), (stage.WIDE, 50)):
                with self.subTest(scenario=name, width=width), stage.open_scenario(name) as sc:
                    sc.draw(fresh=True, width=width, height=height)
                    lines, svg = sc.refresh(1, width, height)
                    self.assertEqual(len(lines), height)
                    self.assertTrue(svg.startswith("<svg"))
                    text = stage.plain(lines)
                    self.assertIn("orders-api", text)
                    self.assertNotIn(REAL_HOME, text + svg)

    def test_busy_deep_has_every_state_it_is_there_to_show(self):
        with stage.open_scenario("busy-deep") as sc:
            sc.draw(fresh=True)
            lines, _ = sc.refresh(1)
            ns, h = sc.dash._ns, sc.h
            states = {k: ns[h[k].id if k not in ("redis", "review", "docs", "load") else h[k].agent_id].state
                      for k in ("unit", "tsc", "e2e", "webkit", "redis", "docs", "load")}
            self.assertEqual(states, {"unit": "done", "tsc": "failed", "e2e": "running", "webkit": "queued",
                                      "redis": "waiting", "docs": "failed", "load": "running"})
            self.assertEqual(ns["main"].state, "asking")
            self.assertIn(h["k6"].id, ns)                        # an agent's own command, under its agent
            self.assertEqual(ns[h["k6"].id].owner, h["load"].agent_id)
            self.assertEqual(ns[h["e2e"].id].prog, (68, 120, 1))
            text = stage.plain(lines)
            for want in ("QUESTION FOR YOU", "PERMISSION: Bash", "recovered", "finished agents", "5h 78%"):
                self.assertIn(want, text)
            for want, nid in (("1 failed", h["e2e"].id), ("turn failed", "main"),
                              ("waiting on its background work", h["redis"].agent_id)):   # (see tree_text)
                self.assertIn(want, tree_text(sc, nid))

    def test_many_sessions_lists_six_sessions_in_their_six_states(self):
        with stage.open_scenario("many-sessions") as sc:
            sc.draw(fresh=True)
            sc.key("s")
            text = stage.plain(sc.draw()[0])
            rows = [r for r in sc.dash.picker["rows"]]
            self.assertEqual([r["state"] for r in rows], ["active", "active", "asking", "input", "idle", "dead"])
            for project, *_ in stage.MANY:
                self.assertIn(f"~-{project}", text)
            sc.key("esc", "m")
            text = stage.plain(sc.draw()[0])
            self.assertIn("permission: Bash", text)
            self.assertNotIn("legacy-batch", text)               # the overview lists live sessions only


class Swarm(unittest.TestCase):
    """the live "some screens" are the demo's level of detail: 6–7 busy agents, full boxes."""
    @classmethod
    def setUpClass(cls):
        import time
        t = time.perf_counter()
        cls.cm = stage.open_scenario("swarm")
        cls.sc = cls.cm.__enter__()
        cls.sc.draw(fresh=True, width=stage.WIDE, height=55)
        cls.lines, _ = cls.sc.refresh(1, stage.WIDE, 55)
        cls.narrow, _ = cls.sc.draw(width=stage.W, height=stage.H)
        cls.took = time.perf_counter() - t

    @classmethod
    def tearDownClass(cls):
        cls.cm.__exit__(None, None, None)

    def test_it_builds_and_renders_at_both_sizes_quickly(self):
        self.assertEqual((len(self.lines), len(self.narrow)), (55, stage.H))
        self.assertLess(self.took, 3.0)

    def test_seven_agents_with_full_boxes_ctx_in_range_and_same_file_marks(self):
        ns, dash = self.sc.dash._ns, self.sc.dash
        agents = [n for n in ns.values() if n.kind == "agent"]
        self.assertGreaterEqual(len(agents), 7)
        for n in agents:
            with self.subTest(agent=n.title):
                self.assertGreaterEqual(len(n.lines), 25)                      # enough steps to fill any box
                pct = d.ctx_pct(n.usage.last, dash.ctx(n).compact_at)
                self.assertTrue(75 <= pct <= 92, pct)
        self.assertGreaterEqual(sum(bool(n.same) for n in agents), 3)         # several agents on one file
        text = stage.plain(self.lines)
        for want in ("⇆", "1 recovered", "report unread", "finished agents (1)", "5h 64%"):
            self.assertIn(want, text)
        with stage.open_scenario("swarm") as sc:
            sc.draw(fresh=True, width=stage.WIDE, height=55)
            tree = tree_text(sc, "main", stage.WIDE, 55)                      # (see tree_text)
            for want in ("your turn", "waiting on its background work", "turn failed", "74/120"):
                self.assertIn(want, tree)
        body = [r for r in text.splitlines()[4:] if "│" in r]
        self.assertGreater(sum(r.count(" ▸ ") + r.count(" • ") for r in body), 80)   # boxes full of steps

    def test_the_states_and_the_tree(self):
        ns, h = self.sc.dash._ns, self.sc.h
        state = lambda k: ns[h[k].agent_id].state
        self.assertEqual([state(k) for k in ("limiter", "review", "e2e", "redis", "perf", "docs", "load")],
                         ["running", "running", "running", "running", "waiting", "reported", "failed"])
        self.assertTrue(ns[h["docs"].agent_id].unread)
        self.assertGreaterEqual(len(self.sc.dash.kids(ns, "main")), 8)       # seven agents and the deploy monitor
        self.assertEqual(ns[h["gate"].id].prog[:2], (74, 120))

    def test_two_builds_draw_the_same_grid_and_tree(self):
        def frames():
            out = []
            for view in ("grid", "tree"):
                with stage.open_scenario("swarm", view=view) as sc:
                    sc.draw(fresh=True)
                    out.append(stage.plain(sc.refresh(1)[0]))
            return out
        self.assertEqual(frames(), frames())


class Interaction(unittest.TestCase):
    def test_a_press_on_a_box_selects_it(self):
        with stage.open_scenario("pair") as sc:
            sc.draw(fresh=True)
            lines, _ = sc.refresh(1)
            aid = sc.h["redis"].agent_id
            at = stage.find(lines, lambda m: m.get("hit") == ("node", aid))
            self.assertIsNotNone(at)
            sc.click(lines, *at)
            self.assertEqual(sc.dash.sel, aid)

    def test_a_finish_between_two_refreshes_sweeps_and_a_rising_bar_shimmers(self):
        with stage.open_scenario("busy-deep") as sc:
            sc.draw(fresh=True)
            e2e = sc.h["e2e"]
            e2e.tests(10, start=68)
            sc.refresh(1)
            an = sc.dash.animator()
            self.assertEqual(an.advanced.get(e2e.id), sc.clock.t)      # progress rose: the bar shimmers
            e2e.tests(42, start=78).finish(0)                          # 1 test failed: a failure sweep
            sc.h["redis-it"].out(" Tests  12 passed (12)").finish(0)    # an agent's own command: a success sweep
            sc.refresh(1)
            self.assertEqual(an.celebrations.get(e2e.id), (sc.clock.t, False))
            self.assertEqual(an.celebrations.get(sc.h["redis-it"].id), (sc.clock.t, True))
            frames = sc.burst(0.2, fps=10)                              # animation frames read nothing new
            self.assertEqual(len(frames), 2)


class Hermetic(unittest.TestCase):
    def test_the_world_is_the_only_home_and_everything_is_restored(self):
        before = (os.environ.get("HOME"), d.time.time, d.datetime, d.live_session_ids, d.motion_fx.Rain)
        with stage.open_scenario("solo") as sc:
            root = sc.world.root
            self.assertEqual(Path.home(), sc.world.home)
            self.assertTrue(str(d.claude_dir()).startswith(str(root)))
            self.assertEqual([str(p) for p in d.claude_tmp_roots()][0], str(sc.world.tmp / f"claude-{os.getuid()}"))
            self.assertTrue(all(str(s).startswith(str(root)) for s in d.sessions()))
            self.assertEqual(d.time.time(), stage.T0)
        self.assertEqual(before, (os.environ.get("HOME"), d.time.time, d.datetime, d.live_session_ids, d.motion_fx.Rain))
        self.assertFalse(root.exists())

    def test_the_same_scenario_draws_the_same_frame(self):
        def frame():
            with stage.open_scenario("busy-deep") as sc:
                sc.draw(fresh=True)
                return stage.plain(sc.refresh(1)[0])
        self.assertEqual(frame(), frame())


if __name__ == "__main__":
    unittest.main()
