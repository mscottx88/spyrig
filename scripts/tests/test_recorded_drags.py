"""The real app in a real terminal, recorded: input
sent as VS Code's terminal sends it (each report its own write, ~13 ms apart, nothing between to make it repaint), the
run recorded with --record, and the recording read back (cast_tools): the screen the app drew and every byte of input
it was sent. A title dragged must have moved by what the pointer moved."""
import os, sys, tempfile, time, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pty_app import App, Disk
import cast_tools

STEP = 0.013   # seconds between two motion reports (the owner's VS Code capture)


def sgr(x, y, b=0, up=False) -> bytes:
    return f"\x1b[<{b};{x + 1};{y + 1}{'m' if up else 'M'}".encode()


def pause(a, sec):
    end = time.monotonic() + sec
    a.pump(0)
    while time.monotonic() < end:
        a.pump(min(0.01, max(0.0, end - time.monotonic())))


def drag(a, frm, to, steps=12, hold=0.25, burst=False, gap=STEP, after=0.6):
    """A press, a run of motion reports along the way and the release, as a hand makes them: each report its own write
    `gap` apart, or (burst) all the motion in one write, as a terminal behind a busy app delivers it."""
    sent = [sgr(*frm)]
    os.write(a.fd, sent[0]); pause(a, hold)
    moves = []
    for i in range(1, steps + 1):
        moves.append(sgr(frm[0] + (to[0] - frm[0]) * i // steps, frm[1] + (to[1] - frm[1]) * i // steps, 32))
    for m in ([b"".join(moves)] if burst else moves):
        os.write(a.fd, m); pause(a, gap)
    sent += moves
    sent.append(sgr(*to, up=True)); os.write(a.fd, sent[-1])
    pause(a, after)
    return b"".join(sent)


class RecordedDrags(unittest.TestCase):

    def run_app(self, steps):
        disk = Disk()
        self.addCleanup(disk.close)
        cast = Path(disk.root) / "run.cast"
        a = App(disk, 120, 40, args=("--record", str(cast)))
        try:
            sent = steps(a)
            for _ in range(3):                                  # (q closes a floating dialog first)
                a.send("q", settle=False)
                if a.ended(1.5):
                    break
            self.assertTrue(a.p.poll() is not None, "q did not quit")
        finally:
            a.close()
        return cast, sent

    def test_a_window_dragged_by_its_title_moves_with_the_pointer(self):
        from test_interactions import opens
        def steps(a):
            what, f = opens(a, "waits")
            # (pressed 10 cells in: the text the recording follows, 8 cells each side of the press, is then all the
            # title's. Pressed 6 in it took in the session window's left line, which does not move, so a joint there
            # at the new row read as the window gone)
            x = f[0] + 10
            out = drag(a, (x, f[1]), (x, f[1] - 4))                # up 4 rows (it is nearly as wide as
            out += drag(a, (x, f[1] - 4), (x, f[1] - 2), steps=6)  # the screen), then down 2
            return out
        cast, sent = self.run_app(steps)
        w, h, events = cast_tools.load(cast)
        got = "".join(e[2] for e in events if e[1] == "i").encode()
        self.assertIn(sent, got)                                                  # every byte sent is in it, in order
        gs = [g for g in cast_tools.analyze(cast) if g["drags"]]
        self.assertEqual(len(gs), 2, [cast_tools.describe(g) for g in gs])
        for g, want in zip(gs, ((0, -4), (0, 2))):
            self.assertEqual(g["end"], "release", cast_tools.describe(g))
            self.assertEqual(g["moved"], want, cast_tools.describe(g))

    def test_many_drags_of_a_title_each_move_it_exactly_whatever_their_timing(self):

        from test_interactions import opens
        kinds = [dict(hold=h, steps=n, burst=b, gap=g) for h in (0.0, 0.02, 0.3) for n in (1, 3, 12)
                 for b in (False, True) for g in ((STEP,) if b else (0.0, STEP))]
        plan = []
        def steps(a):
            what, f = opens(a, "waits")
            x, y, out = f[0] + 10, f[1], b""   # (10 cells in: what the recording follows is all the title, as above)
            for i, k in enumerate(kinds):
                dy = -3 if i % 2 == 0 else 3
                out += drag(a, (x, y), (x, y + dy), after=0.35, **k)
                plan.append((k, (0, dy)))
                y += dy
            return out
        cast, sent = self.run_app(steps)
        gs = [g for g in cast_tools.analyze(cast) if g["drags"]]
        self.assertEqual(len(gs), len(plan))
        bad = [f"{k}: {cast_tools.describe(g)}" for g, (k, want) in zip(gs, plan) if g["moved"] != want]
        self.assertEqual(bad, [], "\n" + "\n".join(bad))


if __name__ == "__main__":
    unittest.main()
