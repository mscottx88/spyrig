"""Redesign phase 3, step 3.4: how the process tree sidebar is reached (v, View > Process tree, the settings row, Enter on
the finished agents' box, --view tree) and that the help, the docs and the settings name it. The tree view is no longer a
view: v never opens a view (there are none since redesign phase 4)."""
import re, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_frame import dash_in
from test_mouse import draw
from test_sidebar import side_help

ROOT = Path(__file__).resolve().parents[2]


def view_item(dash):
    """The View menu's first item."""
    menu = next(m for m in dash.menus() if m.title.replace("&", "") == "View")
    return next(i for i in d.menus.value(menu.items) if not i.sep)


class Keys(unittest.TestCase):
    def test_v_shows_the_sidebar_with_the_keys_and_hides_it_and_the_view_stays_grid(self):
        dash = side_help(sidebar=False)
        draw(dash)
        saved = []
        dash.remember = lambda: saved.append(1)
        dash.key("v"); draw(dash)
        self.assertEqual((dash.sidebar, dash.side_active(), dash.screen_name()), (True, True, "tree"))
        dash.key("v"); draw(dash)
        self.assertEqual((dash.sidebar, dash.side_active(), dash.screen_name()), (False, False, "grid"))
        self.assertEqual(len(saved), 2, "each v is remembered (saved)")

    def test_the_keys_row_is_right_on_the_frame_after_v_and_on_the_first_frame(self):
        """The sidebar is on screen by the window's width, not by the last frame's rects: no frame shows the boxes' keys
        while the sidebar has them."""
        dash = side_help()
        dash.side_focus = True                  # (as the app starts: open_state)
        first = d.screen_keys(dash.screen_name(), "symbols")
        self.assertEqual(dash.screen_name(), "tree", "before any frame was drawn")
        self.assertIn("fold", first)
        dash = side_help(sidebar=False)
        draw(dash)
        dash.key("v")
        self.assertEqual(dash.screen_name(), "tree", "straight after v, before the next frame")

    def test_v_in_a_window_too_narrow_says_so_and_the_setting_stays_on(self):
        dash = side_help(sidebar=False)
        draw(dash, 46, 30)
        dash.key("v"); draw(dash, 46, 30)
        self.assertTrue(dash.sidebar)
        self.assertFalse(dash.side_shown())
        self.assertIn("no room", dash.flash_text() or "")
        draw(dash, 100, 30)
        self.assertTrue(dash.side_shown(), "it shows when the window is wider")

    def test_enter_on_the_finished_agents_box_shows_the_sidebar(self):
        dash = side_help(sidebar=False)
        draw(dash)
        dash.sel = "finished"
        dash.key("enter"); draw(dash)
        self.assertTrue(dash.sidebar)


class Menu(unittest.TestCase):
    def test_view_process_tree_is_a_check_item_that_acts_as_v(self):
        dash = side_help(sidebar=False)
        draw(dash)
        item = view_item(dash)
        self.assertEqual(item.label.replace("&", ""), "Process tree")
        self.assertEqual(item.key, "v")
        self.assertFalse(d.menus.value(item.check))
        dash.remember = lambda: None
        dash.menu_do(item.action); draw(dash)
        self.assertTrue(dash.sidebar)
        self.assertTrue(d.menus.value(view_item(dash).check))
        self.assertEqual([i.label for m in dash.menus() if m.title.replace("&", "") == "View"
                          for i in d.menus.value(m.items) if not i.sep and i.radio is not None], [], "no Grid / Tree radios")

    def test_alt_v_t_is_its_mnemonic_and_nothing_else_in_the_view_menu_shares_it(self):
        dash = side_help(sidebar=False)
        view = next(m for m in dash.menus() if m.title.replace("&", "") == "View")
        marks = [i.label[i.label.index("&") + 1].lower() for i in d.menus.value(view.items) if not i.sep and "&" in i.label]
        self.assertEqual(marks.count("t"), 1)
        self.assertEqual(len(marks), len(set(marks)), f"two items share a mnemonic: {marks}")


class Setting(unittest.TestCase):
    def test_the_process_tree_row_replaces_the_view_row(self):
        keys = [k for k, *_ in d.SETTINGS]
        self.assertIn("tree_sidebar", keys)
        self.assertNotIn("view", keys)
        self.assertEqual(dict((k, label) for k, label, *_ in d.SETTINGS)["tree_sidebar"], "Process tree")
        dash = side_help(sidebar=False)
        dash.remember = lambda: None
        self.assertIs(dash.setting_value("tree_sidebar"), False)
        dash.apply_setting("tree_sidebar", True)
        self.assertEqual((dash.sidebar, dash.setting_value("tree_sidebar")), (True, True))
        dash.apply_setting("tree_sidebar", False)
        self.assertEqual(dash.sidebar, False)

    def test_the_row_is_in_the_display_section_and_its_text_names_the_key(self):
        display = dict(d.SETTING_SECTIONS)["Display"]
        self.assertIn("tree_sidebar", display)
        row = next(r for r in d.SETTINGS if r[0] == "tree_sidebar")
        self.assertIn("v ", row[3])


class Words(unittest.TestCase):
    """Every copy of the help says the tree is a sidebar (AGENTS.md: HELP, SETTINGS, keys_line, the --help text, SKILL.md, README.md)."""
    def test_every_copy_names_the_sidebar_and_the_screen_ordered_tab(self):
        help_text = " ".join(f"{k} {what}" for _, rows in d.HELP for k, what in rows)
        main = (ROOT / "scripts/spyrig/main.py").read_text()
        docs = {"HELP": help_text, "main.py": main, "SKILL.md": (ROOT / "skills/dashboard/SKILL.md").read_text(),
                "README.md": (ROOT / "README.md").read_text()}
        for name, text in docs.items():
            with self.subTest(copy=name):
                self.assertRegex(text, r"(?i)process tree sidebar|tree as a sidebar|sidebar")
                self.assertNotRegex(text, r"grid or tree view|grid ⇄ tree|tree/grid|grid / tree")
        for name, text in docs.items():
            with self.subTest(tab=name):
                self.assertRegex(text, r"(?i)follows the screen|as the screen shows it|as drawn|as the boxes are drawn")

    def test_the_help_has_no_listing_or_details_pane_of_the_tree(self):
        text = " ".join(f"{k} {what}" for _, rows in d.HELP for k, what in rows)
        self.assertNotIn("the tree's listing", text)
        self.assertNotIn("tree view", text)


class Screens(unittest.TestCase):
    def test_the_keys_row_names_the_sidebar_keys_and_the_boxes_keys_beside_it(self):
        self.assertIn("fold", d.screen_keys("tree", "symbols"))
        self.assertIn("hide", d.screen_keys("tree", "symbols"))
        self.assertNotIn("fold", d.screen_keys("grid:tree", "symbols"))
        self.assertIn("v hide", d.screen_keys("grid:tree", "symbols"))
        self.assertIn("v tree", d.screen_keys("grid", "symbols"))


if __name__ == "__main__":
    unittest.main()
