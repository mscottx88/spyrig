"""A process's details are a window (story 2.6): docked under the listing when the process opens; a line opened (Enter, a
double-click, Process > Zoom) brings them out as a window of their own, which follows the listing's cursor, names the
process and the line, and wraps, finds and copies as the docked ones do. Closed there they open there again; saved, they
are where they were at the next start."""
import sys, unittest, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from rich.text import Text
from test_frame import LOOKS, button, down, drag
from test_mouse import draw, find, plain, press
from test_process_windows import docked_a1, proc_dash, window_keys, zlist_at
from test_saved_group import Base
from test_shared_borders import label_cell


def screen(lines):
    return "\n".join(plain(lines, y) for y in range(len(lines)))


def opened(nid="b2", *keys, **kw):
    """(the dashboard with process `nid`'s window open and `keys` typed there, the window's id, its details' id)"""
    dash = proc_dash(**kw)
    wid = dash.open_proc(nid)
    draw(dash)
    for k in keys:
        dash.key(k)
        draw(dash)
    return dash, wid, f"{wid}/detail"


def on_details(dash, lines, det):
    """The title line of the details ("": not on screen)."""
    r = dash._rects.get(det)
    return "" if r is None else plain(lines, dash._ws[0] + r[1])[r[0]:r[0] + r[2]]


class OpenALine(unittest.TestCase):
    def out(self, dash, wid, line, name="test:all"):
        """The details are out on `line` (from 0), with the keys, the listing alone in the process window."""
        det = f"{wid}/detail"
        lines = draw(dash)
        self.assertEqual((dash.part_window(det), dash.front_window(), dash.active_pane()), (det, det, det))
        w = dash.desk().win_of(det)
        self.assertEqual((w.max, w.min, w.dock), (False, False, None))
        self.assertEqual(dash.grid_of(wid).open_panes(), [f"{wid}/list"])
        self.assertIn(f"details · {name} · line {line + 1}", on_details(dash, lines, det))
        self.assertIn(f"line {line} in full", screen(lines))
        return lines

    def test_a_process_opens_with_its_details_docked_under_the_listing(self):
        dash, wid, det = opened()
        lines = draw(dash)
        self.assertIsNone(dash.part_window(det))
        self.assertEqual(sorted(dash.grid_of(wid).open_panes()), [det, f"{wid}/list"])
        self.assertIn("details · line 80 ", on_details(dash, lines, det))            # docked: no process named

    def test_enter_opens_the_line(self):
        dash, wid, _det = opened("b2", "up", "up", "enter")
        self.out(dash, wid, 77)

    def test_enter_on_the_docked_details_brings_them_out_too(self):
        dash, wid, _det = opened("b2", "up", "next", "enter")
        self.out(dash, wid, 78)

    def test_process_zoom_in_the_menu_opens_the_line(self):
        dash, wid, _det = opened("b2", "up")
        dash.menu_do(("main", "z"))
        self.out(dash, wid, 78)

    def test_a_double_click_opens_the_line_a_click_only_selects_it(self):
        dash, wid, det = opened()
        lines = draw(dash)
        x, y = zlist_at(lines, wid)
        press(dash, lines, x + 3, y + 2)
        self.assertIsNone(dash.part_window(det))
        cur = dash._procs[wid]["z"]["cursor"]
        press(dash, draw(dash), x + 3, y + 2)
        self.out(dash, wid, cur)

    def test_two_clicks_on_two_lines_open_nothing(self):
        dash, wid, det = opened()
        lines = draw(dash)
        x, y = zlist_at(lines, wid)
        press(dash, lines, x + 3, y + 2)
        press(dash, draw(dash), x + 3, y + 4)
        self.assertIsNone(dash.part_window(det))

    def test_the_line_opened_shows_beside_the_details(self):
        for n in (1, 35):                                                       # near the bottom, near the top
            with self.subTest(up=n):
                dash, wid, det = opened("b2", *["up"] * n)
                dash.key("enter")
                lines = draw(dash)
                row = next(y for y in range(len(lines)) if plain(lines, y)[2:].startswith(f"b2 line {79 - n} "))
                x, y, w, h = dash._rects[det]
                self.assertFalse(y <= row - dash._ws[0] < y + h, (row, dash._rects[det]))

    def test_with_nothing_listed_enter_opens_nothing(self):
        dash, wid, det = opened("b2", "/", *"zzz", "enter")
        dash.key("enter")
        draw(dash)
        self.assertIsNone(dash.part_window(det))

    def test_out_already_the_line_brings_them_forward(self):
        dash, wid, det = opened("b2", "enter", "esc", "up")
        self.assertEqual(dash.front_window(), wid)
        rect = dash._rects[det]
        dash.key("enter")
        self.out(dash, wid, 78)
        self.assertEqual(dash._rects[det], rect)

    def test_with_the_listing_out_the_line_goes_to_the_details_in_the_process_window(self):
        dash, wid, det = opened()
        lst = f"{wid}/list"
        press(dash, draw(dash), *label_cell(dash, draw(dash), lst))
        window_keys(dash, "u")
        draw(dash)
        self.assertEqual((dash.part_window(lst), dash.front_window()), (lst, lst))
        dash.key("up"); dash.key("enter")
        lines = draw(dash)
        self.assertEqual((dash.front_window(), dash.active_pane(), dash.part_window(det)), (wid, det, None))
        self.assertIn("line 78 in full", screen(lines))

    def test_undo_docks_them_back(self):
        dash, wid, det = opened()
        was = {k: v for k, v in dash._rects.items() if k.startswith(wid)}
        dash.key("enter"); draw(dash)
        window_keys(dash, "z"); draw(dash)
        self.assertIsNone(dash.part_window(det))
        self.assertEqual({k: v for k, v in dash._rects.items() if k.startswith(wid)}, was)

    def test_reset_docks_them_back(self):
        dash, wid, det = opened("b2", "enter")
        window_keys(dash, "r"); draw(dash)
        self.assertIsNone(dash.part_window(det))
        self.assertEqual(sorted(dash.grid_of(wid).open_panes()), [det, f"{wid}/list"])

    def test_in_a_docked_window(self):
        dash = proc_dash()
        wid, _ = docked_a1(dash)
        dash.key("enter")
        lines = draw(dash)
        det = f"{wid}/detail"
        self.assertEqual((dash.part_window(det), dash.front_window()), (det, det))
        self.assertRegex(on_details(dash, lines, det), r"details · Imp.*… · line 80 ")   # cut short: the number shows
        self.assertIn("a1 line 79 in full", screen(lines))

    def test_on_a_small_screen_and_in_every_look(self):
        for theme, icons in LOOKS:
            for w, h in ((160, 45), (78, 24), (46, 24)):
                with self.subTest(theme=theme, icons=icons, size=(w, h)):
                    dash = proc_dash(theme=theme, icons=icons)
                    wid = dash.open_proc("b2")
                    draw(dash, w, h)
                    dash.key("enter")
                    lines = draw(dash, w, h)
                    x, y, ww, hh = dash._rects[f"{wid}/detail"]
                    self.assertTrue(x >= 0 and y >= 0 and x + ww <= w and y + hh <= dash._ws[1], (x, y, ww, hh))
                    self.assertIn("line 80", on_details(dash, lines, f"{wid}/detail"))


class WhileOut(unittest.TestCase):
    def test_they_follow_the_listings_line_and_stay_in_view(self):
        dash, wid, det = opened("b2", "enter", "esc")
        self.assertEqual((dash.front_window(), dash.active_pane()), (wid, f"{wid}/list"))   # Esc: back to the listing
        dash.key("up"); dash.key("up")
        lines = draw(dash)
        self.assertIn("details · test:all · line 78", on_details(dash, lines, det))
        self.assertIn("b2 line 77 in full", screen(lines))                      # over the maximized listing
        x, y = zlist_at(lines, wid)
        press(dash, lines, x + 3, y)
        lines = draw(dash)
        cur = dash._procs[wid]["z"]["cursor"]
        self.assertLess(cur, 77)
        self.assertIn(f"line {cur + 1}", on_details(dash, lines, det))
        self.assertIn(f"b2 line {cur} in full", screen(lines))

    def test_new_output_moves_them_while_the_listing_follows(self):
        dash, wid, det = opened("b2", "enter")
        dash._ns["b2"].lines.append(Text("b2 line 80"))
        dash._ns["b2"].details.append("b2 line 80 in full")
        self.assertIn("b2 line 80 in full", screen(draw(dash)))

    def test_they_follow_their_own_process_only(self):
        dash, wid, det = opened("b2", "enter")
        a1 = dash.open_proc("a1")
        draw(dash)
        dash.key("up"); draw(dash)
        self.assertEqual(sorted(dash.grid_of(a1).open_panes()), [f"{a1}/detail", f"{a1}/list"])   # docked, as ever
        self.assertEqual(dash._procs[wid]["z"]["cursor"], 79)
        dash.key("enter")
        lines = draw(dash)
        self.assertEqual({det, f"{a1}/detail"}, set(dash.part_windows()))       # one for each process window
        self.assertIn("a1 line 78 in full", screen(lines))

    def test_the_reading_keys_do_what_they_do_docked(self):
        copied = []
        for out in (False, True):
            with self.subTest(out=out):
                dash, wid, det = opened("b2", "enter" if out else "next")
                z = dash._procs[wid]["z"]
                self.assertEqual((dash.active_pane(), z["focus"]), (det, "detail"))
                was = dash.opt("wrap_details")
                dash.key("u")
                self.assertNotEqual(dash.opt("wrap_details"), was)
                self.assertIn("no wrap", on_details(dash, draw(dash), det))
                dash.key("u")
                with unittest.mock.patch.object(d, "copy_to_clipboard", lambda text, *a, **k: copied.append(text)):
                    dash.key("y")
                for k in ("/", *"full"):
                    dash.key(k)
                self.assertIn("match 1 of 1", screen(draw(dash)))
                dash.key("enter"); dash.key("esc"); draw(dash)                  # kept, then cleared: still there
                self.assertEqual(dash.active_pane(), det)
        self.assertEqual(len(copied), 2)
        self.assertEqual(copied[0], copied[1])                                  # the same text, docked and out

    def test_z_and_q_act_on_their_own_window(self):
        dash, wid, det = opened("b2", "enter")
        dash.key("z"); draw(dash)
        self.assertTrue(dash.desk().win_of(det).max)
        dash.key("z"); draw(dash)
        self.assertFalse(dash.desk().win_of(det).max)
        dash.key("q"); lines = draw(dash)
        self.assertEqual((dash.part_window(det), dash.front_window(), dash.proc_windows()), (None, wid, [wid]))
        self.assertEqual(on_details(dash, lines, det), "")

    def test_closed_there_they_open_there_again(self):
        for way in ("enter", "panes", "x"):
            with self.subTest(way=way):
                dash, wid, det = opened("b2", "enter")
                window_keys(dash, "left", "down"); lines = draw(dash)
                rect = dash._rects[det]
                press(dash, lines, *button(dash, det, "close")) if way == "x" else dash.key("q")
                draw(dash)
                self.assertNotIn(det, dash._rects)
                self.assertNotIn(det, [w["on"] for w in dash.window_rows()])       # nothing left on the window list
                row = next(w for w in dash.proc_part_rows(wid) if w["on"] == det)   # View > Panes has them, closed
                self.assertEqual((row["state"], row["member"], dash.pane_name(det)), ("closed", wid, "details"))
                dash.show_pane(det) if way == "panes" else dash.key("enter")
                draw(dash)
                self.assertEqual((dash._rects[det], dash.front_window()), (rect, det))

    def test_closing_the_process_window_closes_them(self):
        dash, wid, det = opened("b2", "enter", "esc")
        dash.key("q"); draw(dash)
        self.assertEqual((dash.proc_windows(), dash.part_windows()), ([], []))
        dash.open_proc("b2"); draw(dash)
        self.assertIsNone(dash.part_window(det))                                # opened again: docked

    def test_dragged_out_and_back_by_their_name(self):
        dash, wid, det = opened()
        lab = label_cell(dash, draw(dash), det)
        drag(dash, lab, (lab[0] + 10, lab[1] - 6), (60, dash._ws[0] + 9))       # the middle of the listing
        self.assertEqual((dash.part_window(det), dash._rects[det][1]), (det, 9))

    def test_docked_into_a_window_their_name_pulls_them_out(self):
        for part in ("detail", "list"):
            with self.subTest(part=part):
                dash, wid, _det = opened()
                p = f"{wid}/{part}"
                dash.focus_pane(p); draw(dash)
                self.assertTrue(dash.tear_off(p, ("float",), [20, 5, 80, 15], dash.pane_undo(owner=wid)))
                draw(dash)
                window_keys(dash, "d")
                lab = label_cell(dash, draw(dash), p)
                self.assertEqual(dash.desk().host_of(p), wid)
                drag(dash, lab, (lab[0] + 5, lab[1] + 3), (30, dash._ws[0] + 14))
                self.assertIsNone(dash.desk().host_of(p))
                self.assertEqual(dash.part_window(p), p)
                self.assertNotIn(p, dash.grid_of(wid).open_panes())             # one of it, not two

    def test_an_undo_after_their_process_window_closed_does_not_bring_them_back(self):
        dash, wid, det = opened("b2", "enter")
        window_keys(dash, "r"); draw(dash)                                      # (its undo step holds them out)
        dash.focus_pane(wid); dash.close_pane(wid); draw(dash)
        window_keys(dash, "z"); draw(dash)
        dash.open_proc("b2"); draw(dash)
        self.assertIsNone(dash.part_window(det))
        dash.key("enter"); draw(dash)
        self.assertEqual((dash.part_window(det), dash.grid_of(wid).open_panes()), (det, [f"{wid}/list"]))

    def test_process_zoom_opens_the_line_with_a_find_kept_in_the_details(self):
        dash, wid, det = opened("b2", "next", "/", *"full", "enter")
        dash.menu_do(("main", "z")); draw(dash)
        self.assertEqual(dash.part_window(det), det)

    def test_a_window_too_small_for_both_shows_the_one_with_the_keys(self):
        dash, wid, det = opened("b2", "next")
        for h, there in ((45, {det, f"{wid}/list"}), (11, {det})):
            draw(dash, 160, h)
            self.assertEqual({k for k in dash._rects if k.startswith(wid + "/")}, there)
        dash.key("prev")
        draw(dash, 160, 11)
        self.assertEqual({k for k in dash._rects if k.startswith(wid + "/")}, {f"{wid}/list"})


class SavedOut(Base):
    def test_out_when_it_quit_they_are_there_at_the_next_start(self):
        dash = self.start(sidebar=False)
        wid = dash.open_proc("b2")
        det = f"{wid}/detail"
        draw(dash)
        self.keys(dash, "enter", "W", "left", "down", "esc")
        rect = dash._rects[det]
        again = self.start(sidebar=False)
        self.assertEqual((again.part_window(det), again._rects[det]), (det, rect))
        self.assertEqual(again.grid_of(wid).open_panes(), [f"{wid}/list"])

    def test_a_listing_pulled_out_by_an_earlier_version_loads_as_it_was(self):
        """The saved shape of 0.2.6: the split has the listing closed, the group its window."""
        nid = "main"
        wid = proc_dash().proc_wid(nid)
        lst, det = f"{wid}/list", f"{wid}/detail"
        saved = {"zoom": {"panes": {"trees": {}, "closed": ["zoom:list"], "collapsed": [], "max": None,
                                    "panes": ["zoom:detail", "zoom:list"]}},
                 "group": {"parts": {lst: {"free": [0.125, 0.075, 0.5625, 0.5]}},
                           "procs": {wid: {"free": [0.1, 0.1, 0.8, 0.8], "max": True}}}}
        dash = self.start(windows_=saved)
        self.assertEqual((dash.part_window(lst), dash.part_window(det), dash.proc_windows()), (lst, None, [wid]))
        self.assertEqual({k: v for k, v in dash._rects.items() if k.startswith(wid)},
                         {wid: (0, 0, 160, 40), lst: (20, 3, 90, 20), det: (0, 0, 160, 40)})

    def test_the_next_process_window_has_its_details_docked(self):
        """The split saved with another window's details out, or closed there, leaves a new one's at home."""
        for keys in (("enter",), ("enter", "q")):
            with self.subTest(keys=keys):
                self.prefs.unlink(missing_ok=True)
                dash = self.start(sidebar=False)
                wid = dash.open_proc("b2"); draw(dash)
                self.assertTrue(dash.grid_of(wid).grow(f"{wid}/list", "col", 2))
                self.keys(dash, *keys)
                dash.save_panes(wid)
                a1 = dash.open_proc("a1"); draw(dash)
                self.assertEqual(sorted(dash.grid_of(a1).open_panes()), [f"{a1}/detail", f"{a1}/list"])


if __name__ == "__main__":
    unittest.main()
