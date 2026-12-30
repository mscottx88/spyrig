"""Rules every drawn frame keeps, checked on a catalog of screens (render_check.py) across themes, icon sets and sizes.

Each rule below is one the owner found broken by eye
at least once (cell-by-cell row highlights, a lit tree connector, "1 processes", British spellings, misplaced close
marks). A rule that finds a real bug not fixed yet lists that case in KNOWN with the bug, so the suite stays green
and the bug stays tracked: remove the entry when the bug is fixed (an entry that no longer fails is reported).
"""
import re, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_check as rc                     # noqa: E402
from render_check import d                    # noqa: E402
from rich.cells import cell_len               # noqa: E402
from test_icons import xterm_width, cells     # noqa: E402

# Known bugs: (rule, screen, theme, icons, "WxH") -> the bug; "*" matches any, theme "color" any theme with its own
# colors (not mono or terminal). Matched cases are expected to fail; one that passes fails the test, so the entry goes
# when the bug is fixed.
KNOWN: dict[tuple, str] = {
}


def known(rule: str, fr: "rc.Frame") -> str | None:
    for (r, s, t, i, z), bug in KNOWN.items():
        theme_ok = t in (fr.theme, "*") or (t == "color" and fr.theme not in rc.NO_COLOR_THEMES)
        if r == rule and s in (fr.screen, "*") and theme_ok and i in (fr.icons, "*") and z in (f"{fr.w}x{fr.h}", "*"):
            return bug
    return None


class Rule(unittest.TestCase):
    rule = ""
    unexpected_passes: list = []

    def check(self, fr: "rc.Frame", fn) -> None:
        """Run fn(fr) as a subtest; a KNOWN case must fail (and passing is noted as fixed)."""
        bug = known(self.rule, fr)
        with self.subTest(where=fr.where):
            if bug is None:
                fn(fr)
                return
            try:
                fn(fr)
            except AssertionError:
                return
            self.fail(f"KNOWN bug no longer reproduces, remove it from KNOWN: {bug}")


# ---------- 1. geometry ----------
class Geometry(Rule):
    rule = "geometry"

    def test_every_line_is_the_screen_width_and_every_box_closes_in_its_column(self):
        for fr in rc.matrix():
            self.check(fr, self.assert_geometry)

    def assert_geometry(self, fr):
        text = fr.text
        self.assertEqual(len(text), fr.h, fr.where)
        for y, row in enumerate(text):
            self.assertEqual(cell_len(row), fr.w, f"{fr.where} row {y} (rich): {row!r}")
            self.assertEqual(xterm_width(row), fr.w, f"{fr.where} row {y} (xterm.js): {row!r}")
        if fr.screen == "saver":               # its own rounded frame, checked in test_motion
            return
        c = rc.corners(fr)
        covers = [r for r in (rc.overlay_rect(fr, rc.SCREENS[fr.screen][1], stacked=True),) if r] if rc.SCREENS[fr.screen][1] else []
        covered = lambda y, x: any(y0 <= y <= y1 and x0 <= x <= x1 for y0, y1, x0, x1 in covers)
        grid = [fr.xcells(y) for y in range(len(text))]
        at = lambda y, x: grid[y][x] if 0 <= x < len(grid[y]) else ""
        lines = c["V"] | c["TR"] | c["BR"] | c["TL"] | c["BL"] | {c["h"]}
        texty = lambda y, x: at(y, x) not in ("", " ") and at(y, x) not in lines
        right = c["V"] | c["TR"] | c["BR"]        # (shared borders: a right side may meet other lines on its way down)
        opened: dict[int, int] = {}
        hidden: set[int] = set()   # columns of boxes an overlay covered: their bottom corner closes, opens nothing
        for y in range(len(grid)):
            for x, ch in enumerate(grid[y]):
                # a top-right corner: the border's line runs into it (an ASCII "+" in text is not one)
                # (ASCII draws both right corners "+": a top one has the border going down under it)
                if ch in c["TR"] - c["BL"] and at(y, x - 1) == c["h"] and x not in opened and not covered(y, x) \
                        and (c["tr"] != c["br"] or (y + 1 < len(grid) and at(y + 1, x) in right)):
                    if x in hidden:
                        hidden.discard(x)
                        if c["tr"] == c["br"]:     # ASCII: the same "+" ends the hidden box
                            continue
                    opened[x] = y
            for x in list(opened):
                if covered(y, x):
                    del opened[x]
                    hidden.add(x)
                    continue
                if opened[x] == y:
                    continue
                if at(y, x) not in right and any(ch in c["tees"] for ch in grid[y]) and (
                        at(y, x) not in ("", " ") or texty(y, x - 1) and texty(y, x + 1)):
                    # a shared line whose label sits where this line meets it: the label wins, its spaces too (a gap
                    # in a line has a line glyph or a blank beside it)
                    del opened[x]
                    continue
                self.assertIn(at(y, x), right, f"{fr.where} row {y}: the right border left column {x}: {text[y]!r}")
                if at(y, x) in c["BR"] - c["V"] - c["TR"] or at(y, x) == c["br"]:   # ┘ or ┴: the line ends there
                    del opened[x]
        self.assertEqual(opened, {}, f"{fr.where}: a box never closed in its column")

    def test_list_rows_never_wrap(self):
        """A list row is one line: its click target sits on exactly one row (a wrapped row would carry it on two)."""
        for fr in rc.matrix(screens=rc.LIST_SCREENS):
            self.check(fr, self.assert_one_line_rows)

    def assert_one_line_rows(self, fr):
        kind = rc.SCREENS[fr.screen][2]
        rows: dict[tuple, set] = {}
        for y in range(fr.h):
            for _, _, t in rc.targets(fr, y):
                if t[0] == kind:
                    rows.setdefault(tuple(t[:2]), set()).add(y)
        for t, ys in rows.items():
            self.assertLessEqual(len(ys), 1, f"{fr.where}: {t} drawn on rows {sorted(ys)}")


# ---------- 2. selection ----------
def tree_rect(fr):
    """(top row, bottom row, left col, right col) of the tree pane: its top line is the session window's title line
    (labels on lines; the tree has none), so it is found by its rect, not its title."""
    r = (fr.dash.__dict__.get("_rects") or {}).get("tree")
    if r is None:
        return None
    x, y, w, h = r
    y += fr.dash._ws[0]
    return y, y + h - 1, x, x + w - 1


def list_area(fr):
    """(top, bottom, left, right) inside the list's frame: the overlay, or the tree panel."""
    title = rc.SCREENS[fr.screen][1]
    r = rc.overlay_rect(fr, title) if title else tree_rect(fr) if fr.screen == "tree" else None
    return None if r is None else (r[0] + 1, r[1] - 1, r[2] + 1, r[3] - 1)


class Selection(Rule):
    rule = "selection"

    def test_one_selected_row_lit_as_one_run_in_one_color(self):
        for fr in rc.matrix(screens=rc.LIST_SCREENS):
            self.check(fr, self.assert_selection)

    def test_a_failed_row_is_never_lit_like_the_selection(self):
        # owner screenshot: in phosphor a failed tree row was drawn in reverse video, the selection's
        # look, so two rows read as selected. Failures in the one-hue themes are bold and italic instead
        # (bold underline is a search match's look).
        for theme in rc.THEMES:
            fr = rc.frame("tree", theme)
            with self.subTest(theme=theme):
                y = next(y for y in range(fr.h) if "❌ build" in fr.plain(y))
                self.assertEqual(rc.lit_runs(fr, y), [], f"{fr.where} row {y}: {fr.plain(y)!r}")

    def assert_selection(self, fr):
        area = list_area(fr)
        self.assertIsNotNone(area, f"{fr.where}: list frame not found")
        y0, y1, x0, x1 = area
        want = selected_target(fr)
        if want is None:
            self.skipTest(f"{fr.screen}: no selection in this list yet")
        ys = [y for y in range(y0, y1 + 1) if any(tuple(t[:2]) == want and x0 <= a <= x1 for a, _, t in rc.targets(fr, y))]
        self.assertEqual(len(ys), 1, f"{fr.where}: the selected row {want} is on rows {ys}")
        y = ys[0]
        row = fr.xcells(y)
        content = [x for x in range(x0, x1 + 1) if row[x].strip() and row[x] != "█"]
        if row[x1] == "█" or (row[x1] == "│" and row[x1 - 1] == " "):   # a scroll bar column is not the row's
            content = [x for x in content if x < x1]
        elif content and row[content[-1]] in "█│" and row[content[-1] - 1] == " ":   # a bar inside the padding (settings)
            content = content[:-1]
        near = [k for k in (y - 1, y + 1) if y0 <= k <= y1]   # a bar runs down past the row (its track or thumb)
        bars = {x for x in range(x0, x1 + 1) if row[x] in "█│" and near and all(fr.xcells(k)[x] in "█│" for k in near)}
        content = [x for x in content if x not in bars]   # a scroll bar's column, whatever text ends beside it
        runs = rc.lit_runs(fr, y, x0, x1)
        self.assertEqual(len(runs), 1, f"{fr.where} row {y}: lit as {len(runs)} runs {runs}: {fr.plain(y)!r}")
        (a, b), = runs
        if fr.screen == "tree":
            lines_ = "`|-" if fr.icons == "ascii" else "└├─│"   # the tree's lines (plain ASCII in the ascii set,
            label = next(x for x in content if row[x] not in lines_)   # whose - and | a label may have too: left of it)
            upto = label if fr.icons == "ascii" else b + 1
            self.assertFalse(any(row[x] and row[x] in lines_ for x in range(a, upto)), f"{fr.where}: a tree line is lit")
            line_end = max([x for x in range(x0, label) if row[x] and row[x] in lines_], default=x0 - 1)
            self.assertTrue(line_end < a <= label, f"{fr.where}: the highlight starts at {a}: the tree's lines end at "
                                                   f"{line_end}, the label starts at {label}")
        else:   # the row's name, as the tree's
            self.assertTrue(content[0] <= a and b <= content[-1], f"{fr.where} row {y}: lit {a}–{b} past its text "
                                                                    f"{content[0]}–{content[-1]}")
            self.assertTrue(row[a].strip() and row[b].strip(), f"{fr.where} row {y}: the highlight starts or ends on "
                                                               f"a blank cell ({a}–{b}): {fr.plain(y)!r}")
        # no other row in the list is lit end to end like a selection (a failure's own reverse style is not)
        for k in range(y0, y1 + 1):
            if k == y:
                continue
            other = fr.xcells(k)
            stuff = [x for x in range(x0, x1) if other[x].strip() and other[x] not in "█│"]
            lit = rc.lit_runs(fr, k, x0, x1)
            if len(stuff) > 2 and len(lit) == 1 and lit[0][0] <= stuff[0] and lit[0][1] >= stuff[-1]:
                self.fail(f"{fr.where}: row {k} is lit like a second selection: {fr.plain(k)!r}")
        if fr.theme not in rc.NO_COLOR_THEMES:
            shown = {rc.shown_bg(fr.cells(y)[x][1]) for x in range(a, b + 1)}
            self.assertEqual(len(shown), 1, f"{fr.where} row {y}: the highlight shows {len(shown)} colors {sorted(map(str, shown))}")


class SelectedBox(Rule):
    rule = "selected-box"

    def test_the_selected_boxs_title_is_lit_as_one_run_in_one_color(self):
        """The grid's selected box: its title (pointer, name, badges) is one reversed run, one color behind it."""
        for fr in rc.matrix(screens=("grid", "waits", "toast", "flash")):
            self.check(fr, self.assert_title)

    def assert_title(self, fr):
        dash = fr.dash
        pointer = dash.ic("selected")              # the selected box's title mark (settings and lists use "pointer")
        title = dash._ns[dash.sel].title[:8]   # a window in front may cover the rest of it
        # the pointer, then the box's state mark, then its name (shared borders: the mark keeps a run showing)
        ys = [y for y, row in enumerate(fr.text) if f"{pointer} " in row and title in row.split(f"{pointer} ", 1)[1][:len(title) + 4]]
        if not ys:
            self.skipTest(f"{fr.where}: the selected box is not on this page")
        y = ys[0]
        row = cells(fr.plain(y))
        at = next(x for x in range(len(row)) if row[x] == pointer)
        runs = [r for r in rc.lit_runs(fr, y) if r[0] <= at <= r[1]]
        self.assertEqual(len(runs), 1, f"{fr.where} row {y}: the pointer is not lit")
        a, b = runs[0]
        self.assertIn(title[:8], "".join(row[a:b + 1]), f"{fr.where} row {y}: the title is not inside the lit run")
        if fr.theme not in rc.NO_COLOR_THEMES:
            shown = {rc.shown_bg(fr.cells(y)[x][1]) for x in range(a, b + 1)}
            self.assertEqual(len(shown), 1, f"{fr.where} row {y}: the title shows {len(shown)} colors {sorted(map(str, shown))}")


def selected_target(fr) -> tuple | None:
    dash = fr.dash
    kind = rc.SCREENS[fr.screen][2]
    if kind == "trow":
        return ("trow", dash.sel)
    state = {"set": "settings", "wait": "waits", "pick": "picker", "ov": "overview", "info": "info",
             "layout": "layouts", "keyset": "keysets"}[kind]
    v = dash.__dict__.get(state) or {}
    i = v.get("i") if isinstance(v, dict) else None
    if i is None:
        return None
    if kind == "set":
        i %= len(d.SETTINGS)
    return (kind, i)


# ---------- 3. no color-only signals ----------
class NoColorOnly(Rule):
    rule = "no-color-only"

    def test_mono_and_terminal_keep_selection_focus_errors_and_waits_visible(self):
        for theme in rc.NO_COLOR_THEMES:
            for icons in rc.ICON_SETS:
                fr = rc.frame("grid", theme, icons)
                self.check(fr, self.assert_marks)

    def assert_marks(self, fr):
        dash, text = fr.dash, "\n".join(fr.text)
        sel = fr.dash._ns[dash.sel]
        title_row = next(y for y, row in enumerate(fr.text) if sel.title[:20] in row)
        pointer = dash.ic("pointer")
        row = fr.cells(title_row)
        attrs = {(bool(s and s.bold), bool(s and s.reverse), bool(s and s.underline)) for ch, s in row if ch in rc.corners(fr)["h"]}
        other = next(y for y, r in enumerate(fr.text) if "gate web" in r)
        others = {(bool(s and s.bold), bool(s and s.reverse), bool(s and s.underline)) for ch, s in fr.cells(other) if ch in rc.corners(fr)["h"]}
        self.assertTrue(pointer in fr.text[title_row] or attrs != others,
                        f"{fr.where}: the selected box looks like the others without color: {fr.text[title_row]!r}")
        self.assertIn(f"{dash.ic('errors')} 1 error", text, f"{fr.where}: the error count has no mark")
        self.assertIn(dash.ic("asking"), text, f"{fr.where}: the question has no mark")
        self.assertIn(dash.ic("permission"), text, f"{fr.where}: the permission wait has no mark")


# ---------- 4. text ----------
NOUNS = ("process", "error", "agent", "reply", "test", "match", "session", "report", "failure", "command", "monitor",
         "line", "event", "item", "task", "row", "file", "tool", "worker", "page", "minute", "hour", "second", "token")
PLURAL = {"process": "processes", "reply": "replies", "match": "matches"}
BRITISH = re.compile(r"\b(colou?rs?\b(?<!colors)(?<!color)|colour\w*|behaviour\w*|grey\w*|centre\w*|favourite\w*|"
                     r"honour\w*|licence|analys(e|ed|ing)\b|organis\w*|recognis\w*|initialis\w*|summaris\w*|"
                     r"labelled|modelling|travelled|cancelled|cancelling|programme|catalogue)", re.I)
BRITISH_OK = ()   # e.g. GitHub's "cancelled" run status if a screen ever prints it verbatim


class Text(Rule):
    rule = "text"

    def test_counted_nouns_agree_with_their_numbers(self):
        plural = {n: PLURAL.get(n, n + "s") for n in NOUNS}
        one = re.compile(r"(?<![\d.,/:])\b1 (" + "|".join(plural.values()) + r")\b")
        many = re.compile(r"(?<![\d.,/:])\b(0|[2-9]|\d{2,}) (" + "|".join(NOUNS) + r")\b(?!s)")
        for fr in rc.matrix():
            def go(fr):
                for y, row in enumerate(fr.text):
                    self.assertIsNone(one.search(row), f"{fr.where} row {y}: {row!r}")
                    m = many.search(row)
                    self.assertIsNone(m, f"{fr.where} row {y}: {m and m.group(0)!r} in {row!r}")
            self.check(fr, go)

    def test_screen_text_is_american_english(self):
        for fr in rc.matrix():
            def go(fr):
                for y, row in enumerate(fr.text):
                    m = BRITISH.search(row)
                    self.assertTrue(m is None or m.group(0).lower() in BRITISH_OK, f"{fr.where} row {y}: {m and m.group(0)!r}")
            self.check(fr, go)

    def test_every_copy_of_the_help_is_american_english(self):
        """The --help text (the module docstring), HELP, SETTINGS and the keys row are screen text too."""
        copies = {"--help (module docstring)": d.__doc__ or "", "keys_line": d.keys_line(),
                  "HELP": "\n".join(f"{k} {v}" for _, rows in d.HELP for k, v in rows),
                  "SETTINGS": "\n".join(" ".join(map(str, row)) for row in d.SETTINGS)}
        for name, text in copies.items():
            with self.subTest(copy=name):
                found = sorted({m.group(0) for m in BRITISH.finditer(text)} - set(BRITISH_OK))
                if (bug := KNOWN.get(("text", name, "*", "*", "*"))) is not None:
                    self.assertTrue(found, f"KNOWN bug no longer reproduces, remove it from KNOWN: {bug}")
                    continue
                self.assertEqual(found, [], f"{name}: {found}")

    def test_no_broken_glyphs(self):
        for fr in rc.matrix():
            def go(fr):
                for y, row in enumerate(fr.text):
                    self.assertNotIn("�", row, f"{fr.where} row {y}")
                    self.assertFalse(row[:1] in ("️", "‍"), f"{fr.where} row {y}: starts mid-glyph")
                    self.assertNotRegex(row, "[…][️‍]", f"{fr.where} row {y}: a glyph cut at the ellipsis")
            self.check(fr, go)


# ---------- 5. overlays ----------
class Overlays(Rule):
    rule = "overlay"

    def test_title_close_mark_hints_and_full_width_rows(self):
        for fr in rc.matrix(screens=rc.OVERLAY_SCREENS):
            self.check(fr, self.assert_overlay)

    def assert_overlay(self, fr):
        title = rc.SCREENS[fr.screen][1]
        r = rc.overlay_rect(fr, title)
        self.assertIsNotNone(r, f"{fr.where}: no frame titled {title!r}")
        y0, y1, x0, x1 = r
        top = cells(fr.plain(y0))
        mark = fr.dash.ic("close")
        marks = [x for x in range(x0, x1 + 1) if top[x] == mark]
        self.assertEqual(len(marks), 1, f"{fr.where}: close marks on the title row {marks}")
        bar = cells(fr.plain(0))
        quit_off = len(bar) - 1 - next(x for x in range(len(bar) - 1, -1, -1) if bar[x] == mark)
        self.assertEqual(x1 - marks[0], quit_off, f"{fr.where}: the close mark sits {x1 - marks[0]} cells from its "
                                                  f"corner, the top bar's {quit_off}")
        bottom = fr.plain(y1)
        inner = "".join(cells(bottom)[x0 + 1:x1])
        self.assertTrue(inner.strip(rc.corners(fr)["h"] + " "), f"{fr.where}: no hint on the bottom border")
        kind = rc.SCREENS[fr.screen][2]
        if kind is None:
            return
        for y in range(y0 + 1, y1):
            row = cells(fr.plain(y))
            runs = [(a, b, t) for a, b, t in rc.targets(fr, y) if t[0] == kind and x0 < a <= x1]
            if not runs:
                continue
            ids = {tuple(t[:2]) for _, _, t in runs}
            self.assertEqual(len(ids), 1, f"{fr.where} row {y}: several rows' targets {ids}")
            first, last = min(a for a, _, _ in runs), max(b for _, b, _ in runs)
            content = [x for x in range(x0 + 1, x1) if row[x].strip() and row[x] not in ("█", "│", "#", "|")]   # (a bar's)
            self.assertLessEqual(first, content[0], f"{fr.where} row {y}: its first cell is not clickable")
            self.assertGreaterEqual(last, content[-1], f"{fr.where} row {y}: its last cell is not clickable")
            gaps = [x for x in range(first, last + 1) if not any(a <= x <= b for a, b, _ in runs)]
            self.assertEqual(gaps, [], f"{fr.where} row {y}: dead cells in the row {gaps}")

    def test_esc_closes_every_overlay(self):
        for screen in rc.OVERLAY_SCREENS:
            with self.subTest(screen=screen), rc.frozen():
                dash = rc.build(screen)
                self.assertIsNotNone(dash.overlay_name() if hasattr(dash, "overlay_name") else True)
                dash.key("esc")
                self.assertIsNone(dash.overlay_name(), screen)


# ---------- 6. key hints ----------
def help_keys() -> str:
    return " ".join(k for _, rows in d.HELP for k, _ in rows)


def screen_after(dash, k) -> tuple:
    """(what key() returned, the frame drawn after it, the side effects it asked for)."""
    rc.Clock.effects = []
    ns = dash._ns
    ok = dash.key(k)
    if dash.__dict__.get("_ns") is None:   # a key that rebuilds the boxes (f, t): the fixture has no session to poll
        dash._ns = ns
    text = "\n".join("".join(s.text for s in row if not s.control) for row in rc.draw(dash, 160, 45))
    return ok, text, list(rc.Clock.effects)


class KeyHints(Rule):
    rule = "keys"

    def test_every_hint_is_a_handled_key(self):
        """A clickable hint's key does something on that screen (changes the frame, quits, opens, copies), or HELP
        documents it. Keys are pressed with the editor, clipboard and bell stubbed (render_check.frozen)."""
        documented = help_keys()
        names = {"enter": "Enter", "next": "Tab", "prev": "Shift", "up": "↑", "down": "↓", "left": "←", "right": "→",
                 "pgup": "PgUp", "pgdn": "PgDn", " ": "space", "esc": "Esc", "home": "Home", "end": "End"}
        tried = set()   # (screen kind, key): screens that share a keys row are pressed once
        for screen in rc.SCREENS:
            if screen == "saver":
                continue
            fr = rc.frame(screen)
            kind = fr.dash.screen_name()
            hints = sorted({t[1] for y in range(fr.h) for _, _, t in rc.targets(fr, y) if t[0] == "key"} -
                           {k for s, k in tried if s == kind})
            tried |= {(kind, k) for k in hints}

            def go(fr, hints=hints):
                for k in hints:
                    with rc.frozen():
                        dash = rc.build(fr.screen)
                        before = "\n".join("".join(s.text for s in row if not s.control) for row in rc.draw(dash, 160, 45))
                        try:
                            ok, after, effects = screen_after(dash, k)
                        except Exception as e:      # a hint whose key crashes is a bug
                            self.fail(f"{fr.where}: hint {k!r} raised {e!r}")
                    changed = ok is False or after != before or bool(effects)
                    self.assertTrue(changed or names.get(k, k) in documented,
                                    f"{fr.where}: hint {k!r} changes nothing on screen and is not in HELP")
            self.check(fr, go)


class ProgressBar(unittest.TestCase):
    def test_a_progress_bar_shades_in_the_grid_and_the_sidebar(self):
        # (one bar: ▓, 8 cells, the tip's color on the percentage). The box's bar was
        # styled but rich's panel border laid the status's own style over it (one flat color), and the tree's row
        # was never styled.
        for theme in ("solarized", "phosphor", "dracula"):
            for view in ("grid", "tree"):
                with self.subTest(theme=theme, view=view), rc.frozen():
                    dash = rc.frame_dash(theme=theme)
                    dash.a.truecolor = True
                    dash.sidebar = view == "tree"
                    # (wide enough for the gate's whole status as its tail on the line it shares with the box under
                    # it, beside that box's name: shared borders)
                    w = 220
                    rc.draw(dash, w, 45)
                    dash.sel = "b1"                       # the gate at 3/10: its box in the grid, its row in the sidebar
                    fr = rc.Frame(view, theme, "emoji", w, 45, dash, rc.draw(dash, w, 45))
                    rows = [y for y in range(fr.h) if "3/10" in fr.plain(y)]
                    self.assertEqual(len(rows), 1, rows)                  # (the sidebar's row, or the box's: the box under it shares a line)
                    for y in rows:   # 3/10 of 8 cells: 2 filled, each its own shade, the percentage in the tip's
                        cells = [(ch, str(s.color.triplet.hex) if s and s.color and s.color.triplet else None) for ch, s in fr.cells(y)]
                        shades = [c for ch, c in cells if ch == "▓"]
                        self.assertEqual(len(shades), 2, fr.plain(y))
                        self.assertEqual(len(set(shades)), 2, f"{fr.where} row {y}: one flat color {shades}")
                        pct = next(i for i in range(len(cells) - 2) if [c for c, _ in cells[i:i + 3]] == ["3", "0", "%"])
                        self.assertEqual(cells[pct][1], shades[-1], f"{fr.where} row {y}: the percentage is not the tip's color")


# ---------- 7. motion ----------
class Motion(Rule):
    rule = "motion"
    STEPS = (0.0, 0.1, 0.25, 0.5, 1.0)        # a style turns at its own rate: some frames last longer than 0.1 s

    def frames(self, screen, theme, motion, style=None):
        with rc.frozen():
            dash = rc.build(screen, "emoji", theme)
            dash.a.motion, dash.a.animate, dash.a.truecolor = motion, True, True
            if style is not None:
                dash.a.spinner_style = style
            out = []
            for t in self.STEPS:
                rc.Clock.now = rc.T0 + t
                lines = rc.draw(dash, 160, 45)
                # the header's clock ticks on its own: masked, so only motion is compared
                out.append([re.sub(r"\b\d\d:\d\d:\d\d\b", "hh:mm:ss", "".join(s.text for s in row if not s.control))
                            for row in lines])
        return out

    def test_spinners_turn_with_motion_full_and_hold_still_without(self):
        styles = [None]
        if "spinner_style" in [k for k, *_ in d.SETTINGS]:
            with rc.frozen():
                styles = list(rc.build("grid").setting_choices("spinner_style"))
        for screen in ("grid", "tree"):
            for theme in ("phosphor", "mono"):
                # every style on the tree in phosphor; the default elsewhere (a style is a frame table, not a layout)
                for style in styles if (screen, theme) == ("tree", "phosphor") else styles[:1]:
                    fr = rc.frame(screen, theme)

                    def go(fr, style=style):
                        frames = self.frames(fr.screen, fr.theme, "full", style)
                        for f in frames:
                            self.assertEqual([cell_len(r) for r in f], [fr.w] * fr.h, f"{fr.where} {style}: widths moved")
                        self.assertGreater(len({f[-1][:8] for f in frames}), 1, f"{fr.where} {style}: the header's spinner did not turn")
                        y = next(y for y, r in enumerate(frames[0]) if "test:all" in r)
                        end = y                         # the tree row, or the box to its bottom border
                        if fr.screen != "tree":
                            # (shared borders: its corners may be junctions; its status is its tail, on its bottom line)
                            x = max(frames[0][y].rfind(c, 0, frames[0][y].index("test:all")) for c in "┌╭+├┼┬")
                            end = next(k for k in range(y + 1, len(frames[0])) if frames[0][k][x] in "└╰+├┼┴")
                        box = range(y, end + 1)
                        self.assertGreater(len({tuple(f[k] for k in box) for f in frames}), 1,
                                           f"{fr.where} {style}: the running command's spinner did not turn")
                        if style == styles[0]:          # Motion off draws no spinner, whatever its style
                            still = self.frames(fr.screen, fr.theme, "off", style)
                            self.assertEqual(len({tuple(f) for f in still}), 1, f"{fr.where}: Motion off, yet the frame changed")
                    with self.subTest(style=style):
                        self.check(fr, go)


# ---------- 8. theme and icon-set independence ----------
SQUARE = "┌─┐││└─┘"


class Independence(Rule):
    rule = "independence"

    def test_every_theme_draws_the_same_text(self):
        """Across themes only the box glyphs and the theme's own name differ, cell for cell."""
        for screen in rc.SCREENS:
            if screen == "saver":
                continue
            ref = rc.frame(screen, "phosphor")
            for theme in rc.THEMES[1:]:
                fr = rc.frame(screen, theme)
                def go(fr, ref=ref):
                    b = fr.box()
                    mine = b.top_left + b.top + b.top_right + b.mid_left + b.mid_right + b.bottom_left + b.bottom + b.bottom_right
                    j = d.JOINTS[fr.dash.th["box"]]   # and where the lines meet (shared borders): ┬ ┴ ├ ┤ ┼ in its glyphs
                    mine += "".join(j[k] for k in ("top_divider", "bottom_divider", "row_left", "row_right", "row_cross"))
                    same = dict(zip(SQUARE + "┬┴├┤┼", mine))
                    names = re.compile("|".join(sorted(map(re.escape, rc.THEMES), key=len, reverse=True)))
                    glyphs = set(SQUARE + "┬┴├┤┼") | set(mine)
                    for y in range(fr.h):
                        r, m = ref.plain(y), fr.plain(y)
                        if names.search(r) or names.search(m):
                            # a theme's name (the header, the help's theme list) shifts the row by its length:
                            # compare the words, without the names, the box glyphs or the padding
                            words = lambda s: " ".join("".join(ch for ch in names.sub("THEME", s) if ch not in glyphs).split())
                            self.assertEqual(words(r), words(m), f"{fr.where} row {y} differs from phosphor:\n{r!r}\n{m!r}")
                            continue
                        diff = [x for x, (p, q) in enumerate(zip(cells(r), cells(m))) if p != q and same.get(p) != q]
                        self.assertEqual(diff, [], f"{fr.where} row {y} differs from phosphor at {diff[:5]}:\n{r!r}\n{m!r}")
                self.check(fr, go)

    def test_boxes_sit_in_the_same_place_in_every_icon_set(self):
        for screen in rc.SCREENS:
            if screen == "saver":
                continue
            for size in ((80, 24), (160, 45)):
                ref = rc.frame(screen, "phosphor", "emoji", size)
                for icons in rc.ICON_SETS[1:]:
                    fr = rc.frame(screen, "phosphor", icons, size)
                    def go(fr, ref=ref):
                        where = lambda f: {(y, x) for y in range(f.h) for x, ch in enumerate(cells(f.plain(y))) if ch and ch in "┌┐└┘"}
                        # (the tree's last branch is └─ in emoji and `- in ascii: not a corner, and in the same place)
                        moved = {(y, x) for y, x in where(fr) ^ where(ref) if cells(fr.plain(y))[x] != "`"}
                        self.assertEqual(moved, set(), f"{fr.where}: box corners moved from emoji's")
                    self.check(fr, go)


if __name__ == "__main__":
    unittest.main()
