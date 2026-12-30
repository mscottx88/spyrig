"""The navigation model, table-driven over every screen:
the comment block beside KEY_SCREENS in helptext.py states it. Plain lists move one row and clamp, Tab moves a row and
past the last one goes on to the next window, Home/End
reach the ends, PgUp/PgDn page; q closes every open screen and quits only from the main screen; Esc steps back one
level (a focused second pane before the screen); the wheel moves a selection where there is one; fold-all is all or
nothing and pressing it again changes nothing; the view follows the cursor the same way on help, settings and info:
only as far as needed, with a line to
spare. Grouped-list details (a folded group is one stop, ← → Space on headings) are in test_group_nav.py.
"""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_check as rc                     # noqa: E402
from render_check import d                    # noqa: E402
import test_group_nav as gn                   # noqa: E402
from proc_help import proc_z, zoomed

W, H = 160, 45


def opened(screen: str) -> d.Dashboard:
    dash = rc.frame_dash()
    rc.SCREENS[screen][0](dash, "emoji", "phosphor")
    rc.draw(dash, W, H)
    return dash


def position(dash: d.Dashboard, screen: str) -> int:
    """The selected row's place in a plain list (no search: every row is listed)."""
    if screen == "tree":
        return dash.tree_order.index(dash.sel)
    return getattr(dash, screen)["i"]


def size(dash: d.Dashboard, screen: str) -> int:
    if screen == "tree":
        return len(dash.tree_order)
    if screen == "waits":
        return len(dash.wait_items())
    if screen in ("layouts", "keysets"):
        return len(getattr(dash, screen)["names"])
    return len(getattr(dash, screen)["rows"])


class Base(unittest.TestCase):
    def setUp(self):
        fz = rc.frozen()
        fz.__enter__()
        self.addCleanup(fz.__exit__, None, None, None)


class PlainLists(Base):
    SCREENS = ("picker", "overview", "waits", "layouts", "keysets", "tree")

    def press(self, dash, *keys):
        for k in keys:
            dash.key(k)
            rc.draw(dash, W, H)

    def test_one_row_clamped_tab_wraps_home_end_and_a_page(self):
        """↑↓ one row, clamped at the ends; Tab / Shift+Tab one row, past the last (first) on to the next window, the
        list left open (tab_ring; not the tree: its Tab moves the focus, an exception); Home / End the ends; PgDn a page (the waiting list had no Home / End and no list had PgUp /
        PgDn before)."""
        for screen in self.SCREENS:
            with self.subTest(screen=screen):
                dash = opened(screen)
                n = size(dash, screen)
                self.assertGreaterEqual(n, 3, f"{screen}: the fixture needs three rows")
                self.press(dash, "home"); self.assertEqual(position(dash, screen), 0)
                self.press(dash, "up"); self.assertEqual(position(dash, screen), 0)          # clamped
                self.press(dash, "down"); self.assertEqual(position(dash, screen), 1)
                self.press(dash, "end"); self.assertEqual(position(dash, screen), n - 1)
                self.press(dash, "down"); self.assertEqual(position(dash, screen), n - 1)    # clamped
                self.press(dash, "home", "pgdn")
                self.assertEqual(position(dash, screen), min(n - 1, max(1, position(dash, screen))))
                self.assertGreater(position(dash, screen), 0, f"{screen}: PgDn did not move")
                self.press(dash, "pgup"); self.assertEqual(position(dash, screen), 0)
                if screen != "tree":
                    self.press(dash, "home", "next"); self.assertEqual(position(dash, screen), 1)   # Tab: a row
                    self.press(dash, "prev"); self.assertEqual(position(dash, screen), 0)
                    self.press(dash, "end", "next")                                                 # past the last:
                    self.assertEqual(position(dash, screen), n - 1)                                 # the next window
                    self.assertNotEqual(dash.front_window(), screen)
                    self.assertIsNotNone(getattr(dash, screen), f"{screen}: Tab closed it")

    def test_the_wheel_moves_the_selection_one_row(self):
        """A list's wheel moves its selection (info's tasks scrolled the list without moving it before)."""
        for screen in ("picker", "overview", "waits", "layouts", "keysets", "info"):
            with self.subTest(screen=screen):
                dash = opened(screen)
                state = getattr(dash, screen)
                state["i"] = 0
                rc.draw(dash, W, H)
                dash.mouse_wheel(1, {})
                self.assertEqual(state["i"], 1)


class EveryScreen(Base):
    OVERLAYS = ("help", "settings", "info", "waits", "picker", "overview", "history", "layouts", "keysets")

    def test_q_closes_the_open_screen_and_quits_only_from_the_main_screen(self):
        for screen in self.OVERLAYS:
            with self.subTest(screen=screen):
                dash = opened(screen)
                self.assertIsNotNone(dash.overlay_name())
                self.assertTrue(dash.key("q"), f"{screen}: q quit instead of closing it")
                self.assertIsNone(dash.overlay_name())
        for screen in ("grid", "tree"):
            with self.subTest(screen=screen):
                self.assertFalse(opened(screen).key("q"), f"{screen}: q did not quit")
        with self.subTest(screen="zoom"):   # a process window (redesign phase 2): q closes it, then quits
            dash = opened("zoom")
            self.assertTrue(dash.key("q"), "zoom: q quit instead of closing its window")
            self.assertEqual(dash.proc_windows(), [])
            self.assertFalse(dash.key("q"), "zoom: q did not quit after")

    def test_esc_leaves_a_focused_second_pane_before_the_screen(self):
        """A process window's full text and info's details: Esc goes back to the first pane, then leaves
        (zoom's full text left zoom at once before)."""
        dash = opened("zoom-detail")
        wid = zoomed(dash)
        self.assertEqual((wid is not None, proc_z(dash)["focus"]), (True, "detail"))
        dash.key("esc"); self.assertEqual((zoomed(dash), proc_z(dash)["focus"]), (wid, "list"))
        dash.key("esc"); self.assertEqual(dash.proc_windows(), [])

        dash = opened("info")
        dash.info_keys_to("details")
        rc.draw(dash, W, H)
        dash.key("esc"); self.assertEqual((dash.overlay_name(), dash.info.get("focus")), ("info", "list"))
        dash.key("esc"); self.assertIsNone(dash.overlay_name())

    def test_fold_all_is_all_or_nothing_and_again_changes_nothing(self):
        """- folds every group (help, settings, info) or every node under the main session (the tree); a second -
        changes nothing (the tree's second - folded the main session too before); = unfolds everything."""
        for screen in ("help", "settings", "info"):
            with self.subTest(screen=screen):
                dash = gn.open_screen(screen)
                frame = lambda: "\n".join(gn.frame(dash, screen).text)
                folded = lambda text: [label for _, label in gn.groups(dash, screen)
                                       if f"{dash.ic('fold_closed')} {label} (" in text]
                frame()
                dash.key("-")
                once = frame()
                self.assertEqual(len(folded(once)), len(gn.groups(dash, screen)), f"{screen}: - left a group open")
                dash.key("-")
                self.assertEqual(frame(), once, f"{screen}: a second - changed the screen")
                dash.key("=")
                self.assertEqual(folded(frame()), [], f"{screen}: = left a group folded")
        from test_folding import tree_dash, draw   # a tree with agents that have children of their own
        dash = tree_dash()
        draw(dash, W, H)
        dash.key("-"); draw(dash, W, H)
        once = list(dash.tree_order)
        self.assertLess(len(once), len(dash.__dict__["_ns"]), "the tree's - folded nothing")
        dash.key("-"); draw(dash, W, H)
        self.assertEqual(dash.tree_order, once, "tree: a second - folded more (the main session)")
        dash.key("="); draw(dash, W, H)
        self.assertGreater(len(dash.tree_order), len(once))


class FollowView(Base):
    """The view follows the cursor the same way on help, settings and info: Tab to a heading in view leaves the view
    alone; one below the view scrolls just enough to show it a line above the bottom; Shift+Tab to one above scrolls
    just enough to show it a line below the top (help's Tab put the heading at the top of the view before, and
    settings recentered on every move)."""
    SIZES = {"help": (160, 30), "settings": (160, 24), "info": (160, 22)}

    def draw(self, dash, screen):
        w, h = self.SIZES[screen]
        rc.draw(dash, w, h)
        if screen == "info":                     # the panel reads the lock afresh: keep the fixture's (test_group_nav)
            dash.lock_info = {"holders": [], "waiters": []}
            rc.draw(dash, w, h)

    def view(self, dash, screen, name):
        """(top line shown, lines shown, lines in all, the line of the heading `name`)."""
        if screen == "help":
            gi = [g for g, _ in dash.help_groups()].index(name)
            lines, at = dash._help_lines[1], dash._help_lines[2]
            return dash.help_top, dash._help_room, len(lines), at[("head", gi)][0]
        if screen == "settings":
            s = dash.settings
            entries = dash.settings_entries(dash.settings_rows())
            return s["top"], s["room"], len(entries), entries.index(("head", name))
        v = dash.info
        return v["top"], v["room"], v["total"], dash._info_heads[name]

    def test_tab_scrolls_only_as_far_as_needed(self):
        for screen in ("help", "settings", "info"):
            with self.subTest(screen=screen):
                dash = gn.open_screen(screen)
                self.draw(dash, screen)
                names = [n for n, _ in gn.groups(dash, screen)]
                moved_down = moved_up = False
                for _ in range(len(names) + 1):  # Tab through every group: each heading below the view scrolls to it
                    before = self.view(dash, screen, names[0])[0]
                    dash.key("next"); self.draw(dash, screen)
                    name = gn.cursor(dash, screen)
                    top, room, total, y = self.view(dash, screen, name)
                    self.assertTrue(top <= y < top + room, f"{screen}: {name} out of view")
                    if before <= y < before + room - 1:
                        self.assertEqual(top, before, f"{screen}: Tab to {name}, already in view, moved the view")
                    elif y >= before + room - 1:                       # below the view: just enough, a line to spare
                        moved_down = True
                        self.assertEqual(y - top, room - 2 if top < total - room else y - top, f"{screen}: {name}")
                        self.assertNotEqual(y, top, f"{screen}: Tab put {name} at the top of the view")
                    elif y < before:                                   # wrapped to the first: shown with its margin
                        self.assertEqual(top, max(0, y - 1))
                for _ in range(len(names)):      # Shift+Tab back up: a heading above the view shows a line below the top
                    before = self.view(dash, screen, names[0])[0]
                    dash.key("prev"); self.draw(dash, screen)
                    name = gn.cursor(dash, screen)
                    top, room, total, y = self.view(dash, screen, name)
                    self.assertTrue(top <= y < top + room, f"{screen}: {name} out of view")
                    if y < before + 1:
                        moved_up = moved_up or top < before
                        self.assertEqual(top, max(0, y - 1), f"{screen}: Shift+Tab to {name} above the view")
                    elif y < before + room - 1:
                        self.assertEqual(top, before)
                self.assertTrue(moved_down, f"{screen}: never scrolled (the screen fits: make it smaller)")


class TallCursor(unittest.TestCase):
    """A cursor taller than the room (a wrapped help row in a room of a few lines): follow_view settles on one view
    and keeps it. Before, its two rules fought over such a cursor (its first line at the top, then its last at the
    bottom), so the view moved on every frame."""

    def test_the_view_settles_and_a_view_inside_it_stays(self):
        y0, y1, total = 10, 15, 100
        for room in (1, 2, 3, 4, 5):
            for top in range(0, 30):
                with self.subTest(room=room, top=top):
                    once = d.follow_view(top, y0, y1, room, total)
                    self.assertEqual(d.follow_view(once, y0, y1, room, total), once, "the next frame moved it")
                    self.assertTrue(once <= y1 and y0 < once + room, "the cursor out of view")
                    if y0 >= top:                               # arriving from above: its first lines
                        self.assertEqual(once, y0)
                    elif y1 < top + room:                       # from below: its last lines
                        self.assertEqual(once, y1 - room + 1)
                    else:                                       # already inside it: stays
                        self.assertEqual(once, top)

    def test_a_cursor_that_fits_is_followed_as_before(self):
        self.assertEqual(d.follow_view(0, 10, 11, 5, 100), 8)    # below: ends a line above the bottom
        self.assertEqual(d.follow_view(20, 10, 11, 5, 100), 9)   # above: starts a line below the top
        self.assertEqual(d.follow_view(8, 10, 11, 5, 100), 8)    # in view: stays


if __name__ == "__main__":
    unittest.main()
