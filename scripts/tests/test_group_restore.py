"""A minimized group comes back whole (window contract G3, E02-REQ-10): with the process tree shown and a process
window beside it (standing in for the boxes), W m minimizes the session window's group, and a click on any of the
group's entries in the window list brings back every member, the process window included. In a real pty."""
import json, os, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pty_app import AGENTS, App, Disk, sid

PROC = f"proc:{sid(0)}:main"   # the main session's process window


@unittest.skipUnless(sys.platform.startswith("linux"), "needs a pseudo-terminal and /proc")
class GroupRestore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.disk = Disk()

    @classmethod
    def tearDownClass(cls):
        cls.disk.close()

    def state(self, a, path):
        a.settle()
        return json.loads(Path(path).read_text())

    def members(self, st):
        return next(w["members"] for w in st["windows"] if w["on"] == "session")

    def entry(self, a, name, last=False):
        """A cell on an entry of the window list: the first one showing `name`, or the last."""
        row = a.line(a.h - 3)
        i = row.rfind(name) if last else row.find(name)
        self.assertGreaterEqual(i, 0, f"no {name} in the window list: {row}")
        return a.column(a.h - 3, i) + 1, a.h - 3

    def test_any_entry_of_a_minimized_group_brings_it_back_whole(self):
        for name, last in (("main session", False), (AGENTS[1][:6], False), ("Process tree", False), ("main session", True)):
            with self.subTest(entry=name, last=last):
                path = os.path.join(self.disk.root, f"state-{name[:4]}-{last}.json")
                a = App(self.disk, 160, 45, view="tree", env={"SPYRIG_STATE": path})
                try:
                    a.key("enter")                                   # main's window, beside the tree
                    self.assertEqual(self.members(self.state(a, path)), ["tree", PROC])
                    a.key("W", "m", "esc")
                    st = self.state(a, path)
                    self.assertEqual(next(w["state"] for w in st["windows"] if w["on"] == "session"), "min")
                    a.click(*self.entry(a, name, last))
                    st = self.state(a, path)
                    win = next(w for w in st["windows"] if w["on"] == "session")
                    self.assertEqual((win["state"], win["members"]), ("auto", ["tree", PROC]),
                                     f"restored by {name!r}: {st['windows']}")
                    self.assertNotIn("Traceback", a.raw)
                finally:
                    a.close()


if __name__ == "__main__":
    unittest.main()
