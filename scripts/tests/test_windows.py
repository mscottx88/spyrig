"""The window rules (spyrig.windows.Desk): docking, snapping, the layouts bar, the fill offer, stacks, shared borders,
minimize / maximize / close, keys, undo and saving; panes coming and going; and the view's own layout beside what is
docked. The checks of the owner's approved trial (window_test.py), played on the rules alone."""
import json
import random
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from spyrig import windows as cw                                 # noqa: E402

NAMES = ["main", "agents", "commands", "tasks", "history"]
W, H = 120, 36


def rows(ids, free):
    """A view's own layout: the windows one above the other."""
    x, y, w, h = free
    n = len(ids)
    return {p: (x, y + h * i // n, w, h * (i + 1) // n - h * i // n) for i, p in enumerate(ids)}


def columns(ids, free):
    x, y, w, h = free
    n = len(ids)
    return {p: (x + w * i // n, y, w * (i + 1) // n - w * i // n, h) for i, p in enumerate(ids)}


class Play:
    """A desk with a screen: floating (each pane at a cascaded default place, as the trial began) or auto."""

    def __init__(self, floating=True, names=NAMES, size=(W, H), auto=rows, desk=None):
        self.desk, self.names, self.size, self.auto = desk or cw.Desk(), list(names), size, auto
        self.floats = {n: (3 + 9 * i, 1 + 3 * i, 50, 12) for i, n in enumerate(names)} if floating else {}
        self.draw()

    def draw(self):
        return self.desk.arrange(self.names, *self.size, self.auto, floats=self.floats)

    def win(self, name):
        return self.desk.win_of(name)

    def grab(self, w, X, Y, drop=True, at=20):
        x, y, *_ = w.rect
        return self.drag(x + at, y, X, Y, drop)

    def drag(self, x, y, X, Y, drop=True):
        got = self.desk.press(x, y)
        self.desk.pull(X, Y)
        if drop:
            got = self.desk.drop()
        self.draw()
        return got

    def whole(self):
        got = [p for w in self.desk.view + self.desk.minimized for p in (*w.tabs, *w.docked)] + \
            [p for p in self.desk.closed if p in self.names]
        return sorted(got) == sorted(self.names)


def covered(wins, w=W, h=H):
    """The windows' places (before they share a line with a neighbor: Win.base) tile the area exactly once."""
    grid = [[0] * w for _ in range(h)]
    for v in wins:
        x, y, ww, hh = v.base
        for r in range(y, y + hh):
            for c in range(x, x + ww):
                grid[r][c] += 1
    return all(v == 1 for r in grid for v in r)


class Auto(unittest.TestCase):
    def test_with_nothing_placed_it_is_the_views_own_layout_exactly(self):
        for auto in (rows, columns):
            p = Play(False, auto=auto)
            self.assertEqual({w.on: tuple(w.rect) for w in p.draw()}, auto(NAMES, (0, 0, W, H)))
            self.assertEqual([w.on for w in p.desk.view], NAMES)
            self.assertEqual({w.state for w in p.desk.view}, {"auto"})
            self.assertEqual(p.desk.to_json(), {"wins": [], "closed": [], "seen": []})
        one = cw.Desk()                                            # a rect smaller than the least size is not touched
        self.assertEqual(one.arrange(["a"], 30, 10, lambda ids, free: {"a": (1, 1, 5, 2)})[0].rect, [1, 1, 5, 2])

    def test_auto_panes_flow_in_the_largest_free_rectangle(self):
        p = Play(False)
        p.desk.step("left", "main"); p.draw()
        self.assertEqual(p.win("main").base, [0, 0, 60, 36])
        self.assertEqual(p.win("main").rect, [0, 0, 61, 36])      # drawn: its right border is theirs (seams)
        self.assertEqual([tuple(p.win(n).rect) for n in NAMES[1:]], list(rows(NAMES[1:], (60, 0, 60, 36)).values()))
        p.desk.step("up", "main"); p.draw()                        # a quarter: the larger rest is a half
        self.assertEqual(p.win("main").base, [0, 0, 60, 18])
        self.assertEqual(sum(p.win(n).base[2] * p.win(n).base[3] for n in NAMES[1:]), 60 * 36)

    def test_largest_free(self):
        self.assertEqual(cw.largest_free(100, 40, []), [0, 0, 100, 40])
        self.assertEqual(cw.largest_free(100, 40, [[0, 0, 30, 40]]), [30, 0, 70, 40])
        self.assertEqual(cw.largest_free(100, 40, [[0, 0, 100, 10], [0, 30, 100, 10]]), [0, 10, 100, 20])
        self.assertIsNone(cw.largest_free(100, 40, [[0, 0, 90, 40]]))             # 10 columns: under the least width
        self.assertIsNone(cw.largest_free(100, 40, [[-5, -5, 200, 200]]))

    def test_a_new_pane_is_never_hidden_behind_a_full_set_of_docks(self):
        p = Play(False)
        p.desk.command("t"); p.draw()
        self.assertTrue(covered(p.desk.view))
        p.names.append("new"); p.draw()
        self.assertEqual(p.win("new").rect, [90, 0, 30, 36])
        self.assertTrue(covered(p.desk.view))                      # the docks made room, none overlaps
        p.names.remove("new"); p.draw()
        self.assertTrue(covered(p.desk.view))

    def test_panes_that_vanish_leave_the_others_and_come_back_to_their_place(self):
        p = Play(False)
        p.desk.step("left", "agents"); p.draw()
        at = list(p.win("agents").rect)
        p.names.remove("agents"); p.draw()
        self.assertIsNone(p.win("agents"))
        self.assertEqual({w.on: tuple(w.rect) for w in p.desk.view}, rows(p.names, (0, 0, W, H)))
        p.names.insert(1, "agents"); p.draw()
        self.assertEqual(p.win("agents").rect, at)

    def test_a_vanished_tab_leaves_its_stack(self):
        p = Play()
        p.desk.command("s"); p.draw()
        w = p.desk.view[0]
        self.assertEqual(len(w.tabs), 5)
        p.desk.activate("tasks")
        p.names.remove("tasks"); p.draw()
        self.assertEqual((len(w.tabs), w.on in w.tabs), (4, True))
        p.names.append("tasks"); p.draw()
        self.assertEqual(len(w.tabs), 5)

    def test_a_pane_left_out_by_the_layout_is_not_drawn(self):
        d = cw.Desk()
        d.arrange(NAMES, W, H, lambda ids, free: rows(ids[:2], free))
        self.assertEqual([w.on for w in d.view], NAMES[:2])
        self.assertEqual(len(d.windows()), 5)                      # but listed

    def test_taking_back_a_dock_or_a_maximize_returns_a_pane_to_the_layout(self):
        p = Play(False)
        first = {w.on: list(w.rect) for w in p.desk.view}
        p.desk.command("x", "tasks"); p.draw()
        self.assertEqual((p.win("tasks").state, p.win("tasks").rect), ("max", [0, 0, W, H]))
        p.desk.command("x", "tasks"); p.draw()
        self.assertEqual({w.on: list(w.rect) for w in p.desk.view}, first)
        p.desk.step("left", "tasks"); p.desk.step("right", "tasks"); p.draw()     # on, and off again
        self.assertEqual({w.on: list(w.rect) for w in p.desk.view}, first)
        self.assertEqual(p.desk.wins, [])

    def test_a_shared_border_of_the_views_layout_moves_both_windows(self):
        p = Play(False, auto=columns)
        p.drag(47, 10, 50, 10)                                     # between the 2nd and the 3rd
        self.assertEqual(sorted(w.rect[0] for w in p.desk.view), [0, 24, 51, 72, 96])
        self.assertTrue(covered(p.desk.view))
        p.desk.command("z"); p.draw()
        self.assertEqual({w.on: tuple(w.rect) for w in p.desk.view}, columns(NAMES, (0, 0, W, H)))


class Places(unittest.TestCase):
    def test_tile_columns_and_rows_cover_every_cell_once(self):
        for k in "tvo":
            p = Play(); p.desk.command(k); p.draw()
            self.assertTrue(covered(p.desk.view), k)

    def test_cascade_floats_every_window(self):
        p = Play(False); p.desk.command("c"); p.draw()
        self.assertEqual([w.rect for w in p.desk.view], [[3 * i, 2 * i, 72, 21] for i in range(5)])

    def test_cascade_all_takes_groups_and_stacks_apart_in_one_undo_step(self):
        p = Play(); d = p.desk
        d.dock("agents", "main"); p.draw()
        d.dock("commands", "main"); p.draw()
        d.raise_("history"); d.raise_("tasks")
        d.wins = [w for w in d.wins if w.panes != ["history"]]
        d.win_of("tasks").panes.append("history"); p.draw()              # a stack of two tabs
        steps, was = len(d.undo), [(w.on, list(w.rect), list(w.docked)) for w in d.view]
        self.assertEqual(d.command("C", "agents"), "cascade all"); p.draw()
        self.assertEqual(sorted((w.on, w.state) for w in d.view), sorted((n, "float") for n in NAMES))
        self.assertEqual((d.groups, d.active, d.top().on), ({}, "agents", "agents"))
        self.assertEqual([w.rect for w in d.view], [[3 * i, 2 * i, 72, 21] for i in range(5)])
        self.assertEqual(len(d.undo), steps + 1)
        d.command("z"); p.draw()
        self.assertEqual([(w.on, list(w.rect), list(w.docked)) for w in d.view], was)
        self.assertTrue(p.whole())

    def test_minimize_all_is_a_toggle(self):
        for floating in (True, False):
            p = Play(floating)
            p.desk.command("M"); p.draw()
            self.assertEqual((p.desk.view, len(p.desk.minimized)), ([], 5))
            p.desk.command("M"); p.draw()
            self.assertEqual((len(p.desk.view), p.desk.minimized), (5, []))

    def test_stack_unstack_and_undo(self):
        p = Play()
        p.desk.command("s"); p.draw()
        self.assertEqual((len(p.desk.view), p.whole()), (1, True))
        p.desk.command("e"); p.draw()
        self.assertEqual((len(p.desk.view), p.whole()), (5, True))
        p.desk.command("z"); p.draw(); self.assertEqual(len(p.desk.view), 1)
        p.desk.command("z"); p.draw(); self.assertEqual(len(p.desk.view), 5)

    def test_a_stack_of_auto_panes_is_auto(self):
        p = Play(False)
        p.desk.command("s", "tasks"); p.draw()
        w = p.desk.view[0]
        self.assertEqual((len(p.desk.view), w.on, w.state, w.rect), (1, "tasks", "auto", [0, 0, W, H]))

    def test_edges_corners_top_and_coming_off(self):
        p = Play(); w = p.desk.top(); r0 = list(w.rect)
        self.assertEqual(p.grab(w, 0, 20), "docked")
        self.assertEqual((w.dock, w.rect), (cw.LEFT, [0, 0, 60, 36]))
        p.drag(40, 0, 60, 15)
        self.assertEqual((w.rect[2:], w.dock), (r0[2:], None))     # off at its old size
        p = Play(); w = p.desk.top(); p.grab(w, 119, 0)
        self.assertEqual(w.dock, cw.TR)
        p = Play(); w = p.desk.top(); r0 = list(w.rect); p.grab(w, 5, 0)
        self.assertEqual((w.state, w.rect), ("max", [0, 0, W, H]))
        p.desk.command("x"); p.draw()
        self.assertEqual(w.rect, r0)

    def test_maximize_goes_back_to_the_dock(self):
        p = Play(); w = p.desk.top()
        p.desk.step("left"); p.desk.command("x"); p.draw()
        self.assertEqual(w.state, "max")
        p.desk.command("x"); p.draw()
        self.assertEqual((w.dock, w.rect), (cw.LEFT, [0, 0, 60, 36]))

    def test_drop_on_a_title_stacks_and_a_tab_pulls_out(self):
        p = Play(); w, b = p.desk.top(), p.win("main")
        self.assertEqual(p.grab(w, b.rect[0] + 30, b.rect[1]), "stacked")
        self.assertEqual((len(p.desk.view), p.whole(), p.desk.top().tabs), (4, True, ["main", "history"]))
        t = p.desk.top()
        self.assertEqual(p.desk.hit(t.rect[0] + 3, t.rect[1])[1], "tab")
        p.drag(t.rect[0] + 3, t.rect[1], 70, 30)
        self.assertEqual((len(p.desk.view), p.whole(), p.desk.top().tabs), (5, True, ["main"]))

    def test_with_only_the_front_name_drawn_it_is_the_one_tab(self):
        """tabs_drawn off: the name takes the tab in front out, wherever its stack has it; the rest of the line all."""
        for name, gone in ((True, ["tasks"]), (False, None)):
            p = Play(); p.desk.tabs_drawn = False
            p.desk.activate("tasks"); p.desk.command("s"); p.draw()
            w = p.desk.top()
            self.assertEqual([s[2] for s in p.desk.tab_spans(w)], [w.on])
            front, tabs = w.on, list(w.tabs)
            p.desk.press(w.rect[0] + 20, w.rect[1], name=name)
            p.desk.pull(70, 30)
            self.assertEqual(p.desk.drag["win"].panes, [front] if gone else tabs)

    def test_the_name_of_a_window_behind_takes_that_window_out(self):
        p = Play(); p.desk.tabs_drawn = False
        p.desk.activate("tasks"); p.desk.command("s"); p.draw()
        w = p.desk.top()
        front, behind = w.on, next(q for q in w.tabs if q != w.on)
        p.desk.press(w.rect[0] + 20, w.rect[1], tab=behind)
        p.desk.pull(70, 30)
        self.assertEqual(p.desk.drag["win"].panes, [behind])
        p.desk.drop(); p.draw()
        self.assertTrue(p.whole())
        self.assertEqual((p.desk.win_of(behind).tabs, p.desk.win_of(front).on), ([behind], front))
        self.assertNotIn(behind, p.desk.win_of(front).tabs)

    def test_a_tab_at_the_very_top_stacks_beside_it_maximizes(self):
        p = Play(); p.desk.command("v"); p.draw()
        w, t = p.win("history"), p.win("main")
        p.desk.press(w.rect[0] + 10, 0)
        p.desk.pull(t.rect[0] + 4, 0)
        self.assertIs(p.desk.hover, t)
        p.desk.pull(t.rect[0] + 10, 0)
        self.assertEqual((p.desk.hover, p.desk.preview()), ("max", [0, 0, W, H]))

    def test_floats_stay_on_the_area_and_keep_their_size(self):
        p = Play(); w = p.desk.top(); r0 = list(w.rect)
        p.grab(w, 70, 22); r1 = list(w.rect)
        self.assertNotEqual(r0, r1)
        p.size = (50, 12); p.draw()
        x, y, ww, hh = w.rect
        self.assertTrue(x + ww <= 50 and y + hh <= 12)
        p.size = (W, H); p.draw()
        self.assertEqual(w.rect, r1)

    def test_coming_off_a_dock_after_the_area_shrank(self):
        p = Play(); w = p.desk.top()
        p.desk.snap(w, cw.RIGHT); w.free = [0, 0, 110, 30]
        p.size = (70, 18); p.draw()
        p.drag(50, 0, 40, 8, False)
        x, y, ww, hh = w.rect
        self.assertTrue(p.desk.drag["moved"] and x + ww <= 70 and y + hh <= 18)

    def test_a_press_alone_changes_nothing(self):
        for floating in (True, False):
            p = Play(floating); before = [(w.on, list(w.rect)) for w in p.desk.view]
            w = p.desk.top()
            for x, y in ((w.rect[0] + 20, w.rect[1]), (w.rect[0], w.rect[1] + 2)):
                self.assertEqual(p.desk.press(x, y), "grab")
                self.assertFalse(p.desk.pull(x, y))
                self.assertEqual(p.desk.dashed(), [])
                self.assertEqual(p.desk.drop(), "click")
            p.draw()
            self.assertEqual([(w.on, list(w.rect)) for w in p.desk.view], before)
            self.assertEqual((p.desk.undo, p.desk.dirty), ([], False))
            self.assertEqual(p.desk.press(w.rect[0] + 5, w.rect[1] + 2), "")       # content is the caller's

    def test_cancel_takes_a_drag_back(self):
        for floating in (True, False):
            p = Play(floating); before = [(w.on, list(w.rect)) for w in p.desk.view]
            w = p.desk.top()
            p.grab(w, 10, 20, False)
            self.assertTrue(p.desk.cancel())
            p.draw()
            self.assertEqual([(w.on, list(w.rect)) for w in p.desk.view], before)
            self.assertIsNone(p.desk.drag)
            self.assertFalse(p.desk.cancel())

    def test_dashed_while_moved_or_resized(self):
        p = Play(); w = p.desk.top()
        p.grab(w, w.rect[0] + 18, w.rect[1] + 1, False)
        self.assertEqual(p.desk.dashed(), [w])
        p.desk.drop()
        self.assertEqual(p.desk.dashed(), [])
        x, y, ww, hh = w.rect
        p.drag(x + ww - 1, y + hh - 1, x + ww + 5, y + hh, False)
        self.assertEqual(p.desk.dashed(), [w])
        p.desk.cancel()
        p = Play(); p.desk.command("v"); p.draw()
        p.drag(48, 10, 50, 10, False)                              # the one line the 2nd and 3rd share (seams)
        self.assertEqual(len(p.desk.dashed()), 2)                  # a shared border: both sides, no others


class Snapping(unittest.TestCase):
    def test_the_layouts_bar(self):
        p = Play(); w = p.desk.top(); r0 = list(w.rect)
        lays, box = p.desk.layouts(w), p.desk.bar(w)
        self.assertEqual(len(lays), 9)                             # (the top and bottom halves now)
        self.assertTrue(lays[0][1] and lays[1][1])                 # two suggestions
        p.grab(w, 60, 5, False)
        self.assertIsNone(p.desk.fly)
        p.desk.pull(60, 1)
        self.assertTrue(p.desk.fly)
        i = next(i for i, (z, f) in enumerate(lays) if z == cw.LAYOUTS[5])
        X = box[0] + 2 + 13 * i + 5
        p.desk.pull(X, 4)
        self.assertEqual(p.desk.hover, ("lay", i, 1))
        self.assertEqual(p.desk.preview(), [40, 0, 40, 36])
        self.assertEqual(p.desk.drop(), "docked"); p.draw()
        self.assertEqual((p.desk.top(), w.rect, w.free), (w, [40, 0, 40, 36], r0))
        a = p.desk.assist
        self.assertEqual((len(a["slots"]), len(a["wins"])), (2, 4))
        n = a["wins"][1]
        x0, _, y, _ = p.desk.offer_rows()[1]
        self.assertEqual(p.desk.press(x0 + 1, y), "done"); p.draw()
        self.assertEqual(n.base, [0, 0, 40, 36])
        self.assertTrue(p.desk.digit(1)); p.draw()
        self.assertEqual((p.desk.assist, p.desk.top().rect), (None, [80, 0, 40, 36]))
        tri = sorted((v for v in p.desk.view if v.dock), key=lambda v: v.rect[0])
        p.drag(40, 20, 50, 20)
        self.assertEqual(([v.base[0] for v in tri], [v.base[2] for v in tri]), ([0, 50, 80], [50, 30, 40]))
        p.drag(50, 20, 118, 20)
        self.assertTrue(all(v.base[2] >= cw.MIN_W for v in tri) and sum(v.base[2] for v in tri) == 120)
        p.desk.command("z"); p.draw()
        self.assertEqual(sorted(v.base[2] for v in p.desk.view if v.dock), [30, 40, 50])
        p.size = (160, 46); p.draw()
        self.assertEqual(sum(v.base[2] for v in p.desk.view if v.dock), 160)

    def test_a_suggestion_places_the_other_window_and_its_zone_swaps(self):
        for at, mine, theirs in ((4, cw.LEFT, cw.RIGHT), (10, cw.RIGHT, cw.LEFT)):
            p = Play(); w = p.desk.top(); other = p.desk.view[-2]; box = p.desk.bar(w)
            p.grab(w, 60, 1, False); p.desk.pull(box[0] + at, 4); p.desk.drop(); p.draw()
            self.assertEqual((w.dock, other.dock, p.desk.assist), (mine, theirs, None))

    def test_the_fill_offer_and_edge_snaps(self):
        p = Play(); w = p.desk.top(); p.grab(w, 0, 20)
        self.assertEqual((w.dock, p.desk.assist["slots"]), (cw.LEFT, [cw.RIGHT]))
        self.assertTrue(p.desk.cancel())
        self.assertEqual((p.desk.assist, w.dock), (None, cw.LEFT))
        p.drag(59, 30, 79, 30)
        self.assertEqual(w.rect[2], 80)
        v = p.win("main"); p.desk.raise_(v); p.grab(v, 119, 20)
        self.assertEqual((v.rect, p.desk.assist), ([80, 0, 40, 36], None))        # fills what is left
        p = Play(); w = p.desk.top(); p.grab(w, 119, 1)
        self.assertEqual((w.dock, len(p.desk.assist["slots"])), (cw.TR, 3))
        p.desk.cancel(); v = p.win("main"); p.desk.raise_(v); p.grab(v, 0, 20)
        self.assertEqual(p.desk.assist["slots"], [cw.BR])          # only the free quarter

    def test_a_press_elsewhere_dismisses_the_offer_and_goes_on(self):
        p = Play(); w = p.desk.top(); p.grab(w, 0, 20)
        v = p.desk.view[-2]
        self.assertEqual(p.desk.press(v.rect[0] + 40, v.rect[1] + 3), "")
        self.assertIsNone(p.desk.assist)

    def test_the_offer_lists_minimized_windows_and_drops_the_vanished(self):
        p = Play(); p.desk.command("m", "main"); p.draw()
        p.grab(p.desk.top(), 0, 20)
        self.assertIn("main", [w.on for w in p.desk.assist["wins"]])
        p.names.remove("tasks"); p.draw()
        self.assertNotIn("tasks", [w.on for w in p.desk.assist["wins"]])

    def test_the_layouts_by_digits_and_by_right_click(self):
        p = Play(); w = p.desk.top(); lays = p.desk.layouts(w)
        self.assertEqual(p.desk.command("a"), "pick a layout")
        self.assertEqual(lays[6][0], cw.LAYOUTS[4])               # (the quarters: one on since the halves top and
        p.desk.digit(7); p.desk.digit(3); p.draw()                # bottom came in second)
        self.assertEqual(w.dock, cw.BL)
        p.desk.cancel()
        a, _ = cw.buttons(w.rect[0], w.rect[2])["max"]
        self.assertTrue(p.desk.right(a, w.rect[1]))
        self.assertTrue(p.desk.fly)
        self.assertEqual(p.desk.press(0, 1), "done")
        self.assertIsNone(p.desk.fly)

    def test_a_small_area(self):
        p = Play(size=(80, 20))
        self.assertTrue(0 < len(p.desk.layouts(p.desk.top())) <= 6)
        p = Play(size=(40, 8))
        self.assertEqual(p.desk.command("a"), "too small for the layouts")
        self.assertIsNone(p.desk.fly)


class Keys(unittest.TestCase):
    def test_ctrl_arrows(self):
        p = Play(); w = p.desk.top(); seq = []
        for k in ("left", "up", "down", "down", "right"):
            p.desk.step(k)
            seq.append(next((n for n, d in cw.DOCKS.items() if d == w.dock), None))
        self.assertEqual(seq, ["L", "TL", "L", "BL", "BR"])
        p.desk.step("down")
        self.assertTrue(w.min)
        p = Play(); w = p.desk.top(); r0 = list(w.rect)
        p.desk.step("up"); self.assertEqual(w.state, "max")
        p.desk.step("down"); p.draw(); self.assertEqual(w.rect, r0)

    def test_keyboard_resize(self):
        p = Play(); w = p.desk.top(); x, y, ww, hh = w.rect
        p.desk.resize(2, 1); p.draw()
        self.assertEqual(w.rect, [x, y, ww + 2, hh + 1])
        p.desk.resize(-200, -200); p.draw()
        self.assertEqual(w.rect, [x, y, cw.MIN_W, cw.MIN_H])
        p = Play(False, auto=columns)                              # between windows: the shared border
        p.desk.resize(3, 0, "main"); p.draw()
        self.assertEqual([p.win(n).base[2] for n in NAMES[:2]], [27, 21])
        p.desk.resize(3, 0, "history"); p.draw()                   # against the edge: its left border
        self.assertEqual(p.win("history").base, [93, 0, 27, 36])
        self.assertFalse(p.desk.resize(0, 1, "main"))              # it fills that direction
        self.assertTrue(covered(p.desk.view))
        p.desk.command("z"); p.desk.command("z"); p.draw()
        self.assertEqual([p.win(n).rect[2] for n in NAMES], [24] * 5)

    def test_next_window_walks_the_panes_order_and_raises(self):
        p = Play(); got = [p.desk.next_window() for _ in range(6)]
        self.assertEqual(got, ["main", "agents", "commands", "tasks", "history", "main"])   # from the active, the top one
        self.assertEqual(p.desk.top().on, "main")
        self.assertEqual(p.desk.next_window("main", back=True), "history")

    def test_undo_is_bounded_and_says_when_there_is_none(self):
        p = Play()
        self.assertEqual(p.desk.command("z"), "nothing to undo")
        for _ in range(60):
            p.desk.step("left"); p.desk.step("right")
        self.assertLessEqual(len(p.desk.undo), cw.UNDO)
        self.assertIsNone(p.desk.command("?"))


class Buttons(unittest.TestCase):
    def test_their_cells(self):
        self.assertEqual(cw.buttons(10, 40), {"min": (39, 42), "max": (42, 45), "close": (45, 48)})
        self.assertEqual(list(cw.buttons(0, cw.MIN_W)), ["min", "max", "close"])
        for w, names in ((15, ["min", "max", "close"]), (14, ["max", "close"]), (11, ["close"]), (8, [])):
            got = cw.buttons(0, w)
            self.assertEqual(list(got), names)
            self.assertTrue(all(0 < a < b < w for a, b in got.values()))

    def test_they_act(self):
        for floating in (True, False):
            p = Play(floating)
            name = p.desk.top().on

            def press(button):
                w = p.win(name)
                got = p.desk.press(cw.buttons(w.rect[0], w.rect[2])[button][0] + 1, w.rect[1])
                p.draw()
                return got
            first = list(p.win(name).rect)
            self.assertEqual((press("max"), p.win(name).state), ("done", "max"))
            self.assertEqual((press("max"), p.win(name).rect), ("done", first))
            self.assertEqual(press("min"), "done")
            self.assertEqual([v.on for v in p.desk.minimized], [name])
            p.desk.activate(name); p.draw()
            self.assertEqual(press("close"), "close")
            self.assertEqual((p.desk.last_closed, list(p.desk.closed), p.win(name)), (name, [name], None))
            self.assertNotIn(name, [v.on for v in p.desk.view + p.desk.minimized])

    def test_tabs_keep_clear_of_the_buttons(self):
        p = Play(); p.desk.command("s"); p.draw()
        w = p.desk.view[0]
        for width in (24, 30, 50):
            w.free = [0, 0, width, 10]; p.draw()
            spans, first = p.desk.tab_spans(w), min(a for a, _ in cw.buttons(0, width).values())
            self.assertEqual([s[2] for s in spans], w.tabs)
            self.assertLess(spans[-1][1], first)


class Closing(unittest.TestCase):
    def test_reopen_reset_and_undo_bring_a_pane_back(self):
        p = Play(); p.grab(p.desk.top(), 0, 20); p.desk.cancel()
        for back in (lambda: p.desk.reopen("history"), lambda: p.desk.command("z")):
            p.desk.close("history"); p.draw()
            self.assertEqual([e["state"] for e in p.desk.windows() if e["on"] == "history"], ["closed"])
            back(); p.draw()
            self.assertEqual((p.win("history").dock, dict(p.desk.closed)), (cw.LEFT, {}))
        p.desk.close("history"); p.desk.command("r"); p.draw()
        self.assertEqual((p.whole(), dict(p.desk.closed)), (True, {}))

    def test_a_stacks_x_closes_the_shown_tab_only(self):
        p = Play(); p.desk.command("s"); p.draw()
        w = p.desk.view[0]; p.desk.activate("tasks"); p.draw()
        a, _ = cw.buttons(w.rect[0], w.rect[2])["close"]
        p.desk.press(a, w.rect[1]); p.draw()
        self.assertEqual((list(p.desk.closed), len(w.tabs), w.on != "tasks"), (["tasks"], 4, True))
        p.desk.reopen("tasks"); p.draw()
        self.assertEqual((len(w.tabs), w.on), (5, "tasks"))

    def test_the_last_window_can_be_closed(self):
        p = Play(False)
        for _ in NAMES:
            p.desk.command("w"); p.draw()
        self.assertEqual((p.desk.view, sorted(p.desk.closed), p.whole()), ([], sorted(NAMES), True))
        self.assertIsNone(p.desk.close())
        self.assertEqual(p.desk.command("t"), "no window")
        self.assertTrue(p.desk.activate("main")); p.draw()
        self.assertEqual([w.on for w in p.desk.view], ["main"])
        self.assertFalse(p.desk.activate("nobody"))

    def test_a_transient_pane_is_only_named(self):
        p = Play(False, desk=cw.Desk(transient=("settings",)))
        p.names.append("settings"); p.floats = {"settings": (20, 5, 60, 20)}; p.draw()
        w = p.desk.top()
        self.assertEqual((w.on, w.state, w.rect), ("settings", "float", [20, 5, 60, 20]))
        a, _ = cw.buttons(20, 60)["close"]
        self.assertEqual((p.desk.press(a, 5), p.desk.last_closed, dict(p.desk.closed)), ("close", "settings", {}))


class Frame(unittest.TestCase):
    def test_default_floats_come_and_go_and_stay_once_moved(self):
        p = Play(False)
        p.names += ["help", "info"]; p.floats = {"help": (10, 4, 60, 20), "info": (30, 8, 60, 20)}; p.draw()
        self.assertEqual([w.on for w in p.desk.view[-2:]], ["help", "info"])
        self.assertEqual(p.desk.to_json()["wins"], [])             # nobody moved them
        p.desk.raise_("help"); p.draw()
        self.assertEqual(p.desk.top().on, "help")
        p.floats["help"] = (12, 4, 62, 20); p.draw()
        self.assertEqual(p.win("help").rect, [12, 4, 62, 20])      # follows the caller until it is moved
        p.grab(p.win("help"), 60, 10); at = list(p.win("help").rect)
        p.names.remove("help"); p.draw(); p.names.append("help"); p.draw()
        self.assertEqual(p.win("help").rect, at)
        p.names.remove("info"); p.draw()
        self.assertFalse(any(w.default for w in p.desk.wins))
        p.desk.command("r"); p.draw()
        self.assertEqual(p.win("help").rect, [12, 4, 62, 20])

    def test_the_window_list_is_in_the_panes_order(self):
        p = Play(); p.desk.raise_("main"); p.desk.command("m", "agents"); p.desk.close("tasks"); p.draw()
        self.assertEqual([(e["on"], e["state"]) for e in p.desk.windows()],
                         [("main", "float"), ("agents", "min"), ("commands", "float"), ("tasks", "closed"), ("history", "float")])
        self.assertEqual(sum(e["active"] for e in p.desk.windows()), 1)
        p.desk.activate("agents"); p.draw()
        self.assertEqual([e["on"] for e in p.desk.windows() if e["active"]], ["agents"])
        self.assertEqual(p.desk.active_win().on, "agents")
        p.desk.command("m"); p.draw()                              # minimized: the top one is active
        self.assertEqual(p.desk.active_win(), p.desk.top())

    def test_an_activated_auto_pane_is_active_though_it_is_behind(self):
        p = Play(False); p.grab(p.desk.top(), 60, 18)               # (on the middle of a window: no dock band there)
        p.desk.activate("main"); p.draw()
        self.assertEqual((p.desk.active_win().on, p.desk.top().on), ("main", "history"))


class Saving(unittest.TestCase):
    def again(self, desk, names=NAMES):
        return Play(False, names, desk=cw.Desk.from_json(json.loads(json.dumps(desk.to_json()))))

    def test_a_layout_saves_and_loads(self):
        p = Play(); p.desk.command("v"); p.draw(); p.drag(47, 10, 52, 10)
        p.desk.command("m", "tasks"); p.draw(); p.desk.close("agents"); p.draw()
        q = self.again(p.desk)
        self.assertEqual([(w.panes, w.rect, w.state) for w in q.desk.view], [(w.panes, w.rect, w.state) for w in p.desk.view])
        self.assertEqual(([w.on for w in q.desk.minimized], list(q.desk.closed)), (["tasks"], ["agents"]))
        self.assertEqual(q.desk.to_json()["wins"], p.desk.to_json()["wins"])
        p = Play(); p.desk.command("s"); p.desk.activate("tasks"); p.draw(); p.desk.command("x"); p.draw()
        q = self.again(p.desk)
        self.assertEqual([(sorted(w.tabs), w.on, w.state) for w in q.desk.view], [(sorted(NAMES), "tasks", "max")])

    def test_anything_malformed_is_dropped(self):
        for bad in (None, 7, [], "x", {"wins": 3}, {"wins": [1, None, {}, {"panes": 4}, {"panes": []}, {"panes": [1, None, ""]}]},
                    {"wins": [], "closed": 5, "seen": {"a": 1}}, {"closed": [[], {}], "seen": [[], 1]}):
            d = cw.Desk.from_json(bad)
            self.assertEqual((d.wins, dict(d.closed)), ([], {}), bad)
        for dock in ("L", [0, 0], [0, 0, "x", 1], 7, [0, 0, 1, float("nan")], [0, 0, float("inf"), 1], [.5, 0, .5, 1],
                     [-1, 0, 1, 1], [0, 0, 10 ** 400, 1], [True, 0, 1, 1]):
            d = cw.Desk.from_json({"wins": [{"panes": ["main"], "dock": dock, "free": None, "on": [], "max": "yes", "min": 1}]})
            self.assertEqual(d.wins, [], dock)                     # nothing left of it: auto
        d = cw.Desk.from_json({"wins": [{"panes": ["main", "main", "a"], "dock": [0, 0, .5, 1]}, {"panes": ["a"], "max": True},
                                        {"panes": ["b"], "free": [1, 2, 30, 9], "on": "zz"}]})
        self.assertEqual([(w.panes, w.on) for w in d.wins], [(["main", "a"], "main"), (["b"], "b")])
        self.assertTrue(Play(False, ["main", "a", "b"], desk=d).whole())

    def test_process_places_are_capped_the_newest_kept(self):
        d = cw.Desk()
        p = Play(False, ["main", "deploys"], desk=d)
        p.desk.step("left", "main"); p.desk.step("right", "deploys"); p.draw()
        for i in range(120):
            name = f"p{i}"
            p.names.append(name); p.draw()
            if i % 3:
                d.command("x", name)
            else:
                d.close(name)
            p.names.remove(name); p.draw()
        data = d.to_json()
        kept = [n for w in data["wins"] for n in w["panes"]] + data["closed"]
        self.assertEqual(len(kept), cw.KEEP + 2)
        self.assertTrue({"main", "deploys", "p119", "p70"} <= set(kept))
        self.assertNotIn("p69", kept)
        big = {"wins": [{"panes": [f"q{i}"], "max": True} for i in range(500)], "closed": [f"c{i}" for i in range(500)]}
        e = cw.Desk.from_json(big).to_json()
        self.assertEqual(sum(len(w["panes"]) for w in e["wins"]) + len(e["closed"]), cw.KEEP)


PLACES = {"help": (10, 5, 60, 12), "info": (30, 10, 60, 14)}


def session(*dialogs, size=(W, H)):
    """The app's desk: the session's window ("session": never closed, the host of any group that holds it, auto: the
    view's layout makes it fill the area) and dialogs, which open floating at their default places."""
    desk = cw.Desk(dialogs=("help", "info"), keep=("session",), hosts=("session",))
    p = Play(False, ["session", *dialogs], size, desk=desk)
    p.floats = {n: PLACES[n] for n in dialogs}
    p.draw()
    return p


def with_help():
    """The five floating windows and help, a dialog, floating in front of them at its default place."""
    p = Play(desk=cw.Desk(dialogs=("help",)))
    p.names, p.floats = NAMES + ["help"], {**p.floats, "help": (10, 5, 60, 12)}
    p.draw()
    return p


class Dialogs(unittest.TestCase):
    """A dialog opens floating, centered, in front; once docked (at an edge or into a window), tiled or stacked it is a
    window like any other (superseding the earlier never
    docked). A window raised after a floating one covers it (window contract D2); only a floating one is not undone;
    closing one forgets its place; to_json never holds one."""

    def test_a_floating_one_is_covered_by_a_window_raised_after_it_once_placed_it_docks_stacks_and_is_offered(self):
        p = with_help()
        w = p.win("help")
        self.assertTrue(p.desk.floating_dialog(w))
        self.assertIs(p.desk.view[-1], w)                          # opened in front
        p.desk.raise_("main"); p.draw()
        self.assertIs(p.desk.view[-1], p.win("main"))              # a window raised after it covers it (D2)
        p.desk.raise_(w); p.draw()
        self.assertEqual(p.grab(w, 0, 20), "docked")               # dragged to an edge: docked there
        self.assertEqual((w.dock, w.rect[:2]), (cw.LEFT, [0, 0]))
        self.assertIn("main", [v.on for v in p.desk.assist["wins"]])
        self.assertFalse(p.desk.floating_dialog(w))
        p.desk.cancel(); p.desk.raise_("main"); p.draw()
        self.assertIs(p.desk.view[-1], p.win("main"))              # placed: no longer in front of everything
        self.assertTrue(p.desk.layouts(w))
        self.assertEqual(p.desk.command("a", "help"), "pick a layout")
        p.desk.cancel()
        self.assertTrue(p.desk.step("right", "help")); p.draw()    # Win+arrow: off its dock, then to the right edge
        self.assertTrue(p.desk.step("right", "help")); p.draw()
        self.assertEqual(w.dock, cw.RIGHT)
        t = p.win("tasks")                                         # a window dragged onto its title stacks onto it
        p.desk.raise_(t); p.draw()
        self.assertEqual(p.grab(t, w.rect[0] + 4, w.rect[1]), "stacked")    # (on its label: at the very top the rest
        self.assertEqual((p.win("tasks"), w.tabs), (w, ["help", "tasks"]))   # of a title maximizes)
        self.assertTrue(p.whole())

    def test_floating_dialogs_sort_as_any_window_the_one_raised_in_front(self):
        p = with_help()
        w = p.win("help")
        p.desk.raise_("tasks"); p.draw()                           # raised after the dialog: in front of it (D2)
        self.assertEqual([v.on for v in p.desk.view][-2:], ["help", "tasks"])
        p.desk.dirty = False
        p.desk.raise_("help"); p.draw()
        self.assertEqual([v.on for v in p.desk.view][-2:], ["tasks", "help"])
        self.assertFalse(p.desk.dirty)                             # a floating dialog raised: nothing to save
        p.names.append("new"); p.floats["new"] = (40, 9, 50, 12); p.draw()
        self.assertEqual([v.on for v in p.desk.view][-2:], ["help", "new"])   # a new default float opens in front
        p.desk.step("left", "help"); p.draw()
        p.desk.raise_("tasks"); p.draw()
        self.assertEqual(p.desk.view[-1].on, "tasks")
        self.assertLess(p.desk.wins.index(w), p.desk.wins.index(p.win("tasks")))
        p.names.append("newer"); p.floats["newer"] = (40, 9, 50, 12); p.draw()
        self.assertEqual(p.desk.view[-1].on, "newer")              # placed: a new float opens in front of it too
        p.desk.raise_("help"); p.draw()
        self.assertIs(p.desk.view[-1], w)
        self.assertTrue(p.desk.dirty)

    def test_dialogs_edge_dock_tile_cascade_and_take_the_fill_offer(self):
        p = session("help", "info")
        h, i = p.win("help"), p.win("info")
        self.assertTrue(p.desk.step("left", "help")); p.draw()     # Ctrl+arrow (Win+arrow)
        self.assertEqual(h.dock, cw.LEFT)
        self.assertEqual([v.on for v in p.desk.assist["wins"]], ["info", "session"])   # the fill offer lists dialogs too
        p.desk.choose(0); p.draw()
        self.assertEqual(i.dock, cw.RIGHT)
        p = session("help", "info")
        p.desk.command("t"); p.draw()                              # tiled: placed, every cell once
        self.assertEqual({v.on for v in p.desk.view}, {"session", "help", "info"})
        self.assertTrue(covered(p.desk.view) and all(v.dock for v in p.desk.view))
        self.assertFalse(any(p.desk.floating_dialog(v) for v in p.desk.view))
        for k in "vo":
            p.desk.command(k); p.draw()
            self.assertTrue(covered(p.desk.view), k)
        p = session("help", "info")
        p.desk.command("c", "session"); p.draw()                   # cascaded: still floating
        self.assertTrue(all(p.desk.floating_dialog(p.win(n)) for n in ("help", "info")))
        self.assertEqual([v.on for v in p.desk.view], ["help", "info", "session"])
        self.assertEqual([v.rect[:2] for v in p.desk.view], [[0, 0], [3, 2], [6, 4]])   # the target last, in front
        p = session("help", "info")
        self.assertEqual(p.desk.command("s", "help"), "stack"); p.draw()   # stacked: placed
        self.assertEqual((len(p.desk.view), p.whole()), (1, True))
        self.assertFalse(p.desk.floating_dialog(p.desk.view[0]))

    def test_a_floating_one_is_not_undone_a_placed_one_is_closing_forgets_it(self):
        p = with_help()
        p.grab(p.win("help"), 60, 19); p.draw()                    # moved about while floating: neither saved nor undone
        moved = list(p.win("help").rect)
        self.assertEqual((p.desk.dirty, p.desk.undo, p.desk.to_json()["wins"]), (False, [], []))
        self.assertNotEqual(moved, [10, 5, 60, 12])
        p.desk.step("left", "main"); p.draw()
        p.desk.command("z"); p.draw()
        self.assertEqual(p.win("help").rect, moved)                # an undo leaves a floating one where it is
        p.desk.step("left", "help"); p.draw()                      # placed: remembered
        self.assertEqual((len(p.desk.undo), p.desk.win_of("help").dock), (1, cw.LEFT))
        self.assertTrue(all("help" not in r["panes"] for r in p.desk.to_json()["wins"]))   # still never in to_json()
        p.desk.step("right", "help"); p.draw()                     # off its dock, floating again: remembered too
        self.assertEqual((len(p.desk.undo), p.desk.win_of("help").state), (2, "float"))
        p.desk.command("z"); p.draw()
        self.assertEqual(p.desk.win_of("help").dock, cw.LEFT)      # the undo puts it back at the edge
        p.desk.command("z"); p.draw()
        self.assertEqual((p.desk.win_of("help").state, p.win("help").rect), ("float", moved))   # where it floated
        p.desk.step("left", "help"); p.draw()
        p.names.remove("help"); p.desk.forget("help"); p.draw()
        p.names.append("help"); p.draw()
        self.assertEqual((p.win("help").rect, p.win("help").state), ([10, 5, 60, 12], "float"))   # closed: forgotten
        self.assertTrue(all("help" not in v.panes for snap in p.desk.undo for v in snap[0]))

    def test_a_saved_window_holding_one_is_dropped_and_the_rest_flows(self):
        row = {"panes": ["help", "main", "tasks"], "on": "help", "dock": [0, 0, .5, 1], "free": [8, 1, 50, 15], "max": False, "min": False}
        other = {"panes": ["agents"], "on": "agents", "dock": [.5, 0, 1, 1], "free": None, "max": False, "min": False}
        desk = cw.Desk.from_json({"wins": [row, other], "closed": ["help"], "seen": []}, dialogs=("help",))
        p = Play(False, desk=desk)
        self.assertEqual([w.panes for w in desk.wins], [["agents"]])
        self.assertEqual((p.win("main").state, p.win("tasks").state, desk.closed), ("auto", "auto", {}))

    def test_a_slip_of_one_column_moves_no_window(self):
        p = Play()
        w = p.win("main")
        was = list(w.rect)
        self.assertEqual(p.drag(w.rect[0] + 20, w.rect[1], w.rect[0] + 21, w.rect[1]), "click")
        self.assertEqual(w.rect, was)


def big(names=("a", "b", "c", "d"), size=(W, H)):
    """Floating windows with room for a group: a at the left, the others at the right and lower down."""
    p = Play(names=list(names), size=size)
    p.floats = {n: r for n, r in zip(names, ((2, 2, 60, 24), (70, 2, 40, 12), (70, 16, 40, 12), (64, 30, 50, 6)))}
    p.draw()
    return p


class Groups(unittest.TestCase):
    """Windows docked into one another (one window with one border and one title line): the
    host's window holds its members, laid out by a shared-mode grid."""

    def test_dock_makes_a_group_and_the_member_lives_in_the_hosts_window(self):
        p = big(); d = p.desk
        a = p.win("a"); r = list(a.rect)
        frost = d.preview_dock("b", "a", None, "right")
        self.assertTrue(d.dock("b", "a", None, "right")); p.draw()
        self.assertIs(p.win("b"), a)
        self.assertEqual((a.panes, a.tabs, a.members, a.docked, a.rect), (["a"], ["a"], ["b"], ["b"], r))
        self.assertEqual((list(d.groups), d.groups["a"].tree().names()), (["a"], ["a", "b"]))
        ra, rb = d.member_rects["a"], d.member_rects["b"]          # side by side in a's rect, one line between them
        self.assertEqual((ra[:2], rb[1], ra[3], rb[3]), ((2, 2), 2, 24, 24))
        self.assertEqual((ra[0] + ra[2] - 1, rb[0] + rb[2]), (rb[0], r[0] + r[2]))
        self.assertEqual(list(rb), frost)                          # the frost while dragged is where it goes
        self.assertEqual((d.member_at(ra[0] + 3, 10), d.member_at(rb[0] + 3, 10), d.member_at(rb[0], 10)), ("a", "b", "b"))
        self.assertEqual(d.view[-1], a)                            # in front, the keys on what docked
        self.assertEqual((d.active, d.active_win()), ("b", a))
        self.assertEqual([(e["panes"], e["members"]) for e in d.windows()], [(["a"], ["b"]), (["c"], []), (["d"], [])])
        self.assertEqual((len(d.undo), d.dirty), (1, True))
        self.assertEqual([w.on for w in d.view if w is not a], ["c", "d"])
        self.assertTrue(p.whole())

    def test_a_command_on_a_member_keeps_that_member_active(self):
        """x on a docked member maximizes its group; the keys stay on the member (the app gives them to desk.active)."""
        p = big(); d = p.desk
        d.dock("b", "a", None, "right"); p.draw()
        self.assertEqual(d.command("x", "b"), "maximize")
        self.assertEqual((p.win("a").max, d.active), (True, "b"))
        self.assertEqual(d.command("x"), "maximize")                # (no pane: the active one, the member still)
        self.assertEqual((p.win("a").max, d.active), (False, "b"))

    def test_a_member_is_not_a_tab(self):
        p = big(); d = p.desk
        d.dock("b", "a", None, "right"); p.draw()
        a = p.win("a")
        self.assertEqual([t for _, _, t in d.tab_spans(a)], ["a"])
        self.assertEqual(d.grip(a, d.member_rects["b"][0] + 3, a.rect[1]), "move")
        self.assertEqual(d.command("e", "b"), "nothing to unstack")
        self.assertEqual(d.command("s", "a"), "nothing to stack")  # a group is never stacked...
        self.assertEqual(d.command("s", "c"), "stack"); p.draw()   # ...nor stacked onto
        c = p.win("c")
        self.assertEqual((sorted(c.tabs), a.members, a.tabs), (["c", "d"], ["b"], ["a"]))
        self.assertFalse(d.dock("c", "a", None, "left"))          # a stack does not dock, nor take a window
        self.assertFalse(d.dock("a", "c", None, "left"))
        self.assertIsNone(d.dock_zone(c.rect[0], c.rect[1] + 3))
        self.assertIsNone(d.dock_zone(a.rect[0], a.rect[1] + 3, c))
        d.raise_(c); p.draw()                                      # dragged onto a group's title: no stack
        p.grab(c, a.rect[0] + 20, a.rect[1], drop=False)
        self.assertIsNot(d.hover, a)
        d.cancel(); p.draw()
        a, c = p.win("a"), p.win("c")                              # (taken back from the snapshot: new objects)
        p.grab(a, c.rect[0] + 20, c.rect[1], drop=False)            # a group dragged onto a title: no stack either
        self.assertIsNot(d.hover, c)
        self.assertEqual(d.drop(), "moved"); p.draw()
        self.assertEqual((a.members, sorted(c.tabs)), (["b"], ["c", "d"]))

    def test_a_window_with_only_its_own_parts_docked_stacks_with_them(self):
        """A group whose members are all parts of its own (`home`: info with its details) is one window for stacking:
        it stacks as a tab and takes tabs, its parts docked while its tab is in front and hidden while another is;
        unstacked, they go with it. Undone in one step."""
        p = Play(names=["a", "b", "c", "d"], desk=cw.Desk(home=lambda m: "a" if m == "b" else None))
        p.floats = {n: r for n, r in zip("abcd", ((2, 2, 60, 24), (70, 2, 40, 12), (70, 16, 40, 12), (64, 30, 50, 6)))}
        d = p.desk
        p.draw()
        d.dock("b", "a", None, "bottom"); p.draw()
        before = len(d.undo)
        for way in ("keys", "mouse"):
            with self.subTest(way=way):
                if way == "keys":
                    self.assertEqual(d.command("s", "c"), "stack"); p.draw()
                else:
                    a = p.win("a")
                    c = p.win("c")
                    p.grab(a, c.rect[0] + 20, c.rect[1])           # its title dropped onto another's: a tab there
                    p.draw()
                w = p.win("a")
                self.assertIn("c", w.tabs)
                self.assertEqual(w.members, ["b"])
                for on, docked in (("a", ["b"]), ("c", [])):         # its parts with its tab only
                    w.on = on; p.draw()
                    self.assertEqual((p.win("a").docked, "b" in d.member_rects), (docked, bool(docked)))
                w.on = "a"; p.draw()
                self.assertEqual(d.command("e", "a"), "unstack"); p.draw()
                self.assertEqual((p.win("a").members, p.win("a").docked, p.win("c").members), (["b"], ["b"], []))
                self.assertIn("b", d.member_rects)
        self.assertGreater(len(d.undo), before)
        d.command("s", "c"); p.draw()
        d.command("z"); p.draw()                                   # one undo: apart again, its parts docked in it
        self.assertIsNot(p.win("a"), p.win("c"))
        self.assertEqual(p.win("a").docked, ["b"])
        self.assertTrue(p.whole())

    def test_a_session_too_narrow_for_the_dialog_grows_to_host_it(self):
        """Dragged off its maximized size on a 46-column screen, the session's window has no room for the dialog it is
        dropped on: it grows to the room both need, inside the area."""
        p = session("help", size=(46, 19)); d = p.desk
        self.assertTrue(d.place_free("session", [19 / 46, 8 / 19, 27 / 46, 11 / 19])); p.draw()
        frost = d.preview_dock("session", "help", None, "right")
        self.assertIsNotNone(frost)
        self.assertTrue(d.dock("session", "help", None, "right")); p.draw()
        s = p.win("session")
        self.assertEqual((s.members, s.state), (["help"], "float"))
        self.assertGreater(s.rect[2], 27)
        self.assertTrue(s.rect[0] >= 0 and s.rect[0] + s.rect[2] <= 46)
        self.assertEqual(list(d.member_rects["session"]), frost)
        self.assertFalse(p.win("help") is None or "help" not in d.member_rects)

    def test_a_session_dragged_off_and_dropped_on_a_dialog_is_whole_again(self):
        p = session("help", size=(46, 19)); d = p.desk
        p.floats["help"] = (2, 6, 42, 6); p.draw()
        d.press(6, 0); d.pull(7, 2); d.pull(5, 9); d.pull(3, 9)
        self.assertEqual(d.drop(), "docked"); p.draw()
        s = p.win("session")
        self.assertEqual((s.members, s.state, s.rect), (["help"], "auto", [0, 0, 46, 19]))

    def test_a_session_dropped_on_a_dialog_hosts_the_group(self):
        p = session("help", "info"); d = p.desk
        frost = d.preview_dock("session", "help", None, "right")
        self.assertTrue(d.dock("session", "help", None, "right")); p.draw()
        s = p.win("session")
        self.assertEqual((list(d.groups), s.members, s.state, s.rect), (["session"], ["help"], "auto", [0, 0, W, H]))
        self.assertIs(p.win("help"), s)
        self.assertLess(d.member_rects["help"][0], d.member_rects["session"][0])    # it went in on the other side
        self.assertEqual(list(d.member_rects["session"]), frost)
        self.assertNotIn("close", cw.buttons(s.rect[0], s.rect[2], close=not d.kept(s.on)))   # the session's: no X
        self.assertIn("close", [d.grip(s, x, 0) for x in range(W)])   # the group's X: it closes its member with the keys
        self.assertTrue(d.closable(s))                                # (D6), never the session's window
        self.assertFalse(d.floating_dialog(s))
        self.assertFalse(d.undock("session", (0, 0, 40, 10)))     # the session never leaves the group it hosts
        self.assertTrue(d.dock("info", "help", "help", "bottom")); p.draw()     # into the group, beside a member
        self.assertEqual((list(d.groups), s.members), (["session"], ["help", "info"]))
        h, i = d.member_rects["help"], d.member_rects["info"]
        self.assertEqual((h[0], h[1] + h[3] - 1), (i[0], i[1]))

    def test_dock_a_group_into_another_as_one_block(self):
        p = big(); d = p.desk
        d.dock("b", "a", None, "right"); d.dock("d", "c", None, "bottom"); p.draw()
        c = p.win("c")
        self.assertTrue(d.dock("c", "a", None, "bottom")); p.draw()
        a = p.win("a")
        self.assertEqual((list(d.groups), a.members), (["a"], ["b", "c", "d"]))
        self.assertNotIn(c, d.wins)
        r = d.member_rects
        self.assertEqual((r["c"][0], r["c"][1] + r["c"][3] - 1), (r["d"][0], r["d"][1]))    # c over d, as they were
        self.assertTrue(r["c"][1] > r["a"][1] and r["c"][1] > r["b"][1])
        self.assertEqual(r["c"][2], a.rect[2])                     # the block spans the group's bottom
        self.assertEqual(d.groups["a"].tree().names(), ["a", "b", "c", "d"])
        self.assertTrue(p.whole())

    def test_undock_a_member_and_the_host(self):
        p = big(); d = p.desk
        d.dock("b", "a", None, "right"); d.dock("c", "a", "b", "bottom"); p.draw()
        a = p.win("a"); r = list(a.rect)
        self.assertTrue(d.undock("b", (80, 20, 30, 10))); p.draw()
        self.assertEqual((p.win("b").rect, p.win("b").state, a.members, d.active), ([80, 20, 30, 10], "float", ["c"], "b"))
        self.assertEqual(d.view[-1], p.win("b"))
        d.dock("b", "a", "c", "right"); p.draw()
        self.assertTrue(d.undock("a", (0, 20, 30, 10))); p.draw()   # the host: the rest stay a group under the next
        g = p.win("c")
        self.assertEqual((list(d.groups), g.panes, sorted(g.members), g.rect), (["c"], ["c"], ["b"], r))
        self.assertEqual((p.win("a").rect, p.win("a").members), ([0, 20, 30, 10], []))
        self.assertFalse(d.undock("a", (0, 0, 30, 10)))            # in no group now
        self.assertTrue(p.whole())

    def test_closing_a_host_hands_the_group_on(self):
        p = big(); d = p.desk
        d.dock("b", "a", None, "right"); d.dock("c", "a", None, "bottom"); p.draw()
        r = list(p.win("a").rect)
        self.assertEqual(d.close("a"), "a"); p.draw()
        g = p.win("b")
        self.assertEqual((list(d.groups), g.panes, g.members, g.rect, list(d.closed)), (["b"], ["b"], ["c"], r, ["a"]))
        self.assertTrue(d.activate("a")); p.draw()                 # back as a window of its own
        self.assertIsNot(p.win("a"), g)
        self.assertEqual(g.members, ["c"])
        self.assertTrue(p.whole())

    def test_a_group_of_one_dissolves(self):
        p = Play(False, ["a", "b", "c"]); d = p.desk                # auto windows
        self.assertTrue(d.dock("b", "a", None, "right")); p.draw()
        self.assertEqual([w.panes for w in d.wins], [["a"]])       # the host's window is stored: it holds b
        self.assertTrue(d.undock("b", (10, 10, 40, 10))); p.draw()
        self.assertEqual((d.groups, [w.panes for w in d.wins], p.win("a").state), ({}, [["b"]], "auto"))
        d.command("z"); p.draw()                                   # and by closing the member
        self.assertEqual(d.close("b"), "b"); p.draw()
        self.assertEqual((d.groups, d.wins, p.win("a").state, list(d.closed)), ({}, [], "auto", ["b"]))
        self.assertEqual(d.to_json()["wins"], [])

    def test_lift_maximizes_a_member_alone_and_put_back_docks_it_where_it_was(self):
        # zoom on a docked process window maximizes it alone; Esc puts it back docked
        p = big(); d = p.desk
        d.dock("b", "a", None, "right"); d.dock("c", "b", None, "bottom"); p.draw()
        d.groups["a"].own().kids[0].w = 3.0; p.draw()               # a size of its own, not the default split
        rects, undo = dict(d.member_rects), len(d.undo)
        self.assertIsNone(d.lift("a", (10, 5, 40, 12)))            # the host: not a member
        self.assertIsNone(d.lift("d", (10, 5, 40, 12)))            # alone
        place = d.lift("b", (10, 5, 40, 12)); p.draw()
        b = p.win("b")
        self.assertEqual((place["host"], d.host_of("b"), b.max, b.panes, d.view[-1]), ("a", None, True, ["b"], b))
        self.assertEqual((p.win("a").members, d.host_of("c")), (["c"], "a"))   # the rest stay a group
        self.assertEqual(len(d.undo), undo)                        # no undo step
        self.assertTrue(d.put_back("b", place)); p.draw()
        self.assertEqual((d.host_of("b"), d.member_rects, len(d.undo)), ("a", rects, undo))   # same side, same size
        self.assertIs(p.win("b"), p.win("a"))
        self.assertTrue(p.whole())

    def test_put_back_beside_its_neighbor_when_its_group_changed_and_not_when_its_host_went(self):
        p = big(); d = p.desk
        d.dock("b", "a", None, "right"); p.draw()
        place = d.lift("b", (10, 5, 40, 12)); p.draw()
        self.assertEqual(d.groups, {})                             # a group of one is none
        d.dock("c", "a", None, "bottom"); p.draw()                 # the group is not what it was
        undo = len(d.undo)
        self.assertTrue(d.put_back("b", place)); p.draw()
        self.assertEqual((d.host_of("b"), len(d.undo)), ("a", undo))
        ra, rb = d.member_rects["a"], d.member_rects["b"]
        self.assertGreater(rb[0], ra[0])                           # on the side it was: right
        place = d.lift("b", (10, 5, 40, 12)); p.draw()
        d.forget("a"); p.names.remove("a"); p.draw()
        self.assertFalse(d.put_back("b", place))                   # its host is gone: it stays as it is
        self.assertTrue(p.win("b").max)

    def test_undo_takes_back_a_dock_and_an_undock(self):
        p = big(); d = p.desk
        was = [(w.on, list(w.rect)) for w in d.view]
        d.dock("b", "a", None, "right"); p.draw()
        self.assertEqual(d.command("z"), "undone"); p.draw()
        self.assertEqual((d.groups, sorted((w.on, list(w.rect)) for w in d.view)), ({}, sorted(was)))
        d.dock("b", "a", None, "right"); p.draw()
        rects = dict(d.member_rects)
        d.undock("b", (80, 20, 30, 10)); p.draw()
        d.command("z"); p.draw()
        self.assertEqual((list(d.groups), p.win("a").members, d.member_rects), (["a"], ["b"], rects))
        self.assertEqual(sum(1 for w in d.view if "b" in w.tabs), 0)

    def test_undo_restores_placed_dialogs_and_drops_closed_members(self):
        p = session("help", "info"); d = p.desk
        d.step("left", "help"); p.draw()                           # placed: an undo step
        p.grab(p.win("info"), 40, 25); p.draw()                    # floating, moved about: none
        moved = list(p.win("info").rect)
        d.step("right", "help"); p.draw()                          # off its dock
        d.command("z"); p.draw()
        self.assertEqual((p.win("help").dock, p.win("info").rect), (cw.LEFT, moved))   # placed back; the floating one stays
        d.command("z"); p.draw()
        self.assertEqual((p.win("help").state, p.win("help").rect), ("float", list(PLACES["help"])))
        d.dock("help", "session", None, "right"); p.draw()
        d.dock("info", "session", "help", "bottom"); p.draw()
        d.close("info"); p.names.remove("info"); d.forget("info"); p.draw()     # a dialog closed: the caller forgets it
        self.assertEqual(p.win("session").members, ["help"])
        d.command("z"); p.draw()                                   # back to before info docked: help still in
        self.assertEqual((p.win("session").members, p.win("help"), "info" in p.desk.member_rects),
                         (["help"], p.win("session"), False))
        p.names.append("info"); p.draw()                           # reopened: floating, centered (its default place)
        self.assertEqual((p.win("info").state, p.win("info").rect), ("float", list(PLACES["info"])))
        d.close("help"); p.names.remove("help"); d.forget("help"); p.draw()
        self.assertEqual((d.groups, p.win("session").members), ({}, []))
        d.command("z"); p.draw()                                   # the step had help docked: closed since, it is dropped
        self.assertEqual((d.groups, p.win("session").members, p.win("session").state), ({}, [], "auto"))
        self.assertTrue(p.whole())

    def test_activate_a_member_raises_its_group(self):
        p = big(); d = p.desk
        d.dock("b", "a", None, "right"); p.draw()
        d.raise_("c"); p.draw()
        self.assertEqual(d.view[-1].on, "c")
        self.assertTrue(d.activate("b")); p.draw()
        a = p.win("a")
        self.assertEqual((d.view[-1], d.active, d.active_win()), (a, "b", a))
        self.assertEqual([e["members"] for e in d.windows() if e["active"]], [["b"]])
        d.command("m", "b"); p.draw()                              # a member's window is its group's
        self.assertEqual((a.min, d.active), (True, None))
        self.assertTrue(d.activate("b")); p.draw()
        self.assertEqual((a.min, d.active), (False, "b"))

    def test_close_and_forget_a_member(self):
        p = big(); d = p.desk
        d.dock("b", "a", None, "right"); d.dock("c", "a", "b", "bottom"); p.draw()
        self.assertEqual(d.command("w", "b"), "closed"); p.draw()
        self.assertEqual((list(d.closed), p.win("a").members), (["b"], ["c"]))
        self.assertTrue(d.reopen("b")); p.draw()
        self.assertEqual((p.win("b").members, p.win("a").members), ([], ["c"]))
        d.dock("d", "a", "c", "right"); p.draw()
        p.names.remove("c"); d.forget("c"); p.draw()
        self.assertEqual((list(d.groups), p.win("a").members), (["a"], ["d"]))
        for wins, closed, groups, *_ in d.undo:                      # gone from every undo step too
            self.assertFalse(any("c" in v.panes or "c" in v.members for v in wins))
            self.assertFalse(any("c" in g.panes for g in groups.values()))
            self.assertNotIn("c", closed)
        while d.undo:
            d.command("z"); p.draw()
            self.assertTrue(p.whole())

    def test_dock_zone_bands_and_title_lines_stack(self):
        p = big(); d = p.desk
        a = p.win("a"); x, y, w, h = a.rect                         # (2, 2, 60, 24)
        self.assertEqual(d.dock_zone(x, y + 10, "b"), ("a", None, "left"))      # the outer two columns: the whole window
        self.assertEqual(d.dock_zone(x + 1, y + 10, "b"), ("a", None, "left"))
        self.assertEqual(d.dock_zone(x + 3, y + 10, "b"), ("a", "a", "left"))   # a quarter of it: beside that member
        self.assertEqual(d.dock_zone(x + w - 1, y + 10, "b"), ("a", None, "right"))
        self.assertEqual(d.dock_zone(x + 20, y + h - 1, "b"), ("a", None, "bottom"))
        self.assertIsNone(d.dock_zone(x + 30, y + 12, "b"))        # the middle: no dock
        self.assertIsNone(d.dock_zone(x + 20, y, "b"))             # its title line: a stack, not a dock
        self.assertIsNone(d.dock_zone(x + 3, y + 10, "a"))         # the window dragged is not asked
        self.assertIsNone(d.dock_zone(0, 0, "b"))                  # no window there
        d.dock("b", "a", None, "right"); p.draw()
        rb = d.member_rects["b"]
        self.assertEqual(d.dock_zone(rb[0] + 2, rb[1] + 6, "c"), ("a", "b", "left"))
        self.assertEqual(d.dock_zone(rb[0] + 10, rb[1] + 1, "c"), ("a", "b", "top"))

    def test_a_title_dragged_onto_another_windows_edge_band_docks_with_a_preview(self):
        """a title dragged onto a window's edge band docks into it; the frost shows where,
        and one undo takes the whole drag back. Its middle moves it as before."""
        p = big(); d = p.desk
        a, b = p.win("a"), p.win("b")
        was = list(b.rect)
        p.grab(b, 60, 12, drop=False)                              # a's right edge band (a: 2, 2, 60, 24)
        self.assertEqual(d.hover, ("dock", "a", None, "right"))
        self.assertEqual(d.preview(), d.preview_dock("b", "a", None, "right"))
        self.assertEqual(d.drop(), "docked"); p.draw()
        self.assertEqual((a.members, d.member_rects["b"][0] + d.member_rects["b"][2]), (["b"], a.rect[0] + a.rect[2]))
        self.assertEqual(d.command("z"), "undone"); p.draw()
        self.assertEqual((p.win("b").rect, p.win("a").members), (was, []))   # as before the drag, in one step
        p.grab(p.win("b"), 30, 14)                                 # a's middle: a plain move
        self.assertEqual((p.win("a").members, p.win("b").state), ([], "float"))
        p = session("help"); d = p.desk                            # a dialog onto the session window's edge band
        p.grab(p.win("help"), 1, 12, drop=False)                   # (column 0 is the frame's edge: a snap)
        self.assertEqual(d.hover, ("dock", "session", None, "left"))
        self.assertEqual(d.drop(), "docked"); p.draw()
        s = p.win("session")
        self.assertEqual((s.members, s.state, d.member_rects["help"][0]), (["help"], "auto", 0))
        p = session("help"); d = p.desk                            # the session dragged onto the dialog: it hosts
        help_ = p.win("help")
        d.press(40, 0); d.pull(help_.rect[0] + 1, help_.rect[1] + 6)
        self.assertEqual(d.hover, ("dock", "help", None, "left"))
        self.assertEqual(d.drop(), "docked"); p.draw()
        s = p.win("session")
        self.assertEqual((s.members, s.state, s.rect), (["help"], "auto", [0, 0, W, H]))   # it stays where it was
        self.assertGreater(d.member_rects["help"][0], d.member_rects["session"][0])

    def test_a_window_filling_the_area_comes_off_loose_when_moved(self):
        """The session's window alone fills the area (auto); moved while another window is open, it comes off at a loose
        size under the pointer, as a maximized or docked one does: at its full size it could not move at all."""
        p = session("help"); d = p.desk
        d.press(40, 0); d.pull(60, 8); d.drop(); p.draw()
        s = p.win("session")
        self.assertEqual(s.state, "float")
        self.assertEqual(s.rect[2:], [max(cw.MIN_W, W * 3 // 5), max(cw.MIN_H, H * 3 // 5)])
        self.assertEqual(s.rect[1], 8)

    def test_a_dock_that_would_hide_a_member_is_not_offered(self):
        p = big(); d = p.desk
        d.arrange(p.names, W, H, p.auto, floats=p.floats, mins={"b": (200, 4)})   # b cannot fit beside anyone
        p.grab(p.win("b"), 60, 12, drop=False)
        self.assertNotEqual((d.hover or ("",))[0], "dock")
        self.assertIsNone(d.preview())
        d.drop(); p.draw()
        self.assertEqual(p.win("a").members, [])

    def test_a_window_opened_now_is_there_at_once_and_can_dock(self):
        """A part torn off its window (the app's `<home>/<part>`): it floats in front at once, before the next arrange,
        and docks; its dock can be previewed before it exists, changing nothing."""
        p = session(); d = p.desk
        frost = d.preview_dock("session/b2", "session", None, "right")
        self.assertIsNotNone(frost)
        self.assertEqual((d.groups, d.win_of("session/b2"), d.all), ({}, None, ["session"]))
        w = d.add("session/b2", (10, 5, 40, 10))
        self.assertEqual((d.view[-1], d.active, w.rect, w.state), (w, "session/b2", [10, 5, 40, 10], "float"))
        self.assertTrue(d.dock("session/b2", "session", None, "right"))
        p.names.append("session/b2"); p.draw()
        self.assertEqual(list(d.member_rects["session/b2"]), frost)
        self.assertEqual(p.win("session").members, ["session/b2"])

    def test_a_member_moves_within_its_group(self):
        p = big(); d = p.desk
        d.dock("b", "a", None, "right"); p.draw()
        a = p.win("a")
        frost = d.preview_member("b", None, "left")
        self.assertEqual(frost[0], a.rect[0])
        self.assertTrue(d.move_member("b", None, "left")); p.draw()
        self.assertEqual((list(d.member_rects["b"]), d.active), (frost, "b"))
        self.assertLess(d.member_rects["b"][0], d.member_rects["a"][0])
        self.assertFalse(d.move_member("b", "b", "left"))           # beside itself: refused
        self.assertFalse(d.move_member("c", None, "left"))          # not in a group
        d.command("z"); p.draw()
        self.assertGreater(d.member_rects["b"][0], d.member_rects["a"][0])

    def test_a_stack_offers_no_dock_zone(self):
        p = big(); d = p.desk
        d.dock("b", "a", None, "right"); p.draw()
        d.command("s", "c"); p.draw()                              # c and d stacked (a group never is)
        stack, a = p.win("c"), p.win("a")
        self.assertEqual(sorted(stack.tabs), ["c", "d"])
        x, y, w, h = stack.rect
        self.assertIsNone(d.dock_zone(x, y + 3, "b"))              # a stack is never docked into
        self.assertIsNone(d.dock_zone(a.rect[0], a.rect[1] + 3, stack))   # nor is a stack dragged offered a dock
        self.assertEqual(d.dock_zone(a.rect[0], a.rect[1] + 3), ("a", None, "left"))   # (a lone window would be)
        self.assertIsNone(d.preview_dock("c", "a", None, "left"))
        self.assertFalse(d.dock("c", "a", None, "left"))
        self.assertFalse(d.dock("b", "c", None, "left"))
        self.assertEqual((a.members, sorted(stack.tabs), len(d.undo)), (["b"], ["c", "d"], 2))

    def test_a_stack_with_a_tab_not_there_now_is_still_a_stack(self):
        p = big(("b", "d", "c")); d = p.desk
        p.names.remove("c"); p.draw()
        d.command("s", "b"); p.names.append("c"); p.draw()         # b and d stacked, c a window of its own
        stack = p.win("b")
        self.assertEqual(stack.panes, ["b", "d"])
        p.names.remove("d"); p.draw()                              # d not there now: one tab shown, still a stack
        self.assertEqual(stack.tabs, ["b"])
        for args in (("c", "b", None, "left"), ("b", "c", None, "left"), ("c", "b", "b", "left")):
            self.assertFalse(d.dock(*args), args)
        self.assertIsNone(d.dock_zone(stack.rect[0], stack.rect[1] + 3, "c"))
        self.assertEqual((d.groups, stack.panes), ({}, ["b", "d"]))

    def test_a_dock_or_an_undock_drops_the_fill_offer_and_an_offer_never_holds_a_window_gone(self):
        p = big(); d = p.desk
        d.step("left", "a"); p.draw()
        self.assertEqual({w.on for w in d.assist["wins"]}, {"b", "c", "d"})
        self.assertTrue(d.dock("c", "b", None, "bottom")); p.draw()
        self.assertIsNone(d.assist)                                # c's own window went: the offer would bring it back
        d.step("right", "a"); d.step("left", "a"); p.draw()       # off its dock and back: offered again
        self.assertTrue(d.assist)
        self.assertTrue(d.undock("c", (10, 10, 30, 10))); p.draw()
        self.assertIsNone(d.assist)
        d.step("right", "a"); d.step("left", "a"); p.draw()
        gone = cw.Win(["b"])                                       # a window the desk no longer keeps
        d.assist["wins"].append(gone); p.draw()
        self.assertNotIn(gone, d.assist["wins"] if d.assist else [])
        d.choose(0); p.draw()
        held = [n for w in d.wins for n in (*w.panes, *w.members)]
        self.assertEqual(len(held), len(set(held)))

    def test_a_dock_that_does_not_fit_is_refused_with_nothing_changed(self):
        p = Play(names=["a", "b"]); d = p.desk
        p.floats = {"a": (0, 0, 30, 8), "b": (40, 10, 30, 8)}; p.draw()
        before = (repr(d.wins), d.undo, d.dirty)
        self.assertIsNone(d.preview_dock("b", "a", None, "right"))  # two least widths side by side need 35 columns
        for args in (("b", "a", None, "right"), ("b", "a", None, "middle"), ("b", "b", None, "left"),
                     ("b", "nobody", None, "left"), ("nobody", "a", None, "left")):
            self.assertFalse(d.dock(*args), args)
        self.assertEqual((repr(d.wins), d.undo, d.dirty, d.groups), (*before, {}))
        self.assertTrue(d.dock("b", "a", None, "bottom")); p.draw()     # one above the other they fit
        p = session("help", size=(W, H))
        p.desk.arrange(p.names, W, H, p.auto, p.floats, mins={"session": (110, 20)})   # what the session's view needs
        self.assertFalse(p.desk.dock("help", "session", None, "right"))
        p.desk.arrange(p.names, W, H, p.auto, p.floats, mins={"session": (100, 20)})
        self.assertTrue(p.desk.dock("help", "session", None, "right")); p.draw()
        self.assertEqual((p.desk.member_rects["session"][2], p.desk.member_rects["help"][2]), (100, W - 100 + 1))

    def test_the_line_between_members_drags_live_evens_and_undoes(self):
        p = big(); d = p.desk
        d.dock("b", "a", None, "right"); p.draw()
        was = dict(d.member_rects)
        x = was["b"][0]                                            # the one line the two share
        self.assertTrue(d.group_press(x, 10))
        self.assertTrue(d.group_pull(x - 6, 10))
        self.assertEqual((d.member_rects["a"][2], d.member_rects["b"][0]), (was["a"][2] - 6, x - 6))
        self.assertTrue(d.cancel())                                # Esc: back where it was
        self.assertEqual(d.member_rects, was)
        d.group_press(x, 10); d.group_pull(x - 6, 10)
        self.assertTrue(d.group_drop())
        self.assertEqual(len(d.undo), 2)
        d.command("z"); p.draw()
        self.assertEqual(d.member_rects, was)
        d.group_press(x, 10); d.group_pull(x + 10, 10); d.group_drop(); p.draw()
        x = d.member_rects["b"][0]
        self.assertTrue(d.group_even(x, 10)); p.draw()             # a double-click: both sides the same
        self.assertLessEqual(abs(d.member_rects["a"][2] - d.member_rects["b"][2]), 1)
        self.assertFalse(d.group_press(x - 20, 10))                # not on the line
        self.assertFalse(d.group_drop())

    def test_ctrl_arrows_on_a_member_move_maximize_and_collapse_it_in_its_group(self):
        p = big(); d = p.desk
        d.dock("b", "a", None, "right"); p.draw()
        self.assertTrue(d.step("left", "b")); p.draw()
        self.assertLess(d.member_rects["b"][0], d.member_rects["a"][0])
        self.assertTrue(d.step("up", "b")); p.draw()               # maximized inside its group
        self.assertEqual(d.groups["a"].max, "b")
        self.assertTrue(d.step("down", "b")); p.draw()             # restored
        self.assertIsNone(d.groups["a"].max)
        self.assertTrue(d.step("down", "b")); p.draw()             # collapsed
        self.assertIn("b", d.groups["a"].collapsed)
        self.assertTrue(d.step("up", "b")); p.draw()               # expanded
        self.assertNotIn("b", d.groups["a"].collapsed)
        self.assertEqual((len(d.undo), p.win("a").dock), (6, None))   # the window itself never moved
        d.activate("b")
        self.assertTrue(d.step("right")); p.draw()                 # the active member, with no pane named
        self.assertGreater(d.member_rects["b"][0], d.member_rects["a"][0])

    def test_a_group_whose_host_goes_is_held_by_a_member_until_it_is_back(self):
        p = big(); d = p.desk
        d.dock("b", "a", None, "right"); d.dock("c", "a", None, "bottom"); p.draw()
        r = list(p.win("a").rect)
        p.names.remove("a"); p.draw()                              # (a process box paged away, say)
        g = p.win("b")
        self.assertEqual((g.rect, g.on, sorted(d.member_rects)), (r, "b", ["b", "c"]))
        p.names.insert(0, "a"); p.draw()
        self.assertEqual(sorted(d.member_rects), ["a", "b", "c"])
        self.assertTrue(p.whole())
        p.names.remove("c"); p.draw()                              # a member gone: closed in the grid until it is back
        self.assertEqual(sorted(d.member_rects), ["a", "b"])
        p.names.append("c"); p.draw()
        self.assertEqual(sorted(d.member_rects), ["a", "b", "c"])


def treed(size=(W, H)):
    """The app's desk with "tree" docked into the session's window at its left (a quarter), and a window "p" (a process
    window) floating, as the tree drill-in has them."""
    desk = cw.Desk(dialogs=("help",), keep=("session",), hosts=("session",))
    p = Play(False, ["session", "tree", "p"], size, desk=desk)
    p.floats = {"tree": (5, 5, 30, 12), "p": (20, 8, 60, 16)}
    p.draw()
    assert desk.dock("tree", "session", None, "left")
    desk.groups["session"].own().kids[0].w, desk.groups["session"].own().kids[1].w = 1.0, 3.0
    p.draw()
    return p


class TopBottomLayout(unittest.TestCase):
    """then "Keep maximize and add the
    full width top dock layout from the top-half layout." (the frame's top edge still maximizes past the bar's ends)."""

    def test_the_bar_has_the_top_and_bottom_halves_second_and_its_top_zone_docks_full_width_then_the_offer_fills_the_bottom(self):
        p = Play(); w = p.desk.top()
        lays = p.desk.layouts(w)
        self.assertEqual(cw.LAYOUTS[1], [cw.TOP, cw.BOTTOM])
        self.assertIn([cw.TOP, cw.BOTTOM], [z for z, _f in lays])
        i = next(i for i, (z, f) in enumerate(lays) if z == [cw.TOP, cw.BOTTOM] and not f)
        p.desk.command("a")
        p.desk.digit(i + 1); p.desk.digit(1); p.draw()
        self.assertEqual((w.dock, w.rect), (cw.TOP, [0, 0, W, 18]))
        self.assertEqual(p.desk.assist["slots"], [cw.BOTTOM])
        other = p.desk.assist["wins"][0]
        self.assertTrue(p.desk.digit(1)); p.draw()
        self.assertEqual((other.dock, other.rect), (cw.BOTTOM, [0, 18, W, 18]))

    def test_a_suggestion_puts_the_other_window_in_the_bottom_half(self):
        p = Play(); w = p.desk.top(); other = p.desk.view[-2]
        lays = p.desk.layouts(w)
        i = next(i for i, (z, f) in enumerate(lays) if z == [cw.TOP, cw.BOTTOM] and f)
        p.desk.command("a"); p.desk.digit(i + 1); p.desk.digit(1); p.draw()
        self.assertEqual((w.dock, other.dock, p.desk.assist), (cw.TOP, cw.BOTTOM, None))

    def test_dropped_on_its_top_zone_in_the_bar(self):
        p = Play(); w = p.desk.top()
        lays, box = p.desk.layouts(w), p.desk.bar(w)
        i = next(i for i, (z, f) in enumerate(lays) if z == [cw.TOP, cw.BOTTOM] and not f)
        a, b, _ww, _hh = next(r for j, z, r, _f in p.desk.bar_cells(w) if (j, z) == (i, 0))
        p.grab(w, 60, 5, False); p.desk.pull(60, 1); p.desk.pull(a + 1, b)
        self.assertEqual(p.desk.hover, ("lay", i, 0))
        p.desk.drop(); p.draw()
        self.assertEqual((w.dock, w.rect), (cw.TOP, [0, 0, W, 18]))

    def test_the_frames_top_edge_still_maximizes_past_the_bars_ends(self):
        p = Play(size=(160, H)); w = p.desk.top(); box = p.desk.bar(w)
        p.grab(w, box[0] - 3, 0)
        self.assertEqual((w.state, w.rect), ("max", [0, 0, 160, H]))


class StandIn(unittest.TestCase):
    """Members standing in for another (the process windows beside the tree, in the boxes' place): they tile the host's
    room, the host hidden while one is there, and what has no room for a tile is a tab of one."""

    def crew(self, n, size=(W, H), least=(24, 4)):
        p = treed(size); d = p.desk
        p.names = [x for x in p.names if x != "p"]
        ids = [f"p{i}" for i in range(n)]
        for i in ids:
            p.names.append(i); p.floats[i] = (20, 8, 60, 16); d.mins[i] = least
        p.draw()
        for i in ids:
            self.assertTrue(d.stand_in(i, "session"), i); p.draw()
        return p, d, ids

    def test_one_takes_the_hosts_place_exactly_and_the_tree_keeps_its_own(self):
        p = treed(); d = p.desk
        rects, undo = dict(d.member_rects), len(d.undo)
        self.assertTrue(d.stand_in("p", "session")); p.draw()
        self.assertEqual((d.stands, d.stand_in_for("session"), d.host_of("p")), ({"session": ["p"]}, "p", "session"))
        self.assertNotIn("session", d.member_rects, "the host is hidden")
        self.assertEqual((d.member_rects["p"], d.member_rects["tree"]), (rects["session"], rects["tree"]))
        self.assertEqual(len(d.undo), undo, "standing in is no undo step")
        self.assertTrue(p.whole())
        self.assertTrue(d.stand_out("p")); p.draw()
        self.assertEqual((d.stands, d.member_rects, d.host_of("p")), ({}, rects, None))
        self.assertEqual((p.win("p").state, p.win("p").rect), ("float", list(rects["session"])))
        self.assertFalse(d.stand_out("p"))

    def test_with_no_group_the_two_make_one_and_it_fills_the_hosts_window(self):
        desk = cw.Desk(keep=("session",), hosts=("session",))
        p = Play(False, ["session", "p"], desk=desk)
        p.floats = {"p": (20, 8, 60, 16)}
        p.draw()
        whole = tuple(p.win("session").rect)
        self.assertTrue(desk.stand_in("p", "session")); p.draw()
        self.assertEqual((desk.member_rects, p.win("p")), ({"p": whole}, p.win("session")))
        desk.stand_out("p"); p.draw()
        self.assertEqual((desk.groups, p.win("p").state), ({}, "float"))

    def test_several_share_the_hosts_room_evenly_and_the_tree_keeps_its_own(self):
        rects = dict(treed().desk.member_rects)
        x, y, w, h = rects["session"]
        for n in range(2, 8):
            p, d, ids = self.crew(n)
            with self.subTest(n=n):
                self.assertEqual(d.member_rects["tree"], rects["tree"])
                self.assertEqual(d.stand_room("session"), (x, y, w, h))
                self.assertEqual(d.standing("session"), ids, "in the order they came")
                self.assertTrue(p.whole())
                sizes = [d.member_rects[i] for i in ids if i in d.member_rects]
                self.assertTrue(all(r[2] >= 24 and r[3] >= 4 for r in sizes), sizes)
                if n <= 3 and w >= 24 * n:
                    self.assertEqual(len({r[1] for r in sizes}), 1, "side by side")
                    self.assertLessEqual(max(r[2] for r in sizes) - min(r[2] for r in sizes), 1)

    def test_one_that_leaves_gives_its_room_to_the_others(self):
        p, d, ids = self.crew(3)
        room = d.stand_room("session")
        p.names.remove("p1"); d.forget("p1"); p.draw()
        self.assertEqual((d.standing("session"), d.stand_room("session")), (["p0", "p2"], room))
        a, b = d.member_rects["p0"], d.member_rects["p2"]
        self.assertLessEqual(abs(a[2] - b[2]), 1)
        rects = dict(treed().desk.member_rects)
        for i in ("p0", "p2"):
            p.names.remove(i); d.forget(i); p.draw()
        self.assertEqual((d.stands, d.member_rects), ({}, rects))

    def test_with_no_room_for_a_tile_the_rest_are_tabs(self):
        p, d, ids = self.crew(6, least=(45, 16))
        g = d.groups["session"]
        shown = d.standing("session", tabs=False)
        self.assertLess(len(shown), 6)
        self.assertEqual(sorted(d.standing("session")), ids)
        self.assertEqual(shown[-1], "p5", "the newest is the tab shown")
        self.assertEqual(sorted((*shown, *d.tabbed("p5"))), ids)
        for i in shown:
            self.assertGreaterEqual(d.member_rects[i][2:], (40, 12))
        back = d.tabbed("p5")[0]
        rect = d.member_rects["p5"]
        d.raise_(back); p.draw()
        self.assertEqual((d.member_rects[back], "p5" in d.member_rects), (rect, False))
        self.assertIn("p5", d.tabbed(back))
        p.names.remove(back); d.forget(back); p.draw()              # the tab shown closed: another takes its tile
        self.assertEqual(len(d.standing("session")), 5)
        self.assertEqual(d.stand_room("session"), treed().desk.member_rects["session"])
        self.assertTrue(set(g.tabs) <= set(ids))

    def test_tiles_shrink_to_24_by_4_before_more_become_tabs(self):
        """At 160x45 and 78x24 (their workspaces): no tile under the least, and tabs only once no tile more fits."""
        for size, n in (((160, 40), 70), ((78, 19), 16)):
            with self.subTest(size=size):
                p, d, ids = self.crew(n, size)
                shown = d.standing("session", tabs=False)
                self.assertEqual(sorted(d.standing("session")), sorted(ids), "none lost")
                self.assertTrue(d.groups["session"].tabs, "more than fit: tabs")
                sizes = [d.member_rects[i][2:] for i in shown]
                self.assertTrue(all(w >= 24 and h >= 4 for w, h in sizes), sizes)
                x, y, w, h = d.stand_room("session")
                k = len(shown)
                p2, d2, _ = self.crew(k, size)
                self.assertFalse(d2.groups["session"].tabs, f"{k} fit without a tab")
                self.assertGreaterEqual(k, ((w - 1) // 23) * ((h - 1) // 4), f"{k} tiles in {w}x{h}: more would fit")

    def test_a_smaller_screen_makes_tabs_and_a_larger_one_tiles_again(self):
        p, d, ids = self.crew(4)
        rects = dict(d.member_rects)
        p.size = (70, 6); p.draw()
        self.assertEqual(sorted(d.standing("session")), ids)
        self.assertTrue(d.groups["session"].tabs)
        p.size = (W, H); p.draw()
        self.assertEqual((d.groups["session"].tabs, d.member_rects), ({}, rects))

    def test_arranged_by_hand_the_others_stay_and_a_new_one_takes_half_the_largest(self):
        p, d, ids = self.crew(2)
        g = d.groups["session"]
        node = d._stand_node(g, "session")[0]
        next(n for n in cw.panes.walk(node) if n.name == "p0").w *= 3
        p.draw()
        a, b = d.member_rects["p0"], d.member_rects["p1"]
        self.assertGreater(a[2], b[2] + 10)
        p.names.append("q"); p.floats["q"] = (20, 8, 60, 16); d.mins["q"] = (24, 4); p.draw()
        self.assertTrue(d.stand_in("q", "session")); p.draw()
        self.assertEqual(d.member_rects["p1"], b, "nothing else moved")
        self.assertLess(d.member_rects["p0"][2] * d.member_rects["p0"][3], a[2] * a[3])
        self.assertEqual(d.stand_room("session"), treed().desk.member_rects["session"])

    def test_no_room_for_even_one_is_refused_and_changes_nothing(self):
        p = treed(); d = p.desk
        d.mins["p"] = (W, H)
        p.draw()
        rects, wins = dict(d.member_rects), len(d.wins)
        self.assertFalse(d.stand_in("p", "session")); p.draw()
        self.assertFalse(d.stand_in("session", "session"))
        self.assertEqual((d.stands, d.member_rects, len(d.wins)), ({}, rects, wins))

    def test_not_there_now_it_hides_nothing(self):
        p, d, ids = self.crew(2)
        with_two, rects = dict(d.member_rects), dict(treed().desk.member_rects)
        p.names = [n for n in p.names if n not in ids]; p.draw()    # (process windows parked with their session)
        self.assertEqual((d.member_rects, d.stands), (rects, {"session": ids}))
        p.names += ids; p.draw()
        self.assertEqual(d.member_rects, with_two)

    def test_lifted_and_put_back_it_stands_in_again(self):
        p, d, ids = self.crew(2)
        rects = dict(d.member_rects)
        place = d.lift("p0", (10, 5, 60, 16)); p.draw()
        self.assertEqual((place["stands"], d.stands, p.win("p0").max), ("session", {"session": ["p1"]}, True))
        self.assertNotIn("session", d.member_rects, "the other one is still there")
        self.assertTrue(d.put_back("p0", place)); p.draw()
        self.assertEqual((sorted(d.standing("session")), d.member_rects), (ids, rects))

    def test_its_room_beside_a_short_host_and_it_gives_way_last(self):
        """The host is hidden at once, so its own least size refuses nothing (a short screen); narrow, the stand-in stays
        and the member beside it gives way first, as the host it stands in for would."""
        p = treed((78, 19)); d = p.desk
        d.mins.update(session=(55, 18), tree=(24, 4), p=(24, 4))
        p.draw()
        self.assertTrue(d.stand_in("p", "session")); p.draw()
        self.assertEqual(d.member_rects["p"][3], 19)
        p.size = (40, 19); p.draw()
        self.assertEqual(list(d.member_rects), ["p"])

    def test_a_stand_in_that_leaves_its_group_stands_in_no_more(self):
        p, d, ids = self.crew(2)
        self.assertTrue(d.undock("p0", (10, 5, 60, 16))); p.draw()
        self.assertEqual((d.stands, "session" in d.member_rects), ({"session": ["p1"]}, False))
        self.assertTrue(d.stand_in("p0", "session"), "and may stand in again")

    def test_undo_of_a_step_before_one_came_keeps_it_there(self):
        p, d, ids = self.crew(1)
        self.assertTrue(d.undock("tree", (5, 5, 40, 14))); p.draw()
        p.names.append("q"); p.floats["q"] = (20, 8, 60, 16); d.mins["q"] = (24, 4); p.draw()
        self.assertTrue(d.stand_in("q", "session")); p.draw()
        d.command("z"); p.draw()
        self.assertEqual((d.host_of("tree"), d.standing("session")), ("session", ["p0", "q"]))
        self.assertNotIn("session", d.member_rects)

    def test_a_group_saved_while_they_stand_in_is_as_without_them(self):
        p = treed(); d = p.desk
        p.names.append("help"); p.floats["help"] = (30, 10, 50, 14); p.draw()
        self.assertTrue(d.dock("help", "session", None, "right")); p.draw()
        before = d.group_json("session", ("help",), ("tree",))
        for i in ("p", "q", "r"):
            if i != "p":
                p.names.append(i); p.floats[i] = (20, 8, 60, 16); p.draw()
            self.assertTrue(d.stand_in(i, "session")); p.draw()
        self.assertEqual(d.group_json("session", ("help",), ("tree",)), before)

    def test_w_r_ends_every_stand_in(self):
        p, d, ids = self.crew(3)
        d.command("r"); p.draw()
        self.assertEqual((d.stands, d.groups), ({}, {}))


class SavedGroup(unittest.TestCase):
    """The docked dialogs as the caller saves them (plan 4.13): the
    group's grid with only the members asked for, the edge docks, and both put back at the next start, never as an
    undo step."""

    def docked(self):
        p = session("help", "info")
        d = p.desk
        self.assertTrue(d.dock("help", "session", None, "right")); p.draw()
        self.assertTrue(d.dock("info", "help", "help", "bottom")); p.draw()
        return p, d

    def test_group_json_keeps_only_the_members_asked_and_changes_nothing(self):
        p, d = self.docked()
        live = d.groups["session"].to_json()
        data, names = d.group_json("session", ("help",))
        self.assertEqual((names, data["panes"]), (["help"], ["help", "session"]))
        self.assertEqual(d.groups["session"].to_json(), live)              # the live group is not changed
        self.assertEqual(d.group_json("session", ("help", "info"))[1], ["help", "info"])
        self.assertIsNone(d.group_json("session", ("viewer",)))            # none of them in it
        self.assertIsNone(d.group_json("help", ("help",)))                 # no such group
        self.assertEqual(json.loads(json.dumps(data)), data)               # plain data

    def test_load_group_puts_it_back_as_it_was_and_is_no_undo_step(self):
        p, d = self.docked()
        d.groups["session"].grow("help", "row", -6); p.draw()             # a line moved by hand
        data, names = d.group_json("session", ("help", "info"))
        rects = dict(d.member_rects)
        q = session("help", "info")
        e = q.desk
        self.assertTrue(e.load_group("session", json.loads(json.dumps(data)), names)); q.draw()
        self.assertEqual(e.member_rects, rects)
        self.assertEqual((e.win_of("help"), e.win_of("info")), (e.win_of("session"),) * 2)
        self.assertEqual(e.win_of("session").members, ["help", "info"])
        self.assertEqual((e.undo, e.dirty), ([], False))                  # nothing the user did
        self.assertEqual(e.group_json("session", ("help", "info")), (data, names))
        self.assertTrue(q.whole())
        self.assertFalse(e.load_group("session", data, names))           # in a group already
        r = session("help")
        self.assertFalse(r.desk.load_group("session", data, ["info", "session"]))   # not there, or the host itself
        self.assertEqual((r.desk.groups, r.desk.wins[0].panes), ({}, ["help"]))
        s = session("help", "info")
        s.desk.command("s", "help"); s.draw()                              # a stack never goes in, nor takes one
        self.assertFalse(s.desk.load_group("session", data, names))

    def test_a_saved_grid_that_cannot_be_read_still_docks_them(self):
        for bad in (None, 7, "x", {"trees": 5}, {"trees": {"g": {"row": [{"pane": 3}]}}, "max": "zz", "closed": 1}):
            with self.subTest(bad=bad):
                q = session("help")
                self.assertTrue(q.desk.load_group("session", bad, ["help", "help"])); q.draw()
                self.assertEqual(sorted(q.desk.member_rects), ["help", "session"])
                self.assertTrue(q.whole())

    def test_edge_docked_and_place_edge(self):
        p = session("help", "info")
        d = p.desk
        self.assertEqual(d.edge_docked(("help", "info")), {})              # floating: not docked
        d.step("left", "help"); p.draw()
        self.assertEqual(d.edge_docked(("help", "info")), {"help": list(cw.LEFT)})
        self.assertEqual(d.edge_docked(("info",)), {})
        d.command("x", "help"); p.draw()                                   # maximized from there: still its dock
        self.assertEqual(d.edge_docked(("help",)), {"help": list(cw.LEFT)})
        q = session("help", "info")
        e = q.desk
        self.assertTrue(e.place_edge("help", [0, 0, .5, 1])); q.draw()
        self.assertEqual((e.win_of("help").dock, e.undo, e.dirty), (cw.LEFT, [], False))
        for bad in ("L", [0, 0], [.5, 0, .5, 1], None):
            self.assertFalse(e.place_edge("info", bad), bad)
        self.assertFalse(e.place_edge("viewer", cw.LEFT))                  # not there
        self.assertTrue(e.dock("info", "session", None, "right")); q.draw()
        self.assertFalse(e.place_edge("info", cw.RIGHT))                   # docked into a window
        self.assertEqual(e.edge_docked(("help", "info")), {"help": list(cw.LEFT)})


class Seams(unittest.TestCase):
    """Windows placed edge to edge share the line between them; floats never do."""

    def test_seams_share_the_line_between_edge_docked_windows_not_floats(self):
        self.assertEqual(cw.seams({"a": (0, 0, 60, 36), "b": (60, 0, 60, 36)}), {"a": (0, 0, 61, 36), "b": (60, 0, 60, 36)})
        self.assertEqual(cw.seams({"a": (0, 0, 60, 18), "b": (0, 18, 60, 18)}), {"a": (0, 0, 60, 19), "b": (0, 18, 60, 18)})
        self.assertEqual(cw.seams({"a": (0, 0, 60, 18), "b": (61, 0, 60, 18), "c": (0, 30, 60, 6)}),
                         {"a": (0, 0, 60, 18), "b": (61, 0, 60, 18), "c": (0, 30, 60, 6)})   # apart: as they are
        self.assertEqual(cw.seams({"a": (0, 0, 60, 18), "b": (60, 18, 60, 18)}), {"a": (0, 0, 60, 18), "b": (60, 18, 60, 18)})
        self.assertEqual(cw.seams({"a": (0, 0, 60, 36), "b": (60, 0, 60, 36)}, loose={"a", "b"}),
                         {"a": (0, 0, 60, 36), "b": (60, 0, 60, 36)})       # both the view's own: its business
        p = Play(); d = p.desk
        d.step("left", "main"); d.step("right", "agents"); p.draw()
        m, a = p.win("main"), p.win("agents")
        self.assertEqual((m.base, m.rect, a.rect), ([0, 0, 60, 36], [0, 0, 61, 36], [60, 0, 60, 36]))
        self.assertEqual(d.hit(60, 10), (a, "L"))                  # the shared column: the front one's border
        f = p.win("tasks")
        self.assertEqual(f.rect, f.base)                           # a float over them keeps its own
        d.command("x", "agents"); p.draw()
        self.assertEqual((a.rect, m.rect), ([0, 0, W, H], [0, 0, 60, 36]))  # maximized: alone, nothing shared
        d.command("x", "agents"); p.draw()
        p.drag(60, 10, 70, 10)                                     # the shared line moves both
        self.assertEqual((m.base, a.base[0], a.base[2]), ([0, 0, 70, 36], 70, 50))
        self.assertEqual(m.rect, [0, 0, 71, 36])
        q = Play(False); q.desk.step("left", "main"); q.draw()     # flowing beside a dock: shared with it
        self.assertEqual(q.win("main").rect, [0, 0, 61, 36])
        self.assertEqual([q.win(n).rect[2] for n in NAMES[1:]], [60] * 4)   # (the auto ones keep their own lines)

    def test_an_arrange_of_the_same_panes_makes_no_window_and_one_window_shares_no_line(self):
        """Arranged every frame (the 1.3 bench gate): an auto pane's window is made once and kept, and a window alone
        shares no line, so it asks seams() nothing; the screen is the same."""
        p = session()
        s = p.win("session")
        self.assertEqual(s.rect, [0, 0, W, H])
        with mock.patch.object(cw, "Win", wraps=cw.Win) as made, mock.patch.object(cw, "seams", wraps=cw.seams) as sm:
            p.draw()
            p.draw()
        self.assertEqual((made.call_count, sm.call_count), (0, 0))
        self.assertIs(p.win("session"), s)
        self.assertEqual(s.rect, [0, 0, W, H])
        q = Play(); q.desk.step("left", "main"); q.desk.step("right", "agents")
        with mock.patch.object(cw, "seams", wraps=cw.seams) as sm:
            q.draw()
        self.assertEqual(sm.call_count, 1)                         # two placed side by side: their line is shared
        self.assertEqual(q.win("main").rect, [0, 0, 61, 36])


class Changes(unittest.TestCase):
    """The Desk changes the windows need (plan-final 1-7, 9, 10): parts torn off as windows, dialogs as windows, the
    session's window that never closes and fills when alone."""

    def test_transient_is_a_set_or_a_predicate(self):
        d = cw.Desk(transient=lambda p: "/" in p)
        p = Play(False, ["session", "session/b2"], desk=d)
        self.assertTrue(d.is_transient("session/b2") and not d.is_transient("session"))
        self.assertEqual((d.close("session/b2"), dict(d.closed), d.undo), ("session/b2", {}, []))
        self.assertTrue(cw.Desk(dialogs=("help",)).is_transient("help"))
        self.assertTrue(p.whole())

    def test_forget_drops_a_transient_panes_window_and_its_undo_steps(self):
        d = cw.Desk(transient=lambda p: "/" in p)
        p = Play(True, ["session", "s/x"], desk=d)
        p.grab(p.win("s/x"), 60, 20); d.step("left", "s/x"); p.draw()
        self.assertTrue(d.undo and any(v.panes == ["s/x"] for v in d.wins))
        stale = p.win("s/x")
        p.names.remove("s/x"); d.forget("s/x"); p.draw()
        self.assertEqual((stale.panes, d.dialog(stale)), (["s/x"], False))   # a window that goes keeps its panes
        self.assertFalse(any("s/x" in v.panes for v in d.wins))
        self.assertFalse(any("s/x" in v.panes for snap in d.undo for v in snap[0]))
        self.assertNotIn("s/x", d.seen)
        p.names.append("s/x"); p.draw()
        self.assertEqual(p.win("s/x").rect, list(p.floats["s/x"]))  # back at the caller's place: nothing was kept
        while d.undo:
            d.command("z"); p.draw()
            self.assertTrue(p.whole())

    def test_a_dialog_forgotten_leaves_the_view_drawn_before_whole(self):
        p = with_help()
        w = p.win("help")
        p.names.remove("help"); p.desk.forget("help")
        self.assertIn(w, p.desk.view)                              # the view drawn before: until the next arrange
        self.assertEqual((w.panes, p.desk.dialog(w)), (["help"], True))
        p.desk.step("left", "main"); p.desk.command("s", "main")   # neither empties it
        self.assertEqual(w.panes, ["help"])
        p.draw()
        self.assertNotIn(w, p.desk.view)
        self.assertFalse(cw.Desk().dialog(cw.Win(["x"])))

    def test_a_click_on_a_tab_shows_it(self):
        p = Play(); p.desk.command("s"); p.draw()
        w = p.desk.view[0]
        a, b, tab = next(s for s in p.desk.tab_spans(w) if s[2] != w.on)
        p.desk.dirty = False
        self.assertEqual(p.desk.press(a + 1, w.rect[1]), "grab")
        self.assertEqual(p.desk.drop(), "click"); p.draw()
        self.assertEqual((w.on, p.desk.active, p.desk.dirty, len(w.tabs)), (tab, tab, True, 5))

    def test_on_change_is_told_each_change_remembered(self):
        told = []
        p = Play(desk=cw.Desk(dialogs=("help",), on_change=lambda: told.append(1)))
        p.names.append("help"); p.floats["help"] = (10, 5, 60, 12); p.draw()
        p.desk.step("left", "main"); p.desk.command("v"); p.draw()
        self.assertEqual(len(told), 2)
        p.grab(p.win("help"), 70, 20); p.desk.raise_("help"); p.draw()   # a floating dialog moved: no change
        self.assertEqual(len(told), 2)
        p.desk.command("z"); p.draw()                              # an undo is no new change
        self.assertEqual(len(told), 2)
        p.desk.dock("help", "main", None, "right")
        self.assertEqual(len(told), 3)

    def test_release_gives_the_session_window_back_to_its_layout(self):
        p = session("help"); d = p.desk
        d.command("c", "session"); p.draw()                        # cascaded: stored, at a third of the area
        s = p.win("session")
        self.assertEqual(s.state, "float")
        self.assertTrue(d.release("session")); p.draw()
        s = p.win("session")
        self.assertEqual((s.state, s.rect, s in d.wins), ("auto", [0, 0, W, H], False))
        self.assertFalse(d.release("session"))                     # already the layout's
        self.assertFalse(d.release("help"))                        # never a dialog
        undo = len(d.undo)
        d.command("m", "session"); p.draw()
        self.assertFalse(d.release("session"))                     # nor a minimized window
        d.activate("session"); p.draw()
        d.command("s", "session"); p.draw()                        # a stack: the session leaves it
        self.assertTrue(d.release("session")); p.draw()
        h = p.win("help")                                          # what is left floats at its own place, drawn
        self.assertEqual((p.win("session").state, h.tabs, h.state, h.rect, h in d.view),
                         ("auto", ["help"], "float", list(PLACES["help"]), True))
        d.dock("help", "session", None, "right"); d.step("left", "session"); p.draw()   # a group's host: its whole window
        self.assertTrue(d.release("session")); p.draw()
        s = p.win("session")
        self.assertEqual((s.state, s.rect, s.members), ("auto", [0, 0, W, H], ["help"]))
        self.assertGreater(len(d.undo), undo)                      # (the changes before were remembered; release is not)
        n = len(d.undo)
        d.step("left", "session"); d.release("session")
        self.assertEqual(len(d.undo), n + 1)

    def test_cascade_wraps_on_a_small_area_and_puts_its_target_in_front(self):
        names = [f"w{i}" for i in range(9)]
        p = Play(False, names, (60, 20)); d = p.desk
        self.assertEqual(d.command("c", "w4"), "cascade"); p.draw()
        self.assertEqual(d.view[-1].on, "w4")                      # the target in front
        self.assertEqual([v.on for v in d.view[:-1]], [n for n in names if n != "w4"])   # the others as they were
        for v in d.view:
            x, y, w, h = v.rect
            self.assertTrue(x >= 0 and y >= 0 and x + w <= 60 and y + h <= 20, v)
        self.assertEqual(len({tuple(v.rect) for v in d.view}), 5)  # it wraps: min((60-36)//3, (20-12)//2) + 1 places
        d.raise_("w0"); d.command("c", "w7"); p.draw()
        self.assertEqual((d.view[-1].on, d.view[-2].on), ("w7", "w0"))

    def test_a_kept_pane_has_no_close_and_never_closes(self):
        p = Play(desk=cw.Desk(keep=("main",)))
        w = p.win("main")
        self.assertTrue(p.desk.kept("main") and not p.desk.kept("agents") and not p.desk.kept(None))
        self.assertEqual(list(cw.buttons(w.rect[0], w.rect[2], close=False)), ["min", "max"])
        self.assertNotIn("close", [p.desk.grip(w, x, w.rect[1]) for x in range(w.rect[0], w.rect[0] + w.rect[2])])
        self.assertIsNone(p.desk.close("main"))
        self.assertEqual(p.desk.command("w", "main"), "no window")
        self.assertEqual((dict(p.desk.closed), p.desk.undo), ({}, []))
        p.desk.raise_("main")
        a, _ = cw.buttons(w.rect[0], w.rect[2], close=False)["max"]
        self.assertEqual(p.desk.press(a, w.rect[1]), "done"); p.draw()
        self.assertEqual(w.state, "max")
        self.assertEqual(p.desk.close("agents"), "agents")


class Random(unittest.TestCase):
    def test_random_play_loses_no_pane_and_keeps_every_window_on_the_area(self):
        rnd = random.Random(3)
        for trial in range(60):
            p = Play(trial % 2 == 0, auto=rnd.choice((rows, columns)), desk=cw.Desk(transient=("history",)))
            d, born = p.desk, 0
            for step in range(80):
                k = rnd.random()
                x, y = rnd.randint(-2, p.size[0] + 1), rnd.randint(-2, p.size[1] + 1)
                if k < .30:
                    d.command(rnd.choice([c for c, _ in cw.COMMANDS]), rnd.choice([None, *p.names]))
                elif k < .36:
                    p.size = (rnd.randint(1, 200), rnd.randint(1, 60))
                elif k < .42:
                    if rnd.random() < .5 and len(p.names) > 1:
                        p.names.remove(rnd.choice(p.names))
                    else:
                        born += 1
                        p.names.insert(rnd.randint(0, len(p.names)), f"n{born}")
                        if rnd.random() < .4:
                            p.floats[f"n{born}"] = (x, y, 50, 12)
                elif k < .50:
                    rnd.choice([d.cancel, d.drop, lambda: d.digit(rnd.randint(0, 9)), lambda: d.right(x, y),
                                lambda: d.step(rnd.choice(["left", "right", "up", "down"])), d.next_window,
                                lambda: d.resize(rnd.randint(-9, 9), rnd.randint(-5, 5)),
                                lambda: d.activate(rnd.choice(p.names))])()
                elif k < .60 and d.view:                           # a button of a window
                    w = rnd.choice(d.view)
                    if b := cw.buttons(w.rect[0], w.rect[2]):
                        d.press(rnd.choice(list(b.values()))[0], w.rect[1])
                elif k < .70 and d.view:                           # its border
                    w = rnd.choice(d.view)
                    d.press(w.rect[0] + rnd.choice([0, 4, w.rect[2] - 1]), w.rect[1] + rnd.choice([0, 1, w.rect[3] - 1]))
                elif k < .76:
                    d.press(x, y)
                else:
                    d.pull(x, y)
                    if rnd.random() < .3:
                        d.drop()
                p.draw()
                where = (trial, step)
                self.assertTrue(p.whole(), where)
                held = [n for w in d.wins for n in w.panes]
                self.assertEqual(len(held), len(set(held)), where)
                for w in d.view:
                    l, t, ww, hh = w.rect
                    self.assertTrue(l >= 0 and t >= 0 and l + ww <= p.size[0] and t + hh <= p.size[1], (where, w, p.size))
                d.preview(); d.windows(); d.offer_rows(); d.bar_cells(); d.dashed(); d.active_win()
                q = cw.Desk.from_json(json.loads(json.dumps(d.to_json())))
                q.arrange(p.names, *p.size, p.auto)

    def test_random_play_with_groups_dialogs_and_the_session_keeps_every_rule(self):
        """Docks, undocks, member lines and Ctrl+arrows mixed with everything else, the session's window (kept, a host)
        and dialogs coming and going: no pane lost or held twice, every group a host's window with its members."""
        rnd = random.Random(7)
        for trial in range(60):
            p = session("help", "info", size=(rnd.randint(60, 200), rnd.randint(16, 60)))
            p.names += ["b1", "b2"]
            p.floats.update({"b1": (5, 3, 50, 14), "b2": (40, 8, 50, 14)})
            d = p.desk
            for step in range(80):
                names, k = p.names, rnd.random()
                x, y = rnd.randint(-1, p.size[0]), rnd.randint(-1, p.size[1])
                pane = rnd.choice(names)
                if k < .20:
                    d.dock(pane, rnd.choice(names), rnd.choice([None, *names]), rnd.choice(["left", "right", "top", "bottom"]))
                elif k < .28:
                    d.undock(pane, (x, y, rnd.randint(1, 80), rnd.randint(1, 30)))
                elif k < .45:
                    d.command(rnd.choice([c for c, _ in cw.COMMANDS]), rnd.choice([None, *names]))
                elif k < .52:
                    d.step(rnd.choice(["left", "right", "up", "down"]), rnd.choice([None, *names]))
                elif k < .58:                                      # a dialog closed (the caller forgets it) or opened
                    shut = [n for n in ("help", "info") if n in names]
                    if shut and rnd.random() < .5:
                        n = rnd.choice(shut)
                        d.close(n); names.remove(n); d.forget(n)
                    else:
                        names.extend(n for n in ("help", "info") if n not in names)
                elif k < .64:
                    if rnd.random() < .5 and "b2" in names:
                        names.remove("b2")
                    elif "b2" not in names:
                        names.append("b2")
                elif k < .70:
                    p.size = (rnd.randint(20, 200), rnd.randint(8, 60))
                elif k < .76:
                    d.group_press(x, y); d.group_pull(rnd.randint(0, p.size[0]), y)
                    rnd.choice([d.group_drop, d.group_cancel])()
                elif k < .82:
                    d.release("session")
                elif k < .88:
                    d.press(x, y); d.pull(rnd.randint(0, p.size[0]), rnd.randint(0, p.size[1]))
                    rnd.choice([d.drop, d.cancel])()
                else:
                    rnd.choice([lambda: d.activate(pane), lambda: d.close(pane), lambda: d.group_even(x, y),
                                lambda: d.dock_zone(x, y, pane), lambda: d.preview_dock(pane, rnd.choice(names)),
                                lambda: d.member_at(x, y), d.next_window, lambda: d.digit(rnd.randint(1, 9))])()
                p.draw()
                where = (trial, step)
                self.assertTrue(p.whole(), where)
                self.assertNotIn("session", d.closed, where)
                held = [n for w in d.wins for n in (*w.panes, *w.members)]
                self.assertEqual(len(held), len(set(held)), (where, d.wins))
                for host, g in d.groups.items():
                    w = d._win(host)
                    self.assertTrue(w is not None and w.panes == [host], (where, host, d.wins))
                    self.assertEqual(set(g.panes), {host, *w.members}, where)
                    self.assertGreaterEqual(len(g.panes), 2, where)
                    if "session" in g.panes:
                        self.assertEqual(host, "session", where)
                for w in d.view:
                    l, t, ww, hh = w.rect
                    self.assertTrue(l >= 0 and t >= 0 and l + ww <= p.size[0] and t + hh <= p.size[1], (where, w, p.size))
                    self.assertTrue(w.panes, where)
                for m, (l, t, ww, hh) in d.member_rects.items():
                    w = d.win_of(m)
                    self.assertTrue(w.rect[0] <= l and l + ww <= w.rect[0] + w.rect[2] and w.rect[1] <= t and
                                    t + hh <= w.rect[1] + w.rect[3], (where, m, w))
                d.preview(); d.windows(); d.offer_rows(); d.bar_cells(); d.dashed(); d.active_win()
                cw.Desk.from_json(json.loads(json.dumps(d.to_json())), dialogs=("help", "info")).arrange(names, *p.size, p.auto)


if __name__ == "__main__":
    unittest.main()
