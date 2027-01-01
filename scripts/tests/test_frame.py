"""The fullscreen MDI frame: the title bar, menu, window list and status bar, every pane a window with its buttons, and the
panes docked, resized, collapsed, maximized and closed through real Mouse events, in every theme family and icon set."""
import argparse, json, sys, tempfile, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from spyrig import panes
from spyrig import windows
import dashboard as d
from rich.text import Text
from test_icons import _render
from test_mouse import OVERLAYS, draw, find, grid_dash, opened, plain, press, release, text_at
from proc_help import seen, shown, zoomed, zpart

LOOKS = (("phosphor", "emoji"), ("dos", "symbols"), ("mono", "emoji"), ("mono", "ascii"), ("terminal", "symbols"), ("paper", "ascii"))


def dash_in(theme="phosphor", icons="emoji"):
    dash = grid_dash(icons)
    ns = dash._ns
    dash.set_theme(theme)
    dash._ns = ns
    dash.lock_line = lambda: None   # not this machine's test lock: a held one takes a header row and the panes' sizes
    return dash


def side_dash(**kw):
    """The grid with the sidebar (the process tree) on, b2 selected."""
    dash = dash_in(**kw)
    dash.sidebar = True
    dash.sel, dash.deploys = "b2", {}
    dash._ns["b2"].lines = [Text(f"line {i}") for i in range(80)]
    dash._ns["b2"].details = [f"line {i} in full" for i in range(80)]
    draw(dash)
    return dash


def zoom_dash(**kw):
    dash = dash_in(**kw)
    dash.sel, dash.deploys = "b2", {}
    dash._ns["b2"].lines = [Text(f"line {i}") for i in range(80)]
    dash.key("enter")
    return dash


def at(dash, pane, dx=0, dy=0):
    """Where a pane's window starts on the screen (its top left corner), plus an offset."""
    x, y, _w, _h = dash._rects[pane]
    return x + dx, dash._ws[0] + y + dy


def button(dash, pane, name):
    x, y, w, _h = dash._rects[pane]
    a, b = windows.buttons(x, w)[name]
    return (a + b) // 2, dash._ws[0] + y


def down(dash, lines, x, y, button=0):
    ev = d.Mouse("press", x, y, button)
    ev.hit = d.hit_at(lines, x, y)
    return dash.key(ev)


def drag(dash, start, *path, w=160, h=45, drop=True):
    """A real drag: the press, each move (a frame drawn after each, as the loop does) and the release."""
    down(dash, draw(dash, w, h), *start)
    for p in path:
        release(dash, *p, kind="drag")
        draw(dash, w, h)
    if drop:
        release(dash, *path[-1])
    return draw(dash, w, h)


def screen(lines):
    return "\n".join(plain(lines, y) for y in range(len(lines)))


def tiled(test, dash, W=160):
    """Shared borders (plan 4.1): neighbors draw one line between them, so their rects overlap on it. The parts cover
    the workspace (the grid's from the row under the session's title line, where it hangs) and no inner cell twice."""
    H, cover, inner, rects = dash._ws[1], set(), {}, seen(dash)
    top = min(y for _x, y, _w, _h in rects.values())
    test.assertEqual(top, 1 if "tree" not in rects and not zoomed(dash) else 0, rects)   # (the sidebar runs up to the title line)
    for p, (x, y, w, h) in rects.items():
        cover |= {(xx, yy) for yy in range(y, y + h) for xx in range(x, x + w)}
        for yy in range(y + 1, y + h - 1):
            for xx in range(x + 1, x + w - 1):
                test.assertNotIn((xx, yy), inner, f"{p} and {inner.get((xx, yy))} overlap: {rects}")
                inner[(xx, yy)] = p
    want = {(x, y) for y in range(1 if "tree" in rects else top, H) for x in range(W)}
    if "tree" in rects:   # the sidebar's top line is the window's title line over its span; the boxes hang under the rest
        want |= {(x, 0) for x in range(rects["tree"][2])}
    test.assertEqual(cover, want, rects)


def grid(dash):
    """The grid of the window with the keys: a maximized process window's (zoom was the session's), else the session's."""
    return dash.grid_of(zoomed(dash) or dash.DOC)


def area(dash):
    """The parts' area on the workspace: under the session's title line in the grid, all of it in the other views and
    in a maximized process window (its listing sits on its title line)."""
    return tuple(grid(dash).area)


def part(dash, p, op):
    """A part's min, max or close: its buttons are gone (plan 4.3, a part has none of its own); Ctrl+arrows, the menus
    and the window list reach the same command (pane_op)."""
    said = dash.pane_op(op, p)
    if said == "the last one stays":
        dash.flash(said)
    return said


class TheFrame(unittest.TestCase):
    def test_the_bars_are_where_they_belong_at_every_size_and_look(self):
        for theme, icons in LOOKS:
            for w, h in ((220, 50), (120, 40), (80, 24), (60, 20), (40, 12), (24, 10)):
                with self.subTest(theme=theme, icons=icons, size=(w, h)):
                    dash = dash_in(theme, icons)
                    lines = draw(dash, w, h)
                    self.assertEqual(len(lines), h)
                    for y in range(h):
                        self.assertEqual(sum(s.cell_length for s in lines[y]), w, plain(lines, y))
                    y0, avail = dash._ws
                    self.assertGreaterEqual(y0, 2)                              # the title bar and the menu
                    self.assertEqual(y0 + avail + 3, h)                         # the window list, the keys, the bottom border
                    self.assertIn("File", plain(lines, 1).replace("[F]", "F"))
                    self.assertIn("help", plain(lines, h - 2))
                    if w >= 60:
                        self.assertEqual(d.hit_at(lines, w - 5, 0).get("hit"), ("quit",))
                        self.assertIsNotNone(find(lines[h - 3:], lambda m: m.get("hit", ("",))[0] == "win"))

    def test_the_parts_tile_the_workspace_and_only_the_window_carries_buttons(self):
        """Plan 4.3: the session window's minimize and maximize buttons sit on its title line (alone it is never closed:
        no close mark; hosting the tree, its close mark closes the member with the keys, window contract D6); its parts
        have no - or □ of their own (a box has its ✕, a process window's details their - and ✕, a docked window all three: own_marks). It opens maximized, so the middle one is restore."""
        for theme, icons in LOOKS:
            for make in (dash_in, side_dash, zoom_dash):
                with self.subTest(theme=theme, icons=icons, view=make.__name__):
                    dash = make(theme=theme, icons=icons)
                    lines = draw(dash)
                    tiled(self, dash)
                    y0 = dash._ws[0]
                    row = plain(lines, y0)
                    host = zoomed(dash) or dash.DOC   # a maximized process window, on the session's (it has a ✕)
                    closes = dash.desk().closable(dash.desk().win_of(host))
                    self.assertEqual(closes, host != dash.DOC or make is side_dash)
                    for name, mark in (("min", "-"), ("max", d.icon("restore", dash.icon_set()))):
                        bx = windows.buttons(0, 160, close=closes)[name][0] + 1
                        got = "".join(s.text for s in list(d.Segment.divide(lines[y0], [bx, bx + 1]))[1])
                        self.assertEqual(got, mark, f"{name} in {row}")
                    for pane, (x, y, w, _h) in [(host, (0, 0, 160, 1)), *seen(dash).items()]:
                        for name, (a, b) in windows.buttons(x, w, close=closes if pane == host else pane != dash.DOC).items():   # where a window's are
                            ev = d.Mouse("press", (a + b) // 2, y0 + y, 0)
                            ev.hit = d.hit_at(lines, ev.x, ev.y)
                            got = dash.button_at(ev)
                            if pane == host:
                                self.assertEqual(got, ("pane", name, host), row)
                            elif y:   # (a box's own ✕ at its name's right end, where a window's is; the details' own - too,
                                # where a window's middle one is: own_marks)
                                own = {"close": ("pclose", pane), "max": ("pmin", pane) if pane.endswith("/detail") else None}
                                self.assertIn(got, (None, own.get(name)),
                                              f"{pane}: {name} at row {y}")
                            else:   # on the title line: the window's, but for a docked window's own (own_marks)
                                self.assertNotEqual(got, ("pane", name, pane), f"{pane}: {name} at row {y}")
                                self.assertTrue(got is None or got[0] == "pane" or got == ({"min": "pmin", "max": "pmax", "close": "pclose"}[name], pane),
                                                f"{pane}: {name} at row {y}: {got}")

    def test_the_session_has_no_border_of_its_own_and_names_the_frame(self):
        dash = dash_in()
        dash.main.titles["ai-title"] = "Ship the release"
        lines = draw(dash)
        self.assertIn("Ship the release", plain(lines, 0))
        self.assertEqual(min(x for x, *_ in dash._rects.values()), 0)
        self.assertEqual(max(x + w for x, _y, w, _h in dash._rects.values()), 160)

    def test_the_menu_follows_the_active_window_and_its_hints_act(self):
        dash = side_dash()
        dash.focus_pane("tree")                        # the sidebar's keys, then (Tab) the boxes'
        menus = []
        for _ in range(2):
            lines = draw(dash)
            menus.append(plain(lines, len(lines) - 2))
            dash.key("next")
        self.assertNotEqual(*menus)
        dash = dash_in()
        lines = draw(dash, 220)
        press(dash, lines, *find(lines, lambda m: m.get("hit") == ("key", "i")))
        self.assertEqual(dash.overlay_name(), "info")

    def test_the_frames_buttons_minimize_all_restore_all_and_quit(self):
        dash = dash_in()
        lines = draw(dash)
        press(dash, lines, *find(lines, lambda m: m.get("hit") == ("frame", "min")))
        lines = draw(dash)
        self.assertEqual(dash._rects, {})
        self.assertIn("every window is closed or minimized", screen(lines))
        self.assertEqual(dash.pane_state("main"), "min")
        press(dash, lines, *find(lines, lambda m: m.get("hit") == ("frame", "max")))
        lines = draw(dash)
        self.assertIn("main", dash._rects)
        self.assertFalse(press(dash, lines, *find(lines, lambda m: m.get("hit") == ("quit",))))

    def test_without_the_mouse_the_frame_shows_no_click_marks(self):
        dash = dash_in()
        dash.a.mouse_tty = False
        lines = draw(dash)
        self.assertNotIn("✕", screen(lines))
        self.assertIsNone(find(lines, lambda m: "hit" in m))


class Buttons(unittest.TestCase):
    def test_close_hides_the_box_and_the_list_or_reset_bring_it_back(self):
        for back in ("list", "reset"):
            with self.subTest(back=back):
                dash = dash_in()
                draw(dash)
                part(dash, "b2", "close")
                lines = draw(dash)
                self.assertNotIn("b2", dash._rects)
                self.assertEqual(dash._ns["b2"].state, "running")               # the process is untouched
                if back == "list":
                    press(dash, lines, *find(lines, lambda m: m.get("hit") == ("win", "b2")))
                else:
                    dash.key("W"); dash.key("r"); dash.key("esc")
                draw(dash)
                self.assertIn("b2", dash._rects)

    def test_a_wait_opens_its_closed_box_once(self):
        dash = dash_in()
        draw(dash)
        dash.close_pane("a1"); draw(dash)
        self.assertNotIn("a1", dash._rects)
        dash._ns["a1"].perm, dash._ns["a1"].perm_key = "Bash: rm", "p1"
        draw(dash)
        self.assertIn("a1", dash._rects)
        dash.close_pane("a1"); draw(dash)                                       # closed again, the same wait: stays
        self.assertNotIn("a1", dash._rects)

    def test_minimize_and_maximize_and_a_double_click_still_zooms(self):
        dash = dash_in()
        draw(dash)
        part(dash, "main", "min")
        lines = draw(dash)
        self.assertEqual((dash._rects["main"][2], dash.pane_state("main")), (panes.RAIL, "min"))   # a strip of its row
        press(dash, lines, *find(lines, lambda m: m.get("hit") == ("win", "main")))
        draw(dash)
        self.assertEqual(dash.pane_state("main"), "auto")
        part(dash, "main", "min")
        press(dash, draw(dash), *at(dash, "main", 1, 2))                         # and a click on the strip opens it
        draw(dash)
        self.assertGreater(dash._rects["main"][2], panes.RAIL)
        part(dash, "main", "max")
        draw(dash)
        self.assertEqual(dash._rects["main"], area(dash))
        part(dash, "main", "max")
        lines = draw(dash)
        self.assertLess(dash._rects["main"][3], dash._ws[1])
        dash._click = None
        for _ in range(2):                                                        # its name: maximized, as a window's
            press(dash, draw(dash), *at(dash, "main", 4))                         # title (Enter and its lines zoom)
        self.assertEqual(dash.pane_state("main"), "max")
        dash._click = None
        for _ in range(2):
            press(dash, draw(dash), *at(dash, "main", 4, 2))
        self.assertEqual(shown(dash), "zoom")

    def test_x_on_each_kind_of_window(self):
        for name in OVERLAYS:
            with self.subTest(overlay=name):
                dash = opened(name)
                draw(dash)
                press(dash, draw(dash), *button(dash, name, "close"))
                self.assertNotIn(name, dash.open_overlays())
        # a maximized process window's listing closed (pane_op, the command the menus and keys reach parts by): the whole
        # window closes, back on the grid (it closed the listing alone and
        # left the window maximized with its details. Its ✕, W w, q and Esc close the whole window already.)
        dash = zoom_dash()
        draw(dash)
        wid = dash.front_proc()
        part(dash, zpart(dash), "close")
        draw(dash)
        self.assertEqual((shown(dash), wid in dash.proc_windows(), f"{wid}/detail" in dash._rects), ("grid", False, False))
        # its details' x still closes the details alone (the listing stays, maximized)
        dash = zoom_dash()
        draw(dash)
        wid = dash.front_proc()
        part(dash, zpart(dash, "detail"), "close")
        draw(dash)
        self.assertEqual((shown(dash), f"{wid}/list" in dash._rects, f"{wid}/detail" in dash._rects), ("zoom", True, False))


class SideBySide(unittest.TestCase):
    def test_two_screens_stay_open_and_the_keys_go_to_the_clicked_one(self):
        dash = dash_in()
        dash.key("o"); draw(dash)
        drag(dash, at(dash, "settings", 4), (0, 20))       # moved to the left edge: it docks there, as any window does
        draw(dash)
        self.assertEqual(dash.desk().win_of("settings").dock, windows.LEFT)
        self.assertEqual(dash._rects["settings"][:2], (0, 0))
        self.assertEqual([v.on for v in dash.desk().assist["wins"]], [dash.DOC])  # the fill offer: the session window
        dash.desk().cancel()
        dash.front("")
        dash.key("?"); draw(dash)
        hx, hy = at(dash, "help", 4)
        drag(dash, (hx, hy), (hx + 30, hy + 3))
        lines = draw(dash)
        self.assertEqual(set(dash.open_overlays()), {"settings", "help"})
        sx, sy, _sw, _sh = dash._rects["settings"]
        self.assertEqual(dash.overlay_name(), "help")
        press(dash, lines, sx, dash._ws[0] + sy + 3)       # outside the floating help: the window clicked gets the
        self.assertEqual((set(dash.open_overlays()), dash.overlay_name()), ({"settings", "help"}, "settings"))   # keys,
        dash.key("?"); draw(dash)                          # help stays open behind it (D2); its key brings it back
        drag(dash, at(dash, "help", 4), (159, 20))         # docked at the right edge: it stays, as settings does
        lines = draw(dash)
        self.assertEqual(dash.desk().win_of("help").dock[2], 1)
        dash.desk().cancel()
        self.assertEqual(dash.overlay_name(), "help")
        press(dash, lines, sx, dash._ws[0] + sy + 3)                            # settings' own border
        self.assertEqual(dash.overlay_name(), "settings")
        self.assertIn("help", dash.open_overlays())
        i = dash.settings["i"]
        dash.key("down"); self.assertNotEqual(dash.settings["i"], i)
        self.assertTrue(dash.key("q"))                                          # q closes the active screen...
        self.assertEqual(dash.open_overlays(), ["help"])
        dash.key("q")
        self.assertEqual(dash.open_overlays(), [])
        self.assertFalse(dash.key("q"))                                         # ...and quits from the main view


def splitters(dash):
    return grid(dash).layout(grid(dash).area).splitters


def on_label(dash, x, y):
    """A shared line's cell under a part's label (its name, tagged for the mouse as it is drawn): a press there takes
    the part, the line's other cells are its splitter."""
    lines = draw(dash)
    return "label" in d.hit_at(lines, x, y + dash._ws[0])


class Panes(unittest.TestCase):

    def filled(self, dash):
        tiled(self, dash)

    def test_every_splitter_of_every_view_drags_both_its_sides_dashed_meanwhile(self):
        for make in (dash_in, side_dash, zoom_dash):
            for theme, icons in LOOKS:
                with self.subTest(view=make.__name__, theme=theme, icons=icons):
                    dash = make(theme=theme, icons=icons)
                    draw(dash)
                    for n in range(len(splitters(dash))):
                        sp = splitters(dash)[n]
                        was = seen(dash)
                        x, y, w, h = sp.rect
                        # the upper (left) line of it: the lower one has the lower pane's title and buttons
                        sx, sy = (x, y + h // 2) if sp.axis == "row" else (x + w // 2, y)
                        while len(grid(dash).hit(sx, sy).splitters) > 1 or on_label(dash, sx, sy):
                            sx, sy = (sx, sy + 1) if sp.axis == "row" else (sx + 1, sy)
                        to = (sx + 4, sy) if sp.axis == "row" else (sx, sy + 1)
                        lines = drag(dash, (sx, sy + dash._ws[0]), (to[0], to[1] + dash._ws[0]), drop=False)
                        if seen(dash) == was:               # at a minimum: the other way
                            release(dash, *((sx - 4, sy + dash._ws[0]) if sp.axis == "row" else (sx, sy - 1 + dash._ws[0])), kind="drag")
                            lines = draw(dash)
                        self.assertNotEqual(seen(dash), was, sp)
                        moved = {p for p in was if seen(dash)[p] != was[p]}
                        self.assertLessEqual(moved, {*sp.before, *sp.after})
                        dashes = d.dashed_box(getattr(d.box, dash.th["box"]), icons == "ascii").top * 3
                        self.assertIn(dashes, screen(lines))
                        self.filled(dash)
                        release(dash, *to)
                        draw(dash)
                        self.assertIsNone(dash.doc_drag)

    def test_a_title_dragged_docks_its_pane_with_a_preview_in_every_look(self):
        for theme, icons in LOOKS:
            with self.subTest(theme=theme, icons=icons):
                dash = dash_in(theme, icons)
                draw(dash)
                x, y = at(dash, "b2", 6)
                # the window's outer two columns: its left side (plan 4.2's bands; column 0 is the frame's own edge)
                lines = drag(dash, (x, y), (20, y + 3), (1, 20), drop=False)
                self.assertIn(":" if icons == "ascii" else "┇", screen(lines))
                self.assertEqual(dash.doc_drag["hover"], ("grid", (None, "left")))
                want = dash.doc_drag["rect"]
                self.assertIsNotNone(want)
                release(dash, 1, 20)
                draw(dash)
                self.assertEqual(dash._rects["b2"], want)
                self.assertEqual(want[0], 0)
                self.assertEqual(want[1] + want[3], area(dash)[1] + area(dash)[3])   # all the way down that side
                self.filled(dash)

    def test_a_title_drag_past_a_grid_laid_out_at_an_offset_docks_at_its_edge(self):
        """The pointer past the grid's edge counts as on that edge: clamped to the grid's own area, not to (0, 0, w, h)
        (a session window laid out under a title line or beside a docked dialog has its grid at an offset)."""
        dash = dash_in()
        draw(dash)
        x, y = at(dash, "b2", 6)
        down(dash, draw(dash), x, y)
        g = dash.doc_grid()
        gw, gh = g.area[2:]
        g.layout((5, 2, gw - 5, gh - 2))
        for (px, py), side in (((1, 10), "left"), ((10, 1), "top")):   # (row 0 and column 0: the frame's edges)
            with self.subTest(side=side):
                self.assertTrue(dash.doc_pull(px, py))
                self.assertEqual(dash.doc_drag["hover"], ("grid", (None, side)))
                self.assertEqual(dash.doc_drag["rect"][:2], (5, 2))           # the preview starts at the grid's corner
        dash.doc_cancel()

    def test_every_view_docks_beside_another_pane(self):
        dash = zoom_dash()
        draw(dash)
        drag(dash, at(dash, zpart(dash, "detail"), 6), (157, dash._ws[0] + 10))   # (the listing's right edge band; the
        #                                                                          frame's own edge undocks it there)
        self.assertEqual(dash._rects[zpart(dash, "detail")][1], 0)                      # beside the listing
        self.filled(dash)

    def test_a_press_and_release_on_a_title_is_the_click_it_was(self):
        dash = dash_in()
        lines = draw(dash)
        x, y = at(dash, "b2", 6)
        down(dash, lines, x, y)
        self.assertEqual(dash.sel, "b2")                                        # at once, on the press
        release(dash, x + 1, y, kind="drag")                                    # a slip of one column moves nothing
        release(dash, x + 1, y)
        self.assertEqual((dash.sel, shown(dash)), ("b2", "grid"))
        self.assertFalse(dash.doc_grid().moved())                               # and nothing moved

    def test_esc_takes_a_drag_back(self):
        for grab in ("title", "splitter"):
            with self.subTest(grab=grab):
                dash = dash_in()
                draw(dash)
                was = dict(dash._rects)
                x, y = at(dash, "b2", 6) if grab == "title" else (was["b2"][0], dash._ws[0] + was["b2"][1] + 2)   # the line they share
                drag(dash, (x, y), (x + 10, y - 5), drop=False)
                dash.key("esc")
                draw(dash)
                self.assertEqual(dash._rects, was)
                self.assertEqual((shown(dash), dash.doc_drag), ("grid", None))

    def test_the_listing_starts_with_the_figures_and_the_details_do_not(self):
        # the figures moved from the top of the details into the listing's header (test_listing_head)
        for make, lst, det in ((zoom_dash, "list", "detail"),):
            with self.subTest(view=make.__name__):
                dash = make()
                if make is zoom_dash:                                          # its process window's parts
                    lst, det = zpart(dash, lst), zpart(dash, det)
                n = dash._ns["b2"]
                with unittest.mock.patch.object(dash, "zoom_rows", lambda n, now: [Text("figures 12.3k")]):
                    lines = draw(dash)
                x, y, w, h = dash._rects[lst]
                rows = [plain(lines, dash._ws[0] + y + k) for k in range(h)]
                at_ = next(k for k, r in enumerate(rows) if "figures 12.3k" in r)
                self.assertLess(at_, next(k for k, r in enumerate(rows) if k and "line 79" in r), n.id)
                x, y, w, h = dash._rects[det]
                self.assertFalse(any("figures 12.3k" in plain(lines, dash._ws[0] + y + k) for k in range(h)))

    def test_an_untouched_view_stores_nothing(self):
        dash = dash_in()
        for _ in range(3):
            draw(dash)
        self.assertFalse(dash.doc_grid().moved())
        self.assertEqual(getattr(dash.a, "windows", None) or {}, {})


class Boxes(unittest.TestCase):
    """The grid: each process's box is a pane, on as many pages as they need."""

    def test_pages_fill_the_workspace_and_hold_every_box_once(self):
        for w, h in ((160, 45), (120, 30), (80, 24), (60, 16)):
            dash = dash_in()
            draw(dash, w, h)
            self.assertEqual([i for pg in dash.per_page for i in pg if i != "deploys"], dash.order, (w, h))
            for pg in dash.per_page:
                dash.focus_pane(pg[0])
                draw(dash, w, h)
                self.assertEqual(set(dash._rects), set(pg), (w, h))
                tiled(self, dash, w)

    def test_n_goes_through_every_page(self):
        dash = dash_in()
        dash.sel = "main"
        draw(dash, 80, 24)
        seen = []
        for _ in dash.per_page:
            seen.append(dash.page)
            dash.key("pgdn"); draw(dash, 80, 24)
        self.assertEqual(seen, list(range(len(dash.per_page))))
        self.assertEqual(dash.page, 0)

    def test_a_box_that_ends_leaves_no_gap_and_a_new_one_gets_a_place(self):
        dash = dash_in()
        draw(dash)
        drag(dash, at(dash, "b2", 6), (1, 20)); draw(dash)                       # (column 0 is the frame's edge)
        for name in ("b1", "a3"):
            gone = dash._ns.pop(name)
            draw(dash)
            self.assertNotIn(name, dash._rects)
            tiled(self, dash)
            dash._ns[name] = gone
            draw(dash)
            self.assertIn(name, dash._rects)
        self.assertEqual(dash._rects["b2"][0], 0)                                # where it was docked


class Keys(unittest.TestCase):
    def test_ctrl_arrows_control_the_active_window_in_every_view(self):
        for make, pane in ((dash_in, "b2"), (zoom_dash, "list")):
            with self.subTest(view=make.__name__):
                dash = make()
                if make is zoom_dash:
                    pane = zpart(dash)
                if make is dash_in:
                    dash.sel = "b2"
                draw(dash)
                self.assertEqual(dash.active_pane(), pane)
                dash.key("ctrl_left"); draw(dash)
                x, _y, _w, h = dash._rects[pane]
                self.assertEqual((x, h), (0, area(dash)[3]))                     # docked at the left side
                dash.key("ctrl_right"); draw(dash)
                x, _y, w, h = dash._rects[pane]
                self.assertEqual((x + w, h), (160, area(dash)[3]))
                dash.key("ctrl_up"); draw(dash)
                self.assertEqual(seen(dash), {pane: area(dash)})
                dash.key("ctrl_down"); draw(dash)
                self.assertGreater(len(seen(dash)), 1)
                dash.key("ctrl_down"); draw(dash)
                self.assertEqual(dash._rects[pane][2], panes.RAIL)
                dash.key("ctrl_up"); draw(dash)
                self.assertGreater(dash._rects[pane][2], panes.RAIL)

    def test_window_mode(self):
        """Window mode's commands act on the windows, the session's alone too (alone they once arranged its panes): its keys row lists them all, a command clicked acts, Shift+
        arrows size the window, plain arrows move it (window contract D7), z undoes, r resets."""
        dash = dash_in()
        dash.sel = "b2"
        draw(dash)
        self.assertTrue(dash.key("W"))
        self.assertEqual(dash.screen_name(), "windows:many")
        lines = draw(dash, 220, 70)
        for k, name in windows.COMMANDS:
            self.assertIn(f"{k} {name}", plain(lines, len(lines) - 2))
        dash.key("down"); draw(dash, 220, 70)        # an arrow moves the window a step (the session's alone: off at
        me = dash.desk().win_of(dash.DOC)            # its top left, a row down), not the selection; window mode stays
        self.assertEqual((dash.sel, me.state, me.rect[1], dash.screen_name()), ("b2", "float", 1, "windows:many"))
        dash.key("right"); draw(dash, 220, 70)
        self.assertEqual(dash.desk().win_of(dash.DOC).rect[:2], [2, 1])
        dash.key("z"); dash.key("z"); draw(dash, 220, 70)                       # (each step its own undo)
        self.assertEqual(dash.desk().win_of(dash.DOC).state, "auto")
        press(dash, lines, *find(lines, lambda m: m.get("hit") == ("key", "c")))   # a command clicked: cascade
        draw(dash, 220, 70)
        me = dash.desk().win_of(dash.DOC)
        self.assertEqual(me.state, "float")
        was = list(me.rect)
        dash.key("shift_right"); dash.key("shift_right"); draw(dash, 220, 70)
        self.assertNotEqual(list(dash.desk().win_of(dash.DOC).rect), was)
        dash.key("z"); dash.key("z"); draw(dash, 220, 70)                       # (each step its own undo)
        self.assertEqual(list(dash.desk().win_of(dash.DOC).rect), was)
        dash.key("r"); draw(dash, 220, 70)
        self.assertEqual(list(dash.desk().win_of(dash.DOC).rect), [0, 0, 220, dash._ws[1]])
        self.assertFalse(dash.doc_grid().moved())
        for leave in ("esc", "W", "q"):
            dash.winmode = True
            self.assertTrue(dash.key(leave))
            self.assertFalse(dash.winmode)
            self.assertEqual(shown(dash), "grid")

    def test_undo_takes_back_each_change(self):
        dash = dash_in()
        draw(dash)
        seen = [dict(dash._rects)]
        dash.winmode = True
        for k in ("c", "x", "o"):
            dash.key(k); draw(dash)
            seen.append(dict(dash._rects))
        for want in reversed(seen[:-1]):
            dash.key("z"); draw(dash)
            self.assertEqual(dash._rects, want)

    def test_w_in_window_mode_closes_the_active_window_only(self):
        """W w closes the window with the keys: a dialog, a process window (redesign phase 2: zoom stayed until then);
        on the session's, the box with the keys (REQ-26), never the window itself (no X; q quits)."""
        dash = zoom_dash()
        draw(dash)
        dash.key("W"); dash.key("w"); draw(dash)
        self.assertEqual((dash.front_proc(), dash.proc_windows()), (None, []))
        box = dash.sel
        dash.key("w"); draw(dash)
        self.assertIn(box, dash.shut())
        self.assertNotEqual(dash.flash_text(), "the session window stays: q quits")
        dash.key("esc")
        dash = zoom_dash()
        draw(dash)
        dash.key("?"); draw(dash)
        dash.key("W"); dash.key("w"); dash.key("esc"); draw(dash)
        self.assertFalse(dash.help)
        self.assertEqual(shown(dash), "zoom")


class Saving(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.prefs = Path(tmp.name) / "prefs.json"
        p = unittest.mock.patch.object(d, "PREFS", self.prefs)
        p.start(); self.addCleanup(p.stop)

    def moved(self, **a):
        dash = dash_in()
        dash.a.remember, dash.a.once = True, False
        for k, v in a.items():
            setattr(dash.a, k, v)
        draw(dash)
        drag(dash, at(dash, "b2", 6), (1, 20)); draw(dash)   # the window's own left band (column 0: the frame's edge)
        return dash

    def test_a_layout_is_saved_and_comes_back_for_any_session(self):
        was = self.moved()._rects
        saved = json.loads(self.prefs.read_text())["windows"]
        self.assertEqual(list(saved), ["grid"])
        dash = dash_in()
        dash.a.windows = d.load_prefs(self.prefs)["windows"]
        draw(dash)
        self.assertEqual(dash._rects, was)

    def test_a_reset_view_is_saved_as_nothing(self):
        dash = self.moved()
        dash.key("W"); dash.key("r"); dash.key("esc")
        self.assertEqual(json.loads(self.prefs.read_text()).get("windows", {}).get("grid", {}), {})

    def test_nothing_is_written_with_fresh_or_once(self):
        for a in ({"remember": False}, {"once": True}):
            with self.subTest(**a):
                self.moved(**a)
                self.assertFalse(self.prefs.exists())

    def test_malformed_layouts_are_ignored(self):
        for bad in ("x", 3, [], None, {"grid": "x", "other": {}}, {"grid": {"wins": [{"panes": 7}], "closed": 3}},
                    {"grid": {"wins": [{"panes": ["b2"], "dock": [1, 2], "free": ["a"], "on": 4, "max": "y"}]}},
                    {"grid": {"panes": {"trees": {"all": {"row": [{"pane": 3}, {"col": 7}]}}, "max": 9, "closed": "x"}}},
                    {"zoom": {"panes": "x"}, "grid": {"closed": [1, None, "b1"]}}):
            with self.subTest(bad=bad):
                self.prefs.write_text(json.dumps({"theme": "dos", "windows": bad}))
                got = d.load_prefs(self.prefs)
                self.assertEqual(got["theme"], "dos")
                self.assertLessEqual(set(got.get("windows", {})), {"grid", "zoom"})
                for raw in (got.get("windows", {}), bad):                       # and read raw
                    dash = dash_in()
                    dash.a.windows = raw
                    draw(dash)
                    self.assertIn("b2", dash._rects)

    def test_the_owners_saved_layout_of_floating_windows_hides_nothing(self):
        """The layout saved before the panes (windows moved, a dialog docked among them) is not read: every box shows."""
        dash = dash_in()
        dash.a.windows = {k: {"wins": [{"panes": ["main", "b1"], "on": "b1", "free": [100, 3, 40, 12]},
                                       {"panes": ["picker"], "on": "picker", "dock": [0, 0, 1, 2]}],
                              "closed": ["a1"], "seen": ["main", "b1", "b2"]} for k in ("grid", "zoom")}
        draw(dash)
        self.assertEqual(set(dash.order), set(dash._boxes) - {"a1"})
        self.assertIn("main", dash._rects)
        self.assertNotIn("picker", dash._rects)

class OneShot(unittest.TestCase):
    def test_once_draws_the_frame_without_marks(self):
        dash = grid_dash("ascii")
        dash.a.mouse_tty, dash.a.once = False, True
        text = _render(dash.render(120, 30, fresh=False), 120, 30)
        self.assertEqual(len(text.splitlines()), 30)
        self.assertNotIn(" +  x ", text)


if __name__ == "__main__":
    unittest.main()
