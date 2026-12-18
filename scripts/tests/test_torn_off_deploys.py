"""The deploys box (--gh) torn off the session's window into a window of its own is drawn there. It vanished until W r: its part window was kept only while its part was a listed process (`order`),
which the deploys box never is, so neither its window nor its box at home was drawn."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_frame import dash_in
from test_mouse import draw
from test_shared_borders import cells

WID = f"{d.Dashboard.DOC}/deploys"


def deploys_dash():
    dash = dash_in()
    dash.deploys = {"o/r": ["run 1 ok"]}
    return dash


def text(lines, H):
    return "\n".join("".join(cells(lines, y)) for y in range(H))


class TornOffDeploys(unittest.TestCase):

    def test_it_is_drawn_in_its_window_and_listed(self):
        for W, H in ((160, 45), (220, 55)):   # (the deploys box on the first page)
            with self.subTest(size=(W, H)):
                dash = deploys_dash()
                draw(dash, W, H)
                self.assertIn("deploys", dash._rects)
                self.assertTrue(dash.tear_off("deploys", ("float",), (10, 5, 40, 10), dash.pane_undo()))
                lines = draw(dash, W, H)
                self.assertIn(WID, dash.part_windows())
                self.assertIn(WID, dash._rects)                     # its window, drawn
                self.assertNotIn("deploys", dash._rects)            # not also at home
                self.assertIn("run 1 ok", text(lines, H))
                self.assertIn(WID, [w.on for w in dash.desk().view])

    def test_closing_its_window_sends_it_home_closed_and_reset_brings_it_back(self):
        dash = deploys_dash()
        draw(dash)
        dash.tear_off("deploys", ("float",), (10, 5, 40, 10), dash.pane_undo())
        draw(dash)
        dash.close_pane(WID)
        draw(dash)
        self.assertNotIn(WID, dash._rects)
        self.assertIn("deploys", dash.shut())
        dash.arrange_panes("r")
        draw(dash)
        self.assertIn("deploys", dash._rects)

    def test_without_deploys_its_window_is_not_drawn(self):
        dash = deploys_dash()
        draw(dash)
        dash.tear_off("deploys", ("float",), (10, 5, 40, 10), dash.pane_undo())
        draw(dash)
        dash.deploys = None                                         # (the --gh runs went: nothing to show)
        draw(dash)
        self.assertNotIn(WID, dash.part_windows())
        self.assertNotIn(WID, dash._rects)


if __name__ == "__main__":
    unittest.main()
