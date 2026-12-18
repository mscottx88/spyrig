"""A grid filter that leaves only boxes in windows of their own (random play seed 127: the main session's box torn off,
then "/ W" matching no other box): the session's window shows one page saying so. It drew the last page's grid instead,
whose boxes the filter had taken away, and the app died on the first of them (KeyError in draw_pane)."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_frame import dash_in
from test_mouse import draw
from test_shared_borders import cells


class FilterLeavesOnlyTornOffBoxes(unittest.TestCase):

    def test_the_session_window_says_so_and_the_filter_cleared_brings_the_boxes_back(self):
        for W, H in ((160, 45), (60, 22)):
            with self.subTest(size=(W, H)):
                dash = dash_in()
                dash.deploys = None                                    # (as in seed 127: no deploys pane)
                draw(dash, W, H)
                self.assertTrue(dash.tear_off("main", ("float",), (2, 4, 40, 12), dash.pane_undo()))
                draw(dash, W, H)
                dash._ns_all = dict(dash._ns)                       # (as a refresh leaves it: the filter's input)
                dash.raise_keys(dash.DOC)              # the session's window has the keys, as a click on it gives them
                self.assertTrue(dash.session_front())  # (/ filters only from the session's window)
                dash.key("/")
                for c in "zzz":                                    # matches no box: only main is kept, in its window
                    dash.key(c)
                lines = draw(dash, W, H)
                self.assertEqual(list(dash.doc_grid().panes), [d.Dashboard.NO_BOX])
                text = "\n".join("".join(cells(lines, y)) for y in range(H))
                self.assertIn("window of its own", text)
                x, y, w, h = dash._rects[d.Dashboard.NO_BOX]               # a wheel, a click on it: nothing to do
                X, Y = x + w - 3, dash._ws[0] + y + h // 2       # (right of main's window: at 60x22 it covers the middle)
                self.assertIs(dash.desk().hit(X, Y)[0], dash.desk().win_of(dash.DOC))
                for kind in ("wheel_down", "wheel_up", "press", "release"):
                    ev = d.Mouse(kind, X, Y, 0)
                    ev.hit = d.hit_at(lines, X, Y)
                    dash.mouse(ev)
                    lines = draw(dash, W, H)
                dash.key("esc"); dash.key("esc")                   # the filter cleared: the boxes again
                draw(dash, W, H)
                self.assertNotIn(d.Dashboard.NO_BOX, dash.doc_grid().panes)
                self.assertIn("a1", dash.doc_grid().panes)


if __name__ == "__main__":
    unittest.main()
