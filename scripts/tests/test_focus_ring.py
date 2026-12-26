"""The Tab ring (Tab is a ring, not a toggle): one focus
order for Tab and Shift+Tab, Process > Next / Previous, the keys row and the focus marks: the sidebar (when it is on screen),
then the boxes as drawn (page by page, within a page top to bottom, then left to right: after boxes were
dragged Tab follows the screen, so Tab and the arrows agree), then every other window in view (a process window's
listing and details, a stop each), then round to the sidebar. Shift+Tab is its exact reverse; a
sidebar that is off or hidden by the width is no stop, so no press is dead."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from rich.text import Text
from test_frame import LOOKS
from test_mouse import draw
from test_sidebar import side_help


def process_item(dash, label):
    for menu in dash.menus():
        if menu.title == "&Process":
            return next(i for i in menu.items if getattr(i, "label", None) == label)
    raise AssertionError(label)


def screen_ring(dash, W, H):
    """The ring as the screen shows it, worked out from the drawn rects alone: the sidebar when it is drawn, then each
    page's boxes by position (a page is looked at by making it the current one)."""
    draw(dash, W, H)
    out = ["tree"] if "tree" in dash._rects else []
    seen = set()
    for page in list(dash.per_page):
        first = next((p for p in page if p in dash.order), None)
        if first is None:
            continue
        dash.focus_pane(first)
        draw(dash, W, H)
        boxes = [p for p in page if p in dash.order and p in dash._rects and p not in seen]
        out += sorted(boxes, key=lambda p: (dash._rects[p][1], dash._rects[p][0]))
        seen |= set(boxes)
    return out


def stop(dash):
    return dash.tab_stop()   # ("tree" while the sidebar has the keys, else the selected box, or another window's stop)


def press(dash, k, W, H):
    dash.key(k)
    draw(dash, W, H)


def torn_off(dash):
    dash.focus_pane("b2")
    dash.undock("b2")
    return dash


def moved(dash):
    """Boxes dragged about: a2 beside main's row, a4 into the top row, so the screen is no longer the process order."""
    draw(dash)
    g = dash.doc_grid()
    g.dock("a2", "b1", "left")
    g.dock("a4", "main", "right")
    dash._grid_rev = dash.__dict__.get("_grid_rev", 0) + 1
    return dash


def one_box(dash):
    keep = {"main"}
    dash._ns = {k: v for k, v in dash._ns.items() if k in keep}
    dash.deploys = {}
    return dash


def beside(dash):
    wid = dash.open_proc("b2")
    dash.desk().command("x", wid)                      # a normal window, beside the session's
    draw(dash)
    dash.front("")                                     # the session's window has the keys
    return dash


CASES = (
    ("sidebar shown 160x45", dict(), 160, 45, None),
    ("sidebar shown 78x52 (24 wide)", dict(), 78, 52, None),
    ("hidden by the width 46x30", dict(), 46, 30, None),
    ("sidebar off 93x52", dict(sidebar=False), 93, 52, None),
    ("sidebar off 160x45", dict(sidebar=False), 160, 45, None),
    ("one box 160x45", dict(), 160, 45, one_box),
    ("three pages 78x20", dict(), 78, 20, None),
    ("three pages, sidebar off 78x20", dict(sidebar=False), 78, 20, None),
    ("a process window beside the session window", dict(), 160, 45, beside),
    ("a box torn off into a window", dict(), 160, 45, torn_off),
    ("boxes dragged about, sidebar on", dict(), 160, 45, moved),
    ("boxes dragged about, sidebar off", dict(sidebar=False), 160, 45, moved),
)


class Ring(unittest.TestCase):
    def walk(self, name, kw, W, H, prep, theme="phosphor", icons="emoji"):
        dash = side_help(theme, icons, **kw)
        if prep is not None:
            prep(dash)
        ring = screen_ring(dash, W, H)
        self.assertTrue(ring, name)
        more = [p for p in dash.tab_ring() if p not in ring]   # every other window in view, after the session's stops
        if prep is beside:
            self.assertEqual(more, [p for p in dash.tab_ring() if p.startswith("proc:")], name)
            self.assertEqual(len(more), 2, "the process window's listing and details: a stop each")
        ring = ring + more
        dash.sel, dash.side_focus = "main", False
        if name.startswith("boxes dragged"):
            self.assertNotEqual([p for p in ring if p != "tree"], [p for p in dash.order if p in ring],
                                "the screen order is not the process order here: the case that tells them apart")
        draw(dash, W, H)
        return dash, ring

    def test_tab_walks_the_screen_order_round_and_shift_tab_is_its_exact_reverse_at_every_press(self):
        for name, kw, W, H, prep in CASES:
            with self.subTest(case=name):
                dash, ring = self.walk(name, kw, W, H, prep)
                start = ring.index("main") if "main" in ring else 0
                dash.focus_pane(ring[start])
                draw(dash, W, H)
                at, got = start, [stop(dash)]
                for n in range(2 * len(ring) + 3):               # (a) the order is the screen's, round and round
                    press(dash, "next", W, H)
                    at = (at + 1) % len(ring)
                    self.assertEqual(stop(dash), ring[at], f"Tab {n + 1}: stops {got}")
                    self.assertEqual(dash.focus_ring()[0] if ring[0] == "tree" else ring[0], ring[0])
                    got.append(stop(dash))
                    # (c) the keys row, the active pane and the lit border name the stop
                    here = ring[at]
                    if not here.startswith("proc:"):
                        self.assertEqual(dash.active_pane(), here if here == "tree" else dash.sel)
                        self.assertEqual(dash.screen_name(), "tree" if here == "tree" else
                                         "grid:tree" if "tree" in ring else "grid")
                    # (b) Tab then Shift+Tab goes back to where it was
                    press(dash, "prev", W, H)
                    self.assertEqual(stop(dash), ring[(at - 1) % len(ring)])
                    press(dash, "next", W, H)
                    self.assertEqual(stop(dash), here)
                self.assertEqual(got[1:len(ring) + 1], [ring[(start + i) % len(ring)] for i in range(1, len(ring) + 1)])
                self.assertEqual(got[len(ring) + 1], got[1], f"a lap is exactly {len(ring)} presses")
                for n in range(len(ring)):                       # Shift+Tab: the same ring the other way
                    press(dash, "prev", W, H)
                    at = (at - 1) % len(ring)
                    self.assertEqual(stop(dash), ring[at])

    def test_process_next_and_previous_give_the_same_sequence_as_the_keys(self):
        for name, kw, W, H, prep in CASES:
            with self.subTest(case=name):
                dash, ring = self.walk(name, kw, W, H, prep)
                keys = side_help(**kw)
                if prep is not None:
                    prep(keys)
                draw(keys, W, H)
                keys.sel, keys.side_focus = "main", False
                dash.focus_pane(ring[0])
                keys.focus_pane(ring[0])
                draw(dash, W, H), draw(keys, W, H)
                nxt, prv = process_item(dash, "&Next"), process_item(dash, "&Previous")
                a, b = [], []
                for _ in range(len(ring) + 2):
                    dash.menu_do(nxt.action); draw(dash, W, H)
                    keys.key("next"); draw(keys, W, H)
                    a.append(stop(dash)); b.append(stop(keys))
                self.assertEqual(a, b)
                for _ in range(len(ring) + 2):
                    dash.menu_do(prv.action); draw(dash, W, H)
                    keys.key("prev"); draw(keys, W, H)
                    a.append(stop(dash)); b.append(stop(keys))
                self.assertEqual(a, b)

    def test_window_modes_tab_visits_the_same_stops_in_the_same_order(self):
        dash = side_help()
        draw(dash)
        dash.focus_pane("main")
        ring = screen_ring(dash, 160, 45)
        dash.focus_pane("main")
        draw(dash)
        dash.key("W")
        got = []
        for _ in range(len(ring)):
            dash.key("next"); draw(dash)
            got.append(dash.active_pane())
        want = [p for p in ring if p in dash._rects]
        self.assertEqual(want[0], "tree", "the sidebar is the first stop of window mode's Tab too")
        i = want.index("main")
        self.assertEqual(got[:len(want) - 1], [want[(i + 1 + k) % len(want)] for k in range(len(want) - 1)])

    def test_the_ring_in_every_look(self):
        for theme, icons in LOOKS:
            with self.subTest(theme=theme, icons=icons):
                dash, ring = self.walk("x", dict(), 93, 52, None, theme, icons)
                got = []
                for _ in range(len(ring)):
                    press(dash, "next", 93, 52)
                    got.append(stop(dash))
                self.assertEqual(sorted(got), sorted(ring))

    def test_a_hidden_sidebar_is_no_stop_and_keeps_the_keys_for_when_it_comes_back(self):
        dash = side_help()
        draw(dash, 160, 45)
        dash.focus_pane("tree")
        self.assertTrue(dash.side_active())
        draw(dash, 46, 30)                                       # resized below 47 columns
        self.assertFalse(dash.side_active(), "no room: the boxes have the keys")
        self.assertNotIn("tree", dash.focus_ring())
        draw(dash, 160, 45)
        self.assertTrue(dash.side_active(), "the intent was kept while it was hidden: the sidebar has the keys again")
        draw(dash, 46, 30)
        first = dash.sel
        press(dash, "next", 46, 30)
        self.assertNotEqual(dash.sel, first, "Tab is not dead while it is hidden")
        press(dash, "prev", 46, 30)
        self.assertEqual(dash.sel, first)

    def test_after_boxes_were_dragged_tab_follows_the_screen_with_the_sidebar_off_too(self):
        """(Q3): the ring is the screen's order everywhere. It was the process order, so after a drag Tab
        jumped across the screen while the arrows followed it."""
        dash = moved(side_help(sidebar=False))
        ring = screen_ring(dash, 160, 45)
        self.assertEqual(ring[:4], ["main", "a4", "a2", "b1"], "the top row, left to right, as drawn")
        dash.focus_pane("main")
        got = []
        for _ in range(4):
            press(dash, "next", 160, 45)
            got.append(dash.sel)
        self.assertEqual(got, ["a4", "a2", "b1", "b2"])


if __name__ == "__main__":
    unittest.main()
