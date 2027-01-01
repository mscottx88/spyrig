"""The explorer's plays (explorer.py) as tests: random play that must break no rule but the known ones, and each defect it
found, by its shortest steps, in memory and in the real app in a real terminal, recorded (explorer_terminal.py).

FIXED: each defect it found, by its shortest steps, which must break nothing from then on. DEFECTS: those not fixed yet;
each must still fail, so the suite stays green and the defect stays tracked, and one that passes is moved to FIXED."""
import sys, tempfile, unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import explorer
from pty_app import AGENTS

A, B, _C = AGENTS
ESC, UNDO = "Esc takes a drag back", "W z takes back the last arrangement"
KEYS, SHOWS = "the window with the keys is on the screen", "a window chosen in the window list shows"
LANDS, LISTED = "a drop lands where the preview showed", "every process's box is in the window list"
NEVER = "the app never fails"
ONCE = "a window is there once"
RESTORE = "minimize then restore puts a window back"
CRASH = [("open", "waits"), ("win", "m"), ("open", "info"), ("win", "s"), ("drag", "info", ("edge", "BL"))]

# name: (what is wrong, the rule it breaks, the size, the steps in memory, the steps in the terminal or None)
FIXED = {
    "crash-info-stacked": ("info stacked with the session's window, its title dragged: the app dies", NEVER, (160, 45), CRASH, CRASH),
    "esc-after-top": ("a box dragged to the top edge comes out for good: Esc does not put it back", ESC, (160, 45),
                      [("drag_esc", "a1", ("edge", "TL"))], [("drag_esc", A, ("edge", "TL"))]),
    "undo-after-top": ("a box dropped on a top corner: W z leaves it out", UNDO, (160, 45),
                       [("law", "undo", ("drag", "a1", ("edge", "TR")))], [("law", "undo", ("drag", A, ("edge", "TR")))]),
    "undo-undock": ("a line moved, then a box undocked: W z puts the box in another place", UNDO, (160, 45),
                    [("resize", "b3", "right", -9), ("law", "undo", ("win", "u"))], None),
    "keys-on-minimized": ("a pulled-out box minimized: the keys stay on it, on nothing that shows", KEYS, (78, 24),
                          [("win", "u"), ("win", "m")], [("drag", B, ("edge", "R")), ("win", "m")]),
    "list-behind-process": ("a box chosen in the window list stays behind a maximized process window", SHOWS, (78, 24),
                            [("key", "enter"), ("show", "b1")], [("key", "enter"), ("show", B)]),
    "list-behind-stack": ("a box chosen in the window list stays behind the tab stacked on its window", SHOWS, (78, 24),
                          [("open", "settings"), ("win", "s"), ("show", "a4")], [("open", "settings"), ("win", "s"), ("show", B)]),
    "stacked-box-unlisted": ("a pulled-out box stacked with the session's window is not in the window list", LISTED, (160, 45),
                             [("win", "u"), ("click", "main"), ("win", "s")],
                             [("drag", B, ("edge", "R")), ("click", "main"), ("win", "s")]),
    "drop-elsewhere": ("a box dropped on another's title: half as wide as the preview, beside a box from another page", LANDS,
                       (120, 36), [("drag", "a1", ("title", "main"))], None),
    "phantom-put-back": ("the only box pulled out, docked back into its container, pulled out again: there twice", ONCE,
                         (152, 73, "main"),
                         [("win", "u"), ("win", "d"), ("button", "session", "max"), ("drag", "main", ("mid",)), ("win", "u")], None),
    "phantom-key-in-drag": ("a key that docks the window, pressed while it is dragged: there twice", ONCE,
                            (100, 30, "main"),
                            [("key", "enter"), ("drag_key", "proc:abcdefgh-x:main", ("mid",), ("W", "d"))], None),
    "undo-tile-crowded": ("many windows docked and floating, W t then W z: the boxes stand in other places", UNDO,
           (160, 45),
           [("law", "twice", "x"), ("open", "layouts"), ("resize", "main", "bottom", 20), ("open", "timeline"),
            ("drag", "b1", ("band", "main", "bottom")), ("show", "a4"), ("win", "d"), ("win", "d"),
            ("win", "v"), ("open", "info"), ("drag", "b3", ("mid",)), ("law", "undo", ("win", "t"))], None),
    "undo-minimize-pages": ("a box docked beside the boxes, minimized, W z: the boxes are paged anew", UNDO, (120, 36),
           [("win", "c"), ("drag", "a3", ("edge", "BL")), ("drag", "session/a3", ("mid",)), ("law", "undo", ("win", "m"))], None),
    "esc-session-small": ("a small session window with a docked box, dragged and Esc: its boxes are paged anew", ESC,
           (120, 36),
           [("drag", "a2", ("band", "a1", "top")), ("drag_esc", "a1", ("edge", "TR")), ("win", "C"),
            ("drag", "session/a2", ("band", "finished", "top")), ("drag_esc", "session", ("mid",))], None),
    "restore-docked-top": ("a box docked above the others, minimized and restored: the boxes are paged anew", RESTORE,
           (78, 24),
           [("drag", "a3", ("edge", "BL")), ("win", "d"), ("drag", "session/a3", ("title", "a1")),
            ("law", "minimize")], None),
    "list-no-room": ("a docked box its small window has no room for, chosen in the window list: not shown", SHOWS,
           (78, 24),
           [("drag", "a4", ("edge", "BR")), ("drag", "session/a4", ("band", "b2", "left")),
            ("drag", "session", ("edge", "TL")), ("show", "session/a4")], None),
    "tile-with-tree": ("the tree on, a box docked at the edge, a dialog open, W t then W z: the boxes are narrower", UNDO, (120, 36),
           [("drag", "a2", ("band", "a3", "left")), ("key", "v"), ("drag", "a3", ("edge", "L")), ("open", "help"),
            ("law", "undo", ("win", "t"))], None),
    "undo-box-beside-dialog": ("a dialog docked under the boxes, a box moved, W z: one box fewer on the page", UNDO, (78, 24),
           [("open", "waits"), ("drag", "waits", ("band", "a4", "bottom")), ("show", "b1"),
            ("law", "undo", ("drag", "b1", ("band", "b2", "bottom")))], None),
    "undo-dock-beside-group": ("a window docked into the session's window, a box moved to its left: W z puts the boxes in other places", UNDO,
           (160, 45),
           [("drag", "b2", ("title", "a3")), ("win", "right"), ("open", "overview"),
            ("drag", "overview", ("mid",)), ("drag_esc", "main", ("edge", "R")),
            ("law", "undo", ("win", "ctrl_left"))], None),
    # (the whole group lands where the frost showed it: the rule measured the box alone)
    "drop-group-on-title": ("a box with a docked dialog dropped on a title: the frost is the group's", LANDS,
           (78, 24),
           [("open", "settings"), ("drag", "session", ("mid",)), ("drag", "a1", ("mid",)),
            ("drag", "settings", ("band", "session/a1", "right")), ("show", "main"),
            ("drag", "session", ("edge", "L")), ("drag_esc", "b1", ("band", "b2", "bottom")), ("win", "c"),
            ("key", "ctrl_up"), ("law", "undo", ("drag", "session/a1", ("title", "b1")))], None),
    "drop-beside-shrunk": ("the session's window dropped on a half-wide dialog's right: narrower than the preview", LANDS, (78, 24),
           [("open", "overview"), ("key", "ctrl_left"), ("drag", "session", ("band", "overview", "right"))], None),
    "info-over-stack": ("a dialog stacked with the session's window, info opened and closed: the other tab is in front",
           "a dialog opened and closed changes nothing else", (120, 36),
           [("open", "help"), ("win", "s"), ("law", "dialog", "info")],
           [("open", "help"), ("win", "s"), ("law", "dialog", "info")]),
    "finished-behind-process": ("a process window in the boxes' place, the finished agents chosen in the window list: not shown", SHOWS,
           (160, 45), [("win", "c"), ("key", "v"), ("key", "enter"), ("show", "finished")],
           [("win", "c"), ("key", "v"), ("key", "enter"), ("show", "finished")]),
    "undo-details-out": ("info's details in a window of their own, a box pulled out, W z: they are back in info", UNDO, (120, 36),
           [("show", "a4"), ("open", "info"), ("win", "right"), ("win", "o"), ("key", "ctrl_left"),
            ("key", "ctrl_right"), ("drag", "info:details", ("mid",)), ("law", "undo", ("drag", "a3", ("mid",)))], None),
    "undo-minimized-stack": ("a minimized stack, the session's window moved, W z: the stack comes back", UNDO, (120, 36),
           [("drag", "a3", ("band", "b2", "bottom")), ("drag_esc", "a2", ("mid",)), ("win", "m"), ("open", "layouts"),
            ("win", "s"), ("win", "m"), ("show", "main"), ("law", "undo", ("win", "left"))], None),
    "stack-name-dragged": ("the name on a stack's title line dragged: another window of the stack goes", LANDS, (78, 24),
           [("drag", "session", ("edge", "BL")), ("show", "main"), ("drag", "main", ("mid",)), ("open", "info"),
            ("drag", "info", ("mid",)), ("law", "undo", ("drag", "info", ("edge", "L")))], None),
    "stack-front-under": ("the session's window dragged out of a stack to an edge: under what it was stacked with", KEYS, (120, 36),
           [("drag", "b1", ("edge", "R")), ("drag_esc", "b2", ("edge", "L")), ("win", "s"), ("drag", "session", ("edge", "R"))],
           None),
    "details-alone-dragged": ("a process's details alone in its window, dragged by their name: nothing moves",
           "a window carried to a frame edge shows its docking preview", (78, 24),
           [("show", "b3"), ("drag_key", "b3", ("edge", "BR"), ("enter",)), ("win", "o"),
            ("drag", "proc:abcdefgh-x:b3/list", ("band", "proc:abcdefgh-x:b3/detail", "bottom")),
            ("law", "edge", "proc:abcdefgh-x:b3/detail", "L")], None),
    "esc-to-minimized": ("the session's window minimized, Esc in a docked dialog: the keys go to what is not on screen", KEYS,
           (120, 36), [("win", "m"), ("open", "keysets"), ("drag", "keysets", ("edge", "BR")), ("key", "esc")],
           [("win", "m"), ("open", "keysets"), ("drag", "keysets", ("edge", "BR")), ("key", "esc")]),
}
DEFECTS: dict = {}

# What random play may still break while DEFECTS is open: these depend on the order of play
OPEN: set = set()


class Explorer(unittest.TestCase):
    maxDiff = None

    def test_random_play_breaks_no_rule_but_the_known_ones(self):
        known = OPEN             # (not every rule of DEFECTS: these seeds break none of the others)
        for seed in range(60):
            got = explorer.explore(seed, 20)
            if got is not None and got[2].rule not in known and not any(got[2].rule.startswith(k + " (") for k in known):
                size, acts, b = got
                self.fail(f"{b}\nseed {seed} {size}: {explorer.shrink(size, acts, b.rule) or acts}")

    def test_each_known_defect_is_still_there_in_memory(self):
        for name, (what, rule, size, acts, _t) in DEFECTS.items():
            with self.subTest(name):
                b = explorer.play(size, acts)
                self.assertIsNotNone(b, f"fixed: move it to FIXED ({what})")
                self.assertTrue(b.rule.startswith(rule), b)

    def test_what_was_fixed_stays_fixed(self):
        for name, (what, _rule, size, acts, _t) in FIXED.items():
            with self.subTest(name):
                self.assertIsNone(explorer.play(size, acts), what)


@unittest.skipUnless(sys.platform.startswith("linux"), "needs a pseudo-terminal and /proc")
class InTheTerminal(unittest.TestCase):

    def replays(self, cases):
        from explorer_terminal import replay
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with ThreadPoolExecutor(4) as pool:
            return dict(zip(cases, pool.map(lambda n: replay(cases[n][2], cases[n][4], tmp.name, n), cases)))

    def test_each_known_defect_is_still_there_and_recorded(self):
        import cast_tools
        cases = {n: c for n, c in DEFECTS.items() if c[4] is not None}
        for name, (b, cast) in self.replays(cases).items():
            what, rule = cases[name][:2]
            with self.subTest(name):
                self.assertIsNotNone(b, f"fixed: move it to FIXED ({what})")
                self.assertEqual(b.rule, rule, b)
                events = cast_tools.load(cast)[2]                       # the recording has the input and the screen
                self.assertTrue({"i", "o"} <= {e[1] for e in events}, name)

    def test_what_was_fixed_stays_fixed(self):
        cases = {n: c for n, c in FIXED.items() if c[4] is not None}
        for name, (b, _cast) in self.replays(cases).items():
            with self.subTest(name):
                self.assertIsNone(b, cases[name][0])

    def test_a_plain_play_breaks_nothing(self):
        acts = [("law", "edge", A, "L"), ("law", "dialog", "help"), ("law", "undo", ("win", "u")), ("law", "reset")]
        b, _cast = self.replays({"plain": (None, None, (160, 45), None, acts)})["plain"]
        self.assertIsNone(b)


if __name__ == "__main__":
    unittest.main()
