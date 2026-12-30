"""Keysets (K, Tools > Keysets): the built-in ones and the user's own, one chosen for every session. The key pressed is
turned into its command once; every key shown follows. Every test writes to a temporary folder only."""
import json, re, sys, timeit, unittest, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
import render_check as rc
from pty_app import App, Disk
from spyrig import keyset
from spyrig.keyboard import KeyDecoder, TEXT_ENTRY
from test_mouse import draw, plain
from test_saved_group import Base

DOCKED = ["window_dock_left", "window_dock_right", "window_grow", "window_shrink"]


def screen(lines) -> str:
    return "\n".join(plain(lines, y) for y in range(len(lines)))


def raw(dash, data: bytes):
    """The bytes a terminal sends, as the main loop gives them to the dashboard."""
    dec = KeyDecoder()
    for k in [*dec.feed(data, TEXT_ENTRY.is_set()), *dec.flush()]:
        dash.press(k)


class KeysetBase(Base):
    def setUp(self):
        super().setUp()
        self.addCleanup(TEXT_ENTRY.clear)
        self.addCleanup(keyset.use, keyset.BUILT["Default"])
        self.file = self.dir / "prefs.keysets.json"

    def own(self, **sets):
        self.file.write_text(json.dumps({"keysets": sets}))

    def choose(self, dash, name):
        dash.open_dialog("keysets")
        dash.keysets["i"] = dash.keysets["names"].index(name)
        dash.keysets_key("enter")
        draw(dash)


class Table(unittest.TestCase):
    def test_no_key_means_two_commands_on_a_screen(self):
        for name, ks in keyset.BUILT.items():
            for at in (*keyset.ALL, keyset.WINDOWS):
                seen = {}
                for c in keyset.COMMANDS:
                    if at in c.screens:
                        for k in ks.keys[c.id]:
                            self.assertEqual(seen.setdefault(k, c.key), c.key, f"{name}, {at}: {k!r} is {c.id}'s too")

    def test_arrows_has_a_key_without_ctrl_or_alt_for_every_command(self):
        ks = keyset.BUILT["Arrows"]
        for c in keyset.COMMANDS:
            if c.id in ("half_down", "half_up"):   # (a page is there for these: no command of Default's)
                continue
            for at in c.screens:
                m = ks.maps[at]
                plain_ = [k for k in ks.keys[c.id] if m.get(k) == c.key and not k.startswith(("ctrl_", "alt_")) and k >= " "]
                self.assertTrue(plain_, f"{c.id} on {at}: {ks.keys[c.id]}")

    def test_vims_keys(self):
        want = {"g": "home", "G": "end", "\x04": "half_down", "\x15": "half_up", "\x06": "pgdn", "\x02": "pgup", "j": "down", "k": "up",
                "h": "left", "l": "right", ":": "f10", "/": "/"}
        keyset.use(keyset.BUILT["Vim"])
        self.addCleanup(keyset.use, keyset.BUILT["Default"])
        for at in ("grid", "tree", "process", "help", "settings", "sessions", "viewer", "info:details"):
            self.assertEqual({k: keyset.command(k, at) for k in want}, want, at)
        for at in ("viewer", "info:details", "process:detail+find"):
            self.assertEqual([keyset.command(k, at) for k in "nN"], ["]", "["])
        self.assertEqual([keyset.command(k, keyset.WINDOWS) for k in "HLKJ"], ["ctrl_left", "ctrl_right", "ctrl_up", "ctrl_down"])

    def test_a_key_becomes_its_command_in_under_10_microseconds(self):
        ks = keyset.ACTIVE.now
        self.addCleanup(keyset.use, ks)
        for name in keyset.BUILT_IN:
            keyset.use(keyset.BUILT[name])
            for at in ("grid", keyset.WINDOWS):
                took = min(timeit.repeat(lambda: keyset.command("g", at), number=2000, repeat=5)) / 2000
                self.assertLess(took, 10e-6, (name, at))

    def test_a_saved_keyset_is_read_leniently(self):
        ks = keyset.read_keyset("mine", {"from": "Vim", "keys": {"theme": ["T", "Ctrl+T"], "not_ours": ["x"], "gauge": "b",
                                                                 "help": [3, None, "F99"], "pause": [], "wrap": ["5"]}})
        self.assertEqual((ks.base, ks.keys["theme"], ks.keys["pause"]), ("Vim", ("T", "\x14"), ()))
        self.assertEqual((ks.keys["gauge"], ks.keys["help"], ks.keys["wrap"], ks.keys["first"]), (("b",), ("?",), ("u",), ("g", "home")))
        for bad in (None, 3, [], {"from": 7, "keys": []}, {"from": "gone"}):
            self.assertEqual(keyset.read_keyset("x", bad).keys, keyset.BUILT["Default"].keys)


class Shown(KeysetBase):
    def test_every_hint_follows_a_keyset_that_moves_every_key(self):
        """A keyset with no key where Default has it: on every screen no hint of Default's is left."""
        spare = iter("ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩαβγδεζηθικλμνξοπρστυφχψωБГДЖЗИЙЛПУФЦЧШЩЪЫЬЭЮЯбвгджзийклмнптуфцчшщъыьэюя")
        keys = {c.id: [next(spare)] for c in keyset.COMMANDS if len(c.key) == 1 and c.key != " "}
        moved = keyset.read_keyset("moved", {"keys": keys})
        with rc.frozen():
            for name in rc.SCREENS:
                if name == "saver":
                    continue
                keyset.use(keyset.BUILT["Default"])
                dash = rc.build(name)
                at = dash.screen_name()
                rows = d.KEY_SCREENS.get(at) or []
                hints = {f"{k} {what}" for _i, k, what, *_ in rows if k in {c.key for c in keyset.COMMANDS if len(c.key) == 1 and c.key != " "}}
                was = screen(rc.draw(dash, 200, 45))
                shown = {h for h in hints if re.search(r"(?<!\S)" + re.escape(h) + r"(?!\w)", was)}
                keyset.use(moved)
                now = screen(rc.draw(dash, 200, 45))
                left = {h for h in shown if re.search(r"(?<!\S)" + re.escape(h) + r"(?!\w)", now)}
                self.assertEqual(left, set(), name)

    def test_help_settings_and_menus_name_the_keys_in_use(self):
        dash = self.start(); draw(dash)
        text = lambda: "\n".join(f"{keys}  {what}" for _group, rows in d.help_rows() for keys, what in rows)
        view = lambda: next(m for m in dash.menus() if m.title == "&View")
        gauge = lambda: next(i.key for i in (view().items() if callable(view().items) else view().items) if "auge" in str(i.label))
        self.assertNotIn("Ctrl+D", text())
        self.assertEqual(gauge(), "g")
        self.choose(dash, "Vim")
        self.assertIn("Ctrl+D", text())
        self.assertEqual(gauge(), "b")


class Choosing(KeysetBase):
    def test_the_list_marks_the_one_in_use_and_a_choice_acts_at_once(self):
        self.own(mine={"from": "Vim", "keys": {"theme": ["T"]}})
        dash = self.start(); draw(dash)
        dash.press("K"); text = screen(draw(dash))
        self.assertEqual(dash.keysets["names"], ["Default", "Vim", "Arrows", "mine"])
        row = lambda text, name: next(l for l in text.splitlines() if re.search(rf"\d +\S* *{name} ", l))
        self.assertIn("in use", row(text, "Default")); self.assertNotIn("in use", row(text, "Vim"))
        self.assertIn("yours, from Vim: 1 changed", text)
        dash.press("down"); dash.press("enter"); draw(dash)
        self.assertIsNone(dash.keysets)
        raw(dash, b":")                                                      # the very next key
        self.assertTrue(dash._menu.active)
        raw(dash, b"\x1b"); raw(dash, b"b")
        self.assertEqual(dash.gauge_at, "bottom")
        dash.press("K"); self.assertIn("in use", row(screen(draw(dash)), "Vim"))

    def test_the_tools_menu_opens_it(self):
        dash = self.start(); draw(dash)
        tools = next(m for m in dash.menus() if m.title == "&Tools")
        item = next(i for i in tools.items if i.label == "&Keysets…")
        self.assertEqual(item.key, "K")

    def test_the_choice_is_there_at_the_next_start_and_in_every_session(self):
        dash = self.start(); draw(dash)
        self.choose(dash, "Arrows")
        self.assertEqual(d.load_prefs(d.PREFS)["keyset"], "Arrows")
        keyset.use(keyset.BUILT["Default"])
        later = self.start(keyset=d.load_prefs(d.PREFS)["keyset"]); later.start_keyset()
        self.assertEqual(keyset.ACTIVE.now.name, "Arrows")
        self.assertEqual(later.keysets_own(), {})

    def test_a_file_that_cannot_be_read_is_left_as_it_is(self):
        for text in ('{"keysets": {"mine": ', "[]", '{"keysets": 3}'):
            with self.subTest(text=text):
                self.file.write_text(text)
                dash = self.start(keyset="mine")
                dash.start_keyset()
                self.assertEqual(keyset.ACTIVE.now.name, "Default")
                self.assertIn("cannot be read", dash.flash_text())
                dash.press("K"); draw(dash)
                self.assertEqual(dash.keysets["names"], list(keyset.BUILT_IN))
                self.choose(dash, "Vim"); dash.remember()
                self.assertEqual(self.file.read_text(), text)

    def test_a_command_this_version_does_not_have_stays_in_the_file(self):
        self.own(mine={"from": "Default", "keys": {"theme": ["T"], "from_the_future": ["x"]}})
        was = self.file.read_bytes()
        dash = self.start(keyset="mine"); dash.start_keyset(); draw(dash)
        self.assertEqual((keyset.ACTIVE.now.name, keyset.ACTIVE.now.keys["theme"]), ("mine", ("T",)))
        self.choose(dash, "Vim"); self.choose(dash, "mine"); dash.remember()
        self.assertEqual(self.file.read_bytes(), was)

    def test_a_keyset_that_is_gone_is_default_and_said(self):
        dash = self.start(keyset="gone"); dash.start_keyset()
        self.assertEqual(keyset.ACTIVE.now.name, "Default")
        self.assertIn("gone", dash.flash_text())


class Pressing(KeysetBase):
    def test_text_typed_stays_text(self):
        for name in keyset.BUILT_IN:
            with self.subTest(keyset=name):
                dash = self.start(); draw(dash)
                self.choose(dash, name)
                raw(dash, b"/"); raw(dash, b"gGnN:\\<HJKLjk9")
                self.assertEqual(dash.filter_edit, "gGnN:\\<HJKLjk9")
                raw(dash, b"\x7f"); self.assertEqual(dash.filter_edit, "gGnN:\\<HJKLjk")
                raw(dash, b"\x1b"); TEXT_ENTRY.clear()

    def test_vims_window_mode_docks_with_h_l_k_j(self):
        for key, own in (("H", "ctrl_left"), ("L", "ctrl_right"), ("K", "ctrl_up"), ("J", "ctrl_down")):
            with self.subTest(key=key):
                got = []
                for name, k in (("Default", own), ("Vim", key)):
                    dash = self.start(windows_={}); draw(dash)
                    self.choose(dash, name)
                    dash.press("W"); dash.press(k); draw(dash)
                    w = dash.desk().win_of(dash.DOC)
                    got.append((w.state, tuple(w.rect), w.dock))
                self.assertEqual(got[0], got[1])

    def test_half_a_page(self):
        dash = self.start(); draw(dash)
        self.choose(dash, "Vim")
        dash.press("o"); draw(dash)
        page = max(1, dash.settings.get("room", 11) - 1)
        dash.press("home"); draw(dash); dash.press("\x04"); draw(dash)
        half = dash.settings["i"]
        dash.press("home"); draw(dash); dash.press("pgdn"); draw(dash)
        self.assertTrue(0 < half < dash.settings["i"], (half, dash.settings["i"], page))


class InATerminal(unittest.TestCase):
    def test_vims_keys_pressed_and_shown(self):
        disk = Disk(); self.addCleanup(disk.close)
        app = App(disk, w=230, h=40, keyset="Vim"); self.addCleanup(app.close)
        self.assertTrue(app.find("b gauge"))
        app.key(":", "down")                                        # the menu bar, its first menu open
        self.assertTrue(app.find("Quit"))
        app.key("esc", "esc", "K")
        self.assertTrue(app.find(" keysets "))
        app.key("g", "enter")                                       # the first: Default
        self.assertEqual(json.loads(app.prefs.read_text())["keyset"], "Default")
        app.key("g")                                                # the gauge again
        self.assertEqual(json.loads(app.prefs.read_text())["gauge_at"], "bottom")

    def test_chosen_quit_and_started_again(self):
        disk = Disk(); self.addCleanup(disk.close)
        app = App(disk, w=230, h=40); self.addCleanup(app.close)
        self.assertTrue(app.find("g gauge"))
        app.key("K")
        self.assertTrue(app.until(lambda: app.find(" keysets ") and "in use" in app.text()), app.text())
        app.key("down", "enter")                                    # Vim
        self.assertTrue(app.until(lambda: app.find("b gauge")), app.text())
        app.key("q"); app.p.wait(10)
        saved = json.loads(app.prefs.read_text())
        self.assertEqual(saved["keyset"], "Vim")
        again = App(disk, w=230, h=40, raw_prefs=saved); self.addCleanup(again.close)
        self.assertTrue(again.find("b gauge"), again.text())
        again.key("b")
        self.assertTrue(again.until(lambda: json.loads(again.prefs.read_text())["gauge_at"] == "bottom"))


if __name__ == "__main__":
    unittest.main()
