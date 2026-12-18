"""--play (spyrig/play.py): what is on screen is what was recorded, also after skipping; a file cannot act on the
terminal; the terminal is given back."""
import gzip, io, json, os, pty, re, select, signal, struct, subprocess, sys, tempfile, time, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from spyrig import play                    # noqa: E402
from spyrig import record as rec                   # noqa: E402
import dashboard as d                          # noqa: E402
from rich.console import Console               # noqa: E402
from test_motion import busy_dash              # noqa: E402

APP = str(HERE.parent / "dashboard.py")


def cast(path: Path, events: list, w=20, h=4) -> Path:
    rows = [{"version": 2, "width": w, "height": h}, *events]
    data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode()
    path.write_bytes(gzip.compress(data) if path.suffix == ".gz" else data)
    return path


def text(grid: play.Grid) -> list[str]:
    return ["".join(c[0] for c in r if c is not None) for r in grid.rows]


def drawn(player, w: int, h: int, **kw) -> str:
    con = Console(file=io.StringIO(), width=w, height=h, force_terminal=True, color_system="truecolor",
                  legacy_windows=False, **{"no_color": False, **kw})   # not $NO_COLOR: the colors are under test
    d.Screen(con).update(player)
    return con.file.getvalue()


def left_over(out: str) -> list[str]:
    """The control characters in what was drawn, colors, moves and clears aside."""
    rest = re.sub(r"\x1b\[[\d;]*m|\x1b\[\d+;\d+H|\x1b\[2J", "", out)
    return [c for c in rest if ord(c) < 32 or 127 <= ord(c) < 160]


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir, self.now = Path(tmp.name), [100.0]

    def recording(self, events, name="a.cast", **kw) -> play.Recording:
        r = play.Recording(cast(self.dir / name, events, **kw))
        self.addCleanup(r.close)
        return r

    def player(self, events, **kw) -> play.Player:
        return play.Player(self.recording(events, **kw), clock=lambda: self.now[0])

    def at(self, p: play.Player, pos: float) -> play.Player:
        p.move(pos)
        p.advance()
        return p


def counting(n: int, gap: float = 0.1) -> list:
    """n frames, each rewriting one run of cells: the screen depends on every earlier one."""
    return [[round(k * gap, 3), "o", f"\x1b[{k % 4 + 1};{k % 17 + 1}H\x1b[3{k % 8}m{k % 100:02d}\x1b[0m"] for k in range(n)]


class Reading(Case):
    def test_plain_and_gzipped_by_content(self):
        for name in ("a.cast", "a.cast.gz"):
            r = self.recording(counting(30), name=name)
            self.assertEqual((r.width, r.height, len(r.times)), (20, 4, 30))
        (self.dir / "a.cast.gz").rename(self.dir / "noname")
        r = play.Recording(self.dir / "noname")
        self.addCleanup(r.close)
        self.assertEqual(len(r.times), 30)

    def test_a_cut_short_file_plays_to_its_last_whole_event(self):
        whole = cast(self.dir / "w.cast", counting(200)).read_bytes()
        (self.dir / "a.cast").write_bytes(whole[:-9])
        (self.dir / "a.cast.gz").write_bytes(gzip.compress(whole)[:-200])
        for name in ("a.cast", "a.cast.gz"):
            r = play.Recording(self.dir / name)
            self.addCleanup(r.close)
            self.assertTrue(50 < len(r.times) < 200, (name, len(r.times)))
            play.Player(r).advance()

    def test_what_cannot_be_played_says_why(self):
        for data, why in ((b"", "not an asciicast"), (b"hello\n", "not an asciicast"), (b"[" * 100000, "not an asciicast"),
                          (b'{"version": 1}\n', "not an asciicast"), (b'{"version": 2}\n', "screen size"),
                          (b'{"version": 2, "width": 99999, "height": 5}\n', "screen size"),
                          (b'{"version": 2, "width": 9, "height": 5}\n', "no frames"), (b"\x1f\x8bgarbage", "not an asciicast")):
            (self.dir / "x").write_bytes(data)
            with self.subTest(data=data[:30]), self.assertRaisesRegex(play.PlayError, why):
                play.Recording(self.dir / "x")
        for path, why in ((self.dir / "none", "No such file"), (self.dir, "not a file")):
            with self.assertRaisesRegex(play.PlayError, why):
                play.Recording(path)

    def test_bad_events_are_skipped(self):
        rows = [[0, "o", "a"], {"x": 1}, [1, "o"], [1, "o", 5], ["t", "o", "b"], [1, "o", "d"]]
        path = cast(self.dir / "a.cast", rows)
        path.write_text(path.read_text() + '[1e999, "o", "c"]\n[2, "o", nonsense]\n')
        r = play.Recording(path)
        self.addCleanup(r.close)
        self.assertEqual(text(self.at(play.Player(r), 99).grid)[0].rstrip(), "ad")

    def test_long_pauses_are_shortened(self):
        r = self.recording([[0, "o", "a"], [1, "o", "b"], [301, "o", "c"], [302, "i", "s"]])
        self.assertEqual(list(r.times), [0, 1, 1 + play.IDLE])
        self.assertEqual((r.duration, r.recorded), (2 + play.IDLE, 302))
        self.assertIn("5:02 recorded", play.Player(r).row(120, 30))


class TheScreen(Case):
    def test_a_replay_is_the_frame_with_its_colors(self):
        dash, now = busy_dash(), [1000.0]
        con = Console(file=io.StringIO(), width=160, height=45, force_terminal=True, color_system="truecolor",
                      legacy_windows=False, no_color=False)   # not $NO_COLOR: the replay's colors are under test
        screen = d.Screen(con)
        r = rec.Recorder(self.dir / "a.cast.gz", 160, 45, clock=lambda: now[0])
        screen.set_recorder(r)
        for k in range(8):
            now[0] += 0.05
            if k == 4:
                dash.key("?")
            screen.update(dash.render(160, 45, fresh=False))
        got = play.Recording(r.close())
        self.addCleanup(got.close)
        p = self.at(play.Player(got), 99)

        def cells(segments):
            return [(ch, s.style and s.style.color, s.style and s.style.bgcolor, bool(s.style and s.style.bold),
                     bool(s.style and s.style.reverse)) for s in segments if not s.control for ch in s.text]
        for y, line in enumerate(screen.lines):
            self.assertEqual(cells(p.grid.segments(y, 160)), cells(line), y)

    def test_skipping_back_and_forward_is_exact(self):
        events = counting(600)                                    # a minute: several keyframes
        spots = (0.0, 3.0, 7.3, 24.9, 25.0, 41.7, 59.9)
        want = {pos: self.at(self.player(events), pos).grid.rows for pos in spots}
        p = self.player(events)
        for pos in (41.7, 7.3, 59.9, 0.0, 25.0, 24.9, 3.0, 59.9, 41.7):
            self.assertEqual(self.at(p, pos).grid.rows, want[pos], pos)
        self.assertGreater(len(p.frames), 8)
        self.assertEqual([f[0] for f in p.frames], sorted({f[0] for f in p.frames}))

    def test_a_skip_applies_only_from_the_keyframe(self):
        p = self.at(self.player(counting(600)), 60)
        seen, real = [], p.rec.event
        p.rec.event = lambda n: seen.append(n) or real(n)
        self.at(p, 33.3)
        self.assertTrue(0 < len(seen) <= 52, len(seen))

    def test_recorded_resizes_are_followed_and_skipped_back_over(self):
        events = [[0, "o", "abc"], [1, "r", "30x6"], [1, "o", "\x1b[2J\x1b[6;25Hwide"], [2, "r", "0x0"], [2, "r", "9999x9"]]
        p = self.at(self.player(events), 2)
        self.assertEqual((p.grid.width, p.grid.height, text(p.grid)[5].strip()), (30, 6, "wide"))
        self.at(p, 0.5)
        self.assertEqual((p.grid.width, p.grid.height, text(p.grid)[0].strip()), (20, 4, "abc"))

    def test_text_after_a_shrinking_resize_stays_on_the_grid(self):
        events = [[0, "o", "\x1b[6;25Hwide"], [1, "r", "10x2"], [1.5, "o", "after"], [2, "r", "30x6"], [2.5, "o", "more"]]
        p = self.at(self.player(events, w=30, h=6), 3)
        self.assertEqual((p.grid.width, p.grid.height), (30, 6))
        p = self.at(self.player(events, w=30, h=6), 1.7)
        self.assertEqual(text(p.grid), [" " * 10, " " * 9 + "a"])
        g = play.Grid(30, 6)
        g.apply("o", "\x1b[6;25Hx")
        g.resize(10, 2)
        self.assertEqual((g.x, g.y), (9, 1))

    def test_wide_and_combining_characters(self):
        g = play.Grid(8, 1)
        g.apply("o", "\x1b[1;1H漢字éx")
        self.assertEqual([c and c[0] for c in g.rows[0]], ["漢", None, "字", None, "é", "x", " ", " "])
        g.apply("o", "\x1b[1;2Hab")                                 # over a half of each
        self.assertEqual([c and c[0] for c in g.rows[0][:4]], [" ", "a", "b", " "])
        g.apply("o", "\x1b[1;8H漢 past the edge")
        self.assertEqual(g.rows[0][7][0], " ")

    def test_only_text_colors_and_positions_come_from_the_file(self):
        bad = ("\x1b]52;c;ZXZpbA==\x07", "\x1b]0;title\x1b\\", "\x1b]8;;http://x.example\x1b\\", "\x1bP+q544e\x1b\\",
               "\x1b[?1049l", "\x1b[?1000h", "\x1b[6n", "\x1b[c", "\x1b[5i", "\x1bc", "\x1b(0", "\x07", "\x9b5n", "\x1b[>4;2m",
               "\x1b[1;99999999999999999999H", "\x1b[" + "9" * 5000 + "m", "\x1b[38;5m", "\x1b[38;2;1m", "\x1b]unterminated")
        for seq in bad:
            with self.subTest(seq=seq[:30]):
                p = self.at(self.player([[0, "o", f"\x1b[1;1H{seq}"], [1, "o", "\x1b[0m\x1b[1;1Hok"]]), 1)
                out = drawn(p, 60, 10)
                self.assertEqual(left_over(out), [])
                self.assertIn("ok", out)
                self.assertNotIn("evil", out)
                self.assertNotIn("example", out)

    def test_no_file_gets_more_than_colors_moves_and_clears_drawn(self):
        import random
        rnd = random.Random(7)
        junk = "".join(rnd.choice("\x1b\x1b[]?;0129mHJhlcPX^_\\\x07\x9b\x9d\x85 ab漢́") for _ in range(20000))
        p = self.at(self.player([[0, "o", junk], [1, "o", junk[::-1]]]), 1)
        self.assertEqual(left_over(drawn(p, 40, 8)), [])

    def test_sizes(self):
        big = [[0, "o", "".join(f"\x1b[{y};1H{'漢' * 40}" for y in range(1, 31))]]
        p = self.player(big, w=80, h=30)
        for w, h in ((80, 31), (120, 40), (79, 20), (41, 10), (20, 5), (6, 2), (1, 1)):
            with self.subTest(size=(w, h)):
                con = Console(file=io.StringIO(), width=w, height=h, force_terminal=True)
                got = con.render_lines(p, con.options.update(width=w, height=h), pad=True)
                self.assertEqual(len(got), h)
                self.assertEqual({sum(s.cell_length for s in row) for row in got}, {w})
                self.assertEqual("needs 80x31" in got[-1][0].text, (w, h) in ((79, 20), (41, 10)), got[-1][0].text)


class Controls(Case):
    def test_position_pause_speed_and_skips(self):
        p = self.player(counting(600))
        self.now[0] += 4
        self.assertAlmostEqual(p.pos(), 4)
        p.key(" ")
        self.now[0] += 50
        self.assertAlmostEqual(p.pos(), 4)
        self.assertEqual(p.wait(), 3600)
        self.assertIn("paused 0:04 / 0:59 · 1x", p.row(100, 30))
        p.key("right")
        self.assertAlmostEqual(p.pos(), 9)
        p.key(" ")
        p.key("+")
        self.now[0] += 3
        self.assertAlmostEqual(p.pos(), 15)
        for _ in range(9):
            p.key("+")
        self.assertEqual(p.speed, 8)
        for _ in range(9):
            p.key("-")
        self.assertEqual(p.speed, 0.25)
        self.now[0] += 4
        self.assertAlmostEqual(p.pos(), 16)
        for _ in range(9):
            p.key("left")
        self.assertEqual(p.pos(), 0)
        self.assertEqual((p.key("q"), p.key("esc"), p.key("x")), ("quit", "back", None))

    def test_the_end_holds_and_space_plays_again(self):
        p = self.player(counting(20))
        self.now[0] += 60
        p.advance()
        self.assertTrue(p.ended())
        self.assertIn("ended 0:01 / 0:01", p.row(100, 30))
        self.assertEqual(p.wait(), 3600)
        p.key(" ")
        self.now[0] += 1
        self.assertAlmostEqual(p.pos(), 1)
        self.assertFalse(p.ended())

    def test_key_captions(self):
        events = [[0, "o", "a"], [0.5, "i", "\x1b[B"], [0.6, "i", " "], [0.7, "i", "gate"], [0.8, "i", "\x1b]0;x\x07"],
                  [4, "o", "b"], [4.5, "i", "\t"]]
        p = self.at(self.player(events), 1)
        self.assertIn("keys: down space gate ·", p.row(120, 30))
        self.assertNotIn("keys:", self.at(p, 2.75).row(120, 30))   # pauses are shortened: 0.8 + 2 is the next frame
        self.assertIn("keys: tab", self.at(p, 99).row(120, 30))

    def test_raw_input_captions_its_keys_and_not_the_mouse(self):
        # (recordings now hold each read of input as it came: several keys, mouse and focus reports)
        events = [[0, "o", "a"], [0.5, "i", "\x1b[A\x1b[B"], [0.6, "i", "\x1b[<0;5;5M\x1b[<32;6;5M"], [0.7, "i", "\x1b[I"],
                  [0.8, "i", "\x1b[200~gate\x1b[201~"], [4, "o", "b"]]
        p = self.at(self.player(events), 1)
        self.assertIn("keys: up down gate ·", p.row(120, 30))

    def test_the_row_reads_without_color_and_in_ascii(self):
        p = self.at(self.player(counting(600)), 5)
        p.icons = "ascii"
        row = p.row(120, 30)
        self.assertTrue(row.isascii(), row)
        self.assertIn("playing 0:05 / 0:59 | 1x", row)
        self.assertIn("playing 0:05", drawn(p, 120, 30, no_color=True))
        self.assertEqual(len(p.row(30, 30)), 30)


class TheList(Case):
    def listing(self, n=30) -> play.Listing:
        for k in range(n):
            os.utime(cast(self.dir / f"r{k:02d}.cast{'.gz' if k % 2 else ''}", counting(20 + k)), (1000 + k, 1000 + k))
        (self.dir / "notes.txt").write_text("x")
        return play.Listing(play.recordings(self.dir))

    def test_newest_first_with_date_length_and_size(self):
        ls = self.listing(3)
        (self.dir / "r02.cast").write_text("junk")
        self.assertEqual([r["path"].name for r in ls.rows], ["r02.cast", "r01.cast.gz", "r00.cast"])
        drawn(ls, 100, 20)
        while ls.read_one():
            pass
        out = drawn(ls, 100, 20)
        self.assertIn("not an asciicast", out)
        self.assertRegex(out, r"1970-01-01|1969-12-31")
        self.assertRegex(out, r"1 KB +0:02  20x4 +r01\.cast\.gz")

    def test_moving_paging_and_choosing(self):
        ls = self.listing()
        drawn(ls, 100, 13)
        ls.key("pgdn")
        ls.key("down")
        self.assertEqual(ls.sel, 11)
        self.assertIn("> ", drawn(ls, 100, 13))
        self.assertEqual(ls.top, 2)
        self.assertEqual(ls.key("enter"), ls.rows[11]["path"])
        ls.key("end")
        ls.key("down")
        self.assertEqual(ls.sel, 29)
        ls.key("home")
        ls.key("up")
        self.assertEqual((ls.sel, ls.key("esc")), (0, "quit"))


class Flags(Case):
    def run_app(self, *args):
        return subprocess.run([sys.executable, APP, *args], capture_output=True, text=True, stdin=subprocess.DEVNULL,
                              env=dict(os.environ, HOME=str(self.dir)))

    def test_combinations_that_make_no_sense(self):
        f = str(cast(self.dir / "a.cast", counting(5)))
        for other in (["--once"], ["--list"], ["--record", "y"], ["--json"], ["--plain"], ["--announce"], ["--help-keys"],
                      ["--session", "2"]):
            p = self.run_app("--play", f, *other)
            self.assertEqual(p.returncode, 2, other)
            self.assertIn("--play only plays a recording", p.stderr)
        self.assertIn("--play only plays", self.run_app("2", "--play", f).stderr)
        p = self.run_app("--play", f)
        self.assertEqual(p.returncode, 2)
        self.assertIn("--play needs a live terminal", p.stderr)


def take_terminal():
    import fcntl, termios
    fcntl.ioctl(0, termios.TIOCSCTTY, 0)


class Terminal:
    """The app in a real pseudo-terminal."""

    def __init__(self, args, home: Path, w=100, h=30):
        import termios
        self.master, self.slave = pty.openpty()
        self.resize(w, h)
        self.before = termios.tcgetattr(self.slave)
        env = dict(os.environ, HOME=str(home), TERM="xterm-256color", COLORTERM="truecolor")
        for k in ("CLAUDE_CONFIG_DIR", "COLUMNS", "LINES"):
            env.pop(k, None)
        self.p = subprocess.Popen([sys.executable, APP, *args], stdin=self.slave, stdout=self.slave, stderr=self.slave,
                                  env=env, start_new_session=True, preexec_fn=take_terminal)
        self.out = ""

    def resize(self, w, h):
        import fcntl, termios
        fcntl.ioctl(self.master, termios.TIOCSWINSZ, struct.pack("HHHH", h, w, 0, 0))

    def until(self, want: str, timeout=20.0) -> bool:
        end = time.time() + timeout
        while want not in self.out and time.time() < end:
            if select.select([self.master], [], [], 0.1)[0]:
                try:
                    self.out += os.read(self.master, 65536).decode(errors="replace")
                except OSError:
                    break
        return want in self.out

    def send(self, data: str):
        os.write(self.master, data.encode())

    def finish(self) -> tuple[int, bool]:
        """(exit code, terminal restored)"""
        import termios
        self.until("\x1b[?1049l", 10)
        code = self.p.wait(20)
        after = termios.tcgetattr(self.slave)
        ok = after[:4] == self.before[:4] and "\x1b[?1049l" in self.out and "\x1b[?25h" in self.out
        self.close()
        return code, ok

    def close(self):
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait()
        os.close(self.master)
        os.close(self.slave)


class InATerminal(Case):
    def test_the_terminal_is_given_back(self):
        f = str(cast(self.dir / "a.cast", [[0, "o", "\x1b[1;1Hhello there"], [1, "o", "x"], [2, "o", "y"]]))
        for how, want in ((lambda t: t.send("q"), 0), (lambda t: t.send("\x1b"), 0), (lambda t: t.send("\x03"), 0),
                          (lambda t: t.p.send_signal(signal.SIGTERM), 143)):
            t = Terminal(["--play", f], self.dir)
            self.assertTrue(t.until("hello there"), t.out[-500:])
            self.assertTrue(t.until(" / 0:02"), t.out[-500:])
            how(t)
            self.assertEqual(t.finish(), (want, True))

    def test_a_resize_redraws_and_a_small_terminal_is_told_the_size(self):
        f = str(cast(self.dir / "a.cast", [[0, "o", "\x1b[1;1Hhello there"], [1, "o", "x"]], w=90, h=25))
        t = Terminal(["--play", f], self.dir)
        self.assertTrue(t.until("hello there"))
        t.out = ""
        t.resize(70, 12)
        self.assertTrue(t.until("needs 90x26"), t.out[-500:])
        self.assertIn("hello there", t.out)
        t.send("q")
        self.assertEqual(t.finish(), (0, True))

    def test_choosing_from_the_list(self):
        folder = self.dir / ".claude/agent-dashboard/recordings"
        folder.mkdir(parents=True)
        cast(folder / "2026-01-01-000000.cast.gz", [[0, "o", "\x1b[1;1Hfrom the list"], [61, "o", "x"]])
        t = Terminal(["--play"], self.dir)
        self.assertTrue(t.until("1:01  20x4"), t.out[-500:])
        t.send("\r")
        self.assertTrue(t.until("from the list"), t.out[-500:])
        t.out = ""
        t.send("\x1b")
        self.assertTrue(t.until("spyrig recordings"), t.out[-500:])
        t.send("q")
        self.assertEqual(t.finish(), (0, True))

    def test_errors_are_one_line(self):
        (self.dir / "bad").write_text("junk")
        for args, why in ((["--play", str(self.dir / "bad")], "not an asciicast v2 recording"),
                          (["--play", str(self.dir / "none")], "No such file"), (["--play"], "no recordings yet")):
            t = Terminal(args, self.dir)
            self.assertTrue(t.until(why), t.out)
            self.assertNotIn("Traceback", t.out)
            self.assertEqual(t.p.wait(20), 1)
            t.close()


if __name__ == "__main__":
    unittest.main()
