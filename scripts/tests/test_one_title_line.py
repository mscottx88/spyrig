"""One title line per window (phase 1 of the workspace redesign):
the session's window's title line carries the main session's figures (model, cost, ctx), so the main session's box
under it does not repeat them; and a box alone on its page has the title line for its top line, its name a label
there and its figures at the line's right, as the tree's and zoom's top panes do."""
import re, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_frame import dash_in
from test_mouse import draw
from test_shared_borders import cells

W, H = 160, 45
COST = re.compile(r"(💲|\$) ?\d|Opus")   # the cost (any icon set) or the model badge: the figures


def row(lines, y):
    return "".join(cells(lines, y))


def only(dash, text):
    """The grid filtered to `text` (the main session's box always stays), as a refresh leaves the filter's input."""
    dash._ns_all = dict(dash._ns)
    dash.key("/")
    for c in text:
        dash.key(d.Typed(c))
    dash.key("enter")
    return draw(dash, W, H)


class OneTitleLine(unittest.TestCase):

    def test_the_main_box_does_not_repeat_the_figures_its_window_shows(self):
        for at in ("top", "bottom"):
            with self.subTest(gauge_at=at):
                dash = dash_in()
                dash.main.titles["ai-title"] = "Sign-on session resume"
                dash.gauge_at = at
                lines = draw(dash, W, H)
                y0 = dash._ws[0]
                self.assertIn("Sign-on session resume", row(lines, y0))
                self.assertRegex(row(lines, y0), COST)                     # the window's line: the session's cost
                x, y, w, _h = dash._rects["main"]
                box_top = row(lines, y0 + y)[x:x + w]
                self.assertIn("main session", box_top)
                self.assertNotRegex(box_top, COST)                          # the box's own line: not again
                self.assertNotIn("ctx", box_top)

    def test_a_box_alone_on_its_page_is_on_the_title_line(self):
        dash = dash_in()
        dash.main.titles["ai-title"] = "Sign-on session resume"
        dash.deploys = None
        lines = only(dash, "main")
        self.assertEqual(list(dash._rects), ["main"])
        y0 = dash._ws[0]
        top = row(lines, y0)
        self.assertIn("Sign-on session resume", top)
        self.assertIn("main session", top)                                  # its name, a label on the window's line
        self.assertRegex(top, COST)
        self.assertEqual(dash._rects["main"][1], 0)
        below = "\n".join(row(lines, y) for y in range(y0 + 1, y0 + 4))
        self.assertNotIn("main session", below)                             # no second title line
        self.assertNotRegex(below, COST)

    def test_a_subagent_alone_shows_its_own_figures_not_the_sessions(self):
        dash = dash_in()
        dash.deploys = None
        draw(dash, W, H)
        self.assertTrue(dash.tear_off("main", ("float",), (2, 30, 60, 10), dash.pane_undo()))
        draw(dash, W, H)
        dash.raise_keys(dash.DOC)                  # the session's window has the keys, as a click on it gives them
        self.assertTrue(dash.session_front())      # (/ filters only from the session's window)
        lines = only(dash, "a1")
        self.assertEqual([p for p in dash._rects if p != "session/main"], ["a1"])
        top = row(lines, dash._ws[0])
        n = dash._ns["a1"]
        self.assertIn(n.title[:12], top)
        want = dash.top_forms(n)[0].plain.strip() if dash.top_forms(n) else ""
        self.assertIn(want[:20], top)                                       # the lone box's figures
        self.assertEqual(top.count(n.title[:12]), 1)                        # named once

    def test_a_session_with_no_title_says_main_session_once(self):
        for theme, icons in (("phosphor", "emoji"), ("mono", "ascii"), ("terminal", "symbols")):
            with self.subTest(theme=theme):
                dash = dash_in(theme=theme, icons=icons)
                dash.deploys = None
                lines = only(dash, "main")
                self.assertEqual(row(lines, dash._ws[0]).count("main session"), 1)

    def test_the_main_box_in_a_window_of_its_own_keeps_its_figures(self):
        dash = dash_in()
        draw(dash, W, H)
        self.assertTrue(dash.tear_off("main", ("float",), (2, 20, 100, 10), dash.pane_undo()))
        lines = draw(dash, W, H)
        x, y, w, _h = dash._rects["session/main"]
        self.assertRegex(row(lines, dash._ws[0] + y)[x:x + w], COST)


class HostsTitle(unittest.TestCase):
    """A group's host has its title in its own span (design tree-drill T0.3): a window docked into the session's window
    at its left (as the process tree will be) has its label over its own column, and the session's title starts right
    of it, over the boxes."""

    def test_a_member_docked_at_the_left_keeps_its_label_and_the_title_moves_right(self):
        for theme, icons in (("phosphor", "emoji"), ("mono", "ascii"), ("terminal", "symbols")):
            with self.subTest(theme=theme):
                dash = dash_in(theme=theme, icons=icons)
                dash.main.titles["ai-title"] = "Sign-on session resume"
                draw(dash, W, H)
                dash.key("?"); draw(dash, W, H)
                self.assertTrue(dash.desk().dock("help", dash.DOC, None, "left"))
                lines = draw(dash, W, H)
                top = row(lines, dash._ws[0])
                hx, _hy, hw, _hh = dash.desk().member_rects["help"]
                sx = dash.desk().member_rects[dash.DOC][0]
                self.assertEqual(sx, hx + hw - 1, "the session's window right of help, one line between")
                at = top.find("Sign-on")
                self.assertGreater(at, sx, "the session's title is over its own span, right of help's line")
                self.assertLess(top.find("help"), sx, "help's label is over its own column")
                self.assertGreaterEqual(top.find("help"), hx + 2)


if __name__ == "__main__":
    unittest.main()
