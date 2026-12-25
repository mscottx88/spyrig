"""e's viewer: e shows the
selected box's whole transcript or log over the screen, following new lines; E inside opens it in VS Code."""
import io, json, sys, tempfile, unittest, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rich.console import Console

import dashboard as d
from test_mouse import grid_dash, draw, plain, press, find


def viewer_dash(tmp: Path, lines=100):
    """The grid fixture with its b2 command's output file written: e on b2 shows it."""
    dash = grid_dash()
    dash.tasks = tmp / "tasks"
    dash.tasks.mkdir(parents=True, exist_ok=True)
    out = dash.tasks / "b2.output"
    out.write_text("".join(f"line {i}\n" for i in range(lines)))
    dash.sel = "b2"
    ns = dash._ns
    dash.nodes = lambda: ns   # a data refresh (render fresh) keeps the fixture's processes
    return dash, out


def screen(lines) -> str:
    return "\n".join(plain(lines, y) for y in range(len(lines)))


def jsonl_transcript(path: Path) -> None:
    def m(role, s, content):
        return {"type": role, "timestamp": f"2026-12-01T10:00:{s:02d}Z", "message": {"role": role, "content": content}}
    rows = [m("user", 1, "Please run the tests and fix the failures"),
            m("assistant", 2, [{"type": "text", "text": "Running the suite now.\nThen I'll look at the failures."}]),
            m("assistant", 3, [{"type": "tool_use", "id": "u1", "name": "Bash",
                                "input": {"command": "pytest -q", "description": "Run the tests"}}]),
            m("user", 4, [{"type": "tool_result", "tool_use_id": "u1", "content": "3 passed, 1 failed\nFAILED test_x.py::test_y"}])]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


class Viewer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        patcher = unittest.mock.patch.object(d, "open_in_editor", return_value=True)
        self.editor = patcher.start()
        self.addCleanup(patcher.stop)

    def test_e_shows_the_file_here_and_never_opens_the_editor(self):
        dash, out = viewer_dash(self.root)
        self.assertTrue(dash.key("e"))
        self.assertFalse(self.editor.called)
        self.assertEqual(dash.overlay_name(), "viewer")
        text = screen(draw(dash, 120, 40))
        self.assertIn("b2.output", text)
        self.assertIn("line 99", text)                    # follows the end
        self.assertIn("E VS Code", text)

    def test_e_brings_a_viewer_a_clicked_window_covers_forward_with_the_keys(self):
        """A window clicked after the viewer may cover it, the viewer staying open (window contract D2); e from there
        opens it again in front, with the keys."""
        dash, out = viewer_dash(self.root)
        draw(dash, 120, 40)
        for k in ("W", "x", "x", "esc"):                  # the session's window maximized: it can cover a dialog
            dash.key(k)
        dash.key("e"); draw(dash, 120, 40)
        desk = dash.desk()
        dash.front(""); draw(dash, 120, 40)               # the session's window raised after it, with the keys
        self.assertEqual((dash.open_overlays(), desk.view[-1].on), (["viewer"], dash.DOC))
        dash.key("e"); draw(dash, 120, 40)
        self.assertEqual((desk.view[-1].on, dash.front_child()), ("viewer", "viewer"))

    def test_E_inside_opens_vs_code_with_that_file(self):
        dash, out = viewer_dash(self.root)
        dash.key("e"); draw(dash, 120, 40)
        dash.key("E")
        self.editor.assert_called_once_with(out)
        self.assertIn("opened in VS Code", dash.flash_text())
        self.assertEqual(dash.overlay_name(), "viewer")   # it stays open

    def test_a_growing_log_appends_and_follows_until_you_scroll_up_and_End_resumes(self):
        dash, out = viewer_dash(self.root)
        dash.key("e"); draw(dash, 120, 40)
        with out.open("a") as f:
            f.write("new 1\nnew 2\n")
        dash.render(120, 40, fresh=True)                  # a data refresh reads the new lines
        self.assertIn("new 2", screen(draw(dash, 120, 40)))
        dash.key("up"); dash.key("up")
        self.assertFalse(dash.viewer["follow"])
        top = dash.viewer["top"]
        with out.open("a") as f:
            f.write("new 3\n")
        dash.render(120, 40, fresh=True)
        text = screen(draw(dash, 120, 40))
        self.assertEqual(dash.viewer["top"], top)        # scrolled up: it stays where you are
        self.assertNotIn("new 3", text)
        dash.key("end")
        self.assertIn("new 3", screen(draw(dash, 120, 40)))
        self.assertTrue(dash.viewer["follow"])
        dash.key("up"); dash.key("down")                  # back down to the end follows again
        self.assertTrue(dash.viewer["follow"])
        dash.key("home")
        text = screen(draw(dash, 120, 40))
        self.assertRegex(text, r"│ line 0 ")
        self.assertIn(" 1–", text)                         # the top of the file
        self.assertFalse(dash.viewer["follow"])

    def test_a_transcript_reads_as_steps_with_their_input_and_results_not_json(self):
        dash = grid_dash()
        p = self.root / "agent-x.jsonl"
        jsonl_transcript(p)
        dash.sel = "a1"
        with unittest.mock.patch.object(d.Dashboard, "selection_target", return_value=(p, str(p))):
            dash.key("e")
        text = screen(draw(dash, 120, 40))
        for want in ("you: Please run the tests", "Running the suite now.", "Then I'll look at the failures.",
                     "Bash: Run the tests", "command: pytest -q", "── result ──", "FAILED test_x.py::test_y"):
            self.assertIn(want, text)
        self.assertEqual(text.count("Running the suite now."), 1)   # a reply of several lines is not repeated
        self.assertNotIn('"type"', text)
        self.assertNotIn('{"', text)

    def test_the_whole_transcript_not_the_boxs_last_300_steps(self):
        p = self.root / "long.jsonl"
        p.write_text("".join(json.dumps({"type": "user", "timestamp": f"2026-12-01T10:{i // 60:02d}:{i % 60:02d}Z",
                                         "message": {"role": "user", "content": f"message number {i}"}}) + "\n"
                             for i in range(400)))
        fv = d.FileView(p); fv.poll()
        self.assertEqual(len(fv.t.steps), 400)
        box = d.Transcript(p); box.poll()
        self.assertEqual(len(box.steps), 300)              # a box still keeps its 300

    def test_a_log_is_cleaned_like_a_terminal_shows_it(self):
        p = self.root / "x.log"
        p.write_bytes(b"\x1b[32mgreen\x1b[0m\r\nprog 1\rprog 2\rprog 3\nhalf a li")
        fv = d.FileView(p); fv.poll()
        self.assertEqual(fv.text_lines(), ["green", "prog 3", "half a li"])
        with p.open("ab") as f:
            f.write(b"ne\n")
        fv.poll()
        self.assertEqual(fv.text_lines(), ["green", "prog 3", "half a line"])

    def test_w_wraps_long_lines(self):
        dash, out = viewer_dash(self.root, lines=3)
        out.write_text("x" * 300 + "\n")
        dash.key("e")
        cut = screen(draw(dash, 100, 30))
        self.assertIn("…", cut)
        dash.key("w")
        wrapped = screen(draw(dash, 100, 30))
        self.assertGreaterEqual(wrapped.count("xxxxxxxxxx" * 8), 3)   # three rows of x
        self.assertIn("unwrap", wrapped)

    def test_the_wheel_scrolls_and_the_close_mark_closes_it_a_click_outside_does_not(self):
        dash, out = viewer_dash(self.root)
        dash.key("e")
        lines = draw(dash, 120, 40)
        self.assertTrue(dash.viewer["follow"])
        top = dash.viewer["top"]
        press(dash, lines, 60, 20, "wheel_up")
        self.assertEqual(dash.viewer["top"], top - d.WHEEL_LINES)
        self.assertFalse(dash.viewer["follow"])
        lines = draw(dash, 120, 40)
        at = find(lines, lambda m: m.get("hit") == ("close",))
        self.assertIsNotNone(at)
        press(dash, lines, *at); press(dash, lines, *at, kind="release")
        self.assertIsNone(dash.__dict__.get("viewer"))
        dash.key("e")
        lines = draw(dash, 120, 40)
        press(dash, lines, 60, 2)                          # the frame, outside the viewer: it stays open (D2)
        self.assertIsNotNone(dash.__dict__.get("viewer"))
        self.assertNotEqual(dash.overlay_name(), "viewer")   # (the window clicked has the keys)
        dash.focus_pane("viewer"); dash.key("esc")
        self.assertIsNone(dash.__dict__.get("viewer"))

    def test_q_and_Esc_close_it_and_never_quit(self):
        for k in ("q", "esc", "e"):
            with self.subTest(key=k):
                dash, _ = viewer_dash(self.root)
                dash.key("e")
                self.assertTrue(dash.key(k))
                self.assertIsNone(dash.__dict__.get("viewer"))

    def test_it_renders_in_every_theme_and_icon_set_without_wrapping(self):
        dash, out = viewer_dash(self.root)
        with out.open("a") as f:
            f.write("a very long line " * 40 + "\n")
        for theme in d.THEMES:
            for icons in d.ICON_SETS:
                for w, h in ((80, 24), (160, 45)):
                    with self.subTest(theme=theme, icons=icons, size=(w, h)):
                        ns = dash._ns
                        dash.set_theme(theme); dash.a.icons = icons
                        dash._ns = ns   # the fixture's processes (it has no files to rebuild them from)
                        dash.viewer = None; dash.key("e")
                        con = Console(file=io.StringIO(), width=w, height=h, force_terminal=True)
                        rows = con.render_lines(dash.render(w, h, fresh=False), con.options.update(width=w, height=h), pad=True)
                        self.assertEqual(len(rows), h)
                        for y, row in enumerate(rows):
                            self.assertEqual(sum(d.cell_len(s.text) for s in row if not s.control), w, (theme, icons, y))
                        self.assertIn("b2.output", screen(rows))

    def test_help_and_the_keys_row_name_it(self):
        keys = dict(r for _, rows in d.HELP for r in rows)
        self.assertIn("here", keys["e"]); self.assertIn("E", keys["e"])
        self.assertIn("e/y show/copy", d.keys_line("symbols"))
        dash, _ = viewer_dash(self.root)
        dash.key("e")
        self.assertEqual(dash.screen_name(), "viewer")
        self.assertEqual(dash.active_window(), "viewer")
        skill = (Path(d.__file__).resolve().parents[1] / "skills" / "dashboard" / "SKILL.md").read_text()
        self.assertIn("Show here, VS Code inside", skill)


if __name__ == "__main__":
    unittest.main()
