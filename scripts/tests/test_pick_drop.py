"""Drags after a lost release: a button let go over the Claude Code panel
leaves VS Code's terminal sending only presses, with no release and no motion with a button held (their capture,
data/mouse-capture.log). Under any-event tracking (?1003h) it still reports motion with no
button (data/mouse-capture-1003.log), so while it is in that state the app turns that on, a press that starts a drag
picks it up, the moves pull it, and the next press drops it where that press is; Esc puts it back."""
import sys, unittest

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
import dashboard as d
from test_frame import at, dash_in, side_dash
from test_lost_release import captured
from test_mouse import draw, find
from test_off_screen import sent, sgr, stuck


def lost(dash, w=160, h=45):
    """A window's title dragged past the right edge and let go there: no release (the owner's capture)."""
    dash.key("w"); draw(dash, w, h)
    hx, hy = at(dash, "waits", 4)
    sent(dash, sgr(hx, hy) + sgr(hx + 2, hy, 32) + sgr(w + 3, hy, 32), w, h)
    sent(dash, sgr(*at(dash, "waits", 4, 2)), w, h)       # the next press (inside it, so the dialog stays): the drag taken back, whole clicks from here
    return dash._rects["waits"]


def move(x, y) -> bytes:
    return sgr(x, y, 35)                                  # motion with no button, as ?1003h reports it


class PickUpFollowDrop(unittest.TestCase):

    def test_a_title_picked_up_follows_the_moves_and_the_next_press_drops_it(self):
        dash = dash_in()
        was = lost(dash)
        self.assertTrue(dash.whole_clicks)
        self.assertTrue(dash.wants_any_motion())          # every motion is asked for now
        hx, hy = at(dash, "waits", 4)
        sent(dash, sgr(hx, hy))                           # a press alone on its title: picked up
        self.assertTrue(dash.picked_up())
        self.assertEqual(dash.flash_text(), dash.PICK_NOTE)
        sent(dash, move(hx + 3, hy + 1) + move(hx + 9, hy + 4))
        self.assertIsNotNone(dash.desk().drag)            # following the pointer
        sent(dash, sgr(hx + 9, hy + 4))                   # the next press drops it there
        self.assertFalse(dash.picked_up())
        self.assertFalse(stuck(dash))
        self.assertEqual(dash._rects["waits"], (was[0] + 9, was[1] + 4, *was[2:]))
        self.assertIsNone(dash.flash_text())
        sent(dash, sgr(*at(dash, "waits", 4, 2)))          # and the press after that is a plain click again
        self.assertFalse(dash.picked_up())
        self.assertEqual(dash._rects["waits"], (was[0] + 9, was[1] + 4, *was[2:]))

    def test_a_line_between_panes_picked_up_and_dropped(self):
        dash = side_dash()
        draw(dash)
        lost(dash)
        dash.key("esc"); draw(dash)                       # (the dialog closed: it would take the press)
        self.assertTrue(dash.whole_clicks)
        tx, ty, tw, th = dash._rects["tree"]
        sx, sy = tx + tw - 1, dash._ws[0] + ty + th // 2
        sent(dash, sgr(sx, sy))
        self.assertTrue(dash.picked_up())
        sent(dash, move(sx + 3, sy) + move(sx + 6, sy))
        sent(dash, sgr(sx + 6, sy))
        self.assertFalse(stuck(dash))
        self.assertEqual(dash._rects["tree"][2], tw + 6)

    def test_esc_puts_it_back(self):
        dash = dash_in()
        was = lost(dash)
        hx, hy = at(dash, "waits", 4)
        sent(dash, sgr(hx, hy) + move(hx + 8, hy + 5))
        self.assertTrue(dash.picked_up())
        dash.key("esc")
        draw(dash)
        self.assertFalse(dash.picked_up())
        self.assertFalse(stuck(dash))
        self.assertEqual(dash._rects["waits"], was)
        self.assertIsNone(dash.flash_text())

    def test_moves_with_nothing_picked_up_do_nothing_and_buttons_still_click(self):
        dash = dash_in()
        lost(dash)
        self.assertFalse(dash.mouse_hold(d.Mouse("move", 40, 20)))   # no redraw for a move
        lines = draw(dash)
        bx, by = find(lines, lambda m: m.get("hit") == ("win", "waits"))
        first = dash.desk().win_of("waits").min
        sent(dash, sgr(bx, by))                           # a button: a whole click, never picked up
        self.assertFalse(dash.picked_up())
        self.assertNotEqual(dash.desk().win_of("waits").min, first)

    def test_a_release_reported_again_ends_it_and_drags_are_drags(self):
        dash = dash_in()
        was = lost(dash)
        hx, hy = at(dash, "waits", 4)
        sent(dash, sgr(hx, hy) + move(hx + 4, hy + 2))
        sent(dash, sgr(hx + 4, hy + 2, up=True))          # the terminal reports a release: dropped there
        self.assertFalse(dash.whole_clicks)
        self.assertFalse(dash.wants_any_motion())
        self.assertFalse(stuck(dash))
        self.assertEqual(dash._rects["waits"], (was[0] + 4, was[1] + 2, *was[2:]))

    def test_the_screen_asks_for_every_motion_only_meanwhile(self):
        out = []
        screen = d.Screen.__new__(d.Screen)
        screen.want_mouse, screen.mouse, screen.open, screen.want_any, screen.any = True, True, True, False, False
        screen.write = out.append
        screen.set_any_motion(True); screen.set_any_motion(True)
        self.assertEqual(out, ["\x1b[?1003h"])            # once, on the change
        screen.set_any_motion(False)
        self.assertEqual(out[-1], "\x1b[?1003l\x1b[?1002h")   # back to motion with a button held
        screen.set_any_motion(True); out.clear()
        screen.set_mouse(False)                           # the Mouse setting off: every mode off
        self.assertEqual(out, ["\x1b[?1003l" + d.Screen.MOUSE_OFF])
        self.assertFalse(screen.any)

    def test_the_terminal_is_handed_back_and_taken_again_until_it_reports_releases(self):
        # (restarting the app, not the terminal, cures it: run_screen does what a restart does; one
        # reset cured it once and not the second time, so a press that has still had no release asks again)
        dash = dash_in()
        lost(dash)
        hx, hy = at(dash, "waits", 4, 2)

        def reset():                                                       # as run_screen does it
            if not dash.__dict__.pop("_reset_terminal", False):
                return False
            dash.reset_done()
            dash._reset_at -= d.Dashboard.RESET_EVERY                     # (as if a second went by)
            return True
        self.assertTrue(reset())
        sent(dash, sgr(hx, hy))                                            # the press before the reset is forgotten:
        self.assertFalse(reset())                                          # this one is no sign of a lost release
        sent(dash, sgr(hx, hy))                                            # but this one is (the last had none)
        self.assertTrue(reset())
        for _ in range(4):
            sent(dash, sgr(hx, hy)); sent(dash, sgr(hx, hy)); reset()
        self.assertEqual(dash._resets, d.Dashboard.RESETS)                # at most RESETS a lost release
        sent(dash, sgr(hx, hy)); sent(dash, sgr(hx, hy))
        self.assertFalse(reset())
        sent(dash, sgr(hx, hy, up=True))                                   # a release reported: over
        self.assertFalse(dash.whole_clicks)
        sent(dash, sgr(hx, hy)); sent(dash, sgr(hx + 1, hy))              # lost again: resets again
        self.assertTrue(reset())
        dash._reset_at = __import__("time").monotonic()                  # and never two within RESET_EVERY
        sent(dash, sgr(hx, hy)); sent(dash, sgr(hx, hy))
        self.assertFalse(reset())

    def test_the_reset_writes_what_quitting_and_starting_write(self):
        out = []
        screen = d.Screen.__new__(d.Screen)
        screen.want_mouse, screen.mouse, screen.open, screen.want_any, screen.any = True, True, True, True, True
        screen.lines, screen.size = [], None
        screen.write = out.append
        alt = []
        screen.console = type("C", (), {"set_alt_screen": lambda _s, on: alt.append(on),
                                        "show_cursor": lambda _s, on: None})()
        screen.RESET_GAP = 0
        screen.reset_terminal()
        self.assertEqual(alt, [False, True])                               # the main screen, then the alternate again
        self.assertEqual(out, ["\x1b[?1003l" + d.Screen.MOUSE_OFF, d.Screen.FOCUS_OFF, d.Screen.FOCUS_ON,
                               d.Screen.MOUSE_ON, "\x1b[?1003h"])
        self.assertTrue(screen.open and screen.mouse and screen.any)

    def test_the_owners_capture_under_any_motion_replayed(self):
        raw, w, h = captured("mouse-capture-1003.log")
        dash = dash_in()
        sent(dash, raw, w, h)
        dash.key("esc"); dash.key("esc")
        draw(dash, w, h)
        self.assertFalse(stuck(dash))
        self.assertFalse(dash.picked_up())


if __name__ == "__main__":
    unittest.main()
