"""Keys against text (the two the keysets design found): a digit key is 0-9 only, so
"²" (which str.isdigit takes, and int() refuses) no longer crashes the app; and text typed at a prompt (a paste too)
is never a key's name: a pasted "ctrl_up", "f10" or "enter" is those letters, not that key."""
import sys, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
from test_frame import dash_in, side_dash, zoom_dash
from test_mouse import draw
from proc_help import proc_z, shown


class Digits(unittest.TestCase):
    def test_only_ascii_digits_are_digit_keys(self):
        self.assertTrue(all(d.is_digit_key(c) for c in "0123456789"))
        for k in ("²", "٣", "①", "", "12", "a", "enter", None, 3):
            self.assertFalse(d.is_digit_key(k), k)

    def test_a_unicode_digit_key_is_harmless_on_every_screen(self):
        for make, opener in ((dash_in, None), (side_dash, None), (zoom_dash, None), (dash_in, "w"), (dash_in, "?"),
                             (dash_in, ","), (dash_in, "i")):
            dash = make()
            if opener:
                dash.key(opener)
            draw(dash)
            for k in ("²", "٣", "①"):
                dash.key(k)   # used to raise ValueError from int(k)
            draw(dash)


class TypedText(unittest.TestCase):
    def test_a_pasted_key_name_fills_the_filter_prompt(self):
        dash = dash_in()
        dash.key("/")
        with unittest.mock.patch.object(dash, "window_arrow", side_effect=AssertionError("ran ctrl_up")):
            for text in ("ctrl_up", "resize", "focus_in", "f10", "alt_v", "enter", "esc"):
                dash.key(d.Typed(text))
        self.assertEqual(dash.filter_edit, "ctrl_upresizefocus_inf10alt_venteresc")
        self.assertFalse(getattr(dash.__dict__.get("_menu"), "active", False))

    def test_a_pasted_key_name_fills_a_search(self):
        dash = zoom_dash()
        dash.key("/")
        dash.key(d.Typed("ctrl_up"))
        dash.key(d.Typed("enter"))
        self.assertEqual(proc_z(dash)["search"].q, "ctrl_upenter")
        self.assertTrue(proc_z(dash)["search"].typing)
        self.assertEqual(shown(dash), "zoom")

    def test_text_with_no_prompt_to_take_it_is_ignored(self):
        dash = dash_in()
        draw(dash)
        with unittest.mock.patch.object(dash, "window_arrow", side_effect=AssertionError("ran ctrl_up")):
            for text in ("enter", "ctrl_up", "f10", "alt_v", "esc", "pgdn"):
                self.assertTrue(dash.key(d.Typed(text)))
        self.assertEqual(shown(dash), "grid")   # "enter" did not zoom
        self.assertFalse(getattr(dash.__dict__.get("_menu"), "active", False))

    def test_real_keys_still_work(self):
        dash = dash_in()
        draw(dash)
        dash.key("f10")
        self.assertTrue(dash.__dict__["_menu"].active)
        dash.key("esc")
        dash.key("enter")
        self.assertEqual(shown(dash), "zoom")


if __name__ == "__main__":
    unittest.main()
