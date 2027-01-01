"""Click to focus (the owner chose "Select; double-click opens"). A press on a window without the keys
(windows docked together are one) brings it to the front with them and does nothing else; its chrome (title buttons,
title drag, border drag) acts as on any desktop. In the window with the keys a click selects and a double-click (or
Enter) opens."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from test_mouse import draw, press, release, plain
from test_process_windows import proc_dash
from test_sidebar import row_at
from test_tree_drill import beside, standing
from test_window_keys import torn, WID


def spot(dash, lines, w, text=None, meta=None, grip="in"):
    """A cell of window `w` that shows (the Desk's hit there is `w`, with `grip`), off its labels and scroll bars: the
    first of `text` where it shows whole, else the first whose tags satisfy `meta`. (x, y) on the screen."""
    desk, y0 = dash.desk(), dash._ws[0]
    x0, t, ww, hh = w.rect
    mine = lambda x, y: (h := desk.hit(x, y)) is not None and h[0] is w and h[1] == grip
    for y in range(t, t + hh):
        if text is not None:
            i = plain(lines, y + y0).find(text)   # (an emoji-free row: its characters are its cells)
            if i >= 0 and all(mine(x, y) for x in range(i, i + len(text))):
                return i, y + y0
            continue
        for x in range(x0, x0 + ww):
            m = d.hit_at(lines, x, y + y0) or {}
            if mine(x, y) and "label" not in m and "bar" not in m and meta(m):
                return x, y + y0
    return None


def floating_proc(dash, nid="b2"):
    """A process window restored to a normal (floating) window, with the keys."""
    wid = dash.open_proc(nid)
    dash.desk().command("x", wid)
    dash.desk_changed()
    draw(dash)
    return wid


class BackWindows(unittest.TestCase):
    """A press on any part of a window without the keys, off its title line: the window to the front with the keys,
    nothing else (no process window opened, no selection moved, no line lit, no cursor moved)."""

    def assert_nothing_else(self, dash, sel, procs):
        self.assertEqual(dash.sel, sel, "the selection stays")
        self.assertEqual(dash.proc_windows(), procs, "no process window opened")
        self.assertIsNone(dash.__dict__.get("_box_line"), "no line lit")

    def test_cascaded_part_windows_a_click_on_either_only_brings_it_forward(self):
        # the owner's repro: grid, Tab, W u, Tab, W u, W c; a click on a part window's content opened its process
        # window maximized
        dash = torn(proc_dash())
        dash.key("W"); dash.key("c"); dash.key("esc")
        lines = draw(dash)
        desk = dash.desk()
        session, part = desk.win_of(dash.DOC), desk.win_of(WID)
        self.assertEqual(dash.front_window(), WID)
        at = spot(dash, lines, session, meta=lambda m: (m.get("hit") or ("",))[0] == "node")   # (a box's left edge)
        self.assertIsNotNone(at, "the session's window shows past the part window")
        press(dash, lines, *at)
        lines = draw(dash)
        self.assertEqual((dash.front_window(), desk.top()), ("", session))
        self.assertIn(dash.sel, dash.doc_panes())                  # (its keys are on a box of its own, not on the one out)
        self.assert_nothing_else(dash, dash.sel, [])
        at = spot(dash, lines, part, "b2 line")
        self.assertIsNotNone(at, "the part window shows past the session's")
        press(dash, lines, *at)
        lines = draw(dash)
        self.assertEqual((dash.front_window(), desk.top()), (WID, part))
        self.assert_nothing_else(dash, "b2", [])
        dash._click = None
        at = spot(dash, lines, part, "b2 line")
        press(dash, lines, *at)                                    # now it has the keys: a click selects the line
        self.assertIsNotNone(dash.box_line("b2"))
        self.assertEqual(dash.proc_windows(), [])
        press(dash, lines, *at)                                    # and a double-click opens it
        self.assertEqual(dash.proc_windows(), [dash.proc_wid("b2")])

    def test_a_double_click_on_a_back_window_brings_it_forward_and_selects_but_opens_nothing(self):
        dash = torn(proc_dash())
        dash.front(""); lines = draw(dash)
        at = spot(dash, lines, dash.desk().win_of(WID), "b2 line")
        press(dash, lines, *at)
        press(dash, lines, *at)                                    # the second press is a single click
        self.assertEqual(dash.front_window(), WID)
        self.assertIsNotNone(dash.box_line("b2"))
        self.assertEqual(dash.proc_windows(), [])

    def test_the_session_window_behind_a_floating_process_window(self):
        dash = proc_dash()
        wid = floating_proc(dash)
        lines = draw(dash)
        self.assertEqual(dash.front_window(), wid)
        session = dash.desk().win_of(dash.DOC)
        for text in ("QUESTION", "waiting"):                       # a line in a box (main's, gate web's)
            with self.subTest(on=text):
                dash.focus_pane(wid); lines = draw(dash)
                at = spot(dash, lines, session, text)
                self.assertIsNotNone(at)
                press(dash, lines, *at)
                draw(dash)
                self.assertEqual(dash.front_window(), "")
                self.assert_nothing_else(dash, "b2", [wid])

    def test_a_back_process_windows_listing(self):
        dash = proc_dash()
        wid = floating_proc(dash)
        z = dash._procs[wid]["z"]
        cursor = z["cursor"]
        dash.front(""); lines = draw(dash)
        at = spot(dash, lines, dash.desk().win_of(wid), "b2 line")
        self.assertIsNotNone(at)
        press(dash, lines, *at)
        draw(dash)
        self.assertEqual((dash.front_window(), z["cursor"]), (wid, cursor), "to the front, its cursor where it was")
        self.assertEqual(dash.proc_windows(), [wid])

    def test_a_tree_row_in_a_back_window(self):
        dash = beside(keys="boxes")
        wid = floating_proc(dash, "a1")
        lines = draw(dash)
        self.assertEqual((dash.front_window(), dash.sel), (wid, "a1"))
        x, y = row_at(dash, lines, "gate web")
        press(dash, lines, x + 4, y)
        draw(dash)
        self.assertEqual(dash.front_window(), "tree", "the keys on the tree, in the session's window")
        self.assertEqual((dash.sel, standing(dash), dash.proc_windows()), ("a1", None, [wid]), "nothing else")

    def test_the_tree_out_on_its_own_behind_the_session_window(self):
        dash = beside(keys="tree")
        dash.key("W"); dash.key("u"); dash.key("esc")
        lines = draw(dash)
        tree = dash.desk().win_of(dash.TREE)
        self.assertIsNot(tree, dash.desk().win_of(dash.DOC), "a window of its own")
        dash.front(""); lines = draw(dash)
        at = spot(dash, lines, tree, "gate web")
        self.assertIsNotNone(at)
        press(dash, lines, *at)
        draw(dash)
        self.assertEqual(dash.front_window(), dash.TREE)
        self.assert_nothing_else(dash, "b2", [])

    def test_a_floating_dialog_without_the_keys(self):
        dash = proc_dash()
        dash.key("?"); lines = draw(dash)
        cur = dash.help_cur
        dash.front(""); lines = draw(dash)
        w = dash.desk().win_of("help")
        at = spot(dash, lines, w, meta=lambda m: (m.get("hit") or ("",))[0] == "hitem" and m["hit"][1] != cur)
        self.assertIsNotNone(at)
        press(dash, lines, *at)
        draw(dash)
        self.assertEqual((dash.front_window(), dash.help_cur), ("help", cur), "to the front, its cursor where it was")

    def test_its_title_buttons_still_act(self):
        dash = torn(proc_dash())
        dash.front(""); lines = draw(dash)
        part = dash.desk().win_of(WID)
        x0, t, ww, _ = part.rect
        x = next(x for x in range(x0, x0 + ww) if (dash.desk().hit(x, t) or (None, ""))[1] == "min")
        press(dash, lines, x, t + dash._ws[0])
        draw(dash)
        self.assertTrue(dash.desk().win_of(WID).min, "its - minimized it")

    def test_its_title_still_drags(self):
        dash = torn(proc_dash())
        dash.front(""); lines = draw(dash)
        part = dash.desk().win_of(WID)
        x0, t = part.rect[0], part.rect[1]
        x = next(x for x in range(x0, x0 + part.rect[2]) if (dash.desk().hit(x, t) or (None, ""))[1] == "move")
        y = t + dash._ws[0]
        ev = d.Mouse("press", x, y, 0); ev.hit = d.hit_at(lines, x, y)
        dash.key(ev)
        release(dash, x + 6, y + 2, kind="drag")
        release(dash, x + 6, y + 2)
        draw(dash)
        self.assertEqual(dash.front_window(), WID)
        self.assertEqual(dash.desk().win_of(WID).rect[:2], [x0 + 6, t + 2])


class FrontWindow(unittest.TestCase):
    """In the window with the keys a click selects, a double-click opens."""

    def test_a_click_on_a_box_line_lights_it_and_enter_opens_it_there(self):
        for theme in ("phosphor", "mono", "terminal"):
            with self.subTest(theme=theme):
                dash = proc_dash(theme=theme)
                dash.sel = "main"; lines = draw(dash)
                at = spot(dash, lines, dash.desk().win_of(dash.DOC), "b2 line 77")
                x = plain(lines, at[1]).find("b2 line 77")
                press(dash, lines, x + 1, at[1])
                lines = draw(dash)
                self.assertEqual((dash.sel, dash.box_line("b2"), dash.proc_windows()), ("b2", 77, []))
                seg_x, style = 0, None
                for s in lines[at[1]]:
                    if s.control:
                        continue
                    if seg_x <= x + 1 < seg_x + s.cell_length:
                        style = s.style
                        break
                    seg_x += s.cell_length
                self.assertTrue(style is not None and style.reverse, "the line clicked is lit")
                dash.key("enter")
                wid = dash.proc_wid("b2")
                self.assertEqual(dash._procs[wid]["z"]["cursor"], 77)

    def test_the_line_lit_is_let_go_when_another_box_is_selected(self):
        dash = proc_dash()
        lines = draw(dash)
        at = spot(dash, lines, dash.desk().win_of(dash.DOC), "b2 line 77")
        press(dash, lines, *at)
        self.assertEqual(dash.box_line("b2"), 77)
        dash.sel = "a1"; draw(dash)
        dash.sel = "b2"; draw(dash)
        self.assertIsNone(dash.box_line("b2"))
        dash.key("enter")
        self.assertNotEqual(dash._procs[dash.proc_wid("b2")]["z"]["cursor"], 77, "Enter: as before a line was clicked")


if __name__ == "__main__":
    unittest.main()
