"""The flex grid of panes (spyrig.panes): layout, splitters, docking, giving way, saving, in plain mode and in shared
mode (one line between neighbors), and where the lines meet. Pure, no terminal."""
import copy, json, random, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from spyrig import panes as p

# the last pane is the most important: details gives way first, then the text, the tree, and never the list
PANES = {"details": (20, 3), "text": (20, 4), "tree": (18, 4), "list": (20, 4)}
DEFAULTS = {"narrow": (0, {"col": ["tree", "details", ("list", 2), "text"]}),
            "wide": (100, {"row": [("tree", 1), ({"col": ["details", ("list", 3), ("text", 2)]}, 2)]})}


def grid(panes=None, defaults=None, closed=(), shared=False):
    return p.Grid(panes or PANES, defaults or DEFAULTS, closed, shared=shared)


def two(a=1, b=1, axis="row", shared=False):
    return grid({"a": (5, 3), "b": (5, 3)}, {"d": (0, {axis: [("a", a), ("b", b)]})}, shared=shared)


def three():
    return grid({"a": (5, 3), "b": (5, 3), "c": (5, 3)}, {"d": (0, {"row": ["a", "b", "c"]})})


class Check(unittest.TestCase):
    def whole(self, g, rect):
        """Lay out, and assert the rects fill the rect exactly, with no overlap, all minimums held."""
        if g.shared:
            return self.shared_whole(g, rect)
        lay = g.layout(rect)
        x, y, w, h = rect
        self.assertEqual(sum(r[2] * r[3] for r in lay.panes.values()), w * h)
        rs = list(lay.panes.values())
        for n, (a, b, c, d) in enumerate(rs):
            self.assertTrue(c > 0 and d > 0 and a >= x and b >= y and a + c <= x + w and b + d <= y + h, (rs[n], rect))
            for e, f, i, j in rs[n + 1:]:
                self.assertFalse(a < e + i and e < a + c and b < f + j and f < b + d, (rs, rect))
        if g.max is not None:
            self.assertEqual((list(lay.panes), lay.hidden, lay.splitters), ([g.max], [], []))
            return lay
        self.assertEqual(sorted([*lay.panes, *lay.hidden]), sorted(g.open_panes()))
        if len(lay.panes) > 1:
            for n, r in lay.panes.items():
                lo = (p.RAIL, p.TITLE) if n in g.collapsed else g.panes[n]
                if not (n in g.collapsed and r[2] >= lo[0] and r[3] >= lo[1]):
                    self.assertTrue(r[2] >= lo[0] and r[3] >= lo[1], (n, r, lo))
        # giving way: in order of importance, each is kept if it fits with those kept before it
        root, kept = g.tree(), set()
        if lay.hidden:
            for n in reversed(g.open_panes()):
                if not kept or g._fits(root, kept | {n}):
                    kept.add(n)
            self.assertEqual(kept, set(lay.panes))
        for s in lay.splitters:
            self.assertEqual(s.rect[2 if s.axis == "row" else 3], 2)
            self.assertTrue(s.before and s.after)
        return lay

    def shared_whole(self, g, rect):
        """Shared mode: the boxes less their right column and bottom row tile the rect less its right column and bottom
        row exactly; so neighbors overlap by one line, and the last ones end on the rect's border. Minimums in cells,
        the give-way rule, and every splitter one line of inner cells whose two ends lie on other lines."""
        lay = g.layout(rect)
        x, y, w, h = rect
        units = {n: (a, b, c - 1, d - 1) for n, (a, b, c, d) in lay.panes.items()}
        if w < 2 or h < 2:
            self.assertEqual(lay.panes, {})
            return lay
        self.assertEqual(sum(r[2] * r[3] for r in units.values()), (w - 1) * (h - 1))
        rs = list(units.values())
        for n, (a, b, c, d) in enumerate(rs):
            self.assertTrue(c > 0 and d > 0 and a >= x and b >= y and a + c <= x + w - 1 and b + d <= y + h - 1, (rs[n], rect))
            for e, f, i, j in rs[n + 1:]:
                self.assertFalse(a < e + i and e < a + c and b < f + j and f < b + d, (rs, rect))
        boxes = lay.panes.values()
        self.assertEqual((max(a + c for a, _b, c, _d in boxes), max(b + d for _a, b, _c, d in boxes)), (x + w, y + h))
        if g.max is not None:
            self.assertEqual((list(lay.panes), lay.hidden, lay.splitters), ([g.max], [], []))
            self.assertEqual(lay.panes[g.max], tuple(rect))
            return lay
        self.assertEqual(sorted([*lay.panes, *lay.hidden]), sorted(g.open_panes()))
        if len(lay.panes) > 1:
            for n, r in lay.panes.items():
                lo = (p.SHARED_RAIL + 1, p.TITLE + 1) if n in g.collapsed else (max(2, g.panes[n][0]), max(2, g.panes[n][1]))
                self.assertTrue(r[2] >= lo[0] and r[3] >= lo[1], (n, r, lo))
        root, kept = g.tree(), set()
        if lay.hidden:
            for n in reversed(g.open_panes()):
                if not kept or g._fits(root, kept | {n}):
                    kept.add(n)
            self.assertEqual(kept, set(lay.panes))
        lines = p.joints(boxes)
        for s in lay.splitters:
            sx, sy, sw, sh = s.rect
            self.assertEqual(s.rect[2 if s.axis == "row" else 3], 1)
            self.assertTrue(s.before and s.after)
            cells = [(sx, yy) for yy in range(sy, sy + sh)] if s.axis == "row" else [(xx, sy) for xx in range(sx, sx + sw)]
            ends = [(sx, sy - 1), (sx, sy + sh)] if s.axis == "row" else [(sx - 1, sy), (sx + sw, sy)]
            along = p.N | p.S if s.axis == "row" else p.E | p.W
            for c in cells:
                self.assertEqual(lines.get(c, 0) & along, along, (s, c))
            for c in ends:          # an end meets the line across it: a tee, a cross or a corner's side, never open
                self.assertTrue(lines.get(c, 0) & ~along, (s, c, lines.get(c)))
        return lay


class Layouts(Check):
    def test_the_default_for_the_width_fills_the_window(self):
        g = grid()
        lay = self.whole(g, (0, 2, 120, 40))
        self.assertEqual(lay.panes["tree"], (0, 2, 40, 40))
        self.assertEqual([lay.panes[n][1] for n in ("details", "list", "text")], sorted(lay.panes[n][1] for n in ("details", "list", "text")))
        lay = self.whole(g, (0, 2, 80, 40))
        self.assertEqual({r[2] for r in lay.panes.values()}, {80})     # narrow: one under the other
        self.assertEqual((g.default_name(99), g.default_name(100)), ("narrow", "wide"))
        self.assertFalse(g.moved())

    def test_sizes_go_by_weight_to_the_cell(self):
        g = two(1, 2)
        for w in range(10, 200):
            lay = self.whole(g, (0, 0, w, 10))
            self.assertLessEqual(abs(lay.panes["a"][2] - max(5, w / 3)), 1)
        self.assertEqual(p.share(10, [1, 1, 1], [1, 1, 1]), [4, 3, 3])
        self.assertEqual(p.share(10, [1, 1000], [4, 2]), [4, 6])
        self.assertEqual(p.share(6, [1, 1], [3, 3]), [3, 3])

    def test_proportions_survive_a_resize(self):
        g = two()
        g.layout((0, 0, 100, 20))
        g.press(49, 5); g.drag(24, 5); g.release()
        self.assertEqual(g.layout((0, 0, 100, 20)).panes["a"][2], 25)
        self.assertEqual(g.layout((0, 0, 200, 20)).panes["a"][2], 50)
        g.layout((0, 0, 12, 20))
        self.assertEqual(g.layout((0, 0, 100, 20)).panes["a"][2], 25)

    def test_panes_give_way_in_order_and_come_back(self):
        g = grid()
        seen = []
        for h in (40, 14, 11, 5, 3):
            seen.append(sorted(self.whole(g, (0, 0, 60, h)).panes))
        self.assertEqual(seen, [["details", "list", "text", "tree"], ["list", "text", "tree"], ["details", "list", "tree"], ["list"], ["list"]])
        self.assertEqual(len(self.whole(g, (0, 0, 60, 40)).panes), 4)
        self.assertEqual(self.whole(g, (0, 0, 2, 1)).panes, {"list": (0, 0, 2, 1)})   # however small
        self.assertEqual(g.layout((0, 0, 0, 5)).panes, {})

    def test_a_pane_that_would_not_help_does_not_give_way(self):
        g = grid({"low": (5, 3), "wide": (30, 3), "main": (30, 3)}, {"d": (0, {"col": [{"row": ["wide", "main"]}, "low"]})})
        self.assertEqual(sorted(self.whole(g, (0, 0, 40, 20)).panes), ["low", "main"])   # too narrow: low costs no width


class Splitters(Check):
    def test_both_lines_where_two_panes_touch(self):
        g = two()
        lay = g.layout((0, 0, 40, 10))
        self.assertEqual([(s.axis, s.rect, s.before, s.after) for s in lay.splitters], [("row", (19, 0, 2, 10), ("a",), ("b",))])
        self.assertEqual([len(g.hit(x, 5).splitters) for x in (18, 19, 20, 21)], [0, 1, 1, 0])
        self.assertEqual((g.hit(19, 5).pane, g.hit(20, 5).pane, g.hit(20, 0).title, g.hit(20, 1).title), ("a", "b", True, False))
        self.assertIsNone(g.hit(40, 5))
        self.assertFalse(g.press(5, 5))

    def test_a_drag_is_live_and_stops_at_the_minimum(self):
        g = two()
        g.layout((0, 0, 40, 10))
        self.assertTrue(g.press(19, 5) and g.dragging())
        for x, want in ((20, 21), (25, 26), (39, 35), (30, 31), (0, 5), (19, 20)):
            g.drag(x, 5)
            self.assertEqual(self.whole(g, (0, 0, 40, 10)).panes["a"][2], want)
        g.release()
        self.assertFalse(g.dragging() or g.drag(30, 5))

    def test_only_the_two_sides_change(self):
        g = three()
        for w in (15, 16, 31, 60, 100):
            g.reset()
            was = self.whole(g, (0, 0, w, 9)).panes
            s = g.layout((0, 0, w, 9)).splitters[0]
            g.press(s.rect[0], 4)
            for by in range(-w, w):
                g.drag(s.rect[0] + by, 4)
                now = self.whole(g, (0, 0, w, 9)).panes
                self.assertEqual(now["c"], was["c"])
                self.assertEqual(now["a"][2] + now["b"][2], was["a"][2] + was["b"][2])

    def test_esc_is_exact(self):
        g = grid()
        g.layout((0, 0, 120, 40))
        before = json.dumps(g.to_json())
        s = g.layout((0, 0, 120, 40)).splitters[-1]
        g.press(s.rect[0], s.rect[1] + 10); g.drag(5, 5); g.drag(90, 30)
        self.assertNotEqual(json.dumps(g.to_json()), before)
        self.assertTrue(g.cancel())
        self.assertEqual(json.dumps(g.to_json()), before)
        self.assertFalse(g.moved() or g.cancel())

    def test_a_crossing_drags_both_axes(self):
        g = grid({n: (5, 3) for n in "abc"}, {"d": (0, {"col": ["a", {"row": ["b", "c"]}]})})
        g.layout((0, 0, 40, 20))
        self.assertEqual([s.axis for s in g.hit(19, 10).splitters], ["row", "col"])
        g.press(19, 10); g.drag(24, 13); g.release()
        lay = self.whole(g, (0, 0, 40, 20))
        self.assertEqual((lay.panes["a"][3], lay.panes["b"][2]), (13, 25))

    def test_a_double_click_makes_the_two_sides_equal(self):
        g = two(1, 4)
        g.layout((0, 0, 40, 10))
        self.assertTrue(g.equal(7, 5))
        self.assertEqual({r[2] for r in g.layout((0, 0, 40, 10)).panes.values()}, {20})
        self.assertFalse(g.equal(19, 5) or g.equal(3, 5))

    def test_a_resize_under_a_drag_ends_it(self):
        g = two()
        g.layout((0, 0, 40, 10)); g.press(19, 5); g.drag(24, 5)
        g.layout((0, 0, 60, 10))
        self.assertFalse(g.drag(30, 5) or g.dragging())

    def test_a_drag_past_a_collapsed_pane_resizes_the_ones_around_it(self):
        g = three(); g.collapse("b")
        lay = g.layout((0, 0, 43, 9))
        self.assertEqual((lay.panes["b"][2], [(s.before, s.after) for s in lay.splitters]), (p.RAIL, [(("a",), ("c",))] * 2))
        g.press(lay.splitters[0].rect[0], 4); g.drag(lay.splitters[0].rect[0] + 4, 4)
        lay = self.whole(g, (0, 0, 43, 9))
        self.assertEqual([lay.panes[n][2] for n in "abc"], [24, 3, 16])


class Keyboard(Check):
    def test_grow_and_shrink_take_from_a_neighbor(self):
        g = three(); g.layout((0, 0, 60, 9))
        self.assertTrue(g.grow("a", "row", 3))
        self.assertEqual([self.whole(g, (0, 0, 60, 9)).panes[n][2] for n in "abc"], [23, 17, 20])
        self.assertTrue(g.grow("c", "row", -5))                        # the last one: its neighbor before
        self.assertEqual([self.whole(g, (0, 0, 60, 9)).panes[n][2] for n in "abc"], [23, 22, 15])
        self.assertFalse(g.grow("a", "col", 2) or g.grow("nobody", "row", 2))
        while g.grow("a", "row", 4):
            pass
        self.assertEqual([self.whole(g, (0, 0, 60, 9)).panes[n][2] for n in "abc"], [40, 5, 15])

    def test_grow_goes_a_level_up_for_the_other_axis(self):
        g = grid(); was = g.layout((0, 0, 120, 40)).panes["list"]
        self.assertTrue(g.grow("list", "row", 4))
        now = self.whole(g, (0, 0, 120, 40)).panes
        self.assertEqual((now["list"][2], now["tree"][2]), (was[2] + 4, 36))

    def test_even(self):
        g = three(); g.layout((0, 0, 60, 9)); g.grow("a", "row", 9)
        self.assertTrue(g.even("b", "row"))
        self.assertEqual({r[2] for r in g.layout((0, 0, 60, 9)).panes.values()}, {20})
        self.assertFalse(g.even("b", "col"))


class Docking(Check):
    def test_every_side_of_a_pane_and_of_the_grid(self):
        for side, axis, first in (("left", "row", "b"), ("right", "row", "a"), ("top", "col", "b"), ("bottom", "col", "a")):
            for target in ("a", None):
                g = two(axis="col" if axis == "row" else "row"); g.layout((0, 0, 60, 20))
                want = g.preview("b", target, side)
                self.assertFalse(g.moved())                              # a preview changes nothing
                self.assertTrue(g.dock("b", target, side))
                lay = self.whole(g, (0, 0, 60, 20))
                self.assertEqual((g.root.axis, g.root.kids[0].name, lay.panes["b"]), (axis, first, want))

    def test_the_same_axis_joins_and_empty_splits_go(self):
        g = grid(); g.layout((0, 0, 160, 50))
        self.assertTrue(g.dock("text", "tree", "right"))
        self.assertEqual(p.shape(g.root), ("row", ["tree", "text", ("col", ["details", "list"])]))
        self.assertTrue(g.dock("details", "tree", "top"))
        self.assertEqual(p.shape(g.root), ("row", [("col", ["details", "tree"]), "text", "list"]))
        self.assertTrue(g.dock("tree", None, "bottom"))
        self.assertEqual(p.shape(g.root), ("col", [("row", ["details", "text", "list"]), "tree"]))
        self.whole(g, (0, 0, 160, 50))

    def test_refused_where_it_is_or_when_something_would_give_way(self):
        g = three(); g.layout((0, 0, 60, 9))
        self.assertFalse(g.dock("b", "a", "right") or g.dock("a", None, "left") or g.dock("a", "a", "top") or
                         g.dock("x", "a", "top") or g.dock("a", "x", "top") or g.dock("a", "b", "middle"))
        self.assertFalse(g.moved())
        g.layout((0, 0, 60, 5))
        self.assertIsNone(g.preview("c", "a", "top"))                    # 3 + 3 rows do not fit in 5
        self.assertFalse(g.dock("c", "a", "top") or g.moved())

    def test_docking_opens_expands_and_restores(self):
        g = three(); g.layout((0, 0, 60, 20)); g.close("c"); g.collapse("b")
        self.assertTrue(g.dock("c", "a", "bottom") and "c" in g.open_panes())
        self.assertTrue(g.dock("b", "a", "left") and not g.collapsed)
        g.maximize("a")
        self.assertTrue(g.dock("b", None, "bottom") and g.max is None)
        self.assertFalse(g.close("c") and g.dock("a", "c", "left"))      # not beside a closed one

    def test_zones(self):
        g = two(); g.layout((0, 0, 60, 20))
        self.assertEqual([g.zone(x, y, "a") for x, y in ((0, 9), (59, 9), (40, 0), (40, 19), (31, 10), (57, 10), (45, 2), (45, 17))],
                         [(None, "left"), (None, "right"), (None, "top"), (None, "bottom"), ("b", "left"), ("b", "right"),
                          ("b", "top"), ("b", "bottom")])
        self.assertEqual((g.zone(10, 10, "a"), g.zone(99, 9, "a")), (None, None))

    def test_moving_for_ever_wears_no_weight_out(self):
        g = three(); g.layout((0, 0, 90, 30))
        for _ in range(300):
            g.dock("a", "b", "right"); g.dock("a", "b", "left")
        self.assertTrue(all(n.w >= 1e-3 for n in p.walk(g.root)))
        self.whole(g, (0, 0, 90, 30))


class Closing(Check):
    def test_close_and_open_where_it_was(self):
        g = grid(); was = g.layout((0, 0, 120, 40)).panes
        self.assertTrue(g.close("list"))
        self.assertNotIn("list", self.whole(g, (0, 0, 120, 40)).panes)
        self.assertTrue(g.open("list"))
        self.assertEqual(g.layout((0, 0, 120, 40)).panes, was)
        g.close("text"); g.dock("list", "tree", "bottom")                # its neighbor has gone elsewhere
        self.assertTrue(g.open("text") and "text" in self.whole(g, (0, 0, 120, 40)).panes)
        self.assertFalse(g.open("text") or g.close("nobody"))

    def test_the_last_one_stays(self):
        g = two(); g.layout((0, 0, 40, 10))
        self.assertTrue(g.close("a"))
        self.assertFalse(g.close("b"))
        self.assertEqual(self.whole(g, (0, 0, 40, 10)).panes, {"b": (0, 0, 40, 10)})

    def test_starts_closed_and_reset(self):
        g = grid(closed=("text",)); g.layout((0, 0, 120, 40))
        self.assertTrue("text" not in g.open_panes() and not g.moved())
        g.open("text"); g.dock("text", "tree", "bottom"); g.collapse("tree"); g.maximize("list")
        g.reset()
        self.assertTrue(not g.moved() and "text" in g.closed)
        self.assertEqual(p.Grid({"a": (5, 3)}, {"d": (0, "a")}, ("a",)).open_panes(), ["a"])

    def test_collapse(self):
        g = grid(); g.layout((0, 0, 80, 40))
        self.assertTrue(g.collapse("list"))
        self.assertEqual(self.whole(g, (0, 0, 80, 40)).panes["list"][3], p.TITLE)
        self.assertTrue(g.expand("list") and not g.expand("list"))
        g = two(); g.layout((0, 0, 40, 10))
        self.assertTrue(g.collapse("a"))
        self.assertFalse(g.collapse("b") or g.collapse("a"))              # the last expanded one stays
        self.assertEqual(self.whole(g, (0, 0, 40, 10)).panes["a"], (0, 0, p.RAIL, 10))
        g.close("b")                                                     # the only one left: expanded
        self.assertEqual((g.collapsed, self.whole(g, (0, 0, 40, 10)).panes["a"]), (set(), (0, 0, 40, 10)))

    def test_a_row_with_only_collapsed_panes_is_one_line(self):
        g = grid({n: (5, 3) for n in "abc"}, {"d": (0, {"col": ["a", {"row": ["b", "c"]}]})})
        g.collapse("b"); g.collapse("c")
        self.assertEqual(self.whole(g, (0, 0, 40, 20)).panes, {"a": (0, 0, 40, 19), "b": (0, 19, 20, 1), "c": (20, 19, 20, 1)})

    def test_maximize(self):
        g = grid(); g.layout((0, 0, 120, 40))
        self.assertTrue(g.maximize("text") and not g.maximize("text"))
        self.assertEqual(self.whole(g, (0, 0, 120, 40)).panes, {"text": (0, 0, 120, 40)})
        self.assertFalse(g.grow("text", "row", 3) or g.press(40, 5))
        self.assertTrue(g.restore() and not g.restore())
        g.maximize("text"); g.close("text")
        self.assertIsNone(g.max)
        self.whole(g, (0, 0, 120, 40))
        g.maximize("list")
        self.assertTrue(g.open("text") and g.max is None)                 # it shows


class Saving(Check):
    def test_a_round_trip_is_identical(self):
        g = grid(); g.layout((0, 0, 120, 40))
        g.dock("text", "tree", "bottom"); g.grow("list", "row", 7); g.close("details"); g.collapse("tree")
        h = grid(); h.layout((0, 0, 120, 40)); h.from_json(json.loads(json.dumps(g.to_json())))
        self.assertEqual(h.to_json(), g.to_json())
        self.assertEqual(h.layout((0, 0, 120, 40)), g.layout((0, 0, 120, 40)))

    def test_bad_data_falls_back_or_is_repaired(self):
        deep = {"pane": "text"}
        for n in range(5000):
            deep = {"row" if n % 2 else "col": [deep, {"pane": "x"}]}
        for bad in (None, 3, "x", [], {}, {"tree": 5}, {"tree": {"row": 1}}, {"tree": {"row": [1, None, {}]}}, {"tree": deep},
                    {"tree": {"pane": "tree"}, "closed": 7, "collapsed": {}, "max": []},
                    {"tree": {"row": [{"pane": "tree", "w": w} for w in (0, float("nan"))] + [{"pane": "list", "w": 10 ** 400}]}},
                    {"tree": {"row": [{"pane": "tree", "w": True}, {"pane": "ghost"}, {"pane": "list", "w": float("inf")}]}},
                    {"closed": list(PANES), "collapsed": list(PANES), "max": "ghost"},
                    {"closed": [[], {}, None, 1], "panes": [None, {}], "max": "tree", "collapsed": ["tree", "tree"]}):
            g = grid(); g.layout((0, 0, 120, 40)); g.from_json(bad)
            self.whole(g, (0, 0, 120, 40))
            self.assertEqual(sorted(g.tree().names()), sorted(PANES))
            h = grid(); h.layout((0, 0, 120, 40)); h.from_json(json.loads(json.dumps(g.to_json())))
            self.assertEqual(h.to_json(), g.to_json())

    def test_a_new_pane_takes_its_default_place(self):
        saved = {"tree": {"row": [{"pane": "tree", "w": 1}, {"col": [{"pane": "list", "w": 3}, {"pane": "text", "w": 2}], "w": 2}]},
                 "closed": [], "collapsed": [], "max": None, "panes": ["tree", "list", "text"]}
        g = grid(); g.layout((0, 0, 120, 40)); g.from_json(saved)
        self.assertEqual(p.shape(g.root), ("row", ["tree", ("col", ["details", "list", "text"])]))
        g = grid(closed=("details",)); g.layout((0, 0, 120, 40)); g.from_json(saved)
        self.assertEqual(g.closed, {"details"})                           # it starts closed, as it would anyway
        saved["panes"].append("details")
        g.from_json(saved)
        self.assertEqual(g.closed, set())
        one = {"tree": {"col": [{"pane": "list"}, {"pane": "text"}]}, "panes": ["list", "text"]}
        g.from_json(one)
        self.assertEqual(p.shape(g.root)[1][0], "tree")                   # left of both its neighbors


class Arrangements(Check):
    def test_wide_and_narrow_are_arranged_separately(self):
        g = grid()
        g.layout((0, 0, 120, 40)); g.dock("tree", "list", "right")
        wide = g.layout((0, 0, 120, 40)).panes
        g.layout((0, 0, 80, 40))
        self.assertFalse(g.moved())
        g.dock("tree", "list", "bottom"); g.grow("list", "col", 3)
        narrow = self.whole(g, (0, 0, 80, 40)).panes
        self.assertTrue(g.moved())
        self.assertEqual(g.layout((0, 0, 120, 40)).panes, wide)
        h = grid(); h.from_json(json.loads(json.dumps(g.to_json())))       # read at another width than it was saved at
        self.assertEqual((h.layout((0, 0, 120, 40)).panes, h.layout((0, 0, 80, 40)).panes, h.to_json()), (wide, narrow, g.to_json()))
        g.layout((0, 0, 120, 40)); g.reset()                               # the one in use only
        self.assertFalse(g.moved())
        self.assertEqual(g.layout((0, 0, 80, 40)).panes, narrow)
        g.reset(all=True)
        self.assertTrue(not g.moved() and not g.roots)

    def test_esc_restores_only_what_the_drag_changed(self):
        g = grid(); g.layout((0, 0, 80, 40)); g.grow("list", "col", 2)
        g.layout((0, 0, 120, 40)); before = json.dumps(g.to_json())
        s = g.layout((0, 0, 120, 40)).splitters[0]
        g.press(s.rect[0], 20); g.drag(70, 20); g.cancel()
        self.assertEqual(json.dumps(g.to_json()), before)

    def test_the_earlier_saved_form_is_read_for_every_layout(self):
        tree = {"row": [{"pane": "list", "w": 2}, {"col": [{"pane": n, "w": 1} for n in ("tree", "details", "text")], "w": 1}]}
        g = grid(); g.from_json({"tree": tree, "closed": ["text"], "collapsed": [], "max": None, "panes": list(PANES)})
        for w in (120, 80):
            lay = self.whole(g, (0, 0, w, 40))
            self.assertTrue(g.moved() and lay.panes["list"][0] == 0 and lay.panes["tree"][0] > 0)
        g.layout((0, 0, 120, 40)); g.grow("list", "row", 5)                # from now on they differ
        self.assertNotEqual(g.to_json()["trees"]["wide"], g.to_json()["trees"]["narrow"])
        for bad in ({"trees": 5}, {"trees": {"wide": 3, "other": tree}}, {"trees": {}}):
            g.from_json(bad)
            self.assertFalse(g.moved())


BOX = (20, 5)


def boxes(n, columns=None):
    return p.Grid({f"b{k}": BOX for k in reversed(range(n))}, {"grid": (0, p.TILE)}, columns=columns)


class Coming(Check):
    def rows(self, lay):
        out = {}
        for n, r in sorted(lay.panes.items(), key=lambda it: (it[1][1], it[1][0])):
            out.setdefault(r[1], []).append(n)
        return list(out.values())

    def test_tiles_are_the_dashboards_grid(self):
        g = boxes(5)
        self.assertEqual(self.rows(self.whole(g, (0, 0, 62, 20))), [["b0", "b1"], ["b2", "b3", "b4"]])
        self.assertEqual(len(self.rows(self.whole(g, (0, 0, 45, 30)))), 3)   # as many columns as fit
        self.assertEqual(len(self.rows(self.whole(boxes(5, columns=1), (0, 0, 200, 40)))), 5)
        self.assertEqual({r[2:] for r in self.whole(boxes(6), (0, 0, 60, 20)).panes.values()}, {(20, 10)})

    def test_adding_and_removing_tiles_again_until_something_is_moved(self):
        g = boxes(3); g.layout((0, 0, 60, 20))
        self.assertTrue(g.add("new", BOX) and not g.add("new", BOX))
        self.assertEqual(self.rows(self.whole(g, (0, 0, 60, 20))), [["b0", "b1"], ["b2", "new"]])
        self.assertTrue(g.remove("b0") and not g.remove("b0") and not g.moved())
        self.assertEqual(self.rows(self.whole(g, (0, 0, 60, 20))), [["b1", "b2", "new"]])
        g.close("b2")
        self.assertEqual({r[2] for r in self.whole(g, (0, 0, 60, 20)).panes.values()}, {30})   # a closed one takes no tile

    def test_in_an_arrangement_a_new_pane_takes_half_of_the_largest(self):
        g = boxes(3); g.layout((0, 0, 120, 20)); g.grow("b1", "row", 20)
        was = g.layout((0, 0, 120, 20)).panes
        g.add("new", BOX)
        lay = self.whole(g, (0, 0, 120, 20)).panes
        self.assertEqual([lay[n] for n in ("b0", "b2")], [was[n] for n in ("b0", "b2")])
        x, y, w, h = was["b1"]
        self.assertEqual((lay["b1"], lay["new"]), ((x, y, w // 2, h), (x + w // 2, y, w // 2, h)))
        g.remove("new")
        self.assertEqual(set(self.whole(g, (0, 0, 120, 20)).panes), set(was))

    def test_the_place_the_caller_names(self):
        g = boxes(2); g.layout((0, 0, 120, 30)); g.dock("b1", "b0", "bottom")
        g.add("kid", BOX, beside="b0", side="right")
        self.assertEqual(p.shape(g.root), ("col", [("row", ["b0", "kid"]), "b1"]))
        g.add("odd", BOX, beside="nobody", side="right")                     # no such pane: the rule for every one
        self.assertIn("odd", self.whole(g, (0, 0, 120, 30)).panes)
        g = grid(); g.layout((0, 0, 120, 40)); g.add("log", (10, 3), "tree", "bottom")
        self.assertFalse(g.moved())
        lay = self.whole(g, (0, 0, 120, 40)).panes
        self.assertEqual((lay["log"][0], lay["log"][1]), (0, lay["tree"][3]))

    def test_a_removed_pane_gives_its_room_by_weight_and_comes_back_to_its_place(self):
        g = boxes(3); g.layout((0, 0, 120, 20)); g.grow("b0", "row", 20)     # 60 20 40
        was = self.whole(g, (0, 0, 120, 20)).panes
        g.collapse("b1"); g.remove("b1")
        self.assertEqual([r[2] for r in self.whole(g, (0, 0, 120, 20)).panes.values()], [72, 48])
        g.add("b1", BOX)
        self.assertEqual(g.collapsed, {"b1"})
        g.expand("b1")
        self.assertEqual(self.whole(g, (0, 0, 120, 20)).panes, was)
        g.remove("b1"); g.dock("b2", None, "bottom"); g.add("b1", BOX)       # one neighbor is elsewhere: beside the other
        self.assertEqual(p.shape(g.root), ("col", [("row", ["b0", "b1"]), "b2"]))

    def test_a_split_that_went_with_it_comes_back(self):
        g = boxes(4); g.layout((0, 0, 160, 40))
        g.dock("b2", "b1", "bottom"); g.dock("b3", "b2", "right")
        shape, was = p.shape(g.root), self.whole(g, (0, 0, 160, 40)).panes
        for n in ("b0", "b1", "b2", "b3"):
            g.remove(n); self.whole(g, (0, 0, 160, 40)); g.add(n, BOX)
            self.assertEqual((p.shape(g.root), g.layout((0, 0, 160, 40)).panes), (shape, was))

    def test_neighbors_gone_the_rule_for_every_new_one(self):
        g = boxes(4); g.layout((0, 0, 160, 40)); g.grow("b0", "row", 10)
        for n in ("b3", "b2", "b1"):
            g.remove(n)
        g.add("b2", BOX)
        self.assertEqual(sorted(self.whole(g, (0, 0, 160, 40)).panes), ["b0", "b2"])

    def test_the_last_pane_stays_and_one_is_always_open(self):
        g = boxes(2); g.layout((0, 0, 60, 20)); g.close("b1")
        self.assertTrue(g.remove("b0"))
        self.assertEqual(g.open_panes(), ["b1"])
        self.assertFalse(g.remove("b1"))

    def test_add_and_remove_end_a_drag_where_it_is(self):
        g = boxes(2); g.layout((0, 0, 60, 20)); g.press(29, 5); g.drag(33, 5)
        was = g.layout((0, 0, 60, 20)).panes
        g.add("new", BOX)
        self.assertFalse(g.dragging() or g.cancel())
        self.assertEqual(g.layout((0, 0, 60, 20)).panes["b0"][2], was["b0"][2])   # (its lower half is the new one)

    def test_tile_reports_how_many_fit(self):
        g = boxes(1); g.layout((0, 0, 60, 20))
        many = {f"b{k}": BOX for k in range(20)}
        self.assertEqual(g.tile(many), 12)                                   # 3 columns of 20, 4 rows of 5
        lay = self.whole(g, (0, 0, 60, 20))
        self.assertEqual((lay.hidden, list(g.order)), ([], [f"b{k}" for k in range(12)]))
        self.assertEqual(g.tile({f"b{k}": BOX for k in range(12, 20)}), 8)   # the next page
        self.assertEqual(len(self.whole(g, (0, 0, 60, 20)).panes), 8)
        self.assertEqual((g.tile(many, (0, 0, 10, 3)), g.tile({})), (1, 0))
        self.whole(g, (0, 0, 10, 3))

    def test_tile_of_an_arrangement_takes_what_it_can(self):
        g = boxes(2); g.layout((0, 0, 60, 20)); g.grow("b0", "row", 5)
        k = g.tile({f"b{n}": BOX for n in range(20)})
        self.assertEqual((g.moved(), k), (True, 8))                            # 2 columns of 4: neither is wide enough for two
        self.assertEqual(self.whole(g, (0, 0, 60, 20)).hidden, [])
        self.assertEqual(g.tile({f"b{n}": BOX for n in range(20)}), k)       # the same every time
        before = g.to_json()
        self.assertEqual((g.tile({f"b{n}": BOX for n in range(k)}), g.to_json()), (k, before))
        self.assertEqual(g.tile({"x": BOX, "y": BOX}), 2)                    # nothing left from before: a new page
        self.assertFalse(g.moved())

    def test_a_closed_box_takes_no_tile(self):
        g = boxes(3); g.layout((0, 0, 20, 10)); g.close("b1")
        self.assertEqual(g.tile({f"b{n}": BOX for n in range(5)}), 3)
        self.assertEqual(sorted(self.whole(g, (0, 0, 20, 10)).panes), ["b0", "b2"])
        g.grow("b0", "col", 1); g.grow("b0", "col", -1)                      # arranged by hand: the same
        self.assertEqual(g.tile({f"b{n}": BOX for n in (1, 0, 2, 3)}), 3)


BOXES = {"top_left": "╭", "top_right": "╮", "bottom_left": "╰", "bottom_right": "╯", "horizontal": "─", "vertical": "│",
         "top_divider": "┬", "bottom_divider": "┴", "row_left": "├", "row_right": "┤", "row_cross": "┼"}


def draw(boxes, lines=()):
    """The lines as glyphs: {(x, y): glyph}; a cell with no line is not there."""
    return {c: p.glyph(m, BOXES) for c, m in p.joints(boxes, lines).items()}


class Shared(Check):
    """Shared mode: one line between neighbors."""

    def test_shared_panes_tile_the_rect_overlapping_by_their_line(self):
        g = two(shared=True)
        lay = self.whole(g, (0, 0, 41, 10))
        self.assertEqual(lay.panes, {"a": (0, 0, 21, 10), "b": (20, 0, 21, 10)})      # column 20 is the line of both
        lay = self.whole(grid(shared=True), (0, 0, 120, 40))
        self.assertEqual(lay.panes["tree"][:2], (0, 0))
        self.assertEqual({lay.panes[n][0] for n in ("details", "list", "text")}, {lay.panes["tree"][2] - 1})
        for rect in ((3, 2, 120, 40), (0, 0, 80, 24), (0, 0, 60, 20), (0, 0, 40, 12)):
            self.whole(grid(shared=True), rect)
        self.assertEqual(self.whole(two(shared=True), (0, 0, 1, 10)).panes, {})        # no room for a line

    def test_a_shared_splitter_is_its_inner_cells_and_drags_both_sides(self):
        g = two(shared=True)
        lay = g.layout((0, 0, 41, 10))
        self.assertEqual([(s.axis, s.rect) for s in lay.splitters], [("row", (20, 1, 1, 8))])
        self.assertEqual([len(g.hit(x, 5).splitters) for x in (19, 20, 21)], [0, 1, 0])
        self.assertEqual([len(g.hit(20, y).splitters) for y in (0, 1, 8, 9)], [0, 1, 1, 0])  # its ends are not its own
        self.assertTrue(g.press(20, 5))
        g.drag(25, 5); g.release()
        lay = self.whole(g, (0, 0, 41, 10))
        self.assertEqual((lay.panes["a"], lay.panes["b"]), ((0, 0, 26, 10), (25, 0, 16, 10)))
        g = grid({n: (5, 3) for n in "abc"}, {"d": (0, {"col": ["a", {"row": ["b", "c"]}]})}, shared=True)
        lay = g.layout((0, 0, 41, 21))
        (col,) = [s for s in lay.splitters if s.axis == "col"]
        (row,) = [s for s in lay.splitters if s.axis == "row"]
        cross = (row.rect[0], col.rect[1])                     # where the line under a meets the line between b and c
        self.assertEqual([s.axis for s in g.hit(*cross).splitters], ["row", "col"])
        self.assertEqual([s.axis for s in g.hit(row.rect[0], row.rect[1] + 3).splitters], ["row"])
        g.press(*cross); g.drag(cross[0] + 5, cross[1] + 3); g.release()
        lay = self.whole(g, (0, 0, 41, 21))
        self.assertEqual((lay.panes["b"][1], lay.panes["c"][0]), (cross[1] + 3, cross[0] + 5))
        self.assertTrue(g.equal(cross[0] + 5, cross[1] + 6))  # a double-click evens it, on the one line
        self.assertEqual(lay.panes["b"][2] - 1 + lay.panes["c"][2] - 1, 40)

    def test_at_a_cross_of_four_panes_the_lines_from_both_sides_are_taken(self):
        """A 2 by 2 tile: the line between the top two and the one between the bottom two both end at the cross. A press
        there drags the long line and both of them, so all four panes follow; where one side is at its minimum both stop
        there, and the cross stays one."""
        for axis, other in (("col", "row"), ("row", "col")):
            with self.subTest(long=axis):
                g = grid({n: (5, 3) for n in "abcd"}, {"d": (0, {axis: [{other: ["a", "b"]}, {other: ["c", "d"]}]})}, shared=True)
                lay = g.layout((0, 0, 41, 21))
                (long,) = [s for s in lay.splitters if s.axis == axis]
                short = sorted((s for s in lay.splitters if s.axis == other), key=lambda s: s.rect[:2])
                first, second = short
                # (a "row" splitter is a vertical line between panes side by side, a "col" one a horizontal line)
                cross = (first.rect[0], first.rect[1] + first.rect[3]) if other == "row" else (first.rect[0] + first.rect[2], first.rect[1])
                self.assertIn(cross, [(x, y) for x in range(long.rect[0], long.rect[0] + long.rect[2])
                                      for y in range(long.rect[1], long.rect[1] + long.rect[3])])
                self.assertEqual(g.hit(*cross).splitters, (long, first, second) if axis == "row" else (first, second, long))
                g.press(*cross); g.drag(cross[0] + 3, cross[1] + 2)
                now = g.layout((0, 0, 41, 21))
                self.assertEqual(now.panes["d"][:2], (cross[0] + 3, cross[1] + 2))
                self.assertEqual(sum(cross[k] + (3, 2)[k] == r[k] for r in now.panes.values() for k in (0, 1)), 4)
                g.cancel()
                self.assertEqual(g.layout((0, 0, 41, 21)).panes, lay.panes)
                g.panes["c"] = (lay.panes["c"][2] - 1, lay.panes["c"][3] - 1)     # (c can give one cell each way)
                g.press(*cross); g.drag(cross[0] - 9, cross[1] - 9)
                now = g.layout((0, 0, 41, 21)).panes
                i = 1 if axis == "row" else 0                                    # across the short lines
                self.assertEqual(now["b"][i], now["d"][i])
                self.assertEqual(now["d"][i], cross[i] - 1)

    def test_the_windows_own_right_and_bottom_border_hit_the_pane_they_bound(self):
        g = grid({n: (5, 3) for n in "abc"}, {"d": (0, {"col": ["a", {"row": ["b", "c"]}]})}, shared=True)
        lay = g.layout((2, 1, 41, 21))
        a, b, c = (lay.panes[n] for n in "abc")
        self.assertEqual(g.hit(42, 4).pane, "a")                       # the right border, beside a
        self.assertEqual((g.hit(2, 21).pane, g.hit(42, 21).pane), ("b", "c"))   # the bottom border, its corners too
        self.assertEqual(g.hit(c[0], 15).pane, "c")                    # the line between b and c: the pane right of it
        h = g.hit(10, b[1])                                           # the line under a: the pane under it, its title
        self.assertEqual((h.pane, h.title, [s.axis for s in h.splitters]), ("b", True, ["col"]))
        self.assertEqual((g.hit(10, 1).pane, g.hit(10, 1).title, g.hit(10, 1).splitters), ("a", True, ()))
        self.assertIsNone(g.hit(43, 4)); self.assertIsNone(g.hit(10, 22)); self.assertIsNone(g.hit(1, 4))

    def test_a_collapsed_shared_pane_is_its_label_line_and_a_strip_three_wide(self):
        g = grid({n: (5, 3) for n in "abc"}, {"d": (0, {"col": ["a", "b", "c"]})}, shared=True)
        g.collapse("b"); g.collapse("c")
        lay = self.whole(g, (0, 0, 40, 20))
        self.assertEqual((lay.panes["b"][3], lay.panes["c"]), (2, (0, 18, 40, 2)))   # its label line, the line under it
        self.assertEqual(lay.panes["b"][1] + 1, lay.panes["c"][1])
        g = three()
        g = grid(g.panes, g.defaults, shared=True)
        g.collapse("b")
        lay = self.whole(g, (0, 0, 43, 9))
        self.assertEqual(lay.panes["b"][2:], (3, 9))                   # its two lines and the column between them
        self.assertEqual((lay.panes["a"][0] + lay.panes["a"][2] - 1, lay.panes["c"][0]), (lay.panes["b"][0], lay.panes["b"][0] + 2))
        self.assertEqual([(s.before, s.after) for s in lay.splitters], [(("a",), ("c",))] * 2)
        g.collapse("a"); g.collapse("c")                               # the last expanded one stays
        self.assertEqual(g.collapsed, {"a", "b"})

    def test_area_keeps_cells_so_wide_starts_at_110_and_tiles_keep_their_columns(self):
        defaults = {"narrow": (0, {"col": ["a", "b"]}), "wide": (110, {"row": ["a", "b"]})}
        g = grid({"a": (20, 3), "b": (20, 3)}, defaults, shared=True)
        for w, want in ((109, "narrow"), (110, "wide")):
            g.layout((0, 0, w, 30))
            self.assertEqual((g.area[2], g.default_name()), (w, want))
        for n in (1, 3, 5, 7, 12):
            for w in range(20, 251, 7):
                for h in (10, 23, 45):
                    flat, one = boxes(n), boxes(n)
                    one = p.Grid(one.panes, one.defaults, shared=True)
                    self.assertEqual(flat.tile(dict(reversed(flat.panes.items())), (0, 0, w, h)),
                                     one.tile(dict(reversed(one.panes.items())), (0, 0, w, h)), (n, w, h))
                    top = lambda lay: sum(r[1] == 0 for r in lay.panes.values())     # the columns of the first row
                    self.assertEqual(top(flat.layout((0, 0, w, h))), top(self.whole(one, (0, 0, w, h))), (n, w, h))

    def test_zone_bands_and_the_middle_floats(self):
        g = two(shared=True)
        g.layout((0, 0, 61, 21))                                       # a (0, 0, 31, 21), b (30, 0, 31, 21)
        band = lambda x, y: g.zone(x, y, "a", band=True)
        self.assertEqual([band(x, y) for x, y in ((0, 9), (1, 9), (59, 9), (60, 9), (40, 0), (40, 20))],
                         [(None, "left"), (None, "left"), (None, "right"), (None, "right"), (None, "top"), (None, "bottom")])
        self.assertEqual([band(x, y) for x, y in ((30, 10), (35, 10), (36, 10), (55, 10), (54, 10), (45, 2), (45, 3), (45, 18), (45, 17))],
                         [("b", "left"), ("b", "left"), None, ("b", "right"), None, ("b", "top"), None, ("b", "bottom"), None])
        self.assertEqual((band(10, 10), band(61, 5), band(45, 10)), (None, None, None))   # itself, outside, the middle
        self.assertEqual(g.zone(45, 10, "a"), ("b", "left"))           # without bands: the nearest side, as before
        g.layout((0, 0, 17, 5))                                        # small: at least 2 columns and 1 row
        self.assertEqual([band(x, 2) for x in range(8, 17)], [("b", "left"), ("b", "left"), None, None, None, None, None,
                                                               (None, "right"), (None, "right")])   # the grid's edge first
        big = two(shared=True); big.layout((0, 0, 201, 61))
        self.assertEqual([big.zone(x, 30, "a", band=True) for x in (100, 105, 106)], [("b", "left"), ("b", "left"), None])  # at most 6
        self.assertEqual([big.zone(150, y, "a", band=True) for y in (1, 2, 3)], [("b", "top"), ("b", "top"), None])        # at most 3

    def test_insert_a_subtree_beside_a_pane_and_at_an_edge(self):
        sub = p.build({"col": [("h", 1), ("m", 3)]})
        mins = {"h": (10, 4), "m": (10, 4)}
        g = two(shared=True); g.layout((0, 0, 81, 41))
        self.assertTrue(g.insert(sub, mins, "b", "right"))
        self.assertEqual(p.shape(g.root), ("row", ["a", "b", ("col", ["h", "m"])]))
        lay = self.whole(g, (0, 0, 81, 41))
        self.assertAlmostEqual((lay.panes["m"][3] - 1) / (lay.panes["h"][3] - 1), 3, delta=.2)     # its own weights kept
        self.assertEqual(lay.panes["h"][0] + lay.panes["h"][2], 81)
        self.assertEqual((list(g.panes)[:2], g.order[-2:]), (["m", "h"], ["h", "m"]))            # first to give way
        g = two(shared=True); g.layout((0, 0, 81, 41)); g.maximize("a")
        self.assertTrue(g.insert(sub, mins, None, "bottom") and g.max is None)
        self.assertEqual(p.shape(g.root), ("col", [("row", ["a", "b"]), "h", "m"]))
        self.whole(g, (0, 0, 81, 41))
        g = two(); g.layout((0, 0, 80, 40))                            # plain mode too
        self.assertTrue(g.insert(p.Node("x"), {"x": (5, 3)}, "a", "top"))
        self.assertEqual(p.shape(g.root), ("row", [("col", ["x", "a"]), "b"]))
        for args in ((p.Node("a"), {"a": (5, 3)}, None, "left"), (sub, {"h": (5, 3)}, None, "left"),
                     (sub, mins, "nobody", "left"), (sub, mins, "a", "middle"), (p.build({"row": ["q", "q"]}), {"q": (5, 3)}, None, "left")):
            g = two(shared=True); g.layout((0, 0, 81, 41)); was = (g.to_json(), dict(g.panes), list(g.order))
            self.assertFalse(g.insert(*args))
            self.assertEqual((g.to_json(), g.panes, g.order), was)
        g = two(shared=True); g.layout((0, 0, 81, 41)); g.close("b")
        self.assertFalse(g.insert(sub, mins, "b", "left"))             # not beside a closed one
        g = two(shared=True); g.layout((0, 0, 81, 8)); was = (g.to_json(), dict(g.panes), list(g.order))
        self.assertFalse(g.insert(sub, mins, "b", "bottom"))           # 3 + 3 + 2 rows of grid units do not fit in 7
        self.assertEqual((g.to_json(), g.panes, g.order, g.layout(g.area).hidden), (*was, []))

    def test_preview_insert_changes_nothing(self):
        sub, mins = p.build({"row": ["h", "m"]}), {"h": (10, 4), "m": (10, 4)}
        for shared in (False, True):
            g = grid(shared=shared); g.layout((0, 0, 120, 40)); g.grow("list", "row", 3)
            was, lay = (json.dumps(g.to_json()), dict(g.panes), list(g.order), dict(g.hints)), g.layout(g.area)
            want = g.preview_insert(sub, mins, "details", "bottom")
            self.assertEqual((json.dumps(g.to_json()), g.panes, g.order, g.hints), was)
            self.assertEqual(g.layout(g.area), lay)
            self.assertEqual(set(want), {"h", "m"})
            self.assertTrue(g.insert(sub, mins, "details", "bottom"))
            self.assertEqual({n: g.layout(g.area).panes[n] for n in "hm"}, want)
            g = grid(shared=shared); g.layout((0, 0, 120, 11))
            self.assertIsNone(g.preview_insert(sub, mins, "details", "bottom"))

    def test_joints_masks_for_tees_crossings_and_hanging_lines(self):
        g = two(shared=True)
        got = draw(g.layout((0, 0, 41, 10)).panes.values())
        self.assertEqual([got.get(c) for c in ((0, 0), (20, 0), (40, 0), (20, 5), (0, 9), (20, 9), (40, 9), (5, 0), (5, 5))],
                         ["╭", "┬", "╮", "│", "╰", "┴", "╯", "─", None])
        g = grid({n: (5, 3) for n in "abc"}, {"d": (0, {"col": ["a", {"row": ["b", "c"]}]})}, shared=True)
        lay = g.layout((0, 0, 41, 21))
        got, y, x = draw(lay.panes.values()), lay.panes["b"][1], lay.panes["c"][0]
        self.assertEqual((got[0, y], got[x, y], got[40, y], got[x, 20]), ("├", "┬", "┤", "┴"))
        g = grid({n: (5, 3) for n in "abcd"}, {"d": (0, {"row": [{"col": ["a", "c"]}, {"col": ["b", "d"]}]})}, shared=True)
        lay = g.layout((0, 0, 41, 21))
        self.assertEqual(lay.panes["c"][1], lay.panes["d"][1])
        self.assertEqual(draw(lay.panes.values())[lay.panes["b"][0], lay.panes["c"][1]], "┼")
        hang = draw([(0, 0, 41, 10)], [(0, 1, 41)])                    # a label line under the title line
        self.assertEqual((hang[0, 1], hang[40, 1], hang[9, 1], hang[0, 0]), ("├", "┤", "─", "╭"))
        self.assertEqual(p.joints([(3, 3, 1, 1), (0, 0, 0, 5)]), {(3, 3): 0})
        self.assertEqual({p.glyph(m, BOXES) for m in range(16) if p.glyph(m, BOXES)}, set(BOXES.values()))
        self.assertIsNone(p.glyph(0, BOXES))
        self.assertEqual(p.glyph(p.N | p.E | p.S | p.W, {"row_cross": "+"}), "+")

    def test_joints_leave_nothing_where_a_pane_gave_way_or_one_is_maximized(self):
        g = three(); g = grid(g.panes, g.defaults, shared=True)
        tees = lambda lay: sorted(c for c, m in p.joints(lay.panes.values()).items() if bin(m).count("1") > 2)
        lay = g.layout((0, 0, 13, 9))                                  # 4 + 4 + 4 units: all three
        self.assertEqual((len(lay.panes), len(tees(lay))), (3, 4))
        lay = g.layout((0, 0, 12, 9))                                  # one gives way: one line, two tees
        self.assertEqual((len(lay.panes), lay.hidden, len(tees(lay))), (2, ["a"], 2))
        g.maximize("b")
        lay = g.layout((0, 0, 40, 9))
        self.assertEqual((tees(lay), len(p.joints(lay.panes.values()))), ([], 2 * 40 + 2 * 7))
        g.restore(); g.close("c")
        self.assertEqual(len(tees(g.layout((0, 0, 40, 9)))), 2)

    def test_shared_and_plain_json_are_the_same(self):
        ops = lambda g: (g.layout((0, 0, 120, 40)), g.dock("text", "tree", "right"), g.grow("list", "col", 2),
                         g.collapse("details"), g.close("tree"), g.layout((0, 0, 80, 30)), g.dock("tree", None, "left"))
        flat, one = grid(), grid(shared=True)
        ops(flat); ops(one)
        form = lambda d: {k: v for k, v in d.items() if k != "trees"} | {"trees": {k: p.shape(p.build(spec(v))) for k, v in d["trees"].items()}}
        spec = lambda t: t["pane"] if "pane" in t else {a: [spec(k) for k in t[a]] for a in ("row", "col") if a in t}
        self.assertEqual(form(flat.to_json()), form(one.to_json()))   # the same form (a grow's weights are by its cells)
        for a, b in ((flat, grid(shared=True)), (one, grid())):        # and each loads the other's, unchanged
            b.from_json(json.loads(json.dumps(a.to_json())))
            self.assertEqual(b.to_json(), a.to_json())
            self.whole(b, (0, 0, 80, 30))

    def test_a_grid_at_an_offset_hits_drags_zones_and_previews(self):
        for shared in (False, True):
            with self.subTest(shared=shared):
                g = two(shared=shared)
                at = g.layout((7, 3, 61, 20))
                self.assertEqual(at, self.whole(g, (7, 3, 61, 20)))
                origin = two(shared=shared).layout((0, 0, 61, 20))
                self.assertEqual(at.panes, {n: (x + 7, y + 3, w, h) for n, (x, y, w, h) in origin.panes.items()})
                (s,) = at.splitters
                self.assertEqual((g.hit(7, 3).pane, g.hit(67, 22).pane, g.hit(6, 3), g.hit(7, 2)), ("a", "b", None, None))
                self.assertEqual(g.hit(s.rect[0], 10).splitters, (s,))
                self.assertTrue(g.press(s.rect[0], 10)); g.drag(s.rect[0] - 6, 10); g.release()
                self.assertEqual(self.whole(g, (7, 3, 61, 20)).panes["a"][2], at.panes["a"][2] - 6)
                self.assertEqual([g.zone(x, y, "a", band=b) for x, y, b in ((7, 10, False), (67, 10, False), (30, 3, True), (30, 22, True), (8, 10, True))],
                                 [(None, "left"), (None, "right"), (None, "top"), (None, "bottom"), (None, "left")])
                self.assertEqual((g.zone(6, 10, "a"), g.zone(30, 23, "a")), (None, None))
                rect = g.preview("b", "a", "bottom")
                self.assertTrue(rect[0] >= 7 and rect[1] >= 3 and rect[0] + rect[2] <= 68 and rect[1] + rect[3] <= 23, rect)
                self.assertTrue(g.dock("b", "a", "bottom"))
                self.assertEqual(self.whole(g, (7, 3, 61, 20)).panes["b"], rect)

    def test_renamed_keeps_the_split(self):
        old = grid({"zoom:list": (20, 4), "zoom:detail": (20, 3)}, {"d": (0, {"col": [("zoom:list", 2), "zoom:detail"]})})
        old.layout((0, 0, 100, 40)); old.grow("zoom:list", "col", 5); old.collapse("zoom:detail"); old.expand("zoom:detail")
        old.dock("zoom:detail", "zoom:list", "right"); old.collapse("zoom:detail")
        data = old.to_json()
        frozen = json.dumps(data)
        moved = p.renamed(data, {"zoom:list": "list", "zoom:detail": "detail"})
        self.assertEqual(json.dumps(data), frozen)                     # the data given is not changed
        self.assertNotIn("zoom:", json.dumps(moved))
        new = grid({"list": (20, 4), "detail": (20, 3)}, {"d": (0, {"col": [("list", 2), "detail"]})})
        new.from_json(moved)
        self.assertEqual({k.replace("zoom:", ""): v for k, v in old.layout((0, 0, 100, 40)).panes.items()},
                         new.layout((0, 0, 100, 40)).panes)
        self.assertEqual((new.collapsed, p.shape(new.root)), ({"detail"}, ("row", ["list", "detail"])))
        self.assertEqual((p.renamed(None, {"a": "b"}), p.renamed({"max": "a", "x": "a"}, {"a": "b"})), (None, {"max": "b", "x": "a"}))
        self.assertEqual(p.renamed({"tree": {"pane": "a"}, "trees": {"a": {"row": [{"pane": "a"}]}}}, {"a": "b"}),
                         {"tree": {"pane": "b"}, "trees": {"a": {"row": [{"pane": "b"}]}}})       # a layout's name stays

    def test_need_is_the_least_room_that_shows_what_is_drawn(self):
        for shared, want in ((False, (10, 3)), (True, (9, 3))):
            g = two(shared=shared)
            self.assertEqual(g.need(), want)
            self.assertEqual(g.layout((0, 0, *want)).hidden, [])
            self.assertEqual(len(g.layout((0, 0, want[0] - 1, want[1])).hidden), 1)
            g.maximize("a")
            self.assertEqual(g.need(), (5, 3))                         # maximized: that one alone
        g = grid(shared=True)                                            # what gave way already is not asked for
        hidden = g.layout((0, 0, 30, 9)).hidden
        self.assertTrue(hidden)
        self.assertEqual(g.layout((0, 0, *g.need())).hidden, hidden)


class Play(Check):
    def step(self, g, rnd):
        names, op = list(g.panes), rnd.randrange(16)
        n = rnd.choice(names)
        x0, y0, w, h = g.area
        if op <= 3:                                                      # a drag of a splitter, kept or cancelled
            lay = g.layout(g.area)
            held_ok = [s for s in lay.splitters if s.rect[2] > 0 and s.rect[3] > 0]
            if held_ok:
                s = rnd.choice(held_ok)
                x, y = rnd.randrange(s.rect[0], s.rect[0] + s.rect[2]), rnd.randrange(s.rect[1], s.rect[1] + s.rect[3])
                before = g.to_json()
                held = g.hit(x, y).splitters
                self.assertTrue(g.press(x, y))
                was = lay.panes
                for _ in range(rnd.randrange(1, 5)):
                    g.drag(rnd.randrange(-3, w + 3), rnd.randrange(-3, h + 3))
                    now = self.whole(g, g.area).panes
                    for m in now:                                        # nobody else changed
                        if not any(m in t.before + t.after for t in held):   # (a collapsed one between them moves along)
                            self.assertEqual(now[m][2:] if m in g.collapsed else now[m], was[m][2:] if m in g.collapsed else was[m])
                if rnd.random() < .5:
                    g.cancel()
                    self.assertEqual(g.to_json(), before)
                    self.assertEqual(g.layout(g.area), lay)
                g.release()
        elif op == 4:
            g.grow(n, rnd.choice(("row", "col")), rnd.randrange(-9, 10))
        elif op <= 6:
            t = rnd.choice([*names, None])
            side = rnd.choice(list(p.SIDES))
            want, before = g.preview(n, t, side), g.to_json()
            hidden = set(g.layout(g.area).hidden) if g.max is None else None
            if g.dock(n, t, side):
                lay = self.whole(g, g.area)
                self.assertEqual(lay.panes[n], want)
                self.assertTrue(hidden is None or set(lay.hidden) <= hidden)
            else:
                self.assertEqual((want, g.to_json()), (None, before))
        elif op == 7:
            rnd.choice((g.close, g.open))(n)
        elif op == 8:
            rnd.choice((g.collapse, g.expand))(n)
        elif op == 9:
            g.maximize(n) if rnd.random() < .3 else g.restore()
        elif op == 10:
            g.layout((rnd.randrange(3), rnd.randrange(3), rnd.randrange(20, 251), rnd.randrange(6, 81)))
        elif op == 11:
            g.even(n, rnd.choice(("row", "col"))) if rnd.random() < .5 else g.equal(x0 + rnd.randrange(w), y0 + rnd.randrange(h))
        elif op == 12:
            if rnd.random() < .1:
                g.reset(all=rnd.random() < .5)
        elif op == 13:
            g.add(f"n{rnd.randrange(6)}", (rnd.randrange(4, 20), rnd.randrange(2, 5)), *rnd.choice(((), (n, rnd.choice(list(p.SIDES))))))
            self.whole(g, g.area)
        elif op == 14:
            lay, moved, closed, mx, shut = g.layout(g.area), g.root is not None, set(g.closed), g.max, set(g.collapsed)
            least = g.panes[n]
            if g.remove(n):
                self.assertEqual(n in g.tree().names(), False)
                self.whole(g, g.area)
                if rnd.random() < .5:
                    # (the last expanded one gone, the one left was expanded: not where it was)
                    same = not (g.closed ^ closed) - {n} and mx is None and g.collapsed == shut - {n}
                    g.add(n, least)
                    if same and moved and not lay.hidden:                    # exactly where it was
                        self.assertEqual(g.layout(g.area), lay)
        elif op == 15 and g.defaults.get("grid", (0, 1))[1] is p.TILE:
            panes = {f"n{k}": (rnd.randrange(4, 20), rnd.randrange(2, 5)) for k in rnd.sample(range(30), rnd.randrange(1, 25))}
            panes.update({m: g.panes[m] for m in rnd.sample(names, rnd.randrange(len(names) + 1))})
            k = g.tile(panes)
            self.assertTrue(1 <= k <= len(panes) and g.order == list(panes)[:k] and set(g.panes) == set(g.order))
            lay = self.whole(g, g.area)
            self.assertTrue(k == 1 or not lay.hidden, (k, lay))

    def test_random_play(self):
        sets = [(PANES, DEFAULTS, ("text",)),
                ({f"p{n}": (6 + n, 3) for n in range(8)},
                 {"d": (0, {"col": [{"row": ["p0", "p1", ("p2", 3)]}, {"row": [{"col": ["p3", "p4"]}, "p5"]}, "p6"]})}, ()),
                ({f"b{n}": (12, 4) for n in range(5)}, {"grid": (0, p.TILE)}, ("b1",))]
        for seed in range(60):
            rnd = random.Random(seed)
            panes, defaults, closed = sets[seed % 3]
            shared = seed >= 30                  # the same play in shared mode
            g = p.Grid(panes, defaults, closed, shared=shared)
            g.layout((0, 0, rnd.randrange(20, 251), rnd.randrange(6, 81)))
            for n in range(130):
                with self.subTest(seed=seed, n=n):
                    self.step(g, rnd)
                    lay = self.whole(g, g.area)
                    self.assertTrue(g.open_panes() and set(g.open_panes()) - g.collapsed)
                    h = p.Grid(g.panes, defaults, closed, shared=shared)
                    h.order, h.hints = list(g.order), dict(g.hints)
                    h.layout(g.area)
                    data = g.to_json()
                    h.from_json(json.loads(json.dumps(data)))
                    self.assertEqual(h.to_json(), data)
                    self.assertEqual(h.layout(g.area), lay)


if __name__ == "__main__":
    unittest.main()
