"""The process tree as a window: a Desk
window "tree", docked by default into the session's window at its left, a quarter of it (24 cells at least), hidden
below 47 columns. Its label "Process tree" is on the window's title line over its column, the
session's title over the boxes."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_frame import dash_in, drag
from test_mouse import draw, find, plain, press
from test_shared_borders import label_cell, ws


def tree_on(theme="phosphor", **kw):
    dash = dash_in(theme=theme, **kw)
    dash.sidebar = True
    return dash


class Member(unittest.TestCase):
    """T1.1: the tree is a member of the session's group, drawn as any docked window is."""

    def test_it_is_a_desk_window_docked_into_the_sessions_window_at_its_left(self):
        dash = tree_on()
        draw(dash)
        desk = dash.desk()
        self.assertEqual(desk.host_of("tree"), dash.DOC)
        self.assertEqual(desk.groups[dash.DOC].open_panes(), ["tree", dash.DOC])
        tx, _ty, tw, _th = desk.member_rects["tree"]
        sx, _sy, sw, _sh = desk.member_rects[dash.DOC]
        self.assertEqual((tx, tw), (0, 41), "a quarter of 160 columns, sharing its line with the session's")
        self.assertEqual(sx, tw - 1)
        self.assertEqual(sx + sw, 160)

    def test_its_label_is_over_its_column_and_the_sessions_title_over_the_boxes_in_every_look(self):
        for theme in ("phosphor", "mono", "terminal"):
            with self.subTest(theme=theme):
                dash = tree_on(theme)
                lines = draw(dash)
                y = dash._ws[0]
                at = find(lines, lambda m: m.get("label") == "tree")
                self.assertIsNotNone(at, "the tree's label is a grip on the title line")
                self.assertEqual(at[1], y)
                _x, _y, tw, _h = dash.desk().member_rects["tree"]
                self.assertLess(at[0], tw)
                row = plain(lines, y)
                self.assertIn("Process tree", row[:tw])
                self.assertIn("main session", row[tw:])
                self.assertNotIn("main session", row[:tw])

    def test_below_47_columns_it_gives_way_and_comes_back_at_47(self):
        dash = tree_on()
        draw(dash, 46, 30)
        self.assertNotIn("tree", dash.desk().member_rects)
        self.assertTrue(dash.sidebar, "the setting stays on")
        draw(dash, 47, 30)
        self.assertEqual(dash.desk().member_rects["tree"][2], 24)

    def test_a_short_screen_keeps_it_the_boxes_squeeze_as_they_always_have(self):
        for h in (24, 12):
            with self.subTest(height=h):
                dash = tree_on()
                draw(dash, 80, h)
                self.assertIn("tree", dash.desk().member_rects)

    def test_beside_a_docked_dialog_an_older_builds_saved_width_is_drawn_as_it_drew_it(self):
        """Its share is of the session's room (its boxes'), not of the whole group's: a file with help docked and the
        tree at 2 to 3 of the boxes gives the columns the older build drew, help's untouched."""
        from test_saved_layouts import GROUP
        dash = tree_on()
        dash.a.remember = False
        dash.a.windows = {"group": GROUP, "sidebar": {"panes": {
            "closed": [], "collapsed": [], "max": None, "panes": ["boxes", "tree"],
            "trees": {"all": {"row": [{"pane": "tree", "w": 2.0}, {"pane": "boxes", "w": 3.0}], "w": 1.0}}}}}
        dash.help = True
        draw(dash); draw(dash)
        ms = dash.desk().member_rects
        self.assertEqual((ms["tree"], ms["help"]), ((0, 0, 43, 40), (106, 0, 54, 40)))   # (19f9708's: tree 43, help 54)
        self.assertEqual(dash._rects["main"][:3], (42, 1, 65))

    def test_a_width_saved_by_an_older_build_docks_it_at_that_width(self):
        dash = tree_on()
        dash.a.windows = {"sidebar": {"panes": {"closed": [], "collapsed": [], "max": None, "panes": ["boxes", "tree"],
                                                "trees": {"all": {"row": [{"pane": "tree", "w": 2.0},
                                                                          {"pane": "boxes", "w": 2.0}], "w": 1.0}}}}}
        draw(dash)
        self.assertEqual(dash.desk().host_of("tree"), dash.DOC)
        self.assertEqual(dash.desk().member_rects["tree"][2], 81, "half, as saved (and the line it shares)")


class Keys(unittest.TestCase):
    """T1.2: the tree has the keys as any window does: it is the front window ("tree", last in _recent)."""

    def keyed(self):
        dash = tree_on()
        dash.side_focus = True
        draw(dash)
        return dash

    def test_with_the_keys_it_is_the_front_window_and_its_member_the_active_one(self):
        dash = self.keyed()
        self.assertEqual(dash.front_window(), "tree")
        self.assertEqual(dash.screen_name(), "tree")
        self.assertEqual(dash.desk().active, "tree")

    def test_a_dialog_opened_over_it_takes_the_keys_and_closing_it_gives_them_back(self):
        dash = self.keyed()
        dash.key("?"); draw(dash)
        self.assertEqual(dash.front_window(), "help")
        dash.key("esc"); draw(dash)
        self.assertEqual(dash.front_window(), "tree")
        self.assertEqual(dash.screen_name(), "tree")

    def test_a_process_window_opened_from_it_and_closed_gives_them_back(self):
        dash = self.keyed()
        dash.key("enter"); draw(dash)
        self.assertNotEqual(dash.front_window(), "tree")
        dash.key("esc"); draw(dash)
        self.assertEqual(dash.front_window(), "tree")

    def test_esc_gives_the_keys_to_the_session_window(self):
        dash = self.keyed()
        dash.key("esc"); draw(dash)
        self.assertEqual(dash.front_window(), "")
        self.assertEqual(dash.screen_name(), "grid:tree")
        self.assertEqual(dash.desk().active, dash.DOC)

    def test_too_narrow_it_has_none_and_has_them_again_when_the_room_is_back(self):
        dash = self.keyed()
        draw(dash, 46, 30)
        self.assertEqual(dash.front_window(), "")
        self.assertEqual(dash.screen_name(), "grid")
        draw(dash, 160, 45)
        self.assertEqual(dash.front_window(), "tree")


def W(dash, k):
    """A window command: W, its key (window mode ends on Esc)."""
    dash.key("W"); dash.key(k); dash.key("esc")
    return draw(dash)


def out(dash):
    """The tree pulled out (W u while it has the keys): a floating window of its own."""
    W(dash, "u")
    return dash.desk().win_of("tree")


class Window(unittest.TestCase):
    """T1.3: the tree does what any window does. """

    def keyed(self, W_=160, H_=45):
        dash = tree_on("mono")
        dash.side_focus = True
        draw(dash, W_, H_)
        return dash

    def test_w_m_on_the_docked_tree_minimizes_the_whole_window_and_v_brings_it_back_with_the_keys(self):
        dash = self.keyed()
        desk = dash.desk()
        W(dash, "m")
        self.assertTrue(desk.win_of(dash.DOC).min, "docked together: one window, minimized whole")
        self.assertIs(desk.win_of("tree"), desk.win_of(dash.DOC))
        self.assertNotEqual(dash.front_window(), "tree")
        dash.key("v"); draw(dash)
        self.assertFalse(desk.win_of(dash.DOC).min)
        self.assertEqual((desk.host_of("tree"), dash.front_window(), dash.sidebar), (dash.DOC, "tree", True))

    def test_w_u_pulls_it_out_with_its_own_controls_and_the_boxes_take_the_whole_window(self):
        dash = self.keyed()
        w = out(dash)
        lines = draw(dash)
        self.assertEqual((w.state, dash.desk().host_of("tree")), ("float", None))
        x, y, ww, _h = w.rect
        title = plain(lines, dash._ws[0] + y)[x:x + ww]
        self.assertIn("Process tree", title)
        self.assertIn("✕", title, "its own corner: - □ ✕")
        sx, _sy, sw, _sh = dash.desk().member_rects.get(dash.DOC) or dash.desk().win_of(dash.DOC).rect
        self.assertEqual((sx, sw), (0, 160))
        self.assertEqual(dash.front_window(), "tree")

    def test_pulled_out_w_m_minimizes_it_alone_and_v_and_the_window_list_bring_it_back(self):
        dash = self.keyed()
        out(dash)
        desk = dash.desk()
        W(dash, "m")
        self.assertTrue(desk.win_of("tree").min)
        self.assertFalse(desk.win_of(dash.DOC).min)
        self.assertNotEqual(dash.front_window(), "tree")
        dash.key("v"); draw(dash)
        self.assertEqual((desk.win_of("tree").min, dash.front_window()), (False, "tree"))
        W(dash, "m")
        dash.show_pane("tree"); draw(dash)
        self.assertEqual((desk.win_of("tree").min, desk.win_of("tree").state, dash.front_window()), (False, "float", "tree"))

    def test_q_closes_it_in_a_window_of_its_own_and_quits_from_it_docked(self):
        dash = self.keyed()
        self.assertFalse(dash.key("q"), "docked into the session's window: q quits, as from that window")
        out(dash)
        self.assertTrue(dash.key("q"))
        draw(dash)
        self.assertEqual((dash.sidebar, dash.desk().win_of("tree")), (False, None))

    def test_its_close_button_closes_it_and_v_reopens_it_where_it_was(self):
        dash = self.keyed()
        w = out(dash)
        rect = list(w.rect)
        lines = draw(dash)
        first, _end = d.windows.buttons(rect[0], rect[2])["close"]   # its own corner: - □ ✕
        at = (first, dash._ws[0] + rect[1])
        press(dash, lines, *at); draw(dash)
        self.assertEqual((dash.sidebar, dash.desk().win_of("tree")), (False, None))
        dash.key("v"); draw(dash)
        w = dash.desk().win_of("tree")
        self.assertEqual((w.state, list(w.rect), dash.front_window()), ("float", rect, "tree"))

    def drop_on(self, dash, side):
        """The pulled-out tree dragged by its title line onto a band of the session's window (its second row and third
        are its top band: the first under its title line, over the layouts bar's span, opens that bar)."""
        w = out(dash)
        lines = draw(dash)
        x, y, ww, hh = w.rect
        grip = ws(dash, x + 3, y)
        to = {"top": ws(dash, 80, 2), "bottom": ws(dash, 80, 38), "right": ws(dash, 158, 20),
              "left": ws(dash, 1, 20)}[side]
        drag(dash, grip, ws(dash, 60, 15), to)
        return dash.desk().member_rects

    def test_dragged_onto_the_session_windows_top_band_it_docks_above_the_boxes_full_width(self):
        dash = self.keyed()
        ms = self.drop_on(dash, "top")
        self.assertEqual(dash.desk().host_of("tree"), dash.DOC)
        tx, ty, tw, th = ms["tree"]
        sx, sy, sw, sh = ms[dash.DOC]
        self.assertEqual((tx, tw, sx, sw), (0, 160, 0, 160), "full width, the boxes under it")
        self.assertLess(ty, sy)

    def test_dragged_onto_the_bottom_and_right_bands_it_docks_there(self):
        for side in ("bottom", "right"):
            with self.subTest(side=side):
                dash = self.keyed()
                ms = self.drop_on(dash, side)
                self.assertEqual(dash.desk().host_of("tree"), dash.DOC)
                tx, ty, tw, th = ms["tree"]
                sx, sy, sw, sh = ms[dash.DOC]
                if side == "bottom":
                    self.assertEqual((tx, tw, sw), (0, 160, 160))
                    self.assertGreater(ty, sy)
                else:
                    self.assertEqual((ty, th), (sy, sh))
                    self.assertGreater(tx, sx)

    def test_dragged_back_onto_the_left_band_it_has_the_sidebars_shape(self):
        dash = self.keyed()
        self.drop_on(dash, "top")
        draw(dash)
        dash.focus_pane("tree")
        ms = self.drop_on(dash, "left")
        self.assertEqual(dash.desk().host_of("tree"), dash.DOC)
        self.assertEqual((ms["tree"][0], ms["tree"][2]), (0, 41), "a quarter of 160, as the sidebar is")
        self.assertEqual((ms[dash.DOC][1], ms[dash.DOC][3]), (ms["tree"][1], ms["tree"][3]))

    def test_w_d_docks_it_back_at_the_left_as_the_sidebar(self):
        dash = self.keyed()
        out(dash)
        W(dash, "d")
        ms = dash.desk().member_rects
        self.assertEqual((dash.desk().host_of("tree"), ms["tree"][0], ms["tree"][2]), (dash.DOC, 0, 41))

    def test_w_r_docks_it_back_at_the_left_at_a_quarter(self):
        dash = self.keyed()
        self.drop_on(dash, "top")
        draw(dash)
        dash.focus_pane("tree")
        W(dash, "r")
        ms = dash.desk().member_rects
        self.assertEqual((dash.desk().host_of("tree"), ms["tree"][0], ms["tree"][2]), (dash.DOC, 0, 41))

    def test_the_window_list_names_it_and_the_view_menu_checks_it(self):
        dash = self.keyed()
        lines = draw(dash)
        self.assertIn("Process", plain(lines, len(lines) - 3))   # (cut short as every entry when the list is full)
        item = next(i for menu in dash.menus() for i in d.menus.value(menu.items)
                    if not i.sep and i.submenu is None and "Process tree" in i.label.replace("&", ""))
        self.assertTrue(d.menus.value(item.checked) if hasattr(item, "checked") else True)
        dash.menu_do(item.action); draw(dash)
        self.assertFalse(dash.sidebar)
        dash.menu_do(item.action); draw(dash)
        self.assertEqual((dash.sidebar, dash.desk().host_of("tree")), (True, dash.DOC))


class ZoomedOut(unittest.TestCase):
    """T2.0: a member pulled out of its group while maximized in it (a double-click on its label) comes out at its own
    size, as W u gives when nothing is maximized, and the group is left un-maximized. Any docked member: the tree, a
    docked dialog."""

    def zoomed(self, label):
        lines = draw(self.dash)
        at = find(lines, lambda m: m.get("label") == label)
        self.assertIsNotNone(at)
        press(self.dash, lines, *at); press(self.dash, lines, *at)
        draw(self.dash)
        self.assertEqual(self.dash.desk().groups[self.dash.DOC].max, label)

    def test_the_tree_zoomed_in_its_group_and_pulled_out_is_its_own_size(self):
        self.dash = tree_on("mono")
        self.dash.side_focus = True
        draw(self.dash, 160, 45)
        self.zoomed("tree")
        w = out(self.dash)
        self.assertEqual((w.state, list(w.rect)), ("float", [0, 0, 41, 40]), "as W u gives it not zoomed")

    def test_a_docked_dialog_zoomed_and_pulled_out_is_its_own_size_and_the_group_is_left_unzoomed(self):
        self.dash = tree_on("mono")
        self.dash.key("?"); draw(self.dash, 160, 45)
        W(self.dash, "d")
        desk = self.dash.desk()
        own = list(desk.member_rects["help"])
        self.zoomed("help")
        W(self.dash, "u")
        w = desk.win_of("help")
        self.assertEqual((w.state, list(w.rect), desk.host_of("help")), ("float", own, None))
        g = desk.groups[self.dash.DOC]
        self.assertIsNone(g.max)
        self.assertEqual(g.open_panes(), ["tree", self.dash.DOC], "the tree and the boxes both shown again")

    def test_dragged_out_by_its_label_it_is_its_own_size_where_it_is_dropped(self):
        self.dash = tree_on("mono")
        self.dash.side_focus = True
        draw(self.dash, 160, 45)
        self.zoomed("tree")
        lines = draw(self.dash)
        at = find(lines, lambda m: m.get("label") == "tree")
        drag(self.dash, at, ws(self.dash, 60, 15), ws(self.dash, 70, 18))
        w = self.dash.desk().win_of("tree")
        self.assertEqual((w.state, w.rect[2:]), ("float", [41, 40]))


from test_saved_layouts import Base as SavedBase   # noqa: E402


class Saved(SavedBase):
    """T1.4: where the tree is comes back after a restart (a.windows["treewin"]; absent: docked at the left), and its
    docked width is still written in the shape an older build reads (a.windows["sidebar"])."""

    def restart(self):
        return self.start()

    def test_floating_it_comes_back_floating_where_it_was(self):
        dash = self.start({"tree_sidebar": True})
        dash.side_focus = True
        W(dash, "u"); draw(dash)
        rect = list(dash.desk().win_of("tree").rect)
        self.assertIn("free", self.raw()["windows"]["treewin"])
        again = self.restart()
        w = again.desk().win_of("tree")
        self.assertEqual((again.desk().host_of("tree"), w.state, list(w.rect)), (None, "float", rect))

    def test_minimized_alone_it_comes_back_minimized(self):
        dash = self.start({"tree_sidebar": True})
        dash.side_focus = True
        W(dash, "u")
        W(dash, "m"); draw(dash)
        self.assertTrue(self.raw()["windows"]["treewin"].get("min"))
        again = self.restart()
        self.assertTrue(again.desk().win_of("tree").min)
        self.assertFalse(again.desk().win_of(again.DOC).min)

    def test_docked_at_the_top_it_comes_back_there(self):
        dash = self.start({"tree_sidebar": True})
        dash.side_focus = True
        W(dash, "u")
        x, y, _w, _h = dash.desk().win_of("tree").rect
        drag(dash, ws(dash, x + 3, y), ws(dash, 60, 15), ws(dash, 80, 2))
        ms = dict(dash.desk().member_rects)
        self.assertEqual(self.raw()["windows"]["treewin"]["side"], "top")
        again = self.restart()
        self.assertEqual(again.desk().host_of("tree"), again.DOC)
        self.assertEqual(again.desk().member_rects["tree"], ms["tree"])

    def test_docked_at_the_left_it_writes_no_place_and_back_there_it_drops_the_one_written(self):
        dash = self.start({"tree_sidebar": True})
        self.assertNotIn("treewin", self.raw().get("windows", {}))
        dash.side_focus = True
        W(dash, "u"); draw(dash)
        self.assertIn("treewin", self.raw()["windows"])
        W(dash, "d"); draw(dash)
        self.assertNotIn("treewin", self.raw()["windows"])

    def test_a_restart_where_it_was_put_writes_nothing(self):
        dash = self.start({"tree_sidebar": True})
        dash.side_focus = True
        W(dash, "u"); draw(dash)
        was = self.prefs.read_text()
        again = self.restart()
        draw(again); draw(again)
        self.assertEqual(self.prefs.read_text(), was)

    def test_closed_its_place_is_kept_and_v_after_a_restart_opens_it_there(self):
        dash = self.start({"tree_sidebar": True})
        dash.side_focus = True
        W(dash, "u"); draw(dash)
        where = self.raw()["windows"]["treewin"]
        dash.key("v"); draw(dash)
        self.assertEqual((self.raw()["tree_sidebar"], self.raw()["windows"]["treewin"]), (False, where))
        again = self.restart()
        again.key("v"); draw(again)
        self.assertEqual((again.desk().host_of("tree"), again.desk().win_of("tree").state), (None, "float"))

    def test_the_width_it_writes_is_the_one_an_older_build_reads(self):
        """19f9708 read a.windows["sidebar"] into Grid({"tree", "boxes"}, 1:3, shared) (its side_grid): the tree widened
        here is that wide there."""
        dash = self.start({"tree_sidebar": True})
        g = dash.desk().groups[dash.DOC]
        self.assertTrue(g.grow("tree", "row", 12))
        dash.desk().remember(); draw(dash)
        tw = dash.desk().member_rects["tree"][2]
        old = d.panes.Grid({"tree": (24, 4), "boxes": (24, 4)}, {"all": (0, {"row": [("tree", 1), ("boxes", 3)]})},
                           shared=True)
        old.from_json(self.raw()["windows"]["sidebar"].get("panes"))
        self.assertEqual(old.layout((0, 0, 160, 40)).panes["tree"][2], tw)


if __name__ == "__main__":
    unittest.main()
