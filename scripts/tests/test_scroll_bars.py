"""Every scroll bar drags: real press / drag / release events on each kind of pane; the thumb stays under the pointer, the content follows
before the release, a press on the track pages, and Esc puts the view back."""
import sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
from rich.text import Text
from test_frame import LOOKS, dash_in, down, zoom_dash
from test_mouse import draw, opened, plain, press, release
from test_viewer import viewer_dash
from proc_help import proc_wid, proc_z


def box_dash(**kw):
    dash = dash_in(**kw)
    dash._ns["b2"].lines = [Text(f"line {i}") for i in range(80)]
    return dash


def many(dash, name):
    """An open list with more rows than fit."""
    if name == "info":   # the test lock's rows, which this machine may or may not have
        dash.lock_line = lambda: None
        dash.lock_info = dict(holders=[("full", "main", "npm test", 5.0)], waiters=[("full", f"a{i}", "npm test", 5.0) for i in range(12)])
    elif name == "waits":
        one = dash.wait_items()[0]
        dash.wait_items = lambda now=None: [dict(one, node=f"n{i}", what=f"wait {i}") for i in range(40)]
    elif name == "layouts":
        dash.layouts_saved = lambda: {f"layout {i}": {} for i in range(40)}
        dash.layouts_again()
    elif name == "picker":
        one = dash.picker["rows"][0]
        dash.picker["rows"] = [dict(one, tasks=Path(f"/tmp/s{i}/tasks"), id=f"s{i}") for i in range(40)]
    elif name == "overview":
        rows = dash.overview["rows"]
        dash.overview["rows"] = [rows[i % len(rows)] for i in range(40)]
    return dash


def screen_dash(name):
    def make(theme="phosphor", icons="emoji"):
        dash = opened(name, icons)
        ns = dash._ns
        dash.set_theme(theme)
        dash._ns = ns
        return many(dash, name)
    return make


def sidebar_dash(**kw):
    """The grid with the sidebar (the process tree) on."""
    dash = dash_in(**kw)
    dash.sidebar = True
    return dash


def zoom_text_dash(**kw):
    dash = zoom_dash(**kw)
    dash._ns["b2"].details = ["\n".join(f"part {k} of {i}" for k in range(60)) for i in range(80)]
    return dash


# pane -> (make, size, the state its view is kept in: what Esc puts back)
PANES = {("box", "b2"): (box_dash, (160, 45), lambda x: x.box_scroll("b2")),
         # (the sidebar at 120x16: a 9-row bar; at 100x9 it is 2 rows, where the short-bar rule below applies)
         ("tree",): (sidebar_dash, (120, 16), lambda x: (x._tree_top, x.sel)),
         ("zoom",): (zoom_dash, (120, 40), lambda x: (proc_z(x)["top"], proc_z(x)["cursor"], proc_z(x)["follow"])),
         ("info",): (screen_dash("info"), (100, 14), lambda x: (x.info["top"], x.info["i"], x.info.get("head"))),
         ("settings",): (screen_dash("settings"), (100, 24), lambda x: (x.settings["top"], x.settings["i"], x.settings.get("head"))),
         ("help",): (screen_dash("help"), (100, 24), lambda x: (x.help_top, x.help_at)),
         ("timeline",): (screen_dash("timeline"), (120, 40), lambda x: x.timeline["top"]),
         ("waits",): (screen_dash("waits"), (120, 24), lambda x: (x.waits["top"], x.waits["i"])),
         ("picker",): (screen_dash("picker"), (120, 24), lambda x: (x.picker["top"], x.picker["i"])),
         ("overview",): (screen_dash("overview"), (120, 24), lambda x: (x.overview["top"], x.overview["i"])),
         ("layouts",): (screen_dash("layouts"), (120, 24), lambda x: (x.layouts["top"], x.layouts["i"]))}


def bar_cells(lines, pane):
    """The bar's cells on the screen, top to bottom: (x, y, glyph)."""
    out = []
    for y in range(len(lines)):
        x = 0
        for s in lines[y]:
            if s.control:
                continue
            if s.style is not None and s.style.meta and s.style.meta.get("bar", (None,))[0] == pane:
                out.append((x, y, s.text[0]))
            x += s.cell_length
    return out


def thumb(lines, pane):
    """The thumb's rows on the screen."""
    return [y for _x, y, ch in bar_cells(lines, pane) if ch in "█#"]   # (the ascii set's thumb: #)


class ScrollBars(unittest.TestCase):
    def each(self, looks=(("phosphor", "emoji"),), panes=PANES):
        for theme, icons in looks:
            for pane in panes:
                make, (w, h), state = PANES[pane]
                with self.subTest(pane=pane, theme=theme, icons=icons):
                    dash = make(theme=theme, icons=icons)
                    draw(dash, w, h)
                    if pane == ("zoom",):   # a process window's listing: its bar carries its window (redesign phase 2)
                        pane = ("zoom", proc_wid(dash))
                    yield pane, dash, (lambda: draw(dash, w, h)), state

    def test_the_thumb_follows_the_pointer_and_the_content_with_it_before_the_release(self):
        for pane, dash, frame, state in self.each(LOOKS):
            lines = frame()
            cells, at = bar_cells(lines, pane), thumb(lines, pane)
            self.assertTrue(at)
            top, bottom = cells[0][1], cells[-1][1]
            grab = len(at) // 2                                   # pressed in the thumb's middle
            down(dash, lines, cells[0][0], at[grab])
            for y in [*range(top, bottom + 1, 3), *range(bottom, top - 1, -4), top - 9, bottom + 9, top]:
                release(dash, 3, y, kind="drag")                  # (the pointer off the bar's column)
                got = thumb(frame(), pane)
                self.assertEqual(got[0], max(top, min(bottom + 1 - len(at), y - grab)), f"{y} in {top}-{bottom}")
                if y == bottom + 9:
                    self.assertEqual(dash._bars[pane][2], dash._bars[pane][1] - dash._bars[pane][0])   # its very end
            self.assertEqual(dash._bars[pane][2], 0)
            self.assertIsNone(dash.desk().drag)                   # no window moved or resized
            release(dash, 3, top)
            self.assertIsNone(dash.bar_drag)
            release(dash, 3, bottom, kind="drag")                 # after the release nothing follows
            frame()
            self.assertEqual(dash._bars[pane][2], 0)

    def test_esc_during_a_drag_puts_the_view_back(self):
        for pane, dash, frame, state in self.each():
            lines = frame()
            cells, at, was = bar_cells(lines, pane), thumb(lines, pane), state(dash)
            far = cells[0][1] if at[-1] == cells[-1][1] else cells[-1][1]
            down(dash, lines, cells[0][0], at[0])
            release(dash, cells[0][0], far, kind="drag")
            frame()
            self.assertNotEqual(state(dash), was)
            opened_screen = dash.overlay_name()
            dash.key("esc")
            self.assertEqual(state(dash), was)
            self.assertEqual(dash.overlay_name(), opened_screen)   # Esc did nothing else
            release(dash, cells[0][0], far, kind="drag")           # the button is still down: nothing follows
            frame()
            self.assertEqual(state(dash), was)

    def test_on_a_short_bar_a_thumb_already_drawn_at_the_top_still_drags_to_line_0(self):
        """One row of a 2-row bar stands for lines 0-4: the view on line 4 draws its thumb at the top, and a drag to
        the top must still show line 0; back on the row it was pressed on, the view goes back to line 4."""
        pane, (w, h) = ("tree",), (100, 9)
        dash = sidebar_dash()
        lines = draw(dash, w, h)
        height, total, first = dash._bars[pane]
        cells, at = bar_cells(lines, pane), thumb(lines, pane)
        self.assertEqual((height, first, at[0]), (2, 4, cells[0][1]))   # the case: lines below the top, thumb at the top
        down(dash, lines, cells[0][0], at[0])
        release(dash, 3, cells[0][1] - 5, kind="drag")
        draw(dash, w, h)
        self.assertEqual(dash._bars[pane][2], 0)
        release(dash, 3, at[0], kind="drag")
        draw(dash, w, h)
        self.assertEqual(dash._bars[pane][2], first)
        release(dash, 3, at[0])
        self.assertIsNone(dash.bar_drag)

    def test_a_box_following_its_output_keeps_following_when_it_grows_during_a_drag(self):
        """The press row's line is put back only while the content is the size it was at the press: a box at the bottom
        that gets new output while its thumb is held keeps following, whether the pointer only slid sideways on the
        press row or went up and came back to it."""
        pane, (w, h) = ("box", "b2"), (160, 45)
        for away in (0, 3):
            with self.subTest(away=away):
                dash = box_dash()
                lines = draw(dash, w, h)
                cells, at = bar_cells(lines, pane), thumb(lines, pane)
                self.assertEqual(dash.box_scroll("b2"), 0)                 # following
                down(dash, lines, cells[0][0], at[-1])
                if away:
                    release(dash, 3, at[-1] - away, kind="drag")
                    draw(dash, w, h)
                    self.assertGreater(dash.box_scroll("b2"), 0)
                dash._ns["b2"].lines = dash._ns["b2"].lines + [Text(f"new {i}") for i in range(20)]
                draw(dash, w, h)
                release(dash, cells[0][0] - 3, at[-1], kind="drag")   # back on (or still on) the press row
                draw(dash, w, h)
                self.assertEqual(dash.box_scroll("b2"), 0)
                release(dash, 3, at[-1])
                dash._ns["b2"].lines = dash._ns["b2"].lines + [Text("newer")]
                lines = draw(dash, w, h)
                self.assertTrue(any("newer" in plain(lines, y) for y in range(len(lines))))

    def test_a_press_on_the_track_moves_a_page(self):
        for pane, dash, frame, _state in self.each():
            lines = frame()
            cells = bar_cells(lines, pane)
            down(dash, lines, cells[0][0], thumb(lines, pane)[0])   # to the top
            release(dash, 0, -9, kind="drag"); release(dash, 0, 0)
            lines = frame()
            height, total, _ = dash._bars[pane]
            down(dash, lines, cells[-1][0], cells[-1][1]); release(dash, *cells[-1][:2])
            lines = frame()
            self.assertEqual(dash._bars[pane][2], min(total - height, height - 1))
            if thumb(lines, pane)[0] > cells[0][1]:
                down(dash, lines, *cells[0][:2]); release(dash, *cells[0][:2])
                frame()
                self.assertEqual(dash._bars[pane][2], 0)

    def test_a_list_keeps_its_selection_in_view(self):
        for pane, dash, frame, _state in self.each(panes=[("tree",), ("waits",), ("picker",), ("overview",), ("layouts",), ("settings",), ("help",)]):
            lines = frame()
            cells = bar_cells(lines, pane)
            down(dash, lines, cells[0][0], thumb(lines, pane)[0])
            release(dash, 0, 99, kind="drag")
            frame()
            first = dash._bars[pane][2]
            frame()
            self.assertEqual(dash._bars[pane][2], first)            # follow_view does not pull it back
            self.assertEqual(first, dash._bars[pane][1] - dash._bars[pane][0])
            if pane == ("picker",):
                self.assertEqual(dash.previewed[-1], dash.picker["rows"][dash.picker["i"]]["tasks"])

    def test_a_box_and_zoom_stop_following_and_follow_again_at_the_bottom(self):
        for pane, dash, frame, _state in self.each(panes=[("box", "b2"), ("zoom",)]):
            lines = frame()
            cells, at = bar_cells(lines, pane), thumb(lines, pane)
            shows = lambda what: any(what in plain(frame(), y) for y in range(len(lines)))
            down(dash, lines, cells[0][0], at[0])
            release(dash, 0, cells[0][1], kind="drag")
            dash._ns["b2"].lines = dash._ns["b2"].lines + [Text("line 80")]
            if pane == ("box", "b2"):
                self.assertGreater(dash.box_scroll("b2"), 0)
            else:
                self.assertFalse(proc_z(dash)["follow"])
            self.assertFalse(shows("line 80"))
            release(dash, 0, 99, kind="drag"); release(dash, 0, 99)
            self.assertTrue(shows("line 80"))
            dash._ns["b2"].lines = dash._ns["b2"].lines + [Text("line 81")]
            self.assertTrue(shows("line 81"))

    def test_the_viewer_and_zooms_full_text(self):
        with tempfile.TemporaryDirectory() as t:
            dash, _out = viewer_dash(Path(t))
            dash.a.animate, dash.a.mouse, dash.a.mouse_tty, dash.a.motion = True, True, True, "off"
            dash.key("e")
            self.check_drag(dash, ("viewer",), lambda: (dash.viewer["top"], dash.viewer["follow"]))
        dash = zoom_text_dash()
        self.check_drag(dash, ("text", proc_wid(dash)), lambda: proc_z(dash)["dscroll"])

    def check_drag(self, dash, pane, state):
        frame = lambda: draw(dash, 120, 40)
        lines = frame()
        cells, at, was = bar_cells(lines, pane), thumb(lines, pane), state()
        far = cells[0][1] if at[0] > cells[0][1] else cells[-1][1]
        down(dash, lines, cells[0][0], at[0])
        release(dash, 0, far, kind="drag")
        self.assertIn(far, thumb(frame(), pane))
        self.assertNotEqual(state(), was)
        dash.key("esc")
        frame()
        self.assertEqual(state(), was)

    def test_the_bar_wins_over_its_window_and_gives_it_the_keys(self):
        dash = box_dash()
        lines = draw(dash)
        cells = bar_cells(lines, ("box", "b2"))
        self.assertNotEqual(dash.sel, "b2")
        rects = dict(dash._rects)
        down(dash, lines, cells[-1][0], cells[-1][1])
        release(dash, cells[-1][0] + 5, cells[0][1], kind="drag")
        draw(dash)
        self.assertEqual(dash.sel, "b2")
        self.assertEqual(dash._rects, rects)

    def test_a_lost_focus_and_a_resize_drop_it(self):
        dash = box_dash()
        for k in ("resize", "focus_out"):
            dash.key("focus_in")
            lines = draw(dash)
            cells = bar_cells(lines, ("box", "b2"))
            down(dash, lines, cells[0][0], thumb(lines, ("box", "b2"))[0])
            self.assertIsNotNone(dash.bar_drag)
            dash.key(k)
            self.assertIsNone(dash.bar_drag)
            release(dash, cells[0][0], 0)              # (then the button comes up: else the next press is a whole click)

    def test_no_tags_without_the_mouse(self):
        dash = box_dash()
        dash.a.mouse = False
        self.assertEqual(bar_cells(draw(dash), ("box", "b2")), [])

    def test_first_is_the_inverse_of_the_thumb(self):
        for height in (2, 3, 7, 20, 41):
            for total in (height + 1, height + 2, height * 2, height * 7 + 3, 5000):
                size = d.bar_thumb(height, total, 0)[1]
                for pos in range(height - size + 1):
                    self.assertEqual(d.bar_thumb(height, total, d.bar_first(height, total, pos))[0], pos, (height, total))


def help_in_room(room, width=100):
    """Help open on a screen just tall enough that it shows `room` lines of its table (1 row: no scroll bar), and the
    screen's height."""
    for height in range(6, 40):
        dash = opened("help")
        lines = draw(dash, width, height)
        rows = sum(any((d.hit_at(lines, x, y) or {}).get("area") == "help" for x in range(width)) for y in range(height))
        if dash._help_room == room and rows == room + 4:   # (on a shorter screen the window is cut to less than that)
            return dash, height
    raise AssertionError(f"no screen shows help in {room} rows")


class HelpEveryLine(unittest.TestCase):
    """Every line of help is reachable in any room, 1-4 rows too: by the wheel, by the keys and by the scroll bar, and
    the view each leaves stays on the next frames even with no cursor stop in it. Before, a view with no stop (the
    hooks line and the first heading over the first key row; a blank and a heading between two groups in a 2-row
    room) followed the cursor back on the next frame: line 0 was out of reach, and in a 2-row room the wheel could
    not scroll up past a group's heading."""
    W = 100

    def view(self, dash, height):
        """The lines shown, after a frame and an idle frame (an animation redraws help with nothing changed): the view
        must not move between the two."""
        draw(dash, self.W, height)
        top = dash.help_top
        draw(dash, self.W, height)
        self.assertEqual(dash.help_top, top, "an idle frame moved the view")
        return set(range(top, top + dash._help_room))

    def total(self, dash):
        return len(dash._help_lines[1])

    def test_the_wheel_reaches_every_line_both_ways(self):
        for room in (1, 2, 3, 4, 6):
            with self.subTest(room=room):
                dash, height = help_in_room(room, self.W)
                seen, n = self.view(dash, height), self.total(dash)
                for step in (1, -1):   # down to the end, then back up to line 0
                    for _ in range(n):
                        before = dash.help_top
                        lines = draw(dash, self.W, height)
                        x, y = next((x, y) for y in range(len(lines)) for x in range(self.W)
                                    if (d.hit_at(lines, x, y) or {}).get("area") == "help")
                        press(dash, lines, x, y, "wheel_down" if step > 0 else "wheel_up")
                        seen |= self.view(dash, height)
                        if dash.help_top == before:
                            break
                    self.assertEqual(dash.help_top, n - room if step > 0 else 0, f"the wheel stopped short ({step})")
                self.assertEqual(seen, set(range(n)), "lines the wheel never showed")

    def test_the_keys_reach_every_line_both_ways(self):
        for room in (1, 2, 3, 4, 6):
            with self.subTest(room=room):
                dash, height = help_in_room(room, self.W)
                seen, n = self.view(dash, height), self.total(dash)
                for k in ("down", "up"):   # ↓ to the last row and on to the end, ↑ back to the first and on to line 0
                    for _ in range(n):
                        before = (dash.help_top, dash.help_at)
                        dash.key(k)
                        seen |= self.view(dash, height)
                        if (dash.help_top, dash.help_at) == before:
                            break
                    self.assertEqual(dash.help_top, n - room if k == "down" else 0, f"{k} stopped short")
                self.assertEqual(seen, set(range(n)), "lines the keys never showed")
                for k, top in (("end", n - room), ("home", 0), ("pgdn", n - room), ("pgup", 0)):
                    for _ in range(n):   # pressed again at the end stop, each goes on to its end of the table
                        dash.key(k)
                        self.view(dash, height)
                    self.assertEqual(dash.help_top, top, k)
                dash.key("down")                                  # a key that moves the cursor: the view follows it again
                view = self.view(dash, height)
                y0, y1 = dash._help_lines[2][dash.help_at]
                self.assertIn(y0, view, "the cursor's first line out of view after ↓")
                if y1 - y0 < room:
                    self.assertIn(y1, view, "the cursor's last line out of view after ↓")

    def test_the_first_row_shows_the_lines_over_it_when_they_fit(self):
        """Home (and ↑ onto the first row) in a room that holds the hooks line and the first key row together shows
        both: no second press is needed to see line 0."""
        dash, height = help_in_room(8, self.W)
        self.view(dash, height)
        dash.key("end"); self.view(dash, height)
        dash.key("home")
        self.assertIn(0, self.view(dash, height))
        self.assertEqual(dash.help_at, dash.help_stops()[0])

    def test_the_scroll_bar_reaches_every_line_and_its_view_stays(self):
        pane = ("help",)
        for room in (2, 3, 4):
            with self.subTest(room=room):
                dash, height = help_in_room(room, self.W)
                lines = draw(dash, self.W, height)
                n = self.total(dash)
                cells = bar_cells(lines, pane)
                self.assertEqual(len(cells), room)
                for first in (n - room, 0, *range(0, n - room + 1, 7)):   # bar_pull's own target, through scroll_to
                    dash.scroll_to(pane, first)
                    self.assertEqual(min(self.view(dash, height)), first, f"scroll_to({first})")
                for row in (cells[-1][1] + 5, cells[0][1] - 5):            # dragged to the bottom, then the top
                    lines = draw(dash, self.W, height)
                    x, at = cells[0][0], thumb(lines, pane)
                    down(dash, lines, x, at[0])
                    release(dash, 3, row, kind="drag")
                    view = self.view(dash, height)
                    release(dash, 3, row)
                    self.assertEqual(view, self.view(dash, height), "the release moved the view")
                    self.assertIn(n - 1 if row > cells[0][1] else 0, view, f"the drag to row {row}")


    def test_a_resize_ends_a_view_the_wheel_left(self):
        """A resize wraps help anew, so the line the wheel left the view on shows other rows: the view follows the
        cursor again. Before, the kept line number showed rows far from the cursor, which stayed out of view."""
        dash = opened("help")
        draw(dash, 100, 30)
        for _ in range(10):
            lines = draw(dash, 100, 30)
            x, y = next((x, y) for y in range(len(lines)) for x in range(100)
                        if (d.hit_at(lines, x, y) or {}).get("area") == "help")
            press(dash, lines, x, y, "wheel_down")
        draw(dash, 100, 30)
        for width, height in ((60, 30), (160, 20)):
            draw(dash, width, height)
            y0, y1 = dash._help_lines[2][dash.help_at]
            self.assertTrue(y1 >= dash.help_top and y0 < dash.help_top + dash._help_room,
                            f"the cursor out of view after a resize to {width}x{height}")


if __name__ == "__main__":
    unittest.main()
