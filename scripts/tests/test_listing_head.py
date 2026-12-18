"""The listing's header: the process's figures sit fixed at the top of a process
window's listing, a rule line under them; the details keep only the line's text. A short listing keeps LIST_KEEP lines:
the figures drop from the bottom, the rule with the last one. The grid's boxes have no header."""
import sys, unittest
from pathlib import Path

from rich.text import Text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_frame import LOOKS, dash_in, zoom_dash
from test_mouse import draw, plain, press
from test_shared_borders import cells
from proc_help import proc_z, shown, zpart


def agent(dash, view="zoom"):
    """The fixture's agent a1 (it has figures) selected, with 60 lines."""
    dash._ns["a1"].lines = [Text(f"a1 line {i}") for i in range(60)]
    dash.sel = "a1"
    if view == "zoom":
        dash.key("enter")
    return dash


def pane_rows(dash, lines, p):
    """The text of a pane's rows inside its borders."""
    x, y, w, h = dash._rects[p]
    top = dash._ws[0] + y
    return ["".join(cells(lines, r)[x + 1:x + w - 1]) for r in range(top + 1, top + h - 1)]


def rule_at(rows) -> int | None:
    """The row of the header's rule (a row of the theme's horizontal line), None: no rule."""
    return next((i for i, r in enumerate(rows) if len(r.strip()) > 10 and set(r.strip()) <= set("─━═-")), None)


class Header(unittest.TestCase):

    def test_zooms_listing_has_it_too(self):
        dash = agent(dash_in(), "zoom")
        lines = draw(dash)
        rows = pane_rows(dash, lines, zpart(dash))
        self.assertIn("tokens to auto-compact", rows[0])
        r = rule_at(rows)
        self.assertIsNotNone(r)
        self.assertIn("a1 line 59", rows[-1])
        self.assertNotIn("tokens to auto-compact", " ".join(pane_rows(dash, lines, zpart(dash, "detail"))))

    def test_a_grid_box_and_a_process_without_figures_have_none(self):
        dash = dash_in()
        dash._ns["a1"].lines = [Text(f"a1 line {i}") for i in range(60)]
        lines = draw(dash)
        self.assertNotIn("tokens to auto-compact", "\n".join(plain(lines, y) for y in range(len(lines))))
        dash = dash_in()                                                       # b2, a command: no figures, no rule
        dash._ns["b2"].lines = [Text(f"line {i}") for i in range(60)]
        dash.sel = "b2"
        dash.key("enter")
        rows = pane_rows(dash, draw(dash), zpart(dash))
        self.assertIsNone(rule_at(rows))
        self.assertIn("line", rows[0])

    def test_a_short_listing_keeps_three_lines_and_drops_figures_from_the_bottom(self):
        full = None
        dash = agent(dash_in())                                                # one fixture: its error times are
        for h in range(60, 14, -1):                                            # "now", so a new one each height
            with self.subTest(height=h):                                       # could tick a second over
                lines = draw(dash, 93, h)
                rows = pane_rows(dash, lines, zpart(dash))
                r = rule_at(rows)
                listed = [x for x in rows if "a1 line" in x]
                if r is None:                                                  # no header at all: the list only
                    self.assertFalse(any("auto-compact" in x for x in rows))
                    continue
                self.assertGreaterEqual(len(listed), d.Dashboard.LIST_KEEP)
                full = full or rows[:r]
                self.assertEqual(rows[:r], full[:r])                           # the top rows stay; the bottom go

    def test_a_click_on_a_line_under_the_header_picks_that_line(self):
        dash = agent(dash_in(), "zoom")
        lines = draw(dash)
        rows = pane_rows(dash, lines, zpart(dash))
        r = rule_at(rows)
        x, y, w, h = dash._rects[zpart(dash)]
        want = int(rows[r + 3].split("a1 line ")[1].split()[0])
        press(dash, lines, x + 4, dash._ws[0] + y + 1 + r + 3)
        self.assertEqual(proc_z(dash)["cursor"], want)

    def test_a_click_on_zooms_header_its_rule_or_the_search_line_moves_no_cursor(self):
        # (it moved the cursor to a line above the view: the row offset went negative; step-4 review)
        for search in (None, "line"):
            with self.subTest(search=search):
                dash = agent(dash_in(), "zoom")
                draw(dash)
                if search:
                    dash.key("/")
                    for ch in search:
                        dash.key(d.Typed(ch))
                    dash.key("enter")
                for _ in range(3):
                    dash.key("up")
                lines = draw(dash)
                rows = pane_rows(dash, lines, zpart(dash))
                r = rule_at(rows)
                x, y, w, h = dash._rects[zpart(dash)]
                for i in range(r + 1 + bool(search)):                     # the header, the rule, the search line
                    lines = draw(dash)
                    was = proc_z(dash)["cursor"]
                    dash._click = None
                    press(dash, lines, x + 4, dash._ws[0] + y + 1 + i)
                    self.assertEqual((shown(dash), proc_z(dash)["cursor"]), ("zoom", was), f"row {i}: {rows[i].strip()[:30]}")
                    self.assertEqual(proc_z(dash)["focus"], "list")              # it only gives the list the keys

    def test_a_search_keeps_the_header_and_lists_under_it(self):
        dash = agent(dash_in(), "zoom")
        draw(dash)
        dash.key("/")
        for ch in "line 5":
            dash.key(d.Typed(ch))
        rows = pane_rows(dash, draw(dash), zpart(dash))
        r = rule_at(rows)
        self.assertIn("tokens to auto-compact", rows[0])                       # the figures are not searched
        self.assertIn("of 60 lines", rows[r + 1])                              # the search line, under the rule
        self.assertTrue(all("line 5" in x for x in rows[r + 2:] if x.strip()))


if __name__ == "__main__":
    unittest.main()
