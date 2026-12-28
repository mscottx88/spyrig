"""A row of the process tree dragged off the tree: its process's window goes where it is dropped, as any window dragged;
back on the tree, or with Esc, no window changes."""
import copy, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_mouse import draw, press, release
from test_sidebar import row_at
from test_tree_drill import beside

W, H = 160, 45


def dash_(theme="phosphor", opened=()):
    dash = beside(theme)
    dash.a.mouse, dash.a.mouse_tty = True, True
    for nid in opened:
        dash.drill(nid)
        draw(dash)
    if opened:
        dash.focus_pane("tree")
        draw(dash)
    return dash


def hold(dash, name, *pts):
    """The left button down on the row `name`, then the pointer to each workspace cell of `pts` (None: the next row)."""
    lines = draw(dash)
    x, y = row_at(dash, lines, name)
    dash._click = None
    ev = d.Mouse("press", x + 4, y, 0)
    ev.hit = d.hit_at(lines, x + 4, y)
    dash.key(ev)
    draw(dash)                                   # (what the press did is on screen before the pointer moves)
    for p in pts:
        pull(dash, *(p or (x + 4, y + 1 - dash._ws[0])))


def pull(dash, x, y):
    release(dash, x, y + dash._ws[0], kind="drag")
    draw(dash)


def drop(dash, x, y):
    release(dash, x, y + dash._ws[0])
    draw(dash)


def places(dash):
    """Every window: where it is, its state, the members docked into it and where they are, front to back."""
    desk = dash.desk()
    return [(tuple(w.panes), tuple(w.rect), w.state, tuple(sorted(w.docked))) for w in desk.view], \
        dict(desk.member_rects), sorted(w.on for w in desk.minimized), dash.proc_windows()


class Dropped(unittest.TestCase):
    def test_a_row_dropped_on_open_workspace_floats_its_window_there_with_the_keys(self):
        for theme in ("phosphor", "mono", "terminal"):
            with self.subTest(theme=theme):
                dash = dash_(theme)
                hold(dash, "gate web", None, (70, 10), (90, 12))
                wid = dash.proc_wid("b1")
                self.assertEqual(dash.proc_windows(), [wid], "one window, dragged")
                drop(dash, 90, 12)
                w = dash.desk().win_of(wid)
                self.assertEqual((w.state, w.rect[1]), ("float", 12), "its title where the pointer let go")
                self.assertTrue(w.rect[0] <= 90 < w.rect[0] + w.rect[2])
                self.assertEqual(dash.front_window(), wid)
                self.assertIn("tree", dash.desk().member_rects)
                self.assertIn("b2", dash._rects, "the boxes are there: nothing stands in for them")

    def test_dropped_at_the_frames_edge_it_is_docked_there(self):
        dash = dash_()
        hold(dash, "gate web", (80, 20), (W - 1, 20))
        self.assertIsNotNone(dash.desk().preview(), "no preview")
        drop(dash, W - 1, 20)
        w = dash.desk().win_of(dash.proc_wid("b1"))
        self.assertEqual((w.dock[0], w.dock[2]), (.5, 1))

    def test_dropped_on_a_windows_edge_band_it_is_docked_into_it(self):
        dash = dash_()
        r = dash.desk().win_of(dash.DOC).rect
        at = (100, r[1] + r[3] - 1)
        hold(dash, "gate web", (100, 20), at)
        self.assertEqual(dash.desk().hover[0], "dock")
        drop(dash, *at)
        wid = dash.proc_wid("b1")
        self.assertEqual(dash.desk().host_of(wid), dash.DOC)
        self.assertGreater(dash.desk().member_rects[wid][1], 20, "at the bottom")
        dash.undo(); draw(dash)
        self.assertIsNone(dash.desk().host_of(wid), "W z takes the dock back")

    def test_the_top_edge_opens_the_layouts_bar_and_a_drop_on_it_places_the_window(self):
        dash = dash_()
        hold(dash, "gate web", (80, 20), (80, 0))
        desk = dash.desk()
        self.assertIsNotNone(desk.fly, "no layouts bar")
        i, z, (x, y, w, h), _ = desk.bar_cells()[0]
        pull(dash, x, y)
        self.assertEqual(desk.hover, ("lay", i, z))
        drop(dash, x, y)
        self.assertIsNotNone(desk.win_of(dash.proc_wid("b1")).dock)

    def test_the_first_row_pulled_straight_right_does_not_open_the_layouts_bar(self):
        dash = dash_()
        y = row_at(dash, draw(dash), "main")[1] - dash._ws[0]
        self.assertLess(y, 2)
        hold(dash, "main", (70, y), (90, y))
        self.assertIsNone(dash.desk().fly)
        self.assertIsNotNone(dash.desk().drag)
        pull(dash, 90, 12); pull(dash, 90, 0)
        self.assertIsNotNone(dash.desk().fly, "once it left the top rows they count")


class OpenOne(unittest.TestCase):
    def test_the_row_of_an_open_process_moves_its_one_window(self):
        for how in ("beside", "floating", "maximized", "minimized", "stacked", "tab"):
            with self.subTest(how=how):
                dash = dash_(opened=("b1", "a1"))
                desk, wid, other = dash.desk(), dash.proc_wid("b1"), dash.proc_wid("a1")
                if how == "floating":
                    desk.undock(wid, [60, 5, 50, 12])
                elif how == "maximized":
                    desk.undock(wid, [60, 5, 50, 12]); desk.command("x", wid)
                    dash.procs_beside()          # (the tree is behind it otherwise)
                elif how == "minimized":
                    desk.undock(wid, [60, 5, 50, 12]); desk.command("m", wid)
                elif how == "stacked":
                    desk.undock(wid, [60, 5, 50, 12]); desk.undock(other, [60, 5, 50, 12])
                    v = desk.win_of(wid)
                    v.panes.append(other)
                    desk.wins = [w for w in desk.wins if w.panes != [other]]
                    desk._touch()
                elif how == "tab":
                    desk.groups[dash.DOC].tabs = {wid: other}
                dash.focus_pane("tree"); draw(dash)
                hold(dash, "gate web", (90, 20), (130, 14))
                self.assertEqual(sorted(dash.proc_windows()), sorted([wid, other]))
                drop(dash, 130, 14)
                w = desk.win_of(wid)
                self.assertEqual((w.panes, w.state, w.rect[1]), ([wid], "float", 14))
                self.assertIsNotNone(desk.win_of(other), "the other window is still there")
                self.assertIsNot(desk.win_of(other), w)
                self.assertEqual(dash.front_window(), wid)

    def test_w_z_puts_it_back_where_it_was(self):
        dash = dash_(opened=("b1", "a1"))
        was = dash.desk().member_rects[dash.proc_wid("b1")]
        hold(dash, "gate web", (90, 20), (W - 1, 20))
        drop(dash, W - 1, 20)
        dash.undo(); draw(dash)
        self.assertEqual(dash.desk().member_rects.get(dash.proc_wid("b1")), was)


class TakenBack(unittest.TestCase):
    def test_esc_and_a_drop_on_the_tree_change_no_window(self):
        for opened in ((), ("b1",), ("b1", "a1"), ("a1",)):
            for end in ("esc off the tree", "esc on it", "drop on it", "drop on it, never off"):
                with self.subTest(opened=opened, end=end):
                    dash = dash_(opened=opened)
                    was, undo = copy.deepcopy(places(dash)), len(dash.desk().undo)
                    row = row_at(dash, draw(dash), "gate web")
                    home = (row[0] + 2, row[1] + 3 - dash._ws[0])
                    hold(dash, "gate web", *([] if "never" in end else [(80, 20), (W - 1, 20), (80, 0)]))
                    if "off the tree" not in end or "never" in end:
                        pull(dash, *home)
                        self.assertEqual(places(dash), was, "over the tree")
                    if "esc" in end:
                        dash.key("esc"); draw(dash)
                    drop(dash, *home)
                    self.assertEqual(places(dash), was)
                    self.assertEqual(len(dash.desk().undo), undo, "no undo step")
                    self.assertIsNone(dash.desk().drag)
                    self.assertIsNone(dash.desk().fly)
                    self.assertIsNone(dash.__dict__.get("doc_drag"))

    def test_off_the_tree_again_after_going_back_it_follows_again(self):
        dash = dash_()
        hold(dash, "gate web", (80, 20), (5, 15), (90, 18), (5, 15), (100, 13))
        drop(dash, 100, 13)
        self.assertEqual(dash.desk().win_of(dash.proc_wid("b1")).rect[1], 13)

    def test_a_process_open_and_minimized_is_minimized_again_after_esc(self):
        dash = dash_(opened=("b1",))
        desk, wid = dash.desk(), dash.proc_wid("b1")
        desk.undock(wid, [60, 5, 50, 12]); desk.command("m", wid)
        dash.focus_pane("tree"); draw(dash)
        hold(dash, "gate web", (90, 20))
        dash.key("esc"); draw(dash)
        self.assertTrue(desk.win_of(wid).min)

    def test_the_first_frame_after_esc_has_a_docked_process_at_its_height(self):
        dash = dash_()
        bottom = (100, dash.desk().H - 1)
        hold(dash, "Quiet agent", (100, 20), bottom)
        drop(dash, *bottom)
        dash.focus_pane("tree"); draw(dash); draw(dash)
        was = copy.deepcopy(places(dash))
        hold(dash, "Quiet agent", (90, 20), (130, 14))
        dash.key("esc"); draw(dash)
        self.assertEqual(places(dash), was)

    def test_another_session_shown_meanwhile_ends_it(self):
        dash = dash_(opened=("a1",))
        here, mine = dash.tasks, dash.proc_windows()
        hold(dash, "gate web", (80, 20))
        dash.tasks = here.parent.parent / "other-session" / "tasks"
        dash.park_procs(); draw(dash)
        pull(dash, 90, 20)
        self.assertIsNone(dash.__dict__.get("doc_drag"))
        self.assertIsNone(dash.desk().drag)
        self.assertEqual(dash.proc_windows(), [])
        dash.tasks = here
        dash.park_procs(); draw(dash)
        self.assertEqual(dash.proc_windows(), mine)

    def test_the_focus_lost_ends_it(self):
        dash = dash_()
        was = copy.deepcopy(places(dash))
        hold(dash, "gate web", (80, 20))
        dash.let_go(); draw(dash)
        self.assertEqual(places(dash), was)


class StillAClick(unittest.TestCase):
    def test_pressed_and_let_go_on_the_row_it_is_selected_and_twice_it_opens(self):
        dash = dash_()
        lines = draw(dash)
        x, y = row_at(dash, lines, "gate web")
        ev = d.Mouse("press", x + 4, y, 0)
        ev.hit = d.hit_at(lines, x + 4, y)
        dash.key(ev); draw(dash)
        pull(dash, x + 5, y - dash._ws[0])       # (a slip of one column)
        drop(dash, x + 5, y - dash._ws[0])
        self.assertEqual((dash.sel, dash.proc_windows(), dash.front_window()), ("b1", [], "tree"))
        lines = draw(dash)
        ev = d.Mouse("press", x + 4, y, 0)
        ev.hit = d.hit_at(lines, x + 4, y)
        dash.key(ev); draw(dash)
        drop(dash, x + 4, y - dash._ws[0])
        self.assertEqual(dash.proc_stands(), [dash.proc_wid("b1")])
        self.assertEqual(dash.front_window(), dash.proc_wid("b1"))

    def test_the_second_press_of_a_double_click_dragged_off_moves_the_window_and_esc_closes_it_again(self):
        for end in ("drop", "esc"):
            with self.subTest(end):
                dash = dash_()
                lines = draw(dash)
                x, y = row_at(dash, lines, "gate web")
                for k in range(2):
                    ev = d.Mouse("press", x + 4, y, 0)
                    ev.hit = d.hit_at(lines, x + 4, y)
                    dash.key(ev); lines = draw(dash)
                    if k == 0:
                        drop(dash, x + 4, y - dash._ws[0])
                pull(dash, 90, 12)
                if end == "esc":
                    dash.key("esc"); draw(dash)
                    self.assertEqual(dash.proc_windows(), [])
                else:
                    drop(dash, 90, 12)
                    self.assertEqual(dash.desk().win_of(dash.proc_wid("b1")).rect[1], 12)

    def test_the_finished_agents_heading_and_a_terminal_that_loses_releases_drag_nothing(self):
        dash = dash_()
        lines = draw(dash)
        x, y = row_at(dash, lines, "gate web")
        ev = d.Mouse("press", x + 4, y, 0)
        ev.hit = {"hit": ("trow", "finished")}
        dash.click(ev)
        self.assertIsNone(dash.__dict__.get("doc_drag"))
        dash.whole_clicks = True
        ev = d.Mouse("press", x + 4, y, 0)
        ev.hit = d.hit_at(lines, x + 4, y)
        dash.click(ev)
        self.assertIsNone(dash.__dict__.get("doc_drag"))

    def test_a_floating_trees_row_drags_on_the_first_press_too(self):
        dash = dash_()
        dash.key("W"); dash.key("u"); dash.key("esc"); draw(dash)
        dash.desk().win_of("tree").free = [0, 0, 40, 20]; dash.desk()._touch()
        dash.focus_pane(dash.DOC); dash.focus_pane("b2"); draw(dash)
        dash.desk().raise_("tree"); draw(dash)
        self.assertNotEqual(dash.front_window(), "tree")
        hold(dash, "gate web", (90, 20), (100, 12))
        drop(dash, 100, 12)
        self.assertEqual(dash.desk().win_of(dash.proc_wid("b1")).rect[1], 12)


class ANameToTheTop(unittest.TestCase):
    def test_a_docked_name_pulled_to_the_top_then_into_a_window_docks_there(self):
        """The drag the top row turned into a window's lands in a window's edge band like any other."""
        dash = dash_(opened=("b1", "a1"))
        wid, desk = dash.proc_wid("b1"), dash.desk()
        dash.doc_drag = {"pane": wid, "x": 100, "y": 0, "moved": False, "split": False, "label": True,
                         "before": desk._snapshot(), "level": "member", "grid": desk.groups[dash.DOC], "owner": dash.DOC}
        for p in ((100, 10), (100, 0), (100, 20), (100, desk.H - 1)):
            pull(dash, *p)
        self.assertEqual(desk.hover[0], "dock")
        drop(dash, 100, desk.H - 1)
        self.assertEqual(desk.host_of(wid), dash.DOC)


if __name__ == "__main__":
    unittest.main()
