"""Folding groups and searching them (an open heading is never a stop; / searches every grouped screen)."""
import io, sys, unittest, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard as d
from rich.cells import cell_len
import test_dashboard
from test_dashboard import _settings_dash, _render
from test_mouse import grid_dash, draw, plain, press, find, opened


def tree_dash(icons="emoji"):
    dash = grid_dash(icons)
    dash.sidebar = dash.side_focus = True   # the sidebar, with the keys
    dash._ns["b2"].owner = "a1"       # a1 (an agent) runs b2: a node two levels down
    dash._ns["m1"].owner = "a1"
    return dash


def text(lines):
    return "\n".join(plain(lines, y) for y in range(len(lines)))


class TreeFolding(unittest.TestCase):
    def test_left_folds_and_counts_what_it_hides_right_unfolds(self):
        dash = tree_dash()
        draw(dash, 160, 45)
        dash.sel = "a1"
        dash.key("left")                                             # fold a1: its two children hide
        out = text(draw(dash, 160, 45))
        self.assertIn("▸ ", out); self.assertIn("(2)", out)
        self.assertNotIn("b2", dash.tree_order); self.assertNotIn("m1", dash.tree_order)
        dash.key("left")                                             # folded: ← goes to its parent
        self.assertEqual(dash.sel, "main")
        dash.sel = "a1"; dash.key("right")                           # unfold
        draw(dash, 160, 45)
        self.assertIn("b2", dash.tree_order)
        dash.key("right")                                            # open: → goes to the first child
        self.assertEqual(dash._ns[dash.sel].owner, "a1")

    def test_folding_an_ancestor_moves_the_selection_to_it_and_survives_a_refresh(self):
        dash = tree_dash()
        draw(dash, 160, 45)
        dash.sel = "b2"
        dash.tree_fold_toggle("a1")
        self.assertEqual(dash.sel, "a1")                             # never hidden
        draw(dash, 160, 45); draw(dash, 160, 45)                     # redrawn: still folded
        self.assertNotIn("b2", dash.tree_order)

    def test_minus_folds_every_agent_at_once_and_equals_unfolds_all(self):
        """- / = (or +) fold and unfold the tree, { / } set the refresh rate, _ / * do nothing."""
        dash = tree_dash()
        draw(dash, 160, 45)
        interval = dash.interval
        dash.key("_"); dash.key("*")
        draw(dash, 160, 45)
        self.assertIn("b2", dash.tree_order); self.assertFalse(dash.__dict__.get("_tree_fold"))   # no alias folds anything
        dash.key("-")
        draw(dash, 160, 45)
        self.assertNotIn("b2", dash.tree_order); self.assertIn("a1", dash.tree_order)   # main and its agents show
        folded = list(dash.tree_order)
        dash.key("-")
        draw(dash, 160, 45)
        self.assertEqual(dash.tree_order, folded)   # all or nothing, like settings: no second level
        dash.key("=")
        draw(dash, 160, 45)
        self.assertIn("b2", dash.tree_order)
        dash.key("-"); dash.key("+")
        draw(dash, 160, 45)
        self.assertIn("b2", dash.tree_order)                               # + unfolds too
        self.assertEqual(dash.interval, interval)                     # - = + never touch the refresh rate here
        dash.remember = lambda: None
        dash.key("}"); self.assertLess(dash.interval, interval)       # } faster, { slower
        dash.key("{"); self.assertEqual(dash.interval, interval)

    def test_a_click_on_the_mark_toggles_and_a_click_on_the_row_still_drills_in(self):
        dash = tree_dash()
        lines = draw(dash, 160, 45)
        at = find(lines, lambda m: m.get("hit") == ("fold", "a1"))
        self.assertIsNotNone(at)
        press(dash, lines, *at)
        self.assertTrue(dash.sidebar)
        lines = draw(dash, 160, 45)
        self.assertNotIn("b2", dash.tree_order)
        press(dash, lines, *find(lines, lambda m: m.get("hit") == ("fold", "a1")))
        draw(dash, 160, 45)
        self.assertIn("b2", dash.tree_order)

    def test_marks_in_every_icon_set_and_every_line_keeps_its_width(self):
        for icons in d.ICON_SETS:
            with self.subTest(icons=icons):
                dash = tree_dash(icons)
                draw(dash, 140, 45)
                dash.sel = "a1"; dash.key("left")
                lines = draw(dash, 140, 45)
                out = text(lines)
                self.assertIn(d.icon("fold_closed", icons) + " ", out)
                self.assertIn(d.icon("fold_open", icons) + " ", out)
                for y in range(len(lines)):
                    self.assertEqual(cell_len(plain(lines, y)), 140, plain(lines, y))
        self.assertEqual((d.icon("fold_open", "ascii"), d.icon("fold_closed", "ascii")), ("v", ">"))


class HelpFolding(unittest.TestCase):
    def test_groups_fold_and_unfold_with_counts_and_other_keys_still_close(self):
        dash = opened("help")
        draw(dash, 160, 120)
        dash.key("next")                                             # Tab: the next group's heading (the second)
        self.assertEqual(dash.help_at, ("head", 1))
        dash.key("down"); self.assertEqual(dash.help_at, ("item", 1, 0))   # ↓ into its first key row
        dash.key("left")                                             # ← on a row folds its group onto the heading
        self.assertEqual(dash.help_at, ("head", 1))
        name, rows = dash.help_groups()[1]
        out = _render(dash.help_panel(), 160, 120)
        self.assertIn(f"▸ {name} ({len(rows)})", out)
        dash.key(" "); self.assertNotIn(name, dash._help_fold)
        dash.key("-"); self.assertEqual(dash._help_fold, {g for g, _ in dash.help_groups()})
        dash.key("="); self.assertEqual(dash._help_fold, set())
        self.assertTrue(dash.help)
        dash.key("x"); self.assertTrue(dash.help)                    # floating, it ignores a key it does not use
        dash.key("esc"); self.assertFalse(dash.help)
        dash.key("?"); self.assertTrue(dash.key("q")); self.assertFalse(dash.help)   # q closes help, never quits from it

    def test_down_moves_the_cursor_row_to_row_and_the_view_follows_it(self):
        """↓ moves a cursor key row to row (never onto an open heading) and a tall help scrolls to keep it in view."""
        dash = opened("help")
        draw(dash, 160, 30)
        seen = []
        for _ in range(40):
            dash.key("down")
            draw(dash, 160, 30)
            seen.append(dash.help_at)
        self.assertTrue(all(a[0] == "item" for a in seen))            # no pause on a heading
        self.assertEqual(len(set(seen)), 40)                          # one row a press
        self.assertGreater(dash.help_top, 0)                          # the view followed it down

    def test_a_click_on_a_heading_folds_it(self):
        dash = opened("help")
        lines = draw(dash, 160, 45)
        at = find(lines, lambda m: m.get("hit") == ("hgroup", 0))
        press(dash, lines, *at)
        self.assertTrue(dash.help)
        self.assertIn(dash.help_groups()[0][0], dash._help_fold)

    def test_slash_searches_keys_and_q_is_typed(self):
        dash = opened("help")
        dash.key("-")                                                 # folded: a search shows its matches anyway
        for k in "/zoom q":
            dash.key(k)
        self.assertTrue(dash.help); self.assertEqual(dash.help_search().q, "zoom q")
        self.assertTrue(d.TEXT_ENTRY.is_set())
        for _ in range(2):
            dash.key("\x7f")
        out = _render(dash.help_panel(), 160, 120)
        self.assertIn("/ zoom_", out); self.assertIn("zoom: the selected process", out)
        self.assertNotIn("Refresh", out)
        dash.key("enter"); self.assertFalse(d.TEXT_ENTRY.is_set())
        dash.key("esc"); self.assertTrue(dash.help); self.assertEqual(dash.help_search().q, "")   # Esc clears
        dash.key("esc"); self.assertFalse(dash.help)                   # then closes
        for k in "?/xyzzy":
            dash.key(k)
        self.assertIn("no key matches", _render(dash.help_panel(), 160, 60))
        dash.key("esc"); dash.key("esc")


class SettingsFolding(unittest.TestCase):
    def setUp(self):
        self.dash = _settings_dash(); self.dash.key("o")

    def keys(self):
        return [k for k, *_ in d.SETTINGS]

    def test_space_folds_a_rows_section_and_only_a_folded_heading_is_a_stop(self):
        s = self.dash.settings
        self.dash.key(" ")                                            # on Theme: Display folds, the cursor on its heading
        self.assertEqual(s.get("head"), "Display")
        self.dash.key("down")
        self.assertEqual((s.get("head"), self.keys()[s["i"]]), (None, "hide"))   # past the open Boxes heading
        self.dash.key("up")
        self.assertEqual(s.get("head"), "Display")                     # a folded heading is a stop
        self.dash.key("left"); self.assertEqual(s.get("head"), "Display")   # ← on it does nothing
        self.dash.key("right")
        self.assertEqual(s.get("head"), "Display")                     # unfolded; the cursor stays on its heading
        self.dash.key("right")
        self.assertEqual((s.get("head"), self.keys()[s["i"]]), (None, "theme"))   # → again: into its first row

    def test_tab_goes_section_to_section_onto_open_headings_where_left_folds(self):
        """Tab / Shift+Tab reach every heading; ↑↓ still go row to row."""
        s = self.dash.settings
        self.dash.key("next"); self.assertEqual(s.get("head"), "Boxes")          # Tab from Theme: the next section
        self.dash.key("left"); self.assertEqual(s.get("head"), "Boxes")          # ← folds it, the cursor stays
        self.assertIn("Boxes", self.dash.__dict__["_set_fold"])
        self.dash.key("prev"); self.assertEqual(s.get("head"), "Display")        # Shift+Tab: the section before
        self.dash.key("down"); self.assertEqual((s.get("head"), self.keys()[s["i"]]), (None, "theme"))   # into it
        self.dash.key("prev"); self.assertEqual(s.get("head"), "Display")        # Shift+Tab on a row: its heading
        self.dash.key(" "); self.assertIn("Display", self.dash.__dict__["_set_fold"])   # Space folds an open heading
        self.dash.key(" "); self.assertNotIn("Display", self.dash.__dict__["_set_fold"])
        out = _render(self.dash.settings_panel(), 74, 60)
        self.assertIn("Tab next group", out)

    def test_fold_all_unfold_all_counts_and_a_click_on_a_heading(self):
        self.dash.key("-")
        out = _render(self.dash.settings_panel(), 74, 60)
        for name, keys in d.SETTING_SECTIONS:
            self.assertIn(f"▸ {name} ({len(keys)})", out)
        self.assertNotIn("Theme", out)
        self.dash.key("=")
        self.assertIn("Theme", _render(self.dash.settings_panel(), 74, 60))
        self.assertEqual(self.keys()[self.dash.settings["i"]], "theme")
        self.dash.overlay_click("settings", ("shead", "Motion"), {}, False)
        self.assertIn("Motion", self.dash._set_fold)
        self.assertNotIn("Spinner style", _render(self.dash.settings_panel(), 74, 60))

    def test_a_search_ignores_the_folds_and_letters_stay_letters(self):
        self.dash.key("-")
        self.dash.key("/")
        self.assertTrue(d.TEXT_ENTRY.is_set())                         # h j k l arrive as letters, not moves
        for k in "comet":
            self.dash.key(k)
        out = _render(self.dash.settings_panel(), 74, 60)
        self.assertIn("Comet speed", out)
        self.dash.key("enter")
        self.assertFalse(d.TEXT_ENTRY.is_set())
        self.dash.key("esc"); self.dash.key("esc")
        self.assertIsNone(self.dash.settings)


class InfoFolding(unittest.TestCase):
    def setUp(self):
        self.h = test_dashboard.Helpers("test_info_highlight_lights_the_name_and_a_running_task_spins")
        self.h.addCleanup = self.addCleanup
        self.dash = self.h._info_dash()

    def text(self):
        return "\n".join(self.h._info_text(self.dash)[1])

    def test_left_folds_the_tasks_into_their_heading_and_right_unfolds(self):
        self.text()
        self.dash.key("left")
        self.assertEqual(self.dash.info.get("head"), "tasks")
        out = self.text()
        self.assertIn("▸ Background tasks & monitors (4)", out)
        self.assertNotIn(" b1 ", out); self.assertNotIn("details", out)
        self.dash.key("right")                                           # → unfolds; the cursor stays on the heading
        out = self.text()
        self.assertIn(" b1 ", out)
        self.assertEqual(self.dash.info.get("head"), "tasks")
        self.dash.key("right")                                           # → again: into its first task (the
        self.assertIsNone(self.dash.info.get("head"))                    # grouped screens navigate alike)
        self.assertEqual(self.dash.info.get("i"), 0)

    def test_fold_all_unfold_all_and_a_click_on_the_heading(self):
        self.text()
        self.dash.key("-"); self.assertIn("(4)", self.text())
        self.dash.key("="); self.assertIn(" b2 ", self.text())
        self.dash.overlay_click("info", ("ihead", "tasks"), {}, False)
        self.assertIn("(4)", self.text())

    def test_y_copies_the_command_or_the_shown_output_and_Y_the_path(self):
        self.text()
        with unittest.mock.patch.object(d, "copy_to_clipboard") as cp:
            self.dash.key("y")
            self.assertEqual(cp.call_args[0][0], self.h.cmd)            # the list: the full command line
            self.dash.info_keys_to("details")
            self.h._details(self.dash)                                   # (drawn: the output they show)
            self.dash.key("y")
            copied = cp.call_args[0][0]
            self.assertIn("test 59 passed", copied)                     # the output the details pane shows
            self.assertNotIn("\x1b", copied)
            self.assertIn("lines of output", self.dash.flash_text())
            self.dash.key("Y")
            self.assertTrue(cp.call_args[0][0].endswith(("b1.output", "unit.log")), cp.call_args[0][0])

    def test_slash_searches_the_tasks_and_the_details_follow(self):
        self.text()
        for k in "/lint":
            self.dash.key(k)
        out = self.text()
        self.assertIn("/ lint_", out); self.assertIn("1 of 4", out)
        self.assertIn(" b2 ", out); self.assertNotIn(" b1 ", out)
        self.assertIn("lint clean", self.h._details(self.dash))         # the match's details below
        self.dash.key("q")                                              # typed, not closing
        self.assertIsNotNone(self.dash.info)
        self.assertIn("no task matches", self.text())
        self.dash.key("enter"); self.dash.key("esc")
        self.assertIn(" b1 ", self.text())                              # Esc cleared the search
        self.dash.key("esc")
        self.assertIsNone(self.dash.info)


if __name__ == "__main__":
    unittest.main()
