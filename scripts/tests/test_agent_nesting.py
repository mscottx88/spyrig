"""An agent started by another agent sits under it in the tree, at any depth: from its meta.json's parentAgentId. The
agents above one at work wait and stay listed; one whose parent is hidden moves up to the nearest agent that shows."""
import json, os, sys, time, unittest, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard as d
from spyrig import export
from test_allprocs import bg_result, call, m, result
from test_attention import AID, SessionCase

CHILD, GRAND = "a" + "c" * 16, "a" + "d" * 16


class Nesting(SessionCase):
    def setUp(self):
        self.s = self.session()
        self.s.dash.a.stale = 5   # minutes a finished one stays
        self.now = time.time()
        self.s.write(self.s.main, m("user", self.now - 3600, "Go"))

    def agent(self, aid, parent=None, ended=0.0, reported=False, meta=True):
        """An agent at work, or one that ended its turn (or reported) `ended` seconds ago."""
        path = self.s.agent.parent / f"agent-{aid}.jsonl"
        rows = [m("user", self.now - 3000, "Work"), call(self.now - 2900, "r1", "Read", file_path="x")]
        if reported:
            rows.append(call(self.now - ended, "h1", "SubagentHandback", message="done"))
        elif ended:
            rows.append(m("assistant", self.now - ended, "Waiting for it."))
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        os.utime(path, (self.now - ended,) * 2)
        link = self.s.tasks / f"{aid}.output"
        if not link.is_symlink():
            link.symlink_to(path)
        if meta:
            path.with_suffix(".meta.json").write_text(json.dumps(
                {"description": aid, "spawnDepth": 1, **({"parentAgentId": parent} if parent else {})}))
        return path

    def owners(self, ns):
        return {k: n.owner for k, n in ns.items() if k != "main"}

    def test_each_agent_sits_under_the_one_that_started_it(self):
        self.agent(AID), self.agent(CHILD, AID), self.agent(GRAND, CHILD)
        ns = self.s.nodes()
        self.assertEqual(self.owners(ns), {AID: "main", CHILD: AID, GRAND: CHILD})
        self.assertEqual(self.s.dash.tree_ids(ns), ["main", AID, CHILD, GRAND])
        boxes = {b["id"]: (b["parent"], b["depth"]) for b in export.snapshot(self.s.dash, ns)["boxes"]}
        self.assertEqual(boxes[GRAND], (CHILD, 3))

    def test_the_agents_above_one_at_work_wait_and_stay_listed(self):
        self.agent(AID, ended=2400), self.agent(CHILD, AID, ended=1800), self.agent(GRAND, CHILD)
        ns = self.s.nodes()
        self.assertEqual({k: ns[k].state for k in (AID, CHILD, GRAND)}, {AID: "waiting", CHILD: "waiting", GRAND: "running"})

    def test_a_reported_parent_stays_while_a_command_deep_under_it_runs(self):
        out = self.s.tasks / "bdeep0001.output"
        out.write_text("tick\n")
        self.agent(AID, ended=2400, reported=True), self.agent(CHILD, AID, ended=1800, reported=True)
        path = self.agent(GRAND, CHILD, ended=1200, reported=True)
        self.s.write(path, call(self.now - 1300, "b1", "Bash", run_in_background=True, command="tick", description="Tick"),
                     result(self.now - 1300, "b1", bg_result("bdeep0001", out)), m("assistant", self.now - 1200, "Waiting."))
        os.utime(path, (self.now - 1200,) * 2)
        for hide in (False, True):
            with self.subTest(hide_finished=hide), \
                    unittest.mock.patch.object(d, "open_files", return_value={str(out.resolve()): [101]}):
                self.s.dash.active_only = hide
                self.assertEqual(self.s.dash.tree_ids(self.s.nodes()), ["main", AID, CHILD, GRAND, "bdeep0001"])

    def test_with_nothing_alive_they_all_hide(self):
        for aid, up in ((AID, None), (CHILD, AID), (GRAND, CHILD)):
            self.agent(aid, up, ended=1200)
        self.assertEqual(set(self.s.nodes()), {"main"})

    def test_one_whose_parent_is_hidden_moves_up_to_the_nearest_that_shows(self):
        self.agent(AID), self.agent(CHILD, AID, ended=1200, reported=True), self.agent(GRAND, CHILD, ended=60, reported=True)
        self.assertEqual(self.owners(self.s.nodes()), {AID: "main", GRAND: AID})
        self.agent(AID, ended=1200, reported=True)
        self.s.dash.load(self.s.tasks)
        self.assertEqual(self.owners(self.s.nodes()), {GRAND: "main"})

    def test_hide_finished_moves_a_failed_one_up(self):
        self.agent(AID), self.agent(CHILD, AID, ended=60, reported=True), self.agent(GRAND, CHILD, ended=60)
        dash = self.s.dash
        dash.active_only = True
        dash.apply_signals = lambda ns, now: setattr(ns[GRAND], "state", "failed")
        ns = self.s.nodes()
        self.assertEqual(self.owners(ns), {AID: "main", GRAND: AID})
        self.assertIn(GRAND, dash.tree_ids(ns))

    def test_no_meta_yet_and_an_unknown_parent_are_the_sessions(self):
        self.agent(AID, meta=False)
        self.assertEqual(self.owners(self.s.nodes()), {AID: "main"})
        self.agent(CHILD), self.agent(AID, CHILD)
        self.assertEqual(self.owners(self.s.nodes()), {CHILD: "main", AID: CHILD}, "read once the file is there")
        self.agent(GRAND, "a" + "0" * 16)
        self.assertEqual(self.s.nodes()[GRAND].owner, "main")

    def test_a_loop_in_damaged_files_hides_nobody(self):
        self.agent(AID, CHILD), self.agent(CHILD, AID), self.agent(GRAND, CHILD)
        ns = self.s.nodes()
        self.assertEqual(set(self.s.dash.tree_ids(ns)), {"main", AID, CHILD, GRAND})


if __name__ == "__main__":
    unittest.main()
