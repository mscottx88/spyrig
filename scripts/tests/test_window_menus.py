"""The window commands, the menus and the window list (plan v2 §4.10, §4.11): the window commands act on the windows
whenever one is on screen, the session's alone too (it superseded the count rule of, "Cascade/Tile/Stack/Layouts
whenever 2+ windows exist", under which alone they acted on the session window's panes and it filled the workspace
again); the Window menu's Dock into, Undock, Dock the window left / right and Arrange panes; View > Panes with a submenu
per pane; the window list's click, second click and double-click."""
import sys, unittest, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from spyrig import menu as menus
import dashboard as d
from test_frame import dash_in, drag
from test_mouse import draw, find, plain, press, release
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
