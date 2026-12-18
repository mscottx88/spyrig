"""Redesign phase 3: the process tree as a sidebar of the session window (width as written: a quarter of
the window, 24 cells at least, hidden below 47 columns). Step 3.2: its place and drawing; reached with dash.sidebar = True.
Now the tree is a window, docked by
default into the session's window at its left: the same place, its label "Process tree" on the title line."""
import re, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_frame import LOOKS, dash_in, down, drag
from test_frame_sides import check_sides, glyphs
from test_mouse import draw, press, release, text_at
from test_shared_borders import cells


def side_help(theme="phosphor", icons="emoji", sidebar=True, **kw):
    """The grid's busy fixture with the sidebar on (3.2 reaches it by the attribute; `v` does from 3.4)."""
    dash = dash_in(theme=theme, icons=icons, **kw)
    dash.sidebar = sidebar
    return dash


def where(dash, pane):
    """A pane's rect on the screen (x, y, w, h)."""
    x, y, w, h = dash._rects[pane]
    return x, dash._ws[0] + y, w, h


class Place(unittest.TestCase):
    def test_it_is_a_pane_at_the_left_the_whole_height_of_the_window_and_the_boxes_keep_the_rest(self):
        dash = side_help()
        draw(dash)
        tx, ty, tw, th = where(dash, "tree")
        self.assertEqual((tx, tw), (0, 41))
        mx, my, mw, _mh = where(dash, "main")
        self.assertEqual(mx, tw - 1, "the boxes start on the sidebar's line: one line between them")
        self.assertEqual(mx + mw, 160)
        self.assertEqual(my, ty + 1, "the boxes hang one row under the window's title line")
        boxes = [p for p in dash.order if p in dash._rects]
        self.assertTrue(boxes)
        self.assertTrue(all(dash._rects[p][1] + dash._rects[p][3] <= th for p in boxes))
        bottom = max(dash._rects[p][1] + dash._rects[p][3] for p in boxes)
        self.assertEqual(bottom, th, "the sidebar and the boxes end on the same line")
        self.assertNotIn("tree", dash.doc_panes(), "a window docked into the session's window, not one of its panes")
        self.assertEqual(dash.desk().host_of("tree"), dash.DOC)

    def test_the_boxes_have_fewer_columns_for_it(self):
        off, on = side_help(sidebar=False), side_help()
        draw(off), draw(on)
        self.assertEqual(off.cols, 2)
        self.assertEqual(on.cols, 1, "160 columns less the sidebar: one column of boxes")

    def test_its_default_width_is_a_quarter_at_every_size(self):
        for W, tree, boxes in ((78, 24, 55), (93, 24, 70), (160, 41, 120), (220, 56, 165)):
            with self.subTest(width=W):
                dash = side_help()
                draw(dash, W, 45)
                _x, _y, tw, _h = where(dash, "tree")
                mx, _y, mw, _h = where(dash, "main")
                self.assertEqual(tw, tree, W)
                self.assertEqual(mx, tw - 1)
                right = max(dash._rects[p][0] + dash._rects[p][2] for p in dash.order if p in dash._rects)
                self.assertEqual(right, W, "the boxes run to the frame's side")
                self.assertEqual(W - tw + 1, boxes, "the boxes' width: what is left, the shared line counted in both")

    def test_below_47_columns_it_gives_way_and_the_setting_stays_on(self):
        for W in (46, 40, 30):
            with self.subTest(width=W):
                dash = side_help()
                lines = draw(dash, W, 30)
                self.assertNotIn("tree", dash._rects)
                self.assertFalse(dash.side_shown())
                self.assertTrue(dash.sidebar)
                off = side_help(sidebar=False)
                # (a clock may tick between the two; the window list names the tree, open though it gave way)
                still = lambda ls, dash: [re.sub(r"\d+s ago", "Ns ago", "".join(s.text for s in l))
                                          for l in ls[dash._ws[0]:dash._ws[0] + dash._ws[1]]]
                self.assertEqual(still(lines, dash), still(draw(off, W, 30), off), "the boxes fill the window as with it off")
        dash = side_help()
        draw(dash, 47, 30)
        self.assertTrue(dash.side_shown(), "47 columns: 24 and 24 sharing a line")
        self.assertEqual(where(dash, "tree")[2], 24)

    def test_it_lists_every_process_the_tree_has_and_lights_the_selected_one(self):
        dash = side_help()
        lines = draw(dash)
        text = "\n".join(cells(lines, y) for y in range(len(lines)))
        for title in ("gate web", "test:all", "watch", "Stuck agent"):
            self.assertIn(title, text, "a row for each process: commands, monitors and agents")
        self.assertEqual(dash.tree_order[:1], ["main"])
        self.assertIn("m1", dash.tree_order, "a monitor has a row though it has no box")
        self.assertNotIn("m1", dash.order)

    def test_a_process_with_no_box_keeps_the_selection_and_lights_only_its_row(self):
        dash = side_help()
        draw(dash)
        dash.sel = "m1"
        draw(dash)
        self.assertEqual(dash.sel, "m1", "the sidebar lists it: the selection stays")
        self.assertNotIn("m1", dash.order)

    def test_a_selection_that_is_gone_goes_to_the_first_box(self):
        dash = side_help()
        draw(dash)
        dash.sel = "nobody"
        draw(dash)
        self.assertIn(dash.sel, dash.order)

    def test_off_it_is_not_laid_out_at_all(self):
        dash = side_help(sidebar=False)
        draw(dash)
        self.assertNotIn("tree", dash._rects)


class Frame(unittest.TestCase):
    def test_the_frame_sides_stay_whole_and_tees_join_its_lines_in_every_look_and_size(self):
        for theme, icons in LOOKS:
            for W, H in ((78, 52), (160, 45), (93, 52)):
                with self.subTest(theme=theme, icons=icons, size=(W, H)):
                    dash = side_help(theme, icons)
                    lines = draw(dash, W, H)
                    check_sides(self, dash, lines, W, H, "sidebar")
                    t = glyphs(dash)
                    tx, ty, tw, th = where(dash, "tree")
                    top, bottom = cells(lines, ty), cells(lines, ty + th - 1)
                    self.assertEqual(top[tw - 1], t["top_divider"], f"the sidebar's line meets the title line: {top!r}")
                    self.assertEqual(bottom[tw - 1], t["bottom_divider"], f"and the bottom line: {bottom!r}")
                    for y in range(ty + 1, ty + th - 1):   # the line between the sidebar and the boxes is a vertical or a tee
                        self.assertIn(cells(lines, y)[tw - 1], (t["vertical"], t["row_left"], t["row_cross"]), f"row {y}")

    def test_there_is_one_title_line_the_trees_label_over_its_column_and_the_title_over_the_boxes(self):
        """the tree is a window; docked, its label is on the one title line over its own column (its
        grip), and the session's title starts right of its line, over the boxes."""
        for theme, icons in LOOKS:
            with self.subTest(theme=theme, icons=icons):
                dash = side_help(theme, icons)
                lines = draw(dash)
                tx, ty, tw, _h = where(dash, "tree")
                top = cells(lines, ty)
                ws = range(dash._ws[0], dash._ws[0] + dash._ws[1])
                self.assertEqual(sum("Process tree" in cells(lines, y) for y in ws), 1, "its label, once (and in the window list)")
                self.assertTrue(tx + 2 <= top.index("Process tree") < tx + tw - 1, "the label over the tree's column")
                self.assertEqual(sum("main session" in cells(lines, y) and y == ty for y in range(len(lines))), 1,
                                 "the window's title line carries the session title once")
                self.assertGreater(top.index("main session"), tx + tw - 1, "the title over the boxes, right of its line")
                self.assertIn("cache", top, "the main session's figures stay on the title line")

    def test_a_process_window_docked_beside_it_draws_and_nothing_breaks_at_any_size(self):
        for W, H in ((160, 45), (93, 30), (78, 24), (47, 20), (40, 12)):
            with self.subTest(size=(W, H)):
                dash = side_help()
                draw(dash, W, H)
                dash.key("W")
                dash.key("esc")
                dash.key("enter")                                  # a process window, maximized
                draw(dash, W, H)
                self.assertTrue(dash.front_window())
                dash.key("esc")
                lines = draw(dash, W, H)
                check_sides(self, dash, lines, W, H, "after the window closed")


def row_at(dash, lines, text):
    """(x, y) of a tree row in the sidebar by a word of its title: its first cells, left of the line the boxes start at."""
    tw = where(dash, "tree")[2]
    for y in range(len(lines)):
        row = cells(lines, y)
        i = row[:tw].find(text)
        if i >= 0:
            return i, y
    raise AssertionError(text)


def focused(sidebar_has=True, size=(160, 45), **kw):
    dash = side_help(**kw)
    draw(dash, *size)
    if sidebar_has:
        dash.focus_pane("tree")
    return dash


class Keys(unittest.TestCase):
    def test_arrows_home_end_and_pages_move_the_selection_along_the_rows_clamped(self):
        dash = focused()
        dash.sel = "main"
        rows = dash.tree_order
        for k, want in (("down", rows[1]), ("down", rows[2]), ("up", rows[1]), ("end", rows[-1]), ("down", rows[-1]),
                        ("home", rows[0]), ("up", rows[0])):
            dash.key(k)
            draw(dash)
            self.assertEqual(dash.sel, want, k)
        room = dash._tree_room
        dash.key("pgdn"); draw(dash)
        self.assertEqual(dash.sel, rows[min(len(rows) - 1, room - 1)])
        self.assertTrue(dash.side_active(), "the keys stay in the sidebar")

    def test_selecting_a_row_brings_its_box_forward_and_a_process_with_no_box_lights_only_its_row(self):
        dash = focused(size=(78, 20))
        draw(dash, 78, 20)
        dash.sel = "a3"
        draw(dash, 78, 20)
        self.assertEqual(dash.page, 2, "its box's page comes forward")
        self.assertIn("a3", dash._rects)
        dash.sel = "m1"                                         # a monitor: a row, no box
        draw(dash, 78, 20)
        self.assertEqual(dash.sel, "m1")
        self.assertTrue(dash.side_active())

    def test_left_and_right_fold_and_unfold_and_minus_and_equals_fold_all_and_unfold_all(self):
        dash = focused()
        dash._ns["a2"].owner = "a1"                              # a1 has a child now: - has something to fold
        dash.sel = "main"
        draw(dash)
        n = len(dash.tree_order)
        dash.key("left"); draw(dash)
        self.assertLess(len(dash.tree_order), n, "main folded: its children are hidden")
        self.assertEqual(dash.sel, "main")
        dash.key("right"); draw(dash)
        self.assertEqual(len(dash.tree_order), n)
        dash.key("-"); draw(dash)
        shown = len(dash.tree_order)
        self.assertLess(shown, n)
        dash.key("="); draw(dash)
        self.assertEqual(len(dash.tree_order), n)
        self.assertEqual(dash.proc_windows(), [])   # (folding opens nothing)

    def test_enter_and_z_open_the_process_window_and_esc_closes_it_leaving_the_sidebar_as_it_was(self):
        for k in ("enter", "z"):
            with self.subTest(key=k):
                dash = focused()
                dash.sel = "b2"
                draw(dash)
                dash.key(k); draw(dash)
                wid = dash.front_proc()
                self.assertEqual(wid, dash.proc_wid("b2"))
                self.assertFalse(dash.desk().win_of(wid).max)   # (beside the tree, not maximized)
                self.assertEqual(dash.desk().stand_in_for(dash.DOC), wid)
                dash.key("esc"); draw(dash)
                self.assertIsNone(dash.front_proc())
                self.assertEqual(dash.sel, "b2")
                self.assertTrue(dash.side_active(), "the keys are where they were: in the sidebar")

    def test_esc_gives_the_keys_to_the_boxes_and_the_boxes_arrows_are_the_grids_not_the_rows(self):
        dash = focused()
        dash.sel = "main"
        dash.key("esc"); draw(dash)
        self.assertFalse(dash.side_active())
        self.assertEqual(dash.screen_name(), "grid:tree")
        dash.key("down"); draw(dash)
        self.assertEqual(dash.sel, "b1", "the box below main, not the next row of the tree")
        dash.focus_pane("tree")
        self.assertEqual(dash.screen_name(), "tree")
        self.assertEqual(dash.active_pane(), "tree")

    def test_the_selection_acts_for_the_keys_of_the_process_whichever_side_has_them(self):
        dash = focused()
        dash.sel = "b3"
        draw(dash)
        was = dash.gauge_at
        dash.key("g"); draw(dash)                              # a main-screen key: still the main screen's
        self.assertNotEqual(dash.gauge_at, was)
        self.assertTrue(dash.side_active())


class Mouse(unittest.TestCase):
    def test_a_click_on_a_row_selects_it_and_gives_the_sidebar_the_keys_and_opens_nothing(self):
        dash = side_help()
        dash.focus_pane("main")
        lines = draw(dash)
        x, y = row_at(dash, lines, "gate web")
        press(dash, lines, x + 4, y)
        draw(dash)
        self.assertEqual(dash.sel, "b1")
        self.assertTrue(dash.side_active())
        self.assertIsNone(dash.front_proc(), "a click only selects")

    def test_a_second_click_on_the_active_row_and_a_double_click_open_its_window(self):
        dash = side_help()
        lines = draw(dash)
        x, y = row_at(dash, lines, "gate web")
        press(dash, lines, x + 4, y)
        draw(dash)
        self.assertIsNone(dash.front_proc())
        lines = draw(dash)
        press(dash, lines, x + 4, y)                            # the same row again: its window
        self.assertEqual(dash.front_proc(), dash.proc_wid("b1"))

    def test_a_click_on_a_box_takes_the_keys_from_the_sidebar_and_the_fold_mark_folds(self):
        dash = focused()
        lines = draw(dash)
        bx, by, bw, bh = where(dash, "b2")
        press(dash, lines, bx + 4, by)                          # (on its label: a line of its text would zoom it)
        draw(dash)
        self.assertFalse(dash.side_active())
        self.assertEqual(dash.sel, "b2")
        dash.sel = "main"
        lines = draw(dash)
        n = len(dash.tree_order)
        hit = next(((x, y) for y in range(len(lines)) for x in range(where(dash, "tree")[2])
                    if d.hit_at(lines, x, y).get("hit") == ("fold", "main")), None)
        self.assertIsNotNone(hit, "the main row has a fold mark")
        press(dash, lines, *hit)
        draw(dash)
        self.assertLess(len(dash.tree_order), n)

    def test_the_wheel_over_the_sidebar_moves_the_selection_and_over_a_box_scrolls_that_box(self):
        dash = side_help()
        dash.focus_pane("main")
        lines = draw(dash)
        x, y = row_at(dash, lines, "gate web")
        dash.sel = "main"
        dash.mouse_wheel(1, d.hit_at(lines, x + 4, y))
        self.assertEqual(dash.sel, dash.tree_order[1], "one row down, though the boxes have the keys")
        self.assertFalse(dash.side_active())
        bx, by, bw, bh = where(dash, "b2")
        before = dash.sel
        dash.mouse_wheel(-1, d.hit_at(lines, bx + 6, by + 2))
        self.assertEqual(dash.sel, before)
        self.assertGreater(dash.__dict__.get("box_back", {}).get("b2", 0), 0, "that box scrolled back in time")


class Edge(unittest.TestCase):
    def edge(self, dash):
        tx, ty, tw, th = where(dash, "tree")
        return tw - 1, ty + th // 2

    def test_dragging_its_edge_sets_the_width_never_under_24_for_either_side_and_it_is_saved(self):
        dash = side_help()
        dash.a.remember = True
        dash.a.windows = {}
        draw(dash)
        ex, ey = self.edge(dash)
        for to, want in ((ex + 20, 61), (5, 24), (150, 160 - 24 + 1)):
            drag(dash, self.edge(dash), (to, ey))
            self.assertEqual(where(dash, "tree")[2], want, to)
        saved = dash.a.windows.get("sidebar", {})
        self.assertIn("panes", saved, "the width is in a.windows['sidebar']")

    def test_esc_during_the_drag_puts_it_back_double_click_goes_to_a_quarter_and_z_undoes(self):
        dash = side_help()
        dash.a.remember = False
        draw(dash)
        ex, ey = self.edge(dash)
        down(dash, draw(dash), ex, ey)
        release(dash, ex + 15, ey, kind="drag"); draw(dash)
        self.assertEqual(where(dash, "tree")[2], 56)
        dash.key("esc"); draw(dash)
        self.assertEqual(where(dash, "tree")[2], 41, "cancelled")
        drag(dash, self.edge(dash), (ex + 10, ey))
        self.assertEqual(where(dash, "tree")[2], 51)
        ex, ey = self.edge(dash)
        lines = draw(dash)
        press(dash, lines, ex, ey)                                # a double-click on the edge
        release(dash, ex, ey, lines=lines)
        press(dash, draw(dash), ex, ey)
        draw(dash)
        self.assertEqual(where(dash, "tree")[2], 41, "back to a quarter, not half and half")

    def test_a_restart_keeps_the_width_and_w_r_resets_it(self):
        dash = side_help()
        dash.a.remember = False
        dash.a.windows = {}
        draw(dash)
        drag(dash, self.edge(dash), (self.edge(dash)[0] + 12, self.edge(dash)[1]))
        draw(dash)                                               # (the frame after a change saves it)
        self.assertEqual(where(dash, "tree")[2], 53)
        again = side_help()
        again.a.windows = dash.a.windows
        draw(again)
        self.assertEqual(where(again, "tree")[2], 53, "the saved width comes back")
        again.focus_pane("tree")
        again.key("W"); again.key("r"); draw(again)
        self.assertEqual(where(again, "tree")[2], 41)


class Focus(unittest.TestCase):
    def test_the_sidebar_has_the_comet_while_it_has_the_keys_and_the_selected_box_otherwise(self):
        for theme, icons in LOOKS:
            with self.subTest(theme=theme, icons=icons):
                dash = side_help(theme, icons)
                draw(dash)
                dash.focus_pane("main")
                self.assertEqual(dash.active_window(), "grid")
                dash.focus_pane("tree")
                self.assertEqual(dash.active_window(), "tree")
                self.assertEqual(dash.active_pane(), "tree")

    def test_the_focus_mark_is_on_the_lines_round_the_sidebar_when_it_has_the_keys(self):
        for theme, icons in LOOKS:
            with self.subTest(theme=theme, icons=icons):
                a = side_help(theme, icons); b = side_help(theme, icons)
                draw(a); draw(b)
                a.focus_pane("main"); b.focus_pane("tree")
                la, lb = draw(a), draw(b)
                self.assertNotEqual(d.cell_styles(la[where(a, "tree")[1] + 8]), d.cell_styles(lb[where(b, "tree")[1] + 8]),
                                    "the sidebar's lines are marked when it has the keys")

    def test_ctrl_arrows_on_the_tree_move_it_in_its_window_as_any_docked_window(self):
        """the tree is a window (it was a region that "stays at the left of the window"): Ctrl+← →
        move it to that side of the window it is docked into, as they move any docked window."""
        dash = focused()
        dash.key("ctrl_right"); draw(dash)
        tx, _ty, tw, _th = where(dash, "tree")
        self.assertEqual(tx + tw, 160, "at the right of the session's window")
        self.assertLess(where(dash, "main")[0], tx)
        dash.key("ctrl_left"); draw(dash)
        self.assertEqual(where(dash, "tree")[0], 0, "back at the left")


if __name__ == "__main__":
    unittest.main()
