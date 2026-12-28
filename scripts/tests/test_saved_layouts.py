"""Redesign phase 4: one saved layout for the one workspace. `a.windows` (prefs.SAVED_WINDOWS) holds the boxes ("grid"), the
sidebar's width ("sidebar"), the split a new process window opens with ("zoom") and the docked dialogs ("group"); no entry
is a view's. Every shape a prefs.json can hold from an older version (S1-S9 of the phase 4 design) is pinned here: what
load_prefs keeps, what a dashboard started on it draws at 160x45 and 78x24, and what the next save writes. These pin
behavior that did not change: they pass on the version before phase 4 too. Every test writes to a temporary prefs path
only."""
import argparse, copy, json, sys, tempfile, unittest, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_motion import busy_dash
from test_mouse import draw

# What 9248fe6 saved for the busy fixture after its boxes were arranged in rows (main grown) and b3 closed, the sidebar
# widened, a process window's split moved (the listing shorter) and help docked into the session's window.
GRID = {"closed": ["b3"], "panes": {"closed": [], "collapsed": [], "max": None,
                                     "panes": ["a1", "a2", "a3", "b1", "b2", "deploys", "finished", "main"],
                                     "trees": {"all": {"col": [
                                         {"row": [{"pane": "main", "w": 1.1320754716981132}, {"pane": "b1", "w": 0.8679245283018868}], "w": 1.0},
                                         {"row": [{"pane": "b2", "w": 1.0}, {"pane": "a1", "w": 1.0}], "w": 1.0},
                                         {"row": [{"pane": "a2", "w": 1.0}, {"pane": "a3", "w": 1.0}], "w": 1.0},
                                         {"row": [{"pane": "finished", "w": 1.0}, {"pane": "deploys", "w": 1.0}], "w": 1.0}],
                                         "w": 1.0}}}}
GROUP = {"dialogs": ["help"], "panes": {"closed": [], "collapsed": [], "max": None, "panes": ["help", "session"],
                                        "trees": {"g": {"row": [{"pane": "session", "w": 1.3333333333333333},
                                                                {"pane": "help", "w": 0.6666666666666666}], "w": 1.0}}}}
SIDEBAR = {"panes": {"closed": [], "collapsed": [], "max": None, "panes": ["boxes", "tree"],
                     "trees": {"all": {"row": [{"pane": "tree", "w": 1.2075471698113207},
                                               {"pane": "boxes", "w": 2.7924528301886795}], "w": 1.0}}}}
ZOOM = {"panes": {"closed": [], "collapsed": [], "max": None, "panes": ["zoom:detail", "zoom:list"],
                  "trees": {"wide": {"col": [{"pane": "zoom:list", "w": 8.64864864864865},
                                             {"pane": "zoom:detail", "w": 11.35135135135135}], "w": 1.0}}}}
NOW = {"grid": GRID, "group": GROUP, "sidebar": SIDEBAR, "zoom": ZOOM}   # the shape written since phase 3 step 3.5
# the tree view's own layout (2285214 to phase 3 step 3.4): dropped on load since 3.5
TREE = {"panes": {"closed": [], "collapsed": [], "max": None, "panes": ["tree", "tree:box", "tree:text"],
                  "trees": {"wide": {"row": [{"pane": "tree", "w": 1.0}, {"col": [{"pane": "tree:box", "w": 1.0},
                                                                                {"pane": "tree:text", "w": 1.0}], "w": 2.0}],
                                     "w": 1.0}}}}
# floating windows, before the panes (the owner's early layouts file): only "closed" is still read
WINS = {"wins": [{"panes": ["main", "b1"], "on": "b1", "free": [100, 3, 40, 12]},
                 {"panes": ["picker"], "on": "picker", "dock": [0, 0, 1, 2]}], "closed": ["a1"], "seen": ["main", "b1", "b2"]}
OLDGRID = {"closed": ["b3"], "panes": {**{k: v for k, v in GRID["panes"].items() if k != "trees"},
                                        "tree": GRID["panes"]["trees"]["all"]}}   # the first panes' JSON: one tree for every width

SHAPES = {
    "S1": {"theme": "phosphor"},                                                          # nothing saved: the default
    "S2": {"windows": {"grid": WINS, "zoom": WINS}},                                      # before the panes
    "S3": {"windows": {"grid": GRID, "tree": TREE, "zoom": ZOOM}},                        # three views
    "S4": {"windows": {"grid": GRID, "tree": TREE, "zoom": ZOOM, "group": GROUP}},        # + docked dialogs
    "S5": {"windows": {**NOW, "tree": TREE}, "tree_sidebar": True},                       # + the sidebar (3.2-3.4)
    "S6": {"windows": NOW, "tree_sidebar": True},                                         # today's
    "S7": {"windows": {"grid": OLDGRID, "zoom": ZOOM}},                                   # the earliest panes' JSON
    "S8": {"view": "tree", "windows": {"grid": GRID, "tree": TREE, "zoom": ZOOM}},        # the whole file before 3.1
    "S9": {"windows": {"grid": "x", "zoom": {"panes": "x"}, "group": [], "other": {}}},   # malformed
}
# what load_prefs keeps of each
LOADED = {
    "S1": {"theme": "phosphor"},
    "S2": {"windows": {"grid": WINS, "zoom": WINS}},
    "S3": {"windows": {"grid": GRID, "zoom": ZOOM}},
    "S4": {"windows": {"grid": GRID, "zoom": ZOOM, "group": GROUP}},
    "S5": {"windows": NOW, "tree_sidebar": True},
    "S6": {"windows": NOW, "tree_sidebar": True},
    "S7": {"windows": {"grid": OLDGRID, "zoom": ZOOM}},
    "S8": {"windows": {"grid": GRID, "zoom": ZOOM}, "tree_sidebar": True},
    "S9": {"windows": {"zoom": {"panes": "x"}}},   # (a value that is a dict is kept as it is: its Grid JSON is read leniently)
}
# each shape draws the same as the shape it means today
SAME_AS = {"S2": {"windows": {"grid": {"closed": ["a1"]}}}, "S3": {"windows": {"grid": GRID, "zoom": ZOOM}},
           "S5": SHAPES["S6"], "S7": SHAPES["S3"], "S8": {"windows": {"grid": GRID, "zoom": ZOOM}, "tree_sidebar": True},
           "S9": SHAPES["S1"]}
CLOSED = {"S1": set(), "S2": {"a1"}, "S9": set()}   # the boxes each hides (the others: b3)
SIDEBAR_ON = {"S5", "S6", "S8"}
HELP_DOCKED = {"S4", "S5", "S6"}
SPLIT_SAVED = {"S3", "S4", "S5", "S6", "S7", "S8"}   # a process window opens with the saved split (the listing shorter)


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.prefs = Path(tmp.name) / "prefs.json"
        p = unittest.mock.patch.object(d, "PREFS", self.prefs)
        p.start()
        self.addCleanup(p.stop)

    def start(self, raw=None, size=(160, 45)):
        """A dashboard started as main() starts one, on `raw` written as prefs.json (None: what the file holds now): the
        file read by load_prefs, the settings filled by resolve_prefs (no flags), the sidebar from them; it remembers
        its settings (no --fresh). At its first frame."""
        if raw is not None:
            self.prefs.write_text(json.dumps(raw))
        a = argparse.Namespace(view=None)
        d.resolve_prefs(a, d.load_prefs(self.prefs))
        dash = busy_dash(motion="off")
        dash.open_state(d.sidebar_wanted(a))
        dash.a.windows = copy.deepcopy(a.windows)
        dash.a.remember, dash.a.once = True, False
        draw(dash, *size)
        return dash

    def raw(self) -> dict:
        return json.loads(self.prefs.read_text())

    def proc_split(self, dash, size=(160, 45)):
        """b2's process window opened maximized, as zoom opens it with no tree on screen (the keys on the boxes): the
        heights of its listing and its details. (With the tree on screen Enter shows it beside the tree,
        narrower: below 110 columns its split is the "narrow" one, which none of these files saved.)"""
        dash.side_focus = False
        dash.sel = "b2"
        dash.open_proc("b2")
        draw(dash, *size)
        wid = dash.front_proc()
        self.assertIsNotNone(wid)
        return dash._rects[f"{wid}/list"][3], dash._rects[f"{wid}/detail"][3]


class Shapes(Base):
    def test_each_shape_loads_as_it_did(self):
        for name, raw in SHAPES.items():
            with self.subTest(shape=name):
                self.prefs.write_text(json.dumps(raw))
                self.assertEqual(d.load_prefs(self.prefs), LOADED[name])

    def test_each_shape_draws_its_boxes_sidebar_and_docked_dialogs(self):
        for size in ((160, 45), (78, 24)):
            for name, raw in SHAPES.items():
                with self.subTest(shape=name, size=size):
                    dash = self.start(raw, size)
                    closed = CLOSED.get(name, {"b3"})
                    self.assertEqual(set(dash.order), set(dash._boxes) - closed)
                    self.assertTrue(closed.isdisjoint(dash._rects))
                    self.assertEqual(dash.sidebar, name in SIDEBAR_ON)
                    self.assertEqual("tree" in dash._rects, name in SIDEBAR_ON)
                    self.assertEqual(bool(dash.help), name in HELP_DOCKED)
                    if name in HELP_DOCKED:
                        self.assertEqual(dash.desk().host_of("help"), dash.DOC)
                    if name in SAME_AS:
                        self.assertEqual(dash._rects, self.start(SAME_AS[name], size)._rects)

    def test_the_saved_layouts_are_the_ones_drawn(self):
        """Not the defaults: the boxes as arranged, the sidebar as widened (S5 and S6, beside the same docked help; S8's
        old tree view width is not carried over: its sidebar is the default quarter)."""
        boxes = self.start({"windows": {"grid": {"closed": ["b3"]}}})._rects
        self.assertNotEqual(self.start(SHAPES["S3"])._rects, boxes)
        unmoved = {"windows": {"grid": GRID, "zoom": ZOOM, "group": GROUP}, "tree_sidebar": True}
        plain = self.start(unmoved)._rects["tree"]
        for name in ("S5", "S6"):
            self.assertGreater(self.start(SHAPES[name])._rects["tree"][2], plain[2])
        self.assertEqual(self.start(SHAPES["S8"])._rects["tree"][2], 160 // 4 + 1)   # (one cell more: the line it shares)

    def test_a_process_window_opens_with_the_split_saved(self):
        for name, raw in SHAPES.items():
            with self.subTest(shape=name):
                listing, details = self.proc_split(self.start(raw))
                if name in SPLIT_SAVED:
                    self.assertLess(listing, details)      # moved: the listing shorter
                else:
                    self.assertGreater(listing, details)   # the default: 11 to 9

    def test_the_next_save_writes_the_known_keys_only(self):
        for name, raw in SHAPES.items():
            with self.subTest(shape=name):
                dash = self.start(raw)
                dash.remember()                            # a setting saved: the layout as loaded
                got = self.raw()
                self.assertNotIn("view", got)
                self.assertIs(got["tree_sidebar"], name in SIDEBAR_ON)
                self.assertEqual(got["windows"], LOADED[name].get("windows", {}))
                dash.pane_op("close", "b1")                # the boxes' layout changed: "grid" is rewritten
                draw(dash)
                windows = self.raw()["windows"]
                self.assertLessEqual(set(windows), set(d.SAVED_WINDOWS))
                self.assertLessEqual(set(windows["grid"]), {"panes", "closed"})
                self.assertEqual(windows["grid"]["closed"][-1], "b1")
                self.assertEqual(set(windows["grid"]["closed"]), CLOSED.get(name, {"b3"}) | {"b1"})
                self.assertEqual({k: v for k, v in windows.items() if k != "grid"},
                                 {k: v for k, v in LOADED[name].get("windows", {}).items() if k != "grid"})


class Extras(Base):
    def test_a_file_written_now_has_the_keys_the_version_before_reads(self):
        """Downgrade: the same four keys as 9248fe6 wrote and reads, so going back loses nothing. (Now a
        fifth, "treewin", where the tree window is when not docked at the left: an older build drops it and docks the
        tree at the left, as design tree-drill 2.4 accepts; docked there, it is not written; and a sixth, "beside", the process
        windows beside the tree: an older build drops it and opens none.)"""
        self.assertEqual(set(d.SAVED_WINDOWS), {"grid", "zoom", "group", "sidebar", "treewin", "beside"})
        dash = self.start(SHAPES["S6"])
        dash.remember()
        self.assertEqual(self.raw()["windows"], NOW)       # read and written back as it was
        dash.pane_op("close", "b1")
        g = dash.desk().groups[dash.DOC]                   # the tree docked into the session's window
        self.assertTrue(g.grow("tree", "row", 4))
        dash.desk().remember()                             # (as its line's drag does: the next frame saves it)
        self.proc_split(dash)
        wid = dash.front_proc()
        self.assertTrue(dash.grid_of(wid).grow(f"{wid}/list", "col", 2))
        dash.panes_changed(owner=wid)
        draw(dash)
        windows = self.raw()["windows"]
        self.assertEqual(set(windows), set(d.SAVED_WINDOWS) - {"treewin", "beside"})
        for key in ("grid", "sidebar", "zoom"):
            self.assertNotEqual(windows[key], NOW[key])
        group = {k: v for k, v in windows["group"].items() if k != "procs"}   # (the process window open: saved in the
        self.assertEqual(group, GROUP)                    # group, where an older build ignores it; the tree's room is
        self.assertEqual(set(windows["group"]["procs"]), {wid})   # the session's: help's split as it was)
        self.assertEqual(d.load_prefs(self.prefs)["windows"], windows)

    def test_a_torn_off_box_taken_back_is_home_after_a_restart(self):
        """A torn-off box taken back is not saved as pulled out: torn off, W z, a restart: no part window, the box
        home."""
        dash = self.start(SHAPES["S1"])
        dash.sel = "b2"
        self.assertTrue(dash.tear_off("b2", ("float",), (20, 6, 60, 14), dash.pane_undo()))
        draw(dash)
        self.assertIsNotNone(dash.part_window("b2"))
        for k in ("W", "z", "esc"):
            dash.key(k)
            draw(dash)
        self.assertIsNone(dash.part_window("b2"))
        again = self.start()
        self.assertEqual(again.__dict__.get("_parts") or {}, {})
        self.assertIsNone(again.part_window("b2"))
        self.assertIn("b2", again.order)
        self.assertIn("b2", again._rects)
        self.assertNotIn("b2", again.shut())


if __name__ == "__main__":
    unittest.main()
