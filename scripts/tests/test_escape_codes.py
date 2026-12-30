"""Terminal codes in the text shown (a command's colored output, a title it sets, a backspace) never reach the screen:
the terminal would act on them, so the line would come out shorter than it was measured and its box's border would shift."""
import json, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from pty_app import App, Disk, row

ESC, C1 = "\x1b", "\x9b"
# what a command may write, and what is left of it
CODES = {f"{ESC}[31mred{ESC}[0m": "red", f"{ESC}[1;38;5;12mblue{ESC}[m": "blue", f"{ESC}[38:2::1:2:3mrgb{ESC}[0m": "rgb",
         f"{ESC}]0;a title\x07after": "after", f"{ESC}]8;;http://x{ESC}\\link{ESC}]8;;{ESC}\\": "link", f"{ESC}(Bset": "set",
         f"{ESC}[?25lcursor{ESC}[K": "cursor", f"cut{ESC}[1;3": "cut", f"cut{ESC}": "cut", f"{C1}31mc1{C1}0m": "c1",
         f"{ESC}Pq#0{ESC}\\sixel": "sixel", "bell\x07": "bell", "back\b\b": "back", "shift\x0e\x0f": "shift", "nul\x00": "nul"}
KEPT = "a\tb  é ·  界 🏃 \U0001f468\u200d\U0001f469 [31m x"   # tabs, wide and joined characters, and what only looks like a code


class Plain(unittest.TestCase):
    def test_every_code_goes_and_the_text_stays(self):
        for raw, left in CODES.items():
            with self.subTest(raw=raw):
                self.assertEqual(d.no_codes(raw + "|" if left != "cut" else raw), left + ("|" if left != "cut" else ""))
        self.assertEqual(d.no_codes(KEPT + "\r\n"), KEPT + "\r\n")

    def test_a_code_cut_off_never_takes_the_next_line(self):
        self.assertEqual(d.no_codes(f"a{ESC}]0;title\nb{ESC}[1;3\nc"), "a\nb\nc")

    def test_a_transcript_line_is_read_without_them(self):
        got = d.json_line(json.dumps({"m": [{"text": raw} for raw in CODES], "n": 3, "k": None}).encode())
        self.assertEqual(got, {"m": [{"text": left} for left in CODES.values()], "n": 3, "k": None})
        raw = json.dumps({"text": f"{C1}31mred \x7f"}, ensure_ascii=False).encode()    # not escaped in the file
        self.assertEqual(d.json_line(raw), {"text": "red "})
        self.assertEqual(d.json_line(json.dumps({"text": KEPT}).encode()), {"text": KEPT})

    def test_a_label_of_one_line_has_none(self):
        self.assertEqual(d.one_line(f"printf '{ESC}[32mok{ESC}[0m'\n| cat"), "printf 'ok' | cat")

    def test_the_log_readers_drop_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "a.log"
            p.write_text("".join(raw + "\n" for raw in CODES), "utf-8")
            view, tail = d.FileView(p), d.LogTail(p)
            view.poll(); tail.poll()
            self.assertEqual(view.text_lines(), list(CODES.values()))
            self.assertEqual(tail.lines, list(CODES.values()))
            self.assertEqual(d.last_line(str(p)), list(CODES.values())[-1])


class OnScreen(unittest.TestCase):
    def test_colored_output_leaves_the_borders_in_place(self):
        """In a real terminal: a tool's result, its command and what was said, with codes in them."""
        disk = Disk()
        self.addCleanup(disk.close)
        out, call = "\n".join(f"{raw} tail" if not left == "cut" else raw for raw, left in CODES.items()), "t1"
        cmd = {"type": "tool_use", "id": call, "name": "Bash", "input": {"command": f"printf '{ESC}[32mgreen{ESC}[0m'"}}
        with disk.agents[0].open("a", encoding="utf-8") as f:
            for role, block in (("assistant", cmd), ("user", {"type": "tool_result", "tool_use_id": call, "content": out}),
                                ("assistant", {"type": "text", "text": f"said {ESC}[35mpurple{ESC}[0m words"})):
                f.write(json.dumps({**json.loads(row(role, 1, "")), "message": {"role": role, "content": [block]}}) + "\n")
        app = App(disk, w=120, h=40)
        self.addCleanup(app.close)
        for keys in ((), ("enter",), ("up",)):   # the boxes; the process's window; the result in its details
            app.key(*keys)
            for y, line in enumerate(app.rows()):
                self.assertIn(line[-1], "│┤┐┘", f"after {keys}, row {y}: {line}")
        self.assertIn("rgb tail", app.text())


if __name__ == "__main__":
    unittest.main()
