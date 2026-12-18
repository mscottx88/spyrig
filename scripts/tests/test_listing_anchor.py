"""A listing scrolled back keeps its place as output is appended. The
offset was counted back from the newest line, so every line appended slid the view on by one."""
import sys, unittest
from pathlib import Path

from rich.text import Text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_frame import dash_in
from test_mouse import draw, find
from test_off_screen import sent, sgr
from test_shared_borders import cells


def box_text(dash, lines, pane):
    x, y, w, h = dash._rects[pane]
    top = dash._ws[0] + y
    return ["".join(cells(lines, r))[x:x + w] for r in range(top, top + h)]


THUMB = "\u2588"   # the scroll bar's thumb (its track is the border's line)


def thumb(rows):
    """Where the scroll bar's thumb is drawn: (row, column) of each of its cells."""
    return [(y, x) for y, r in enumerate(rows) for x, c in enumerate(r) if c == THUMB]


def append(n, k, start):
    n.lines.extend(Text(f"appended line {start + i}") for i in range(k))


class ScrolledBackStays(unittest.TestCase):

    def check(self, dash, pane, nid):
        lines = draw(dash)
        x, y, w, h = dash._rects[pane]
        sent(dash, sgr(x + w // 2, dash._ws[0] + y + h // 2, 64) * 4)   # the wheel up: back from the newest
        self.assertGreater(dash.box_scroll(nid), 0)
        lines = draw(dash)
        before = first = box_text(dash, lines, pane)
        n = dash._ns[nid] if nid in dash._ns else dash._boxes[nid]
        for round_ in range(3):
            append(n, 5, 5 * round_)
            lines = draw(dash)
            after = box_text(dash, lines, pane)
            text = lambda rows: [r.replace(THUMB, "\u2502") for r in rows[1:-1]]   # inside the borders, the thumb as track
            self.assertEqual(text(after), text(before), f"round {round_}: the lines shown moved")
            before = after
        self.assertNotEqual(thumb(after), thumb(first), "the scroll bar was not adjusted")   # (a small one's thumb
        return lines                                                                          # moves a cell at a time)

    def test_a_grid_box(self):
        dash = dash_in()
        lines = draw(dash)
        big = max((n for n in dash._boxes.values()), key=lambda n: len(n.lines))
        for i in range(60):
            big.lines.append(Text(f"line {i}"))
        draw(dash)
        self.check(dash, big.id, big.id)

    def test_a_box_at_the_newest_line_still_follows(self):
        dash = dash_in()
        dash.sel = "b2"
        lines = draw(dash)
        n = dash._ns[dash.sel]
        self.assertEqual(dash.box_scroll(dash.sel), 0)
        append(n, 3, 0)
        lines = draw(dash)
        self.assertIn("appended line 2", "\n".join(box_text(dash, lines, dash.sel)))   # the newest shown
        self.assertEqual(dash.box_scroll(dash.sel), 0)


if __name__ == "__main__":
    unittest.main()
