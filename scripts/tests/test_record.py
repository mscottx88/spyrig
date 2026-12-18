"""R and --record (spyrig/record.py): the file is asciicast v2, replaying it gives back the frames drawn, R works on
every screen, and nothing it cannot write stops the dashboard."""
import gzip, io, json, os, re, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from spyrig import record as rec                   # noqa: E402
import dashboard as d                          # noqa: E402
from rich.cells import cell_len                # noqa: E402
from rich.console import Console               # noqa: E402
from test_motion import busy_dash              # noqa: E402


def read(path: Path) -> tuple[dict, list]:
    text = gzip.open(path, "rt", encoding="utf-8").read() if path.suffix == ".gz" else path.read_text(encoding="utf-8")
    head, *events = [json.loads(line) for line in text.split("\n") if line]
    return head, events


def replay(events: list, w: int, h: int) -> list[str]:
    """The rows on screen after the "o" events (cursor moves, clears and text: all Screen writes)."""
    grid = [[" "] * w for _ in range(h)]
    y = x = 0
    for _, kind, data in events:
        for m in re.finditer(r"\x1b\[([?\d;]*)([A-Za-z])|\x1b\][^\x1b\a]*(?:\x1b\\|\a)|(.)", data if kind == "o" else "", re.S):
            args, cmd, ch = m.groups()
            if cmd == "H":
                y, x = (int(v) - 1 for v in args.split(";"))
            elif cmd == "J":
                grid = [[" "] * w for _ in range(h)]
            elif ch:
                n = cell_len(ch)
                grid[y][x:x + n] = [ch] + [""] * (n - 1)
                x += n
    return ["".join(row) for row in grid]


class Recording(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_a_replay_is_the_screen(self):
        dash, now = busy_dash(), [1000.0]
        con = Console(file=io.StringIO(), width=160, height=45, force_terminal=True, color_system="truecolor",
                      legacy_windows=False)
        screen = d.Screen(con)
        screen.update(dash.render(160, 45, fresh=False))         # on screen before the recording starts
        r = rec.Recorder(self.dir / "a.cast.gz", 160, 45, clock=lambda: now[0])
        screen.set_recorder(r)
        for k in range(8):
            now[0] += 0.05
            if k == 4:
                dash.key("?")
            screen.update(dash.render(160, 45, fresh=False))
        want = ["".join(s.text for s in row if not s.control) for row in screen.lines]
        head, events = read(r.close())
        self.assertEqual((head["version"], head["width"], head["height"]), (2, 160, 45))
        self.assertEqual(replay(events, 160, 45), want)
        times = [e[0] for e in events]
        self.assertEqual(times, sorted(times))
        self.assertAlmostEqual(times[1], 0.05)
        self.assertFalse((self.dir / "a.cast").exists())

    def test_keys_and_sizes(self):
        r = rec.Recorder(self.dir / "a.cast", 80, 24)
        for k in ("up", "next", "s", " ", d.Typed("gate"), "focus_in", "resize", d.Mouse("press", 1, 1, 0)):
            r.key(k)
        r.resize(80, 24)
        r.resize(100, 30)
        _, events = read(r.close())
        self.assertEqual([e[2] for e in events if e[1] == "i"], ["\x1b[A", "\t", "s", " ", "gate"])
        self.assertEqual([e[2] for e in events if e[1] == "r"], ["100x30"])

    def test_every_read_of_input_is_recorded_as_it_came(self):
        # (the mouse too, so a recording shows what was clicked and dragged, and a test can replay it)
        r = rec.Recorder(self.dir / "a.cast", 80, 24)
        reads = [b"j", b"\x1b[<0;5;5M", b"\x1b[<32;6;5M\x1b[<32;7;5M", b"\x1b[I", "é".encode(), b""]
        for raw in reads:
            r.input(raw)
        _, events = read(r.close())
        self.assertEqual([e[2] for e in events if e[1] == "i"], [x.decode() for x in reads if x])

    def test_every_named_key_is_recorded(self):
        named = {k for k in d.KEYS.values() if len(k) > 1} - {"focus_in", "focus_out"}
        self.assertEqual(sorted(named - set(rec.KEY_BYTES)), [])

    def test_an_existing_file_is_kept(self):
        for name in ("a.cast", "a.cast.gz"):
            (self.dir / name).write_text("mine")
            with self.assertRaises(FileExistsError):
                rec.Recorder(self.dir / name, 80, 24)
            self.assertEqual((self.dir / name).read_text(), "mine")
            (self.dir / name).unlink()
        first = rec.default_path(self.dir, 0)
        first.parent.mkdir()
        first.touch()
        self.assertNotEqual(rec.default_path(self.dir, 0), first)

    def test_a_write_that_fails_ends_the_recording_only(self):
        r = rec.Recorder(self.dir / "a.cast", 80, 24)
        with mock.patch.object(r, "f", mock.Mock(closed=False, write=mock.Mock(side_effect=OSError(28, "No space left")))):
            r.output("x")
        self.assertEqual(r.error, "No space left")
        r.output("y")
        r.close()

    def test_r_on_every_screen_and_the_mark(self):
        for opener in ("", "?", "s", "o", "i", "w", "m", "H", "e"):
            with self.subTest(screen=opener or "grid"), mock.patch.object(d, "dash_dir", lambda: self.dir):
                dash = busy_dash()
                if opener:
                    dash.key(opener)
                self.assertTrue(dash.key("R"))
                self.assertRegex(dash.rec_text(), r"REC 0:0\d")
                self.assertLessEqual(d.next_wait(dash, d.time.time(), d.time.time()), 1.01)
                dash.key("R")
                self.assertIsNone(dash.rec_text())
                self.assertIn("recorded", dash.flash_text())
        self.assertEqual(len(list((self.dir / "recordings").glob("*.cast.gz"))), 9)

    def test_the_header_shows_it_in_every_theme(self):
        for theme in d.THEMES:
            with self.subTest(theme=theme), mock.patch.object(d, "dash_dir", lambda: self.dir):
                dash = busy_dash(theme=theme)
                dash.key("R")
                con = Console(file=io.StringIO(), width=100, height=30, force_terminal=True, color_system="truecolor")
                con.print(dash.render(100, 30, fresh=False))
                self.assertIn("REC 0:0", con.file.getvalue())
                dash.stop_record()

    def test_r_typed_at_a_search_is_a_letter(self):
        dash = busy_dash()
        dash.key("/")
        dash.key(d.Typed("R"))
        self.assertIsNone(dash.__dict__.get("recorder"))

    def test_a_folder_that_cannot_be_written(self):
        (self.dir / "recordings").write_text("a file, not a folder")
        with mock.patch.object(d, "dash_dir", lambda: self.dir):
            dash = busy_dash()
            self.assertTrue(dash.key("R"))
        self.assertIsNone(dash.__dict__.get("recorder"))
        self.assertIn("cannot record", dash.flash_text())

    def test_record_needs_the_live_screen(self):
        p = subprocess.run([sys.executable, str(HERE.parent / "dashboard.py"), "--once", "--record", str(self.dir / "x.cast")],
                           capture_output=True, text=True, env=dict(os.environ, HOME=str(self.dir)))
        self.assertEqual(p.returncode, 2)
        self.assertIn("--record needs the live screen", p.stderr)
        self.assertFalse((self.dir / "x.cast").exists())


if __name__ == "__main__":
    unittest.main()
