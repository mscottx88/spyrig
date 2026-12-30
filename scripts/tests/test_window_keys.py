"""The keys of the windows (plan v2 §4.9, §4.12, §7): which window has the keys (front_window: the session's, a dialog,
a part window torn off the session's), Ctrl+arrows on a pane, on a one-pane window and in window mode, W d and W u,
W Tab, Esc and q per kind of window (a docked dialog stays and gives the keys back), and one undo list for the windows and the panes (W z)."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from spyrig import windows
import dashboard as d
from test_frame import dash_in
from test_mouse import draw, find, plain, press
from proc_help import shown

WID = "session/b2"


def torn(dash=None, rect=(20, 6, 60, 14)):
    """The grid with box b2 torn off into a window of its own (as W u or a label drag does), the keys on it."""
    dash = dash or dash_in()
    dash.sel = "b2"
    draw(dash)
    assert dash.tear_off("b2", ("float",), rect, dash.pane_undo())
    draw(dash)
    return dash


def docked_help(dash=None, view="grid"):
    """Help docked at the right of the session's window, the keys on it."""
    dash = dash or dash_in()
    draw(dash)
    dash.key("?")
    draw(dash)
    assert dash.desk().dock("help", dash.DOC, None, "right")
    draw(dash)
    return dash


def win(dash, k):
    """A key in window mode, then the frame."""
    dash.key("W"); dash.key(k); dash.key("esc")
    draw(dash)


class Focus(unittest.TestCase):
    def test_recent_keeps_a_part_window_with_no_dialog_open(self):
        """[C6] _recent is no longer cleared when no dialog is open: the part window had the keys before help opened,
        and has them again when help closes."""
        dash = torn()
        self.assertEqual((dash.front_window(), dash.active_pane(), dash.front_child()), (WID, WID, WID))
        self.assertEqual(dash.screen_name(), "part")                  # its own keys row (it was its home screen's)
        dash.key("?"); draw(dash)
        self.assertEqual(dash.front_window(), "help")
        dash.key("esc"); draw(dash)                                          # floating: Esc closes it
        self.assertEqual((dash.open_overlays(), dash.front_window()), ([], WID))
        self.assertIsNone(dash.overlay_name())                               # a part window is no dialog

    def test_a_key_that_moves_the_home_focus_takes_the_keys_back(self):
        """A box torn off has the keys while it is the selected box; an arrow that selects another gives them to the
        session's window (plan 4.12: the session's sel follows a part window only by a press or W Tab)."""
        dash = dash_in()
        draw(dash)
        self.assertTrue(dash.tear_off("b2", ("float",), (30, 8, 50, 12), dash.pane_undo()))
        draw(dash)
        self.assertEqual((dash.front_window(), dash.sel, dash.screen_name()), ("session/b2", "b2", "part"))   # (its own row)
        dash.key("next"); draw(dash)                                        # (Tab: the next box)
        self.assertNotEqual(dash.sel, "b2")
        self.assertEqual(dash.front_window(), "")
        dash.focus_pane("session/b2")                                       # a press on it: the keys, its box selected
        self.assertEqual((dash.front_window(), dash.sel), ("session/b2", "b2"))

    def test_a_minimized_part_window_stays_minimized(self):
        """[C6] the part windows count as open in _was_open: one minimized is not activated again by the next frame."""
        dash = torn()
        win(dash, "m")
        for _ in range(3):
            draw(dash)
            self.assertTrue(dash.desk().win_of(WID).min)
        self.assertNotIn(WID, dash._rects)
        self.assertEqual(dash.front_window(), "")                            # minimized, it has no keys

    def test_a_docked_member_with_the_keys_stays_active_frame_to_frame(self):
        """The frame's raise of the window with the keys keeps a docked member active, not its group's host."""
        dash = docked_help()
        for _ in range(2):
            draw(dash)
            self.assertEqual((dash.front_window(), dash.desk().active), ("help", "help"))
        dash.desk().command("x", "help"); dash.after_desk(); draw(dash)    # a command and back: the keys stay on help
        self.assertEqual(dash.front_window(), "help")

    def test_q_closes_a_part_window_and_never_quits(self):
        dash = torn()
        self.assertTrue(dash.key("q"))                                      # (False would quit)
        draw(dash)
        self.assertEqual((dash.__dict__.get("_parts"), WID in dash._rects), ({}, False))
        self.assertIn("b2", dash.shut())                                    # home, closed
        self.assertFalse(dash.key("q"))                                     # the session's window: quits

class Docked(unittest.TestCase):
    def test_a_docked_dialog_stays_on_esc_and_gives_the_keys_back(self):
        """Plan 7: a docked dialog's Esc gives the keys back to the window that had them, nothing else; q or its own
        key close it; a floating one's Esc closes it (test_a_floating_dialog_still_closes_on_both)."""
        dash = docked_help()
        self.assertEqual(dash.front_window(), "help")
        dash.key("esc"); draw(dash)
        self.assertEqual((dash.open_overlays(), dash.front_window(), dash.active_pane()), (["help"], "", dash.sel))
        dash.key("?"); draw(dash)                                           # its key: in front, with the keys
        self.assertEqual(dash.front_window(), "help")
        dash.key("?"); draw(dash)                                           # again: closed
        self.assertEqual(dash.open_overlays(), [])
        for name, key, opener in (("settings", "o", "o"), ("info", "i", "q"), ("timeline", "H", "Q")):
            with self.subTest(name=name):
                dash = dash_in()
                draw(dash)
                dash.key(key); draw(dash)
                self.assertTrue(dash.desk().step("left", name))            # docked at the frame's left edge
                dash.desk().cancel()                                        # (the fill offer it opens: Esc's first)
                draw(dash)
                self.assertTrue(dash.docked_dialog(name))
                dash.key("esc"); draw(dash)
                shown_ = [name, d.Dashboard.DETAILS] if name == "info" else [name]   # (info's details: its part)
                self.assertEqual((dash.open_overlays(), dash.front_window()), (shown_, ""))
                dash.key(key); draw(dash)                                   # its key brings it to the front
                self.assertEqual(dash.front_window(), name)
                self.assertTrue(dash.key(opener)); draw(dash)               # q or its key: closed
                self.assertEqual(dash.open_overlays(), [])

    def test_a_docked_dialog_says_esc_back_in_its_keys_row_and_its_footer(self):
        """Its words follow: Esc gives the keys back ("Esc back", as a focused pane's), help's too; floating, Esc
        closes it."""
        dash = dash_in()
        dash.key("?"); lines = draw(dash)
        self.assertIn("Esc close", plain(lines, len(lines) - 2))
        dash.desk().dock("help", dash.DOC, None, "right"); lines = draw(dash)
        self.assertIn("Esc back", plain(lines, len(lines) - 2))
        x, y, w, h = dash._rects["help"]
        self.assertIn("Esc back", plain(lines, dash._ws[0] + y + h - 1))
        for name, key in (("settings", "o"), ("timeline", "H")):
            with self.subTest(name=name):
                dash = dash_in()
                dash.key(key); lines = draw(dash)
                self.assertIn("Esc close", plain(lines, len(lines) - 2) + "".join(plain(lines, k) for k in range(len(lines))))
                dash.desk().step("left", name); dash.desk().cancel(); lines = draw(dash)
                x, y, w, h = dash._rects[name]
                self.assertIn("Esc back", plain(lines, dash._ws[0] + y + h - 1))
                self.assertNotIn("Esc close", "".join(plain(lines, k) for k in range(len(lines))))

    def test_esc_clears_a_docked_lists_search_before_it_gives_the_keys_back(self):
        dash = dash_in()
        draw(dash)
        dash.key("H"); draw(dash)
        dash.desk().step("left", "timeline"); dash.desk().cancel(); draw(dash)
        for c in "/ab":
            dash.key(d.Typed(c) if c != "/" else c)
        dash.key("enter")                                                   # kept
        self.assertTrue(dash.timeline["search"].kept)
        dash.key("esc")                                                     # its own step first
        self.assertEqual((dash.front_window(), dash.timeline["search"].active), ("timeline", False))
        dash.key("esc")
        self.assertEqual((dash.open_overlays(), dash.front_window()), (["timeline"], ""))

    def test_a_floating_dialog_still_closes_on_both(self):
        for key in ("esc", "q"):
            with self.subTest(key=key):
                dash = dash_in()
                dash.key("o"); draw(dash)
                self.assertFalse(dash.docked_dialog("settings"))
                dash.key(key)
                self.assertEqual(dash.open_overlays(), [])

    def test_a_docked_help_passes_a_key_it_does_not_use_back(self):
        """[C20]: floating, help ignores a key it does not use (window contract D2); docked, it stays, the keys go
        back, and the key acts there."""
        dash = docked_help(view="grid")
        dash.key("v"); draw(dash)
        # (v opens the tree with the keys: a window now, so the window with them, no longer "" with the
        # tree's region holding them inside the session's)
        self.assertEqual((dash.sidebar, dash.open_overlays(), dash.front_window()), (True, ["help"], "tree"))
        dash = dash_in()
        draw(dash)
        dash.key("?"); draw(dash)
        dash.key("v")
        self.assertEqual((dash.sidebar, dash.open_overlays(), dash.front_window()), (False, ["help"], "help"))

    def test_a_docked_info_stays_behind_the_box_it_zooms_into(self):
        dash = dash_in()
        draw(dash)
        dash.key("i"); draw(dash)
        dash.desk().step("right", "info"); dash.desk().cancel(); draw(dash)
        dash.info_open("b2")
        self.assertEqual((shown(dash), dash.sel, dash.open_overlays(), dash.front_window()),
                         ("zoom", "b2", ["info", dash.DETAILS], dash.proc_wid("b2")))   # its process window in front (redesign phase 2)

    def docked_waits(self, tasks=None):
        """The waiting list docked at the right edge, with the keys: a1 waits, and b2 in the session at `tasks`."""
        dash = dash_in()
        item = dict(kind="permission", mark="!", what="Bash: x", where="here", since=0, dim=False)
        dash.wait_items = lambda now=None: [dict(item, tasks=dash.tasks, node="a1"), dict(item, tasks=tasks or dash.tasks, node="b2")]
        draw(dash)
        dash.key("w"); draw(dash)
        dash.desk().step("right", "waits"); dash.desk().cancel()
        return dash, draw(dash)

    def test_a_docked_waiting_list_stays_when_an_item_is_chosen(self):
        """By Enter, a double-click or !, on this session's item or another's: the list is every session's."""
        other = Path("/tmp/other/tasks")
        for way in ("enter", "double", "!"):
            for tasks in (None, other):
                with self.subTest(way=way, tasks=tasks):
                    dash, lines = self.docked_waits(tasks)
                    went, rect = [], dash._rects["waits"]
                    dash.switch_to = lambda t: (went.append(t), setattr(dash, "tasks", t))
                    if way == "double":
                        x, y = find(lines, lambda m: m.get("hit") == ("wait", 1))
                        press(dash, lines, x, y); press(dash, lines, x, y)
                    else:
                        dash._jump_last = next((str(r["tasks"]), r["kind"], r["node"], r["since"]) for r in dash.wait_items())
                        dash.key("down"); dash.key(way)
                    draw(dash)
                    self.assertEqual((dash.sel, dash.front_window(), went), ("b2", "", [tasks] if tasks else []))
                    self.assertEqual((dash.open_overlays(), dash._rects.get("waits")), (["waits"], rect))

    def test_a_docked_info_stays_on_a_double_click(self):
        dash = dash_in()
        draw(dash)
        dash.key("i"); draw(dash)
        dash.desk().step("right", "info"); dash.desk().cancel(); lines = draw(dash)
        x, y = find(lines, lambda m: (m.get("hit") or ("",))[0] == "info")
        press(dash, lines, x, y); press(dash, lines, x, y); draw(dash)
        self.assertIn("info", dash.open_overlays())


class Arrows(unittest.TestCase):
    def test_ctrl_arrows_on_a_part_on_a_dialog_and_in_window_mode(self):
        """[C19] Ctrl+arrows act on the pane with the keys; on a one-pane window (a dialog, a part window) on the window;
        on a docked member, within its group; in window mode, on the window with the keys (Shift+arrows resize it), the
        session's alone too (alone they once acted on the pane)."""
        dash = dash_in()
        dash.sel = "b2"
        draw(dash)
        dash.key("ctrl_up"); draw(dash)                                     # the pane: maximized
        self.assertEqual(dash.doc_grid().max, "b2")
        dash.key("ctrl_down"); draw(dash)
        self.assertIsNone(dash.doc_grid().max)
        dash.key("W"); dash.key("ctrl_up"); dash.key("esc"); draw(dash)     # alone in window mode: the window
        self.assertEqual((dash.doc_grid().max, dash.desk().win_of(dash.DOC).max), (None, True))
        dash.key("W"); dash.key("ctrl_down"); dash.key("esc"); draw(dash)
        self.assertEqual((dash.doc_grid().max, dash.desk().win_of(dash.DOC).max), (None, False))
        dash.key("?"); draw(dash)                                           # a dialog: the window, at the edge
        dash.key("ctrl_left"); draw(dash)
        self.assertEqual(dash.desk().win_of("help").dock, windows.LEFT)
        self.assertEqual(dash.doc_grid().max, None)
        dash.front(""); draw(dash)                                          # two windows: W Ctrl+→ moves the session's
        before = dict(dash.doc_grid().to_json())
        dash.key("W"); dash.key("ctrl_right")
        self.assertEqual(dash.desk().win_of(dash.DOC).dock, windows.RIGHT)
        self.assertEqual(dash.doc_grid().to_json(), before)                 # its panes as they were
        draw(dash)
        was = list(dash.desk().win_of(dash.DOC).rect)
        dash.key("shift_left"); dash.key("esc"); draw(dash)                 # and Shift+← sizes it
        self.assertNotEqual(list(dash.desk().win_of(dash.DOC).rect), was)

    def test_ctrl_arrows_on_a_docked_member_and_a_part_window(self):
        dash = docked_help()
        self.assertGreater(dash.desk().member_rects["help"][0], 0)
        dash.key("ctrl_left"); draw(dash)                                   # the member: to its group's left side
        self.assertEqual(dash.desk().member_rects["help"][0], 0)
        self.assertEqual(dash.desk().win_of(dash.DOC).members, ["help"])
        dash = torn()
        dash.key("ctrl_right"); draw(dash)                                  # a part window: docks at the frame's edge
        self.assertEqual(dash.desk().win_of(WID).dock, windows.RIGHT)


class DockKeys(unittest.TestCase):
    def test_w_u_and_w_d_by_keys(self):
        """W u takes the details out where they are, W d docks them into the window that had the keys before (the
        session's), at its right; each is one W z."""
        dash = dash_in()
        dash.focus_pane("b2"); lines = draw(dash)
        at = dash._rects["b2"]
        win(dash, "u")
        self.assertEqual((dash._rects[WID], dash.front_window()), (at, WID))
        self.assertNotIn("b2", dash._rects)                                 # out of the grid
        win(dash, "d")
        s = dash.desk().win_of(dash.DOC)
        self.assertEqual(s.members, [WID])
        self.assertGreater(dash.desk().member_rects[WID][0], dash.desk().member_rects[dash.DOC][0])
        self.assertEqual(dash.front_window(), WID)
        win(dash, "z")                                                      # the dock undone: it floats
        self.assertEqual((dash.desk().win_of(dash.DOC).members, dash._rects[WID]), ([], at))
        win(dash, "z")                                                      # the tear-off undone: home
        self.assertEqual((dash.__dict__.get("_parts"), "b2" in dash._rects), ({}, True))
        dash = dash_in()
        dash.key("?"); draw(dash)
        win(dash, "d")                                                      # help: at the session's right
        self.assertEqual(dash.desk().win_of(dash.DOC).members, ["help"])
        self.assertEqual(dash.front_window(), "help")
        win(dash, "u")
        self.assertEqual(dash.desk().win_of(dash.DOC).members, [])
        self.assertTrue(dash.desk().floating_dialog(dash.desk().win_of("help")))

    def test_w_u_on_a_one_pane_member(self):
        """A docked member: out at its place."""
        dash = docked_help()
        r = dash.desk().member_rects["help"]
        win(dash, "u")
        w = dash.desk().win_of("help")
        self.assertEqual((w.free, dash.desk().win_of(dash.DOC).members), (list(r), []))

    def test_w_d_with_no_other_window(self):
        dash = dash_in()
        dash.key("W"); dash.key("d")
        self.assertEqual(dash.flash_text(), "nothing to dock into")


class Tab(unittest.TestCase):
    def test_w_tab_goes_over_parts_part_windows_and_dialogs(self):
        dash = torn()
        dash.key("?"); draw(dash)
        dash.focus_pane("main"); draw(dash)
        seen = []
        dash.key("W")
        for _ in range(len(dash._rects) + 2):                               # the boxes, then the part window, then help
            dash.key("next"); draw(dash)
            seen.append(dash.active_pane())
        self.assertIn(WID, seen)
        self.assertIn("help", seen)
        self.assertLess(seen.index(WID), seen.index("help"))


class Undo(unittest.TestCase):
    def test_one_undo_list_for_the_windows_and_the_panes(self):
        """W z takes back the last change of either, one step each: a part torn off (windows and panes), a pane
        maximized (panes), a dialog docked (windows)."""
        dash = torn()
        self.assertEqual(dash._undo_kinds, ["both"])
        dash.focus_pane("main"); dash.key("ctrl_up"); draw(dash)
        dash.key("?"); draw(dash)
        win(dash, "d")
        self.assertEqual(dash._undo_kinds, ["both", "panes", "desk"])
        win(dash, "z")
        self.assertEqual((dash.desk().win_of(dash.DOC).members, dash.doc_grid().max), ([], "main"))
        win(dash, "z")
        self.assertEqual((dash.doc_grid().max, WID in dash._rects), (None, True))
        win(dash, "z")
        self.assertEqual((dash.__dict__.get("_parts"), "b2" in dash._rects), ({}, True))
        dash.key("W"); dash.key("z")
        self.assertEqual(dash.flash_text(), "nothing to undo")

    def test_w_r_brings_every_part_home_and_one_z_takes_it_back(self):
        dash = torn()
        at = dash._rects[WID]
        win(dash, "r")
        self.assertEqual((dash.__dict__.get("_parts"), "b2" in dash._rects), ({}, True))
        self.assertEqual(dash._undo_kinds[-1], "both")
        win(dash, "z")
        self.assertEqual(dash._rects.get(WID), at)
        self.assertNotIn("b2", dash._rects)                                 # torn off again


if __name__ == "__main__":
    unittest.main()
