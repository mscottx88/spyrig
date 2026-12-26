"""Help (?), settings (o) and info (i) navigate and look alike. One suite, run on each screen's rendered frame: Tab lands on a heading in view, lit as one run in one
color; on a heading ← folds and → unfolds; Space on an item folds its group onto the heading; - / = fold and unfold all;
↑↓ never stop on an open heading; a blank line above every heading but the topmost; a click on a heading puts the
cursor there. The model is the comment block beside KEY_SCREENS in spyrig/helptext.py.
"""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_check as rc                     # noqa: E402
from render_check import d                    # noqa: E402

W, H = 160, 45
SCREENS = ("help", "settings", "info")
INFO_LABELS = {"tasks": "Background tasks & monitors", "lock": "Test lock · test-lock.sh"}


def open_screen(screen: str) -> d.Dashboard:
    dash = rc.frame_dash()
    if screen == "info":
        dash.scan_test_lock = lambda *a, **k: None
        dash.lock_info = {"holders": [], "waiters": []}   # a second section: the test lock, free
    rc.SCREENS[screen][0](dash, "emoji", "phosphor")
    return dash


def groups(dash: d.Dashboard, screen: str) -> list[tuple[str, str]]:
    """(cursor name, heading label) of each group, top to bottom."""
    if screen == "help":
        return [(g, g) for g, _ in dash.help_groups()]
    if screen == "settings":
        return [(name, name) for name, _ in d.SETTING_SECTIONS]
    return [(sec, INFO_LABELS[sec]) for sec in ("tasks", "lock")]


def cursor(dash: d.Dashboard, screen: str):
    """The heading under the cursor (None on an item)."""
    if screen == "help":
        at = dash.__dict__.get("help_at")
        return dash.help_groups()[at[1]][0] if at and at[0] == "head" else None
    return (dash.settings if screen == "settings" else dash.info).get("head")


def frame(dash: d.Dashboard, screen: str) -> rc.Frame:
    lines = rc.draw(dash, W, H)
    if screen == "info":                       # the panel reads the lock afresh: keep the fixture's
        dash.lock_info = {"holders": [], "waiters": []}
        lines = rc.draw(dash, W, H)
    return rc.Frame(screen, "phosphor", "emoji", W, H, dash, lines)


def heading_rows(fr: rc.Frame, label: str) -> list[int]:
    """Rows showing the group's heading (open ▾ or folded ▸)."""
    marks = (fr.dash.ic("fold_open"), fr.dash.ic("fold_closed"))
    return [y for y in range(fr.h) if any(f"{m} {label}" in fr.plain(y) for m in marks)]


class GroupNav(unittest.TestCase):
    def setUp(self):
        fz = rc.frozen()
        fz.__enter__()
        self.addCleanup(fz.__exit__, None, None, None)

    def each(self):
        """Each screen, opened fresh (the messages name the screen)."""
        return [(screen, open_screen(screen)) for screen in SCREENS]

    def press(self, dash, screen, *keys):
        for k in keys:
            dash.key(k)
            frame(dash, screen)                  # each key acts on the frame drawn before it, as on screen

    def test_tab_lands_on_a_heading_in_view_lit_as_one_run_in_one_color(self):
        for screen, dash in self.each():
            frame(dash, screen)
            names = dict(groups(dash, screen))
            for _ in range(3):
                self.press(dash, screen, "next")
                name = cursor(dash, screen)
                self.assertIn(name, names, f"{screen}: Tab left the cursor on {name!r}, not a heading")
                fr = frame(dash, screen)
                ys = heading_rows(fr, names[name])
                self.assertEqual(len(ys), 1, f"{screen}: the heading {name!r} is not in view")
                row = fr.plain(ys[0])
                x = row.index(names[name])
                x0, x1 = row.rindex("│", 0, x), row.index("│", x)              # inside the overlay's borders
                runs = rc.lit_runs(fr, ys[0], x0 + 1, x1 - 1)
                self.assertEqual(len(runs), 1, f"{screen}: {name!r} lit as {runs}: {fr.plain(ys[0])!r}")
                (a, b), = runs
                shown = {rc.shown_bg(fr.cells(ys[0])[x][1]) for x in range(a, b + 1)}
                self.assertEqual(len(shown), 1, f"{screen}: {name!r} lit in {sorted(map(str, shown))}")

    def test_left_folds_and_right_unfolds_on_a_heading(self):
        for screen, dash in self.each():
            frame(dash, screen)
            self.press(dash, screen, "next")
            name = cursor(dash, screen)
            label = dict(groups(dash, screen))[name]
            closed, opened = dash.ic("fold_closed"), dash.ic("fold_open")
            self.press(dash, screen, "left")
            fr = frame(dash, screen)
            self.assertTrue(any(f"{closed} {label} (" in fr.plain(y) for y in range(fr.h)), f"{screen}: ← did not fold")
            self.assertEqual(cursor(dash, screen), name)                       # the cursor stays on the heading
            self.press(dash, screen, "right")
            fr = frame(dash, screen)
            self.assertTrue(any(f"{opened} {label}" in fr.plain(y) for y in range(fr.h)), f"{screen}: → did not unfold")
            self.assertEqual(cursor(dash, screen), name)

    def test_space_on_an_item_folds_its_group_onto_its_heading(self):
        for screen, dash in self.each():
            frame(dash, screen)
            self.assertIsNone(cursor(dash, screen))                            # it opens on an item (help: a key row)
            self.press(dash, screen, " ")
            name = cursor(dash, screen)
            first = groups(dash, screen)[0]
            self.assertEqual(name, first[0])
            fr = frame(dash, screen)
            self.assertTrue(heading_rows(fr, first[1]))
            self.assertIn(f"{dash.ic('fold_closed')} {first[1]} (", fr.plain(heading_rows(fr, first[1])[0]))

    def test_minus_folds_and_equals_unfolds_every_group(self):
        for screen, dash in self.each():
            frame(dash, screen)
            self.press(dash, screen, "-")
            fr = frame(dash, screen)
            for _, label in groups(dash, screen):
                ys = heading_rows(fr, label)
                self.assertTrue(ys, f"{screen}: {label!r} not shown folded")
                self.assertIn(f"{dash.ic('fold_closed')} {label} (", fr.plain(ys[0]))
            self.press(dash, screen, "=")
            fr = frame(dash, screen)
            self.assertFalse([y for y in range(fr.h) for _, label in groups(dash, screen)
                              if f"{dash.ic('fold_closed')} {label} (" in fr.plain(y)], f"{screen}: = left a group folded")

    def test_up_and_down_never_stop_on_an_open_heading(self):
        for screen, dash in self.each():
            frame(dash, screen)
            if screen == "help":                 # from the first group's last key row, ↓ goes to the next group's first
                g0 = len(dash.help_groups()[0][1])
                dash.help_at = ("item", 0, g0 - 1)
                self.press(dash, screen, "down")
                self.assertEqual(dash.help_at, ("item", 1, 0))
                self.press(dash, screen, "up")
                self.assertEqual(dash.help_at, ("item", 0, g0 - 1))
            elif screen == "settings":
                last = max(n for n, (k, *_) in enumerate(d.SETTINGS) if d.SETTING_SECTION[k] == "Display")
                dash.settings["i"] = last
                self.press(dash, screen, "down")
                self.assertIsNone(cursor(dash, screen))
                self.assertEqual(d.SETTING_SECTION[d.SETTINGS[dash.settings["i"]][0]], "Boxes")   # past the heading
                self.press(dash, screen, "up")
                self.assertEqual(dash.settings["i"], last)
            else:
                self.press(dash, screen, "end")
                last = dash.info["i"]
                self.press(dash, screen, "down")
                self.assertEqual((cursor(dash, screen), dash.info["i"]), (None, last))   # the open lock heading: no stop
                self.press(dash, screen, "next")
                self.assertEqual(cursor(dash, screen), "lock")                  # Tab reaches it
                self.press(dash, screen, "up")
                self.assertEqual((cursor(dash, screen), dash.info["i"]), (None, last))   # ↑ from it: the item above

    def test_a_folded_group_is_one_stop_and_arrows_walk_past_it_both_ways(self):
        """(the blank line above a folded heading was a stop in settings). With each group folded in turn, ↓ from
        the top visits every stop once, the folded heading among them, and ↑ from the bottom visits the same stops in
        reverse; a fold then ↑ then ↓ comes back to the folded heading."""
        def pos(dash, screen):
            if screen == "help":
                at = dash.help_at
                return ("head", dash.help_groups()[at[1]][0]) if at[0] == "head" else ("item", at[1] * 1000 + at[2])
            v = dash.settings if screen == "settings" else dash.info
            return ("head", v["head"]) if v.get("head") else ("item", v["i"])

        def walk(dash, screen, k):
            seen = [pos(dash, screen)]
            for _ in range(200):
                dash.key(k)                      # no fold changes on the walk: the stops drawn last still hold
                if pos(dash, screen) == seen[-1]:
                    return seen
                seen.append(pos(dash, screen))
            self.fail(f"{screen}: {k} never reached the end")

        for screen in ("help", "settings", "info"):
            gs = groups(open_screen(screen), screen)
            if screen == "help":                 # eleven groups, ~100 rows: the first, a middle and the last group
                gs = [gs[0], gs[len(gs) // 2], gs[-1]]
            for name, _label in gs:
                with self.subTest(screen=screen, folded=name):
                    dash = open_screen(screen)
                    frame(dash, screen)
                    self.press(dash, screen, "home", "prev")   # the first group's heading (Tab past the last group
                    for _ in range(20):                       # goes on to the next window); Tab to the group's, then fold it
                        if cursor(dash, screen) == name:
                            break
                        self.press(dash, screen, "next")
                    self.press(dash, screen, "left")
                    self.assertEqual(cursor(dash, screen), name)
                    self.press(dash, screen, "up")
                    if pos(dash, screen) != ("head", name):      # (the topmost group has nothing above it)
                        self.press(dash, screen, "down")
                        self.assertEqual(pos(dash, screen), ("head", name), "↑ then ↓ does not come back to the fold")
                    self.press(dash, screen, "home")
                    down = walk(dash, screen, "down")
                    up = walk(dash, screen, "up")
                    self.assertEqual(up, down[::-1])
                    self.assertEqual(down.count(("head", name)), 1)
                    self.assertTrue(all(isinstance(p[1], int) for p in down if p[0] == "item"), down)
                    self.assertEqual(down[0], up[-1])

    def test_help_shows_a_cursor_on_its_key_rows_and_the_view_follows_it(self):
        """Each key row is an
        item: the one under the cursor shows ▶ and is lit as one run in one color; ↓ moves it a row; End goes to the
        last row and the view scrolls there; the wheel scrolls with the cursor kept in view."""
        dash = open_screen("help")
        pointer = dash.ic("pointer")

        def lit_row(fr):
            ys = [y for y in range(fr.h) if f"{pointer} " in fr.plain(y) and "│" in fr.plain(y)]
            self.assertEqual(len(ys), 1, f"one cursor row, got {[fr.plain(y) for y in ys]}")
            row = fr.plain(ys[0])
            x0 = row.index("│", 0) if row.count("│") >= 2 else 0
            x0, x1 = row.index("│"), row.rindex("│")
            runs = rc.lit_runs(fr, ys[0], x0 + 1, x1 - 2)
            self.assertEqual(len(runs), 1, f"lit as {runs}: {row!r}")
            (a, b), = runs
            self.assertEqual(len({rc.shown_bg(fr.cells(ys[0])[x][1]) for x in range(a, b + 1)}), 1)
            return ys[0], row

        fr = frame(dash, "help")
        y0, row0 = lit_row(fr)
        key0 = dash.help_groups()[0][1][0][0].split()[0]
        self.assertIn(key0, row0)                                             # the first key row
        self.press(dash, "help", "down")
        y1, row1 = lit_row(frame(dash, "help"))
        self.assertGreater(y1, y0)
        self.press(dash, "help", "end")
        fr = frame(dash, "help")
        y2, row2 = lit_row(fr)                                                # in view after scrolling
        last = dash.help_groups()[-1][1][-1][1][:20]
        self.assertIn(last, row2)
        self.assertGreater(dash.help_top, 0)
        for _ in range(60):                                                   # the wheel up: the cursor stays in view
            dash.mouse_wheel(-1, {})
        lit_row(frame(dash, "help"))
        self.assertEqual(dash.help_top, 0)

    def test_a_blank_line_above_every_heading_but_the_topmost(self):
        for screen, dash in self.each():
            fr = frame(dash, screen)
            ys = sorted(y for _, label in groups(dash, screen) for y in heading_rows(fr, label))
            self.assertGreaterEqual(len(ys), 2, f"{screen}: fewer than two headings in view")
            for y in ys[1:]:
                x = min(fr.plain(y).index(m) for m in (dash.ic("fold_open"), dash.ic("fold_closed")) if m in fr.plain(y))
                above = fr.plain(y - 1)[x:x + 30]
                self.assertEqual(above.strip(), "", f"{screen}: no blank line above {fr.plain(y).strip()!r}: {above!r}")

    def test_a_click_on_a_heading_toggles_it_and_puts_the_cursor_there(self):
        for screen, dash in self.each():
            fr = frame(dash, screen)
            name, label = groups(dash, screen)[1]
            y = heading_rows(fr, label)[0]
            x = fr.plain(y).index(label)
            ev = d.Mouse("press", x, y)
            ev.hit = d.hit_at(fr.lines, x, y)
            dash.key(ev)                                                       # a real press on the heading's text
            self.assertEqual(cursor(dash, screen), name)
            fold = dash.__dict__.get({"help": "_help_fold", "settings": "_set_fold", "info": "_info_fold"}[screen])
            self.assertIn(name, fold)

    def test_the_footers_use_one_wording(self):
        for screen, dash in self.each():
            fr = frame(dash, screen)
            text = "\n".join(fr.plain(y) for y in range(fr.h))
            for want in ("Tab group", "/ search"):
                self.assertIn(want, text, f"{screen}: footer or keys row lacks {want!r}")
            self.assertIn("Tab group", d.screen_keys(screen, "symbols"))


class OneSearch(GroupNav):
    """Help, settings and info use the one / search every other screen has (Search, list_search_key). Each test here failed on their own copies of it."""
    def tearDown(self):
        d.TEXT_ENTRY.clear()

    def text(self, dash, screen) -> str:
        fr = frame(dash, screen)
        return "\n".join(fr.plain(y) for y in range(fr.h))

    def search(self, dash, screen, word, keep=True):
        self.press(dash, screen, "/", *[d.Typed(c) for c in word], *(["enter"] if keep else []))

    def test_tab_with_a_kept_search_keeps_help_open_and_moves(self):
        """Help's Tab with a kept search closed help (its moves lacked Tab); now it moves a row, as settings' does
        while a search shows its matches (no heading is a stop then)."""
        for screen, dash in self.each():
            frame(dash, screen)
            self.search(dash, screen, "e")
            before = (dash.help_at if screen == "help" else dict(getattr(dash, screen)))
            self.press(dash, screen, "next")
            self.assertIsNotNone(dash.overlay_name(), f"{screen}: Tab with a kept search closed it")
            if screen == "help":
                self.assertNotEqual(dash.help_at, before, "help: Tab did not move")
                self.assertEqual(dash.help_at[0], "item")

    def test_tab_while_typing_in_help_keeps_it_open_and_letters_are_keys_after(self):
        """Tab while typing in help closed it and left TEXT_ENTRY set: h j k l stayed typed text afterwards."""
        dash = open_screen("help")
        frame(dash, "help")
        self.press(dash, "help", "/", d.Typed("z"), "next")
        self.assertTrue(dash.help, "Tab while typing closed help")
        self.assertIn("/ z_", self.text(dash, "help"))                    # still typing
        self.press(dash, "help", "esc")                                  # clears the search
        self.assertTrue(dash.help); self.assertFalse(d.TEXT_ENTRY.is_set())
        self.press(dash, "help", "esc")                                  # then closes
        self.assertFalse(dash.help); self.assertFalse(d.TEXT_ENTRY.is_set())
        dash = open_screen("help")
        frame(dash, "help")
        self.press(dash, "help", "/", d.Typed("z"), "enter", "x")        # a key help does not use: it stays (D2)...
        self.assertTrue(dash.help); self.assertFalse(d.TEXT_ENTRY.is_set())    # ...and letters are keys again

    def test_a_click_while_typing_ends_the_typing(self):
        """A click while typing in settings or info left the typing flag and TEXT_ENTRY set (q stayed typed text)."""
        for screen, hit in (("settings", ("set", 2)), ("info", ("info", 0))):
            dash = open_screen(screen)
            frame(dash, screen)
            self.search(dash, screen, "e", keep=False)
            self.assertTrue(d.TEXT_ENTRY.is_set())
            ev = d.Mouse("press", 80, 20)                                # inside its window
            ev.hit = {"area": screen, "hit": hit}
            dash.key(ev)
            self.assertFalse(d.TEXT_ENTRY.is_set(), f"{screen}: a click left TEXT_ENTRY set")
            self.assertIsNotNone(dash.overlay_name())
            dash.key("q")                                                # a key again, not typed text: closes
            self.assertIsNone(dash.overlay_name(), f"{screen}: q was typed after the click")

    def test_pasting_esc_types_the_letters(self):
        """A pasted "esc" (Typed) cleared the search instead of typing e, s, c."""
        for screen, dash in self.each():
            frame(dash, screen)
            self.press(dash, screen, "/", d.Typed("esc"))
            self.assertIsNotNone(dash.overlay_name(), screen)
            self.assertIn("/ esc_", self.text(dash, screen), f"{screen}: a pasted esc was not typed")

    def test_the_footer_says_esc_clear_while_a_search_is_typed_or_kept(self):
        """Info's footer said "Esc close" with a search kept, though Esc clears it first."""
        def footers(dash, screen) -> str:   # the overlay's bottom border (the keys row on top is the screen's own)
            fr = frame(dash, screen)
            return "\n".join(fr.plain(y) for y in range(fr.h)   # (┤: info's, its details docked under it)
                             if "Esc" in fr.plain(y) and ("┘" in fr.plain(y) or "┤" in fr.plain(y)))

        for screen, dash in self.each():
            frame(dash, screen)
            self.assertIn("Esc close", footers(dash, screen), screen)
            self.press(dash, screen, "/", d.Typed("e"))
            self.assertIn("Esc clear", footers(dash, screen), f"{screen}: typing")
            self.press(dash, screen, "enter")
            text = footers(dash, screen)
            self.assertIn("Esc clear", text, f"{screen}: kept")
            self.assertNotIn("Esc close", text, f"{screen}: kept")


class OneStepper(GroupNav):
    """help, settings and info step with one grouped_step: PgUp / PgDn a page from wherever the cursor is, = the same
    on all three."""
    def test_pgdn_from_an_open_heading_moves_a_page_not_to_the_end(self):
        """Help's PgDn on an open heading jumped to the last row; now it moves a page from the heading."""
        dash = open_screen("help")
        frame(dash, "help")
        self.press(dash, "help", "next")                                 # the second group's open heading
        self.assertEqual(dash.help_at, ("head", 1))
        stops = dash.help_stops()
        self.press(dash, "help", "pgdn")
        page = max(1, dash._help_room - 1)
        self.assertEqual(stops.index(dash.help_at), stops.index(("item", 1, 0)) + page - 1)
        self.assertNotEqual(dash.help_at, stops[-1])

    def test_equals_on_a_folded_heading_goes_to_its_first_item(self):
        """= on a folded heading lands on that group's first item on every screen (info kept its old selection)."""
        for screen, dash in self.each():
            frame(dash, screen)
            self.press(dash, screen, "down", "down", " ")                # an item, then fold its group
            name = cursor(dash, screen)
            self.assertIsNotNone(name, screen)
            self.press(dash, screen, "=")
            self.assertIsNone(cursor(dash, screen), f"{screen}: = left the cursor on the heading")
            if screen == "help":
                self.assertEqual(dash.help_at, ("item", 0, 0))
            elif screen == "settings":
                self.assertEqual(dash.settings["i"], 0)
            else:
                self.assertEqual(dash.info["i"], 0)

    def test_equals_keeps_the_cursor_on_its_item(self):
        """= with the cursor on an item leaves it there (another group unfolding above it included)."""
        for screen, dash in self.each():
            frame(dash, screen)
            where = lambda: dash.help_at if screen == "help" else getattr(dash, screen)["i"]
            self.press(dash, screen, "down")
            before = where()
            self.press(dash, screen, "=")
            self.assertEqual((cursor(dash, screen), where()), (None, before), screen)

if __name__ == "__main__":
    unittest.main()
