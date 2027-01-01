"""The frame's side lines run its whole height: beside the workspace too, its first
and last columns are the frame's lines, and a window's line that reaches one meets it in a tee (├ ┤), so the frame and
the windows share their lines. It was broken: the session window drew its own corners there, the frame's sides
stopping above it and starting again below it."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_frame import LOOKS, dash_in, down, side_dash
from test_mouse import draw, release
from test_shared_borders import cells


def glyphs(dash):
    return d.JOINTS[dash.th["box"]]


def check_sides(case, dash, lines, W, H, what=""):
    """Every row between the frame's top and bottom: the first cell the frame's vertical or a ├ where a line comes in
    from the right, the last a vertical or a ┤ where one comes in from the left; nothing else (no corner, no text)."""
    t = glyphs(dash)
    ascii_box = getattr(d.box, dash.th["box"]).ascii           # (a box drawn in ASCII dots its lines while moved)
    lines_in = d.line_chars(dash.th["box"], dash.icon_set() == "ascii" or ascii_box)
    for y in range(1, H - 1):
        row = cells(lines, y)
        case.assertEqual(len(row), W, f"{what} row {y}")
        case.assertIn(row[0], (t["vertical"], t["row_left"]), f"{what} row {y}: {row[:12]!r}")
        case.assertIn(row[-1], (t["vertical"], t["row_right"]), f"{what} row {y}: {row[-12:]!r}")
        if row[0] == t["row_left"] and t["row_left"] != t["vertical"]:
            case.assertIn(row[1], lines_in, f"{what} row {y}: a tee with no line coming in: {row[:12]!r}")
        if row[-1] == t["row_right"] and t["row_right"] != t["vertical"]:
            case.assertIn(row[-2], lines_in, f"{what} row {y}: a tee with no line coming in: {row[-12:]!r}")


def views(theme, icons):
    yield "grid", dash_in(theme=theme, icons=icons)
    yield "side", side_dash(theme=theme, icons=icons)
    z = dash_in(theme=theme, icons=icons)
    z.key("enter")
    yield "zoom", z


class Sides(unittest.TestCase):

    def test_the_frames_sides_run_its_whole_height_in_every_view_and_look(self):
        for theme, icons in LOOKS:
            for view, dash in views(theme, icons):
                for W, H in ((160, 45), (93, 52), (78, 52), (40, 12)):
                    with self.subTest(theme=theme, icons=icons, view=view, size=(W, H)):
                        check_sides(self, dash, draw(dash, W, H), W, H, view)

    def test_the_session_windows_top_and_bottom_lines_meet_the_frame(self):
        for theme, icons in LOOKS:
            with self.subTest(theme=theme, icons=icons):
                dash = side_dash(theme=theme, icons=icons)
                lines = draw(dash)
                t = glyphs(dash)
                top, avail = dash._ws
                first, last = cells(lines, top), cells(lines, top + avail - 1)
                self.assertEqual((first[0], first[-1]), (t["row_left"], t["row_right"]))
                self.assertEqual((last[0], last[-1]), (t["row_left"], t["row_right"]))
                for y in (top - 1, top + avail):                       # the frame's rows round it: plain sides
                    self.assertEqual(cells(lines, y)[0], t["vertical"])

    def test_dialogs_floating_and_docked_at_either_side_keep_the_frame_whole(self):
        for theme, icons in LOOKS:
            for side in (None, "left", "right"):
                with self.subTest(theme=theme, icons=icons, side=side):
                    dash = side_dash(theme=theme, icons=icons)
                    draw(dash)
                    dash.key("?")
                    draw(dash)
                    if side:
                        self.assertTrue(dash.desk().dock("help", dash.DOC, None, side))
                    check_sides(self, dash, draw(dash), 160, 45, f"help {side}")
                    dash.key("o")                                       # settings over it, floating
                    check_sides(self, dash, draw(dash), 160, 45, f"help {side} + settings")

    def test_a_part_torn_off_and_window_mode_keep_the_frame_whole(self):
        dash = side_dash()
        draw(dash)
        dash.focus_pane("b2")
        self.assertEqual(dash.undock("b2"), "undocked")                     # a box, a window of its own
        check_sides(self, dash, draw(dash), 160, 45, "box out")
        dash.key("W")                                                         # window mode's marks over it
        check_sides(self, dash, draw(dash), 160, 45, "window mode")
        dash.key("esc")

    def test_the_side_cells_keep_the_clicks_the_windows_put_there(self):
        """A press on the frame's side beside a window does what it did on that window's own line."""
        def edge_metas(lines):
            out = []
            for row in lines:
                segs = [s for s in row if not s.control and s.text]
                m = lambda s: (s.style.meta or {}) if s.style is not None else {}
                out.append((m(segs[0]), m(segs[-1])))
            return out
        for view in ("grid", "side"):
            with self.subTest(view=view):
                dash = dash_in() if view == "grid" else side_dash()
                dash.key("?")
                draw(dash)
                self.assertTrue(dash.desk().dock("help", dash.DOC, None, "left"))
                keep = d.Frame.side_lines
                try:
                    d.Frame.side_lines = lambda *a: []
                    want = edge_metas(draw(dash))
                finally:
                    d.Frame.side_lines = keep
                got = edge_metas(draw(dash))
                self.assertEqual(got, want)
                self.assertTrue(any(a or b for a, b in want), "no window put a click on the edge: nothing checked")

    def test_a_collapsed_strips_mark_beside_the_side_is_no_line(self):
        # (ASCII's + is a corner and text both: the strip's + beside the frame's side drew a tee there; pty check
        # a_collapsed_strip_opens, 120x40 mono ascii)
        for theme, icons in LOOKS:
            with self.subTest(theme=theme, icons=icons):
                for docked in (False, True):                                     # a strip across, a strip down the side
                    dash = dash_in(theme=theme, icons=icons)
                    draw(dash, 120, 40)
                    dash.focus_pane("b2")
                    if docked:
                        dash.key("ctrl_left"); draw(dash, 120, 40)               # a column of its own at the left side
                    dash.key("ctrl_down")
                    lines = draw(dash, 120, 40)
                    x, y, w, h = dash._rects["b2"]
                    self.assertLessEqual(w if docked else h, 3 if docked else 2)
                    check_sides(self, dash, lines, 120, 40, "collapsed strip")

    def test_a_seam_held_mid_drag_keeps_the_sides_plain(self):
        # (the parts being moved draw dashed lines; the dashed vertical at the side was taken for a line coming in:
        # a tee on every row of them; pty checks grid_drag_the_border_between_boxes and the like)
        for theme, icons in LOOKS:
            with self.subTest(theme=theme, icons=icons):
                dash = side_dash(theme=theme, icons=icons)
                lines = draw(dash)
                x, y, w, h = dash._rects["b2"]
                Y = dash._ws[0] + y
                row = cells(lines, Y)
                X = next(k for k in range(x + w - 3, x, -1) if row[k] == glyphs(dash)["horizontal"])
                down(dash, lines, X, Y)
                release(dash, X, Y - 3, kind="drag")
                lines = draw(dash)
                self.assertIsNotNone(dash.__dict__.get("doc_drag"))
                check_sides(self, dash, lines, 160, 45, "mid-drag")
                release(dash, X, Y - 3)

    def test_a_narrower_frame_puts_its_tees_on_its_own_last_column(self):
        # (the side rows were cached with the tee's column: the same row ends at 160 then 80 wide gave the blend a
        # joint at x=159 on an 80-wide screen, and the real one at 79 went unblended; test_frame_cache found it)
        got = []
        keep = d.blend_joints
        try:
            d.blend_joints = lambda out, pts, *a, **k: got.append((len(out), max(x for x, _y in pts)))
            for W, H in ((160, 45), (80, 24), (120, 30)):
                dash = side_dash(theme="phosphor")
                draw(dash, W, H)
                self.assertLessEqual(got[-1][1], W - 1, (W, H))
                self.assertEqual(got[-1][1], W - 1, (W, H))            # the session window's line meets the side
        finally:
            d.blend_joints = keep

    def test_the_header_and_footer_rows_are_unchanged(self):
        dash = side_dash()
        lines = draw(dash)
        top, avail = dash._ws
        for y in (*range(1, top), *range(top + avail, 44)):
            self.assertEqual(cells(lines, y)[0], glyphs(dash)["vertical"])


if __name__ == "__main__":
    unittest.main()
