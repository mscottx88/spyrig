"""Process windows (redesign phase 2): one window per process, its
listing over its details, opened maximized by zoom (open_proc); restored (❐: "Normal window") it is
a window like any other. Esc, z and ✕ are the ways back; q closes it and never quits."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from rich.text import Text
from test_frame import LOOKS, button, dash_in, down
from test_frame_sides import check_sides
from test_mouse import draw, find, plain, press, release, text_at


def proc_dash(**kw):
    """The grid with b2 selected, b2 and a1 with 80 lines each (and their full texts), drawn once."""
    dash = dash_in(**kw)
    dash.sel, dash.deploys = "b2", {}
    for nid in ("b2", "a1"):
        dash._ns[nid].lines = [Text(f"{nid} line {i}") for i in range(80)]
        dash._ns[nid].details = [f"{nid} line {i} in full" for i in range(80)]
    draw(dash)
    return dash


def zlist_at(lines, wid):
    """A cell of a process window's listing, under its title line (its region tag carries the window)."""
    return find(lines, lambda m: (m.get("region") or ("",))[0] == "zlist" and m["region"][-1] == wid and "hit" not in m)


def window_keys(dash, *keys):
    """Window mode's keys, then out of it (an Esc that closes the fill offer first, after a dock at an edge)."""
    dash.key("W")
    for k in keys:
        dash.key(k)
    for _ in range(3):
        if dash.__dict__.get("winmode"):
            dash.key("esc")


class Opening(unittest.TestCase):

    def test_zoom_opens_the_process_in_a_window_of_its_own_maximized_with_the_keys(self):
        dash = proc_dash()
        wid = dash.open_proc("b2")
        self.assertEqual(wid, dash.proc_wid("b2"))
        self.assertTrue(wid.startswith("proc:") and wid.endswith(":b2"))
        lines = draw(dash)
        w = dash.desk().win_of(wid)
        self.assertTrue(w.max)
        self.assertEqual(dash.front_window(), wid)
        self.assertEqual(dash.active_pane(), f"{wid}/list")
        self.assertIn("b2", dash.doc_panes())                     # and the box in the grid
        self.assertEqual(dash.sel, "b2")
        top = dash._ws[0]
        self.assertIn("test:all", plain(lines, top))              # its title line: the process's name
        self.assertTrue(any("b2 line 79" in plain(lines, y) for y in range(top, top + 40)))

    def test_one_window_per_process_and_several_at_once(self):
        dash = proc_dash()
        b2, a1 = dash.open_proc("b2"), dash.open_proc("a1")
        self.assertNotEqual(b2, a1)
        self.assertEqual(dash.front_window(), a1)
        self.assertEqual(dash.open_proc("b2"), b2)                # again: the same window, in front
        draw(dash)
        self.assertEqual(sorted(dash.proc_windows()), sorted([a1, b2]))
        self.assertEqual(dash.front_window(), b2)
        self.assertEqual(dash.sel, "b2")

    def test_a_finished_or_unknown_process_opens_nothing(self):
        dash = proc_dash()
        self.assertIsNone(dash.open_proc("finished"))
        self.assertIsNone(dash.open_proc("no-such-node"))
        self.assertEqual(dash.proc_windows(), [])

    def test_a_line_given_puts_the_cursor_on_it(self):
        dash = proc_dash()
        wid = dash.open_proc("b2", line=12)
        z = dash._procs[wid]["z"]
        self.assertEqual((z["cursor"], z["follow"]), (12, False))

    def test_a_minimized_one_comes_back_maximized(self):
        dash = proc_dash()
        wid = dash.open_proc("b2")
        dash.key("z")                                            # restored by z? no: born maximized, z closes it
        self.assertNotIn(wid, dash.proc_windows())
        wid = dash.open_proc("b2")
        dash.desk().command("x", wid)                            # restored to a window
        dash.desk().command("m", wid)                            # then minimized
        draw(dash)
        self.assertEqual(dash.open_proc("b2"), wid)
        w = dash.desk().win_of(wid)
        self.assertTrue(w.max and not w.min)
        self.assertFalse(dash._procs[wid]["born_max"])          # Esc puts it back as it was, not closed
        dash.key("esc")
        self.assertIn(wid, dash.proc_windows())
        self.assertFalse(dash.desk().win_of(wid).max)


class BackAndRestore(unittest.TestCase):

    def test_esc_closes_one_that_zoom_opened(self):
        dash = proc_dash()
        wid = dash.open_proc("b2")
        draw(dash)
        self.assertTrue(dash.key("esc"))
        self.assertNotIn(wid, dash.proc_windows())
        self.assertIsNone(dash.desk().win_of(wid))
        self.assertEqual((dash.front_window(), dash.sel), ("", "b2"))   # the box keeps the selection

    def test_esc_on_the_details_first_goes_back_to_the_listing(self):
        dash = proc_dash()
        wid = dash.open_proc("b2")
        dash.key("next")
        self.assertEqual(dash.active_pane(), f"{wid}/detail")
        dash.key("esc")
        self.assertEqual(dash.active_pane(), f"{wid}/list")
        dash.key("esc")
        self.assertNotIn(wid, dash.proc_windows())

    def test_the_restore_button_makes_it_a_normal_window(self):
        # ❐ makes it a normal window; Esc, z and ✕ are the ways back
        dash = proc_dash()
        wid = dash.open_proc("b2")
        lines = draw(dash)
        press(dash, lines, *button(dash, wid, "max"))
        w = dash.desk().win_of(wid)
        self.assertFalse(w.max)
        self.assertIn(wid, dash.proc_windows())
        self.assertFalse(dash._procs[wid]["born_max"])
        lines = draw(dash)
        x, y, ww, _h = dash._rects[wid]
        self.assertLess(ww, 160)
        top = dash._ws[0] + y
        down(dash, lines, x + 6, top)                            # its title moves it
        release(dash, x + 1, top + 3, kind="drag")
        release(dash, x + 1, top + 3)
        draw(dash)
        self.assertEqual(dash._rects[wid][:2], (x - 5, y + 3))
        dash.key("esc")                                          # floating: Esc closes it
        self.assertNotIn(wid, dash.proc_windows())

    def test_z_maximizes_a_restored_one_and_z_again_puts_it_back(self):
        dash = proc_dash()
        wid = dash.open_proc("b2")
        dash.desk().command("x", wid)
        dash.desk_changed()
        rect = list(dash.desk().win_of(wid).rect)
        dash.key("z")
        self.assertTrue(dash.desk().win_of(wid).max)
        dash.key("z")
        self.assertIn(wid, dash.proc_windows())
        self.assertFalse(dash.desk().win_of(wid).max)
        dash.key("z")
        dash.key("esc")                                          # maximized from a window: Esc restores it
        self.assertIn(wid, dash.proc_windows())
        self.assertEqual(list(dash.desk().win_of(wid).rect), rect)

    def test_the_close_button_closes_it(self):
        dash = proc_dash()
        wid = dash.open_proc("b2")
        lines = draw(dash)
        press(dash, lines, *button(dash, wid, "close"))
        self.assertNotIn(wid, dash.proc_windows())

    def test_q_closes_a_process_window_and_never_quits(self):
        # plan-v2 §5.3: q closes the window it is in; it quits only from the session's window
        dash = proc_dash()
        wid = dash.open_proc("b2")
        self.assertTrue(dash.key("q"))
        self.assertNotIn(wid, dash.proc_windows())
        self.assertFalse(dash.key("q"))

    def test_esc_in_a_placed_one_gives_the_keys_back_and_it_stays(self):
        dash = proc_dash()
        wid = dash.open_proc("b2")
        dash.desk().command("x", wid)
        dash.desk_changed()
        draw(dash)
        window_keys(dash, "ctrl_left")                           # window mode: docked at the left edge
        self.assertTrue(dash.desk().win_of(wid).dock)
        self.assertEqual(dash.front_window(), wid)
        dash.key("esc")
        self.assertIn(wid, dash.proc_windows())
        self.assertEqual(dash.front_window(), "")


class ItsOwnState(unittest.TestCase):

    def test_each_window_keeps_its_own_cursor_and_the_keys_move_it_not_the_grid(self):
        dash = proc_dash()
        b2 = dash.open_proc("b2")
        for _ in range(3):
            dash.key("up")
        a1 = dash.open_proc("a1")
        draw(dash)
        zb, za = dash._procs[b2]["z"], dash._procs[a1]["z"]
        self.assertEqual((zb["cursor"], zb["follow"]), (76, False))
        self.assertTrue(za["follow"])
        dash.key("up")
        draw(dash)
        self.assertEqual((zb["cursor"], za["cursor"]), (76, 78))
        self.assertEqual(dash.sel, "a1")

    def test_the_wheel_and_a_click_act_on_the_window_under_the_pointer(self):
        dash = proc_dash()
        b2, a1 = dash.open_proc("b2"), dash.open_proc("a1")
        for wid in (b2, a1):
            dash.desk().command("x", wid)
        dash.desk().command("v", a1)                             # side by side, a1 with the keys
        lines = draw(dash)
        at = zlist_at(lines, b2)
        self.assertIsNotNone(at)
        ev = d.Mouse("wheel_up", *at)
        ev.hit = d.hit_at(lines, *at)
        dash.key(ev)
        self.assertFalse(dash._procs[b2]["z"]["follow"])
        self.assertTrue(dash._procs[a1]["z"]["follow"])
        self.assertEqual(dash.front_window(), a1)               # the wheel gives no keys
        press(dash, lines, *at)                                   # a click does
        self.assertEqual(dash.front_window(), b2)

    def test_search_in_one_window_is_its_own(self):
        dash = proc_dash()
        b2 = dash.open_proc("b2")
        for k in ("/", "1", "7", "enter"):
            dash.key(k)
        draw(dash)
        a1 = dash.open_proc("a1")
        draw(dash)
        self.assertTrue(dash._procs[b2]["z"]["search"].kept)
        self.assertIsNone(dash._procs[a1]["z"].get("search"))
        self.assertEqual(dash._procs[b2]["z"]["idx"], [17])

    def test_e_and_y_act_on_its_process(self):
        dash = proc_dash()
        dash.open_proc("a1")
        self.assertEqual(dash.sel, "a1")


class Lifetime(unittest.TestCase):

    def test_a_session_switch_parks_its_windows_and_back_brings_them(self):
        dash = proc_dash()
        wid = dash.open_proc("b2")
        dash.key("up")
        here = dash.tasks
        dash.tasks = here.parent.parent / "another-session" / "tasks"
        dash.park_procs()
        lines = draw(dash)
        self.assertEqual(dash.proc_windows(), [])
        self.assertEqual(dash.front_window(), "")
        self.assertNotIn(wid, [w.on for w in dash.desk().view])
        self.assertFalse(any("test:all" in plain(lines, y) and "-  ❐  ✕" in plain(lines, y) for y in range(45)))
        dash.tasks = here
        draw(dash)
        self.assertEqual(dash.proc_windows(), [wid])
        self.assertEqual(dash.front_window(), wid)
        self.assertEqual(dash._procs[wid]["z"]["cursor"], 78)

    def test_parked_windows_past_the_limit_are_forgotten_oldest_first(self):
        dash = proc_dash()
        dash.PROC_KEEP = 1
        b2, a1 = dash.open_proc("b2"), dash.open_proc("a1")
        dash.tasks = dash.tasks.parent.parent / "another-session" / "tasks"
        dash.park_procs()
        self.assertEqual(list(dash._procs), [a1])
        self.assertIsNone(dash.desk()._win(b2))

    def test_a_process_no_longer_listed_keeps_its_window(self):
        dash = proc_dash()
        wid = dash.open_proc("b2")
        draw(dash)
        for ns in (dash._ns, dash.__dict__.get("_ns_all") or {}):
            ns.pop("b2", None)
        dash._boxes.pop("b2", None)
        dash.order = [i for i in dash.order if i != "b2"]
        lines = draw(dash)
        top = dash._ws[0]
        self.assertIn(wid, dash.proc_windows())
        self.assertIn("no longer listed", plain(lines, top))
        self.assertTrue(any("b2 line 79" in plain(lines, y) for y in range(top, top + 40)))

    def test_w_r_maximizes_them_and_a_closed_one_never_comes_back_by_undo(self):
        dash = proc_dash()
        wid = dash.open_proc("b2")
        dash.desk().command("x", wid)
        dash.desk_changed()
        draw(dash)
        window_keys(dash, "ctrl_left")
        self.assertTrue(dash.desk().win_of(wid).dock)
        window_keys(dash, "r")
        draw(dash)
        w = dash.desk().win_of(wid)                              # its default: maximized (window contract G8)
        self.assertTrue(w.max and not w.dock)
        window_keys(dash, "z")                                   # W z: docked at the left again
        draw(dash)
        self.assertTrue(dash.desk().win_of(wid).dock)
        dash.close_pane(wid)
        for _ in range(4):
            window_keys(dash, "z")
        draw(dash)
        self.assertIsNone(dash.desk().win_of(wid))
        self.assertNotIn(wid, dash.proc_windows())

    def test_its_split_is_saved_as_zooms_and_used_by_the_next_one(self):
        dash = proc_dash()
        dash.a.windows = {}
        wid = dash.open_proc("b2")
        draw(dash)
        dash.focus_pane(f"{wid}/detail")
        dash.key("ctrl_up")                                       # its details maximized in it
        g = dash._procs[wid]["grid"]
        self.assertEqual(g.max, f"{wid}/detail")
        saved = dash.a.windows["zoom"]["panes"]
        self.assertEqual(saved["max"], "zoom:detail")
        a1 = dash.open_proc("a1")
        self.assertEqual(dash._procs[a1]["grid"].max, f"{a1}/detail")


class Drawn(unittest.TestCase):

    def test_one_title_line_the_listing_on_it_and_the_details_labelled(self):
        for theme, icons in LOOKS:
            with self.subTest(theme=theme, icons=icons):
                dash = proc_dash(theme=theme, icons=icons)
                wid = dash.open_proc("b2")
                lines = draw(dash)
                top = dash._ws[0]
                self.assertIn("test:all", plain(lines, top))
                x, y, _w, _h = dash._rects[f"{wid}/list"]
                self.assertEqual(y + dash._ws[0], top)            # the listing's top line is the title line
                self.assertFalse(any("test:all" in plain(lines, r) for r in range(top + 1, top + 40)))
                dy = dash._rects[f"{wid}/detail"][1] + dash._ws[0]
                self.assertIn("details · line 80", plain(lines, dy))
                labels = [m for r in range(top, top + 40) for s in lines[r] if s.style is not None and s.style.meta
                          for m in (s.style.meta.get("label"),) if m]
                self.assertIn(f"{wid}/list", labels)              # its label on the title line: the grip that pulls
                self.assertIn(" listing ", plain(lines, top))      # it out while its details are beside it
                self.assertIn(f"{wid}/detail", labels)

    def test_the_focused_part_shows_without_color_too(self):
        for theme in ("mono", "terminal", "phosphor"):
            with self.subTest(theme=theme):
                dash = proc_dash(theme=theme)
                wid = dash.open_proc("b2")
                dash.key("next")
                lines = draw(dash)
                dy = dash._rects[f"{wid}/detail"][1] + dash._ws[0]
                at = next(i for i, s in enumerate(lines[dy]) if "details · line" in s.text)
                self.assertTrue(lines[dy][at].style.reverse)

    def test_the_frames_sides_run_its_whole_height(self):
        for theme, icons in LOOKS:
            for W, H in ((160, 45), (93, 52), (78, 52)):
                with self.subTest(theme=theme, icons=icons, size=(W, H)):
                    dash = proc_dash(theme=theme, icons=icons)
                    dash.open_proc("b2")
                    check_sides(self, dash, draw(dash, W, H), W, H, "process window")

    def test_docked_into_the_session_window_its_name_is_the_listings_label(self):
        for theme in ("phosphor", "mono", "terminal"):
            with self.subTest(theme=theme):
                dash = proc_dash(theme=theme)
                wid = dash.open_proc("b2")
                dash.desk().command("x", wid)
                dash.desk_changed()
                draw(dash)
                window_keys(dash, "d")                           # W d: into the window that had the keys before
                self.assertEqual(dash.desk().host_of(wid), dash.DOC)
                lines = draw(dash)
                top = dash._ws[0] + dash._rects[f"{wid}/list"][1]
                row = plain(lines, top)
                self.assertIn("main session", row)                # one title line: the group's
                self.assertIn("test:all", row)                    # the process's name, its listing's label there
                labels = [s.style.meta.get("label") for s in lines[top] if s.style is not None and s.style.meta]
                self.assertIn(f"{wid}/list", labels)
                self.assertEqual(dash.active_pane(), f"{wid}/list")

    def test_maximized_in_the_session_windows_group_it_shows_alone(self):
        # W Ctrl+↑ on a window docked into the session's: the group shows it alone, the session's window maximized or
        # not. The session's grid was drawn whole under it (help hidden; a process window's details over the boxes,
        # whose tails crossed its own and crashed a frame: random play, seed 110)
        for what in ("process", "help"):
            for theme, icons in LOOKS:
                with self.subTest(what=what, theme=theme, icons=icons):
                    dash = proc_dash(theme=theme, icons=icons)
                    if what == "process":
                        wid, shows = dash.open_proc("a1"), "a1 line 79"
                        window_keys(dash, "x")                     # a normal window, then docked
                    else:
                        dash.key("?")
                        wid, shows = "help", "Attention hooks"
                    draw(dash)
                    window_keys(dash, "d")
                    self.assertEqual(dash.desk().host_of(wid), dash.DOC)
                    window_keys(dash, "ctrl_up")
                    self.assertEqual(dash.desk().groups[dash.DOC].max, wid)
                    for session in ("maximized", "restored"):
                        lines = draw(dash)
                        text = "\n".join(plain(lines, y) for y in range(45))
                        self.assertIn(shows, text, session)
                        self.assertNotIn("b2 line 7", text, session)       # the grid's test:all box
                        self.assertFalse({"b2", "a1"} & set(dash._rects), session)   # nor its boxes to click
                        check_sides(self, dash, lines, 160, 45, f"{what} maximized in the group, {session}")
                        dash.desk().command("x", dash.DOC)         # the session's window (the group's) restored (W x
                        dash.after_desk()                          # on the member: maximized or restored in its group)

    def test_the_window_list_has_it_lit_while_it_has_the_keys(self):
        dash = proc_dash()
        wid = dash.open_proc("b2")
        draw(dash)
        rows = [r for r in dash.window_rows() if r["on"] == wid]
        self.assertEqual(len(rows), 1)
        self.assertEqual(dash.pane_name(wid), "test:all")
        t = dash.window_list(300, dash.desk())
        lit = [t.plain[s.start:s.end] for s in t.spans if "reverse" in str(s.style)]
        self.assertTrue(any("test:all" in x for x in lit), lit)

    def test_the_comet_is_on_the_front_windows_focused_part(self):
        dash = proc_dash()
        wid = dash.open_proc("b2")
        self.assertEqual(dash.active_window(), f"{wid}/list")
        dash.key("next")
        self.assertEqual(dash.active_window(), f"{wid}/detail")
        dash.key("esc"); dash.key("esc")
        self.assertEqual(dash.active_window(), "grid")


def docked_a1(dash, into=None):
    """a1's window, a normal window, then docked into the session's window (W d), or into `into`'s group, its split
    moved off the default: (its id, its rects as docked)."""
    wid = dash.open_proc("a1")
    window_keys(dash, "x")
    draw(dash)
    if into is None:
        window_keys(dash, "d")
    else:
        dash.desk().dock(wid, into, None, "right")
        dash.after_desk()
    desk = dash.desk()
    host = desk.host_of(wid)
    desk.groups[host].own().kids[0].w = 2.0                         # a size of its own
    draw(dash)
    return wid, {k: v for k, v in dash._rects.items() if k.startswith(wid)}


class DockedZoom(unittest.TestCase):
    """zoom on a docked process window maximizes it alone; Esc puts it back docked (the same host,
    side and size). W x and Ctrl+↑ on a member keep the group's behavior; ❐ makes it a normal window, undocked."""

    def zoomed_alone(self, dash, wid):
        w = dash.desk().win_of(wid)
        self.assertIsNone(dash.desk().host_of(wid))
        self.assertTrue(w.max and w.panes == [wid])
        self.assertEqual((dash.front_window(), dash._rects[wid]), (wid, (0, 0, 160, 40)))

    def test_z_in_it_maximizes_it_alone_and_esc_and_z_dock_it_back_the_same(self):
        for way_in, way_back in (("z", "esc"), ("z", "z")):
            with self.subTest(way_in=way_in, way_back=way_back):
                dash = proc_dash()
                wid, rects = docked_a1(dash)
                undo = len(dash.desk().undo)
                dash.key(way_in); draw(dash)
                self.zoomed_alone(dash, wid)
                self.assertNotIn("b2 line 7", "\n".join(plain(draw(dash), y) for y in range(45)))   # the grid hidden
                dash.key(way_back); draw(dash)
                self.assertEqual(dash.desk().host_of(wid), dash.DOC)
                self.assertEqual({k: v for k, v in dash._rects.items() if k.startswith(wid)}, rects)
                self.assertEqual((dash.front_window(), len(dash.desk().undo)), (wid, undo))   # no undo step

    def test_its_box_and_the_other_ways_in_maximize_it_alone_too(self):
        for way in ("enter", "z", "open_proc"):
            with self.subTest(way=way):
                dash = proc_dash()
                wid, rects = docked_a1(dash)
                dash.key("esc"); draw(dash)                     # placed: the keys back to the grid, it stays
                self.assertEqual((dash.front_proc(), dash.desk().host_of(wid)), (None, dash.DOC))
                dash.sel = "a1"
                dash.open_proc("a1") if way == "open_proc" else dash.key(way)
                draw(dash)
                self.zoomed_alone(dash, wid)
                dash.key("esc"); draw(dash)
                self.assertEqual(dash.desk().host_of(wid), dash.DOC)
                self.assertEqual({k: v for k, v in dash._rects.items() if k.startswith(wid)}, rects)

    def test_restore_makes_it_a_normal_window_undocked(self):
        dash = proc_dash()
        wid, _ = docked_a1(dash)
        dash.key("z"); lines = draw(dash)
        press(dash, lines, *button(dash, wid, "max"))           # ❐
        draw(dash)
        w = dash.desk().win_of(wid)
        self.assertFalse(w.max)
        self.assertIsNone(dash.desk().host_of(wid))
        self.assertIsNone(dash._procs[wid]["docked"])
        dash.key("esc"); draw(dash)                             # floating: Esc closes it
        self.assertNotIn(wid, dash.proc_windows())

    def test_w_x_and_ctrl_up_on_a_member_keep_the_groups_behavior(self):
        for keys in (("x",), ("ctrl_up",)):
            with self.subTest(keys=keys):
                dash = proc_dash()
                wid, _ = docked_a1(dash)
                window_keys(dash, *keys); draw(dash)
                self.assertEqual(dash.desk().host_of(wid), dash.DOC)
                self.assertIsNone(dash._procs[wid]["docked"])

    def test_docked_into_another_process_window_it_goes_back_there(self):
        dash = proc_dash()
        b2 = dash.open_proc("b2")
        window_keys(dash, "x"); draw(dash)
        wid, rects = docked_a1(dash, into=b2)
        self.assertEqual(dash.desk().host_of(wid), b2)
        dash.front(wid)
        dash.key("z"); draw(dash)
        self.zoomed_alone(dash, wid)
        dash.key("esc"); draw(dash)
        self.assertEqual(dash.desk().host_of(wid), b2)
        self.assertEqual({k: v for k, v in dash._rects.items() if k.startswith(wid)}, rects)


class EntryPoints(unittest.TestCase):
    """2.4: zoom's ways in open the process window (Enter, z, a click on a box's line, info's Enter, `!`, the menus)."""

    def test_enter_and_z_on_a_box_open_its_window_maximized_over_the_grid(self):
        for k in ("enter", "z"):
            with self.subTest(key=k):
                dash = proc_dash()
                dash.key(k); draw(dash)
                wid = dash.front_proc()
                self.assertEqual(wid, dash.proc_wid("b2"))
                self.assertTrue(dash.desk().win_of(wid).max)
                self.assertIn("b2", dash._rects)                         # and its box still tiled there
                self.assertEqual(dash.screen_name(), "process")

    def test_enter_on_a_box_whose_window_is_minimized_brings_that_one_back(self):
        dash = proc_dash()
        dash.key("enter"); draw(dash)
        wid = dash.front_proc()
        window_keys(dash, "m"); draw(dash)
        self.assertIsNone(dash.front_proc())
        dash.key("enter"); draw(dash)
        w = dash.desk().win_of(wid)
        self.assertEqual((dash.proc_windows(), dash.front_proc(), w.min, w.max), ([wid], wid, False, True))

    def test_a_double_click_on_a_boxs_line_opens_its_window_with_the_cursor_on_that_line(self):
        dash = proc_dash()
        dash.a.mouse, dash.a.mouse_tty = True, True
        lines = draw(dash)
        x, y = text_at(lines, "b2 line 77")
        press(dash, lines, x + 1, y)
        self.assertIsNone(dash.front_proc(), "a click selects the line")
        press(dash, lines, x + 1, y)
        wid = dash.front_proc()
        self.assertEqual(wid, dash.proc_wid("b2"))
        self.assertEqual((dash._procs[wid]["z"]["cursor"], dash._procs[wid]["z"]["follow"]), (77, False))

    def test_infos_enter_opens_the_tasks_window(self):
        dash = proc_dash()
        dash.key("i"); draw(dash)
        dash.info_open("b2")
        wid = dash.front_proc()
        self.assertEqual((wid, dash.info), (dash.proc_wid("b2"), None))   # a floating info closes
        self.assertTrue(dash.desk().win_of(wid).max)

    def test_bang_in_a_process_window_opens_the_waiting_items_window(self):
        dash = proc_dash()
        dash.wait_items = lambda now=None: [dict(tasks=dash.tasks, node="a1", kind="permission", mark="!", what="Bash: x",
                                                 where="main session", since=0, dim=False)]
        dash.key("enter")
        dash.key("!")
        self.assertEqual(dash.front_proc(), dash.proc_wid("a1"))
        self.assertTrue(dash.desk().win_of(dash.proc_wid("a1")).max)
        self.assertEqual(dash.proc_windows(), [dash.proc_wid("b2"), dash.proc_wid("a1")])

    def test_view_process_tree_shows_the_sidebar_and_the_window_moves_beside_it(self):
        """(It stayed maximized, the tree opened behind it; now a drill-in with the tree on screen shows the
        process beside it, so v moved it there, design tree-drill 4.2. Now the key v does nothing in
        a process window, converted by design: the menu's View > Process tree does it.)"""
        dash = proc_dash()
        dash.key("enter"); draw(dash)
        wid = dash.front_proc()
        dash.key("v"); draw(dash)
        self.assertEqual((dash.sidebar, dash.desk().win_of(wid).max), (False, True))
        dash.menu_do(("main", "v")); draw(dash)
        self.assertEqual((dash.sidebar, dash.front_proc(), dash.desk().win_of(wid).max), (True, wid, False))
        self.assertEqual(dash.desk().stand_in_for(dash.DOC), wid)

    def test_process_zoom_in_the_menu_acts_as_enter_in_the_window(self):
        dash = proc_dash()
        dash.open_proc("b2"); draw(dash)
        zoom = next(i for menu in dash.menus() for i in d.menus.value(menu.items)
                    if not i.sep and i.submenu is None and i.key == "Enter" and "Zoom" in i.label)
        dash.menu_do(zoom.action)
        wid = dash.proc_wid("b2")                                 # Enter there: the line's details come out
        self.assertEqual((dash.proc_windows(), dash.part_window(f"{wid}/detail")), ([wid], f"{wid}/detail"))

    def test_the_keys_row_and_help_name_q_close_in_a_process_window(self):
        row = d.screen_keys("process", "symbols")
        self.assertTrue(row.startswith("? help · Esc back · ↑↓ move"))
        self.assertTrue(row.endswith("q close"))
        self.assertIn("z zoom", row)
        self.assertIn(("", "u", "wrap"), d.KEY_SCREENS["process:detail"])


class NoZoomView(unittest.TestCase):
    """2.5: zoom is no view any more (a process window is): no View > Zoom, no zoom panes in the session's window."""

    def test_the_view_menu_has_the_process_tree_and_the_process_menu_zooms(self):
        dash = proc_dash()
        by = {m.title.replace("&", ""): [i for i in d.menus.value(m.items) if not i.sep and i.submenu is None]
              for m in dash.menus()}
        self.assertEqual([i.label.replace("&", "") for i in by["View"] if i.radio is not None], [])   # (no radios: grid/tree is not a choice)
        self.assertEqual(by["View"][0].label.replace("&", ""), "Process tree")
        self.assertIsNotNone(by["View"][0].check)
        self.assertNotIn("Zoom", [i.label.replace("&", "") for i in by["View"]])
        zoom = next(i for i in by["Process"] if i.label.replace("&", "") == "Zoom")
        dash.open_proc("b2")
        self.assertTrue(d.menus.value(zoom.enabled))   # in a process window too

    def test_the_session_window_has_no_zoom_panes(self):
        self.assertFalse({"zoom:list", "zoom:detail"} & d.windows.FIXED)
        self.assertNotIn("zoom:list", d.Dashboard.PANE_NAMES)
        dash = proc_dash()
        dash.key("enter")
        self.assertEqual(dash.setting_choices("tree_sidebar"), [True, False])


if __name__ == "__main__":
    unittest.main()
