"""Redesign phase 3, step 3.1: the saved `tree_sidebar` setting replaces `view`; a saved "view" still loads."""
import argparse, json, sys, tempfile, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
from test_dashboard import _settings_dash


def _ns(**kw):
    return argparse.Namespace(**{"theme": None, "interval": None, "active_only": None, "gauge_at": None, "bell": None,
                                 "stale": None, "context_window": None, "view": None, **kw})


class Load(unittest.TestCase):
    def load(self, raw):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            p.write_text(json.dumps(raw))
            return d.load_prefs(p)

    def test_a_saved_view_of_tree_loads_as_the_sidebar_on_and_grid_as_off(self):
        self.assertEqual(self.load({"view": "tree"}), {"tree_sidebar": True})
        self.assertEqual(self.load({"view": "grid"}), {"tree_sidebar": False})

    def test_tree_sidebar_wins_over_a_view_saved_beside_it(self):
        self.assertEqual(self.load({"view": "tree", "tree_sidebar": False}), {"tree_sidebar": False})
        self.assertEqual(self.load({"view": "grid", "tree_sidebar": True}), {"tree_sidebar": True})

    def test_a_bad_value_is_ignored_and_a_bad_tree_sidebar_leaves_view_to_say(self):
        self.assertEqual(self.load({"view": "zoom"}), {})
        self.assertEqual(self.load({"tree_sidebar": "yes"}), {})
        self.assertEqual(self.load({"tree_sidebar": 1}), {})
        self.assertEqual(self.load({"tree_sidebar": "yes", "view": "tree"}), {"tree_sidebar": True})

    def test_it_round_trips_and_the_default_is_off(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            d.save_prefs({"tree_sidebar": True}, p)
            self.assertEqual(d.load_prefs(p), {"tree_sidebar": True})
        self.assertIs(d.PREF_DEFAULTS["tree_sidebar"], False)
        self.assertNotIn("view", d.PREF_DEFAULTS)


class Flag(unittest.TestCase):
    def test_view_tree_and_grid_set_the_sidebar_for_the_run_over_the_saved_one(self):
        a = _ns(view="tree"); d.resolve_prefs(a, {"tree_sidebar": False})
        self.assertIs(a.tree_sidebar, True)
        a = _ns(view="grid"); d.resolve_prefs(a, {"tree_sidebar": True})
        self.assertIs(a.tree_sidebar, False)

    def test_no_flag_takes_the_saved_one_else_the_default(self):
        a = _ns(); d.resolve_prefs(a, {"tree_sidebar": True})
        self.assertIs(a.tree_sidebar, True)
        a = _ns(); d.resolve_prefs(a, {})
        self.assertIs(a.tree_sidebar, False)

    def test_the_flag_is_not_run_only_the_next_change_saves_it(self):
        a = _ns(view="tree"); d.resolve_prefs(a, {})
        self.assertNotIn("tree_sidebar", a.run_only)


class Start(unittest.TestCase):
    def test_the_sidebar_pref_sets_how_a_dashboard_starts_and_view_reaches_it_through_the_flag(self):
        # (phase 4: sidebar_wanted reads tree_sidebar alone; --view sets it in resolve_prefs, the flag's one reader)
        for ns, tree in ((_ns(tree_sidebar=True), True), (_ns(tree_sidebar=False), False),
                         (_ns(view="tree"), True), (_ns(view="grid"), False),
                         (_ns(), False), (_ns(tree_sidebar=False, view="tree"), False),
                         (_ns(tree_sidebar=True, view="grid"), True)):
            with self.subTest(ns=vars(ns)):
                d.resolve_prefs(ns, {})
                self.assertIs(d.sidebar_wanted(ns), tree)
                dash = _settings_dash()
                dash.open_state(d.sidebar_wanted(ns))
                self.assertEqual((dash.sidebar, dash.side_focus), (tree, tree))   # (the tree is the sidebar: never a view)

    def test_what_is_saved_is_the_sidebar_and_no_view(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            with unittest.mock.patch.object(d, "PREFS", p):
                for tree in (True, False):
                    dash = _settings_dash(remember=True)
                    dash.sidebar = tree
                    dash.remember()
                    raw = json.loads(p.read_text())
                    self.assertIs(raw["tree_sidebar"], tree)
                    self.assertNotIn("view", raw)


if __name__ == "__main__":
    unittest.main()
