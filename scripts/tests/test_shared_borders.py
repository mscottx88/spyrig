"""Shared borders (no double borders, labels on lines, no pane buttons; "TITLES":
the session window's title is the session's, "main session" when it has none; "DOCKING": docked windows share one
border and one title line): the look, read off the drawn frame in every test_frame look plus contrast (HEAVY), at
160x45, 120x40, 80x24, 60x20 and 40x12. Plan v2 §4.1-§4.4; and the mouse on these lines and labels (§4.8): who gets a
press, the label's double-click, tearing a part off into a window of its own, docking by a title or a label, and the
lines between docked windows. The keys are other files'."""
import sys, time, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from spyrig import panes
from spyrig import windows
import dashboard as d
from rich.style import Style
from rich.text import Text
from test_frame import LOOKS, dash_in, down, drag, screen, side_dash, zoom_dash
from test_mouse import draw, find, opened, press, release
from proc_help import seen, shown, zoomed, zpart

hit_at = d.hit_at

ALL_LOOKS = (*LOOKS, ("contrast", "symbols"))
SIZES = ((160, 45), (120, 40), (80, 24), (60, 20), (40, 12))
VIEWS = (("grid", dash_in), ("side", side_dash), ("zoom", zoom_dash))
# plan §4.3's table, written out here rather than read from the code: the junctions ┬ ┴ ├ ┤ ┼ of each box rich draws
EXPECT = {"SQUARE": "┬┴├┤┼", "ROUNDED": "┬┴├┤┼", "HEAVY": "┳┻┣┫╋", "DOUBLE": "╦╩╠╣╬", "ASCII": "+++++"}
ALL_JUNCTIONS = set("".join(EXPECT.values())) - {"+"}
N, E, S, W_ = panes.N, panes.E, panes.S, panes.W


def kind(mask: int) -> int | None:
    """The index into EXPECT's strings of a mask where three or four lines meet."""
    return {E | W_ | S: 0, E | W_ | N: 1, N | S | E: 2, N | S | W_: 3, N | E | S | W_: 4}.get(mask)


def cells(lines, y) -> str:
    """Row y's characters, one per cell (a wide character's second cell is a space)."""
    return d.row_cells(lines[y])


def styles(lines, y) -> dict:
    return d.cell_styles(lines[y])


def parts(dash) -> dict:
    """The session window's parts on the screen (rects in screen rows)."""
    y0 = dash._ws[0]
    return {p: (x, y + y0, w, h) for p, (x, y, w, h) in seen(dash).items() if p not in dash.OVERLAYS}


def box_glyphs(dash) -> dict:
    b = getattr(d.box, dash.th["box"])
    return dict(h=b.top, v=b.mid_left, tl=b.top_left, tr=b.top_right, bl=b.bottom_left, br=b.bottom_right)


def lines_of(dash) -> set:
    """Every glyph a line is drawn with in this theme (corners, straights, junctions; dashed ones too)."""
    b = getattr(d.box, dash.th["box"])
    return set(b.top_left + b.top + b.top_right + b.mid_left + b.mid_right + b.bottom_left + b.bottom + b.bottom_right) \
        | set(EXPECT[dash.th["box"]]) | set(d.DASH_LINES) | ({".", ":", "+"} if dash.icon_set() == "ascii" else set())


def lines_str(dash) -> str:
    return " " + "".join(sorted(lines_of(dash)))


def junctions(dash) -> dict:
    """{(x, y): mask} where three or four of the session's part lines meet, on the screen (panes.joints)."""
    got = panes.joints(tuple(parts(dash).values()) + ((0, dash._ws[0], dash._size[0], dash._ws[1]),))
    return {c: m for c, m in got.items() if kind(m) is not None}


def title_row(dash, lines) -> str:
    return btn(dash, cells(lines, dash._ws[0]))


def max_glyph(dash, maxed: bool) -> str:
    """A window's middle button: maximize, or restore while it is maximized."""
    return d.icon("restore" if maxed else "maximize", dash.icon_set())


def btn(dash, row: str) -> str:
    """The row with the middle button read as +, whichever it shows (the checks below are about where it is)."""
    return row.replace(max_glyph(dash, True), "+").replace(max_glyph(dash, False), "+")


def named(dash, title: str = "Sign-on session resume"):
    """The session's own title (a /rename): what Dashboard.session_title reads."""
    dash.session_title = lambda limit=48: d.one_line(title, limit) if title else ""
    return dash


class Lines(unittest.TestCase):
    def test_no_double_line_between_parts_in_the_sidebar_grid_and_zoom(self):
        """Every pair of parts that touch shares one line (their rects overlap by it), and no two lines run side by
        side anywhere in the workspace: no two neighboring columns are both lines over three rows, no two neighboring
        rows both lines over six cells (but the grid's title line and the boxes' label line under it, beside the
        sidebar too: open question 3's hang)."""
        for theme, icons in ALL_LOOKS:
            for view, make in VIEWS:
                dash = make(theme=theme, icons=icons)
                for W, H in SIZES:
                    with self.subTest(theme=theme, icons=icons, view=view, size=(W, H)):
                        lines = draw(dash, W, H)
                        ps = parts(dash)
                        self.assertTrue(ps)
                        for a, (ax, ay, aw, ah) in ps.items():
                            for b, (bx, by, bw, bh) in ps.items():
                                rows, cols = ay < by + bh and by < ay + ah, ax < bx + bw and bx < ax + aw
                                self.assertFalse(rows and ax + aw == bx, f"{a} and {b} side by side, two lines: {ps}")
                                self.assertFalse(cols and ay + ah == by, f"{a} over {b}, two lines: {ps}")
                        line, y0, rows_ = lines_of(dash), dash._ws[0], dash._ws[1]
                        grid = [cells(lines, y) for y in range(y0, y0 + rows_)]
                        b = getattr(d.box, dash.th["box"])
                        vert = (line - set(b.top + b.bottom + "╌╍.")) | set(EXPECT[dash.th["box"]])
                        horiz = set(b.top + b.bottom + b.top_left + b.top_right + b.bottom_left + b.bottom_right
                                    + EXPECT[dash.th["box"]])
                        for x in range(W - 1):
                            run = 0
                            for r in grid:
                                run = run + 1 if r[x] in vert and r[x + 1] in vert else 0
                                self.assertLess(run, 3, f"two lines side by side at column {x}:\n" + "\n".join(grid))
                        for k in range(len(grid) - 1):
                            if view in ("grid", "side") and k == 0:   # (the sidebar's boxes hang there too: its
                                continue                                 # title's forms no longer cover it beside ✕)
                            run = 0
                            for x in range(W):
                                run = run + 1 if grid[k][x] in horiz and grid[k + 1][x] in horiz else 0
                                self.assertLess(run, 6, f"two lines on rows {k} and {k + 1}:\n" + "\n".join(grid))

    def test_junctions_in_every_box_style_plus_only_in_mono(self):
        """Plan §4.3's table, in every theme (each with its own box), in the tree and the grid: where three or four
        lines meet the theme's ┬ ┴ ├ ┤ ┼, all + in mono (rich's ASCII box), and no line-drawing junction anywhere in
        mono; paper with the ascii icons keeps ROUNDED's (the icon set never changes the box)."""
        looks = [(t, "symbols") for t in d.THEMES] + [("mono", "ascii"), ("paper", "ascii")]
        for theme, icons in looks:
            for view, make in VIEWS[:2]:
                with self.subTest(theme=theme, icons=icons, view=view):
                    dash = make(theme=theme, icons=icons)
                    lines = draw(dash, 160, 45)
                    want, seen = EXPECT[dash.th["box"]], 0
                    line = lines_of(dash)
                    for (x, y), m in junctions(dash).items():
                        got = cells(lines, y)[x]
                        if got in line:       # (a label's letter on a crossing stays text)
                            self.assertEqual(got, want[kind(m)], f"({x}, {y}) mask {m}: {cells(lines, y)}")
                            seen += 1
                    self.assertGreaterEqual(seen, 3)
                    if dash.th["box"] == "ASCII":   # on every part's lines (a tree's ├─ is text, in its icon set)
                        for x, y, w, h in parts(dash).values():
                            rim = cells(lines, y)[x:x + w] + cells(lines, y + h - 1)[x:x + w] + \
                                "".join(cells(lines, k)[x] + cells(lines, k)[x + w - 1] for k in range(y, y + h))
                            self.assertFalse(set(rim) & ALL_JUNCTIONS, rim)

    def test_dashed_parts_keep_their_junctions(self):
        """A line being dragged dashes the parts on its two sides; where their lines meet the others the junction is
        still drawn: the theme's (the undashed box's), or + under the ascii icon set, whose dashed corners are +."""
        for theme, icons in (("phosphor", "emoji"), ("paper", "ascii"), ("mono", "ascii"), ("contrast", "symbols")):
            with self.subTest(theme=theme, icons=icons):
                dash = side_dash(theme=theme, icons=icons)
                draw(dash)
                sp = next(s for s in dash.doc_grid().layout(dash.doc_grid().area).splitters if s.axis == "col")
                x, y, w, h = sp.rect
                y0 = dash._ws[0]
                from test_frame import drag
                lines = drag(dash, (x + w // 2, y0 + y), (x + w // 2, y0 + y + 1), drop=False)
                self.assertIsNotNone(dash.__dict__.get("doc_drag"))
                dashed = set(d.DASH_LINES) | ({".", ":"} if icons == "ascii" else set())
                screen = [cells(lines, k) for k in range(len(lines))]
                self.assertTrue(any(set(r) & dashed for r in screen), "nothing dashed")
                want, n, plus = EXPECT[dash.th["box"]], 0, 0
                for (jx, jy), m in junctions(dash).items():
                    near = {screen[jy][jx - 1] if jx else "", screen[jy][jx + 1] if jx + 1 < len(screen[jy]) else "",
                            screen[jy - 1][jx], screen[jy + 1][jx] if jy + 1 < len(screen) else ""}
                    got = screen[jy][jx]
                    if got.isalnum():
                        continue
                    arms = [c for c in near if c and c in lines_of(dash)]
                    dotted = [c for c in arms if c in ".:"]
                    if icons == "ascii" and dotted and len(dotted) == len(arms):   # all its lines dotted: a + too
                        ok = {"+"}
                    elif icons == "ascii" and dotted:
                        ok = {want[kind(m)], "+"}
                    else:
                        ok = {want[kind(m)]}
                    self.assertIn(got, ok, f"({jx}, {jy}): {screen[jy]}")
                    plus += got == "+" and icons == "ascii"
                    n += 1
                self.assertGreaterEqual(n, 3)
                if icons == "ascii" and dash.th["box"] != "ASCII":
                    self.assertGreaterEqual(plus, 1)
                dash.key("esc")


class TitleLine(unittest.TestCase):
    def test_the_title_line_has_the_session_title_and_the_listings_forms_and_an_x_only_with_a_member(self):
        """open question 5's default: the main session's forms (the sidebar leaves them as they are). - and +
        only while the session window is alone: it is never closed (no ✕ until several sessions, window contract
        D1); with the tree docked in it as the sidebar the group's ✕ closes the member with the keys (D6)."""
        for theme, icons in ALL_LOOKS:
            for view, make in VIEWS[:2]:
                with self.subTest(theme=theme, icons=icons, view=view):
                    dash = named(make(theme=theme, icons=icons))
                    lines = draw(dash)
                    row = title_row(dash, lines)
                    self.assertIn("Sign-on session resume", row)
                    n = dash._ns["main"]
                    flat = lambda t: "".join(t.split())   # (a wide glyph's second cell reads as a space)
                    self.assertTrue(any(flat(f.plain) in flat(row) for f in dash.top_forms(n)), row)   # the fullest that fits
                    raw = cells(lines, dash._ws[0])
                    member = view == "side"
                    for name, (a, b) in windows.buttons(0, 160, close=member).items():   # filling: restore
                        self.assertEqual(raw[a:b].strip(), {"min": "-", "max": max_glyph(dash, True)}.get(name,
                                                                                 d.icon("close", icons)))
                    self.assertEqual(row[row.rindex("-  +") + 4:].strip(lines_str(dash)),    # alone: nothing after it
                                     d.icon("close", icons) if member else "")
                    self.assertEqual(hit_at(lines, 40, dash._ws[0]).get("hit") if dash.mouse_on() else None,
                                     ("wtitle", dash.DOC) if dash.mouse_on() else None)

    def test_main_session_when_untitled(self):
        for view, make in VIEWS[:2]:   # (a process window's title line is its process's: TitleLine in test_process_windows)
            with self.subTest(view=view):
                dash = make()
                dash.__dict__.pop("main", None)
                lines = draw(dash)
                # (the tree docked at its left: the title starts right of the tree's line)
                start = dash._rects["tree"][2] if view == "side" else 0
                self.assertIn("main session", title_row(dash, lines)[start:start + 40])
                dash = named(make(), "")
                self.assertIn("main session", title_row(dash, draw(dash))[start:start + 40])

    def test_the_title_line_drops_forms_then_cuts_the_title_then_buttons_when_narrow(self):
        """The forms go first, then the title is cut with … (its mark stays), then the buttons, - first."""
        title = "Sign-on session resume with a rather long title that goes on"
        seen = set()
        for view, make in VIEWS[:1]:   # (with the sidebar on, the title keeps to the sidebar's span: test_sidebar)
            dash = named(make(), title)
            mark = dash.spin_mark(dash._ns["main"]) or d.state_icon(dash._ns["main"].state, dash.icon_set(), "main")
            for W in range(160, 37, -2):
                with self.subTest(view=view, width=W):
                    row = title_row(dash, draw(dash, W, 24))
                    forms = "cpu 140%" in row or "ctx" in row
                    whole = title in row
                    self.assertIn(mark, row)
                    if forms:
                        self.assertTrue(whole, row)
                    if not whole:
                        self.assertIn("…", row)
                        self.assertFalse(forms, row)
                    self.assertEqual(row[windows.buttons(0, W, close=False)["max"][0]:].strip()[:1], "+")
                    seen.add((forms, whole))
        self.assertEqual(seen, {(True, True), (False, True), (False, False)})
        # the buttons go as windows.buttons drops them, by the window's width: - first, + last
        self.assertEqual(list(windows.buttons(0, 11, close=False)), ["max"])
        self.assertEqual(list(windows.buttons(0, 5, close=False)), [])

    def test_grid_boxes_hang_under_the_title_line(self):
        for theme, icons in ALL_LOOKS:
            for W, H in SIZES:
                with self.subTest(theme=theme, icons=icons, size=(W, H)):
                    dash = named(dash_in(theme=theme, icons=icons))
                    lines = draw(dash, W, H)
                    y0 = dash._ws[0]
                    if len(dash._rects) == 1:   # a box alone on its page: on the title line, its name there (owner
                        (p, (_x, y, _w, _h)), = dash._rects.items()                   # no double bar)
                        self.assertEqual(y, 0)
                        name = dash._ns[p].title if p in dash._ns else dash.pane_name(p)
                        self.assertIn(name[:4], "".join(cells(lines, y0)))   # (cut to fit at 40 columns)
                        continue
                    self.assertEqual(min(y for _x, y, _w, _h in dash._rects.values()), 1)
                    self.assertIn("Sign-on", title_row(dash, lines))
                    under = cells(lines, y0 + 1)
                    first = next(p for p, (x, y, _w, _h) in dash._rects.items() if (x, y) == (0, 1))
                    name = dash._ns[first].title if first in dash._ns else dash.pane_name(first)
                    self.assertIn(name[:min(7, W // 8)], under)
                    self.assertIn(under[0], lines_of(dash))
                    self.assertIn(under[W - 1], lines_of(dash))


def uneven(theme="phosphor", icons="emoji"):
    """The grid at 220 columns: two rows of two boxes, then rows of three, so the lines between them do not meet. The
    boxes' forms are off (a lower box's forms on its label line leave an upper box's tail no room: the label wins)."""
    dash = dash_in(theme=theme, icons=icons)
    dash.top_forms = lambda n, *a, **k: []
    dash.badge_forms = lambda n, *a, **k: []
    for k in ("a1", "a2", "a3"):   # short names: room on the line for the tails above them
        dash._ns[k].title = k
    draw(dash, 220, 45)
    return dash


def with_tail(dash, box: str, text: str):
    """Box `box`'s status (its old bottom-border text, a tail on a shared line) is `text`."""
    n = dash._ns[box]
    n.sub = lambda icons="symbols", spin="", room=None, text=text: text
    return dash


class Tails(unittest.TestCase):
    def test_a_tail_sits_in_the_upper_parts_span_even_when_rows_do_not_line_up(self):
        for theme, icons in (("phosphor", "emoji"), ("mono", "ascii"), ("contrast", "symbols")):
            with self.subTest(theme=theme, icons=icons):
                dash = uneven(theme, icons)
                with_tail(with_tail(dash, "b2", "TAIL-B2"), "b3", "TAIL-B3")
                lines = draw(dash, 220, 45)
                ps = parts(dash)
                for box_ in ("b2", "b3"):
                    x, y, w, h = ps[box_]
                    row = cells(lines, y + h - 1)
                    at = row.find(f"TAIL-{box_.upper()}")
                    self.assertGreater(at, x, row)
                    self.assertLessEqual(at + 7, x + w - 2, row)                 # then its pad, before the junction
                    below = [p for p, (bx, by, bw, _bh) in ps.items() if by == y + h - 1 and bx < at < bx + bw]
                    self.assertTrue(below, ps)
                    self.assertNotEqual(ps[below[0]][0], x, "the rows line up here: not the case")
                self.assertNotIn("TAIL-B2", "".join(cells(lines, k) for k in range(len(lines)) if k != ps["b2"][1] + ps["b2"][3] - 1))

    def test_a_label_wins_over_a_tail(self):
        dash = uneven()
        with_tail(dash, "b2", "TAIL-B2")
        under = next(p for p, (x, y, w, h) in parts(dash).items() if y == parts(dash)["b2"][1] + parts(dash)["b2"][3] - 1
                     and x < parts(dash)["b2"][0] + parts(dash)["b2"][2] - 10 < x + w)
        dash._ns[under].title = "a name long enough to run right across the whole span of the box above it, and on"
        lines = draw(dash, 220, 45)
        x, y, w, h = parts(dash)["b2"]
        row = cells(lines, y + h - 1)
        self.assertNotIn("TAIL", row)
        self.assertIn("a name long enough to run right across", row)

    def test_a_tail_keeps_its_esc_hint_last(self):
        """Zoom's listing over its details: the listing's footer is its tail, fitted by the footer's ladder (the least
        useful hints go first), the Esc hint always last, never cut."""
        for W, H in ((160, 45), (80, 24), (60, 20)):
            with self.subTest(size=(W, H)):
                dash = zoom_dash()
                lines = draw(dash, W, H)
                x, y, w, h = parts(dash)[zpart(dash)]
                row = cells(lines, y + h - 1)
                self.assertIn("details · line", row)
                self.assertTrue(row.rstrip().endswith(" -  ✕ ─┤"), row)                    # (the details' own - and X)
                tail = row[row.index("details · line"):].partition("─")[2].strip(" ─┤✕-")   # after the label, before the buttons
                if W >= 80:
                    self.assertTrue(tail.endswith("Esc back"), row)
                if W < 100:
                    self.assertNotIn("Tab details", tail)                          # dropped first, not cut
                self.assertTrue(tail == "" or tail.endswith("Esc back"), row)       # whole, or left out whole
        dash = zoom_dash()
        lines = draw(dash, 40, 12)
        x, y, w, h = parts(dash)[zpart(dash)]
        row = cells(lines, y + h - 1)
        self.assertNotIn("Esc ba", row.replace("Esc back", ""))                   # whole or not at all

    def test_a_tails_hint_still_acts(self):
        """The tail's Text carries its own click tags: a key hint in it is still a button."""
        dash = uneven()
        dash.a.mouse, dash.a.mouse_tty = True, True
        build = dash.panel

        def panel(ns, n, h, *a, **k):
            out = build(ns, n, h, *a, **k)
            if n.id == "b2":
                out.subtitle = Text.assemble(" ", ("? help", Style(meta={"hit": ("key", "?")})), " ")
                out.fit_sub = None
            return out
        dash.panel = panel
        lines = draw(dash, 220, 45)
        x, y, w, h = parts(dash)["b2"]
        at = cells(lines, y + h - 1).find("? help")
        self.assertGreater(at, x)
        self.assertEqual(hit_at(lines, at + 2, y + h - 1).get("hit"), ("key", "?"))
        press(dash, lines, at + 2, y + h - 1)
        draw(dash, 220, 45)
        self.assertEqual(dash.overlay_name(), "help")


class Focus(unittest.TestCase):
    def test_the_focused_part_is_marked_in_mono_terminal_and_ascii(self):
        """Its label in reverse video (no color needed); its whole perimeter in its own line style, the lines its
        neighbors draw too."""
        for theme, icons in (("mono", "emoji"), ("terminal", "symbols"), ("paper", "ascii"), ("phosphor", "emoji")):
            with self.subTest(theme=theme, icons=icons):
                dash = zoom_dash(theme=theme, icons=icons)
                for focus in (zpart(dash), zpart(dash, "detail")):
                    dash.focus_pane(focus)
                    lines = draw(dash)
                    self.assertEqual(dash.active_pane(), focus)
                    x, y, w, h = parts(dash)[zpart(dash, "detail")]
                    row, st = cells(lines, y), styles(lines, y)
                    at = row.index("details · line")
                    self.assertEqual(bool(st[at + 2].reverse), focus == zpart(dash, "detail"), focus)
        # with color: a box's lines its neighbors draw (right, bottom) take its style while it is selected
        dash = dash_in()
        dash.a.gradient = "off"   # (a gradient gives each cell of a line its own color)
        lines = draw(dash)
        ps = parts(dash)
        p = next(p for p, (x, y, w, h) in ps.items() if x == 0 and y > dash._ws[0] + 1 and p != dash.sel
                 and any(q != p and qx == x + w - 1 for q, (qx, qy, _w, _h) in ps.items()))
        x, y, w, h = ps[p]
        before = styles(lines, y + 2)[x + w - 1]
        dash.sel = p
        lines = draw(dash)
        own, shared = styles(lines, y + 2)[x], styles(lines, y + 2)[x + w - 1]
        self.assertEqual(shared.color, own.color)
        self.assertNotEqual(before.color, shared.color)
        bottom, below = cells(lines, y + h - 1), styles(lines, y + h - 1)
        at = next(k for k in range(x + w - 2, x, -1) if bottom[k] == box_glyphs(dash)["h"])
        self.assertEqual(below[at].color, own.color)


class Buttons(unittest.TestCase):
    def test_no_part_has_buttons_and_every_window_has(self):
        """- + (and ✕) are a window's, on its title line, a docked one's (the tree) at its name's right; a part has none:
        no line inside the session window carries them. A floating dialog keeps its own - + ✕."""
        for theme, icons in ALL_LOOKS:
            for view, make in VIEWS:
                with self.subTest(theme=theme, icons=icons, view=view):
                    dash = make(theme=theme, icons=icons)
                    lines = draw(dash)
                    y0, close = dash._ws[0], d.icon("close", icons)
                    for p, (x, y, w, _h) in parts(dash).items():   # where a window's would be, on its top line
                        at = windows.buttons(x, w)
                        row = btn(dash, cells(lines, y))
                        got = (row[at["min"][0] + 1], row[at["max"][0] + 1]) if "min" in at else None
                        if y != y0:
                            self.assertNotEqual(got, ("-", "+"), f"{p}: {row}")
                    self.assertEqual(title_row(dash, lines).count("-  +"), 2 if view == "side" else 1)   # (the tree's own)
                    if view != "grid":   # a process window's own ✕ closes it (redesign phase 2); the group's
                        self.assertIn(f"+  {close}", title_row(dash, lines))   # the member with the keys (D6)
                    else:                # the session's alone has none (D1)
                        self.assertNotIn(f"+  {close}", title_row(dash, lines))
        dash = dash_in()
        dash.key("o")
        lines = draw(dash)
        x, y, w, _h = dash._rects["settings"]
        row = cells(lines, dash._ws[0] + y)[x:x + w]
        self.assertIn(f"-  {max_glyph(dash, False)}  {d.icon('close', 'emoji')}", row)   # floating: maximize


def docked(theme="phosphor", icons="emoji", view="side", W=160, H=45, side="right"):
    make = dict(VIEWS)[view]
    dash = make(theme=theme, icons=icons)
    draw(dash, W, H)
    dash.key("?")
    draw(dash, W, H)
    assert dash.desk().dock("help", dash.DOC, None, side)
    return dash, draw(dash, W, H)


class Docked(unittest.TestCase):
    def test_a_docked_dialog_shares_one_border_in_every_box_style_and_gives_way_when_small(self):
        """Help docked at the session's right: one window, one title line (the session's title in its span, help's
        label in its own, the buttons at the right end), one line between them, joined to the frame's lines in each
        box style. In a terminal too small for both, help gives way (it is the newest member)."""
        for theme, icons in ALL_LOOKS:
            for view in ("side", "grid"):
                for W, H in ((160, 45), (120, 40), (80, 24)):
                    with self.subTest(theme=theme, icons=icons, view=view, size=(W, H)):
                        dash = named(docked(theme, icons, view, W, H)[0])
                        lines = draw(dash, W, H)
                        ms = dash.desk().member_rects
                        sx, _sy, sw, _sh = ms[dash.DOC]
                        hx, hy, hw, hh = ms["help"]
                        self.assertEqual(hx, sx + sw - 1)                            # one line
                        y0, want = dash._ws[0], EXPECT[dash.th["box"]]
                        row = title_row(dash, lines)
                        self.assertEqual(row[hx], want[0], row)                     # ┬ on the title line
                        self.assertEqual(cells(lines, y0 + hh - 1)[hx], want[1])    # ┴ on the bottom border
                        self.assertIn("help", row[hx:])
                        if view == "grid":   # (with the sidebar the title keeps to its narrow span, cut: test_sidebar)
                            self.assertIn("Sign-on", row[:hx])
                        if view == "side":   # the forms are the host's: in its span, never in help's
                            self.assertNotIn("cpu", row[hx:], row)
                        row = btn(dash, row)
                        self.assertEqual(row[hx:].count("-  +"), 1)
                        row = row[hx:]              # (left of it, the tree's own)
                        self.assertEqual(row[row.index("-  +") + 4:].strip(lines_str(dash)),   # the group's ✕:
                                         d.icon("close", icons))                              # its member's (D6)
                        for k in range(y0 + 1, y0 + hh - 1):
                            r = cells(lines, k)
                            self.assertIn(r[hx], lines_of(dash), f"row {k}: {r}")
                            self.assertNotIn(r[hx - 1], set(want) | {box_glyphs(dash)["v"]} - {" "}, f"row {k}: {r}")
        dash, lines = docked(W=44, H=12)
        self.assertIn("help", dash.desk().member_rects)
        # 40 columns: the session's window keeps what its view's grid needs (24 here: plan 4.2 [C26]), help its 18, one
        # line shared: 41 do not fit, so help gives way
        draw(dash, 40, 12)
        self.assertNotIn("help", d.row_cells(draw(dash, 40, 12)[dash._ws[0]]))
        self.assertNotIn("help", dash.desk().member_rects)

    def test_a_floating_dialog_over_the_session_keeps_its_own_border(self):
        """No junction of the session's lines is drawn on a cell a floating dialog covers [C14]."""
        for theme, icons in ALL_LOOKS:
            with self.subTest(theme=theme, icons=icons):
                dash = side_dash(theme=theme, icons=icons)
                dash.key("o")
                lines = draw(dash)
                x, y, w, h = dash._rects["settings"]
                y += dash._ws[0]
                g = box_glyphs(dash)
                self.assertEqual(cells(lines, y)[x], g["tl"])
                self.assertEqual(cells(lines, y)[x + w - 1], g["tr"])
                self.assertEqual(cells(lines, y + h - 1)[x], g["bl"])
                self.assertEqual(cells(lines, y + h - 1)[x + w - 1], g["br"])
                inside = set("".join(cells(lines, k)[x:x + w] for k in range(y, y + h)))
                self.assertFalse(inside & set(EXPECT[dash.th["box"]]) - {"+"}, "a junction under the dialog")
                for k in range(y + 1, y + h - 1):
                    self.assertEqual(cells(lines, k)[x], g["v"])
                    self.assertEqual(cells(lines, k)[x + w - 1], g["v"])


# ---------- the mouse (plan 4.8) ----------
def label_cell(dash, lines, qid, dx=2):
    """A cell of a part's (or member's) label, as the mouse finds it: tagged {"label": qid} where it is drawn."""
    for y in range(dash._ws[0], len(lines)):
        for x in range(len(cells(lines, y))):
            if hit_at(lines, x, y).get("label") == qid:
                return x + dx, y
    raise AssertionError(f"no label of {qid}")


def ws(dash, x, y):
    """A workspace cell on the screen."""
    return x, y + dash._ws[0]


def held(dash):
    return dash.__dict__.get("doc_drag")


def windows_of(dash) -> dict:
    return {w.on: w.state for w in dash.desk().view}


class Press(unittest.TestCase):
    def test_a_label_press_esc_took_back_is_not_the_first_half_of_a_double_click(self):
        """A process window's title line (zoom's label was there until the process window, redesign phase 2), pressed,
        then Esc, let go, then clicked: one click (it stays maximized), not a double-click (which restores it); a second
        click makes that double-click."""
        dash = zoom_dash(); dash._click = None
        lines = draw(dash)
        wid = zoomed(dash)
        self.assertIsNotNone(wid)                                                       # zoom: its process window
        y = dash._ws[0]
        x = cells(lines, y).index(" test:all ") + 2
        down(dash, lines, x, y)                                                         # held, not let go
        dash.key("esc")
        release(dash, x, y, lines=draw(dash))
        self.assertEqual(zoomed(dash), wid)                                             # Esc took the press back
        press(dash, draw(dash), x, y)                                                   # a click
        self.assertEqual(zoomed(dash), wid)
        press(dash, draw(dash), x, y)                                                   # and another: a double-click
        self.assertEqual((zoomed(dash), dash.front_proc()), (None, wid))                # restored, not closed

    def test_a_frame_at_a_new_size_takes_a_held_tear_off_back(self):
        """The loop draws at the terminal's new size before it reads the "resize" key: a label held over the middle
        (its float outline and the frost at the old size) is let go by that frame, which draws (it crashed slicing the
        old frost at the new width), and the release that follows does nothing."""
        dash = side_dash()
        lines = draw(dash)
        lab = label_cell(dash, lines, "b2")
        down(dash, lines, *lab)
        for p in ((lab[0] + 10, lab[1] - 4), (120, dash._ws[0] + 6)):
            release(dash, *p, kind="drag")
            draw(dash)
        self.assertIsNotNone(dash.doc_drag)
        draw(dash, 100, 30)                                             # smaller: the old frost lies past the edge
        self.assertIsNone(dash.__dict__.get("doc_drag"))
        release(dash, 120, dash._ws[0] + 6, lines=draw(dash, 100, 30))
        self.assertEqual(dash.__dict__.get("_parts") or {}, {})
        self.assertIn("b2", dash._rects)

    def test_window_buttons_on_every_title_line_act_past_a_floating_dialog_with_the_keys(self):
        """- + ✕ act on every window's title line (Desk.grip says where), whichever has the keys: while a floating
        dialog has them, a press on another window's acts there and the dialog stays open (window contract D2); with
        the dialog docked, they act on the group. (The tree docked as the sidebar: the session's ✕ is drawn, D6.)"""
        dash = side_dash(); dash.key("?")
        lines = draw(dash)
        y0, mx = dash._ws[0], (lambda a: (a[0] + a[1]) // 2)(windows.buttons(0, 160)["min"])
        press(dash, lines, mx, y0)                                         # the session's -: minimized, help stays
        draw(dash)
        self.assertEqual((dash.open_overlays(), dash.desk().minimized[0].on), (["help"], dash.DOC))
        dash, lines = docked()
        y0 = dash._ws[0]
        press(dash, lines, mx, y0)                                         # the group's -: minimized
        self.assertEqual((dash.open_overlays(), dash.desk().minimized[0].on), (["help"], dash.DOC))
        dash = opened("settings"); lines = draw(dash)
        x, y, w, _h = dash._rects["settings"]
        a, b = windows.buttons(x, w)["close"]
        press(dash, lines, (a + b) // 2, y0 + y)                           # a dialog's own ✕
        self.assertNotIn("settings", dash.open_overlays())

    def test_a_dialog_floating_or_docked_stays_on_a_click_outside_it_and_the_keys_move(self):
        """A click outside a dialog gives the clicked window the keys and leaves the dialog open, floating (window
        contract D2) or docked alike."""
        dash = side_dash()
        dash.key("?")
        lines = draw(dash)
        cx, cy = 1, dash._ws[0] + 2                                        # the tree's, left of help (it is big)
        self.assertLess(cx, dash._rects["help"][0])
        press(dash, lines, cx, cy)
        self.assertEqual((dash.open_overlays(), dash.active_pane()), (["help"], "tree"))  # it stays; the keys move
        # (the session's window flows here, under every floating window; maximized, as it opens, it comes in front)
        dash, lines = docked()
        press(dash, lines, cx, cy)
        self.assertEqual((dash.open_overlays(), dash.active_pane()), (["help"], "tree"))  # it stays; the keys move

    def test_the_wheel_over_a_title_line_does_nothing(self):
        dash = side_dash(); dash.key("prev")
        lines = draw(dash)
        sel = dash.sel
        press(dash, lines, dash._rects["tree"][2] // 2, dash._ws[0], "wheel_down")
        self.assertEqual(dash.sel, sel)
        press(dash, lines, dash._rects["tree"][0] + 5, dash._ws[0] + 2, "wheel_down")   # under it: the tree's rows
        self.assertNotEqual(dash.sel, sel)


class TearOff(unittest.TestCase):
    """A part's label dragged away undocks it as a window of its own ("undock by dragging
    the label away"); its window, `session/<part>`, can dock elsewhere; Esc, a refresh or a resize take a drag back."""

    def test_a_box_torn_off_is_not_drawn_while_its_process_is_not_listed(self):
        """A box's window waits while its process is gone from the data (another session switched to, random play
        found it): the frame's boxes are worked out before the part windows are picked, so it is not drawn (it was a
        KeyError), and it shows again once the process is back."""
        dash = dash_in()
        lines = draw(dash)
        lab = label_cell(dash, lines, "b2")
        x, y, w, h = dash._rects["b1"]
        drag(dash, lab, (lab[0] + 6, lab[1] + 3), ws(dash, x + w // 2, y + h // 2))
        self.assertIn("session/b2", dash._rects)
        b2 = dash._ns.pop("b2")
        draw(dash)
        self.assertNotIn("session/b2", dash._rects)
        dash._ns["b2"] = b2
        draw(dash)
        self.assertIn("session/b2", dash._rects)

    def test_a_process_windows_details_tear_off_as_a_box_does(self):
        """Onto the listing's edge band they re-dock beside it; at the frame's edge they are a window there; in the middle
        they float; and the part left alone in the window does not come out."""
        dash = zoom_dash()
        lines = draw(dash)
        det, lst = zpart(dash, "detail"), zpart(dash, "list")
        lab = label_cell(dash, lines, det)
        drag(dash, lab, (lab[0] + 10, lab[1]), (157, dash._ws[0] + 10))
        self.assertEqual(dash.__dict__.get("_parts") or {}, {})
        self.assertEqual(dash._rects[det][1], 0)                                 # beside the listing, docked inside
        for to, state in (((80, dash._ws[0] + 9), "float"), ((159, dash._ws[0] + 20), "dock")):
            with self.subTest(to=to):
                dash = zoom_dash()
                lab = label_cell(dash, draw(dash), det)
                drag(dash, lab, (lab[0] + 10, lab[1] + 3), to)
                self.assertEqual((dash.part_window(det), dash.desk().win_of(det).state), (det, state))
                self.assertFalse(dash.tear_off(lst, ("float",), [2, 2, 40, 10], dash.pane_undo(owner=zoomed(dash))))

    def test_a_refresh_or_a_resize_mid_tear_off_takes_it_back(self):
        dash = dash_in()
        lines = draw(dash)
        lab = label_cell(dash, lines, "b2")
        drag(dash, lab, (lab[0] + 10, lab[1] + 5), drop=False)
        self.assertTrue(held(dash)["moved"])
        gone = dash._ns.pop("b2"); draw(dash)                                    # its process left the grid
        release(dash, lab[0] + 12, lab[1] + 6, kind="drag")
        self.assertIsNone(held(dash))
        dash._ns["b2"] = gone
        lines = draw(dash)
        lab = label_cell(dash, lines, "b2")
        drag(dash, lab, (lab[0] + 10, lab[1] + 5), drop=False)
        dash.let_go()                                                            # a resize, or the focus lost
        draw(dash)
        self.assertEqual((held(dash), dash.__dict__.get("_parts") or {}), (None, {}))

    def test_a_box_torn_off_is_not_tiled_and_its_window_closed_opens_again_where_it_was(self):
        dash = dash_in()
        lines = draw(dash)
        mx, my = ws(dash, *(lambda r: (r[0] + r[2] // 2, r[1] + r[3] // 2))(dash._rects["main"]))
        drag(dash, label_cell(dash, lines, "b2"), (mx, my - 3), (mx, my))
        lines = draw(dash)
        self.assertNotIn("b2", dash._rects)
        self.assertIn("session/b2", dash._rects)
        self.assertNotIn("b2", [p for pg in dash.per_page for p in pg])
        x, y, w, _h = dash._rects["session/b2"]
        a, b = windows.buttons(x, w)["close"]
        press(dash, lines, (a + b) // 2, dash._ws[0] + y)                        # its ✕
        draw(dash)
        self.assertEqual((dash.__dict__.get("_parts"), "b2" in dash.shut(), "b2" in dash._rects), ({}, True, False))
        dash.show_pane("b2"); draw(dash)                                         # the window list brings it back, in
        self.assertEqual(("b2" in dash._rects, dash._rects.get("session/b2")), (False, (x, y, w, _h)))   # its window
        one = {"main": dash._ns["main"]}                                         # the last box goes too
        dash.nodes = lambda: one; dash._ns = one; draw(dash)
        self.assertTrue(dash.tear_off("main", ("float",), [10, 5, 40, 10], dash.pane_undo()))
        self.assertIn("session/main", (dash.__dict__.get("_parts") or {}))


class Windows(unittest.TestCase):
    """A window's title line moves it (a drag onto an edge or another window's edge band docks it, with a frost); the
    session's window alone does not move; the line between two docked windows drags both; a member's label moves it
    within its group or takes it out."""

    def test_a_dialog_title_dragged_onto_the_sessions_edge_band_docks_with_a_frost(self):
        dash = side_dash(); dash.key("?")
        lines = draw(dash)
        x, y, w, _h = dash._rects["help"]
        lines = drag(dash, ws(dash, x + 4, y), ws(dash, 30, 20), ws(dash, 1, 20), drop=False)
        self.assertEqual(dash.desk().hover, ("dock", dash.DOC, None, "left"))
        self.assertIn("┇", screen(lines))
        release(dash, 1, dash._ws[0] + 20); draw(dash)
        s = dash.desk().win_of(dash.DOC)   # (the tree is docked into it too: it is a window)
        self.assertEqual((s.members, s.state, dash.desk().member_rects["help"][0]), (["tree", "help"], "auto", 0))
        self.assertEqual(dash.child_count(), 1)

    def test_the_session_window_moved_stays_where_it_was_put_alone(self):
        """Moved by its title line with a part window there, then alone again, the session's window stays where it was
        put (the lone session window is a window like any other; it once filled the workspace again)."""
        dash = side_dash()
        lines = draw(dash)
        lab = label_cell(dash, lines, "b2")
        tx, ty, tw, th = dash._rects["tree"]
        drag(dash, lab, (lab[0] + 5, lab[1] - 3), ws(dash, tx + tw // 2, ty + th // 2))   # a part window: two now
        dash.front("")
        lines = drag(dash, (100, dash._ws[0]), (100, dash._ws[0] + 6), (110, dash._ws[0] + 8))   # its title line
        self.assertEqual(windows_of(dash)[dash.DOC], "float")
        was = list(dash.desk().win_of(dash.DOC).rect)
        wid = "session/b2"
        dash.close_pane(wid); draw(dash)                                         # alone again: where it was put
        self.assertEqual(windows_of(dash), {dash.DOC: "float"})
        self.assertEqual(dash.desk().win_of(dash.DOC).rect, was)

    def test_the_line_between_two_members_drags_both(self):
        dash, lines = docked()
        ms = dash.desk().member_rects
        hx = ms["help"][0]
        was = (ms[dash.DOC][2], ms["help"][2])
        drag(dash, ws(dash, hx, 10), ws(dash, hx - 6, 10), drop=False)
        ms = dash.desk().member_rects
        self.assertEqual((ms[dash.DOC][2], ms["help"][2]), (was[0] - 6, was[1] + 6))
        dash.key("esc"); draw(dash)                                              # Esc: back
        ms = dash.desk().member_rects
        self.assertEqual((ms[dash.DOC][2], ms["help"][2]), was)
        release(dash, *ws(dash, hx - 6, 10))                                     # (then the button comes up)
        drag(dash, ws(dash, hx, 10), ws(dash, hx - 6, 10)); draw(dash)          # dropped: one undo step
        self.assertEqual(dash.desk().member_rects["help"][2], was[1] + 6)
        self.assertEqual(dash.desk().command("z"), "undone"); draw(dash)
        self.assertEqual(dash.desk().member_rects["help"][2], was[1])

    def test_a_members_label_moves_it_in_its_group_or_undocks_it(self):
        dash, lines = docked()
        lab = label_cell(dash, lines, "help")
        drag(dash, lab, (lab[0] - 30, lab[1] + 5), ws(dash, 1, 20))              # the group's left band: moved there
        ms = dash.desk().member_rects
        self.assertEqual(ms["help"][0], 0)
        self.assertLess(ms["help"][0], ms[dash.DOC][0])
        lines = draw(dash)
        lab = label_cell(dash, lines, "help")
        sx, sy, sw, sh = ms[dash.DOC]
        drag(dash, lab, (lab[0] + 30, lab[1] + 5), ws(dash, sx + sw // 2, sy + sh // 2))   # the middle: undocked
        self.assertEqual(windows_of(dash), {dash.DOC: "auto", "help": "float"})
        self.assertEqual(dash.desk().host_of("help"), None)
        self.assertEqual(list(dash.desk().groups[dash.DOC].panes), ["tree", dash.DOC], "the tree stays docked")


class Words(unittest.TestCase):
    """Every copy of the help says what the shared borders changed (AGENTS.md: a change to keys or behavior updates
    every copy in the same change; plan v2 §9.1): panes have no buttons, a pane's name sits on its line and moves,
    docks or undocks it, the session's window has a title line of its own, and a dialog docks like any window. And
    the demo shows a dialog docked, then closes it before the next scene."""
    ROOT = Path(__file__).resolve().parents[2]
    STALE = ("a pane's - + ✕", "pane's title", "on every pane", "every pane\nhas", "- + ✕ on their top borders",
             "click - + ✕", "a title to dock", "a title docks its", "never docked or saved")

    def copies(self) -> dict:
        import re
        skill = (self.ROOT / "skills" / "dashboard" / "SKILL.md").read_text(encoding="utf-8")
        readme = (self.ROOT / "README.md").read_text(encoding="utf-8")
        helps = "\n".join(f"{k} {v}" for _, rows in d.HELP for k, v in rows)
        flat = lambda t: re.sub(r"[`*]", "", t)   # Markdown's `W` `d` reads W d
        return {"HELP": helps, "--help": d.__doc__, "SKILL.md": flat(skill), "README.md": flat(readme)}

    def test_every_copy_says_panes_have_names_on_lines_and_no_buttons(self):
        for where, text in self.copies().items():
            with self.subTest(copy=where):
                low = " ".join(text.lower().split())
                for stale in self.STALE:
                    self.assertNotIn(" ".join(stale.lower().split()), low)
                self.assertIn("pane's name", low)
                self.assertRegex(low, r"title line")
                self.assertRegex(low, r"undock")
                self.assertRegex(low, r"(dialogs?|one) docks?|docked \(w d")
        mouse = next(r for r in d.SETTINGS if r[0] == "mouse")[3]
        self.assertIn("pane's name", mouse); self.assertIn("window's title", mouse)

    def test_the_demo_docks_help_then_closes_it_before_the_next_scene(self):
        sys.path.insert(0, str(self.ROOT / "demo"))
        import frames
        ids = [s[0] for s in frames.SCENES]
        tile = frames.SCENES[ids.index("windows-tile")][3]
        self.assertNotIn("✕", tile)
        dock = frames.SCENES[ids.index("dock-help")]
        self.assertIn("d", dock[1])
        self.assertEqual(ids[ids.index("dock-help") + 1:][:2], ["cascade-all", "cascade-back"])   # (and docked again)
        after = frames.SCENES[ids.index("cascade-back") + 1]
        self.assertEqual(after[1][0], "?")    # docked help keeps the keys: ? closes it first


if __name__ == "__main__":
    unittest.main()
