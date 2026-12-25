"""The session's window is a window like any other: it opens filling the workspace; + or a double-click on its title
restores it to a window of its own that moves, sizes, docks and minimizes, alone too; + again maximizes it; it stays
where it was put, across a restart too; W r puts it back. Window mode's commands act on it alone as on one of several.
Before, alone, its title line only took the keys, its + did nothing, and a c s said there was one window."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from spyrig import windows
from test_frame import side_dash, dash_in
from test_mouse import draw, press, release
from test_frame import down


def doc(dash):
    return dash.desk().win_of(dash.DOC)


def full(dash):
    return tuple(doc(dash).rect) == (0, 0, dash.desk().W, dash.desk().H)


def title_cell(dash, lines):
    """A cell of the session window's title line off its label and buttons: on its line, a third of the way in."""
    x, y, w, h = doc(dash).rect
    return x + w // 3, dash._ws[0] + y


def button(dash, name):
    x, y, w, h = doc(dash).rect
    first, _end = windows.buttons(x, w, close=dash.desk().closable(doc(dash)))[name]   # (a member docked: its ✕, D6)
    return first, dash._ws[0] + y


def double(dash, x, y):
    dash._click = None
    press(dash, draw(dash), x, y)
    press(dash, draw(dash), x, y)
    return draw(dash)


class SessionWindow(unittest.TestCase):

    def test_it_opens_filling_the_workspace(self):
        for make in (dash_in, side_dash):
            dash = make()
            draw(dash)
            self.assertTrue(full(dash))

    def test_a_double_click_on_its_title_restores_it_and_another_maximizes_it(self):
        dash = side_dash()
        lines = draw(dash)
        double(dash, *title_cell(dash, lines))
        self.assertFalse(full(dash))
        self.assertEqual(doc(dash).state, "float")
        was = tuple(doc(dash).rect)
        for _ in range(3):                                           # alone, it stays where it was put
            draw(dash)
        self.assertEqual(tuple(doc(dash).rect), was)
        double(dash, *title_cell(dash, draw(dash)))
        self.assertTrue(full(dash))
        self.assertEqual(doc(dash).state, "max")
        double(dash, *title_cell(dash, draw(dash)))                  # back where it floated
        self.assertEqual(tuple(doc(dash).rect), was)

    def test_its_plus_restores_and_maximizes_it(self):
        dash = dash_in()
        draw(dash)
        press(dash, draw(dash), *button(dash, "max"))
        self.assertEqual(doc(dash).state, "float")
        press(dash, draw(dash), *button(dash, "max"))
        self.assertEqual(doc(dash).state, "max")

    def test_restored_it_moves_by_its_title_and_minimizes(self):
        dash = side_dash()
        double(dash, *title_cell(dash, draw(dash)))
        x, y, w, h = doc(dash).rect
        tx, ty = title_cell(dash, draw(dash))
        lines = draw(dash)
        down(dash, lines, tx, ty)
        release(dash, tx + 6, ty + 3, kind="drag")
        release(dash, tx + 6, ty + 3)
        draw(dash)
        self.assertEqual(tuple(doc(dash).rect)[:2], (x + 6, y + 3))
        press(dash, draw(dash), *button(dash, "min"))
        self.assertTrue(doc(dash).min)

    def test_window_mode_acts_on_it_alone(self):
        for k, want in (("c", "float"), ("x", "float"), ("t", None), ("m", "min")):
            with self.subTest(key=k):
                dash = side_dash()
                draw(dash)
                dash.key("W")
                dash.key(k)
                dash.key("esc")
                draw(dash)
                self.assertNotIn("one window", dash.flash_text() or "")
                if want is not None:
                    self.assertEqual(doc(dash).state, want)
        dash = side_dash()
        draw(dash)
        dash.key("W"); dash.key("ctrl_left"); dash.key("esc")
        draw(dash)
        self.assertEqual(doc(dash).state, "dock")

    def test_every_window_minimized_w_m_and_w_x_bring_one_back(self):
        """Every window minimized (the session's alone, or with a part window): W m and W x act on the window with the
        keys, bringing it back (x maximized), and never on a pane of a window not drawn (they collapsed and maximized
        the hidden session window's panes, saying so, with nothing on screen)."""
        for k, want in (("m", "restored"), ("x", "maximized")):
            for setup in ("alone", "with a part window"):
                with self.subTest(key=k, setup=setup):
                    if setup == "alone":
                        dash = side_dash()
                        draw(dash)
                    else:
                        from test_window_keys import torn
                        dash = torn()
                        dash.key("W"); dash.key("m"); dash.key("esc")
                        draw(dash)
                    dash.key("W"); dash.key("m"); dash.key("esc")
                    draw(dash)
                    self.assertEqual(dash.desk().view, [])                    # nothing on screen
                    dash.key("W"); dash.key(k)
                    self.assertEqual(dash.flash_text(), want)
                    dash.key("esc")
                    draw(dash)
                    self.assertTrue(full(dash))
                    self.assertFalse(doc(dash).min)
                    g = dash.doc_grid()
                    self.assertEqual((sorted(g.collapsed), g.max), ([], None))

    def test_reset_puts_it_back(self):
        dash = side_dash()
        double(dash, *title_cell(dash, draw(dash)))
        self.assertFalse(full(dash))
        dash.key("W"); dash.key("r"); dash.key("esc")
        draw(dash)
        self.assertTrue(full(dash))

    def test_where_it_was_put_is_saved_and_it_opens_there_again(self):
        dash = side_dash()
        double(dash, *title_cell(dash, draw(dash)))
        rec = dash.group_record()
        self.assertIn("session", rec)
        frac = rec["session"]["free"]
        self.assertTrue(all(0 <= v <= 1 for v in frac))
        again = side_dash()
        again.a.windows = {"group": rec}
        again.__dict__.pop("_group_loaded", None)
        draw(again)
        draw(again)
        self.assertEqual(doc(again).state, "float")
        self.assertEqual(tuple(doc(again).rect), tuple(doc(dash).rect))
        dash.key("W"); dash.key("r"); dash.key("esc")
        draw(dash)
        self.assertNotIn("session", dash.group_record() or {})            # back filling the workspace: nothing to keep


if __name__ == "__main__":
    unittest.main()
