"""Saved layouts in the real app in a real terminal, across its runs: quit and started again on the same settings, on
another session, and with a process of the layout gone. Judged from the window state the app writes (SPYRIG_STATE) and
from the screen, with the contract proof's helpers; the proof's C15 takes saving, choosing, renaming, copying and deleting for
every kind of window."""
import json, re, sys, time, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pty_app import App, Disk, sid
import contract_proof as cp

QUIET = {"icons": "symbols", "motion": "off", "mouse_focus": False, "active_only": False, "tree_sidebar": True}


@unittest.skipUnless(sys.platform.startswith("linux"), "needs a pseudo-terminal and /proc")
class Journeys(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.disk = Disk()
        self.addCleanup(self.disk.close)
        self.settings = Path(self.disk.root) / "settings.json"
        self.settings.write_text(json.dumps(QUIET))

    def start(self, w=160, h=45, theme="phosphor") -> cp.Cell:
        """A run on the settings of the runs before it."""
        self.settings.write_text(json.dumps({**json.loads(self.settings.read_text()), "theme": theme}))
        path = Path(self.disk.root) / "state.json"
        path.unlink(missing_ok=True)
        a = App(self.disk, w, h, env={"SPYRIG_STATE": str(path), "SPYRIG_PREFS": str(self.settings)})
        self.addCleanup(a.close)
        return cp.Cell(a, cp.BY_LABEL["session window"], str(path))

    def quit(self, c):
        c.a.click(*cp.frame_button(c.a, 2))
        self.assertTrue(c.a.ended(8), "the frame's ✕ did not quit")
        self.assertNotIn("Traceback", c.a.raw)

    def dock(self, c, side):
        """The window with the keys docked at a side of the frame."""
        c.a.key("W", f"ctrl_{side}", "esc")
        if "a layouts" in c.a.line(c.a.h - 2):   # (that Esc closed the offer to fill beside it: window mode is still on)
            c.a.key("esc")

    def save(self, c, name):
        cp.win_menu(c.a, "Save the layout as…")
        c.a.key(*name, "enter", "esc")

    def names(self, c) -> list:
        got = list(cp.layouts_list(c, "mouse"))
        c.a.key("esc")
        return got

    def arrange(self, c):
        """The tree moved to the right, and a box pulled out and moved."""
        a = c.a
        a.click(*c.grab(wid="tree", name="Process tree"))
        self.dock(c, "right")
        for _ in range(2):   # (the first click gives its window the keys, the second chooses the box: no double-click)
            a.click(*c.grab(wid=cp.A1, name=cp.A1))
            time.sleep(.5)
        a.key("W", "u", "right", "right", "down", "esc")
        self.assertIsNotNone(c.rect(wid=f"session/{cp.A1}"), "the box was not pulled out")

    def test_a_layout_is_there_after_a_restart_with_every_window_where_it_was(self):
        """The tree moved, a box pulled out, saved as "review", W r, a restart, "review" chosen; W r still gives the
        default layout with it in use, and it stays listed."""
        for w, h, theme in ((160, 45, "terminal"), (78, 24, "phosphor")):
            with self.subTest(size=(w, h), theme=theme):
                Path(self.settings).with_suffix(".layouts.json").unlink(missing_ok=True)
                self.settings.write_text(json.dumps(QUIET))
                c = self.start(w, h, theme)
                default = cp.placed(c.st())
                self.assertEqual(self.names(c), ["Default"])                   # (a fresh start)
                self.arrange(c)
                was = cp.placed(c.st())
                self.assertNotEqual(was, default)
                self.save(c, "review")
                c.a.key("W", "r", "esc")
                self.assertEqual(cp.placed(c.st()), default)
                self.quit(c)
                c = self.start(w, h, theme)
                self.assertEqual(cp.placed(c.st()), default)
                self.assertEqual(self.names(c), ["Default", "review"])
                cp.switch(c, "mouse", "review")
                self.assertEqual(cp.placed(c.st()), was)
                c.a.key("W", "r", "esc")
                self.assertEqual(cp.placed(c.st()), default)
                self.assertEqual(self.names(c), ["Default", "review"])
                self.quit(c)

    def test_a_process_that_ended_is_skipped_and_an_open_dialog_stays_without_a_message(self):
        c = self.start()
        a = c.a
        a.click(*c.grab(wid=cp.A3, name=cp.A3))
        time.sleep(.5)
        a.key("enter")                                                         # its process window, beside the tree
        wid = cp.PROC + cp.A3
        self.assertIsNotNone(c.rect(wid=wid))
        a.click(*c.grab(wid="tree", name="Process tree"))
        self.dock(c, "right")
        self.assertIsNotNone(c.rect(wid=wid))
        self.save(c, "review")
        tree = c.rect(wid="tree")
        a.key("W", "r", "esc")
        self.quit(c)
        for f in self.disk.agents[-1:]:
            f.unlink()
        (self.disk.session / "tasks" / f"{cp.A3}.output").unlink()
        self.disk.agents = self.disk.agents[:-1]
        c = self.start()
        c.a.key("?")
        c.a.key("W", "left", "left", "esc")
        there = c.rect(wid="help")
        self.assertIsNotNone(there)
        time.sleep(5)                                                          # (at the edge already: said, then gone)
        cp.switch(c, "menu", "review")
        for _ in range(20):                                                    # (a busy machine: until the menu is gone)
            if not any("Window mode" in r for r in c.a.rows()):
                break
            c.a.pump(.2)
        c.a.settle()
        shown = [re.sub("─+", "─", re.sub(r"\d+", "#", r)) for r in c.a.rows()[:-1]]
        st = c.st()
        self.assertEqual(c.rect(st, "help"), there)
        self.assertIsNone(c.rect(st, wid))
        self.assertEqual(c.rect(st, "tree"), tree)
        time.sleep(5)                                                          # (a message would have faded by now)
        c.a.settle()
        self.assertEqual([re.sub("─+", "─", re.sub(r"\d+", "#", r)) for r in c.a.rows()[:-1]], shown, "a message showed")
        self.assertNotIn("Traceback", c.a.raw)

    def test_a_layout_saved_in_one_session_is_in_every_other(self):
        self.settings.write_text(json.dumps({**QUIET, "tree_sidebar": False}))   # (the session's window has the keys)
        c = self.start()
        self.dock(c, "left")
        was = c.rect(wid="session")
        self.save(c, "review")
        c.a.key("W", "r", "esc")
        self.assertNotEqual(c.rect(wid="session"), was)
        self.disk.session = self.disk.session.parent / sid(1)                  # the next run's session
        self.quit(c)
        c = self.start()
        self.assertTrue(c.a.find("prompt of session 1"))
        self.assertEqual(self.names(c), ["Default", "review"])
        cp.switch(c, "menu", "review")
        self.assertEqual(c.rect(wid="session"), was)


if __name__ == "__main__":
    unittest.main()
