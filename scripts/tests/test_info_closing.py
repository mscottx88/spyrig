"""Closing info's parts (story 2.4, Decision 3), in a real pty: closing info's task list (its ✕ or W w) closes info,
its details with it; closing the details closes only them, info staying open with its list, and the window list
marks them closed (✕); a click there brings them back docked under info."""
import json, os, sys, time, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pty_app import App
from contract_proof import RowsDisk

DETAILS = "info:details"


@unittest.skipUnless(sys.platform.startswith("linux"), "needs a pseudo-terminal and /proc")
class InfoClosing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.disk = RowsDisk()   # (a background command: info lists a task, so its details show)

    @classmethod
    def tearDownClass(cls):
        cls.disk.close()

    def start(self, name):
        self.path = os.path.join(self.disk.root, f"state-{name}.json")
        a = App(self.disk, 160, 45, env={"SPYRIG_STATE": self.path})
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

    def info_win(self, a):
        return next((w for w in self.state(a)["windows"] if w["on"] == "info"), None)

    def open_info(self, a):
        a.key("i")
        self.assertTrue(a.until(lambda: (self.info_win(a) or {}).get("members") == [DETAILS], 3),
                        f"info did not open with its details docked under it: {self.state(a)['windows']}")

    def test_closing_the_task_list_closes_info_and_its_details(self):
        a = self.start("list-x")
        for how in ("close mark", "W w"):
            with self.subTest(how=how):
                self.open_info(a)
                if how == "close mark":
                    a.click(*a.button(" info ", "close"))
                else:
                    a.key("W", "w", "esc")                # (the list has the keys, as info opens)
                self.assertTrue(a.until(lambda: self.info_win(a) is None, 3), f"{how}: info is still open")
                self.assertIsNone(a.frame(" details "), f"{how}: its details stayed")
        self.assertNotIn("Traceback", a.raw)

    def test_closing_the_details_leaves_info_and_the_window_list_brings_them_back(self):
        a = self.start("details-x")
        self.open_info(a)
        a.click(*a.button(" details ", "close"))          # (their ✕ alone on their label's line)
        self.assertTrue(a.until(lambda: (self.info_win(a) or {}).get("members") == [], 3),
                        f"the details did not close alone: {self.state(a)['windows']}")
        self.assertTrue(a.frame(" info "), "info closed with its details")
        self.assertIsNone(a.frame(" details "), "the details still show")
        row = a.line(a.h - 3)
        at = row.find("details")
        self.assertGreater(at, 0, f"the details are not in the window list: {row!r}")
        self.assertIn("✕", row[max(0, at - 3):at], f"the window list does not mark them closed: {row!r}")
        a.click(at + 1, a.h - 3)
        self.assertTrue(a.until(lambda: (self.info_win(a) or {}).get("members") == [DETAILS], 3),
                        f"the window list did not bring them back docked under info: {self.state(a)['windows']}")
        self.assertTrue(a.frame(" details "), "the details do not show again")
        self.assertNotIn("Traceback", a.raw)


if __name__ == "__main__":
    unittest.main()
