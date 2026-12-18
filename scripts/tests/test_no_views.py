"""Redesign phase 4: one workspace, no view modes. The tree view and the zoom view are gone (a sidebar, phase 3; a process
window, phase 2), so nothing is drawn or laid out "for a view" any more: no function takes the view's kind."""
import argparse, inspect, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d


class NoViewKind(unittest.TestCase):
    def test_the_drawing_path_takes_no_view_kind(self):
        for name in ("workspace", "draw_pane", "doc_layout", "doc_grid", "doc_pane", "doc_mins", "shared_window",
                     "window_scaffold", "window_title", "doc_title"):
            with self.subTest(name=name):
                self.assertNotIn("kind", inspect.signature(getattr(d.Dashboard, name)).parameters)


class NoViewState(unittest.TestCase):
    def test_a_dashboard_has_no_view_and_no_view_kind(self):
        from test_frame import dash_in
        from test_mouse import draw
        dash = dash_in()
        draw(dash)
        self.assertFalse(hasattr(d.Dashboard, "view_kind"))
        self.assertNotIn("view", dash.__dict__)
        dash.open_state(True)
        self.assertNotIn("view", dash.__dict__)
        self.assertNotIn("kind", inspect.signature(d.Dashboard.part_windows).parameters)

    def test_a_label_held_carries_no_view(self):
        from test_frame import dash_in, at, down
        from test_mouse import draw
        dash = dash_in()
        lines = draw(dash)
        x, y = at(dash, "b2", 6)
        down(dash, lines, x, y)
        self.assertIsNotNone(dash.doc_drag)
        self.assertNotIn("view", dash.doc_drag)

    def test_no_dash_module_reads_a_view(self):
        here = Path(__file__).resolve().parents[1] / "spyrig"
        for f in sorted(here.glob("dash_*.py")):
            text = f.read_text()
            for word in ("view_kind", "self.view ", "self.view,", "self.view=", "pv.view", '"view": self'):
                with self.subTest(module=f.name, word=word):
                    self.assertNotIn(word, text)


class NoViewFallback(unittest.TestCase):
    def test_only_the_flag_reads_view(self):
        """sidebar_wanted reads tree_sidebar alone; --view reaches it through resolve_prefs."""
        self.assertIs(d.sidebar_wanted(argparse.Namespace(view="tree")), False)
        self.assertIs(d.sidebar_wanted(argparse.Namespace(tree_sidebar=True, view="grid")), True)
        for view, saved in (("tree", False), ("grid", True)):
            with self.subTest(view=view):
                a = argparse.Namespace(view=view)
                d.resolve_prefs(a, {"tree_sidebar": saved})
                self.assertIs(a.tree_sidebar, view == "tree")
                self.assertIs(d.sidebar_wanted(a), view == "tree")


if __name__ == "__main__":
    unittest.main()
