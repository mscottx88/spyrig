"""The docked dialogs are saved (plan v2 §4.13: "only a docked one is saved in
the layout"): a.windows["group"] holds the session window's group with only its dialog members, and each dialog docked
at a frame edge; the lead writes it when one docks, moves or leaves (never with --fresh or --once), load_prefs keeps it,
and the next start opens those dialogs docked where they were, the session's window keeping the keys. Every test writes
to a temporary prefs path only."""
import json, sys, tempfile, unittest, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rich.text import Text
from spyrig import windows
import dashboard as d
from test_frame import dash_in
from test_mouse import draw

OWNERS = {"grid": {"wins": [], "closed": [], "seen": []}}   # the owner's own prefs.json "windows" value (plan 4.13)


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.prefs = self.dir / "prefs.json"
        p = unittest.mock.patch.object(d, "PREFS", self.prefs)
        p.start()
        self.addCleanup(p.stop)

    def start(self, sidebar=False, windows_=None, size=(160, 45), theme="phosphor", **a):
        """A Dashboard at its first frame, its saved layouts `windows_` (else what the temporary prefs.json holds),
        remembering its settings (as main() does without --fresh)."""
        dash = dash_in(theme)
        dash.sidebar = sidebar
        dash.sel, dash.deploys = "b2", {}
        dash._ns["b2"].lines = [Text(f"line {i}") for i in range(80)]
        dash._ns["b2"].details = [f"line {i} in full" for i in range(80)]
        dash.a.remember, dash.a.once = True, False
        if windows_ is None and self.prefs.exists():
            windows_ = d.load_prefs(self.prefs).get("windows")
        dash.a.windows = windows_ if windows_ is not None else {}
        for k, v in a.items():
            setattr(dash.a, k, v)
        draw(dash, *size)
        return dash

    def saved(self):
        return json.loads(self.prefs.read_text()).get("windows", {}) if self.prefs.exists() else None

    def keys(self, dash, *ks):
        for k in ks:
            dash.key(k)
            draw(dash)

    def dock_help(self, dash):
        """? then W d: help docked into the session's window (at its right), the keys on it."""
        self.keys(dash, "?", "W", "d", "esc")
        self.assertEqual(dash.desk().host_of("help"), dash.DOC)


class Saved(Base):
    def open_viewer(self, dash, name="run.log"):
        """The viewer on a log, in front with the keys: (the dashboard, the log's path)."""
        log = self.dir / name
        log.write_text("a\nb\n")
        dash.open_viewer_file(log, "output · run")
        dash.front("viewer"); draw(dash)
        return log

    def test_a_docked_help_and_a_docked_viewer_are_saved_and_reopen_docked(self):
        for sidebar in (True, False):
            with self.subTest(sidebar=sidebar):
                self.prefs.unlink(missing_ok=True)
                dash = self.start(sidebar)
                self.assertIsNone(self.saved())                            # nothing docked: nothing written
                self.dock_help(dash)
                group = self.saved()["group"]
                self.assertEqual((group["dialogs"], group["panes"]["panes"]), (["help"], ["help", dash.DOC]))
                self.assertNotIn("edge", group)
                log = self.open_viewer(dash)                               # the viewer docked too: saved with its file
                self.assertTrue(dash.desk().dock("viewer", dash.DOC, "help", "bottom")); draw(dash)
                self.assertEqual(dash.desk().host_of("viewer"), dash.DOC)
                group = self.saved()["group"]
                self.assertEqual(sorted(group["dialogs"]), ["help", "viewer"])
                self.assertEqual(group["viewer"], {"file": str(log), "what": "output · run"})
                rects = {n: dash.desk().member_rects[n] for n in ("help", "viewer")}
                written = self.prefs.read_text()
                with unittest.mock.patch.object(d.Dashboard, "write_prefs") as write:
                    again = self.start(sidebar)
                    draw(again)
                write.assert_not_called()                                   # opening them again writes nothing
                desk = again.desk()
                self.assertTrue(again.help)
                self.assertEqual(again.viewer["fv"].path, log)
                self.assertEqual({n: desk.host_of(n) for n in rects}, {n: again.DOC for n in rects})
                self.assertEqual({n: desk.member_rects[n] for n in rects}, rects)   # where they were
                self.assertEqual((again.front_window(), again.overlay_name()), ("", None))   # the session has the keys
                self.assertEqual(desk.undo, [])                            # no undo step: nothing the user did
                self.assertEqual(self.prefs.read_text(), written)
                again.front("viewer"); draw(again)
                again.key("q"); draw(again)                                # closed: not saved as open
                group = self.saved()["group"]
                self.assertEqual((group["dialogs"], "viewer" in group), (["help"], False))

    def test_a_floating_viewer_is_not_saved(self):
        dash = self.start()
        self.open_viewer(dash)
        self.assertTrue(dash.viewer)
        self.assertNotIn("group", self.saved() or {})

    def test_a_saved_viewer_without_its_file_or_an_unknown_dialog_is_not_opened(self):
        trees = {"trees": {"g": {"row": [{"pane": "session"}, {"pane": "viewer"}]}}}
        for viewer in (None, {"file": str(self.dir / "gone.log"), "what": "x"}, {"file": 5}, "x"):
            with self.subTest(viewer=viewer):
                group = {"panes": trees, "dialogs": ["viewer", "nope", 3], "edge": {"viewer": [0, 0, .5, 1], "x": [0, 0, .5, 1]},
                         **({"viewer": viewer} if viewer is not None else {})}
                dash = self.start(windows_={"group": group})
                self.assertEqual((dash.open_overlays(), dash.desk().groups), ([], {}))
                self.assertNotIn("group", self.saved())                    # what cannot open is dropped from the file

    def test_a_pulled_out_box_and_a_process_window_are_saved_and_reopen_where_they_were(self):
        dash = self.start()
        self.assertTrue(dash.tear_off("b2", ("float",), (60, 20, 60, 14), dash.pane_undo())); draw(dash)
        self.assertTrue(dash.desk().place_edge("session/b2", windows.LEFT)); draw(dash)
        wid = dash.open_proc("main"); draw(dash)                           # maximized, as zoom opens it (its rect kept)
        group = self.saved()["group"]
        self.assertEqual((group["parts"], group["procs"]), ({"b2": {"edge": list(windows.LEFT)}}, {wid: {"free": [.1, .1, .8, .8], "max": True}}))
        rect = dash._rects["session/b2"]
        again = self.start()
        self.assertEqual((again.part_window("b2"), again.proc_windows()), ("session/b2", [wid]))
        self.assertEqual((again.desk().win_of("session/b2").dock, again._rects["session/b2"]), (windows.LEFT, rect))
        self.assertNotIn("b2", again.doc_panes())                          # its box not tiled meanwhile
        self.assertTrue(again.proc_maxed(wid))
        self.assertEqual((again.sel, again.desk().undo), ("b2", []))       # the selection as it was, no undo step

    def test_a_listing_pulled_out_is_saved_and_a_new_process_window_has_its_own(self):
        """The split of the next process window was saved with its listing closed, so a restart found the process window
        without it, and neither opened it."""
        dash = self.start()
        wid = dash.open_proc("main"); draw(dash)
        lst = f"{wid}/list"
        dash.focus_pane(lst)
        self.assertTrue(dash.tear_off(lst, ("edge", "L"), dash.loose_rect(lst, 0, 0), dash.pane_undo(owner=wid))); draw(dash)
        rect = dash._rects[lst]
        self.assertEqual(rect[0], 0)
        again = self.start()
        self.assertEqual((again.part_window(lst), again._rects.get(lst)), (lst, rect))
        other = again.open_proc("b2"); draw(again)
        self.assertIn(f"{other}/list", again._rects)

    def test_a_closed_docked_dialog_keeps_its_place_without_holding_its_host(self):
        dash = self.start()
        self.assertTrue(dash.desk().place_edge(dash.DOC, windows.LEFT)); draw(dash)
        self.dock_help(dash)
        self.keys(dash, "q")                                               # help closed, kept in the group
        self.assertEqual(self.saved()["group"].get("session"), {"edge": list(windows.LEFT)})   # still saved alone
        dash = self.start(windows_={})
        self.keys(dash, "?")
        self.assertTrue(dash.open_dialog("settings")); draw(dash)
        self.assertTrue(dash.desk().dock("settings", "help", "help", "right")); draw(dash)   # into floating help
        self.assertEqual(dash.desk().host_of("settings"), "help")
        dash.close_pane("settings"); draw(dash)                            # closed: help floats alone again
        self.assertTrue(dash.desk().floating_dialog(dash.desk().win_of("help")))
        self.assertFalse(dash.docked_dialog("help"))
        dash = self.start(windows_={})
        wid = dash.open_proc("main"); draw(dash)
        self.keys(dash, "?")
        self.assertTrue(dash.desk().dock("help", wid, wid, "right")); draw(dash)
        dash.close_pane("help"); draw(dash)
        self.assertIn(wid, self.saved()["group"]["procs"])                 # its window still saved

    def test_a_box_chosen_from_the_list_of_the_minimized_session_window_is_selected(self):
        dash = self.start()
        dash.sel = "main"
        self.keys(dash, "W", "m", "esc")
        self.assertTrue(dash.desk().win_of(dash.DOC).min)
        dash.show_pane("b2"); draw(dash)
        self.assertEqual((dash.desk().win_of(dash.DOC).min, dash.sel), (False, "b2"))

    def test_every_saved_box_window_opens_and_restored_windows_fit_the_screen(self):
        order = list(self.start(windows_={}).order)
        dash = self.start(windows_={"group": {"parts": {p: {"edge": list(windows.LEFT)} for p in order}}})
        self.assertEqual(len(dash.part_windows()), len(order))           # the last box too: no box stays home
        self.assertEqual([p for p in dash.order if dash.part_window(p) is None], [])
        draw(dash)
        self.assertEqual(list(dash.doc_grid().panes), [dash.NO_BOX])     # (the session's window says so)
        wid = f"proc:{dash.tasks.parent.name}:main"
        dash = self.start(windows_={"group": {"parts": {"b2": {"edge": list(windows.LEFT)}}, "procs": {wid: {"max": True}}}})
        w, h = 160 * 4 // 5, 40 * 4 // 5                                   # (four fifths of the workspace, not of 80x24)
        self.assertEqual(dash._procs[wid]["rect"][2:], (w, h))
        self.assertEqual(tuple(dash.desk().win_of("session/b2").free[2:]), (w, h))

    def test_a_saved_dialogs_list_with_odd_entries_still_loads(self):
        dash = self.start(windows_={"group": {"dialogs": [{"a": 1}, ["help"], "help", None],
                                              "edge": {"help": list(windows.LEFT)}}})
        self.assertTrue(dash.help)

    def test_saved_windows_of_unknown_boxes_or_other_sessions_are_not_opened(self):
        for group in ({"parts": {"nope": {"edge": [0, 0, .5, 1]}}, "procs": {"proc:other:main": {"max": True}}},
                      {"parts": "x", "procs": [1]}, {"parts": {"b2": 3}, "procs": {"proc:x": "y"}}):
            with self.subTest(group=group):
                dash = self.start(windows_={"group": group})
                self.assertIn("main", dash._rects)
                self.assertEqual((dash.__dict__.get("_parts") or {}, dash.__dict__.get("_procs") or {}), ({}, {}))

    def test_a_docked_dialog_closed_opens_again_where_it_was_a_floating_one_centered(self):
        for close in (lambda dash: dash.close_pane("help"), lambda dash: self.keys(dash, "W", "w", "esc"),
                      lambda dash: self.keys(dash, "?")):
            with self.subTest(close=close):
                dash = self.start(windows_={})
                self.keys(dash, "?", "ctrl_left")                          # at the left edge
                rect = dash._rects["help"]
                self.assertIsNotNone(dash.desk().assist)                   # (the offer to fill beside it)
                close(dash); draw(dash)
                self.assertFalse(dash.help)
                self.assertIsNone(dash.desk().assist)                      # gone with it: Esc is free to leave W
                self.assertFalse(dash.__dict__.get("winmode"))
                self.keys(dash, "?")
                self.assertEqual((dash.desk().win_of("help").dock, dash._rects["help"]), (windows.LEFT, rect))
                dash = self.start(windows_={})
                self.dock_help(dash)                                       # into the session's window
                rect = dash.desk().member_rects["help"]
                close(dash); draw(dash)
                self.keys(dash, "?")
                self.assertEqual((dash.desk().host_of("help"), dash.desk().member_rects["help"]), (dash.DOC, rect))
                dash = self.start(windows_={})
                self.keys(dash, "?")                                       # floating: centered again, not kept
                floating = dash._rects["help"]
                dash.desk().command("x", "help"); draw(dash)
                dash.desk().command("x", "help"); draw(dash)
                close(dash); draw(dash)
                self.keys(dash, "?")
                self.assertTrue(dash.desk().floating_dialog(dash.desk().win_of("help")))
                self.assertEqual(dash._rects["help"], floating)

    def test_an_edge_docked_help_is_saved(self):
        dash = self.start()
        self.keys(dash, "?", "ctrl_left")                                  # help with the keys: Ctrl+← docks it left
        self.assertEqual(dash.desk().win_of("help").dock, windows.LEFT)
        self.assertEqual(self.saved()["group"], {"edge": {"help": list(windows.LEFT)}})
        again = self.start()
        w = again.desk().win_of("help")
        self.assertEqual((again.help, w.dock, w.panes, again.front_window()), (True, windows.LEFT, ["help"], ""))
        hx, _hy, hw, _hh = again._rects["help"]
        self.assertGreater(min(x for x, _y, _w, _h in (again._rects[p] for p in ("main", "b2"))), hx + hw - 2)
        self.assertEqual(again.desk().undo, [])

    def test_closing_undocking_or_moving_a_docked_dialog_saves_the_change(self):
        dash = self.start()
        self.dock_help(dash)
        desk = dash.desk()
        before = self.saved()["group"]["panes"]["trees"]
        hx, hy, _hw, hh = desk.member_rects["help"]                        # the line between the session and help
        self.assertTrue(desk.group_press(hx, hy + hh // 2))
        desk.group_pull(hx - 8, hy + hh // 2)
        self.assertEqual(self.saved()["group"]["panes"]["trees"], before)  # not while it is held
        desk.group_drop(); draw(dash)
        self.assertNotEqual(self.saved()["group"]["panes"]["trees"], before)
        self.keys(dash, "W", "u", "esc")                                   # undocked: it floats, and is not saved
        self.assertIsNone(desk.host_of("help"))
        self.assertNotIn("group", self.saved())
        self.keys(dash, "W", "d", "esc")
        self.assertIn("group", self.saved())
        self.keys(dash, "q")                                               # closed: gone from the file
        self.assertFalse(dash.help)
        self.assertNotIn("group", self.saved())
        self.keys(dash, "?")                                               # opened again where it was (G4)
        self.assertEqual((desk.host_of("help"), self.saved()["group"]["dialogs"]), (dash.DOC, ["help"]))
        self.keys(dash, "W", "u", "esc", "ctrl_right")                     # undocked, then at the right edge
        self.assertEqual(self.saved()["group"], {"edge": {"help": list(windows.RIGHT)}})
        self.keys(dash, "?")                                               # its own key closes it
        self.assertNotIn("group", self.saved())

    def test_w_r_and_an_undo_save_what_they_leave(self):
        dash = self.start()
        self.dock_help(dash)
        self.keys(dash, "W", "z", "esc")                                   # the dock taken back: help floats
        self.assertIsNone(dash.desk().host_of("help"))
        self.assertNotIn("group", self.saved())
        self.keys(dash, "W", "d", "esc")
        self.assertIn("group", self.saved())
        self.keys(dash, "W", "r", "esc")                                   # reset: docked dialogs float again
        self.assertNotIn("group", self.saved())


class Loading(Base):
    def test_the_owners_windows_value_loads_as_the_default_layout(self):
        self.prefs.write_text(json.dumps({"theme": "phosphor", "windows": OWNERS}))
        self.assertEqual(d.load_prefs(self.prefs)["windows"], OWNERS)
        dash = self.start()
        plain = self.start(windows_={})
        self.assertFalse(dash.doc_grid().moved())
        self.assertEqual(dash._rects, plain._rects)
        self.assertTrue({"main", "b1", "b2"} <= set(dash._rects))
        self.assertEqual(dash.open_overlays(), [])
        self.dock_help(dash)                                               # a docked dialog leaves the grid's value alone
        self.assertEqual(self.saved()["grid"], OWNERS["grid"])
        self.assertEqual(self.saved()["group"]["dialogs"], ["help"])

    def test_the_group_key_survives_a_load_and_a_save(self):
        dash = self.start()
        self.dock_help(dash)
        self.keys(dash, "esc", "o", "ctrl_left", "esc")                    # settings docked at the left edge too
        group = self.saved()["group"]
        self.assertEqual((group["dialogs"], list(group["edge"])), (["help"], ["settings"]))
        self.assertIn("group", d.load_prefs(self.prefs)["windows"])
        again = self.start()
        self.assertEqual(sorted(again.open_overlays()), ["help", "settings"])
        self.keys(again, "g")                                              # another setting saved: the group stays
        self.assertEqual(self.saved()["group"], group)
        self.assertEqual(json.loads(self.prefs.read_text())["gauge_at"], "bottom")
        again.close_pane("b3"); draw(again)                         # a pane layout saved: the group stays
        self.assertIn("grid", self.saved())
        self.assertEqual(self.saved()["group"], group)

    def test_fresh_and_once_save_nothing_and_once_opens_nothing(self):
        for a in ({"remember": False}, {"once": True}):
            with self.subTest(**a):
                self.prefs.unlink(missing_ok=True)
                dash = self.start(**a)
                self.dock_help(dash)
                self.assertFalse(self.prefs.exists())
        self.start()
        self.dock_help(self.start())
        written = self.prefs.read_text()
        once = self.start(once=True)
        self.assertEqual((once.help, once.desk().groups), (False, {}))       # --once: the saved dialogs stay shut
        self.assertEqual(self.prefs.read_text(), written)

    def test_a_malformed_group_is_ignored(self):
        for bad in ("x", 3, [], None, {"dialogs": "help"}, {"dialogs": [1, None, ""]}, {"edge": [1]},
                    {"edge": {"help": "L"}}, {"edge": {"settings": [0, 0, 2, 1]}}, {"edge": {"help": [.5, 0, .5, 1]}},
                    {"panes": "x", "dialogs": ["help"]}, {"panes": {"trees": {"g": {"row": 5}}}, "dialogs": ["help", "help"]}):
            with self.subTest(bad=bad):
                self.prefs.write_text(json.dumps({"theme": "dos", "windows": {"group": bad}}))
                got = d.load_prefs(self.prefs)
                self.assertEqual(got["theme"], "dos")
                for raw in ({"group": bad}, got.get("windows", {})):       # read raw and through load_prefs
                    dash = self.start(windows_=raw)
                    self.assertIn("main", dash._rects)
                    help_in = isinstance(bad, dict) and bad.get("dialogs") in (["help"], ["help", "help"])
                    self.assertEqual(dash.open_overlays(), ["help"] if help_in else [])
                    self.assertEqual(dash.desk().host_of("help"), dash.DOC if help_in else None)
                    self.assertEqual(dash.front_window(), "")
                    group = self.saved().get("group")                      # the file holds only what is real
                    self.assertIn(group, ({"panes": group and group.get("panes"), "dialogs": ["help"]}, None))

    def test_a_saved_group_reopens_in_a_small_terminal_and_every_look(self):
        dash = self.start()
        self.dock_help(dash)
        for size in ((120, 40), (80, 24), (60, 20), (40, 12)):
            for theme in ("phosphor", "mono", "terminal"):
                with self.subTest(size=size, theme=theme):
                    again = self.start(size=size, theme=theme)
                    self.assertEqual((again.desk().host_of("help"), again.front_window()), (again.DOC, ""))
                    self.assertTrue(again.help)

    def test_only_the_lead_saves_and_reopens(self):
        dash = self.start()
        self.dock_help(dash)
        written = self.prefs.read_text()
        lead, other = self.start(windows_={}), dash_in()
        other.a.remember, other.a.once, other.a.windows = True, False, d.load_prefs(self.prefs)["windows"]
        other._together = lead._together = [lead, other]
        draw(other)
        self.assertEqual((other.open_overlays(), other.desk().groups), ([], {}))
        other.key("?"); draw(other)
        self.assertTrue(other.desk().dock("help", other.DOC, None, "left")); draw(other)
        self.assertEqual(self.prefs.read_text(), written)


if __name__ == "__main__":
    unittest.main()
