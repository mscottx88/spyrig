"""The tree drill-in. Every way in to a process's listing goes through one door, drill()."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_mouse import draw, find, press, text_at
from test_process_windows import proc_dash
from test_sidebar import row_at
from test_mouse import plain


def recorded(dash):
    """dash.drill replaced by a recorder (each call's process and line), which then does what drill does."""
    calls = []
    real = getattr(type(dash), "drill", None)

    def drill(nid, line=None):
        calls.append((nid, line))
        return real(dash, nid, line) if real is not None else None
    dash.drill = drill
    return calls


class OneDoor(unittest.TestCase):
    """Every gesture of a drill-in (design tree-drill §1.1) calls drill(): no key("z") detours."""

    def test_enter_and_z_on_a_box_and_in_the_tree(self):
        for side in (False, True):
            for k in ("enter", "z"):
                with self.subTest(sidebar_has_the_keys=side, key=k):
                    dash = proc_dash()
                    if side:
                        dash.sidebar = True
                        draw(dash)
                        dash.focus_pane("tree")
                    calls = recorded(dash)
                    dash.key(k)
                    self.assertEqual(calls, [("b2", None)])

    def test_a_double_click_on_a_tree_row(self):
        """A click selects it and opens nothing; a double-click is a drill-in (with the keys)."""
        dash = proc_dash()
        dash.sidebar, dash.a.mouse, dash.a.mouse_tty = True, True, True
        lines = draw(dash)
        x, y = row_at(dash, lines, "gate web")
        calls = recorded(dash)
        press(dash, lines, x + 4, y)
        self.assertEqual(calls, [], "a click is no drill-in")
        self.assertEqual((dash.sel, dash.proc_windows()), ("b1", []))
        dash._click = None; lines = draw(dash)
        press(dash, lines, x + 4, y)
        self.assertEqual(calls, [], "nor is a second one a while later")
        press(dash, lines, x + 4, y)
        self.assertEqual(calls, [("b1", None)])

    def test_a_double_click_on_a_line_in_a_grid_box(self):
        """A click selects the line; a double-click, or Enter after the click, drills in at it."""
        for how in ("double", "enter"):
            with self.subTest(how=how):
                dash = proc_dash()
                dash.a.mouse, dash.a.mouse_tty = True, True
                lines = draw(dash)
                calls = recorded(dash)
                x, y = text_at(lines, "b2 line 77")
                press(dash, lines, x + 1, y)
                self.assertEqual((calls, dash.sel, dash.box_line("b2")), ([], "b2", 77))
                if how == "double":
                    press(dash, lines, x + 1, y)
                else:
                    dash.key("enter")
                self.assertEqual(calls, [("b2", 77)])

    def test_a_double_click_on_a_box_and_on_its_label(self):
        for what in ("box", "label"):
            with self.subTest(on=what):
                dash = proc_dash()
                dash.a.mouse, dash.a.mouse_tty = True, True
                lines = draw(dash)
                pick = (lambda m: m.get("hit") == ("node", "b1")) if what == "box" else (lambda m: m.get("label") == "b1")
                at = find(lines, pick)
                self.assertIsNotNone(at)
                calls = recorded(dash)
                press(dash, lines, *at)
                press(dash, lines, *at)
                if what == "box":
                    self.assertEqual(calls, [("b1", None)])
                else:   # its name: maximized in the session's window, as a window's title (window contract C4)
                    self.assertEqual((calls, dash.pane_state("b1")), ([], "max"))

    def test_process_zoom_infos_enter_and_the_waiting_lists_jump(self):
        dash = proc_dash()
        calls = recorded(dash)
        zoom = next(i for menu in dash.menus() for i in d.menus.value(menu.items)
                    if not i.sep and i.submenu is None and i.key == "Enter" and "Zoom" in i.label)
        dash.menu_do(zoom.action)
        self.assertEqual(calls, [("b2", None)], "Process > Zoom")
        dash = proc_dash()
        dash.key("i"); draw(dash)
        calls = recorded(dash)
        dash.info_open("a1")
        self.assertEqual(calls, [("a1", None)], "info's Enter")
        dash = proc_dash()
        dash.wait_items = lambda now=None: [dict(tasks=dash.tasks, node="a1", kind="permission", mark="!", what="Bash: x",
                                                 where="main session", since=0, dim=False)]
        dash.key("enter")
        calls = recorded(dash)
        dash.key("!")
        self.assertEqual(calls, [("a1", None)], "! from a process window")

    def test_the_finished_agents_box_shows_the_tree(self):
        dash = proc_dash()
        dash.sel = "finished"
        dash.key("enter")
        self.assertTrue(dash.sidebar)
        self.assertEqual(dash.proc_windows(), [])

    def test_a_box_with_no_process_chosen_while_processes_have_the_boxes_place_shows_over_them(self):
        for p in ("finished", "deploys"):
            with self.subTest(p):
                dash = beside()
                dash.deploys = {"web": ["no runs"]}
                dash.key("enter")
                draw(dash, 160, 45)
                wid = dash.proc_standing()
                dash.list_click(p)
                draw(dash, 160, 45)
                self.assertEqual((dash.active_pane(), dash.proc_standing()), (f"session/{p}", wid))
                self.assertIn(f"session/{p}", dash._rects)
                dash.arrange_panes("z")
                draw(dash, 160, 45)
                self.assertEqual((dash.part_windows(), dash.proc_standing()), ([], wid))


def beside(theme="phosphor", size=(160, 45), keys="tree"):
    """proc_dash with the tree docked at the left (b2 selected), the keys in the tree (keys="tree") or the boxes."""
    dash = proc_dash(theme=theme)
    dash.sidebar = True
    dash.side_focus = keys == "tree"
    draw(dash, *size)
    return dash


def standing(dash):
    return dash.desk().stand_in_for(dash.DOC)


class Beside(unittest.TestCase):
    """With the tree on screen a drill-in shows the process's window beside the tree, in the boxes' place, with those
    there already; with it off screen, maximized."""

    def drilled(self, theme="phosphor", size=(160, 45), keys="tree"):
        dash = beside(theme, size, keys)
        self.tw = dash.desk().member_rects["tree"]
        dash.key("enter")
        draw(dash, *size)
        self.assertEqual(standing(dash), dash.proc_wid("b2"), "shown beside the tree")
        return dash

    def assert_beside(self, dash, wid):
        desk = dash.desk()
        self.assertEqual(standing(dash), wid)
        self.assertFalse(desk.win_of(wid).max, "not maximized over the frame")
        self.assertIn("tree", desk.member_rects, "the tree stays on screen")
        self.assertIn("tree", dash._rects)
        tx, _ty, tw, _th = desk.member_rects["tree"]
        lx = dash._rects[f"{wid}/list"][0]
        self.assertEqual(lx, tx + tw - 1, "the listing starts right of the tree, on the line it shares")
        self.assertNotIn(dash.DOC, desk.member_rects, "the boxes are hidden while it is there")
        self.assertFalse([b for b in dash._boxes if b in dash._rects], "no box drawn, none to click")

    def test_enter_in_the_tree_shows_the_process_beside_it_with_the_keys_on_its_listing(self):
        for theme in ("phosphor", "mono", "terminal"):
            with self.subTest(theme=theme):
                dash = self.drilled(theme)
                wid = dash.proc_wid("b2")
                self.assert_beside(dash, wid)
                self.assertEqual(dash.desk().member_rects["tree"], self.tw, "the tree's width unchanged")
                self.assertEqual((dash.front_window(), dash.proc_focus(wid)), (wid, f"{wid}/list"))
                self.assertEqual(dash.sel, "b2", "its row stays lit in the tree")

    def test_enter_on_a_box_with_the_tree_beside_shows_it_there_too(self):
        dash = self.drilled(keys="boxes")
        self.assert_beside(dash, dash.proc_wid("b2"))

    def test_a_click_on_a_tree_row_only_selects_it_a_double_click_opens_it_with_the_keys(self):
        for how in ("click", "double"):
            with self.subTest(how=how):
                dash = beside()
                dash.a.mouse, dash.a.mouse_tty = True, True
                lines = draw(dash)
                x, y = row_at(dash, lines, "gate web")
                press(dash, lines, x + 4, y)
                if how == "double":
                    press(dash, lines, x + 4, y)
                draw(dash)
                wid = dash.proc_wid("b1")
                if how == "double":
                    self.assert_beside(dash, wid)
                else:
                    self.assertEqual(dash.proc_windows(), [])
                self.assertEqual((dash.sel, dash.front_window()), ("b1", "tree" if how == "click" else wid))

    def test_a_double_click_on_a_line_in_a_grid_box_shows_it_beside_the_tree_the_cursor_on_that_line(self):
        dash = beside(keys="boxes")
        dash.a.mouse, dash.a.mouse_tty = True, True
        lines = draw(dash)
        x, y = text_at(lines, "b2 line 77")
        press(dash, lines, x + 1, y)
        self.assertIsNone(standing(dash), "a click only selects the line")
        press(dash, lines, x + 1, y)
        lines = draw(dash)
        wid = dash.proc_wid("b2")
        self.assert_beside(dash, wid)
        self.assertEqual(dash._procs[wid]["z"]["cursor"], 77)
        self.assertIn("b2 line 77 in full", "\n".join(plain(lines, y) for y in range(len(lines))))

    def test_esc_gives_the_keys_to_the_tree_and_closes_nothing(self):
        for keys in ("tree", "boxes"):
            with self.subTest(drilled_from=keys):
                dash = self.drilled(keys=keys)
                wid = dash.proc_wid("b2")
                for _ in range(2):               # (in the tree Esc gives them back to the process, and so on)
                    dash.key("esc"); draw(dash)
                    self.assertEqual((standing(dash), dash.front_window()), (wid, "tree"))
                    self.assert_beside(dash, wid)
                    dash.key("esc"); draw(dash)
                    self.assertEqual((standing(dash), dash.front_window()), (wid, wid))
                self.assertEqual(dash.desk().member_rects["tree"], self.tw)

    def test_z_fills_the_frame_and_esc_or_z_put_it_back_beside_the_tree(self):
        for back in ("esc", "z"):
            with self.subTest(back=back):
                dash = self.drilled()
                wid = dash.proc_wid("b2")
                dash.key("z"); draw(dash)
                w = dash.desk().win_of(wid)
                self.assertTrue(w.max)
                self.assertEqual(list(w.rect), [0, 0, 160, 40])
                dash.key(back); draw(dash)
                self.assert_beside(dash, wid)
                self.assertEqual(dash.desk().member_rects["tree"], self.tw)

    def test_maximized_by_z_its_restore_button_makes_it_a_normal_window_and_the_boxes_are_back(self):
        dash = self.drilled()
        wid = dash.proc_wid("b2")
        dash.key("z"); draw(dash)
        dash.desk().command("x", wid); dash.after_desk(); draw(dash)   # (❐, W x, its title's double-click)
        desk = dash.desk()
        self.assertEqual((standing(dash), desk.win_of(wid).state, desk.host_of(wid)), (None, "float", None))
        self.assertIn(dash.DOC, desk.member_rects)
        dash.key("esc"); draw(dash)
        self.assertNotIn(wid, dash._procs, "floating: Esc closes it, as any floating process window")

    def test_q_w_w_and_x_on_its_listing_close_it_and_the_boxes_come_back(self):
        for how in ("q", "Ww", "x"):
            with self.subTest(how=how):
                dash = self.drilled()
                wid = dash.proc_wid("b2")
                if how == "q":
                    self.assertTrue(dash.key("q"), "q closes it, never quits")
                elif how == "Ww":
                    dash.key("W"); dash.key("w"); dash.key("esc")
                else:
                    self.assertEqual(dash.pane_op("close", f"{wid}/list"), "closed")
                draw(dash)
                self.assertNotIn(wid, dash._procs)
                self.assertIsNone(standing(dash))
                self.assertIn(dash.DOC, dash.desk().member_rects)
                self.assertEqual(dash.desk().member_rects["tree"], self.tw)

    def test_w_u_floats_it_and_the_boxes_come_back(self):
        dash = self.drilled()
        wid = dash.proc_wid("b2")
        dash.key("W"); dash.key("u"); dash.key("esc"); draw(dash)
        desk = dash.desk()
        self.assertEqual((standing(dash), desk.host_of(wid), desk.win_of(wid).state), (None, None, "float"))
        self.assertIn(dash.DOC, desk.member_rects)

    def test_w_m_minimizes_the_whole_window_and_restoring_brings_the_process_back_beside_the_tree(self):
        dash = self.drilled()
        wid = dash.proc_wid("b2")
        dash.key("W"); dash.key("m"); dash.key("esc"); draw(dash)
        desk = dash.desk()
        self.assertTrue(desk.win_of(dash.DOC).min, "docked together: one window, minimized whole")
        self.assertIs(desk.win_of(wid), desk.win_of(dash.DOC))
        dash.show_pane(wid); draw(dash)
        self.assert_beside(dash, wid)

    def test_w_r_puts_every_process_window_beside_the_tree_and_w_z_takes_it_back(self):
        dash = self.drilled()
        dash.drill("a1"); draw(dash)
        a, b = dash.proc_wid("b2"), dash.proc_wid("a1")
        dash.key("W"); dash.key("u"); dash.key("esc"); draw(dash)     # (one of them out, floating)
        was = {p: tuple(r) for p, r in dash._rects.items()}
        self.assertEqual(dash.proc_stands(), [a])
        dash.key("W"); dash.key("r"); dash.key("esc"); draw(dash)
        self.assertEqual(dash.desk().member_rects["tree"], self.tw)
        self.assertEqual(dash.proc_stands(), [a, b])
        self.assert_tiled(dash, [a, b])
        dash.key("W"); dash.key("z"); dash.key("esc"); draw(dash)
        self.assertEqual({p: tuple(r) for p, r in dash._rects.items()}, was)

    def test_w_r_with_the_tree_closed_leaves_them_maximized(self):
        dash = proc_dash()
        dash.drill("b2"); draw(dash)
        dash.key("W"); dash.key("r"); dash.key("esc"); draw(dash)
        self.assertTrue(dash.desk().win_of(dash.proc_wid("b2")).max)

    def test_a_double_click_on_its_name_maximizes_one_among_the_others_and_back(self):
        dash = self.drilled()
        dash.a.mouse, dash.a.mouse_tty = True, True
        dash.drill("a1"); lines = draw(dash)
        for wid, on in ((dash.proc_wid("a1"), lambda m: m.get("label") == f"{wid}/list"),
                        (dash.proc_wid("b2"), lambda m: "name" in m)):
            rect = dash.desk().member_rects[wid]
            for full in (True, False):
                dash._click = None
                at = find(lines, on) or find(lines, lambda m: "name" in m)   # (alone, its name is the title)
                press(dash, lines, *at); lines = draw(dash)
                press(dash, lines, *at); lines = draw(dash)
                self.assertEqual(dash.desk().groups[dash.DOC].max, wid if full else None)
            self.assertEqual(dash.desk().member_rects[wid], rect)

    def test_a_box_chosen_in_the_window_list_shows_its_process_beside_the_tree_too(self):
        dash = self.drilled()
        wid, other = dash.proc_wid("b2"), dash.proc_wid("a1")
        dash.show_pane("a1"); draw(dash)
        self.assertEqual(dash.proc_stands(), [wid, other])
        self.assertEqual((dash.sel, dash.front_window()), ("a1", other))

    def test_view_process_tree_closes_the_tree_and_the_process_stays_esc_then_closes_it(self):
        # (the key v did this from the process; it is the tree's key, so it does nothing there now: window contract
        # C12, G5)
        dash = self.drilled()
        wid = dash.proc_wid("b2")
        dash.key("v"); draw(dash)
        self.assertTrue(dash.sidebar)
        dash.menu_do(("main", "v")); draw(dash)
        desk = dash.desk()
        self.assertFalse(dash.sidebar)
        self.assertEqual(standing(dash), wid)
        self.assertNotIn("tree", desk.member_rects)
        self.assertFalse(desk.win_of(wid).max)
        dash.key("esc"); draw(dash)
        self.assertIsNone(standing(dash))
        self.assertTrue([b for b in dash._boxes if b in dash._rects])

    def test_v_in_maximized_process_windows_puts_them_all_beside_the_tree_which_has_the_keys(self):
        for how in ("key", "menu"):
            with self.subTest(how=how):
                dash = proc_dash()
                dash.key("enter"); draw(dash)
                dash.drill("a1"); draw(dash)
                a, b = dash.proc_wid("b2"), dash.proc_wid("a1")
                self.assertTrue(dash.desk().win_of(a).max and dash.desk().win_of(b).max, "the tree closed: maximized")
                self.assertEqual(dash.proc_windows(), [a, b], "the earlier one stays behind")
                dash.key("v") if how == "key" else dash.menu_do(("main", "v"))
                draw(dash)
                self.assertTrue(dash.sidebar)
                self.assertEqual(sorted(dash.proc_stands()), sorted([a, b]))
                self.assert_tiled(dash, [a, b])
                self.assertEqual(dash.front_window(), "tree" if how == "key" else b)

    def test_v_in_a_maximized_process_window_with_no_room_for_the_tree_says_so_and_changes_nothing(self):
        dash = proc_dash()
        draw(dash, 46, 30)
        dash.key("enter"); draw(dash, 46, 30)
        wid = dash.proc_wid("b2")
        dash.key("v"); draw(dash, 46, 30)
        self.assertEqual((dash.sidebar, dash.desk().win_of(wid).max, dash.front_window()), (False, True, wid))
        self.assertIn("no room", dash.flash_text() or "")

    def test_tree_closed_minimized_or_given_way_a_drill_in_is_maximized_as_before(self):
        for case in ("closed", "minimized", "narrow"):
            with self.subTest(tree=case):
                dash = beside(keys="boxes", size=(46, 30) if case == "narrow" else (160, 45))
                if case == "closed":
                    dash.key("v"); draw(dash)
                elif case == "minimized":
                    dash.side_focus = True
                    dash.key("W"); dash.key("u"); dash.key("esc"); draw(dash)
                    dash.key("W"); dash.key("m"); dash.key("esc"); draw(dash)
                    dash.sel = "b2"
                dash.drill("b2")
                size = (46, 30) if case == "narrow" else (160, 45)
                draw(dash, *size)
                wid = dash.proc_wid("b2")
                self.assertIsNone(standing(dash))
                self.assertTrue(dash.desk().win_of(wid).max)

    def test_narrowed_while_drilled_it_fills_the_window_and_widened_the_tree_is_back_beside_it(self):
        dash = self.drilled()
        wid = dash.proc_wid("b2")
        draw(dash, 46, 30)
        desk = dash.desk()
        self.assertNotIn("tree", desk.member_rects)
        self.assertEqual(desk.member_rects[wid][2], 46)
        draw(dash)
        self.assert_beside(dash, wid)

    def test_the_tree_floating_the_process_fills_the_sessions_window_and_the_tree_stays_in_front(self):
        dash = beside()
        dash.key("W"); dash.key("u"); dash.key("esc"); draw(dash)
        desk = dash.desk()
        dash.key("enter"); draw(dash)
        wid = dash.proc_wid("b2")
        self.assertEqual(standing(dash), wid)
        self.assertEqual(desk.member_rects[wid], (0, 0, 160, 40))
        self.assertIs(desk.view[-1], desk.win_of("tree"), "the floating tree in front")
        self.assertIn("tree", dash._rects)

    def assert_tiled(self, dash, wids):
        """These process windows, and no other, each drawn in its own part of the boxes' place, the tree beside them."""
        desk = dash.desk()
        self.assertEqual(sorted(w for w in dash.proc_stands() if w in desk.member_rects), sorted(wids))
        self.assertIn("tree", desk.member_rects)
        self.assertNotIn(dash.DOC, desk.member_rects)
        for w in wids:
            x, y, ww, hh = desk.member_rects[w]
            self.assertGreaterEqual((ww, hh), dash.BOX_MIN)
            self.assertIn(f"{w}/list", dash._rects)
            for v in wids:
                a, b, aw, ah = desk.member_rects[v]
                self.assertTrue(v == w or a >= x + ww - 1 or x >= a + aw - 1 or b >= y + hh - 1 or y >= b + ah - 1)

    def test_every_drill_adds_one_side_by_side_and_none_closes(self):
        dash = self.drilled()
        for nid in ("a1", "b1"):
            dash.drill(nid); draw(dash)
        wids = [dash.proc_wid(n) for n in ("b2", "a1", "b1")]
        self.assertEqual(dash.proc_stands(), wids, "in the order they were opened")
        self.assert_tiled(dash, wids)
        self.assertEqual(len({dash.desk().member_rects[w][1] for w in wids}), 1, "side by side")
        self.assertEqual(dash.front_window(), wids[-1])
        self.assertEqual(dash.desk().member_rects["tree"], self.tw)

    def test_a_double_click_opens_each_and_a_click_on_an_open_row_gives_it_the_keys(self):
        for theme in ("phosphor", "mono", "terminal"):
            with self.subTest(theme=theme):
                dash = beside(theme)
                dash.a.mouse, dash.a.mouse_tty = True, True
                for name in ("gate web", "Quiet agent"):
                    lines = draw(dash)
                    x, y = row_at(dash, lines, name)
                    dash._click = None
                    press(dash, lines, x + 4, y); lines = draw(dash)
                    press(dash, lines, x + 4, y); lines = draw(dash)
                    self.assertEqual(dash.front_window(), dash.proc_wid(dash.sel))
                self.assertEqual(len(dash.proc_stands()), 2)
                x, y = row_at(dash, lines, "gate web")
                dash._click = None
                press(dash, lines, x + 4, y); draw(dash)
                self.assertEqual((dash.front_window(), len(dash.proc_stands())), (dash.proc_wid("b1"), 2))

    def test_closing_one_leaves_the_others_and_the_last_one_brings_the_boxes_back(self):
        dash = self.drilled()
        dash.drill("a1"); draw(dash)
        a, b = dash.proc_wid("b2"), dash.proc_wid("a1")
        room = dash.desk().stand_room(dash.DOC)
        dash.key("q"); draw(dash)
        self.assertEqual((dash.proc_windows(), dash.front_window()), ([a], a))
        self.assertEqual(dash.desk().member_rects[a], room, "it has the whole room")
        dash.key("q"); draw(dash)
        self.assertEqual((dash.proc_windows(), standing(dash)), ([], None))
        self.assertTrue([p for p in dash._boxes if p in dash._rects], "the boxes are back")
        self.assertEqual(dash.desk().member_rects["tree"], self.tw)

    def test_with_no_room_the_newest_is_a_tab_and_a_hidden_one_is_reached_by_its_name(self):
        size = (78, 9)
        dash = beside(size=size)
        dash.a.mouse, dash.a.mouse_tty = True, True
        for nid in ("b2", "a1", "b1", "main"):
            dash.drill(nid); draw(dash, *size)
        desk, got = dash.desk(), dash.proc_stands()
        self.assertEqual(len(got), 4, "none closed")
        hidden = [w for w in got if desk.behind(w)]
        self.assertTrue(hidden)
        self.assertEqual(dash.front_window(), dash.proc_wid("main"))
        self.assertIn(dash.proc_wid("main"), desk.member_rects, "the newest is shown")
        dash.key("esc"); dash.sel = dash._procs[hidden[0]]["nid"]
        self.assertEqual(dash.proc_follow(), hidden[0]); draw(dash, *size)
        self.assertIn(hidden[0], desk.member_rects, "brought forward, the keys in the tree")
        self.assertEqual(dash.front_window(), "tree")
        lines = draw(dash, *size)
        back = desk.tabbed(hidden[0])
        self.assertTrue(back)
        at = find(lines, lambda m: m.get("hit") == ("win", back[0]) and m.get("label"))
        if at is not None:
            press(dash, lines, *at)
            draw(dash, *size)
            self.assertEqual(dash.front_window(), back[0])

    def test_a_tiles_title_says_what_is_behind_it_in_every_look(self):
        for theme, icons in (("phosphor", "symbols"), ("mono", "ascii"), ("terminal", "symbols")):
            with self.subTest(theme):
                size = (78, 9)
                dash = beside(theme, size)
                dash.a.icons, dash.a.mouse, dash.a.mouse_tty = icons, True, True
                for nid in ("b2", "a1", "b1", "main"):
                    dash.drill(nid); draw(dash, *size)
                desk, seen = dash.desk(), set()
                for _ in range(4):                       # (clicks on the count go round all of them)
                    lines = draw(dash, *size)
                    front = next(w for w in dash.proc_stands() if desk.tabbed(w))
                    seen |= {front}
                    waits = desk.tabbed(front)
                    at = find(lines, lambda m: m.get("hit") == ("win", waits[0]))
                    self.assertIsNotNone(at, "nothing on the title for those behind it")
                    self.assertIn(f"+{len(waits)}", plain(lines, at[1]))
                    press(dash, lines, *at)
                    dash._list_click = None
                self.assertGreaterEqual(len(seen), 2)

    def test_a_process_window_open_elsewhere_comes_forward_where_it_is(self):
        dash = beside()
        wid = dash.open_proc("b2"); draw(dash)
        dash.desk().command("x", wid); dash.after_desk(); draw(dash)   # (❐: a normal floating window)
        w = dash.desk().win_of(wid)
        rect = list(w.rect)
        self.assertEqual(w.state, "float")
        dash.side_focus = True; draw(dash)
        dash.key("enter"); draw(dash)
        w = dash.desk().win_of(wid)
        self.assertEqual((standing(dash), w.state, list(w.rect), dash.front_window()), (None, "float", rect, wid))

    def test_with_the_sessions_window_maximized_the_arrows_still_bring_one_forward(self):
        dash = beside()
        for _ in range(2):                               # (restored, then maximized: it looks as at the start)
            dash.desk().command("x", dash.DOC); draw(dash)
        self.assertTrue(dash.desk().win_of(dash.DOC).max)
        for nid in ("b2", "a1"):
            dash.drill(nid); draw(dash)
        dash.key("esc"); dash.sel = "b2"
        self.assertEqual(dash.proc_follow(), dash.proc_wid("b2"))
        dash.key("esc")
        self.assertEqual(dash.front_window(), dash.proc_wid("b2"), "Esc: to the one selected")

    def test_an_open_one_behind_the_maximized_tree_comes_on_screen_with_the_keys(self):
        dash = beside()
        dash.drill("b2"); draw(dash)
        dash.key("esc")
        for k in ("W", "x", "esc"):
            dash.key(k); draw(dash)
        self.assertNotIn(dash.proc_wid("b2"), dash.desk().member_rects, "the tree fills the window")
        dash.proc_beside("b2"); draw(dash)               # (Enter, or a double-click on its row)
        self.assertEqual(dash.front_window(), dash.proc_wid("b2"))
        self.assertIn(dash.proc_wid("b2"), dash.desk().member_rects, "the window with the keys is on the screen")
        self.assertIn("tree", dash.desk().member_rects)

    def test_v_in_one_maximized_among_the_others_puts_it_back(self):
        dash = beside()
        for nid in ("b2", "a1"):
            dash.drill(nid); draw(dash)
        for k in ("W", "x", "esc"):
            dash.key(k); draw(dash)
        self.assertNotIn("tree", dash.desk().member_rects)
        dash.key("v"); draw(dash)
        self.assertEqual(dash.front_window(), "tree")
        self.assertLessEqual({"tree", dash.proc_wid("b2"), dash.proc_wid("a1")}, set(dash.desk().member_rects))

    def test_v_in_a_maximized_stack_or_group_leaves_no_hidden_tree_with_the_keys(self):
        for how in ("stack", "help docked in it"):
            with self.subTest(how):
                dash = beside()
                dash.sidebar = dash.side_focus = False; draw(dash)
                a = dash.open_proc("b2"); draw(dash)
                desk = dash.desk()
                if how == "stack":
                    b = dash.open_proc("a1"); draw(dash)
                    for w in (a, b):
                        desk.command("x", w); draw(dash)
                    dash.front(b); desk.raise_(b)
                    desk.command("s", b); draw(dash)
                    self.assertGreater(len(desk.win_of(b).panes), 1)
                    front = b
                else:
                    for k in ("?", "W", "d", "esc"):
                        dash.key(k); draw(dash)
                    self.assertEqual(desk.host_of("help"), a)
                    front = a
                dash.front(front); desk.raise_(front)
                if not desk.win_of(front).max:
                    desk.command("x", front)
                draw(dash)
                self.assertTrue(desk.win_of(front).max)
                self.assertEqual(dash.front_window(), front)
                dash.key("v"); draw(dash)
                self.assertEqual(dash.front_window(), "tree")
                self.assertIn("tree", desk.member_rects)
                self.assertIn(front, dash.proc_stands())
                self.assertIn(front, desk.member_rects)

    def crosses(self, dash, *size):
        """{what it closes: its cell} of each X on a process window's lines."""
        lines, got = draw(dash, *size), {}
        for y, l in enumerate(lines):
            for x in range(sum(s.cell_length for s in l)):
                hit = (d.hit_at(lines, x, y) or {}).get("hit") or ("",)
                if hit[0] == "pclose" and hit[1] != dash.TREE:   # (the tree beside them has its own too)
                    got[hit[1]] = (x, y)
        return got, lines

    def test_every_process_window_and_its_details_has_an_x_that_closes_only_it(self):
        """Side by side, each has its own on its line, the keys being in another; its details' closes only them."""
        for theme, icons, size in (("phosphor", "symbols", (160, 45)), ("mono", "ascii", (160, 45)), ("terminal", "symbols", (78, 24))):
            for what in ("", "/detail"):
                for i, nid in enumerate(("b2", "a1")):
                    with self.subTest(theme=theme, size=size, closes=nid + what):
                        dash = beside(theme, size)
                        dash.a.icons, dash.a.mouse, dash.a.mouse_tty = icons, True, True
                        for n in ("b2", "a1"):
                            dash.drill(n); draw(dash, *size)
                        a, b = dash.proc_wid(nid), dash.proc_wid(("a1", "b2")[i])
                        dash.front(b)                    # (the keys in the other one)
                        got, lines = self.crosses(dash, *size)
                        self.assertEqual(set(got), {a, b, f"{a}/detail", f"{b}/detail"})
                        x, y = got[a + what]
                        press(dash, lines, x, y); draw(dash, *size)
                        self.assertIn(b, dash._procs, "the one with the keys is still there")
                        self.assertEqual(dash._procs[b]["grid"].closed, set())
                        if what:
                            self.assertEqual(dash._procs[a]["grid"].closed, {f"{a}/detail"}, "only the details")
                        else:
                            self.assertNotIn(a, dash._procs)

    def test_a_name_keeps_its_room_on_a_line_with_xs(self):
        dash = beside()
        dash.a.mouse = dash.a.mouse_tty = True
        for nid in ("b2", "a1"):
            dash.drill(nid); draw(dash)
        y0 = dash._ws[0]
        for nid in ("b2", "a1"):
            self.assertIn(dash._ns[nid].title[:8], plain(draw(dash), y0))

    ARRANGED = {   # the details of a1's window: how they were put where they are
        "in their window": (), "out, floating": ("enter",), "out, docked by W d": ("enter", "W", "d", "esc"),
        "out, under their process": ("enter", "bottom"), "out, right of their process": ("enter", "right"),
        "out, at the frame's edge": ("enter", "ctrl_right", "esc"), "in it, maximized there": ("next", "ctrl_up"),
        "in their window, alone on screen": ("z",)}

    def arranged(self, how, theme="phosphor", icons="symbols", size=(160, 45)):
        dash = beside(theme, size)
        dash.a.icons, dash.a.mouse, dash.a.mouse_tty = icons, True, True
        for nid in ("b2", "a1"):
            dash.drill(nid); draw(dash, *size)
        wid = dash.proc_wid("a1")
        for k in self.ARRANGED[how]:
            if k in ("bottom", "right") :
                self.assertTrue(dash.desk().dock(f"{wid}/detail", dash.DOC, wid, k))
            else:
                dash.key(k)
            draw(dash, *size)
        return dash, wid, f"{wid}/detail"

    def its_buttons(self, dash, det, *size):
        """{"min" | "close": cell} of the - and X that are the details' own."""
        lines, got = draw(dash, *size), {}
        for y, l in enumerate(lines):
            for x in range(sum(s.cell_length for s in l)):
                ev = d.Mouse("press", x, y, 0)
                ev.hit = d.hit_at(lines, x, y)
                b = dash.button_at(ev)
                if b in (("pmin", det), ("pane", "min", det)):
                    got.setdefault("min", (x, y))
                elif b in (("pclose", det), ("pane", "close", det)):
                    got["close"] = (x, y)
        return got, lines

    def shown_rect(self, dash, det):
        w = dash.desk().win_of(det)
        if dash.part_window(det) == det and (w is None or w.min):
            return None
        return dash.desk().member_rects.get(det) or (tuple(w.rect) if w is not None else dash._rects.get(det))

    def test_details_have_a_minus_and_an_x_wherever_they_are_and_only_they_go(self):
        for theme, icons, size in (("phosphor", "symbols", (160, 45)), ("mono", "ascii", (160, 45)), ("terminal", "symbols", (100, 30))):
            for how in self.ARRANGED:
                for act in ("min", "W m", "close"):
                    with self.subTest(how, theme=theme, act=act):
                        dash, wid, det = self.arranged(how, theme, icons, size)
                        got, lines = self.its_buttons(dash, det, *size)
                        if size[0] == 100 and how == "out, right of their process":
                            self.assertEqual(got, {}, "18 cells beside the group's own buttons: the name's")
                            act = {"min": "W m", "close": "W w"}.get(act, act)   # (the keys do it there)
                        else:
                            self.assertEqual(set(got), {"min", "close"})
                        others = {w: dash.desk().win_of(w).min for w in ("tree", dash.proc_wid("b2"), wid)}
                        was = self.shown_rect(dash, det)
                        if act in ("W m", "W w"):
                            dash.front(det if dash.part_window(det) == det else wid)
                            if dash.part_window(det) != det:
                                dash._procs[wid]["z"]["focus"] = "detail"
                            for k in (*act.split(), "esc"):
                                dash.key(k); draw(dash, *size)
                        else:
                            press(dash, lines, *got[act]); draw(dash, *size)
                        self.assertEqual({w: dash.desk().win_of(w).min for w in others}, others, "nothing else went")
                        self.assertIn(wid, dash._procs)
                        self.assertNotEqual(self.shown_rect(dash, det), was)
                        if act not in ("min", "W m"):
                            continue
                        got, lines = self.its_buttons(dash, det, *size)
                        if got:                          # (on its name's line: a click on its + shows it again)
                            press(dash, lines, *got["min"])
                        else:                            # (a strip, or in the window list: a click on its name)
                            dash._list_click = None
                            dash.list_click(det)
                        draw(dash, *size)
                        if how != "in it, maximized there":   # (its - restores it there, as a pane's Ctrl+↓)
                            self.assertEqual(self.shown_rect(dash, det), was, "back where it was")

    def test_a_docked_window_collapsed_to_a_strip_shows_its_name_and_a_click_opens_it(self):
        for theme, icons, mark in (("phosphor", "symbols", "▸"), ("mono", "ascii", "+")):
            for what in ("details", "process", "tree"):
                with self.subTest(what, theme=theme):
                    dash, _wid, det = self.arranged("out, docked by W d", theme, icons)
                    p = {"details": det, "process": dash.proc_wid("b2"), "tree": "tree"}[what]
                    was = dash.desk().member_rects[p]
                    dash.entry_op("min", p)
                    lines = draw(dash)
                    x, y, w, _h = dash.desk().member_rects[p]
                    self.assertEqual(w, 3)
                    y += dash._ws[0]
                    self.assertEqual(plain(lines, y + 1)[x + 1], mark)
                    down = "".join(plain(lines, y + i)[x + 1] for i in range(2, 16))
                    self.assertIn(dash.pane_name(p).replace(" ", "")[:6], down.replace(" ", ""))
                    press(dash, lines, x + 1, y + 4); draw(dash)
                    self.assertEqual(dash.desk().member_rects[p], was)

    def test_alone_only_the_details_have_one_the_window_has_its_own(self):
        for tree in (True, False):
            with self.subTest(tree=tree):
                dash = beside()
                dash.a.mouse = dash.a.mouse_tty = True
                dash.sidebar = tree; draw(dash)
                dash.drill("b2"); draw(dash)
                wid = dash.proc_wid("b2")
                got, lines = self.crosses(dash)
                self.assertEqual(set(got), {f"{wid}/detail"})
                press(dash, lines, *got[f"{wid}/detail"]); draw(dash)
                self.assertIn(wid, dash._procs)
                self.assertEqual(self.crosses(dash)[0], {})
                dash.show_pane(f"{wid}/detail"); draw(dash)
                self.assertEqual(set(self.crosses(dash)[0]), {f"{wid}/detail"}, "back from the window list")

    def test_w_w_closes_the_details_with_the_keys_however_they_got_them_q_the_process(self):
        for tree in (True, False):
            for key in ("W w", "q"):
                with self.subTest(tree=tree, key=key):
                    dash = beside()
                    dash.sidebar = tree; draw(dash)
                    dash.drill("b2"); draw(dash)
                    wid = dash.proc_wid("b2")
                    dash.key("next"); draw(dash)
                    self.assertEqual(dash.proc_focus(wid), f"{wid}/detail")
                    for k in key.split():
                        dash.key(k); draw(dash)
                    self.assertEqual(wid in dash._procs, key == "W w")
                    if key == "W w":
                        self.assertEqual(dash._procs[wid]["grid"].closed, {f"{wid}/detail"})
                        self.assertEqual((dash.front_window(), dash.proc_focus(wid)), (wid, f"{wid}/list"))
                        dash.key("w"); draw(dash)        # (still window mode: the listing has the keys now)
                        self.assertNotIn(wid, dash._procs)

    def test_a_key_docked_help_does_not_use_with_every_other_window_minimized_does_nothing(self):
        for k in ("next", "v", "x"):
            with self.subTest(k):
                dash = beside()
                dash.key("?"); draw(dash)
                dash.drill("b2"); draw(dash)
                for c in ("W", "t", "esc"):
                    dash.key(c); draw(dash)
                dash.focus_pane(dash.proc_wid("b2"))
                for c in ("W", "m", "esc"):
                    dash.key(c); draw(dash)
                dash.focus_pane("help"); draw(dash)
                self.assertEqual(dash.front_window(), "help")
                dash.key(k); draw(dash)
                self.assertTrue(dash.docked_dialog("help"))

    def test_the_hidden_boxes_never_have_the_keys(self):
        dash = beside()
        dash.sel = "b1"
        self.assertTrue(dash.tear_off("b1", ("float",), [90, 5, 60, 20], dash.pane_undo()))
        draw(dash)
        dash.drill("a1"); draw(dash)
        part = next(iter(dash._parts))
        dash.sel = "b1"; dash.front(part); draw(dash)
        self.assertEqual(dash.front_window(), part)
        dash.sel = "b2"                                  # (the wheel over the tree)
        self.assertEqual(dash.front_window(), dash.proc_wid("a1"), "not the boxes: they are hidden")

    def test_tab_goes_round_the_tree_the_listing_and_the_details(self):
        dash = self.drilled()
        wid = dash.proc_wid("b2")
        seen = [dash.focus_stop()]
        for _ in range(3):
            dash.key("next"); draw(dash)
            seen.append(dash.focus_stop())
        self.assertEqual(seen, [f"{wid}/list", f"{wid}/detail", "tree", f"{wid}/list"])
        dash.key("prev"); draw(dash)
        self.assertEqual(dash.front_window(), "tree")

    def test_esc_in_the_tree_gives_the_keys_to_the_process_beside_it(self):
        dash = self.drilled()
        wid = dash.proc_wid("b2")
        dash.side_focus = True; draw(dash)
        dash.key("esc"); draw(dash)
        self.assertEqual((dash.front_window(), standing(dash)), (wid, wid))

    def test_standing_in_is_no_undo_step(self):
        dash = beside()
        n = len(dash.desk().undo)
        dash.key("enter"); draw(dash)
        self.assertIsNotNone(standing(dash))
        dash.key("q"); draw(dash)
        self.assertEqual(len(dash.desk().undo), n)

    def test_a_session_switch_parks_it_and_switching_back_shows_it_beside_the_tree_again(self):
        dash = self.drilled()
        wid = dash.proc_wid("b2")
        tasks = dash.tasks
        dash._procs[wid]["tasks"] = object()   # (as if another session were shown: its windows parked)
        dash.__dict__["_procs"] = dict(dash._procs)
        names = [n for n in dash.desk().all if n != wid]
        dash.desk().arrange(names, 160, 40, lambda ids, r: {i: r for i in ids})
        self.assertIn(dash.DOC, dash.desk().member_rects, "parked: not named, the boxes show")
        dash._procs[wid]["tasks"] = tasks
        draw(dash)
        self.assert_beside(dash, wid)


class Answers(unittest.TestCase):
    """What the tree's selection, a double-clicked line and the title line's ✕ do while process windows are beside it."""

    def drilled(self, theme="phosphor"):
        dash = beside(theme)
        dash.a.mouse, dash.a.mouse_tty = True, True
        dash.key("enter")
        draw(dash)
        return dash

    def test_a_click_on_another_row_opens_nothing_and_a_double_click_opens_that_process_next_to_it(self):
        dash = self.drilled()
        lines = draw(dash)
        x, y = row_at(dash, lines, "gate web")
        press(dash, lines, x + 4, y)
        lines = draw(dash)
        self.assertEqual((dash.sel, dash.front_window(), dash.proc_stands()), ("b1", "tree", [dash.proc_wid("b2")]))
        press(dash, lines, x + 4, y)
        draw(dash)
        self.assertEqual(dash.proc_stands(), [dash.proc_wid("b2"), dash.proc_wid("b1")])
        self.assertEqual(dash.front_window(), dash.proc_wid("b1"))

    def test_a_click_on_the_row_of_a_minimized_process_shows_it_with_the_keys(self):
        dash = self.drilled()
        wid = dash.proc_wid("b2")
        dash.desk().undock(wid, [60, 5, 50, 12]); dash.desk().command("m", wid); dash.after_desk()
        dash.focus_pane("tree"); lines = draw(dash)
        self.assertTrue(dash.desk().win_of(wid).min)
        x, y = row_at(dash, lines, "test:all")
        press(dash, lines, x + 4, y); draw(dash)
        self.assertEqual((dash.desk().win_of(wid).min, dash.front_window()), (False, wid))

    def test_a_double_click_in_a_floating_tree_without_the_keys_opens_the_process(self):
        dash = beside()
        dash.a.mouse, dash.a.mouse_tty = True, True
        dash.key("W"); dash.key("u"); dash.key("esc"); draw(dash)
        dash.focus_pane(dash.DOC); dash.desk().raise_("tree"); lines = draw(dash)
        self.assertNotEqual(dash.front_window(), "tree")
        x, y = row_at(dash, lines, "gate web")
        press(dash, lines, x + 4, y); lines = draw(dash)
        self.assertEqual((dash.front_window(), dash.proc_windows()), ("tree", []), "one press: only the keys")
        press(dash, lines, x + 4, y); draw(dash)
        self.assertEqual(dash.front_window(), dash.proc_wid("b1"))

    def test_up_and_down_in_the_tree_open_nothing_and_esc_goes_to_the_open_one_selected(self):
        dash = self.drilled()
        dash.drill("b1"); draw(dash)
        dash.side_focus = True
        draw(dash)
        n = dash.proc_windows()
        while dash.sel != "main" and dash.sel != dash.tree_order[0]:
            dash.key("up"); draw(dash)
            self.assertEqual((dash.proc_windows(), dash.front_window()), (n, "tree"))
        while dash.sel != "b2":
            dash.key("down"); draw(dash)
            self.assertEqual((dash.proc_windows(), dash.front_window()), (n, "tree"))
        dash.key("esc"); draw(dash)
        self.assertEqual(dash.front_window(), dash.proc_wid("b2"))

    def test_the_wheel_over_the_tree_opens_nothing(self):
        dash = self.drilled()
        lines = draw(dash)
        x, y = row_at(dash, lines, "gate web")
        press(dash, lines, x + 4, y, kind="wheel_up")
        draw(dash)
        self.assertNotEqual(dash.sel, "b2")
        self.assertEqual((dash.proc_windows(), standing(dash)), ([dash.proc_wid("b2")], dash.proc_wid("b2")))

    def test_a_double_click_on_an_open_row_of_a_floating_tree_gives_that_process_the_keys(self):
        dash = beside()
        dash.a.mouse, dash.a.mouse_tty = True, True
        dash.key("W"); dash.key("u"); dash.key("esc"); draw(dash)
        dash.drill("b1"); draw(dash)
        dash.focus_pane("tree"); lines = draw(dash)
        x, y = row_at(dash, lines, "gate web")
        press(dash, lines, x + 4, y); lines = draw(dash)
        press(dash, lines, x + 4, y); draw(dash)
        self.assertEqual(dash.front_window(), dash.proc_wid("b1"))

    def test_a_click_on_the_finished_agents_row_opens_no_window(self):
        dash = beside()
        dash.a.mouse, dash.a.mouse_tty = True, True
        lines = draw(dash)
        x, y = row_at(dash, lines, "gate web")
        ev = d.Mouse("press", x + 4, y)
        ev.hit = {"hit": ("trow", "finished")}
        dash.click(ev); draw(dash)
        self.assertEqual((dash.sel, dash.proc_windows()), ("finished", []))

    def test_q2_a_box_line_double_click_puts_the_keys_on_the_listing_and_the_details_show_that_line(self):
        dash = beside(keys="boxes")
        dash.a.mouse, dash.a.mouse_tty = True, True
        lines = draw(dash)
        x, y = text_at(lines, "b2 line 77")
        press(dash, lines, x + 1, y)
        press(dash, lines, x + 1, y)   # (a double-click)
        lines = draw(dash)
        wid = dash.proc_wid("b2")
        self.assertEqual((standing(dash), dash.front_window(), dash.proc_focus(wid)), (wid, wid, f"{wid}/list"))
        dx, dy, dw, dh = dash._rects[f"{wid}/detail"]
        shown = "\n".join(plain(lines, dash._ws[0] + r)[dx:dx + dw] for r in range(dy, dy + dh))
        self.assertIn("b2 line 77 in full", shown)

    def test_q4_an_x_on_the_title_line_closes_the_process_never_the_session(self):
        for theme in ("phosphor", "mono", "terminal"):
            with self.subTest(theme=theme):
                dash = self.drilled(theme)
                lines = draw(dash)
                y = dash._ws[0]
                row = plain(lines, y)
                self.assertIn(dash.ic("close"), row, "an X while a process stands in")
                first, _end = d.windows.buttons(0, 160)["close"]
                self.assertTrue(press(dash, lines, first, y))
                lines = draw(dash)
                self.assertIsNone(standing(dash))
                self.assertEqual(dash.proc_windows(), [])
                self.assertIn(dash.DOC, dash.desk().member_rects, "the session's window stays, the boxes back")
                # (hosting the tree it keeps its X, the group's: the member with the keys closes, D6)
                self.assertIn(dash.ic("close"), plain(lines, dash._ws[0]), "the group's X")
                self.assertEqual(dash.front_window(), dash.TREE, "the keys back on the tree")
                self.assertTrue(press(dash, lines, first, y))
                lines = draw(dash)
                self.assertFalse(dash.sidebar, "the X again: the tree, the member with the keys")
                self.assertIsNotNone(dash.desk().win_of(dash.DOC), "the session's window stays")
                self.assertNotIn(dash.ic("close"), plain(lines, dash._ws[0]), "alone: no X (D1)")


from test_saved_layouts import Base as SavedBase, SHAPES, NOW   # noqa: E402


class SavedBeside(SavedBase):
    """The processes beside the tree are saved apart ("beside", test_beside_back): the rest of what is written while one
    stands in for the boxes is what is written without it (the docked dialogs' group, the tree's width, the session
    window's own place)."""

    def test_the_layout_written_while_it_stands_in_is_the_one_without_it(self):
        dash = self.start(SHAPES["S6"])
        dash.side_focus, dash.sel = False, "b2"
        dash.key("enter"); draw(dash)
        self.assertIsNotNone(standing(dash))
        dash.remember(); draw(dash)
        got = self.raw()["windows"]
        self.assertEqual([r["stands"] for r in got.pop("beside").values()], [[dash.proc_wid("b2")]])
        self.assertEqual(got, NOW)

    def test_the_session_windows_own_place_is_kept_while_it_stands_in(self):
        dash = self.start({"tree_sidebar": True})
        dash.desk().command("x", dash.DOC); draw(dash)   # (❐: the session's window a window of its own)
        dash.remember(); draw(dash)
        was = self.raw()["windows"].get("group")
        self.assertIn("session", was)
        dash.side_focus, dash.sel = True, "b2"
        draw(dash)
        dash.key("enter"); draw(dash)
        self.assertIsNotNone(standing(dash))
        dash.remember(); draw(dash)
        self.assertEqual(self.raw()["windows"].get("group"), was)


class KeysRow(unittest.TestCase):
    """T2.3 (design tree-drill 4.5): the keys row while a process is shown beside the tree."""

    def drilled(self, size=(160, 45)):
        dash = beside(size=size)
        dash.key("enter")
        draw(dash, *size)
        self.assertIsNotNone(standing(dash))
        return dash

    def test_the_screens_named_while_drilled(self):
        dash = self.drilled()
        self.assertEqual(dash.screen_name(), "process:tree")
        dash.key("next"); draw(dash)
        self.assertEqual(dash.screen_name(), "process:tree:detail")
        dash.key("next"); lines = draw(dash)
        self.assertEqual(dash.screen_name(), "tree:process")
        self.assertIn("Esc process", plain(lines, len(lines) - 2))   # (the frame's keys row: Esc gives the keys back)
        dash.key("esc"); draw(dash)                     # Esc in the tree: the keys back to the process (its details)
        self.assertEqual(dash.screen_name(), "process:tree:detail")
        dash.key("esc"); draw(dash)                     # Esc in the details: its listing
        self.assertEqual(dash.screen_name(), "process:tree")
        dash.key("v"); draw(dash)                       # v, the tree's key: nothing from the process (C12, G5)
        self.assertEqual(dash.screen_name(), "process:tree")
        dash.menu_do(("main", "v")); draw(dash)         # View > Process tree: the tree closed, the process still in
        self.assertEqual(dash.screen_name(), "process")   # the boxes' place
        dash.key("esc"); draw(dash)                     # with no tree to go to, Esc closes it
        self.assertEqual(dash.screen_name(), "grid")

    def test_the_rows_say_where_esc_and_tab_go_and_leave_v_to_the_tree(self):
        for screen, want, never in (("process:tree", ("Esc tree", "Tab next", "W windows", "q close"),
                                     ("Esc back", "Tab details", "v hide tree")),
                                    ("process:tree:detail", ("Esc back", "Tab next", "W windows"),
                                     ("Tab listing", "v hide tree")),
                                    ("tree:process", ("Esc process", "W windows", "w/! waiting", "q quit"), ("Esc boxes",))):
            with self.subTest(screen=screen):
                row = " · ".join(f"{k} {what}" for _i, k, what in d.KEY_SCREENS[screen])
                for w in want:
                    self.assertIn(w, row)
                for w in never:
                    self.assertNotIn(w, row)

    def test_the_frames_keys_row_while_drilled_in_every_look(self):
        for theme in ("phosphor", "mono", "terminal"):
            for size in ((160, 45), (78, 24)):
                with self.subTest(theme=theme, size=size):
                    dash = beside(theme, size)
                    dash.key("enter")
                    lines = draw(dash, *size)
                    row = plain(lines, len(lines) - 2)
                    self.assertIn("Esc tree", row)
                    self.assertIn("Tab next", row)

    def test_window_mode_lists_its_keys_on_the_new_rows(self):
        for screen in ("process:tree", "process:tree:detail", "tree:process"):
            with self.subTest(screen=screen):
                self.assertIn(("", "W", "windows"), d.KEY_SCREENS[screen])


class Words(unittest.TestCase):
    """Every copy of the help (AGENTS.md: HELP, SETTINGS, the --help text, SKILL.md, README.md) says what T1-T2 built:
    the tree is a window (docked as a sidebar by default; it comes out and docks back; docked, it minimizes with its
    group), a drill-in opens the process beside the tree next to the ones there, a double-click on a tree row does too, Esc gives
    the keys to the tree, closing the last one brings the boxes back, the title line's ✕ closes the process."""

    def copies(self):
        import ast
        root = Path(__file__).resolve().parents[2]
        main = ast.get_docstring(ast.parse((root / "scripts/spyrig/main.py").read_text()))
        return {"HELP": " ".join(f"{k} {what}" for _, rows in d.HELP for k, what in rows), "main.py": main,
                "SKILL.md": (root / "skills/dashboard/SKILL.md").read_text(), "README.md": (root / "README.md").read_text()}

    def test_every_copy_says_the_tree_is_a_window_and_a_drill_in_shows_beside_it(self):
        for name, text in self.copies().items():
            flat = " ".join(text.split())
            with self.subTest(copy=name):
                self.assertRegex(flat, r"(?i)process tree(, a| is a|: a)? window|tree[^.]{0,40}a window of its own")
                self.assertRegex(flat, r"(?i)(label|W u|`W` `u`)[^.]{0,60}window (of|with) its own|window of its own by its label")
                self.assertRegex(flat, r"beside the (process )?tree")
                self.assertRegex(flat, r"(?i)closing the last one brings the boxes back")
                self.assertRegex(flat, r"(?i)none of which closes")
                self.assertRegex(flat, r"(?i)Esc (on the listing )?gives the keys to the tree")
                self.assertRegex(flat, r"(?i)a double-click on a tree row opens its process too, a click only goes to an open one")
                self.assertRegex(flat, r"(?i)z maximizes it[^.]{0,60}Esc puts it back beside the tree|`z` maximizes it[^.]{0,60}Esc puts it back beside the tree")
                self.assertRegex(flat, r"(?i)minimiz\w* (them all|with its group|together with its group|\(with the windows docked with it\))")
                self.assertRegex(flat, r"(?i)✕[^.]{0,80}closes (that|the|it)( process)?[^.]{0,20}(never the session)?")
                self.assertNotRegex(flat, r"process tree sidebar")

    def test_the_settings_row_says_the_tree_is_a_window(self):
        row = next(r for r in d.SETTINGS if r[0] == "tree_sidebar")
        self.assertIn("window", row[3])
        self.assertIn("v ", row[3])



if __name__ == "__main__":
    unittest.main()
