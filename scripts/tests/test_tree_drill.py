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
        """A click selects; a double-click opens (converted by design: a second click drilled in)."""
        dash = proc_dash()
        dash.sidebar, dash.a.mouse, dash.a.mouse_tty = True, True, True
        lines = draw(dash)
        x, y = row_at(dash, lines, "gate web")
        calls = recorded(dash)
        press(dash, lines, x + 4, y)
        self.assertEqual(calls, [], "a first click only selects")
        dash._click = None; lines = draw(dash)
        press(dash, lines, x + 4, y)
        self.assertEqual(calls, [], "a second click a while later only selects too")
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
    """T2.1 (design tree-drill §4, candidate (c)): with the tree on screen a drill-in shows the process's window beside
    the tree, standing in for the boxes; with it off screen, maximized as before."""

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

    def test_a_double_click_on_a_tree_row_shows_it_beside_a_second_click_does_not(self):
        """A click selects; a double-click opens (converted by design: a second click showed it too)."""
        for how in ("second", "double"):
            with self.subTest(how=how):
                dash = beside()
                dash.a.mouse, dash.a.mouse_tty = True, True
                lines = draw(dash)
                x, y = row_at(dash, lines, "gate web")
                press(dash, lines, x + 4, y)
                if how == "second":
                    dash._click = None   # (a second click a while later, not a double-click)
                    lines = draw(dash)
                press(dash, lines, x + 4, y)
                draw(dash)
                if how == "double":
                    self.assert_beside(dash, dash.proc_wid("b1"))
                else:
                    self.assertEqual((dash.sel, standing(dash)), ("b1", None))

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

    def test_esc_brings_the_boxes_back_at_the_same_tree_width_and_the_keys_where_they_were(self):
        for keys in ("tree", "boxes"):
            with self.subTest(drilled_from=keys):
                dash = self.drilled(keys=keys)
                wid = dash.proc_wid("b2")
                dash.key("esc"); draw(dash)
                desk = dash.desk()
                self.assertIsNone(standing(dash))
                self.assertNotIn(wid, dash._procs, "born beside the tree: Esc closes it")
                self.assertEqual(desk.member_rects["tree"], self.tw)
                self.assertIn(dash.DOC, desk.member_rects)
                self.assertTrue([b for b in dash._boxes if b in dash._rects], "the boxes drawn again")
                self.assertEqual(dash.front_window(), "tree" if keys == "tree" else "")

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
        self.assertNotIn("beside", dash._procs[wid])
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

    def test_w_r_the_default_layout_the_boxes_back_and_the_process_floating(self):
        dash = self.drilled()
        wid = dash.proc_wid("b2")
        dash.key("W"); dash.key("r"); dash.key("esc"); draw(dash)
        desk = dash.desk()
        self.assertIsNone(standing(dash))
        self.assertEqual((desk.host_of("tree"), desk.member_rects["tree"]), (dash.DOC, self.tw))
        self.assertIn(dash.DOC, desk.member_rects)
        self.assertIsNone(desk.host_of(wid))

    def test_a_box_chosen_in_the_window_list_ends_it_as_esc_does_and_selects_that_box(self):
        dash = self.drilled()
        wid = dash.proc_wid("b2")
        dash.show_pane("a1"); draw(dash)
        self.assertIsNone(standing(dash))
        self.assertNotIn(wid, dash._procs)
        self.assertEqual((dash.sel, dash.front_window()), ("a1", ""))
        self.assertIn("a1", dash._rects)

    def test_view_process_tree_closes_the_tree_and_the_process_stays_esc_then_brings_the_boxes(self):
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

    def test_view_process_tree_over_a_maximized_process_window_opens_the_tree_and_moves_it_beside_the_tree(self):
        # v on one window never changes the tree view of another:
        # the key v does nothing in a process window that does not stand in for the boxes (converted by design: v did
        # this); the menu's View > Process tree still does
        dash = proc_dash()
        dash.key("enter"); draw(dash)
        wid = dash.proc_wid("b2")
        self.assertTrue(dash.desk().win_of(wid).max, "the tree closed: maximized, as before")
        dash.key("v"); draw(dash)
        self.assertFalse(dash.sidebar, "the key v: nothing")
        self.assertTrue(dash.desk().win_of(wid).max)
        dash.menu_do(("main", "v")); draw(dash)
        self.assertTrue(dash.sidebar)
        self.assert_beside(dash, wid)
        self.assertEqual(dash.front_window(), wid)
        dash.key("esc"); draw(dash)
        self.assertNotIn(wid, dash._procs, "born by the zoom: Esc closes it as before")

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

    def test_another_drill_replaces_it_born_there_it_closes(self):
        dash = self.drilled()
        wid = dash.proc_wid("b2")
        dash.drill("a1"); draw(dash)
        self.assert_beside(dash, dash.proc_wid("a1"))
        self.assertNotIn(wid, dash._procs)

    def test_a_process_window_open_elsewhere_moves_in_and_esc_puts_it_back(self):
        dash = beside()
        wid = dash.open_proc("b2"); draw(dash)
        dash.desk().command("x", wid); dash.after_desk(); draw(dash)   # (❐: a normal floating window)
        w = dash.desk().win_of(wid)
        rect = list(w.rect)
        self.assertEqual(w.state, "float")
        dash.side_focus = True; draw(dash)
        dash.key("enter"); draw(dash)
        self.assert_beside(dash, wid)
        dash.key("esc"); draw(dash)
        w = dash.desk().win_of(wid)
        self.assertEqual((standing(dash), w.state, list(w.rect)), (None, "float", rect))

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
        dash.key("esc"); draw(dash)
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
    """T2.2, the owner's answers: Q1 follow, Q2 the listing, Q4 the ✕."""

    def drilled(self, theme="phosphor"):
        dash = beside(theme)
        dash.a.mouse, dash.a.mouse_tty = True, True
        dash.key("enter")
        draw(dash)
        return dash

    def test_q1_a_click_on_another_row_shows_that_process_at_once_the_keys_staying_in_the_tree(self):
        dash = self.drilled()
        lines = draw(dash)
        x, y = row_at(dash, lines, "gate web")
        press(dash, lines, x + 4, y)
        draw(dash)
        self.assertEqual(standing(dash), dash.proc_wid("b1"))
        self.assertNotIn(dash.proc_wid("b2"), dash._procs, "the one born there closed")
        self.assertEqual(dash.front_window(), "tree")

    def test_q1_up_and_down_in_the_tree_show_the_process_selected(self):
        dash = self.drilled()
        dash.side_focus = True
        draw(dash)
        dash.key("up"); draw(dash)
        self.assertNotEqual(dash.sel, "b2")
        self.assertEqual(standing(dash), dash.proc_wid(dash.sel))
        self.assertEqual(dash.front_window(), "tree")
        dash.key("down"); draw(dash)
        self.assertEqual(standing(dash), dash.proc_wid("b2"))

    def test_q1_the_wheel_over_the_tree_follows_too(self):
        dash = self.drilled()
        lines = draw(dash)
        x, y = row_at(dash, lines, "gate web")
        press(dash, lines, x + 4, y, kind="wheel_up")
        draw(dash)
        self.assertNotEqual(dash.sel, "b2")
        self.assertEqual(standing(dash), dash.proc_wid(dash.sel))

    def test_q1_before_any_drill_in_a_first_click_only_selects(self):
        dash = beside()
        dash.a.mouse, dash.a.mouse_tty = True, True
        lines = draw(dash)
        x, y = row_at(dash, lines, "gate web")
        press(dash, lines, x + 4, y)
        draw(dash)
        self.assertEqual((dash.sel, standing(dash), dash.proc_windows()), ("b1", None, []))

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
    """T2.1: a process shown beside the tree is never saved: what is written while it stands in for the boxes is what
    is written without it (the docked dialogs' group, the tree's width, the session window's own place)."""

    def test_the_layout_written_while_it_stands_in_is_the_one_without_it(self):
        dash = self.start(SHAPES["S6"])
        dash.side_focus, dash.sel = False, "b2"
        dash.key("enter"); draw(dash)
        self.assertIsNotNone(standing(dash))
        dash.remember(); draw(dash)
        self.assertEqual(self.raw()["windows"], NOW)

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
        dash.key("esc"); draw(dash)
        self.assertEqual(dash.screen_name(), "grid")

    def test_the_rows_say_where_esc_and_tab_go_and_leave_v_to_the_tree(self):
        for screen, want, never in (("process:tree", ("Esc boxes", "Tab next", "W windows", "q close"),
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
                    self.assertIn("Esc boxes", row)
                    self.assertIn("Tab next", row)

    def test_window_mode_lists_its_keys_on_the_new_rows(self):
        for screen in ("process:tree", "process:tree:detail", "tree:process"):
            with self.subTest(screen=screen):
                self.assertIn(("", "W", "windows"), d.KEY_SCREENS[screen])


class Words(unittest.TestCase):
    """Every copy of the help (AGENTS.md: HELP, SETTINGS, the --help text, SKILL.md, README.md) says what T1-T2 built:
    the tree is a window (docked as a sidebar by default; it comes out and docks back; docked, it minimizes with its
    group), a drill-in shows the process beside the tree, Esc brings the boxes back, the title line's ✕ closes the
    process shown there."""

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
                self.assertRegex(flat, r"(?i)boxes back")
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
