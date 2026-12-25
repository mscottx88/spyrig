"""Dialogs stay open and windows move like windows (story 2.3, window contract D2, D6, D7, G9, G10), in a real pty: what
the contract proof's cells do not take. Floating help ignores a key it does not use; a first click on a background
window's scroll bar only brings it forward; a drag from the top row counts the top edge once it has left the top rows,
and a drag from lower down still docks into the top band; the tree docked on the top band has one line under it; the
group's close mark closes the member with the keys, never the session's window; W then the arrows move a window a
step, each step its own undo."""
import json, os, re, sys, time, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pty_app import AGENTS, App, Disk

A1 = AGENTS[0]
SESSION_TITLE = "prompt of session 0"


@unittest.skipUnless(sys.platform.startswith("linux"), "needs a pseudo-terminal and /proc")
class WindowMoves(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.disk = Disk()

    @classmethod
    def tearDownClass(cls):
        cls.disk.close()

    def start(self, name, w=160, h=45, view="grid"):
        self.path = os.path.join(self.disk.root, f"state-{name}.json")
        a = App(self.disk, w, h, view=view, env={"SPYRIG_STATE": self.path})
        self.addCleanup(a.close)
        return a

    def state(self, a) -> dict:
        a.settle()
        for _ in range(20):
            try:
                return json.loads(Path(self.path).read_text())
            except (OSError, ValueError):
                time.sleep(.05)
        raise AssertionError("no window state written")

    def win(self, st, on):
        return next((w for w in st["windows"] if w["on"] == on or on in w["panes"]), None)

    def screen(self, st, rect):
        return rect[0], rect[1] + st["ws"][0], rect[2], rect[3]

    def test_floating_help_ignores_a_key_it_does_not_use_and_esc_closes_it(self):
        a = self.start("help-x")
        a.key("?")
        self.assertTrue(a.frame(" help "), "help did not open")
        a.key("x")
        self.assertTrue(a.frame(" help "), "x closed the floating help")
        self.assertEqual(self.state(a)["front"], "help", "x took the keys from help")
        a.key("esc")
        self.assertIsNone(a.frame(" help "), "Esc did not close it")
        self.assertNotIn("Traceback", a.raw)

    def test_a_first_click_on_a_background_windows_scroll_bar_only_brings_it_forward(self):
        for how in ("floating", "docked"):
            with self.subTest(help=how):
                a = self.start(f"bar-{how}")
                a.key("?", *(("ctrl_left",) if how == "docked" else ()))
                st = self.state(a)
                x, y, w, h = self.screen(st, self.win(st, "help")["rect"])
                a.click(1 if x > 1 else a.w - 3, y + h // 2)     # the session window, beside help: it has the keys,
                st = self.state(a)                               # and help stays open (D2; docked, as before)
                self.assertEqual(st["front"], "", "the click beside help did not give the session window the keys")
                self.assertTrue(a.frame(" help "), "a click beside help closed it")
                rows = [r for r in range(y + 1, y + h - 1) if "█" in a.line(r)[x:x + w]]
                self.assertTrue(rows, "help shows no scroll bar")
                bar = x + a.line(rows[0])[x:x + w].index("█")
                track = next(r for r in range(rows[-1] + 1, y + h - 1) if a.cell(bar, r) == "│")
                foot = a.line(y + h - 1)[x:x + w]
                a.click(bar, track)                              # its track, help without the keys: forward, no page
                st = self.state(a)
                self.assertEqual(st["front"], "help", "the click on its scroll bar did not bring help forward")
                self.assertEqual(a.line(y + h - 1)[x:x + w], foot, "the first click on its scroll bar scrolled it")
                time.sleep(.5)
                a.click(bar, track)                              # again, help with the keys: a page
                self.assertNotEqual(a.line(y + h - 1)[x:x + w], foot, "the scroll bar does not page help once it has the keys")
                self.assertNotIn("Traceback", a.raw)
                a.close()

    def test_a_drag_from_the_top_row_counts_the_top_edge_once_it_has_left_the_top_rows(self):
        a = self.start("top-edge")
        a.key("o")
        st = self.state(a)
        r = self.win(st, "settings")["rect"]
        self.assertEqual(r[1], 0, f"settings' title is not on the top row: {r}")
        top = st["ws"][0]
        at = a.find("settings", top, top + 1)
        x = at[0] + 1
        a.drag((x, top), (x + 3, top), (x + 6, top), drop=False)   # along the top row: it moves, no layouts bar
        got = self.win(self.state(a), "settings")
        self.assertEqual((got["state"], got["rect"][:2]), ("float", [r[0] + 6, 0]), "it did not move along the top row")
        self.assertFalse(re.search(r"[┌╭+]", a.line(top + 1)[3:]), "the layouts bar opened on the top row")
        a.move(x + 6, top + 5)                                   # out of the top rows, then back to the top edge
        a.move(a.w // 2, top + 2)
        a.move(a.w // 2, top)
        row = a.line(top + 1)
        x0 = next((i for i in range(a.w) if row[i:i + 1] in ("┌", "╭", "+") and i > 2), None)
        self.assertIsNotNone(x0, "back on the top edge after leaving the top rows: the layouts bar did not open")
        a.move(x0 + 3, top + 3)                                  # its first layout's left zone: a drop snaps there
        a.release(x0 + 3, top + 3)
        got = self.win(self.state(a), "settings")
        self.assertEqual((got["state"], got["rect"][:2]), ("dock", [0, 0]), "the drop on the layouts bar did not snap it")
        self.assertNotIn("Traceback", a.raw)

    def test_a_drag_from_lower_down_into_the_top_band_still_docks_there(self):
        a = self.start("top-band")
        a.key("?")
        st = self.state(a)
        top = st["ws"][0]
        x, y, _w, _h = self.screen(st, self.win(st, "help")["rect"])
        a.drag((x + 4, y), (x + 6, y + 4), (x + 8, top + 8), (a.w // 2, top + 4), (a.w // 2, top + 2))
        st = self.state(a)
        self.assertIn("help", self.win(st, "session")["members"], f"not docked into the top band: {st['windows']}")
        self.assertNotIn("Traceback", a.raw)

    def test_the_tree_docked_on_the_top_band_has_one_line_under_it(self):
        a = self.start("tree-top", view="tree")
        st = self.state(a)
        top = st["ws"][0]
        at = a.find("Process tree", top, top + 1)
        a.drag((at[0] + 2, top), (at[0] + 5, top + 1), (a.w // 2, top + 2), (a.w // 2, top + 1))
        st = self.state(a)
        tree = next(p for p in st["panes"] if p["pane"] == "tree")
        self.assertEqual((tree["rect"][0], tree["rect"][1], tree["rect"][2]), (0, 0, a.w), f"not on the top band: {tree}")
        under = tree["rect"][1] + tree["rect"][3] - 1 + top     # the line under the tree: the boxes' top line
        self.assertIn("main session", a.line(under), "the boxes' names are not on the line under the tree")
        plain = [r for r in range(top + 1, a.h - 3) if re.fullmatch(r"├─+┤", a.line(r))]
        self.assertEqual(plain, [], "a second line under the tree, over the boxes")
        self.assertNotIn("Traceback", a.raw)

    def test_the_groups_close_mark_closes_the_member_with_the_keys_never_the_session_window(self):
        a = self.start("group-x", view="tree")
        a.key("esc")                                             # the boxes have the keys, the tree docked beside them
        a.click(*a.button(SESSION_TITLE, "close"))
        st = self.state(a)
        self.assertEqual(self.win(st, "session")["members"], ["tree"], "the group's X closed something")
        self.assertIn("the session window stays: q quits", a.text(), "no word on why nothing closed")
        a.key("?", "W", "d", "esc")                              # help docked into the group, with the keys
        st = self.state(a)
        self.assertIn("help", self.win(st, "session")["members"], f"help did not dock: {st['windows']}")
        a.click(*a.button(SESSION_TITLE, "close"))
        st = self.state(a)
        self.assertEqual((self.win(st, "session")["members"], a.frame(" help ")), (["tree"], None),
                         "the group's X did not close help, the member with the keys")
        self.assertNotIn("Traceback", a.raw)

    def test_w_then_arrows_move_a_window_a_step_each_its_own_undo(self):
        a = self.start("w-arrows")
        a.click(*a.find(A1, 2))
        time.sleep(.5)
        a.key("W", "u", "esc")                                   # a box pulled out: a window of its own
        wid = f"session/{A1}"
        was = self.win(self.state(a), wid)["rect"]
        a.key("W", "left")
        self.assertEqual(self.win(self.state(a), wid)["rect"][:2], [was[0] - 2, was[1]], "← did not move it 2 columns")
        a.key("down")
        self.assertEqual(self.win(self.state(a), wid)["rect"][:2], [was[0] - 2, was[1] + 1], "↓ did not move it a row")
        self.assertIn("a layouts", a.line(a.h - 2), "window mode did not stay on")
        a.key("z")
        self.assertEqual(self.win(self.state(a), wid)["rect"][:2], [was[0] - 2, was[1]], "z did not undo one step")
        a.key("esc", "?")                                        # a floating dialog's key moves are undone too
        was = self.win(self.state(a), "help")["rect"]
        a.key("W", "right")
        self.assertEqual(self.win(self.state(a), "help")["rect"][:2], [was[0] + 2, was[1]], "→ did not move help")
        a.key("z")
        self.assertEqual(self.win(self.state(a), "help")["rect"][:2], was[:2], "W z did not undo help's move")
        a.key("esc")
        self.assertNotIn("Traceback", a.raw)


if __name__ == "__main__":
    unittest.main()
