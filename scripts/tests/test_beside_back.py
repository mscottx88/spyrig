"""The process windows beside the tree come back as they were: after a restart, after another session was shown, from a
saved layout; a process no longer listed is skipped."""
import copy, json, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_mouse import draw
from test_saved_layouts import Base

TREE_ON = {"tree_sidebar": True}


def rects(dash):
    """{process: its window's cells} of those drawn beside the tree, the tree's too."""
    desk = dash.desk()
    shown = {w.rpartition(":")[2]: tuple(desk.member_rects[w]) for w in desk.standing(dash.DOC, tabs=False)}
    return {**shown, "tree": tuple(desk.member_rects["tree"])}


class Back(Base):
    def opened(self, nids=("b2", "a1", "b1"), size=(160, 45), raw=TREE_ON):
        dash = self.start(raw, size)
        for nid in nids:
            dash.drill(nid)
            draw(dash, *size)
        return dash

    def pull(self, dash, nid, size=(160, 45), n=8):
        """The right border of a process's window dragged `n` cells: arranged by hand."""
        desk = dash.desk()
        x, y, w, h = desk.member_rects[dash.proc_wid(nid)]
        at = (x + w - 1, y + h // 2)
        self.assertTrue(desk.group_press(*at))
        desk.group_pull(at[0] + n, at[1])
        self.assertTrue(desk.group_drop())
        draw(dash, *size)

    # ---------- a restart (E01-REQ-16) ----------
    def test_after_a_restart_each_is_where_it_was(self):
        for size in ((160, 45), (120, 40)):
            with self.subTest(size=size):
                dash = self.opened(size=size)
                self.pull(dash, "b2", size)
                was = rects(dash)
                self.assertEqual(len(was), 4)
                again = self.start(size=size)
                self.assertEqual(rects(again), was)
                self.assertEqual(again.front_window(), dash.TREE, "the keys are where a start puts them")
                draw(again, *size)
                self.assertEqual(rects(again), was, "and stay there")

    def test_after_a_restart_the_tabs_are_tabs_and_the_one_shown_is_shown(self):
        size = (78, 16)
        dash = self.opened(("b2", "a1", "b1", "a2", "b3", "a3", "main"), size)
        dash.key("esc"); draw(dash, *size)
        self.assertTrue(dash.desk().groups[dash.DOC].tabs)
        was, tabs = rects(dash), dict(dash.desk().groups[dash.DOC].tabs)
        again = self.start(size=size)
        self.assertEqual((rects(again), again.desk().groups[dash.DOC].tabs), (was, tabs))

    def test_after_a_restart_its_split_and_its_details_out_beside_it_are_as_they_were(self):
        dash = self.opened(("b2", "a1"))
        wid = dash.proc_wid("a1")
        for k in ("enter", "W", "d", "esc"):
            dash.key(k); draw(dash)
        det = f"{wid}/detail"
        self.assertEqual(dash.part_window(det), det)
        self.assertEqual(dash.desk().host_of(det), dash.DOC)
        was = {**rects(dash), "det": tuple(dash.desk().member_rects[det])}
        again = self.start()
        self.assertEqual({**rects(again), "det": tuple(again.desk().member_rects[det])}, was)

    def test_after_a_restart_details_floating_float_where_they_did(self):
        dash = self.opened(("b2", "a1"))
        det = f"{dash.proc_wid('a1')}/detail"
        dash.key("enter"); draw(dash)
        for k in ("W", "left", "left", "down", "esc"):
            dash.key(k); draw(dash)
        was, at = rects(dash), tuple(dash.desk().win_of(det).rect)
        self.assertIsNone(dash.desk().host_of(det))
        again = self.start(); draw(again)
        self.assertEqual((rects(again), tuple(again.desk().win_of(det).rect)), (was, at))
        # shown later, not at the start: at home in its window, not lost
        text = self.prefs.read_text()
        self.prefs.write_text(text.replace("abcdefgh-x", "another-session"))
        later = self.start()
        self.other(later)
        det = f"{later.proc_wid('a1')}/detail"
        self.assertIsNone(later.part_window(det))
        self.assertNotIn(det, later._procs[later.proc_wid("a1")]["grid"].closed)

    def test_one_maximized_from_beside_the_tree_goes_back_there_after_a_restart(self):
        dash = self.opened(("b2", "a1"))
        dash.key("z"); draw(dash)
        wid = dash.proc_wid("a1")
        self.assertTrue(dash.proc_maxed(wid))
        again = self.start()
        self.assertTrue(again.proc_maxed(wid))
        again.focus_pane(wid); draw(again)
        again.key("esc"); draw(again)
        self.assertEqual(set(rects(again)), {"b2", "a1", "tree"})

    def test_with_none_open_nothing_comes_back(self):
        dash = self.opened(("b2",))
        self.assertIn("beside", self.raw()["windows"])
        dash.key("q"); draw(dash)
        self.assertNotIn("beside", self.raw()["windows"])
        self.assertEqual(self.start().proc_windows(), [])

    def test_once_and_fresh_restore_none(self):
        self.opened()
        dash = self.start()
        for once, windows in ((True, dash.a.windows), (False, {})):
            with self.subTest(once=once):
                from test_motion import busy_dash
                new = busy_dash(motion="off")
                new.open_state(True)
                new.a.windows, new.a.once, new.a.remember = copy.deepcopy(windows), once, False
                draw(new)
                self.assertEqual(new.proc_windows(), [])

    # ---------- a process gone (E01-REQ-19) ----------
    def test_a_process_no_longer_listed_is_skipped_and_the_others_have_its_room(self):
        for hand in (False, True):
            with self.subTest(by_hand=hand):
                dash = self.opened()
                if hand:
                    self.pull(dash, "b2")
                was = rects(dash)
                text = self.prefs.read_text().replace(":a1", ":gone")
                self.prefs.write_text(text)
                again = self.start()
                got = rects(again)
                self.assertEqual(set(got), {"b2", "b1", "tree"})
                self.assertEqual(got["tree"], was["tree"])
                room = lambda r: (min(v[0] for n, v in r.items() if n != "tree"), max(v[0] + v[2] for v in r.values()))
                self.assertEqual(room(got), room(was), "no gap")
                self.assertEqual(sum(v[2] for v in got.values()) - 2, 160, "neighbors share a line")

    def test_what_cannot_be_read_stops_nothing(self):
        self.opened()
        good = self.raw()
        key = next(iter(good["windows"]["beside"]))
        for bad in ("x", {}, {"stands": "x"}, {"stands": [1, None, {}]}, {"tree": 5}, {"tabs": {"a": []}, "led": [], "max": [], "parts": [[]]},
                    {"whole": 3, "collapsed": 1, "procs": [], "tiled": "x"}, {"tabs": 4, "tree": {"row": ["x"]}}):
            with self.subTest(bad=bad):
                raw = copy.deepcopy(good)
                raw["windows"]["beside"][key] = {**raw["windows"]["beside"][key], **bad} if isinstance(bad, dict) and bad else bad
                draw(self.start(raw))
        self.start({**good, "windows": {**good["windows"], "beside": []}})

    # ---------- another session shown, then this one (E01-REQ-17) ----------
    def other(self, dash):
        dash.tasks = dash.tasks.parent.parent / "another-session" / "tasks"
        dash.park_procs()
        draw(dash)

    def test_back_in_a_session_its_windows_are_as_they_were_left(self):
        for there in ((), ("b1",), ("b1", "a2", "a1")):
            with self.subTest(open_in_the_other=there):
                dash = self.opened(("b2", "a1", "b1"))
                self.pull(dash, "b2")
                was, here = rects(dash), dash.tasks
                self.other(dash)
                self.assertEqual(dash.proc_windows(), [])
                for nid in there:
                    dash.drill(nid); draw(dash)
                left, other = rects(dash), dash.tasks
                self.assertEqual(set(left), {*there, "tree"})
                dash.tasks = here
                dash.park_procs(); draw(dash)
                self.assertEqual(rects(dash), was)
                dash.tasks = other
                dash.park_procs(); draw(dash)
                self.assertEqual(rects(dash), left, "and the other's")

    def test_each_sessions_are_saved_and_come_back_at_the_next_start(self):
        dash = self.opened(("b2", "a1"))
        was, here = rects(dash), dash.tasks
        self.other(dash)
        dash.drill("b1"); draw(dash)
        self.assertEqual(len(self.raw()["windows"]["beside"]), 2)
        again = self.start()                    # (on the first session)
        self.assertEqual(again.tasks, here)
        self.assertEqual(rects(again), was)
        self.other(again)
        self.assertEqual(set(rects(again)), {"b1", "tree"})

    def test_another_spyrigs_sessions_stay_in_the_file(self):
        one, two = self.opened(("b2",)), self.start()
        self.other(two)
        two.drill("b1"); draw(two)
        self.assertEqual(set(self.raw()["windows"]["beside"]), {"abcdefgh-x", "another-session"})
        one.drill("a1"); draw(one)                          # (it read the file before the other wrote)
        one.remember()
        got = self.raw()["windows"]["beside"]
        self.assertEqual({k: len(v["stands"]) for k, v in got.items()}, {"abcdefgh-x": 2, "another-session": 1})
        self.other(one)
        self.assertEqual(set(rects(one)), {"b1", "tree"}, "the other's, as the file has it now")

    def test_a_filter_hides_no_window_that_comes_back(self):
        self.opened(("b2", "a1"))
        dash = self.start({**json.loads(self.prefs.read_text())})
        dash._procs.clear(); dash._beside.clear(); dash._beside_at = None
        dash._ns_all = dict(dash._ns)
        ns = {"b2": dash._ns["b2"], "main": dash._ns["main"]}
        rec = dash.beside_open(ns)
        self.assertEqual({w.rpartition(":")[2] for w in dash._procs}, {"b2", "a1"})
        self.assertEqual(len(rec["stands"]), 2)

    def test_past_the_most_parked_a_session_comes_back_whole(self):
        dash = self.opened(("b2", "a1", "b1"))
        dash.PROC_KEEP, here, was = 1, dash.tasks, rects(dash)
        self.other(dash)
        self.assertEqual(len(dash._procs), 1)
        dash.tasks = here
        dash.park_procs(); draw(dash)
        self.assertEqual(rects(dash), was)

    def test_restored_from_maximized_after_a_restart_it_has_its_usual_size(self):
        sizes = []
        for restart in (False, True):
            dash = self.opened(("b2", "a1"), raw=TREE_ON)
            if restart:
                dash = self.start(); dash.focus_pane(dash.proc_wid("a1")); draw(dash)
            dash.key("z"); draw(dash)
            dash.desk().command("x", dash.proc_wid("a1")); draw(dash)
            sizes.append(tuple(dash.desk().win_of(dash.proc_wid("a1")).rect)[2:])
        self.assertEqual(sizes[0], sizes[1])

    def test_one_zoomed_in_a_session_left_comes_back_after_a_restart(self):
        for nids in (("b2", "a1"), ("a1",)):
            with self.subTest(open=nids):
                dash = self.opened(nids)
                dash.key("z"); draw(dash)
                self.other(dash)
                dash.drill("b1"); draw(dash)
                again = self.start()
                wid = again.proc_wid("a1")
                self.assertEqual(len(again.proc_windows()), len(nids))
                self.assertTrue(again.proc_maxed(wid))
                again.focus_pane(wid); again.key("esc"); draw(again)
                self.assertEqual(set(rects(again)), {*nids, "tree"})

    # ---------- a place of its own ----------
    def test_one_at_the_right_of_it_all_and_a_strip_come_back_with_the_trees_width(self):
        dash = self.opened(("b2", "a1"))
        self.assertTrue(dash.desk().move_member(dash.proc_wid("b2"), None, "right"))
        dash.entry_op("min", dash.proc_wid("a1")); draw(dash); draw(dash)
        was, here = rects(dash), dash.tasks
        self.assertEqual(rects(self.start()), was)
        self.other(dash)
        dash.drill("b1"); draw(dash)
        dash.tasks = here
        dash.park_procs(); draw(dash)
        self.assertEqual(rects(dash), was)

    def test_one_put_on_the_trees_other_side_comes_back_there(self):
        dash = self.opened(("b2", "a1"))
        wid = dash.proc_wid("a1")
        self.assertTrue(dash.desk().move_member(wid, "tree", "left"))
        draw(dash)
        was = rects(dash)
        self.assertLess(was["a1"][0], was["tree"][0])
        self.assertEqual(rects(self.start()), was)


if __name__ == "__main__":
    unittest.main()
