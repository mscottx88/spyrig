"""Two bugs the owner found in a frozen copy: the listing could be torn off in the stacked (narrow) tree
layout, though it has no title bar (now the sidebar's); and the fill offer, after a window docked at the left edge, ignored a press on its
entry because the session's window under it took the press."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_frame import at, dash_in, side_dash
from test_mouse import draw, find
from test_off_screen import sent, sgr, stuck


class ListingIsNoGrip(unittest.TestCase):
    """(The listing is gone; the session's
    window that took its place is no label in any layout. The tree beside it was labelless too until it became a
    window: its label "Process tree" is its grip, as any docked member's is.)"""

    def test_the_session_has_no_label_in_any_layout_and_the_tree_has_its_own(self):
        for w, h in ((160, 45), (93, 52), (78, 52)):
            with self.subTest(size=(w, h)):
                dash = side_dash()
                lines = draw(dash, w, h)
                self.assertIsNone(find(lines, lambda m: m.get("label") == dash.DOC))
                self.assertIsNotNone(find(lines, lambda m: m.get("label") == dash.TREE))

class FillOffer(unittest.TestCase):
    """A window docked at an edge offers to fill the rest; a press on the offer's entry chooses it, wherever the
    windows under it are (reproduced at 93x52 with the details docked at the left edge)."""

    def offer(self, w, h):
        dash = dash_in()
        dash.key("o"); draw(dash, w, h)
        sx, sy = at(dash, "settings", 4)
        sent(dash, sgr(sx, sy) + sgr(sx + 2, sy + 1, 32) + sgr(0, 20, 32) + sgr(0, 20, up=True), w, h)
        self.assertIsNotNone(dash.desk().assist)                      # the offer is up
        return dash

    def test_a_press_on_the_offers_entry_chooses_it(self):
        for w, h in ((160, 45), (93, 52)):
            with self.subTest(size=(w, h)):
                dash = self.offer(w, h)
                desk = dash.desk()
                slot = desk.assist["slots"][0]
                a, b, row, n = desk.offer_rows()[0]
                draw(dash, w, h)
                sent(dash, sgr(a + 1, dash._ws[0] + row) + sgr(a + 1, dash._ws[0] + row, up=True), w, h)
                self.assertIsNone(desk.assist)                        # chosen: the offer is gone
                self.assertEqual(desk.win_of(dash.DOC).dock, slot)    # and the session's window fills the slot

    def test_a_press_elsewhere_closes_the_offer_and_acts(self):
        dash = self.offer(160, 45)
        x, y, _w, _h = dash._rects["settings"]                        # the window docked at the left, beside the offer
        lines = draw(dash)
        cell = (x + 5, dash._ws[0] + y + 6)
        row = d.hit_at(lines, *cell)["hit"]
        self.assertEqual(row[0], "set")
        sent(dash, sgr(*cell) + sgr(*cell, up=True))
        self.assertIsNone(dash.desk().assist)                         # the offer closed
        self.assertEqual(dash.settings["i"], row[1])                  # and the press acted: the row is selected

if __name__ == "__main__":
    unittest.main()
