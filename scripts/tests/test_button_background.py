"""Every cell has the theme's background. The session window's - and maximize/restore on its title line were the one
run there drawn without the window's base style, so they had no background color and showed the terminal's own (VS
Code's gray) on every theme that paints one."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_frame import dash_in, side_dash, zoom_dash
from test_mouse import draw

THEMES = [t for t, th in d.THEMES.items() if th["bg"] != "default"]


def bare(lines) -> list:
    """(x, y, text) of each run drawn with no background color."""
    out = []
    for y, segs in enumerate(lines):
        x = 0
        for s in segs:
            if s.control:
                continue
            if s.text and (s.style is None or s.style.bgcolor is None):
                out.append((x, y, s.text))
            x += d.cell_len(s.text)
    return out


def scenes(theme):
    yield "grid", dash_in(theme=theme)
    yield "sidebar", side_dash(theme=theme)
    yield "zoom", zoom_dash(theme=theme)
    dash = side_dash(theme=theme)                                   # the screenshot's: the session window restored,
    draw(dash)                                                      # a box in a window of its own
    dash.desk().command("x", dash.DOC)
    draw(dash)
    dash.tear_off("b2", ("float",), (60, 20, 60, 14), dash.pane_undo())
    yield "restored, a part torn off", dash


class EveryCellHasTheBackground(unittest.TestCase):

    def test_no_cell_falls_back_to_the_terminals_background(self):
        self.assertTrue(THEMES)
        for theme in THEMES:
            for name, dash in scenes(theme):
                with self.subTest(theme=theme, scene=name):
                    self.assertEqual(bare(draw(dash)), [])

    def test_the_session_windows_buttons_have_it(self):
        dash = side_dash(theme="phosphor")
        lines = draw(dash)
        bg = d.Style.parse(f"on {dash.th['bg']}").bgcolor
        y0 = dash._ws[0]
        x, segs = 0, []
        for s in lines[y0]:
            if not s.control:
                segs.append((x, s))
                x += d.cell_len(s.text)
        marks = [s for _x, s in segs if d.icon("restore", dash.icon_set()) in s.text or s.text.strip().startswith("-")]
        self.assertTrue(marks, "no buttons on the session window's title line")
        for s in marks:
            self.assertEqual(s.style.bgcolor, bg, repr(s.text))


if __name__ == "__main__":
    unittest.main()
