"""Line wrapping in the text panes (Alt+Z, its first key, superseded the same day: "go without an Alt+Z combo, that also does
not collide with existing keybindings"): u wraps or unwraps the details (zoom's and the tree's, the saved Wrap details
setting) and the e viewer (w there too); unwrapped, ← → scroll them sideways, as do a sideways wheel,
Shift+wheel and a bar along the bottom that drags like every scroll bar. `w` stays "waiting on you"."""
import json, sys, tempfile, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
from rich.text import Text
from test_frame import LOOKS, dash_in, down, zoom_dash
from test_mouse import draw, plain, release
from test_scroll_bars import bar_cells
from test_viewer import viewer_dash
from proc_help import proc_z, shown

LONG = "".join(f"<{k:03}>" for k in range(60))   # 300 cells: wider than any pane here
W, H = 120, 30


def long_zoom(**kw):
    """Zoom on b2, every line's full text three lines, the middle one 300 cells wide; the details unwrapped and focused."""
    dash = zoom_dash(**kw)
    dash._ns["b2"].details = [f"short {i}\n{LONG} tail{i}\nend 😀 wide" for i in range(80)]
    dash.key("u")
    dash.key("next")
    draw(dash, W, H)
    return dash


def screen(dash, w=W, h=H) -> list[str]:
    lines = draw(dash, w, h)
    return [plain(lines, y) for y in range(len(lines))]


def hbar(lines) -> list[tuple[int, int, str]]:
    """The sideways bar's cells: the tree's details' ("htext",) or a process window's ("htext", its id)."""
    tags = set()
    for row in lines:
        for sg in row:
            bar = sg.style.meta.get("bar") if not sg.control and sg.style is not None and sg.style.meta else None
            if bar and bar[0][0] == "htext":
                tags.add(bar[0])
    return [c for tag in sorted(tags) for c in bar_cells(lines, tag)]


class Cutting(unittest.TestCase):
    def test_a_wide_character_cut_by_an_edge_becomes_spaces_and_cut_sides_show_an_ellipsis(self):
        t = Text("ab😀cdef")   # cells: a b 😀😀 c d e f
        self.assertEqual([d.hcut(t, x, 4).plain for x in range(6)], ["ab …", "…😀…", "… c…", "…cd…", "…def", "…ef"])
        self.assertTrue(all(d.hcut(t, x, 4).cell_len <= 4 for x in range(9)))
        self.assertEqual(d.hcut(Text("abcd"), 0, 4).plain, "abcd")      # fits: no mark
        self.assertEqual(d.hcut(Text("abc"), 5, 4).plain, "")           # ends left of the view
        self.assertEqual(d.cells_slice(Text("😀x"), 1, 3).plain, " x")  # the emoji's right half: a space

    def test_styles_survive_the_cut(self):
        t = Text("abcdefgh", style="red")
        t.stylize("bold", 2, 4)
        got = d.hcut(t, 1, 5, "dim")
        self.assertEqual(got.plain, "…cde…")
        self.assertEqual(got.style, "red")
        self.assertIn(("bold", 1, 3), [(str(s.style), s.start, s.end) for s in got.spans])
        self.assertEqual([str(s.style) for s in got.spans if s.start == 0][0], "dim")

    def test_the_sideways_bar(self):
        self.assertEqual(d.hscrollbar(10, 10, 0), "")
        self.assertEqual(d.hscrollbar(10, 40, 0), "██────────")
        self.assertEqual(d.hscrollbar(10, 40, 30), "────────██")


class Keys(unittest.TestCase):
    def test_u_toggles_it(self):
        dash = dash_in()
        dash.key("u")
        self.assertEqual(shown(dash), "grid")
        self.assertFalse(dash.opt("wrap_details"))
        dash.key("u")
        self.assertTrue(dash.opt("wrap_details"))

    def test_alt_z_is_esc_then_z_again(self):
        self.assertEqual(d.KeyDecoder().feed(b"\x1bz"), ["alt_z"])
        dash = dash_in()
        dash.sel = "b2"
        dash.key("alt_z")
        self.assertEqual(shown(dash), "zoom")   # Esc, then z zooms, as before Alt+Z was a key
        self.assertTrue(dash.opt("wrap_details"))
        self.assertNotIn("Alt+Z", d.HINT_KEYS)
        self.assertFalse(any(k == "Alt+Z" for _, rows in d.HELP for k, _ in rows))

    def test_in_floating_help_u_does_nothing_as_any_other_key_it_does_not_use(self):
        dash = dash_in()
        dash.key("?")
        self.assertEqual(dash.overlay_name(), "help")
        wrap = dash.opt("wrap_details")
        dash.key("u")                                        # (window contract D2: help stays open)
        self.assertEqual((dash.overlay_name(), dash.opt("wrap_details")), ("help", wrap))
        dash.key("esc")
        self.assertIsNone(dash.overlay_name())

    def test_u_typed_into_a_search_is_the_letter(self):
        dash = dash_in()
        dash.key("/"); dash.key(d.Typed("u"))
        self.assertTrue(dash.opt("wrap_details"))
        dash.key("esc")
        z = long_zoom()
        z.key("/"); z.key(d.Typed("u"))
        self.assertEqual(proc_z(z)["find"].q, "u")
        self.assertFalse(z.opt("wrap_details"))   # long_zoom unwrapped it; the u typed changed nothing
        z.key("u")   # plain u (not Typed) while typing: still the search's
        self.assertEqual(proc_z(z)["find"].q, "uu")
        self.assertFalse(z.opt("wrap_details"))

    def test_w_is_still_waiting_on_you(self):
        dash = dash_in()
        dash.key("w")
        self.assertEqual(dash.overlay_name(), "waits")

    def test_the_setting_is_saved_and_read_back(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "prefs.json"
            with unittest.mock.patch.object(d, "PREFS", path):
                dash = dash_in()
                dash.a.remember, dash.a.once = True, False
                self.assertTrue(d.PREF_DEFAULTS["wrap_details"])   # wrapped, as before
                dash.key("u")
                self.assertIs(json.loads(path.read_text())["wrap_details"], False)
                self.assertIs(d.load_prefs(path)["wrap_details"], False)
        self.assertIn("wrap_details", [k for k, *_ in d.SETTINGS])
        self.assertEqual(d.SETTING_SECTION["wrap_details"], "Display")
        dash.change_setting("wrap_details", 1)
        self.assertTrue(dash.opt("wrap_details"))

    def test_the_view_menu_item_toggles_it_and_shows_u(self):
        dash = dash_in()
        view = dash.menus()[1]
        item = next(i for i in view.items() if not i.sep and "rap" in i.label)
        self.assertEqual(item.key, "u")
        self.assertTrue(item.check())
        dash.menu_do(item.action)
        self.assertFalse(dash.opt("wrap_details"))
        self.assertFalse(item.check())

    def test_the_keys_rows_hint_is_u(self):
        self.assertIn(("", "u", "wrap"), d.KEY_SCREENS["process:detail"])
        self.assertEqual(d.hint_pieces("", "u", "wrap")[0], ("u", "u"))   # a click on it presses u


class Details(unittest.TestCase):
    def test_wrapped_by_default_and_unwrapped_whole_lines_with_a_mark(self):
        dash = zoom_dash()
        dash._ns["b2"].details = [f"{LONG} tail{i}" for i in range(80)]
        dash.key("next")
        rows = screen(dash)
        self.assertTrue(any("<000>" in r for r in rows) and any("<059>" in r for r in rows))   # wrapped: all of it
        self.assertFalse(any("no wrap" in r for r in rows))
        dash.key("u")
        rows = screen(dash)
        self.assertTrue(any("details · line 80 · no wrap" in r for r in rows))
        self.assertTrue(any("<000>" in r and r.rstrip(" │").endswith("…") for r in rows))
        self.assertFalse(any("<059>" in r for r in rows))
        self.assertTrue(any("u wrap" in r for r in rows) and any("←→ scroll" in r for r in rows))

    def test_left_right_scroll_a_quarter_of_the_pane_clamped_at_both_ends(self):
        dash = long_zoom()
        z = proc_z(dash)
        step = z["dw"] // 4
        dash.key("right")
        self.assertEqual(z["dx"], step)
        draw(dash, W, H)
        rows = screen(dash)
        self.assertTrue(any(r.lstrip("│ ").startswith("…") for r in rows))
        for _ in range(40):
            dash.key("right")
        self.assertEqual(z["dx"], z["dxmax"])
        self.assertEqual(z["dxmax"], len(LONG) + len(" tail79") - z["dw"])
        self.assertTrue(any("tail79" in r for r in screen(dash)))
        for _ in range(40):
            dash.key("left")
        self.assertEqual(z["dx"], 0)
        dash.key(d.KeyDecoder().feed(b"l")[0])   # h / l are ← →
        self.assertEqual(z["dx"], step)

    def test_another_line_starts_at_its_left_edge(self):
        dash = long_zoom()
        dash.key("right"); dash.key("right")
        self.assertGreater(proc_z(dash)["dx"], 0)
        dash.key("next"); dash.key("up"); dash.key("next")   # the listing: the line above, then the details again
        draw(dash, W, H)
        self.assertEqual(proc_z(dash)["dx"], 0)

    def test_a_find_brings_its_match_into_view_sideways(self):
        dash = long_zoom()
        dash.key("/")
        for ch in "<050>":
            dash.key(d.Typed(ch))
        dash.key("enter")
        rows = screen(dash)
        self.assertGreater(proc_z(dash)["dx"], 0)
        self.assertTrue(any("<050>" in r for r in rows))

    def test_a_pane_that_fits_does_not_scroll_and_shows_no_bar(self):
        dash = zoom_dash()
        dash._ns["b2"].details = ["short"] * 80
        dash.key("u"); dash.key("next")
        lines = draw(dash, W, H)
        self.assertEqual(hbar(lines), [])
        self.assertFalse(dash.hscroll(proc_z(dash), "right"))
        self.assertEqual(proc_z(dash).get("dx", 0), 0)


class Bar(unittest.TestCase):
    def test_along_the_bottom_edge_as_wide_as_the_text_in_every_look(self):
        for theme, icons in LOOKS:
            with self.subTest(theme=theme, icons=icons):
                dash = long_zoom(theme=theme, icons=icons)
                dash.a.mouse, dash.a.mouse_tty = True, True
                lines = draw(dash, W, H)
                cells = hbar(lines)
                self.assertEqual(len(cells), proc_z(dash)["dw"])
                self.assertEqual(len({y for _x, y, _c in cells}), 1)
                y = cells[0][1]
                self.assertIn("Esc back", plain(lines, y + 1))   # the pane's bottom border (its footer) right under it
                self.assertEqual({c for *_, c in cells}, {"#", "-"} if icons == "ascii" else {"█", "─"})   # glyphs, not color
                # alone (mono, terminal); plain ASCII in the ascii set

    def test_the_thumb_drags_with_the_text_following_and_esc_puts_it_back(self):
        dash = long_zoom()
        dash.a.mouse, dash.a.mouse_tty = True, True
        lines = draw(dash, W, H)
        cells = hbar(lines)
        thumb = [x for x, _y, c in cells if c == "█"]
        y = cells[0][1]
        down(dash, lines, thumb[0], y)
        release(dash, thumb[0] + 30, y + 3, kind="drag")   # off the bar's row: the column counts
        draw(dash, W, H)
        moved = proc_z(dash)["dx"]
        self.assertGreater(moved, 0)
        self.assertEqual([x for x, _y, c in hbar(draw(dash, W, H)) if c == "█"][0], thumb[0] + 30)
        dash.key("esc")
        self.assertEqual(proc_z(dash)["dx"], 0)

    def test_a_press_on_the_track_pages(self):
        dash = long_zoom()
        dash.a.mouse, dash.a.mouse_tty = True, True
        lines = draw(dash, W, H)
        cells = hbar(lines)
        down(dash, lines, cells[-1][0], cells[-1][1])
        release(dash, cells[-1][0], cells[-1][1])
        self.assertEqual(proc_z(dash)["dx"], proc_z(dash)["dw"] - 1)

    def test_the_sideways_wheel_and_shift_wheel_scroll_it(self):
        self.assertEqual(d.sgr_mouse(b"66;5;5", 0x4d).kind, "wheel_left")
        self.assertEqual(d.sgr_mouse(b"67;5;5", 0x4d).kind, "wheel_right")
        dash = long_zoom()
        dash.a.mouse, dash.a.mouse_tty = True, True
        lines = draw(dash, W, H)
        x, y = hbar(lines)[5][:2]
        y -= 2   # over the text
        for kind, mods, want in (("wheel_right", 0, d.WHEEL_COLS), ("wheel_down", 4, 2 * d.WHEEL_COLS), ("wheel_left", 0, d.WHEEL_COLS)):
            ev = d.Mouse(kind, x, y, 0, mods)
            ev.hit = d.hit_at(lines, x, y)
            dash.key(ev)
            self.assertEqual(proc_z(dash)["dx"], want, kind)
        top = proc_z(dash)["dscroll"]
        ev = d.Mouse("wheel_down", x, y)
        ev.hit = d.hit_at(lines, x, y)
        dash.key(ev)   # no Shift: down, as before
        self.assertEqual(proc_z(dash)["dx"], d.WHEEL_COLS)
        grid = dash_in()
        lines = draw(grid)
        ev = d.Mouse("wheel_right", 5, 5)
        ev.hit = d.hit_at(lines, 5, 5)
        grid.key(ev)   # nothing there scrolls sideways: nothing happens
        draw(grid)


class Viewer(unittest.TestCase):
    def test_u_and_w_wrap_it_and_unwrapped_it_scrolls_sideways_with_a_bar(self):
        with tempfile.TemporaryDirectory() as t:
            dash, out = viewer_dash(Path(t))
            dash.a.mouse, dash.a.mouse_tty = True, True
            out.write_text("".join(f"{i} {LONG}\n" for i in range(100)))
            dash.key("e")
            v = dash.viewer
            self.assertFalse(v["wrap"])   # the viewer starts unwrapped, as before
            lines = draw(dash, W, H)
            self.assertTrue(bar_cells(lines, ("hviewer",)))
            dash.key("right")
            self.assertEqual(v["dx"], v["dw"] // 4)
            dash.key("u")
            self.assertTrue(v["wrap"])
            self.assertTrue(dash.opt("wrap_details"))   # the details' setting is not the viewer's
            lines = draw(dash, W, H)
            self.assertFalse(bar_cells(lines, ("hviewer",)))
            dash.key("w")
            self.assertFalse(v["wrap"])
            self.assertEqual(dash.overlay_name(), "viewer")


if __name__ == "__main__":
    unittest.main()
