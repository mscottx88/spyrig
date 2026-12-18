"""A drag let go off the screen, or never let go (a bug the owner reported on a frozen copy: a window dragged
to the screen's edge and let go off it left its docking preview up, and clicks and drags did nothing after it): a
release past the top or left edge counts as on that edge, a drag past any edge is clamped to the workspace, and the next
press ends a drag whose release never came (as a lost focus or a resize do) before acting, as a whole click until a
release is reported again (test_lost_release)."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from spyrig import windows
import dashboard as d
from test_frame import at, dash_in, side_dash
from test_mouse import draw, find
from test_window_keys import WID, torn


def sent(dash, raw: bytes, w=160, h=45):
    """Raw terminal bytes delivered as run_screen delivers them (decoded, matched against the frame on screen, a
    release or a drag through mouse_hold first), a frame drawn after each; the last frame."""
    lines = draw(dash, w, h)
    for k in d.KeyDecoder().feed(raw):
        if isinstance(k, d.Mouse):
            if k.kind not in ("drag", "move") or dash.__dict__.get("btn") is not None:
                k.hit = d.hit_at(lines, k.x, k.y)
            if k.kind in ("release", "drag", "move") and not dash.mouse_hold(k):
                continue
        dash.key(k)
        lines = draw(dash, w, h)
    return lines


def sgr(x, y, b=0, up=False) -> bytes:
    """An SGR report of the 0-based cell (x, y): -1 is the terminal's 0, past the top or left edge."""
    return f"\x1b[<{b};{x + 1};{y + 1}{'m' if up else 'M'}".encode()


def stuck(dash) -> bool:
    """Whether a drag is still held (its preview drawn, the next press and drag swallowed)."""
    desk = dash.desk()
    return any(dash.__dict__.get(k) is not None for k in ("doc_drag", "bar_drag", "btn")) or bool(desk.drag) \
        or desk._gdrag is not None or desk.preview() is not None


class OffScreen(unittest.TestCase):
    """A drag let go off the screen ends where it was let go; a release never reported is ended by the next press,
    which then acts as a fresh one."""

    def test_a_drag_or_release_past_the_top_or_left_edge_counts_as_on_it(self):
        got = d.KeyDecoder().feed(b"\x1b[<0;0;5m\x1b[<0;5;0m\x1b[<32;0;0M\x1b[<0;-3;-2m\x1b[<32;7;3m\x1b[<34;7;3m")
        self.assertEqual([(e.kind, e.x, e.y, e.button) for e in got],
                         [("release", 0, 4, 0), ("release", 4, 0, 0), ("drag", 0, 0, 0), ("release", 0, 0, 0),
                          ("release", 6, 2, 0), ("release", 6, 2, 2)])   # (with the motion bit: still a release)
        self.assertEqual(d.KeyDecoder().feed(b"\x1b[<0;0;5M\x1b[<64;5;0M\x1b[<0;900;5m"), [d.Mouse("release", 899, 4)])

    def test_a_window_let_go_past_each_edge_lands_there_and_the_next_drag_works(self):
        for edge in ("left", "top", "right", "bottom"):
            with self.subTest(edge=edge):
                dash = dash_in()
                dash.key("?"); draw(dash)
                hx, hy = at(dash, "help", 4)
                top, H = dash._ws
                to, off = {"left": ((0, 20), (-1, 20)), "top": ((80, top), (80, -1)), "right": ((159, 20), (200, 20)),
                           "bottom": ((80, 44), (80, 60))}[edge]
                lines = sent(dash, sgr(hx, hy) + sgr(hx + 2, hy + 1, 32) + sgr(*to, 32) + sgr(*off, up=True))
                self.assertFalse(stuck(dash))                    # no drag held, no frost of one left up
                w = dash.desk().win_of("help")
                if edge == "left":
                    self.assertEqual(w.dock, windows.LEFT)
                elif edge == "right":
                    self.assertEqual(w.dock, windows.RIGHT)
                elif edge == "top":
                    self.assertTrue(w.max)
                else:                                            # no edge there: moved, as low as it goes
                    self.assertEqual((w.dock, w.max, sum(dash._rects["help"][1::2])), (None, False, H))
                sent(dash, sgr(*at(dash, "help", 4)) + sgr(70, 16, 32) + sgr(72, 18, 32) + sgr(72, 18, up=True))
                self.assertFalse(stuck(dash))
                self.assertEqual((w.dock, w.max), (None, False))   # the next drag took it off its place
                self.assertEqual(dash.overlay_name(), "help")

    def test_a_tear_off_and_a_splitter_let_go_past_the_edge_end(self):
        dash = dash_in()
        lines = draw(dash)
        x, y = find(lines, lambda m: m.get("label") == "b2")
        sent(dash, sgr(x + 2, y) + sgr(x + 8, y + 2, 32) + sgr(0, 20, 32) + sgr(-1, 20, up=True))
        self.assertFalse(stuck(dash))
        self.assertEqual(dash.desk().win_of("session/b2").dock, windows.LEFT)   # a window at the left edge
        dash = dash_in()                                   # past the bottom (over the window list, off the screen):
        lines = draw(dash)                                   # on the workspace's bottom row, the window's bottom band
        x, y = find(lines, lambda m: m.get("label") == "b2")
        sent(dash, sgr(x + 2, y) + sgr(x + 8, y + 2, 32) + sgr(60, 60, 32) + sgr(60, 70, up=True))
        self.assertFalse(stuck(dash))
        self.assertEqual(dash.__dict__.get("_parts") or {}, {})                         # docked back, not floated
        self.assertEqual(dash._rects["b2"][::2], (0, 160))                       # across the window's bottom
        self.assertEqual(sum(dash._rects["b2"][1::2]), dash._ws[1])
        dash = side_dash()
        lines = draw(dash)
        tx, ty, tw, th = dash._rects["tree"]
        sx, sy = tx + tw - 1, dash._ws[0] + ty + th // 2
        was = dash._rects["tree"][2]
        sent(dash, sgr(sx, sy) + sgr(sx + 3, sy, 32) + sgr(sx + 6, 200, 32) + sgr(sx + 6, 200, up=True))
        self.assertFalse(stuck(dash))
        self.assertEqual(dash._rects["tree"][2], was + 6)   # the line followed the pointer, past the bottom too

    def test_the_next_press_ends_a_drag_whose_release_was_lost_and_acts_fresh(self):
        def node_cell(lines, but=()):
            return find(lines, lambda m: (m.get("hit") or (None,))[0] == "node" and m["hit"][1] not in but)
        with self.subTest(drag="window"):
            dash = torn()
            was = dash._rects[WID]
            hx, hy = at(dash, WID, 4)
            sent(dash, sgr(hx, hy) + sgr(hx + 2, hy + 1, 32) + sgr(159, 20, 32))           # never let go
            self.assertIsNotNone(dash.desk().preview())                                    # the frost is up
            lines = draw(dash)
            x, y, w, h = was
            nx, ny = find(lines, lambda m: (m.get("hit") or (None,))[0] == "node" and m["hit"][1] != dash.sel)
            target = d.hit_at(lines, nx, ny)["hit"][1]
            self.assertFalse(x <= nx < x + w and y <= ny - dash._ws[0] < y + h)
            sent(dash, sgr(nx, ny) + sgr(nx, ny, up=True))
            self.assertFalse(stuck(dash))
            self.assertEqual(dash._rects[WID], was)                            # taken back, not dropped by the release
            self.assertEqual(dash.sel, target)                                 # and the press acted as a fresh click
        with self.subTest(drag="window, then the press grabs it again"):
            dash = dash_in()
            dash.key("w"); draw(dash)
            was = dash._rects["waits"]
            hx, hy = at(dash, "waits", 4)
            sent(dash, sgr(hx, hy) + sgr(hx + 2, hy + 1, 32) + sgr(0, 20, 32))           # never let go
            sent(dash, sgr(hx, hy))                                            # pressed again where its title was: the
            self.assertEqual(dash._rects["waits"], was)                        # drag taken back first, then picked up
            self.assertTrue(dash.picked_up())                                  # (see test_pick_drop)
            sent(dash, sgr(hx + 2, hy + 1, 32) + sgr(hx + 6, hy + 3, 32) + sgr(hx + 6, hy + 3, up=True))
            self.assertFalse(stuck(dash))                                      # a drag reported again moves it, and
            self.assertEqual(dash._rects["waits"], (was[0] + 6, was[1] + 3, *was[2:]))   # its release drops it and
            self.assertFalse(dash.__dict__.get("whole_clicks"))                # ends the whole clicks
            self.assertIsNone(dash.desk().win_of("waits").dock)                # moved, not docked by the stale drag
            dash._click = None                                                 # (a fresh press, not a double-click)
            sent(dash, sgr(hx + 6, hy + 3) + sgr(hx + 8, hy + 4, 32) + sgr(hx + 8, hy + 4, up=True))
            self.assertEqual(dash._rects["waits"], (was[0] + 8, was[1] + 4, *was[2:]))   # and the next drag too
        with self.subTest(drag="a label torn off"):
            dash = dash_in()
            lines = draw(dash)
            x, y = find(lines, lambda m: m.get("label") == "b2")
            sent(dash, sgr(x + 2, y) + sgr(x + 8, y + 2, 32) + sgr(40, 12, 32))           # never let go
            self.assertIsNotNone(dash.doc_drag)
            bx, by, bw, bh = dash._rects["b1"]
            sent(dash, sgr(bx + 5, dash._ws[0] + by + 3) + sgr(bx + 5, dash._ws[0] + by + 3, up=True))
            self.assertFalse(stuck(dash))
            self.assertEqual(dash.__dict__.get("_parts") or {}, {})            # not torn off by the next release
            self.assertEqual(dash.active_pane(), "b1")                         # the press acted
        with self.subTest(drag="a line between panes"):
            dash = side_dash()
            draw(dash)
            tx, ty, tw, th = dash._rects["tree"]
            was = dict(dash._rects)
            sx, sy = tx + tw - 1, dash._ws[0] + ty + th // 2
            sent(dash, sgr(sx, sy) + sgr(sx + 4, sy, 32))                       # never let go
            self.assertNotEqual(dash._rects["tree"], was["tree"])
            bx, by, bw, bh = dash._rects["b1"]
            sent(dash, sgr(bx + 8, dash._ws[0] + by + 3) + sgr(bx + 8, dash._ws[0] + by + 3, up=True))
            self.assertFalse(stuck(dash))
            self.assertEqual(dash._rects["tree"], was["tree"])                 # taken back
        with self.subTest(drag="a button held"):
            dash = dash_in()
            dash.key("w"); draw(dash)
            lines = draw(dash)
            bx, by = find(lines, lambda m: m.get("hit") == ("win", "waits"))
            sent(dash, sgr(bx, by))                                            # a window list entry held, never let go
            self.assertIsNotNone(dash.btn)
            hx, hy = at(dash, "waits", 4)
            sent(dash, sgr(hx, hy) + sgr(hx + 2, hy + 1, 32) + sgr(hx + 10, hy + 4, 32) + sgr(hx + 10, hy + 4, up=True))
            self.assertFalse(stuck(dash))                                      # the button let go (the release was
            self.assertEqual(at(dash, "waits"), (hx - 4 + 10, hy + 4))         # lost), the title picked up, moved,
            self.assertFalse(dash.__dict__.get("whole_clicks"))                # dropped by the
            dash._click = None                                                 # release reported again; the next
            sent(dash, sgr(hx + 10, hy + 4) + sgr(hx + 11, hy + 5, 32) + sgr(hx + 12, hy + 6, 32) + sgr(hx + 12, hy + 6, up=True))
            self.assertFalse(stuck(dash))                                      # drag moves it too
            self.assertEqual(at(dash, "waits"), (hx - 4 + 12, hy + 6))

if __name__ == "__main__":
    unittest.main()
