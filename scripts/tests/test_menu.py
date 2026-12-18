"""The menu bar: keys, mouse, drawing."""
import io, random, re, sys, unittest, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from spyrig import menu as m
import dashboard as d
from rich.cells import cell_len

WIDTHS = (40, 52, 80, 120, 250)
I, SEP, USED = m.Item, m.SEP, m.USED


def menus():
    return [
        m.Menu("&File", [I("&Open session…", key="s", action="open"), I("&Record", key="R", action="rec", check=False), SEP,
                         I("&Print", action="print", enabled=False), I("&Quit", key="q", action="quit")]),
        m.Menu("&View", [I("&Tree", action="tree", radio=True), I("&Grid", action="grid", radio=False), SEP,
                         I("T&heme", submenu=[I(t, action=t, radio=t == "nord") for t in d.THEMES]),
                         I("&More", submenu=lambda: [I("&Deep", submenu=[I("end", action="end")]), I("alpha", action="alpha"),
                                                     I("apple", action="apple")])]),
        m.Menu("&Process", lambda: [I("&Zoom", key="⏎", action="zoom")]),
        m.Menu("&Tools", [I("none", enabled=False), SEP]),
        m.Menu("&Window", [I(f"session {i} 日本 🏃", key="Ctrl+↑", action=i) for i in range(60)]),
        m.Menu("&Help", []),
    ]


def make(W=100, H=30, theme="dracula", icons="symbols", x=0, y=1, width=None, **kw):
    b = m.MenuBar(kw.pop("menus", menus()), d.THEMES[theme], icons, **kw)
    b.place(x, y, W if width is None else width, W, H)
    return b


def ev(kind, x, y, button=0):
    return d.Mouse(kind, x, y, button)


def at(b, label, level=None):
    """The cell in the middle of an item's label, in the open drop-downs."""
    for n, lv in enumerate(b.levels):
        for j, i in enumerate(lv.items):
            if (level is None or n == level) and not i.sep and m.mnemonic(i.label)[0] == label:
                b.lay()
                px, py, w, _h = lv.rect
                return px + w // 2, py + 1 + j - lv.top
    raise AssertionError(label)


def title(b, i):
    _m, x, w = b.shown[i]
    return x + w // 2, b.geom[1]


def selected(b):
    lv = b.levels[-1]
    return m.mnemonic(lv.items[lv.sel].label)[0] if lv.sel >= 0 else None


class Keys(unittest.TestCase):
    def test_closed_it_takes_nothing_but_f10_and_its_alt_letters(self):
        b = make()
        for k in ("a", "q", "up", "enter", "esc", " ", "alt_z", "focus_in"):
            self.assertIsNone(b.handle(k), k)
        self.assertFalse(b.active)
        self.assertEqual(b.handle("alt_v"), USED)
        self.assertEqual((b.bar, selected(b)), (1, "Tree"))

    def test_open_it_takes_every_key_but_focus_reports(self):
        b = make(); b.handle("alt_f")
        for k in ("z", "!", "f5", "ctrl_left", "next", "backspace", "\x7f", d.Typed("7"), "alt_z"):
            self.assertEqual(b.handle(k), USED, k)
        self.assertIsNone(b.handle("focus_out"))
        self.assertEqual((b.bar, len(b.levels)), (0, 1))

    def test_f10_focuses_the_bar_and_leaves_it(self):
        b = make()
        self.assertEqual(b.handle("f10"), USED)
        self.assertEqual((b.bar, b.levels), (0, []))
        b.handle("left"); self.assertEqual(b.bar, 5)
        b.handle("right"); b.handle("right"); self.assertEqual((b.bar, b.levels), (1, []))
        b.handle("end"); self.assertEqual(b.bar, 5)
        b.handle("home"); self.assertEqual(b.bar, 0)
        b.handle("f10"); self.assertFalse(b.active)
        b.handle("f10"); b.handle("up"); self.assertEqual(selected(b), "Quit")
        b.handle("f10"); self.assertFalse(b.active)
        b.handle("f10"); b.handle("p"); self.assertEqual(selected(b), "Zoom")
        b.handle("esc"); b.handle("f10"); b.handle("esc"); self.assertFalse(b.active)

    def test_up_and_down_skip_separators_and_disabled_items_and_wrap(self):
        b = make(); b.handle("alt_f")
        seen = []
        for _ in range(4):
            seen.append(selected(b)); b.handle("down")
        self.assertEqual(seen, ["Open session…", "Record", "Quit", "Open session…"])
        b.handle("home"); b.handle("up"); self.assertEqual(selected(b), "Quit")
        b.handle("home"); self.assertEqual(selected(b), "Open session…")
        b.handle("end"); self.assertEqual(selected(b), "Quit")

    def test_left_and_right_change_menu_or_enter_and_leave_a_submenu(self):
        b = make(); b.handle("alt_f")
        b.handle("right"); self.assertEqual(b.bar, 1)
        b.handle("end"); b.handle("right"); self.assertEqual((b.bar, len(b.levels), selected(b)), (1, 2, "Deep"))
        b.handle("enter"); self.assertEqual((len(b.levels), selected(b)), (3, "end"))
        b.handle("left"); self.assertEqual((len(b.levels), selected(b)), (2, "Deep"))
        b.handle("esc"); self.assertEqual((len(b.levels), selected(b)), (1, "More"))
        b.handle("right"); b.handle("down"); b.handle("right")               # a plain item: the next menu
        self.assertEqual((b.bar, len(b.levels)), (2, 1))
        b.handle("left"); b.handle("left"); b.handle("left"); self.assertEqual(b.bar, 5)   # wraps
        b.handle("esc"); self.assertFalse(b.active)

    def test_enter_and_space_choose_and_close(self):
        for k in ("enter", " "):
            b = make(); b.handle("alt_f"); b.handle("end")
            got = b.handle(k)
            self.assertEqual((got.action, b.active, b.levels), ("quit", False, []))

    def test_a_letter_chooses_by_mnemonic_or_steps_through_first_letters(self):
        b = make(); b.handle("alt_f")
        self.assertEqual(b.handle("Q").action, "quit")
        b.handle("alt_f"); self.assertEqual(b.handle("p"), USED)              # disabled
        self.assertTrue(b.active)
        b.handle("alt_v"); self.assertEqual(b.handle(d.Typed("h")), USED)     # a submenu opens
        self.assertEqual((len(b.levels), selected(b)), (2, "phosphor"))
        b.handle("alt_v"); b.handle("m"); b.handle("a"); self.assertEqual(selected(b), "alpha")
        b.handle("a"); self.assertEqual(selected(b), "apple")
        b.handle("a"); self.assertEqual(selected(b), "alpha")
        self.assertEqual(b.handle("enter").action, "alpha")

    def test_a_menu_with_nothing_to_choose_is_safe(self):
        for k in ("alt_t", "alt_h"):
            b = make(); b.handle(k)
            for key in ("up", "down", "home", "end", "pgup", "pgdn", "enter", " ", "n"):
                self.assertEqual(b.handle(key), USED)
                self.assertEqual(b.levels[-1].sel, -1)
            b.handle(ev("wheel_down", 1, 1))
            self.assertTrue(b.drops())
        b = make(menus=[])
        self.assertEqual([b.handle(k) for k in ("f10", "alt_f", "down")], [None] * 3)
        self.assertEqual(b.row().cell_len, 100)

    def test_state_is_read_when_a_menu_opens(self):
        now = {"theme": "nord", "can": False, "wins": ["one"]}
        b = make(menus=[m.Menu("&A", [I(lambda: now["theme"], check=lambda: now["can"], enabled=lambda: now["can"], action=len),
                                      I("w", submenu=lambda: [I(w, action=w) for w in now["wins"]])])])
        b.handle("alt_a")
        self.assertEqual([(i.label, i.check, i.enabled) for i in b.levels[0].items], [("nord", False, False), ("w", None, True)])
        now.update(theme="mono", can=True, wins=["one", "two"])
        self.assertEqual(b.levels[0].items[0].label, "nord")                  # as it was when it opened
        b.handle("right"); self.assertEqual([i.label for i in b.levels[1].items], ["one", "two"])
        b.handle("alt_a")
        self.assertEqual((b.levels[0].items[0].label, b.levels[0].items[0].check), ("mono", True))
        self.assertIs(b.handle("enter").action, len)                          # an action is never called here


class Mice(unittest.TestCase):
    def click(self, b, x, y):
        return b.handle(ev("press", x, y)), b.handle(ev("release", x, y))

    def test_a_click_opens_switches_and_closes(self):
        b = make()
        self.assertEqual(self.click(b, *title(b, 0)), (USED, USED))
        self.assertEqual((b.bar, len(b.levels)), (0, 1))
        self.click(b, *title(b, 1)); self.assertEqual(b.bar, 1)
        self.click(b, *title(b, 1)); self.assertFalse(b.active)               # again: closes
        self.click(b, *title(b, 1))
        self.assertEqual(self.click(b, 90, 25), (USED, USED)); self.assertFalse(b.active)
        self.assertEqual(self.click(b, 90, 25), (None, None))                 # not the menu's any more
        self.assertIsNone(b.handle(ev("wheel_down", *title(b, 0))))
        self.assertIsNone(b.handle(ev("press", *title(b, 0), button=2)))

    def test_a_click_on_an_item_runs_it_on_release(self):
        b = make(); self.click(b, *title(b, 0))
        got = self.click(b, *at(b, "Quit"))
        self.assertEqual((got[0], got[1].action, b.active), (USED, "quit", False))
        self.click(b, *title(b, 0))
        what = "Print"                                                        # disabled: stays open
        self.assertEqual(self.click(b, *at(b, what)), (USED, USED)); self.assertTrue(b.active)
        x, y = at(b, "Quit")
        self.assertEqual(self.click(b, x, y - 2), (USED, USED)); self.assertTrue(b.active)   # the separator

    def test_press_drag_release_chooses(self):
        b = make()
        b.handle(ev("press", *title(b, 0)))
        b.handle(ev("drag", *title(b, 1))); self.assertEqual(b.bar, 1)        # along the titles
        b.handle(ev("drag", *at(b, "Theme"))); self.assertEqual(len(b.levels), 2)
        b.handle(ev("drag", *at(b, "nord")))
        self.assertEqual(selected(b), "nord")
        b.handle(ev("drag", *at(b, "Grid", 0))); self.assertEqual(len(b.levels), 1)   # back: the submenu closes
        got = b.handle(ev("release", *at(b, "Grid", 0)))
        self.assertEqual((got.action, b.active), ("grid", False))

    def test_a_release_without_the_moves_between_still_chooses(self):
        b = make(); b.handle(ev("press", *title(b, 0)))
        self.assertEqual(b.handle(ev("release", *at(b, "Record"))).action, "rec")

    def test_dragging_off_and_releasing_closes_and_back_on_the_title_stays(self):
        b = make(); x, y = title(b, 0)
        b.handle(ev("press", x, y)); b.handle(ev("drag", 90, 25)); b.handle(ev("release", 90, 25))
        self.assertFalse(b.active)
        b.handle(ev("press", x, y)); b.handle(ev("drag", 90, 25)); b.handle(ev("drag", x, y)); b.handle(ev("release", x, y))
        self.assertTrue(b.active)

    def test_a_submenu_opens_by_a_click_and_its_item_runs(self):
        b = make(); self.click(b, *title(b, 1)); self.click(b, *at(b, "Theme"))
        self.assertEqual(len(b.levels), 2)
        self.assertEqual(self.click(b, *at(b, "mono"))[1].action, "mono")

    def test_the_wheel_moves_the_selection(self):
        b = make(); self.click(b, *title(b, 0))
        for _ in range(9):
            b.handle(ev("wheel_down", 50, 20))
        self.assertEqual(selected(b), "Quit")
        b.handle(ev("wheel_up", 50, 20)); self.assertEqual(selected(b), "Record")

    def test_other_buttons_do_nothing_inside_and_close_outside(self):
        b = make(); self.click(b, *title(b, 0))
        x, y = at(b, "Quit")
        b.handle(ev("press", x, y, 2)); self.assertTrue(b.active)
        b.handle(ev("press", 90, 25, 2)); self.assertFalse(b.active)


class Drawing(unittest.TestCase):
    def check(self, b, W, H):
        self.assertEqual(b.row().cell_len, b.geom[2])
        rows = b.drops()
        for x, y, t in rows:
            self.assertNotIn("\n", t.plain)
            self.assertTrue(x >= 0 and y >= 0 and x + t.cell_len <= W and y < H, (x, y, t.plain, W, H))
        for lv in b.levels:
            self.assertEqual([t.cell_len for x, y, t in self.mine(b, lv)], [lv.rect[2]] * lv.rect[3])
            on = m.stops(lv.items)
            self.assertIn(lv.sel, on or [-1])
            if lv.sel >= 0 and lv.rect[3]:
                self.assertTrue(lv.top <= lv.sel < lv.top + lv.rect[3] - 2)

    def mine(self, b, lv):
        return [(lv.rect[0], lv.rect[1] + i, t) for i, t in enumerate(b.box(b.levels.index(lv), lv, *lv.rect[2:]))] if lv.rect[2] else []

    def test_every_theme_icon_set_and_width(self):
        for theme in d.THEMES:
            for icons in d.ICON_SETS:
                for W in WIDTHS:
                    with self.subTest(theme=theme, icons=icons, W=W):
                        b = make(W, 24, theme, icons)
                        for k in ("alt_f", "alt_v", "alt_p", "alt_t", "alt_w", "alt_h"):
                            b.handle(k); self.check(b, W, 24)
                        b.handle("alt_v"); b.handle("h"); self.check(b, W, 24)
                        b.handle("alt_v"); b.handle("m"); b.handle("d"); self.check(b, W, 24)

    def test_the_marks_keys_and_arrows(self):
        b = make(); b.handle("alt_v")
        text = "\n".join(t.plain for _x, _y, t in b.drops())
        for want in ("• Tree", "  Grid", "Theme", "▸", "├", "╭", "╯"):
            self.assertIn(want, text)
        b = make(menus=[m.Menu("&F", [I("&Save as…", key="⏎", check=True, action=1), SEP, I("x", submenu=[])])], icons="ascii")
        b.handle("alt_f")
        text = "\n".join(t.plain for _x, _y, t in b.drops())
        self.assertTrue(text.isascii(), text)
        for want in ("x [S]ave as...", "Enter", ">", "+---"):
            self.assertIn(want, text)
        self.assertIn("[F]", b.row().plain)

    def test_the_mnemonic_shows_in_every_theme(self):
        for theme in d.THEMES:
            row = make(theme=theme).row()
            under = [row.plain[s.start:s.end] for s in row.spans if not isinstance(s.style, str) and s.style.underline]
            if d.THEMES[theme]["box"] == "ASCII":
                self.assertIn("[F]ile", row.plain)
            else:
                self.assertEqual("".join(under), "FVPTWH")
        self.assertEqual([m.mnemonic(s) for s in ("&File", "A && B", "A & B", "e&xit", "a&", "", None)],
                         [("File", 0), ("A & B", -1), ("A & B", -1), ("exit", 1), ("a&", -1), ("", -1), ("", -1)])

    def test_the_selection_and_the_open_title_differ_without_color(self):
        for theme in ("mono", "terminal"):
            b = make(theme=theme); b.handle("alt_f")
            lit = lambda t: [t.plain[s.start:s.end] for s in t.spans if not isinstance(s.style, str) and s.style.reverse]
            self.assertIn("File", "".join(lit(b.row())).replace("[", "").replace("]", ""))
            self.assertEqual([bool(lit(t)) for _x, _y, t in b.drops()], [False, True] + [False] * 5)

    def test_titles_that_do_not_fit_go_behind_more(self):
        b = make(30)
        self.assertEqual([x[0].title for x in b.shown], ["&File", "&View", "&Process", "»"])
        self.assertEqual([x.title for x in b.hidden], ["&Tools", "&Window", "&Help"])
        b.handle("alt_w")                                                    # its letter still reaches one behind it
        self.assertEqual((b.bar, len(b.levels), selected(b)), (3, 2, "session 0 日本 🏃"))
        b.handle("esc"); b.handle("right"); self.assertEqual(len(b.levels), 2)
        b.place(0, 1, 100, 100, 30); self.assertFalse(b.active)              # more room: the titles changed, it closes
        b.handle("alt_w"); self.assertEqual((b.bar, len(b.levels)), (4, 1))
        b.place(0, 1, 99, 99, 20); self.assertTrue(b.active)                 # a resize that does not: it stays

    def test_a_long_menu_scrolls(self):
        b = make(100, 14); b.handle("alt_w")
        rows = [t.plain for _x, _y, t in b.drops()]
        self.assertIn("▼", rows[-1]); self.assertNotIn("▲", rows[0])
        b.handle("end"); rows = [t.plain for _x, _y, t in b.drops()]
        self.assertIn("▲", rows[0]); self.assertIn("session 59", rows[-2])
        b.handle("pgup"); self.check(b, 100, 14); self.assertEqual(selected(b)[:10], "session 50")
        x, y, w, h = b.levels[0].rect
        n = b.levels[0].sel
        b.handle(ev("press", x + 2, y)); b.handle(ev("drag", x + 3, y)); b.handle(ev("release", x + 3, y))
        self.assertEqual((b.levels[0].sel, b.active), (n - 2, True))         # its border: a row each event

    def test_the_hit_of_every_cell_is_its_tag(self):
        b = make(); b.handle("alt_v"); b.handle("h")
        painted = {}
        for x, y, t in [(0, 1, b.row()), *b.drops()]:
            for s in t.spans:
                a, e = cell_len(t.plain[:s.start]), cell_len(t.plain[:s.end])
                for c in range(a, e):
                    painted[(x + c, y)] = (s.style.meta or {}).get("hit")
        for (x, y), hit in painted.items():
            self.assertEqual(b.hit(x, y), hit, (x, y))
        self.assertIsNone(b.hit(99, 29))
        plain = make(tags=False); plain.handle("alt_v")
        self.assertFalse(any(s.style.meta for _x, _y, t in plain.drops() for s in t.spans))

    def test_narrow_menus_drop_the_keys_then_cut_the_labels(self):
        wide = [m.Menu("&F", [I("a label long enough to fill it", key="Ctrl+Shift+arrows", action=1)])]
        b = make(44, menus=wide); b.handle("alt_f")
        self.assertIn("…", b.drops()[1][2].plain); self.assertIn("Ctrl+Shift", b.drops()[1][2].plain)
        b = make(30, menus=wide); b.handle("alt_f")
        self.assertNotIn("Ctrl", b.drops()[1][2].plain); self.assertIn("…", b.drops()[1][2].plain)

    def test_random_play(self):
        for seed in range(60):
            rnd = random.Random(seed)
            W, H = rnd.choice(WIDTHS), rnd.choice((6, 12, 24, 60))
            b = make(W, H, rnd.choice(list(d.THEMES)), rnd.choice(d.ICON_SETS))
            keys = ["up", "down", "left", "right", "home", "end", "pgup", "pgdn", "enter", " ", "esc", "f10", "next",
                    *"afhmqtvz", "alt_f", "alt_v", "alt_p", "alt_t", "alt_w", "alt_h", "alt_z", "focus_in", "ctrl_up"]
            for _ in range(300):
                if rnd.random() < .5:
                    e = rnd.choice(keys)
                elif rnd.random() < .03:
                    W, H = rnd.choice((*WIDTHS, 20, 5, 1)), rnd.choice((1, 2, 4, 12, 24))
                    b.place(0, min(1, H - 1), W, W, H); e = "focus_in"
                else:
                    e = ev(rnd.choice(("press", "release", "drag", "wheel_up", "wheel_down")), rnd.randrange(W),
                           rnd.randrange(min(H, 12)), rnd.choice((0, 0, 0, 2)))
                was = b.active
                got = b.handle(e)
                if isinstance(got, m.Item):
                    self.assertTrue(m.usable(got) and got.submenu is None and not b.active)
                elif was and e != "focus_in":
                    self.assertEqual(got, USED, (seed, e))
                self.check(b, W, H)


class EveryCommand(unittest.TestCase):
    """The dashboard's own menus: every command that exists is in them, or on the list of keys that are not."""
    # moving and typing, and what only a key or the mouse can do: the content's arrows, a page, the steps out, a row's number
    NOT_IN_MENUS = {"@arrows", "@updown", "@leftright", "↑", "↓", "←", "→", "h", "j", "k", "l", "PgUp", "PgDn", "Esc", "1–9",
                    "Shift+arrows", "Ctrl+arrows", "any other key", "<", "G", ",", "F10", "Alt+letter",
                    "window list", "click", "double-click", "-  □  ✕", "drag", "wheel", "Shift+drag",
                    "dialogs"}   # (HELP's row on dialogs as windows, plan 4.6: it names no key)
    SAME = {"@enter": "Enter"}

    def setUp(self):
        from test_mouse import draw, grid_dash
        self.dash = grid_dash()
        draw(self.dash)

    def test_a_terminal_that_shrinks_while_a_frame_is_drawn_cuts_it(self):
        from rich.console import Console
        for opens in ("alt_f", "alt_t", "alt_h", "o", "s", "?"):
            for w, h in ((60, 20), (40, 12), (12, 6)):
                with self.subTest(open=opens, size=(w, h)):
                    self.dash.key(opens)
                    frame = self.dash.render(120, 40, fresh=False)
                    con = Console(file=io.StringIO(), width=w, height=h, force_terminal=True, color_system="truecolor")
                    con.render_lines(frame, con.options.update(width=w, height=h), pad=True)
                    self.dash.key("esc")
        d.TEXT_ENTRY.clear()

    def test_no_two_items_of_a_menu_have_one_letter(self):
        for menu in self.dash.menus():
            got = [m.letter(i.label) for i in m.value(menu.items) if not i.sep and m.letter(i.label)]
            with self.subTest(menu=menu.title):
                self.assertEqual(sorted(got), sorted(set(got)))

    def items(self, items=None):
        for i in (m.value(items) if items is not None else [i for menu in self.dash.menus() for i in m.value(menu.items)]):
            if i.submenu is not None:
                yield from self.items(i.submenu)
            elif not i.sep:
                yield i

    def tokens(self, keys: str) -> set:
        keys = keys.strip()
        if keys in self.NOT_IN_MENUS or keys in self.SAME or keys == "/":
            return {self.SAME.get(keys, keys)}
        out = set()
        for part in re.split(r"\s+or\s+|\s*·\s*|\s+/\s+|\s+", keys):
            out |= {part} if part in ("/", "Shift+Tab") or "/" not in part or len(part) < 3 else set(part.split("/"))
        return out - {""}

    def test_every_key_of_the_help_the_keys_rows_and_window_mode_is_in_a_menu(self):
        have = {i.key for i in self.items() if i.key}
        want = {k for rows in d.KEY_SCREENS.values() for _i, keys, _what in rows for k in self.tokens(keys)}
        want |= {k for _name, rows in d.HELP for keys, _what in rows for k in self.tokens(keys)}
        window = {k for k, _name in d.windows.COMMANDS} | {"d", "u"}   # (W d docks, W u undocks: the app's, plan 4.9)
        self.assertEqual(sorted(want - have - self.NOT_IN_MENUS - window), [])
        self.assertEqual(sorted({f"W {k}" for k in window} - have), [])
        self.assertEqual(sorted(want & window & (set("toagrvzmwesxc") - {k[2:] for k in have if k.startswith("W ")})), [])

    def test_the_window_menu_has_dock_into_undock_and_the_windows_ctrl_arrows(self):
        """Plan v2 4.11: Dock into the previous window (W d), Undock (W u), Dock left / right (Ctrl+← →, the pane with the
        keys) and Dock the window left / right (W Ctrl+← →, the window with the keys); View > Panes has a submenu per
        pane, which every item walk reaches."""
        have = {i.key for i in self.items()}
        self.assertLessEqual({"W d", "W u", "Ctrl+←", "Ctrl+→", "W Ctrl+←", "W Ctrl+→"}, have)
        view = next(menu for menu in self.dash.menus() if menu.title == "&View")
        panes = next(i for i in m.value(view.items) if not i.sep and m.value(i.label) == "&Panes")
        self.assertTrue(all(i.submenu is not None for i in m.value(panes.submenu)))
        self.assertLessEqual({"Ctrl+↓", "Ctrl+↑", "W w"}, have)

    def test_an_item_sends_the_key_it_shows(self):
        names = {"Tab": "next", "Shift+Tab": "prev", "Home": "home", "End": "end", "space": " ", "Enter": "z"}
        for i in self.items():
            if isinstance(i.action, tuple):
                where, k = i.action
                shown = i.key[2:] if where == "win" else i.key
                want = names.get(shown, d.KEYS.get(shown.encode(), shown) if where != "win" else shown)
                self.assertEqual(k, want, i.label)

    def test_every_item_can_be_chosen_in_every_view_without_an_error(self):
        from test_mouse import draw, grid_dash
        for view in ("grid", "sidebar", "zoom"):
            for n in range(len(list(self.items()))):
                dash = self.dash = grid_dash()
                dash.sidebar = view == "sidebar"
                draw(dash, 100, 30)
                if view == "zoom":
                    dash.key("enter"); draw(dash, 100, 30)
                items = list(self.items())
                if n >= len(items) or items[n].label in d.THEMES:               # (the panes differ from view to view)
                    continue
                i = items[n]
                with self.subTest(view=view, item=i.label), unittest.mock.patch.object(d.subprocess, "Popen"), \
                        unittest.mock.patch.object(d.subprocess, "run"), unittest.mock.patch.object(dash, "toggle_record", return_value=True):
                    dash.menu_do(i.action)
                    if dash.__dict__.get("_ns") is not None:
                        draw(dash, 100, 30)


if __name__ == "__main__":
    unittest.main()
