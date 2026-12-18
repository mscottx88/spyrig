"""A release the terminal never sends (a bug the owner reported, root-caused from their capture of VS Code's
terminal): a drag let go past the right edge, over the Claude Code panel, sends no release at all, and after
it the terminal sends presses with no release and no motion, which re-sending the mouse modes does not cure (their
reset capture). A press while an earlier one has had no release: the release was lost; a held drag is taken
back, and from then on every press is a whole click (press and release) until a release is reported again. The tests
replay the owner's captured bytes."""
import ast, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_frame import at, dash_in
from test_mouse import draw, find
from test_off_screen import sent, sgr, stuck

HERE = Path(__file__).resolve().parent


def captured(name: str) -> tuple[bytes, int, int]:
    """A capture's raw bytes (one `<seconds> b'...'` line per read; the first line names the size), and its size."""
    lines = (HERE / "data" / name).read_text().splitlines()
    size = lines[0].split("columns=")[1]
    w, h = int(size.split(",")[0]), int(size.split("lines=")[1].rstrip(")"))
    reads = [ast.literal_eval(ln.split(None, 1)[1].split("  ")[0]) for ln in lines[1:]
             if ln.split(None, 1)[1:] and ln.split(None, 1)[1].startswith("b'")]
    return b"".join(r for r in reads if r != b"q"), w, h   # (the last read is the q that quit)


class LostRelease(unittest.TestCase):

    def test_a_drag_let_go_past_the_right_edge_then_presses_only_each_press_is_a_click(self):
        """The window list's entry (a button: it acts on the release) works by presses alone after the lost release."""
        dash = dash_in()
        dash.key("w"); draw(dash)
        hx, hy = at(dash, "waits", 4)
        sent(dash, sgr(hx, hy) + sgr(hx + 2, hy + 1, 32) + sgr(159, 20, 32))   # to the last column; never let go
        lines = draw(dash)
        bx, by = find(lines, lambda m: m.get("hit") == ("win", "waits"))
        sent(dash, sgr(bx, by))                       # a press only: the lost release ends the drag, the press clicks
        self.assertFalse(stuck(dash))
        self.assertTrue(dash.whole_clicks)
        first = dash.desk().win_of("waits").min
        sent(dash, sgr(bx, by))                       # again, a press only: the entry acts again
        self.assertFalse(stuck(dash))
        self.assertNotEqual(dash.desk().win_of("waits").min, first)

    def test_a_key_hint_and_the_menu_act_on_presses_alone(self):
        dash = dash_in()
        dash.key("w"); draw(dash)
        hx, hy = at(dash, "waits", 4)
        sent(dash, sgr(hx, hy) + sgr(hx + 2, hy + 1, 32) + sgr(159, 20, 32))   # never let go
        lines = draw(dash)
        kx, ky = find(lines, lambda m: m.get("hit") == ("key", "?"))
        sent(dash, sgr(kx, ky))
        self.assertEqual(dash.overlay_name(), "help")                          # the hint acted as its key
        self.assertFalse(stuck(dash))

    def test_a_real_release_ends_the_whole_clicks_and_drags_work_again(self):
        dash = dash_in()
        dash.key("w"); draw(dash)
        was = dash._rects["waits"]
        hx, hy = at(dash, "waits", 4)
        sent(dash, sgr(hx, hy) + sgr(hx + 2, hy + 1, 32) + sgr(159, 20, 32))   # never let go
        sent(dash, sgr(hx, hy))                                                # a whole click on its title
        self.assertTrue(dash.whole_clicks)
        self.assertEqual(dash._rects["waits"], was)                            # taken back, then clicked: not moved
        sent(dash, sgr(hx, hy, up=True))                                       # a release is reported again
        self.assertFalse(dash.whole_clicks)
        sent(dash, sgr(hx, hy) + sgr(hx + 2, hy + 1, 32) + sgr(hx + 6, hy + 3, 32) + sgr(hx + 6, hy + 3, up=True))
        self.assertFalse(stuck(dash))
        self.assertEqual(dash._rects["waits"], (was[0] + 6, was[1] + 3, *was[2:]))   # a drag moves it again

    def test_presses_with_their_releases_are_never_whole_clicks(self):
        dash = dash_in()
        lines = draw(dash)
        bx, by, bw, bh = dash._rects["b2"]
        for _ in range(3):
            sent(dash, sgr(bx + 5, dash._ws[0] + by + 3) + sgr(bx + 5, dash._ws[0] + by + 3, up=True))
        self.assertFalse(dash.__dict__.get("whole_clicks", False))

    def test_a_right_press_whose_release_never_comes_costs_no_drag(self):
        # (VS Code's context menu may keep the right button's release; only the left button counts)
        dash = dash_in()
        dash.key("w"); draw(dash)
        was = dash._rects["waits"]
        hx, hy = at(dash, "waits", 4)
        sent(dash, sgr(80, 30, 2))                                             # a right press; no release
        sent(dash, sgr(hx, hy) + sgr(hx + 2, hy + 1, 32) + sgr(hx + 6, hy + 3, 32) + sgr(hx + 6, hy + 3, up=True))
        self.assertFalse(dash.__dict__.get("whole_clicks", False))
        self.assertEqual(dash._rects["waits"], (was[0] + 6, was[1] + 3, *was[2:]))   # the drag moved it

    def test_the_owners_captures_replayed(self):
        for name in ("mouse-capture.log", "mouse-capture-reset.log"):
            with self.subTest(capture=name):
                raw, w, h = captured(name)
                dash = dash_in()
                sent(dash, raw, w, h)
                self.assertFalse(stuck(dash))                                  # no drag held, no frost left up
                self.assertTrue(dash.whole_clicks)                             # the presses that followed: clicks
                self.assertIsNone(dash.__dict__.get("btn"))
                lines = draw(dash, w, h)                                       # and a press alone still acts
                kx, ky = find(lines, lambda m: m.get("hit") == ("key", "?"))
                sent(dash, sgr(kx, ky), w, h)
                self.assertEqual(dash.overlay_name(), "help")


if __name__ == "__main__":
    unittest.main()
