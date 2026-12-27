"""The window commands, the menus and the window list (plan v2 §4.10, §4.11): the window commands act on the windows
whenever one is on screen, the session's alone too (it superseded the count rule of, "Cascade/Tile/Stack/Layouts
whenever 2+ windows exist", under which alone they acted on the session window's panes and it filled the workspace
again); the Window menu's Dock into, Undock, Dock the window left / right and Arrange panes; View > Panes with a submenu
per pane; the window list's click, second click and double-click."""
import sys, unittest, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rich.cells import cell_len
from spyrig import menu as menus
import dashboard as d
from test_frame import dash_in, down, drag
from test_mouse import draw, find, plain, press, release
from test_tree_drill import beside
from test_window_keys import WID, docked_help, torn


def item(items, label):
    """The item of a menu (a list, or a callable giving one) whose label, without its & marks, starts with `label`."""
    got = [i for i in menus.value(items) if not i.sep and menus.value(i.label).replace("&", "").strip().startswith(label)]
    assert got, f"no item {label!r} in {[menus.value(i.label) for i in menus.value(items) if not i.sep]}"
    return got[0]


def window_menu(dash):
    return next(m for m in dash.menus() if m.title == "&Window").items


def view_panes(dash):
    view = next(m for m in dash.menus() if m.title == "&View").items
    return item(view, "Panes").submenu


def enabled(i) -> bool:
    return bool(menus.value(i.enabled))


def win(dash, k):
    dash.key("W"); dash.key(k); dash.key("esc")
    draw(dash)


def states(dash) -> dict:
    return {w.on: w.state for w in dash.desk().view}


def list_entry(dash, lines, p):
    """The window list's entry for p, as the mouse finds it."""
    got = find(lines, lambda m: m.get("hit") == ("win", p))
    assert got is not None, f"{p} not in the window list"
    return got


class CountRule(unittest.TestCase):
    def test_window_commands_alone_and_with_a_part_window(self):
        """Alone: a c s t v o act on the session's window (c floats it, v makes columns of the one window: it fills the
        workspace, docked; s has nothing to stack), its panes as they were. With a part window: on the windows; e is
        enabled once there is a stack (after s), and unstacks it."""
        dash = dash_in()
        draw(dash)
        menu = window_menu(dash)
        self.assertEqual([enabled(item(menu, n)) for n in ("Layouts", "Cascade", "Stack", "Tile", "Unstack")],
                         [True] * 4 + [False])
        for k, said, state in (("c", "cascade", "float"), ("s", "nothing to stack", "auto"), ("v", "columns", "dock")):
            with self.subTest(key=k):
                dash = dash_in()
                draw(dash)
                dash.key("W"); dash.key(k)
                self.assertEqual(dash.flash_text(), said)
                dash.key("esc"); draw(dash)
                self.assertEqual(states(dash), {dash.DOC: state})
                self.assertFalse(dash.doc_grid().moved())                          # not its panes
                if k == "v":
                    self.assertEqual(dash.desk().win_of(dash.DOC).rect, [0, 0, 160, dash._ws[1]])
        dash = torn()                                                               # a part window: two windows
        self.assertTrue(dash.many())
        menu = window_menu(dash)
        self.assertEqual([enabled(item(menu, n)) for n in ("Layouts", "Cascade", "Stack")], [True] * 3)
        self.assertFalse(enabled(item(menu, "Unstack")))
        dash.key("W")
        self.assertEqual(dash.screen_name(), "windows:many")
        dash.key("c"); dash.key("esc"); draw(dash)                                 # cascade: both windows float
        self.assertEqual(states(dash), {dash.DOC: "float", WID: "float"})
        self.assertEqual(dash.desk().top().on, WID)                                # the one with the keys in front
        win(dash, "s")                                                              # stack: one window, two tabs
        self.assertEqual(len(dash.desk().view), 1)
        self.assertTrue(enabled(item(window_menu(dash), "Unstack")))
        win(dash, "e")
        self.assertEqual(len(dash.desk().view), 2)

    def test_with_two_windows_t_v_o_m_x_w_act_on_the_window_with_the_keys(self):
        dash = dash_in()
        dash.deploys = {}
        dash.key("?"); draw(dash)                                                   # help floating: two windows
        grid = dash.doc_grid().to_json()
        dash.front(""); draw(dash)                                                  # the session's window has the keys
        grid = dash.doc_grid().to_json()
        win(dash, "v")                                                              # columns of windows, not of panes
        self.assertEqual(dash.doc_grid().to_json(), grid)
        self.assertEqual({s for s in states(dash).values()}, {"dock"})
        box = dash.sel
        dash.key("W"); dash.key("w")                                                # the box with the keys closes, the
        self.assertIn(box, dash.shut())                                             # session's window never does
        self.assertIsNotNone(dash.desk().win_of(dash.DOC))
        dash.key("z"); draw(dash)                                                   # W z takes it back
        self.assertNotIn(box, dash.shut())
        dash.key("esc")
        self.assertEqual(set(dash._rects) >= {"main", "b1", "b2"}, True)
        win(dash, "x")
        self.assertTrue(dash.desk().win_of(dash.DOC).max)
        self.assertEqual(dash.doc_grid().max, None)                                 # not its pane
        dash.front("help"); draw(dash)
        win(dash, "w")                                                              # help has the keys: it closes
        self.assertIsNone(dash.desk().win_of("help"))
        self.assertFalse(dash.help)

    def test_a_docked_dialog_makes_one_window_with_the_session(self):
        """A group counts as one: help docked into the session's window makes one window, which W c cascades whole."""
        dash = docked_help()
        self.assertEqual((dash.child_count(), dash.many()), (1, True))
        win(dash, "c")
        self.assertEqual(states(dash), {dash.DOC: "float"})
        self.assertEqual(dash.desk().win_of(dash.DOC).members, ["help"])

    def test_m_and_x_on_a_docked_dialog_act_on_its_group(self):
        """W m and W x act on the window with the keys, a group whole (help docked into the session's window, the keys
        on help): m minimizes it and m again brings it back (nothing else on screen), x maximizes it; never help alone
        in it (alone they once collapsed and maximized help in its group, the pane's Ctrl+arrows' job)."""
        dash = docked_help()
        g = dash.desk().groups[dash.DOC]
        win(dash, "m")
        self.assertEqual((sorted(g.collapsed), states(dash)), ([], {}))
        win(dash, "m")
        self.assertEqual((sorted(g.collapsed), states(dash)), ([], {dash.DOC: "auto"}))
        win(dash, "x")                                                              # (filling: restored, floating)
        win(dash, "x")
        self.assertEqual((g.max, states(dash)), (None, {dash.DOC: "max"}))
        self.assertEqual(dash.desk().win_of(dash.DOC).members, ["help"])

    def test_the_keys_row_shows_a_c_s_alone_and_with_two_windows(self):
        dash = dash_in()
        for _ in range(2):
            dash.key("W")
            lines = draw(dash, 220, 45)
            self.assertEqual(dash.screen_name(), "windows:many")
            for hint in ("a layouts", "c cascade", "s stack", "t tile"):
                self.assertIn(hint, plain(lines, len(lines) - 2))
            dash.key("esc"); dash.key("?"); draw(dash)                              # then with help: two


def layout(dash) -> tuple:
    """What an undo has to bring back: every window and each group's members and sizes."""
    desk = dash.desk()
    return sorted((w.on, w.state, tuple(w.rect), tuple(sorted(w.docked))) for w in desk.view), \
        {m: tuple(r) for m, r in desk.member_rects.items()}


class CascadeAll(unittest.TestCase):
    """W C and Window > Cascade all: every group apart, each window on screen in one cascade."""

    def titles_show(self, dash):
        """Every window's title line starts where no window in front of it covers it."""
        view = dash.desk().view
        for i, w in enumerate(view):
            x, y = w.rect[:2]
            for v in view[i + 1:]:
                a, b, c, e = v.rect
                self.assertFalse(a <= x < a + c and b <= y < b + e, f"{w.on} lies under {v.on}")

    def everything(self):
        """The tree docked, help docked, settings floating with the keys."""
        dash = dash_in()
        dash.deploys = {}
        dash.key("v"); draw(dash)
        dash.key("?"); draw(dash)
        win(dash, "d")
        dash.front(""); draw(dash)
        dash.key("o"); draw(dash)
        self.assertEqual(sorted(dash.desk().win_of(dash.DOC).docked), ["help", "tree"])
        self.assertEqual(dash.front_window(), "settings")
        return dash

    def test_everything_open_floats_in_no_group_each_title_in_view(self):
        for how in ("key", "menu"):
            with self.subTest(how):
                dash = self.everything()
                if how == "key":
                    win(dash, "C")
                else:
                    dash.menu_do(item(window_menu(dash), "Cascade all").action); draw(dash)
                self.assertEqual(states(dash), dict.fromkeys((dash.DOC, "tree", "help", "settings"), "float"))
                self.assertEqual(dash.desk().groups, {})
                self.titles_show(dash)
                self.assertEqual((dash.front_window(), dash.desk().top().on), ("settings", "settings"))

    def test_the_tree_or_a_docked_dialog_with_the_keys_ends_in_front_with_them(self):
        for k in ("tree", "help", ""):
            with self.subTest(k):
                dash = self.everything()
                dash.front(k); draw(dash)
                win(dash, "C")
                self.assertEqual((dash.front_window(), dash.desk().top().on), (k, k or dash.DOC))

    def test_a_process_beside_the_tree_is_a_window_and_the_boxes_come_back(self):
        dash = beside()
        dash.key("enter"); draw(dash)
        wid, was = dash.proc_standing(), layout(dash)
        win(dash, "C")
        self.assertEqual(states(dash), dict.fromkeys((dash.DOC, "tree", wid), "float"))
        self.assertIsNone(dash.proc_standing())
        self.assertIn("main", dash._rects)
        self.assertEqual(dash.front_window(), wid)
        win(dash, "z")
        self.assertEqual((dash.proc_standing(), layout(dash)), (wid, was))

    def test_infos_details_stay_in_info_wherever_it_was_docked(self):
        for docked in (False, True):
            with self.subTest(docked=docked):
                dash = dash_in()
                dash.info_lines = lambda now: dash._info_rows.append((0, "b1")) or [d.Text("b1")]
                dash.key("i"); draw(dash)
                if docked:
                    win(dash, "d")
                    self.assertIn(dash.DETAILS, dash.desk().win_of(dash.DOC).docked)
                win(dash, "C")
                self.assertEqual(states(dash), {dash.DOC: "float", "info": "float"})
                self.assertEqual(dash.desk().win_of("info").docked, [dash.DETAILS])

    def test_reset_is_the_way_back_in_one_step(self):
        dash = self.everything()
        wid = dash.open_proc("b1"); draw(dash)
        win(dash, "C")
        self.assertEqual(states(dash)[wid], "float")
        win(dash, "r")
        got = states(dash)
        self.assertEqual((got[dash.DOC], dash.proc_stands()), ("auto", [wid]), "beside the tree, its default place")
        self.assertEqual(dash.desk().win_of(dash.DOC).docked, ["tree", wid])
        self.assertEqual(dash.desk().member_rects["tree"][0], 0)
        self.assertEqual(list(dash.desk().win_of(dash.DOC).rect), [0, 0, 160, dash._ws[1]])
        for n in ("help", "settings"):
            self.assertEqual(tuple(dash.desk().win_of(n).rect), tuple(dash.overlay_place(n, 160, dash._ws[1])))

    def test_undo_brings_the_arrangement_back_groups_included(self):
        dash = self.everything()
        was = layout(dash)
        win(dash, "C")
        win(dash, "z")
        self.assertEqual(layout(dash), was)

    def test_minimized_and_closed_windows_stay_as_they_are(self):
        dash = self.everything()
        win(dash, "m")                                                              # settings minimized
        dash.front("help"); draw(dash)
        dash.key("q"); draw(dash)                                                   # help closed, its place kept
        win(dash, "C")
        self.assertEqual(states(dash), dict.fromkeys((dash.DOC, "tree"), "float"))
        self.assertEqual([w.on for w in dash.desk().minimized], ["settings"])
        self.assertFalse(dash.help)

    def test_c_still_cascades_a_group_whole(self):
        dash = docked_help()
        win(dash, "c")
        self.assertEqual(states(dash), {dash.DOC: "float"})


class ClosedPart(unittest.TestCase):
    """A box closed while in a window of its own opens again in that window, where it was (window contract D4, C6)."""

    def test_its_window_list_entry_opens_it_where_it_was(self):
        for where in ("floating", "at an edge", "docked", "maximized"):
            with self.subTest(where):
                dash = torn()
                if where == "at an edge":
                    dash.desk().step("left", WID); draw(dash)
                elif where == "docked":
                    self.assertTrue(dash.desk().dock(WID, dash.DOC, None, "right")); draw(dash)
                elif where == "maximized":
                    win(dash, "x")
                was = layout(dash)
                win(dash, "w")
                self.assertIn("b2", dash.shut())
                self.assertIsNone(dash.desk().win_of(WID))
                lines = draw(dash)
                x, y = list_entry(dash, lines, "b2")
                press(dash, lines, x, y); release(dash, x, y); draw(dash)
                self.assertEqual((layout(dash), dash.front_window()), (was, WID))
                self.assertNotIn("b2", dash.shut())

    def test_reset_brings_it_home_and_undo_closes_it_again(self):
        dash = torn()
        win(dash, "w")
        dash.show_pane("b2"); draw(dash)
        win(dash, "z")
        self.assertEqual(("b2" in dash.shut(), dash.part_windows()), (True, []))
        win(dash, "r")
        self.assertEqual((dash.shut(), dash.part_windows(), "b2" in dash._rects), ({}, [], True))
        dash.close_pane("b2"); draw(dash)                                           # closed at home: opens at home
        dash.show_pane("b2"); draw(dash)
        self.assertEqual((dash.part_windows(), "b2" in dash._rects), ([], True))

    def asked(self, dash):
        """A permission wait starts on b2, closed: the next frames."""
        self.assertIn("b2", dash.shut())
        dash._ns["b2"].perm, dash._ns["b2"].perm_key = "Bash: rm", "p1"
        draw(dash)
        for _ in range(2):               # (and it stays so)
            draw(dash)
            w = dash.desk().win_of(WID)
            self.assertIsNotNone(w)
            self.assertFalse(w.min, "it came back minimized")
            view = dash.desk().view
            x, y, ww, h = w.rect
            for v in view[view.index(w) + 1:]:
                a, b, c, e = v.rect
                self.assertFalse(a < x + ww and x < a + c and b < y + h and y < b + e, f"{v.on} covers it")

    def test_a_wait_brings_it_back_from_minimized_without_the_keys(self):
        dash = torn()
        win(dash, "m")
        self.assertTrue(dash.desk().win_of(WID).min)
        dash.close_pane(WID); draw(dash)
        dash.key("?"); draw(dash)
        self.asked(dash)
        self.assertEqual(dash.front_window(), "help")

    def test_a_wait_brings_it_back_over_the_maximized_session_window_without_the_keys(self):
        dash = torn()
        win(dash, "w")
        dash.front(""); draw(dash)
        for _ in range(2):               # (it fills the workspace: restored, then maximized)
            dash.desk().command("x", dash.DOC); draw(dash)
        self.assertTrue(dash.desk().win_of(dash.DOC).max)
        self.asked(dash)
        self.assertEqual((dash.front_window(), dash.desk().active), ("", dash.DOC))

    def test_a_wait_brings_it_back_in_its_group_behind_a_maximized_member(self):
        dash = torn()
        self.assertTrue(dash.desk().dock(WID, dash.DOC, None, "right")); draw(dash)
        win(dash, "w")
        dash.key("?"); draw(dash)
        self.assertTrue(dash.desk().dock("help", dash.DOC, None, "right")); draw(dash)
        dash.desk().step("up", "help"); draw(dash)
        self.assertEqual(list(dash.desk().member_rects), ["help"])
        self.asked(dash)
        self.assertIn(WID, dash.desk().member_rects)
        self.assertEqual(dash.front_window(), "help")

    def test_torn_off_again_it_takes_the_new_place(self):
        dash = torn()
        self.assertTrue(dash.desk().dock(WID, dash.DOC, None, "right")); draw(dash)
        win(dash, "w")
        dash.shut().clear(); dash.panes_changed(); draw(dash)                       # open at home by another way
        torn(dash, (30, 8, 50, 12))
        self.assertEqual(list(dash.desk().win_of(WID).rect), [30, 8, 50, 12])


class DockedProcess(unittest.TestCase):
    """A process window docked into another has no title line of its own: its name there, on its listing's label, is its
    grip (window contract C9)."""

    def test_its_name_dragged_away_pulls_the_whole_window_out(self):
        dash = dash_in()
        wid = dash.open_proc("b1"); draw(dash)
        win(dash, "d")
        self.assertEqual(dash.desk().host_of(wid), dash.DOC)
        was = layout(dash)
        lines = draw(dash)
        x, y = find(lines, lambda m: m.get("label") == f"{wid}/list")
        drag(dash, (x + 1, y), (30, 20)); draw(dash)
        self.assertIsNone(dash.desk().host_of(wid))
        self.assertEqual(states(dash)[wid], "float")
        self.assertIsNone(dash.part_window(f"{wid}/list"))                          # (its listing still in it)
        self.assertIn(f"{wid}/detail", dash._rects)
        self.assertEqual(dash.front_window(), wid)
        win(dash, "z")
        self.assertEqual(layout(dash), was)

    def test_on_its_own_its_listing_still_pulls_out_by_its_name(self):
        dash = dash_in()
        wid = dash.open_proc("b1"); draw(dash)
        dash.desk().place_free(wid, [20, 3, 100, 30]); lines = draw(dash)
        x, y = find(lines, lambda m: m.get("label") == f"{wid}/list")
        drag(dash, (x + 1, y), (140, 36)); draw(dash)
        self.assertEqual(dash.part_window(f"{wid}/list"), f"{wid}/list")


class ListCutShort(unittest.TestCase):
    """The window list's +N, the windows with no room there: a click opens the Window menu on its list of every
    window."""

    def cut(self):
        dash = dash_in()
        dash.key("o"); draw(dash, 46, 24)
        lines = draw(dash, 46, 24)
        at = find(lines, lambda m: m.get("hit") == ("winmore",))
        self.assertIsNotNone(at, "nothing cut off the window list")
        return dash, lines, at

    def test_a_click_opens_the_window_menu_on_every_window(self):
        dash, lines, (x, y) = self.cut()
        down(dash, lines, x, y)
        self.assertFalse(dash.menu_bar().active, "it acted before it was let go")
        release(dash, x, y, lines=lines)
        bar = dash.menu_bar()
        self.assertTrue(bar.active)
        lines = draw(dash, 46, 24)
        rows = dash.window_rows()
        lv = bar.levels[-1]
        self.assertEqual([menus.value(i.label) for i in lv.items[lv.sel:]], [dash.entry_label(w) for w in rows])
        self.assertTrue(any("settings" in plain(lines, r) for r in range(2, 23)), "the menu does not show them")
        dash.key("end"); dash.key("enter"); draw(dash, 46, 24)                       # the last: settings, with the keys
        self.assertFalse(bar.active)
        self.assertEqual(dash.front_window(), "settings")

    def test_let_go_elsewhere_it_does_nothing(self):
        dash, lines, (x, y) = self.cut()
        down(dash, lines, x, y); release(dash, x, y - 6, lines=lines)
        self.assertFalse(dash.menu_bar().active)

    def test_a_list_with_room_has_no_count(self):
        dash = dash_in()
        self.assertIsNone(find(draw(dash), lambda m: m.get("hit") == ("winmore",)))


class SmallScreen(unittest.TestCase):
    """What a screen of 78 or 46 columns once lost (window contract C16)."""

    def test_a_submenu_opened_by_a_press_waits_for_its_own_press(self):
        """At 46 columns the submenu opens over the item pressed: letting the button go chose the item under it."""
        for dx in range(0, 20, 2):          # (wherever on the item: the submenu covers a part of it)
            with self.subTest(dx=dx):
                dash = dash_in()
                draw(dash, 46, 24)
                dash.key("alt_v"); lines = draw(dash, 46, 24)
                y = next(r for r in range(24) if "Panes" in plain(lines, r))
                x = plain(lines, y).index("Panes") + dx
                down(dash, lines, x, y); lines = draw(dash, 46, 24)
                release(dash, x, y, lines=lines); draw(dash, 46, 24)
                self.assertEqual((dash.menu_bar().active, len(dash.menu_bar().levels)), (True, 2))

    def test_ctrl_left_on_a_box_with_no_room_beside_the_others_takes_it_to_the_frames_edge(self):
        dash = dash_in()
        dash.deploys = {}
        dash.focus_pane("b2"); draw(dash, 46, 24)
        self.assertGreater(len(dash.doc_grid().open_panes()), 1)
        dash.key("ctrl_left"); draw(dash, 46, 24)
        w = dash.desk().win_of(WID)
        self.assertIsNotNone(w, "it stayed in the session's window")
        self.assertEqual((w.state, w.rect[0], w.rect[3]), ("dock", 0, dash._ws[1]))
        self.assertLess(w.rect[2], 46)
        self.assertEqual(dash.front_window(), WID)
        dash.key("W"); dash.key("z"); dash.key("esc"); draw(dash, 46, 24)            # one step back
        self.assertEqual((dash.part_windows(), "b2" in dash._rects), ([], True))

    def test_ctrl_arrow_on_a_maximized_box_already_at_that_side_leaves_it_in_its_window(self):
        for way in ("left", "right"):
            with self.subTest(way):
                dash = dash_in()
                dash.deploys = {}
                dash.focus_pane("b1"); draw(dash)
                for k in (f"ctrl_{way}", "ctrl_up"):
                    dash.key(k); draw(dash)
                self.assertEqual(dash.doc_grid().max, "b1")
                dash.key(f"ctrl_{way}"); draw(dash)
                self.assertEqual((dash.part_windows(), dash.doc_grid().max), ([], "b1"))
                self.assertEqual(dash._flash[0], "there already, or no room")

    def test_the_tree_stays_in_the_session_window_moved_or_in_columns(self):
        """At 78 columns the session's window came off its maximized size too narrow for the tree docked in it, and in
        columns beside help it got half the frame: the tree hid."""
        for keys in (("down",), ("v",)):
            with self.subTest(keys=keys):
                dash = dash_in()
                dash.deploys = {}
                dash.key("v"); draw(dash, 78, 24)
                self.assertTrue(dash.side_shown())
                if keys == ("v",):
                    dash.key("?"); draw(dash, 78, 24)
                dash.front(""); draw(dash, 78, 24)
                dash.key("W"); [dash.key(k) for k in keys]; dash.key("esc"); draw(dash, 78, 24)
                self.assertNotEqual(dash.desk().win_of(dash.DOC).state, "auto")
                self.assertTrue(dash.side_shown(), dash.desk().win_of(dash.DOC).rect)

    def test_a_box_alone_keeps_its_x_on_a_narrow_title_line(self):
        for w in (60, 46, 40):               # (under 46: none, and - and □ where they are drawn)
            with self.subTest(width=w):
                dash = dash_in()
                dash.deploys = {}
                draw(dash, w, 24)
                dash.order = ["main"]
                dash._ns = {"main": dash._ns["main"]}
                dash.session_title = lambda limit=0: "a prompt of some length"[:limit or None]
                draw(dash, w, 24)
                self.assertEqual(dash.lone_box(), "main")
                lines = draw(dash, w, 24)
                line = plain(lines, dash._ws[0])
                if w < 46:
                    self.assertNotIn(dash.ic("close"), line)
                    at = cell_len(line[:line.rindex(" - ") + 1])
                    press(dash, lines, at, dash._ws[0]); release(dash, at, dash._ws[0], lines=lines)
                    self.assertTrue(dash.desk().win_of(dash.DOC).min)
                    continue
                self.assertIn(dash.ic("close"), line)
                at = [cell_len(line[:i]) for i, c in enumerate(line) if c == dash.ic("close")][-1]
                press(dash, lines, at, dash._ws[0]); release(dash, at, dash._ws[0], lines=lines)
                self.assertIn("main", dash.shut())                                  # (it closes the box)


class Alone(unittest.TestCase):
    def test_alone_again_the_session_window_stays_where_it_was_put(self):
        """Cascaded with help, the session's window floats; help closed, it stays where it is, and so it does after a
        drag held while the other window closed ([C4] once had it fill the workspace again)."""
        dash = dash_in()
        dash.key("?"); draw(dash)
        dash.front(""); draw(dash)
        win(dash, "c")
        self.assertEqual(states(dash)[dash.DOC], "float")
        was = list(dash.desk().win_of(dash.DOC).rect)
        dash.close_overlay("help"); draw(dash)
        self.assertEqual(states(dash), {dash.DOC: "float"})
        self.assertEqual(dash.desk().win_of(dash.DOC).rect, was)
        dash = torn()                                                               # cascaded with a part window, a
        dash.front(""); draw(dash)                                                  # drag held on the session's title
        win(dash, "c")                                                              # line (help would float over it)
        x, y = dash.desk().win_of(dash.DOC).rect[:2]
        top = dash._ws[0] + y
        drag(dash, (x + 8, top), (x + 14, top + 3), drop=False)
        self.assertIsNotNone(dash.desk().drag)
        dash.close_pane(WID); draw(dash)                                            # alone, mid-drag
        self.assertEqual(states(dash), {dash.DOC: "float"})                         # not under the pointer: left
        release(dash, x + 14, top + 3); draw(dash)
        self.assertEqual(states(dash), {dash.DOC: "float"})
        self.assertEqual(dash.desk().win_of(dash.DOC).rect[:2], [x + 6, y + 3])     # where it was dropped


class Menus(unittest.TestCase):
    def test_dock_into_undock_and_dock_the_window_are_greyed_when_they_would_do_nothing(self):
        dash = dash_in()                                                          # a box has the keys, alone:
        draw(dash)
        menu = window_menu(dash)                                                    # its window docks at an edge too
        self.assertEqual([enabled(item(menu, n)) for n in ("Dock into the previous window", "Undock",
                                                           "Dock the window left", "Dock the window right")],
                         [False, True, True, True])                                 # (a box undocks)
        dash.focus_pane("b2"); draw(dash)                                           # a box has a label
        self.assertTrue(enabled(item(window_menu(dash), "Undock")))
        dash.key("?"); draw(dash)
        menu = window_menu(dash)
        self.assertEqual([enabled(item(menu, n)) for n in ("Dock into the previous window", "Dock the window left")],
                         [True, True])
        item(menu, "Dock the window right").action(); draw(dash)                   # help at the frame's right edge
        self.assertEqual(states(dash)["help"], "dock")
        self.assertEqual(dash._rects["help"][0] + dash._rects["help"][2], 160)
        dash.menu_do(item(window_menu(dash), "Dock into the previous window").action); draw(dash)
        self.assertEqual(dash.desk().win_of(dash.DOC).members, ["help"])
        self.assertTrue(enabled(item(window_menu(dash), "Undock")))

    def test_arrange_panes_tiles_the_sessions_panes_while_another_window_is_open(self):
        dash = dash_in()
        dash.key("?"); draw(dash)
        arrange = item(window_menu(dash), "Arrange panes").submenu
        self.assertFalse(enabled(item(arrange, "Columns")))                        # help has the keys: not its panes
        dash.front(""); draw(dash)
        item(arrange, "Columns").action(); draw(dash)
        tops = {dash._rects[p][1] for p in ("main", "b1")}
        self.assertEqual(len(tops), 1)                                              # side by side
        self.assertEqual(states(dash), {dash.DOC: "auto", "help": "float"})        # the windows as they were
        item(arrange, "Reset").action(); draw(dash)
        self.assertFalse(dash.doc_grid().moved())

    def test_the_window_menu_lists_a_docked_window_under_its_group(self):
        dash = docked_help()
        labels = [menus.value(i.label) for i in menus.value(window_menu(dash)) if not i.sep][-4:]
        self.assertEqual(labels[-1].strip(), dash.pane_name("help"))
        self.assertTrue(labels[-1].startswith("  "))                                # indented: in the session's group
        self.assertFalse(labels[-2].startswith(" "))


class ViewPanes(unittest.TestCase):
    def test_view_panes_part_submenu_collapses_maximizes_closes_undocks(self):
        dash = dash_in()
        draw(dash)
        names = [menus.value(i.label) for i in view_panes(dash)()]
        self.assertEqual([n.split(" ", 1)[-1] for n in names[:3]], ["main session", "gate web", "test:all"])   # (an icon first)
        order = list(dash.order)
        sub = lambda p: [i for i in menus.value(view_panes(dash)) if not i.sep][order.index(p)].submenu()   # (by place: the labels carry icons)
        item(sub("b1"), "Collapse or expand").action(); draw(dash)
        self.assertIn("b1", dash.doc_grid().collapsed)
        item(sub("b1"), "Collapse or expand").action(); draw(dash)
        self.assertNotIn("b1", dash.doc_grid().collapsed)
        item(sub("b3"), "Maximize or restore").action(); draw(dash)
        self.assertEqual(dash.doc_grid().max, "b3")
        item(sub("b3"), "Maximize or restore").action(); draw(dash)
        self.assertIsNone(dash.doc_grid().max)
        self.assertTrue(enabled(item(sub("b2"), "Undock")))
        item(sub("b2"), "Close").action(); draw(dash)
        self.assertIn("b2", dash.shut())
        closed = sub("b2")
        self.assertEqual([enabled(i) for i in closed[1:4]], [False] * 3)          # closed: only Show
        item(closed, "Show").action(); draw(dash)
        self.assertNotIn("b2", dash.shut())
        item(sub("b2"), "Undock").action(); draw(dash)
        self.assertEqual(dash.front_window(), WID)
        names = [menus.value(i.label) for i in view_panes(dash)()]                # then every other window
        self.assertEqual(names[-1].split(" ", 1)[-1], dash.pane_name(WID))
        wsub = [i for i in menus.value(view_panes(dash)) if not i.sep][-1].submenu()
        self.assertEqual(menus.value(wsub[1].label).replace("&", ""), "Minimize")
        item(wsub, "Minimize").action(); draw(dash)
        self.assertEqual(dash.desk().win_of(WID).state, "min")
        item(wsub, "Show").action(); draw(dash)
        self.assertEqual(states(dash)[WID], "float")
        item(wsub, "Close").action(); draw(dash)
        self.assertEqual(dash.__dict__.get("_parts"), {})                          # home, closed
        self.assertIn("b2", dash.shut())

    def test_a_docked_member_collapses_maximizes_and_undocks_in_its_group(self):
        dash = docked_help()
        sub = lambda: item(view_panes(dash), dash.pane_name("help")).submenu()
        g = dash.desk().groups[dash.DOC]
        item(sub(), "Maximize or restore").action(); draw(dash)
        self.assertEqual(g.max, "help")
        item(sub(), "Maximize or restore").action(); draw(dash)
        self.assertIsNone(g.max)
        item(sub(), "Collapse or expand").action(); draw(dash)
        self.assertIn("help", g.collapsed)
        item(sub(), "Collapse or expand").action(); draw(dash)
        self.assertNotIn("help", g.collapsed)
        item(sub(), "Undock").action(); draw(dash)
        self.assertEqual(states(dash), {dash.DOC: "auto", "help": "float"})


class WindowList(unittest.TestCase):
    def click(self, dash, p, double=False):
        """A click on the window list's entry p (double: a second one within DOUBLE_CLICK, else a fresh one)."""
        if not double:
            dash._list_click = None
        lines = draw(dash)
        if double and (last := dash.__dict__.get("_list_click")) is not None:   # (the first click just now, however
            dash._list_click = (last[0], __import__("time").time(), *last[2:])   # long the draws took on a busy machine)
        press(dash, lines, *list_entry(dash, lines, p))
        draw(dash)

    def test_window_list_click_shows_second_click_collapses_double_maximizes(self):
        dash = dash_in()
        dash.focus_pane("main"); draw(dash)
        self.click(dash, "b2")                                               # shows it: the keys
        self.assertEqual(dash.active_pane(), "b2")
        self.click(dash, "b2")                                               # with the keys: collapses
        self.assertIn("b2", dash.doc_grid().collapsed)
        self.click(dash, "b2")                                               # collapsed: shows it again
        self.assertNotIn("b2", dash.doc_grid().collapsed)
        undos = len(dash._undo_kinds)
        self.click(dash, "b2")                                               # a double-click: maximized, the
        self.click(dash, "b2", double=True)                                  # first click's collapse taken back
        self.assertEqual((dash.doc_grid().max, dash.doc_grid().collapsed), ("b2", set()))
        self.assertEqual(len(dash._undo_kinds), undos + 1)                          # one undo step
        self.click(dash, "b1")
        self.click(dash, "b1", double=True)                                       # a pane without the keys: too
        self.assertEqual(dash.doc_grid().max, "b1")
        self.click(dash, "b1")
        self.click(dash, "b1", double=True)                                       # and again: restored
        self.assertIsNone(dash.doc_grid().max)

    def test_a_window_minimizes_on_a_second_click_and_a_docked_one_is_listed(self):
        dash = torn()
        self.click(dash, WID)
        self.assertEqual(dash.desk().win_of(WID).state, "min")                      # it had the keys: minimized
        self.click(dash, WID)
        self.assertEqual((states(dash)[WID], dash.front_window()), ("float", WID))
        self.click(dash, WID); self.click(dash, WID, double=True)                   # double: maximized
        self.assertEqual(states(dash)[WID], "max")
        dash = docked_help()
        lines = draw(dash)
        self.assertIsNotNone(list_entry(dash, lines, "help"))                      # docked into the session: listed
        row = plain(lines, len(lines) - 3)[1:-1]
        self.assertIn("│", row)                                                    # after the session's panes
        self.assertLess(row.index("│"), row.index(dash.pane_name("help")))
        self.click(dash, "help")                                                    # with the keys: collapsed in the
        self.assertIn("help", dash.desk().groups[dash.DOC].collapsed)               # group, not the group minimized
        self.assertEqual(states(dash), {dash.DOC: "auto"})

    def test_the_list_has_no_separator_alone_and_a_plain_one_in_ascii(self):
        dash = dash_in()
        lines = draw(dash)
        self.assertNotIn("│", plain(lines, len(lines) - 3)[1:-1])
        dash = torn(dash_in(icons="ascii"))
        lines = draw(dash)
        self.assertIn(" | ", plain(lines, len(lines) - 3))


if __name__ == "__main__":
    unittest.main()
