"""Saved layouts (L, Window > Saved layouts): the windows' places, sizes and states kept under a name and put back, the
list's own keys, and the file they are in. Every test writes to a temporary folder only."""
import json, sys, unittest, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from spyrig import dash_layouts, named
from spyrig.keyboard import TEXT_ENTRY, Typed
from test_saved_group import Base
from test_mouse import draw


def where(dash) -> dict:
    """Everything that is on screen: each window back to front with its state, place, tabs and members, each pane's
    cells, the closed boxes and the tree."""
    desk = dash.desk()
    wins = [(tuple(w.tabs), w.on, sorted(w.docked), w.state, tuple(w.rect)) for w in desk.view if w.on != "layouts"]
    wins = sorted(w for w in wins if w[3] == "dock") + [w for w in wins if w[3] != "dock"]   # (side by side: no order)
    small = sorted((tuple(w.tabs), sorted(w.docked)) for w in desk.minimized)
    return {"wins": wins, "min": small, "rects": {k: tuple(v) for k, v in dash._rects.items() if k != "layouts"},
            "shut": sorted(dash.shut()), "tree": bool(dash.sidebar), "stands": dict(desk.stands)}


class LayoutBase(Base):
    def setUp(self):
        super().setUp()
        self.addCleanup(TEXT_ENTRY.clear)

    def type(self, dash, text):
        for ch in text:
            dash.key(Typed(ch))
        draw(dash)

    def save(self, dash, name):
        dash.layout_save_as(); draw(dash)
        self.type(dash, name)
        self.keys(dash, "enter", "esc")
        self.assertIsNone(dash.layouts)

    def use(self, dash, name):
        """Chosen in the list; from a dialog with the keys, whose key L is not, in the Window menu."""
        if dash.overlay_name() is None:
            self.keys(dash, "L")
            dash.layouts["i"] = dash.layouts["names"].index(name)
            self.keys(dash, "enter")
        else:
            next(i for i in dash.layout_items() if getattr(i, "label", "") == name).action()
            draw(dash)
        draw(dash)

    def dock_help(self, dash):
        dash.focus_pane(dash.DOC); draw(dash)
        super().dock_help(dash)

    def file(self):
        p = self.dir / "prefs.layouts.json"
        return json.loads(p.read_text())["layouts"] if p.exists() else {}


def tree_right(t, dash):
    dash.desk().move_member("tree", None, "right"); draw(dash)


def box_out(t, dash):
    dash.focus_pane("b2"); draw(dash)
    t.keys(dash, "W", "u", "left", "left", "down", "esc")
    t.assertIsNotNone(dash.part_window("b2"))


def dialogs(t, dash):
    t.dock_help(dash)
    t.keys(dash, "i")                       # info floating, moved and sized, its details in it
    dash.desk().move(-6, 2, "info"); dash.desk().resize(-20, -4, "info"); draw(dash)


def edges(t, dash):
    t.keys(dash, "w", "W")
    dash.window_arrow("ctrl_right"); draw(dash)
    t.keys(dash, "esc", "esc")               # (the offer to fill the other side, then window mode)


def stacked(t, dash):
    t.keys(dash, "w", "H", "W", "s", "esc")


def minimized(t, dash):
    t.keys(dash, "H", "W", "m", "esc")


def cascade(t, dash):
    t.keys(dash, "w", "m", "W", "C", "esc")


def tiled(t, dash):
    t.keys(dash, "w", "m", "W", "t", "esc")


def closed_and_moved(t, dash):
    dash.pane_op("close", "b1"); draw(dash)
    g = dash.doc_grid()
    g.dock("b2", None, "left"); dash.panes_changed(); draw(dash)


def process(t, dash):
    dash.open_proc("b2", place=None); draw(dash)
    dash.desk().move(4, 2, dash.proc_wid("b2")); draw(dash)


def process_apart(t, dash):
    process(t, dash)
    wid = dash.proc_wid("b2")
    dash.focus_pane(f"{wid}/detail"); draw(dash)
    t.assertEqual(dash.undock(f"{wid}/detail"), "undocked"); draw(dash)


def beside(t, dash):
    dash.drill("b2"); draw(dash)
    t.assertIsNotNone(dash.proc_standing())


def member_max(t, dash):
    t.dock_help(dash)
    dash.desk().step("up", "help"); draw(dash)


def member_folded(t, dash):
    t.dock_help(dash)
    dash.desk().step("down", "help"); draw(dash)


ARRANGED = {f.__name__: f for f in (tree_right, box_out, dialogs, edges, stacked, minimized, cascade, tiled,
                                    closed_and_moved, process, process_apart, beside, member_max, member_folded)}


class Switch(LayoutBase):
    maxDiff = None

    def test_infos_details_come_back_closed_only_when_they_were_closed(self):
        """Info listing nothing has no details to show: a layout saved then does not count them as closed, so they open
        with the next task; closed by hand, they come back closed."""
        for shut in (False, True):
            with self.subTest(shut=shut):
                dash = self.start()
                self.keys(dash, "i")
                if shut:
                    dash.info["shut"] = True; draw(dash)
                else:
                    dash.info.pop("shut", None)
                    open_ = unittest.mock.patch.object(dash, "details_open", lambda: False)
                    open_.start(); draw(dash)
                self.save(dash, f"info {shut}")
                if not shut:
                    open_.stop()
                self.keys(dash, "W", "r", "esc")
                self.use(dash, f"info {shut}")
                self.assertEqual(bool(dash.info.get("shut")), shut)
                self.assertEqual(dash.DETAILS in dash.open_overlays(), dash.details_open())

    def test_every_window_comes_back_where_it_was(self):
        for theme in ("phosphor", "mono"):
            for sidebar in (True, False):
                for name, arrange in ARRANGED.items():
                    if not sidebar and name in ("tree_right", "beside"):
                        continue
                    with self.subTest(theme=theme, tree=sidebar, layout=name):
                        (self.dir / "prefs.layouts.json").unlink(missing_ok=True)
                        self.prefs.unlink(missing_ok=True)
                        dash = self.start(sidebar, theme=theme)
                        arrange(self, dash)
                        was = where(dash)
                        self.save(dash, "review")
                        self.assertEqual(where(dash), was)                 # saving moves nothing
                        self.keys(dash, "W", "r", "esc")
                        self.use(dash, "review")
                        self.assertEqual(where(dash), was)                 # after W r
                        self.use(dash, "review")
                        self.assertEqual(where(dash), was)                 # chosen twice: nothing moves
                        again = self.start(not sidebar, windows_={}, theme=theme)   # another run, the tree the other way
                        self.use(again, "review")
                        self.assertEqual(where(again), was)

    def test_all_of_it_at_once_survives_a_restart(self):
        dash = self.start(True)
        for f in (tree_right, box_out, dialogs, minimized, process):
            f(self, dash)
        was = where(dash)
        self.save(dash, "review")
        self.keys(dash, "W", "r", "esc")
        again = self.start(True)
        self.assertNotEqual(where(again), was)
        self.use(again, "review")
        self.assertEqual(where(again), was)

    def test_one_undo_takes_a_switch_back(self):
        for name, arrange in ARRANGED.items():
            with self.subTest(layout=name):
                (self.dir / "prefs.layouts.json").unlink(missing_ok=True)
                self.prefs.unlink(missing_ok=True)
                dash = self.start(True)
                arrange(self, dash)
                self.save(dash, "one")
                again = self.start(False, windows_={})
                closed_and_moved(self, again)
                self.keys(again, "i")
                was = where(again)
                self.use(again, "one")
                self.keys(again, "W", "z", "esc")
                self.assertEqual(where(again), was)

    def test_what_is_not_there_is_skipped_and_an_unnamed_window_stays(self):
        """E02-REQ-44: a process that ended, and a dialog open that the layout does not name; no message."""
        dash = self.start(True)
        process(self, dash)
        tree_right(self, dash)
        self.save(dash, "one")
        again = self.start(True, windows_={})
        del again._ns["b2"]
        (again.__dict__.get("_ns_all") or {}).pop("b2", None)
        again.sel = "main"
        self.keys(again, "w")
        at = tuple(again._rects["waits"])
        self.use(again, "one")
        self.assertEqual(tuple(again._rects["waits"]), at)
        self.assertEqual(again.front_window(), "waits")                    # (it had the keys: it keeps them)
        self.assertFalse(again.proc_windows())
        self.assertGreater(again._rects["tree"][0], 40)
        self.assertFalse(again.flash_text())

    def test_an_unnamed_docked_window_stays_docked_beside_the_same_window(self):
        dash = self.start(True)
        tree_right(self, dash)
        self.save(dash, "one")
        again = self.start(True, windows_={})
        self.dock_help(again)
        w = again._rects["help"][2]
        self.use(again, "one")
        self.assertEqual(again.desk().host_of("help"), again.DOC)
        self.assertAlmostEqual(again._rects["help"][2], w, delta=6)
        self.assertGreater(again._rects["tree"][0], again._rects["main"][0])

    def test_the_process_beside_the_tree_goes_where_the_layout_has_its_window(self):
        dash = self.start(True)
        process(self, dash)
        self.save(dash, "one")
        want = where(dash)
        again = self.start(True, windows_={})
        beside(self, again)
        was = where(again)
        self.use(again, "one")
        self.assertEqual(where(again), want)
        self.keys(again, "W", "z", "esc")
        self.assertEqual(where(again), was)

    def test_processes_beside_the_tree_a_layout_does_not_name_stay_there_and_an_undo_brings_theirs_back(self):
        dash = self.start(True)
        beside(self, dash)
        self.save(dash, "one")
        again = self.start(True, windows_={})
        for nid in ("a1", "b1"):
            again.drill(nid); draw(again)
        was, a, b = where(again), again.proc_wid("a1"), again.proc_wid("b1")
        self.use(again, "one")
        self.assertEqual(sorted(again.proc_stands()), sorted([again.proc_wid("b2"), a, b]))
        self.assertNotIn(again.DOC, again.desk().member_rects)
        self.keys(again, "W", "z", "esc")
        self.assertEqual((where(again), sorted(again.proc_stands())), (was, sorted([a, b])))

    def test_several_beside_the_tree_tiled_by_hand_or_as_tabs_come_back_as_they_were(self):
        for how in ("tiled", "by hand", "tabs"):
            with self.subTest(how=how), unittest.mock.patch.object(d.Dashboard, "BOX_MIN", (70, 16) if how == "tabs" else (24, 4)):
                dash = self.start(True, windows_={})
                for nid in ("b2", "a1", "b1"):
                    dash.drill(nid); draw(dash)
                desk = dash.desk()
                if how == "by hand":
                    node = desk._stand_node(desk.groups[dash.DOC], dash.DOC)[0]
                    next(n for n in d.panes.walk(node) if n.name == dash.proc_wid("b2")).w *= 2
                    desk._touch(); draw(dash)
                self.assertEqual(bool(desk.groups[dash.DOC].tabs), how == "tabs")
                want = {w: tuple(desk.member_rects[w]) for w in dash.proc_stands() if w in desk.member_rects}
                self.save(dash, how)
                again = self.start(True, windows_={})
                self.use(again, how)
                got = again.desk().member_rects
                self.assertEqual({w: tuple(got[w]) for w in again.proc_stands() if w in got}, want)

    def test_a_layout_saved_with_one_process_beside_the_tree_the_older_way_still_loads(self):
        dash = self.start(True)
        rec = dash.layout_record()
        rec["procs"], rec["beside"] = {"proc:b2": {}}, "proc:b2"
        self.assertEqual(dash_layouts.read_layout(rec)["beside"], "proc:b2")
        dash.__dict__["_layout_next"] = dash_layouts.read_layout(rec)
        draw(dash)
        self.assertEqual(dash.proc_stands(), [dash.proc_wid("b2")])

    def test_a_window_closed_comes_back_in_a_window_of_its_own(self):
        def box(dash):
            box_out(self, dash)
            return "b2", dash.part_window("b2")

        def details(dash):
            process_apart(self, dash)
            return (f"{dash.proc_wid('b2')}/detail",) * 2
        for arrange in (box, details):
            for other in (False, True):          # (the same windows still there, or another run's)
                with self.subTest(window=arrange.__name__, other=other):
                    dash = self.start(True, windows_={})
                    pane, wid = arrange(dash)
                    dash.close_pane(wid); draw(dash)
                    self.assertIn(pane, dash._part_shut)
                    self.save(dash, f"{arrange.__name__} {other}")
                    if other:
                        dash = self.start(True, windows_={})
                    self.use(dash, f"{arrange.__name__} {other}")
                    self.assertIsNone(dash.part_window(pane))
                    dash.show_pane(pane); draw(dash)
                    self.assertEqual(dash.part_window(pane), wid)

    def test_default_is_w_r(self):
        one, two = self.start(True), self.start(True)
        for dash in (one, two):
            box_out(self, dash)
            self.dock_help(dash)
        self.keys(one, "W", "r", "esc")
        self.use(two, "Default")
        self.assertEqual(where(one), where(two))
        self.save(two, "mine")
        self.keys(two, "W", "r", "esc")
        self.assertEqual(two.layout_names(), ["Default", "mine"])        # E02-REQ-43: still listed
        self.assertEqual(two._layout_on, "Default")

    def test_a_layout_of_another_session_places_the_same_process(self):
        dash = self.start(True)
        process(self, dash)
        self.save(dash, "one")
        self.assertNotIn(dash.proc_wid(""), json.dumps(self.file()))       # its session is not in the file
        was = dash._rects[dash.proc_wid("b2")]
        other = self.start(True, windows_={})
        other.tasks = other.tasks.parent.parent / "another-session" / "tasks"
        other._procs = {}
        self.use(other, "one")
        self.assertEqual(other._rects[other.proc_wid("b2")], was)

    def test_a_smaller_screen_and_a_bad_file_never_stop_it(self):
        dash = self.start(True)
        for f in (box_out, dialogs, process_apart):
            f(self, dash)
        self.save(dash, "one")
        rec = self.file()["one"]
        for w, h in ((46, 24), (78, 24), (30, 10)):
            again = self.start(True, windows_={}, size=(w, h))
            again.use_layout("one")
            draw(again, w, h)
            draw(again, w, h)
        junk = (None, 7, "x", [], {}, [None], {"a": 1}, True, [1, 2, 3, 4], -1, ["session"], {"row": [{"pane": "tree"}]})
        n = 0

        def spoil(v, path=()):
            """Every value of the layout, one at a time, replaced by each piece of junk."""
            yield path
            for k, x in (v.items() if isinstance(v, dict) else enumerate(v) if isinstance(v, list) else ()):
                yield from spoil(x, (*path, k))
        paths = [p for p in spoil(rec) if p]
        again = self.start(True, windows_={})
        for i, path in enumerate(paths):
            bad = json.loads(json.dumps(rec))
            at = bad
            for k in path[:-1]:
                at = at[k]
            at[path[-1]] = junk[i % len(junk)]
            with self.subTest(path=path, junk=junk[i % len(junk)]):
                self.dir.joinpath("prefs.layouts.json").write_text(json.dumps({"layouts": {"one": bad}}))
                again.use_layout("one")
                draw(again)
                n += 1
        self.assertGreater(n, 60)


class TheList(LayoutBase):
    def test_copy_rename_and_delete(self):
        dash = self.start(True)
        tree_right(self, dash)
        self.save(dash, "review")
        rec = self.file()["review"]
        self.keys(dash, "L", "c")
        self.assertEqual(dash.layouts["ask"]["q"], "review copy")
        self.keys(dash, "enter")
        self.assertEqual(self.file(), {"review": rec, "review copy": rec})
        self.assertEqual(dash.layouts["names"], ["Default", "review", "review copy"])
        self.keys(dash, "r", *["\x7f"] * 11)
        self.type(dash, "wide")
        self.keys(dash, "enter")
        self.assertEqual(self.file(), {"review": rec, "wide": rec})
        self.keys(dash, "d")
        self.assertIn("delete wide?", draw_text(dash))
        self.keys(dash, "down")                                            # any other key keeps it
        self.assertEqual(list(self.file()), ["review", "wide"])
        self.keys(dash, "d", "esc")
        self.assertIsNotNone(dash.layouts)
        self.keys(dash, "d", "d")
        self.assertEqual(list(self.file()), ["review"])

    def test_the_names_it_takes(self):
        dash = self.start(True)
        self.save(dash, "review")
        old = self.file()
        self.keys(dash, "L", "s", "enter")
        self.assertIn("type a name", draw_text(dash))
        self.type(dash, "DEFAULT")
        self.keys(dash, "enter")
        self.assertIn("built in", draw_text(dash))
        self.keys(dash, *["\x7f"] * 7)
        self.type(dash, " Review ")
        tree_right(self, dash)
        self.keys(dash, "enter")
        self.assertIn("Enter again saves over it", draw_text(dash))
        self.assertEqual(self.file(), old)
        self.keys(dash, "enter")
        self.assertEqual(list(self.file()), ["Review"])
        self.assertNotEqual(self.file()["Review"], old["review"])
        self.keys(dash, "home", "d", "r", "c")                             # Default: none of them
        self.assertNotIn("ask", dash.layouts)
        self.assertEqual(dash.layouts["names"], ["Default", "Review"])

    def test_every_letter_is_the_name_s_and_esc_and_a_click_cancel(self):
        dash = self.start(True)
        self.keys(dash, "L", "s")
        self.assertTrue(TEXT_ENTRY.is_set())
        self.type(dash, "q?W/ L2")
        self.assertEqual(dash.layouts["ask"]["q"], "q?W/ L2")
        self.keys(dash, "esc")
        self.assertFalse(TEXT_ENTRY.is_set())
        self.assertNotIn("ask", dash.layouts)
        self.keys(dash, "s")
        dash.end_search_typing()
        self.assertFalse(TEXT_ENTRY.is_set())
        self.assertNotIn("ask", dash.layouts)
        self.keys(dash, "s")
        dash.close_pane("layouts"); draw(dash)
        self.assertFalse(TEXT_ENTRY.is_set())
        self.assertEqual(self.file(), {})

    def test_another_spyrig_s_layouts_are_kept_and_listed(self):
        one, two = self.start(True), self.start(True)
        self.keys(two, "L")
        self.save(one, "mine")
        self.save(two, "theirs") if two.layouts is None else (self.keys(two, "esc"), self.save(two, "theirs"))
        self.assertEqual(list(self.file()), ["mine", "theirs"])
        one.remember()                                                     # a setting saved: the layouts are not touched
        self.assertEqual(list(self.file()), ["mine", "theirs"])

    def test_a_file_that_cannot_be_read_is_never_written_over(self):
        dash = self.start()
        self.save(dash, "one")
        p = self.dir / "prefs.layouts.json"
        good = p.read_text()
        for bad in (good.rstrip()[:-1] + ",}", "[]", '{"layouts": []}'):
            with self.subTest(file=bad[-20:]):
                p.write_text(bad)
                self.assertEqual(dash.layout_names(), ["Default"])
                self.save(dash, "two")
                self.assertEqual(p.read_text(), bad)
                self.assertIn("cannot be read", dash.flash_text())
        p.write_text(good)
        self.save(dash, "two")
        self.assertEqual(list(self.file()), ["one", "two"])

    def test_a_full_list_takes_no_more_and_says_so(self):
        full = {f"n{i}": {} for i in range(named.KEEP_NAMED)}
        (self.dir / "prefs.layouts.json").write_text(json.dumps({"layouts": full}))
        dash = self.start()
        self.save(dash, "new")
        self.assertEqual(list(self.file()), list(full))
        self.assertIn("delete one", dash.flash_text())
        self.assertFalse(dash.layout_change("copy", "n0", "new"))
        self.assertTrue(dash.layout_change("save", "", "N3"))                  # over one there is
        self.assertTrue(dash.layout_change("rename", "n4", "new"))
        self.assertEqual(len(self.file()), named.KEEP_NAMED)

    def test_a_fresh_run_reads_and_writes_none(self):
        dash = self.start(True)
        self.save(dash, "kept")
        fresh = self.start(True, windows_={}, remember=False)
        self.assertEqual(fresh.layout_names(), ["Default"])
        self.save(fresh, "run")
        self.assertEqual(fresh.layout_names(), ["Default", "run"])
        self.assertEqual(list(self.file()), ["kept"])

    def test_the_menu_lists_them_too(self):
        dash = self.start(True)
        self.save(dash, "a & b")
        items = dash.layout_items()
        self.assertEqual([i.label for i in items if i is not d.menus.SEP][:2], ["Default", "a && b"])
        dash.layout_save_as(); draw(dash)
        self.assertEqual(dash.layouts["ask"]["do"], "save")


class TheFile(unittest.TestCase):
    def test_names(self):
        self.assertEqual(named.clean_name("  a \n b\x1b "), "a b")
        self.assertEqual(named.clean_name(None), "")
        self.assertEqual(len(named.clean_name("x" * 99)), named.NAME_CELLS)
        self.assertEqual(named.free_name(["A copy", "a copy 2"], "a copy"), "a copy 3")

    def test_what_cannot_be_read_is_left_out(self):
        for raw in (None, [], {"layouts": []}, {"layouts": {"": {}, "a": 1}}):
            self.assertEqual(named.read_named(raw, "layouts"), {})
        self.assertEqual(list(named.read_named({"layouts": {"a": {}, "A": {}, "b": {}}}, "layouts")), ["a", "b"])
        self.assertEqual(dash_layouts.read_layout(None)["wins"], [])

    def test_settings_saved_by_0_2_6_load_with_their_layout(self):
        old = {"theme": "amber", "tree_sidebar": True, "windows": {
            "grid": {"closed": ["b1"]}, "treewin": {"side": "right", "share": 0.3},
            "group": {"edge": {"waits": [0, 0, 0.5, 1]}}}}
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            p.write_text(json.dumps(old))
            got = d.load_prefs(p)
            self.assertEqual((got["theme"], got["tree_sidebar"], got["windows"]), ("amber", True, old["windows"]))
            with unittest.mock.patch.object(d, "PREFS", p):
                self.assertEqual(named.load_named("layouts"), {})


def draw_text(dash) -> str:
    got = draw(dash)
    lines = got[0] if isinstance(got, tuple) else got
    return "\n".join("".join(getattr(s, "text", str(s)) for s in line) if not isinstance(line, str) else line for line in lines)


if __name__ == "__main__":
    unittest.main()
