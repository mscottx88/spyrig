"""A box pulled out of the session's window goes back into it: by Enter or a double-click on the empty page, by docking
it into the empty session's window, and by Put back in its window in the menus; each is one undo step."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_frame import dash_in
from test_mouse import draw
from test_details_window import opened
from test_window_keys import torn
from test_shared_borders import cells

SIZES = ((160, 45), (78, 24), (46, 20))
NO_BOX = d.Dashboard.NO_BOX


def emptied(W=160, H=45, way="edge"):
    """Every box closed but main, which is pulled out: the session's window has no box."""
    dash = dash_in()
    dash.deploys = None
    draw(dash, W, H)
    for b in [b for b in dash.order if b != "main"]:
        dash.shut()[b] = None
    dash.panes_changed()
    draw(dash, W, H)
    assert dash.tear_off("main", ("edge", "L") if way == "edge" else ("float",), (2, 4, 40, 12), dash.pane_undo())
    draw(dash, W, H)
    if dash.desk().assist:       # the session's window chosen from the fill offer: beside it
        dash.desk().choose(0)
        draw(dash, W, H)
    return dash


def text(dash, W, H):
    lines = draw(dash, W, H)
    return "\n".join("".join(cells(lines, y)) for y in range(H))


def press(dash, lines, X, Y, kinds=("press", "release")):
    for kind in kinds:
        ev = d.Mouse(kind, X, Y, 0)
        ev.hit = d.hit_at(lines, X, Y)
        dash.mouse(ev) if kind == "press" else (dash.mouse_hold(ev) or dash.mouse(ev))


class PutBack(unittest.TestCase):

    def home(self, dash, W=160, H=45):
        draw(dash, W, H)
        self.assertFalse(dash.boxes_out())
        self.assertEqual(list(dash.doc_grid().panes), ["main"])
        self.assertEqual(dash.active_pane(), "main")
        self.assertNotIn("session/main", dash._rects)

    def out(self, dash, W=160, H=45):
        draw(dash, W, H)
        self.assertEqual(dash.boxes_out(), ["session/main"])
        self.assertIn(NO_BOX, dash.doc_grid().panes)

    def test_enter_on_the_empty_page_and_one_undo(self):
        for W, H in SIZES:
            with self.subTest(size=(W, H)):
                dash = emptied(W, H)
                was = dash._rects["session/main"]
                self.assertIn("puts", text(dash, W, H))
                self.assertNotIn("put back", text(dash, W, H))      # (main's window has the keys: Enter zooms it)
                dash.raise_keys(dash.DOC)
                self.assertIn("put back", text(dash, W, H))
                dash.key("enter")
                self.home(dash, W, H)
                dash.undo()
                self.out(dash, W, H)
                self.assertEqual(dash._rects["session/main"], was)

    def test_a_double_click_on_the_empty_page(self):
        dash = emptied()
        dash.raise_keys(dash.DOC)
        lines = draw(dash)
        x, y, w, h = dash._rects[NO_BOX]
        at = x + w - 5, dash._ws[0] + y + h // 2
        press(dash, lines, *at)
        self.out(dash)
        press(dash, draw(dash), *at)
        self.home(dash)

    def test_w_d_into_the_empty_session_window_and_one_undo(self):
        dash = emptied(way="float")
        dash.key("W"); dash.key("d")
        self.home(dash)
        dash.undo()
        self.out(dash)
        self.assertIsNone(dash.desk().host_of("session/main"))

    def test_a_drop_on_the_empty_session_window(self):
        dash = emptied(way="float")
        lines = draw(dash)
        desk, top = dash.desk(), dash._ws[0]
        x, y, w, h = dash._rects["session/main"]
        press(dash, lines, x + w // 2, top + y, ("press",))
        for X, Y in ((90, top + 20), (157, top + 20), (155, top + 20)):
            press(dash, lines, X, Y, ("drag",))
            if desk.hover and desk.hover[0] == "dock":
                break
        self.assertEqual((desk.hover or ("",))[0], "dock")
        press(dash, lines, X, Y, ("release",))
        self.home(dash)
        dash.undo()
        self.out(dash)

    def test_docked_beside_boxes_it_stays_a_window(self):
        dash = torn()
        dash.key("W"); dash.key("d"); draw(dash)
        self.assertIn("session/b2", dash.boxes_out())
        self.assertEqual(dash.desk().host_of("session/b2"), dash.desk().host_of(dash.DOC))

    def test_put_back_leaves_the_other_windows(self):
        dash = torn()
        dash.key("?"); draw(dash)
        was = dash._rects["help"]
        self.assertEqual(dash.put_back("session/b2"), "put back")
        draw(dash)
        self.assertIn("b2", dash.doc_grid().panes)
        self.assertEqual(dash._rects["help"], was)
        self.assertEqual(dash.put_back("session/b2"), "nothing to put back")

    def test_a_process_windows_details(self):
        dash, wid, part = opened()
        self.assertTrue(dash.tear_off(part, ("float",), [20, 5, 80, 15], dash.pane_undo(owner=wid))); draw(dash)
        self.assertEqual(dash.put_back(part), "put back"); draw(dash)
        self.assertIsNone(dash.part_window(part))
        self.assertIn(part, dash.grid_of(wid).open_panes())
        dash.undo(); draw(dash)
        self.assertEqual(dash.part_window(part), part)

    def test_the_menus_offer_it_only_for_a_part_pulled_out(self):
        dash = torn()
        item = lambda items: next(i for i in items if i.label.replace("&", "") == "Put back in its window")
        on = lambda i: i.enabled() if callable(i.enabled) else i.enabled
        rows = {i.label.strip(): i for i in dash.pane_menu()}
        got = {name: on(item(i.submenu() if callable(i.submenu) else i.submenu)) for name, i in rows.items()}
        self.assertEqual(sum(got.values()), 1, got)


if __name__ == "__main__":
    unittest.main()
