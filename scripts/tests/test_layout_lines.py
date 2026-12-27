"""The line between two windows resizes both, in every layout: the layouts bar's, and window mode's tile, columns and
rows; whichever window is in front, wherever on the line the press is, for every kind of window. Only a window's name on
the line (or a part's label) moves it, and its buttons act. (The line under a window is the title line of the one below:
a drag on it took that window out of its place.)"""
import itertools, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from spyrig import windows
from test_frame import down
from test_mouse import draw, press, release
from test_process_windows import proc_dash
from test_shared_borders import cells, hit_at

ARRANGED = {"tile": "t", "columns": "v", "rows": "o"}


def kinds(dash):
    """One window of every kind that takes a place of its own, open and undocked: their ids."""
    dash.sidebar = True
    draw(dash)
    a1, b2 = dash.open_proc("a1"), dash.open_proc("b2")
    draw(dash)
    dash.desk().undock("tree", [5, 5, 80, 20])
    dash.focus_pane(f"{b2}/list")
    dash.key("enter")                                       # b2's details, out
    dash.sel = "a2"
    dash.tear_off("build" if "build" in dash.order else dash.order[1], ("float",), [3, 3, 60, 12], dash.pane_undo())
    box = next(p for p in dash.part_windows() if p.startswith("session/"))
    dash.open_dialog("settings")
    draw(dash)
    return ["tree", b2, f"{b2}/detail", box, a1, "settings"]


def placed(dash):
    return {w.on: w for w in dash.desk().view if w.dock and not w.max}


def lines_between(dash):
    """The lines two placed windows share: (axis, the cell across, first and last cell along, the one before, after)."""
    out = []
    for a, b in itertools.permutations(placed(dash).values(), 2):
        (ax, ay, aw, ah), (bx, by, bw, bh) = a.base, b.base
        if ax + aw == bx and (lo := max(ay, by)) < (hi := min(ay + ah, by + bh)):
            out.append(("x", bx, lo, hi - 1, a.on, b.on))
        if ay + ah == by and (lo := max(ax, bx)) < (hi := min(ax + aw, bx + bw)):
            out.append(("y", by, lo, hi - 1, a.on, b.on))
    return out


class EveryLayout(unittest.TestCase):
    W, H, TURNS = 160, 45, range(6)

    def layouts(self, turns):
        """(name, a dashboard with that many of the windows placed so), the kinds turned round so that each kind is
        in turn before and after a line."""
        for i, zones in enumerate(windows.LAYOUTS):
            for turn in turns:
                dash = proc_dash()
                ids = kinds(dash)
                ids = ids[turn:] + ids[:turn]
                desk = dash.desk()
                for wid, zone in zip(ids, zones):
                    desk.snap(desk.win_of(wid), zone)
                for wid in ids[:len(zones)]:
                    desk.raise_(wid)
                dash.after_desk()
                draw(dash, self.W, self.H)
                yield f"layout {i} {ids[:len(zones)]}", dash
        for name, key in ARRANGED.items():
            dash = proc_dash()
            for wid in kinds(dash)[2:4] + ["settings"]:      # (four left: room for the lines to move)
                dash.desk().command("m", wid)
            draw(dash, self.W, self.H)
            dash.key("W"); dash.key(key); dash.key("esc")
            while dash.__dict__.get("winmode"):
                dash.key("esc")
            draw(dash, self.W, self.H)
            yield name, dash

    def try_line(self, dash, line, at, by):
        """A press on cell `at` along the line, pulled `by` cells across it, looked at, and taken back by Esc."""
        axis, across, _lo, _hi, a, b = line
        top = dash._ws[0]
        x, y = (across, top + at) if axis == "x" else (at, top + across)
        lines = draw(dash, self.W, self.H)
        hit = hit_at(lines, x, y)
        if "name" in hit or "label" in hit or "bar" in hit or (hit.get("hit") or ("",))[0] in ("pane", "pclose", "win"):
            return None
        g = dash.desk().hit(x, y - top)
        if g is None or g[1] in ("min", "max", "close"):
            return None
        if g[0].on not in (a, b):
            return None                                     # (a floating window over it there, or a crossing's third)
        was = {k: (w.state, tuple(w.rect)) for k, w in placed(dash).items()}
        down(dash, lines, x, y)
        i = 0 if axis == "x" else 1
        dx, dy = (by, 0) if axis == "x" else (0, by)
        for part in (1, 2):
            release(dash, x + dx * part // 2, y + dy * part // 2, kind="drag")
        now = {k: (w.state, tuple(w.rect)) for k, w in placed(dash).items()}
        dash.key("esc")
        draw(dash, self.W, self.H)
        self.assertLessEqual(set(was), set(now), f"{line} at {at}: a window came off")
        moved = now[b][1][i] - was[b][1][i], now[a][1][i + 2] - was[a][1][i + 2]
        least = (windows.MIN_W, windows.MIN_H)[i] + 2 + abs(by)
        if min(v[1][i + 2] for v in was.values()) > least:
            self.assertEqual(moved, (by, by), f"{line} at {at}: {was} -> {now}")
        else:                                               # (a window at its least size: as far as there is room)
            self.assertEqual(moved[0], moved[1], f"{line} at {at}: {was} -> {now}")
        back = {k: (w.state, tuple(w.rect)) for k, w in placed(dash).items()}
        self.assertEqual(back, was, "Esc")
        return True

    def every_line(self, dash, step):
        tried = 0
        for front in list(placed(dash)):
            dash.focus_pane(front)
            draw(dash, self.W, self.H)
            for line in lines_between(dash):
                if front not in line[4:]:
                    continue
                lo, hi = line[2], line[3]
                for at in sorted({lo, hi, *range(lo + 1, hi, step)}):
                    for by in (-2, 2):
                        tried += self.try_line(dash, line, at, by) or 0
        return tried

    def test_every_line_of_every_layout_resizes_the_windows_beside_it(self):
        for name, dash in self.layouts(self.TURNS):
            with self.subTest(layout=name):
                self.assertTrue(lines_between(dash), "no line")
                self.assertGreater(self.every_line(dash, 29), 3)

    def test_all_along_the_line_between_two_halves(self):
        for turn in (0, 2, 4):
            dash = proc_dash()
            ids = kinds(dash)
            ids = ids[turn:] + ids[:turn]
            desk = dash.desk()
            for wid, zone in zip(ids, (windows.TOP, windows.BOTTOM)):
                desk.snap(desk.win_of(wid), zone)
            dash.after_desk()
            draw(dash, self.W, self.H)
            with self.subTest(windows=ids[:2]):
                self.assertGreater(self.every_line(dash, 2), 30)

    def test_a_joint_moves_every_window_round_it_both_ways(self):
        """Four corners and the four T joints, whichever window is in front."""
        tl, tr, bl, br = windows.TL, windows.TR, windows.BL, windows.BR
        for zones in ([tl, tr, bl, br], [windows.LEFT, tr, br], [tl, bl, windows.RIGHT], [windows.TOP, bl, br], [tl, tr, windows.BOTTOM]):
            for front in range(len(zones)):
                dash = proc_dash()
                ids = kinds(dash)[:len(zones)]
                desk = dash.desk()
                for w in [w for w in desk.view if w.state == "float" and w.on not in ids]:
                    desk.command("m", w.on)
                for wid, zone in zip(ids, zones):
                    desk.snap(desk.win_of(wid), zone)
                desk.raise_(ids[front]); dash.after_desk()
                lines = draw(dash, self.W, self.H)
                was = {i: tuple(desk.win_of(i).base) for i in ids}
                jx, jy = next(r[0] for r in was.values() if r[0]), next(r[1] for r in was.values() if r[1])
                y = dash._ws[0] + jy
                down(dash, lines, jx, y)
                for k in (1, 3):
                    release(dash, jx - k, y - k, kind="drag")
                release(dash, jx - 3, y - 3)
                draw(dash, self.W, self.H)
                for i in ids:
                    x, t, w, h = was[i]
                    want = [v - 3 if v in at else v for v, at in ((x, (jx,)), (t, (jy,)), (x + w, (jx,)), (t + h, (jy,)))]
                    nx, nt, nw, nh = desk.win_of(i).base
                    with self.subTest(zones=zones, front=ids[front], window=i):
                        self.assertEqual((desk.win_of(i).state, [nx, nt, nx + nw, nt + nh]), ("dock", want))

    def test_a_name_over_a_joint_leaves_it_the_joint_s(self):
        """The joint's cell drags both lines though the lower window's name is drawn over it; the cell beside it is
        the name's, and no line moves."""
        for off, up in ((0, -4), (1, 0)):
            dash = proc_dash()
            dash.sidebar = True
            draw(dash)
            a1 = dash.open_proc("a1")
            desk = dash.desk()
            desk.snap(desk.win_of(dash.DOC), windows.TOP); desk.snap(desk.win_of(a1), windows.BOTTOM)
            dash.after_desk()
            draw(dash)
            tree = desk.member_rects["tree"]
            down(dash, draw(dash), tree[2] - 1, dash._ws[0] + 3)                 # the tree's line over to the name
            for x in (30, 26):
                release(dash, x, dash._ws[0] + 3, kind="drag")
            release(dash, 26, dash._ws[0] + 3)
            lines = draw(dash)
            x, y = desk.member_rects["tree"][2] - 1, desk.win_of(a1).rect[1]
            with self.subTest(off=off):
                self.assertTrue({"name", "label"} & set(hit_at(lines, x + off, dash._ws[0] + y)))
                down(dash, lines, x + off, dash._ws[0] + y)
                release(dash, x + off + 4, dash._ws[0] + y - 4, kind="drag")
                draw(dash)
                self.assertEqual(desk.win_of(a1).rect[1] - y, up)
                self.assertEqual(desk.member_rects["tree"][2] - 1, x + (0 if off else 4))

    # a joint of two kinds of line: one between windows (or between windows docked together) and one inside a window
    def mixed(self):
        """(name, a dashboard, the axis of the outer line) with an inner line of each kind ending on an outer line."""
        T, B, L, R = windows.TOP, windows.BOTTOM, windows.LEFT, windows.RIGHT

        def tree_over(dash, a1, zones=(T, B)):              # the docked tree beside the boxes, a process under them
            for wid, zone in zip((dash.DOC, a1), zones):
                dash.desk().snap(dash.desk().win_of(wid), zone)

        def no_tree(dash):                                  # the boxes' own lines
            dash.desk().undock("tree", [5, 5, 60, 12])
            dash.desk().command("m", "tree")

        def boxes_over(dash, a1):
            no_tree(dash)
            tree_over(dash, a1)

        def boxes_above(dash, a1):
            no_tree(dash)
            dash.desk().dock(a1, "session", "session", "bottom")

        def both(dash, a1):                                 # an inner line from above and one from below, at one cell
            b2 = dash.open_proc("b2")
            draw(dash, self.W, self.H)
            tree_over(dash, a1)
            dash.desk().dock(b2, a1, a1, "left")
            draw(dash, self.W, self.H)
            g, x = dash.desk().groups[dash.desk().host_of(b2) or b2], dash.desk().member_rects["session"][0]
            r = dash.desk().member_rects[a1]
            g.press(r[0], r[1] + 3); g.drag(x, r[1] + 3); g.release()

        yield "tree over a process", tree_over, "y"
        yield "a process over the tree", lambda dash, a1: tree_over(dash, a1, (B, T)), "y"
        yield "boxes over a process", boxes_over, "y"
        yield "a process beside the session", lambda dash, a1: tree_over(dash, a1, (R, L)), "x"
        yield "the session beside a process", lambda dash, a1: tree_over(dash, a1, (L, R)), "x"
        yield "a process docked under the boxes", boxes_above, "y"
        yield "a process docked right of the boxes", lambda dash, a1: dash.desk().dock(a1, "session", "session", "right"), "x"
        yield "lines from above and below", both, "y"

    def state(self, dash):
        """Every line inside a window: {(its window, its split, its axis): its place across}; and every window's rect."""
        draw(dash, self.W, self.H)
        desk, lines = dash.desk(), {}
        grids = {("group", h): g for h, g in desk.groups.items()}
        for m in [w.on for w in desk.view if not w.docked] + list(desk.member_rects):
            if dash.has_parts(m) and (g := dash.grid_of(m)) is not None:
                grids["parts", m] = g
        for key, g in grids.items():
            for s in g.layout(g.area).splitters:
                lines[(*key, s.path, s.i, s.axis)] = (s.rect, g.area)
        return lines, {w.on: tuple(w.rect) for w in desk.view}, dict(desk.member_rects)

    def ends(self, state, axis, dash):
        """The cells where an inner line across `axis` ends on an outer line: {(x, y): its keys}."""
        lines, wins, members = state
        out = {}
        for key, ((x, y, w, h), _area) in lines.items():
            if key[-1] != ("row" if axis == "y" else "col"):
                continue
            for at in ((x, y - 1), (x, y + h)) if axis == "y" else ((x - 1, y), (x + w, y)):
                i = 0 if axis == "x" else 1
                rects = [r for r in (*wins.values(), *members.values()) if r[0] <= at[0] < r[0] + r[2] and r[1] <= at[1] < r[1] + r[3]]
                if any(r[i] == at[i] for r in rects) and any(r[i] + r[i + 2] - 1 == at[i] for r in rects):
                    out.setdefault(at, []).append(key)
        return out

    def test_a_joint_of_two_kinds_of_line_moves_both_ways(self):
        every = 0
        for name, make, axis in self.mixed():
            for front in ("a1", "main"):
                def fresh():
                    dash = proc_dash()
                    dash.sidebar = True
                    draw(dash, self.W, self.H)
                    for nid in [n for n in dash.order if n not in ("main", "b2")]:   # (room for the lines to move)
                        dash.close_pane(nid)
                    a1 = dash.open_proc("a1")
                    draw(dash, self.W, self.H)
                    make(dash, a1)
                    dash.after_desk()
                    dash.focus_pane(a1 if front == "a1" else front)
                    return dash, self.state(dash)
                dash, was = fresh()
                tried = 0
                for (x, y), keys in self.ends(was, axis, dash).items():
                    if (g := dash.desk().hit(x, y)) is None or g[1] in ("min", "max", "close"):
                        continue
                    if g[1] == "in" and g[0] is not dash.keys_win():   # (inside a window without the keys: to the front)
                        continue
                    for by, end in (((2, 2), "undo"), ((-2, -2), "esc"), ((2, -2), "undo")):
                        if self.room(dash, x, y, by):
                            with self.subTest(layout=name, front=front, at=(x, y), by=by, end=end):
                                self.pull_joint(*fresh(), keys, x, y, by, axis, end)
                            tried += 1
                if self.W >= 160:
                    with self.subTest(layout=name, front=front):
                        self.assertGreater(tried, 0, "no joint")
                every += tried
        self.assertGreater(every, 10)

    def room(self, dash, x, y, by):
        """Whether every window and pane at a cell's lines can give what a pull by `by` takes."""
        desk = dash.desk()
        rects = [*dash._rects.items(), *desk.member_rects.items(), *((w.on, w.rect) for w in desk.view)]
        for n, r in rects:
            own = desk.mins.get(n, (0, 0))
            for i, (at, least) in enumerate(((x, max(own[0], windows.MIN_W) + 1), (y, max(own[1], windows.MIN_H) + 1))):
                edge = r[i] if by[i] > 0 else r[i] + r[i + 2] - 1
                if edge == at and r[i + 2] - abs(by[i]) < least:
                    return False
        return True

    def pull_joint(self, dash, was, keys, x, y, by, axis, end):
        """The joint at (x, y) pulled `by` cells: the inner lines `keys` and the line they end on follow, and one Esc, or
        one undo after it was let go, puts everything back."""
        top, i = dash._ws[0], 0 if axis == "y" else 1
        down(dash, draw(dash, self.W, self.H), x, y + top)
        for part in (1, 2):
            release(dash, x + by[0] * part // 2, y + top + by[1] * part // 2, kind="drag")
        now = self.state(dash)
        for key in keys:
            self.assertIn(key, now[0])
            self.assertEqual(now[0][key][0][i] - was[0][key][0][i], by[i], key)
        before, after = {**was[1], **was[2]}, {**now[1], **now[2]}
        self.assertIn(by[1 - i], [r[1 - i] - before[n][1 - i] for n, r in after.items()], "the line it ends on")
        if end == "esc":
            dash.key("esc")
        else:
            release(dash, x + by[0], y + top + by[1])
            self.assertEqual(self.state(dash), now, "let go")
            dash.key("W"); dash.key("z"); dash.key("esc")
        self.assertEqual(self.state(dash), was, end)
        self.assertFalse(dash.__dict__.get("joint"))

    def test_the_lower_window_shows_its_name_and_buttons_whichever_is_in_front(self):
        for name, dash in self.layouts(self.TURNS):
            for w in [w for w in dash.desk().view if w.state == "float"]:   # (one over the line would cover it)
                dash.desk().command("m", w.on)
            draw(dash, self.W, self.H)
            for front in list(placed(dash)):
                dash.focus_pane(front)
                lines = draw(dash, self.W, self.H)
                for axis, across, _lo, _hi, _a, b in lines_between(dash):
                    if axis == "y" and not dash.desk().win_of(b).docked:
                        x, _y, w, _h = dash.desk().win_of(b).rect
                        row = [hit_at(lines, c, dash._ws[0] + across) for c in range(x, x + w)]
                        with self.subTest(layout=name, front=front, lower=b):
                            self.assertTrue(any("name" in h for h in row))
                            if b != dash.DOC:
                                at = [c for c in range(x, x + w)
                                      if (g := dash.desk().hit(c, across)) and (g[0].on, g[1]) == (b, "close")]
                                self.assertIn("✕", "".join(cells(lines, dash._ws[0] + across)[c] for c in at))

    def test_a_floating_window_over_them_keeps_its_place(self):
        dash = proc_dash()
        ids = kinds(dash)
        desk = dash.desk()
        for wid, zone in zip(ids, (windows.TOP, windows.BOTTOM)):
            desk.snap(desk.win_of(wid), zone)
        flt = desk.win_of(ids[2])
        flt.free = [30, 24, 60, 10]
        desk.raise_(ids[1]); desk.raise_(ids[2]); desk.raise_(ids[0]); draw(dash)
        order = [w.on for w in desk.drawn()]
        self.assertLess(order.index(ids[0]), order.index(ids[1]))             # the line: the lower one's
        self.assertLess(order.index(ids[1]), order.index(ids[2]))             # and the floating one still over it

    def four(self, columns, keys, inner=False):
        """Four windows two by two in one frame, or (`inner`) four boxes of the session's window; the window with the keys."""
        dash = proc_dash()
        dash.sidebar = not inner
        draw(dash, self.W, self.H)
        desk, pane = dash.desk(), lambda n: {"pane": n, "w": 1.0}
        long, short = ("row", "col") if columns else ("col", "row")   # (side by side, each one over the other; or across)

        def split(g, name, *pairs):
            tree = {long: [{short: [pane(n) for n in two], "w": 1.0} for two in pairs], "w": 1.0}
            g.from_json({**g.to_json(), "trees": {name: tree}})
        if inner:
            for nid in list(dash.order)[4:]:
                dash.close_pane(nid)
            dash.focus_pane(dash.order[keys])
            split(dash.doc_grid(), "all", dash.order[:2], dash.order[2:4])
            draw(dash, self.W, self.H)
            return dash, lambda: {n: tuple(dash._rects[n]) for n in dash.order[:4]}
        for nid in [n for n in dash.order if n not in ("main", "b2")]:
            dash.close_pane(nid)
        dash.focus_pane("main"); draw(dash, self.W, self.H)
        for k in ("W", "u", "esc"):
            dash.key(k)
        draw(dash, self.W, self.H)
        box = dash.part_window("main")
        dash.focus_pane("tree"); dash.key("o"); draw(dash, self.W, self.H)
        s = "session"
        for n in ("settings", box):
            self.assertTrue(desk.dock(n, s, s, "right"), n)
        split(desk.groups[s], "g", *([("tree", "settings"), (s, box)] if columns else [("tree", s), ("settings", box)]))
        dash.after_desk()
        dash.focus_pane({"box": box}.get(keys, keys))
        draw(dash, self.W, self.H)
        return dash, lambda: {n: tuple(desk.member_rects[n]) for n in ("tree", "settings", s, box)}

    def test_a_cross_inside_one_frame_moves_all_four_both_ways(self):
        """Four windows docked together two by two, and four boxes of one window: the lines from both sides of the long
        one follow the pointer with it, whichever window has the keys; Esc and one undo put all of it back."""
        cases = [(c, k, False) for c in (True, False) for k in ("tree", "settings", "session", "box")]
        for columns, keys, inner in [*cases, *((False, k, True) for k in range(4))]:   # (boxes both ways: test_panes)
            for by, end in (((6, 3), "undo"), ((-6, -3), "esc"), ((4, -2), "undo")):
                with self.subTest(columns=columns, keys=keys, boxes=inner, by=by, end=end):
                    dash, rects = self.four(columns, keys, inner)
                    was, top = rects(), dash._ws[0]
                    x, y = max(r[0] for r in was.values()), max(r[1] for r in was.values())
                    self.assertEqual(sorted((r[0] == x, r[1] == y) for r in was.values()),
                                     [(False, False), (False, True), (True, False), (True, True)], was)
                    down(dash, draw(dash, self.W, self.H), x, y + top)
                    for part in (1, 2):
                        release(dash, x + by[0] * part // 2, y + top + by[1] * part // 2, kind="drag")
                    draw(dash, self.W, self.H)
                    want = {n: (l + by[0] * (l == x), t + by[1] * (t == y), w + by[0] * (1 if l != x else -1),
                                h + by[1] * (1 if t != y else -1)) for n, (l, t, w, h) in was.items()}
                    self.assertEqual(rects(), want)
                    if end == "esc":
                        dash.key("esc")
                    else:
                        release(dash, x + by[0], y + top + by[1])
                        draw(dash, self.W, self.H)
                        self.assertEqual(rects(), want)
                        dash.key("W"); dash.key("z"); dash.key("esc")
                    draw(dash, self.W, self.H)
                    self.assertEqual(rects(), was)

    def test_let_go_it_stays_and_one_undo_takes_it_back(self):
        dash = proc_dash()
        ids = kinds(dash)[:2]
        desk = dash.desk()
        for wid, zone in zip(ids, (windows.TOP, windows.BOTTOM)):
            desk.snap(desk.win_of(wid), zone)
        desk.raise_(ids[1]); dash.after_desk()
        lines = draw(dash)
        was = {i: tuple(desk.win_of(i).rect) for i in ids}
        y = dash._ws[0] + was[ids[1]][1]
        down(dash, lines, 70, y)
        for up in (2, 6):
            release(dash, 70, y - up, kind="drag")
        release(dash, 70, y - 6)
        draw(dash)
        self.assertEqual([desk.win_of(i).rect[3] - was[i][3] for i in ids], [-6, 6])
        dash.key("W"); dash.key("z"); dash.key("esc")
        draw(dash)
        self.assertEqual({i: tuple(desk.win_of(i).rect) for i in ids}, was)

    def test_the_name_still_moves_the_window_and_a_double_click_maximizes_it(self):
        def halves():
            dash = proc_dash()
            ids = kinds(dash)[:2]
            desk = dash.desk()
            for wid, zone in zip(ids, (windows.TOP, windows.BOTTOM)):
                desk.snap(desk.win_of(wid), zone)
            desk.raise_(ids[1]); dash.after_desk()
            lines = draw(dash)
            return dash, lines, ids[1], dash._ws[0] + desk.win_of(ids[1]).rect[1]
        dash, lines, wid, y = halves()
        x = next(x for x in range(160) if "name" in hit_at(lines, x, y))
        down(dash, lines, x + 2, y)
        release(dash, x + 6, y - 6, kind="drag")
        self.assertEqual(dash.desk().win_of(wid).state, "float")
        dash, lines, wid, y = halves()
        press(dash, lines, 70, y); press(dash, draw(dash), 70, y)
        self.assertTrue(dash.desk().win_of(wid).max)


class Narrow(EveryLayout):
    W, H, TURNS = 100, 30, (0, 3)

    def test_all_along_the_line_between_two_halves(self):
        self.skipTest("at one size")

    def test_a_cross_inside_one_frame_moves_all_four_both_ways(self):
        self.skipTest("a window is at its least height here: the lines from the two sides do not meet")

    test_let_go_it_stays_and_one_undo_takes_it_back = test_all_along_the_line_between_two_halves
    test_the_name_still_moves_the_window_and_a_double_click_maximizes_it = test_all_along_the_line_between_two_halves


if __name__ == "__main__":
    unittest.main()
