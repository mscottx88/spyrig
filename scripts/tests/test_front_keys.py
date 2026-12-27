"""Keys act on the window with the keys, never on another. The session window's own keys (v, f, /, the moves across its
boxes) act only while it has the keys (windows docked into it are one window with it) or the process tree's own window
has them; the app's keys act from any window."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_mouse import draw
from test_process_windows import proc_dash
from test_tree_drill import beside, standing
from test_window_keys import torn, WID, docked_help

SESSION = ("v", "f", "/", "up", "down", "left", "right", "home", "end", "pgup", "pgdn")


def state(dash):
    """What the session window's keys change."""
    return (bool(dash.__dict__.get("sidebar")), dash.active_only, dash.__dict__.get("filter_edit"),
            getattr(dash, "filter", ""), dash.sel, getattr(dash, "page", 0))


def floating_proc(dash, nid="b2"):
    wid = dash.open_proc(nid)
    dash.desk().command("x", wid)
    dash.desk_changed()
    draw(dash)
    return wid


class OtherWindows(unittest.TestCase):
    def test_in_a_part_window_the_session_windows_keys_do_nothing(self):
        for tree in (False, True):
            for k in SESSION:
                with self.subTest(tree=tree, key=k):
                    dash = proc_dash()
                    dash.sidebar = tree
                    torn(dash)
                    self.assertEqual(dash.front_window(), WID)
                    was = state(dash)
                    dash.key(k); draw(dash)
                    self.assertEqual(state(dash), was)
                    self.assertEqual(dash.front_window(), WID, "the part window keeps the keys")

    def test_in_a_process_window_of_its_own_v_and_f_do_nothing_v_but_in_a_maximized_one(self):
        for how in ("floating", "maximized"):
            for k in ("v", "f"):
                with self.subTest(how=how, key=k):
                    dash = proc_dash()
                    if how == "floating":
                        wid = floating_proc(dash)
                    else:
                        dash.key("enter"); draw(dash)
                        wid = dash.front_proc()
                    was = state(dash)
                    dash.key(k); draw(dash)
                    if (how, k) == ("maximized", "v"):   # the tree, with the keys, and the process beside it
                        self.assertEqual((dash.front_window(), dash.proc_stands()), (dash.TREE, [wid]))
                        continue
                    self.assertEqual(state(dash), was)
                    self.assertEqual(dash.front_window(), wid)

    def test_the_keys_rows_leave_the_session_windows_keys_out(self):
        dash = torn(proc_dash())
        self.assertEqual(dash.screen_name(), "part")
        for screen in ("part", "process", "process:detail"):
            with self.subTest(screen=screen):
                keys = [k for _m, k, _w in d.KEY_SCREENS[screen]]
                for k in ("v", "f", "n/p", "@arrows"):
                    self.assertNotIn(k, keys)

    def test_the_apps_keys_act_from_a_part_window(self):
        dash = torn(proc_dash())
        theme, ns = dash.theme, dash._ns
        dash.key("t")
        dash._ns = ns   # (the fixture's boxes: a new theme reads them again)
        draw(dash)
        self.assertNotEqual(dash.theme, theme)
        dash.key(" ")
        self.assertTrue(dash.paused)
        dash.key(" ")
        dash.key("o"); draw(dash)
        self.assertEqual(dash.front_window(), "settings")

    def test_the_menu_still_shows_the_tree_from_a_part_window(self):
        # (the menu bar is the app's: View > Process tree acts from any window, as its check mark says)
        dash = torn(proc_dash())
        dash.menu_do(("main", "v")); draw(dash)
        self.assertTrue(dash.sidebar)


class TheSessionsWindow(unittest.TestCase):
    def test_v_and_f_act_in_the_sessions_window_and_the_tree_f_in_a_process_standing_in(self):
        """A process standing in for the boxes is a process window: f, the view's, acts there; v, the tree's, does not
        (window contract C12, G5): the menu's View > Process tree does."""
        for where in ("boxes", "tree", "standing in", "tree on its own", "docked help"):
            with self.subTest(where=where):
                dash = beside(keys="tree" if where in ("tree", "tree on its own") else "boxes")
                if where == "standing in":
                    dash.key("enter"); draw(dash)
                    self.assertIsNotNone(standing(dash))
                elif where == "tree on its own":
                    dash.key("W"); dash.key("u"); dash.key("esc"); draw(dash)
                    self.assertIsNot(dash.desk().win_of(dash.TREE), dash.desk().win_of(dash.DOC))
                elif where == "docked help":
                    docked_help(dash)   # docked into the session's window: one window with it; help passes v on
                f, ns = dash.active_only, dash._ns
                if where != "docked help":
                    dash.key("f")
                    self.assertNotEqual(dash.active_only, f)
                    dash.active_only, dash._ns = f, ns   # (the fixture's boxes: f reads them again)
                dash.key("v"); draw(dash)
                if where == "standing in":
                    self.assertTrue(dash.sidebar, "v from a process window changes no other window")
                    dash.menu_do(("main", "v")); draw(dash)
                self.assertFalse(dash.sidebar, "v hides the tree")


class Words(unittest.TestCase):
    def test_every_help_copy_says_the_session_windows_keys_act_only_there(self):
        root = Path(__file__).resolve().parents[2]
        import ast
        doc = ast.get_docstring(ast.parse((root / "scripts/spyrig/main.py").read_text()))
        help_ = " ".join(t for _g, rows in d.HELP for _k, t in rows)
        for name, text, pat in (("HELP", help_, r"v, f, / and the moves act only in the session's window or the tree"),
                                ("--help", doc, r"v, f, / and the moves act only while the session's window"),
                                ("SKILL.md", (root / "skills/dashboard/SKILL.md").read_text(),
                                 r"act on that window only: the session window's own"),
                                ("README.md", (root / "README.md").read_text(),
                                 r"`v`, `f`, `/` and the moves act on the session's window only")):
            with self.subTest(copy=name):
                self.assertRegex(" ".join(text.split()), pat)


if __name__ == "__main__":
    unittest.main()
