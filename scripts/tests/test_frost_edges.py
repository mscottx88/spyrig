"""The frosted preview of a drop is cut to the screen (pty check a_resize_mid_tear_off_takes_it_back, under load: a
resize while a pane was held to be torn off left the preview's rect reaching past the narrower screen, and the app died
in draw_frost, ValueError from Segment.divide; it passed alone, so it was taken for a flaky check)."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from rich.segment import Segment
from test_frame import LOOKS, side_dash
from test_mouse import draw


class FrostEdges(unittest.TestCase):

    def test_a_preview_past_any_edge_is_cut_to_the_screen(self):
        for theme, icons in LOOKS:
            for rect in ((60, 5, 40, 8), (-6, 3, 20, 6), (79, 2, 10, 4), (70, 20, 30, 10), (5, 4, 9, 3)):
                for blur in (True, False):
                    with self.subTest(theme=theme, icons=icons, rect=rect, blur=blur):
                        dash = side_dash(theme=theme, icons=icons)
                        out = [list(r) for r in draw(dash, 80, 24)]
                        dash.draw_frost(out, 80, rect, blur=blur)
                        for row in out:
                            self.assertEqual(Segment.get_line_length(row), 80)


if __name__ == "__main__":
    unittest.main()
