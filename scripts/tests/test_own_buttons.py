"""A window docked into a group has its own - □ ✕ beside its name, for it alone; the ones in the group's corner are the
group's. The one hosting the group has them too, but for the session's window."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_frame import LOOKS, find, side_dash, dash_in
from test_mouse import draw


def names(dash, wid, W=160, H=45):
    """The buttons on the screen that are `wid`'s own, left to right."""
    lines = draw(dash, W, H)
    return [n for n in ("pmin", "pmax", "pclose") if find(lines, lambda m: m.get("hit") == (n, wid)) is not None]


def click(dash, what, W=160, H=45):
    lines = draw(dash, W, H)
    x, y = find(lines, lambda m: m.get("hit") == what)
    for kind in ("press", "release"):
        ev = d.Mouse(kind, x, y, 0)
        ev.hit = d.hit_at(lines, x, y)
        dash.mouse(ev)
        dash.mouse_hold(ev)
    draw(dash, W, H)


def with_help(side="bottom", W=160, H=45, **kw):
    """The tree at the session's left, help docked at `side` of both."""
    dash = side_dash(**kw)
    draw(dash, W, H)
    dash.key("?")
    draw(dash, W, H)
    assert dash.desk().dock("help", dash.DOC, None, side)
    draw(dash, W, H)
    return dash


def dialogs():
    """Help and info, info docked under help: no session's window in the group, help hosts it."""
    dash = dash_in()
    draw(dash)
    for k in ("i", "?"):
        dash.raise_keys(dash.DOC)
        dash.key(k)
        draw(dash)
    assert dash.desk().dock("info", "help", None, "right")
    draw(dash)
    return dash


class OwnButtons(unittest.TestCase):
    ALL = ["pmin", "pmax", "pclose"]

    def group(self, dash, host=None):
        return dash.desk().groups[dash.desk().host_of(host or dash.DOC)]

    def test_every_docked_window_has_them_in_every_look(self):
        for theme, icons in LOOKS:
            with self.subTest(theme=theme, icons=icons):
                dash = with_help(theme=theme, icons=icons)
                self.assertEqual(names(dash, "tree"), self.ALL)       # on the group's title line
                self.assertEqual(names(dash, "help"), self.ALL)       # below it
                self.assertEqual(names(dash, dash.DOC), [])

    def test_minus_collapses_it_alone_and_plus_brings_it_back(self):
        dash = with_help()
        was = {k: tuple(v) for k, v in dash.desk().member_rects.items()}
        dash.focus_pane("tree")
        click(dash, ("pmin", "help"))
        self.assertEqual(self.group(dash).collapsed, {"help"})
        self.assertFalse(dash.desk().minimized)
        self.assertEqual(dash.active_pane(), "tree")                  # (the keys stay where they were)
        self.assertEqual(names(dash, "help"), ["pmin", "pclose"])     # + ✕ on its name's line
        click(dash, ("pmin", "help"))
        self.assertEqual({k: tuple(v) for k, v in dash.desk().member_rects.items()}, was)

    def test_square_maximizes_it_in_the_group_and_restores_it(self):
        dash = with_help()
        was = {k: tuple(v) for k, v in dash.desk().member_rects.items()}
        click(dash, ("pmax", "tree"))
        self.assertEqual(list(dash.desk().member_rects), ["tree"])
        self.assertEqual(dash.active_pane(), "tree")
        self.assertEqual(names(dash, "tree"), self.ALL)               # (in the corner now, beside the group's)
        click(dash, ("pmax", "tree"))
        self.assertEqual({k: tuple(v) for k, v in dash.desk().member_rects.items()}, was)

    def test_minus_on_a_maximized_one_collapses_it_in_one_press_and_one_undo(self):
        dash = with_help()
        click(dash, ("pmax", "help"))
        click(dash, ("pmin", "help"))
        self.assertEqual((self.group(dash).max, self.group(dash).collapsed), (None, {"help"}))
        dash.undo()
        self.assertEqual((self.group(dash).max, self.group(dash).collapsed), ("help", set()))

    def test_the_groups_corner_still_minimizes_them_all(self):
        dash = with_help()
        dash.key("W")
        dash.key("m")
        dash.key("esc")
        draw(dash)
        self.assertEqual(len(dash.desk().minimized), 1)
        self.assertNotIn("tree", dash.desk().member_rects)

    def test_the_host_of_a_group_of_dialogs_has_them_too(self):
        dash = dialogs()
        self.assertEqual(dash.desk().host_of("info"), "help")
        self.assertEqual(names(dash, "help"), self.ALL)
        was = {k: tuple(v) for k, v in dash.desk().member_rects.items()}
        click(dash, ("pmin", "help"))
        self.assertEqual(self.group(dash, "help").collapsed, {"help"})
        self.assertIn("info", dash.desk().member_rects)
        self.assertEqual(dash.desk().host_of("help"), "info")         # (the host has the title line: another takes it)
        dash.undo()
        draw(dash)
        self.assertEqual({k: tuple(v) for k, v in dash.desk().member_rects.items()}, was)
        click(dash, ("pmax", "help"))
        self.assertEqual(list(dash.desk().member_rects), ["help"])
        click(dash, ("pmax", "help"))
        self.assertEqual({k: tuple(v) for k, v in dash.desk().member_rects.items()}, was)

    def test_a_narrow_one_keeps_its_name_and_its_close_mark(self):
        dash = side_dash()
        self.assertEqual(names(dash, "tree", 78, 24), ["pclose"])
        self.assertIn("Process tree", d.row_cells(draw(dash, 78, 24)[dash._ws[0]]))


if __name__ == "__main__":
    unittest.main()
