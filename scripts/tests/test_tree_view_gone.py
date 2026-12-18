"""Redesign phase 3, step 3.5: the tree view is deleted (since 3.4 nothing reaches it: `v` shows the process tree as a
sidebar of the session window). What went with it: its panes (tree:box, tree:text), its screens and key rows, its
details state and its saved window layout; the tree is one pane of the session window, the sidebar."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from spyrig import prefs, windows
from test_frame import dash_in, side_dash
from test_mouse import draw


class Gone(unittest.TestCase):
    def test_no_tree_view_panes_screens_or_layout_remain(self):
        for name in ("tree:box", "tree:text", "treebox", "treebox:text"):
            self.assertNotIn(name, d.Dashboard.PANE_NAMES)
            self.assertNotIn(name, d.KEY_SCREENS)
        self.assertNotIn("tree:text", d.KEY_SCREENS)
        self.assertFalse({"tree:box", "tree:text"} & windows.FIXED)
        self.assertNotIn("tree", prefs.SAVED_WINDOWS)
        for attr in ("tree", "tree_box", "tree_text_focus", "tree_text_shown", "tree_box_focus", "text_z", "tree_find_kept",
                     "tree_search_key", "DOC_PANES"):
            self.assertFalse(hasattr(d.Dashboard, attr), attr)

    def test_a_dashboard_has_no_tree_view_state(self):
        dash = dash_in()
        draw(dash)
        for attr in ("tt", "tree_box"):
            self.assertNotIn(attr, dash.__dict__)
        self.assertFalse(hasattr(dash, "view") or hasattr(dash, "view_kind"))   # (no views at all: phase 4)

    def test_the_tree_is_one_pane_of_the_session_window_the_sidebar(self):
        dash = side_dash()
        self.assertIn("tree", dash._rects)
        self.assertFalse({"tree:box", "tree:text"} & set(dash._rects))
        self.assertTrue(dash.sidebar)


if __name__ == "__main__":
    unittest.main()
