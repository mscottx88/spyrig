"""Mouse support (track F): SGR mouse reports decoded like keys, a hit map read back from the frame on screen (the
cells' style meta), click / double-click / wheel on every screen, the close marks, clickable key hints, the Mouse
setting and --no-mouse, the reporting modes switched off on every way out, and no extra cost while the mouse is still."""
import contextlib, io, os, pty, select, signal, sys, tempfile, time, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
from spyrig import overview as ov
from rich.console import Console
from rich.text import Text
from test_attention import Session, msg
from test_icons import _frame_dash, cells, xterm_width
from proc_help import proc_z, shown, zoomed

ON, OFF = "\x1b[?1002h\x1b[?1006h", "\x1b[?1006l\x1b[?1002l"
WIDTHS = (90, 130, 200)


def live(dash, icons=None):
    """Put a test Dashboard on the live screen with the mouse on (main() sets these)."""
    dash.a.animate, dash.a.mouse, dash.a.mouse_tty, dash.a.motion = True, True, True, "off"
    if icons:
        dash.a.icons = icons
    return dash


def grid_dash(icons="emoji"):
    dash = live(_frame_dash(icons))
    dash.state = "active"
    return dash


def draw(dash, width=160, height=45):
    """The frame as Screen.update draws it: rows of segments (what hit_at reads)."""
    con = Console(file=io.StringIO(), width=width, height=height, force_terminal=True)
    return con.render_lines(dash.render(width, height, fresh=False), con.options.update(width=width, height=height), pad=True)


def plain(lines, y) -> str:
    return "".join(s.text for s in lines[y] if not s.control)


def press(dash, lines, x, y, kind="press", button=0):
    """A mouse event at a cell; a press with its release on the same cell (a click), as a hand sends it."""
    ev = d.Mouse(kind, x, y, button)
    ev.hit = d.hit_at(lines, x, y)
    out = dash.key(ev)
    if kind == "press":
        up = d.Mouse("release", x, y, button)
        up.hit = ev.hit
        if dash.mouse_hold(up):
            out = dash.key(up) and out
    return out


def release(dash, x, y, button=0, kind="release", lines=None) -> bool:
    """A release (or a drag) as run_screen sends it: mouse_hold, and key() when that asks for a redraw."""
    ev = d.Mouse(kind, x, y, button)
    if lines is not None:
        ev.hit = d.hit_at(lines, x, y)
    return dash.mouse_hold(ev) and dash.key(ev)


def find(lines, pred):
    """(x, y) of the first cell whose meta satisfies pred, else None."""
    for y in range(len(lines)):
        x = 0
        for s in lines[y]:
            if s.control:
                continue
            n = d.cell_len(s.text)
            if s.style is not None and s.style.meta and pred(s.style.meta):
                return x, y
            x += n
    return None


def text_at(lines, needle, start_row=0):
    """(x, y) of the first cell of `needle` in the frame, x in xterm.js columns (XTERM_WIDTH), else None."""
    for y in range(start_row, len(lines)):
        row = plain(lines, y)
        i = row.find(needle)
        if i >= 0:
            return xterm_width(row[:i]), y
    return None


def in_tree(dash, lines, needle, start_row=0):
    """(x, y) of the first cell of `needle` in the tree's columns (a narrow tree cuts its rows short)."""
    x0, _y, w, _h = dash._rects["tree"]
    for y in range(start_row, len(lines)):
        i = plain(lines, y)[x0:x0 + w].find(needle)
        if i >= 0:
            return xterm_width(plain(lines, y)[:x0 + i]), y
    return None


def tree_top(dash) -> int:
    """The screen row of the tree pane's top line: the session window's title line, where the tree has no label (owner
    labels on lines; the tree and the listing have none), so it is found by its rect, not its title."""
    return dash._rects["tree"][1] + dash._ws[0]


def close_marks(lines, icons) -> list[tuple[int, int]]:
    """Every cell drawn with the set's close glyph whose hit is a close target, in xterm.js columns."""
    mark, out = d.icon("close", icons), []
    for y in range(len(lines)):
        for x, ch in enumerate(cells(plain(lines, y))):
            if ch == mark and d.hit_at(lines, x, y).get("hit") == ("close",):
                out.append((x, y))
    return out


# ---------- decoding ----------
class Decoder(unittest.TestCase):
    def test_press_release_and_wheel_reports_become_mouse_events(self):
        got = d.KeyDecoder().feed(b"\x1b[<0;10;5M\x1b[<0;10;5m\x1b[<64;3;4M\x1b[<65;3;4M\x1b[<2;7;8M\x1b[<20;1;2M")
        self.assertEqual([(e.kind, e.x, e.y, e.button, e.mods) for e in got],
                         [("press", 9, 4, 0, 0), ("release", 9, 4, 0, 0), ("wheel_up", 2, 3, 0, 0),
                          ("wheel_down", 2, 3, 0, 0), ("press", 6, 7, 2, 0), ("press", 0, 1, 0, 20)])
        self.assertTrue(all(isinstance(e, d.Mouse) and isinstance(e, str) for e in got))
        self.assertEqual(got[0], "mouse_press")

    def test_letters_at_a_prompt_are_typed_whatever_came_with_them(self):
        got = d.KeyDecoder().feed(b"h\x1b[Ijk\x1b[<0;10;5M", typing=True)
        self.assertEqual([(str(k), isinstance(k, d.Typed)) for k in got],
                         [("h", True), ("focus_in", False), ("jk", True), ("mouse_press", False)])

    def test_motion_with_the_left_button_is_a_drag(self):
        (a, b) = d.KeyDecoder().feed(b"\x1b[<32;5;6M\x1b[<52;7;8M")             # 52: with Shift and Ctrl
        self.assertEqual([(e.kind, e.x, e.y, e.button, e.mods) for e in (a, b)], [("drag", 4, 5, 0, 0), ("drag", 6, 7, 0, 20)])

    def test_a_drag_cut_between_reads_still_decodes_at_every_split(self):
        raw = b"\x1b[<32;123;45M"
        for cut in range(1, len(raw)):
            with self.subTest(cut=cut):
                dec = d.KeyDecoder()
                self.assertEqual(dec.feed(raw[:cut]), [])
                (e,) = dec.feed(raw[cut:])
                self.assertEqual((e.kind, e.x, e.y), ("drag", 122, 44))

    def test_a_run_of_drags_collapses_to_its_newest_in_order(self):
        dec = d.KeyDecoder()
        got = dec.feed(b"\x1b[<0;1;1M\x1b[<32;2;1M\x1b[<32;3;1M\x1b[<32;4")
        got += dec.feed(b";1M\x1b[<0;4;1m\x1b[<0;9;9M\x1b[<32;9;8M\x1b[<32;9;7Mq")
        got = d.collapse_drags(got)
        self.assertEqual([(str(e), getattr(e, "x", None), getattr(e, "y", None)) for e in got],
                         [("mouse_press", 0, 0), ("mouse_drag", 3, 0), ("mouse_release", 3, 0), ("mouse_press", 8, 8),
                          ("mouse_drag", 8, 6), ("q", None, None)])

    def test_ctrl_and_shift_arrows_have_names_at_every_split(self):
        for mod, n in (("ctrl", 5), ("shift", 2)):
            for c, way in zip("ABCD", ("up", "down", "right", "left")):
                raw = f"\x1b[1;{n}{c}".encode()
                self.assertEqual(d.KeyDecoder().feed(raw), [f"{mod}_{way}"])
                for cut in range(1, len(raw)):
                    dec = d.KeyDecoder()
                    self.assertEqual(dec.feed(raw[:cut]) + dec.feed(raw[cut:]), [f"{mod}_{way}"])
        self.assertEqual(d.KeyDecoder().feed(b"\x1b[1;3A"), [])                  # Alt: still dropped

    def test_other_motion_extra_buttons_and_legacy_reports_are_dropped(self):
        # (a motion report with the release's final m is a release: test_off_screen)
        self.assertEqual(d.KeyDecoder().feed(b"\x1b[<33;5;5M\x1b[<34;5;5M\x1b[<96;5;5M\x1b[<160;5;5M\x1b[<128;1;1M\x1b[<1;2Mx"), ["x"])
        # motion with no button (35, only under ?1003h, while the terminal has lost a release): a move (test_pick_drop)
        self.assertEqual([(e.kind, e.x, e.y) for e in d.KeyDecoder().feed(b"\x1b[<35;5;5M\x1b[<51;6;5M")],
                         [("move", 4, 4), ("move", 5, 4)])
        # the sideways wheel is kept since ("horizontal scrolling ?"): it scrolls an unwrapped pane sideways
        self.assertEqual([e.kind for e in d.KeyDecoder().feed(b"\x1b[<66;1;1M\x1b[<67;1;1M")], ["wheel_left", "wheel_right"])
        self.assertEqual(d.KeyDecoder().feed(b"\x1b[M !!y"), ["y"])                 # X10: 3 raw bytes, not keys
        self.assertEqual(d.KeyDecoder().feed(b"\x1b[<0;0;5M\x1b[<0;1;2;3Mz"), ["z"])  # a press off the screen, garbled

    def test_a_report_cut_between_reads_still_decodes_at_every_split(self):
        raw = b"\x1b[<0;123;45M"
        for cut in range(1, len(raw)):
            with self.subTest(cut=cut):
                dec = d.KeyDecoder()
                self.assertEqual(dec.feed(raw[:cut]), [])
                self.assertTrue(dec.pending)
                (e,) = dec.feed(raw[cut:])
                self.assertEqual((e.kind, e.x, e.y), ("press", 122, 44))

    def test_mixed_key_and_mouse_bursts_keep_their_order(self):
        dec = d.KeyDecoder()
        got = dec.feed(b"j\x1b[<0;5;5Mk\x1b[A\x1b[<65;1;1M\x1b[<0;9")
        got += dec.feed(b";9mq")
        self.assertEqual([str(e) for e in got], ["down", "mouse_press", "up", "up", "mouse_wheel_down", "mouse_release", "q"])


# ---------- the screen: modes on and off ----------
def screen_out(mouse=True, body=None):
    out = io.StringIO()
    con = Console(file=out, width=20, height=3, force_terminal=True)
    with d.Screen(con, mouse=mouse) as screen:
        if body:
            body(screen)
    return out.getvalue()


class Modes(unittest.TestCase):
    def test_clicks_wheel_and_drags_in_sgr_never_other_motion(self):
        self.assertEqual(d.Screen.MOUSE_ON, ON)
        for motion in ("?1000h", "?1003h", "?1005h", "?1015h"):
            self.assertNotIn(motion, d.Screen.MOUSE_ON)

    def test_the_screen_turns_mouse_reporting_on_and_off_after_focus(self):
        out = screen_out(True)
        self.assertEqual(out.count(ON), 1)
        self.assertEqual(out.count(OFF), 1)
        self.assertLess(out.index(ON), out.index(OFF))
        self.assertLess(out.index("\x1b[?1004h"), out.index(ON))

    def test_mouse_off_sends_no_enable_sequence(self):
        out = screen_out(False)
        self.assertNotIn("?1002h", out); self.assertNotIn("?1006h", out)
        self.assertIn("\x1b[?1004l", out)                                    # focus still restored

    def test_a_crash_inside_the_screen_still_turns_it_off(self):
        out = io.StringIO()
        con = Console(file=out, width=20, height=3, force_terminal=True)
        with self.assertRaises(RuntimeError):
            with d.Screen(con, mouse=True):
                raise RuntimeError("boom")
        self.assertTrue(out.getvalue().endswith("\x1b[?1049l") or OFF in out.getvalue())
        self.assertLess(out.getvalue().index(ON), out.getvalue().rindex(OFF))

    def test_the_setting_toggles_it_at_once_and_only_on_change(self):
        def body(screen):
            screen.set_mouse(False); screen.set_mouse(False); screen.set_mouse(True); screen.set_mouse(True)
        out = screen_out(True, body)
        self.assertEqual((out.count(ON), out.count(OFF)), (2, 2))            # on, off, on, off at exit
        out = screen_out(False, lambda s: s.set_mouse(True))
        self.assertEqual((out.count(ON), out.count(OFF)), (1, 1))

    def test_suspend_hands_the_terminal_back_and_resume_takes_it_again(self):
        out = io.StringIO()
        con = Console(file=out, width=20, height=3, force_terminal=True)
        calls = []
        with d.Screen(con, mouse=True) as screen:
            def kill(pid, sig):
                calls.append(("stopped", out.getvalue().count(ON), out.getvalue().count(OFF)))
            handler = d.suspender(screen, lambda: calls.append("restore"), lambda: calls.append("reenter"),
                                  lambda: calls.append("wake"), kill=kill)
            old = signal.getsignal(signal.SIGTSTP)
            try:
                handler()
                self.assertIs(signal.getsignal(signal.SIGTSTP), handler)     # armed again for the next Ctrl+Z
            finally:
                signal.signal(signal.SIGTSTP, old)
            self.assertEqual(calls, ["restore", ("stopped", 1, 1), "reenter", "wake"])   # off before it stops
            self.assertEqual(out.getvalue().count(ON), 2)                    # on again after fg
            self.assertIsNone(screen.size)                                   # and a full repaint
        self.assertEqual(out.getvalue().count(OFF), 2)

    def test_a_suspend_during_a_write_waits_for_its_end(self):
        """A real signal in the middle of every kind of write to the terminal, as Python refuses a write inside a flush."""
        calls = []

        class Out(io.StringIO):
            busy = armed = False

            def flush(self):
                if self.busy:
                    raise RuntimeError("reentrant call")
                self.busy = True
                try:
                    if self.armed:
                        self.armed = False
                        signal.raise_signal(signal.SIGTSTP)
                finally:
                    self.busy = False
        out = Out()
        con = Console(file=out, width=20, height=3, force_terminal=True)
        old = signal.getsignal(signal.SIGTSTP)
        try:
            with d.Screen(con, mouse=True) as screen:
                signal.signal(signal.SIGTSTP, d.suspender(screen, lambda: None, lambda: None, lambda: calls.append("wake"),
                                                          kill=lambda pid, sig: calls.append("stopped")))
                for what, write in (("a frame", lambda: screen.update(d.Text("hello"))), ("the bell", d.ring),
                                    ("a copy", lambda: d.copy_to_clipboard("x", out)),
                                    ("the Mouse setting", lambda: screen.set_mouse(not screen.want_mouse))):
                    with self.subTest(what), unittest.mock.patch.object(sys, "__stdout__", out), \
                            unittest.mock.patch.object(d, "is_wsl", lambda: False):
                        calls.clear()
                        screen.update(d.Text("before"))
                        out.armed = True
                        write()
                        self.assertEqual(calls, ["stopped", "wake"])
                        self.assertEqual((screen.open, screen.size, screen.lines), (True, None, []))   # all drawn again
        finally:
            signal.signal(signal.SIGTSTP, old)


# ---------- main(): the live loop's ways out, the flag, a TTY ----------
class MainLoop(unittest.TestCase):
    def run_main(self, reads, *args, tty=True):
        """main() on a fake session with a scripted key reader; returns (its output, the exception or None, the events
        the dashboard's mouse() got)."""
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        s = Session(tmp.name, bell=False); self.addCleanup(s.close)
        s.write(s.main, msg("user", 1, "hello"))
        out, seen = io.StringIO(), []
        script = list(reads)

        @contextlib.contextmanager
        def fake_keys(screen=None):
            def read(t):
                if not script:
                    return "q"
                k = script.pop(0)
                if isinstance(k, BaseException) or (isinstance(k, type) and issubclass(k, BaseException)):
                    raise k
                if callable(k):
                    return k()
                return k
            yield read
        real_mouse = d.Dashboard.mouse

        def spy(dash, ev):
            seen.append(ev)
            return real_mouse(dash, ev)
        stdin = unittest.mock.Mock(); stdin.isatty.return_value = tty
        argv = ["spyrig", str(s.tasks.parent), "--fresh", "--width", "120", "--height", "40", *args]
        err, old_term = None, signal.getsignal(signal.SIGTERM)
        with unittest.mock.patch.object(sys, "argv", argv), unittest.mock.patch.object(d, "keys", fake_keys), \
                unittest.mock.patch.object(sys, "stdin", stdin), unittest.mock.patch.object(sys, "stdout", out), \
                unittest.mock.patch.object(d.Dashboard, "mouse", spy), \
                unittest.mock.patch.object(d, "Console", lambda **kw: Console(file=out, force_terminal=True, **kw)):
            try:
                d.main()
            except BaseException as e:   # SystemExit from SIGTERM, a crash
                err = e
            finally:
                signal.signal(signal.SIGTERM, old_term)
        return out.getvalue(), err, seen

    def assert_restored(self, out):
        self.assertIn(ON, out)
        self.assertLess(out.index(ON), out.rindex(OFF))
        self.assertEqual(out.count(ON), out.count(OFF))

    def test_quit_ctrl_c_a_crash_and_sigterm_each_turn_it_off(self):
        out, err, _ = self.run_main(["q"])
        self.assertIsNone(err); self.assert_restored(out)
        out, err, _ = self.run_main([KeyboardInterrupt])
        self.assertIsNone(err); self.assert_restored(out)                    # Ctrl+C: caught, a clean exit
        out, err, _ = self.run_main([RuntimeError("boom")])
        self.assertIsInstance(err, RuntimeError); self.assert_restored(out)  # a crash: the exception still leaves
        out, err, _ = self.run_main([lambda: os.kill(os.getpid(), signal.SIGTERM) or None])
        self.assertIsInstance(err, SystemExit); self.assert_restored(out)    # a kill unwinds through the screen

    def test_no_mouse_flag_and_no_tty_never_enable_it(self):
        for args, tty in ((["--no-mouse"], True), ([], False)):
            with self.subTest(args=args, tty=tty):
                out, err, _ = self.run_main([d.Mouse("press", 3, 3), "q"], *args, tty=tty)
                self.assertIsNone(err)
                self.assertNotIn("?1002h", out); self.assertNotIn("?1006h", out)

    def test_the_settings_row_switches_reporting_off_and_on_at_once(self):
        last = len(d.SETTINGS) - 1   # Mouse needs focus is the last row, Mouse the one above it
        out, err, _ = self.run_main(["o", "end", "up", "right", "right", "esc", "q"])
        self.assertEqual(d.SETTINGS[last - 1][0], "mouse")
        self.assertIsNone(err)
        self.assertEqual((out.count(ON), out.count(OFF)), (2, 2))

    def test_a_click_is_matched_against_the_frame_on_screen_and_releases_do_nothing(self):
        out, err, seen = self.run_main([d.Mouse("press", 10, 8), d.Mouse("release", 10, 8), "q"])
        self.assertIsNone(err)
        self.assertEqual([e.kind for e in seen], ["press"])                  # the release never reaches the dashboard
        self.assertEqual(seen[0].hit.get("hit")[0], "node")                  # a box, read from Screen.lines

    def test_once_never_enables_it(self):
        out, err, _ = self.run_main([], "--once")
        self.assertIsNone(err)
        self.assertNotIn("?1002h", out); self.assertNotIn("?1004h", out)


@unittest.skipUnless(hasattr(pty, "fork") and sys.platform.startswith("linux"), "needs a pty")
class RealTerminal(unittest.TestCase):
    """The real thing on a pseudo-terminal: cbreak, select, signals. Ctrl+Z goes through the suspend handler (the child
    is in an orphaned process group, so the stop itself is discarded by the kernel and it carries on at once)."""

    def spawn(self, *args):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        s = Session(tmp.name, bell=False); self.addCleanup(s.close)
        s.write(s.main, msg("user", 1, "hello"))
        env = dict(os.environ, HOME=str(s.home), SPYRIG_PREFS=str(s.root / "prefs.json"), SPYRIG_EVENTS=str(s.events),
                   TERM="xterm-256color", COLUMNS="100", LINES="30")
        pid, fd = pty.fork()
        if pid == 0:   # pragma: no cover (the child)
            os.execve(sys.executable, [sys.executable, str(HERE / "dashboard.py"), str(s.tasks.parent), "--fresh",
                                       "--width", "100", "--height", "30", *args], env)
        self.addCleanup(lambda: (os.close(fd)))
        return pid, fd

    def read_until(self, fd, buf, needle, timeout=20.0):
        end = time.time() + timeout
        while needle not in buf and time.time() < end:
            if select.select([fd], [], [], 0.2)[0]:
                try:
                    chunk = os.read(fd, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                buf += chunk
        return buf

    def finish(self, pid):
        end = time.time() + 20
        while time.time() < end:
            done, status = os.waitpid(pid, os.WNOHANG)
            if done:
                return status
            time.sleep(0.05)
        os.kill(pid, signal.SIGKILL); os.waitpid(pid, 0)
        self.fail("the dashboard did not exit")

    def test_q_ctrl_c_and_ctrl_z_on_a_real_terminal(self):
        on, off = ON.encode(), OFF.encode()
        for keys, want_on in ((b"q", 1), (b"\x03", 1), (b"\x1a", 2)):
            with self.subTest(keys=keys):
                pid, fd = self.spawn()
                buf = self.read_until(fd, b"", on)
                self.assertIn(on, buf)
                buf = self.read_until(fd, buf, b" process")              # the first frame is up
                os.write(fd, keys)
                if keys == b"\x1a":                                        # suspended (and resumed): then quit
                    buf = self.read_until(fd, buf, on + b"", timeout=1) if buf.count(on) < 2 else buf
                    end = time.time() + 10
                    while buf.count(on) < 2 and time.time() < end:
                        buf = self.read_until(fd, buf, b"\x00", timeout=0.3)
                    os.write(fd, b"q")
                buf = self.read_until(fd, buf, b"\x1b[?1049l")
                self.finish(pid)
                buf = self.read_until(fd, buf, b"\x00", timeout=0.3)
                self.assertEqual((buf.count(on), buf.count(off)), (want_on, want_on), buf[-300:])
                self.assertLess(buf.rindex(on), buf.rindex(off))

    def test_no_mouse_on_a_real_terminal(self):
        pid, fd = self.spawn("--no-mouse")
        buf = self.read_until(fd, b"", b" process")
        os.write(fd, b"q")
        buf = self.read_until(fd, buf, b"\x1b[?1049l")
        self.finish(pid)
        self.assertNotIn(b"?1002h", buf); self.assertIn(b"\x1b[?1004h", buf)


class Held(unittest.TestCase):
    """What a window drag starts from: the press kept while the button is down."""

    def box(self):
        dash = grid_dash()
        lines = draw(dash)
        x, y = find(lines, lambda m: m.get("hit") == ("node", "b2"))
        return dash, lines, x + 4, y                                         # on its title (its corner is a splitter)

    def down(self, dash, lines, x, y, button=0):
        ev = d.Mouse("press", x, y, button)
        ev.hit = d.hit_at(lines, x, y)
        return dash.key(ev)

    def test_a_press_is_kept_until_its_release_a_lost_focus_or_a_resize(self):
        for end in ("release", "focus_out", "resize"):
            with self.subTest(end=end):
                dash, lines, x, y = self.box()
                self.down(dash, lines, x, y)
                self.assertEqual((dash.held.x, dash.held.y, dash.held.hit["hit"]), (x, y, ("node", "b2")))
                self.assertTrue(dash.mouse_hold(d.Mouse("drag", x + 5, y)))          # the window follows the pointer
                self.assertFalse(dash.mouse_hold(d.Mouse("release", x, y, 2)))       # another button's
                self.assertIsNotNone(dash.held)
                if end == "release":
                    self.assertTrue(dash.mouse_hold(d.Mouse("release", x + 5, y)))
                else:
                    dash.key(end)
                self.assertIsNone(dash.held)
                self.assertIsNone(dash.doc_drag)

    def test_only_a_left_press_that_acts_is_kept(self):
        dash, lines, x, y = self.box()
        press(dash, lines, x, y, button=2)
        press(dash, lines, x, y, "wheel_up")
        self.assertIsNone(dash.__dict__.get("held"))
        dash.a.mouse_focus = True
        dash.key("focus_out"); dash.key("focus_in")
        press(dash, lines, x, y)                                             # only focused the terminal
        self.assertIsNone(dash.__dict__.get("held"))

    def test_a_drag_on_its_own_changes_nothing(self):
        dash, lines, x, y = self.box()
        before, idle = (dash.sel, shown(dash)), dash.animator().idle_since
        press(dash, lines, 5, 5, "drag")                                     # were it to reach key() alone
        self.assertEqual(((dash.sel, shown(dash)), dash.animator().idle_since), (before, idle))
        press(dash, lines, x, y + 2); press(dash, lines, x, y + 2)
        self.assertEqual(shown(dash), "zoom")                                  # still a double-click (on a line)

    def test_a_drag_neither_ends_the_screensaver_nor_counts_for_the_focusing_click(self):
        dash, lines, x, y = self.box()
        dash.a.mouse_focus = True
        dash.animator().saver = object()
        with unittest.mock.patch.object(dash, "mouse_has_focus") as asked:
            press(dash, lines, x, y, "drag")
        asked.assert_not_called()
        self.assertIsNotNone(dash.animator().saver)

    def test_modified_arrows_are_the_windows_never_the_contents(self):
        for k in sorted(d.MOD_ARROWS):
            with self.subTest(k=k):
                dash, lines, x, y = self.box()
                sel = dash.sel
                self.assertTrue(dash.key(k)); self.assertEqual((dash.sel, shown(dash)), (sel, "grid"))
                dash.key("?"); draw(dash); dash.key(k); self.assertTrue(dash.help)   # not "any other key"
                for _ in range(2):                                            # the offer to fill the rest, then help
                    if dash.overlay_name() == "help":                         # (Ctrl+Down put its window away)
                        dash.key("esc")
                dash.key("/"); dash.key(k); self.assertEqual(dash.filter_edit, "")
                dash.key("esc")
                dash.animator().saver = object()
                dash.key(k); self.assertIsNotNone(dash.animator().saver)


# ---------- hit-testing: grid, tree, zoom ----------
class Grid(unittest.TestCase):
    def test_a_click_selects_a_box_and_a_double_click_zooms_at_every_width_and_icon_set(self):
        for icons in d.ICON_SETS:
            for width in WIDTHS:
                with self.subTest(icons=icons, width=width):
                    dash = grid_dash(icons)
                    lines = draw(dash, width)
                    for bid in [b for b in dash.order if b != "finished"]:
                        at = find(lines, lambda m, bid=bid: m.get("hit") == ("node", bid))
                        if at is None:
                            continue                                  # on another page
                        press(dash, lines, *at)
                        self.assertEqual(dash.sel, bid)
                        dash._click = None                            # the next box is a fresh first click
                    at = find(lines, lambda m: m.get("hit") == ("node", "main"))
                    press(dash, lines, *at); press(dash, lines, *at)
                    self.assertEqual((shown(dash), dash.sel), ("zoom", "main"))

    def test_the_title_text_maps_to_its_own_box_in_xterm_columns(self):
        for icons in d.ICON_SETS:
            for width in WIDTHS:
                with self.subTest(icons=icons, width=width):
                    dash = grid_dash(icons)
                    lines = draw(dash, width)
                    for title, bid in (("gate web", "b1"), ("test:all", "b2"), ("Stuck agent", "a3")):
                        at = text_at(lines, title)
                        if at is None:
                            continue
                        self.assertEqual(d.hit_at(lines, *at).get("hit"), ("node", bid))
                        self.assertEqual(d.hit_at(lines, at[0] + len(title) - 1, at[1]).get("hit"), ("node", bid))

    def test_a_slow_second_press_or_another_target_is_not_a_double_click(self):
        dash = grid_dash()
        lines = draw(dash)
        at = find(lines, lambda m: m.get("hit") == ("node", "main"))
        b2 = find(lines, lambda m: m.get("hit") == ("node", "b2"))
        press(dash, lines, *at); press(dash, lines, *b2)
        self.assertEqual((shown(dash), dash.sel), ("grid", "b2"))
        t = time.time()
        with unittest.mock.patch.object(d.time, "time", return_value=t):
            press(dash, lines, *at)
        with unittest.mock.patch.object(d.time, "time", return_value=t + d.DOUBLE_CLICK + 0.05):
            press(dash, lines, *at)
        self.assertEqual(shown(dash), "grid")
        with unittest.mock.patch.object(d.time, "time", return_value=t + d.DOUBLE_CLICK + 0.15):
            press(dash, lines, *at)                                      # this one is quick after the last
        self.assertEqual(shown(dash), "zoom")

    def test_the_comet_follows_the_click(self):
        dash = grid_dash()
        dash.a.motion, dash.a.comet_on = "full", "focus"
        lines = draw(dash)
        ns = dash._ns
        self.assertTrue(dash.border_painters(ns, ns["a1"], "green"))         # on the selected box
        at = find(lines, lambda m: m.get("hit") == ("node", "b3"))
        press(dash, lines, *at)
        draw(dash)
        self.assertTrue(dash.border_painters(ns, ns["b3"], "green"))         # the click moved it
        self.assertFalse(dash.border_painters(ns, ns["a1"], "green"))

    def test_a_clock_set_back_between_two_presses_makes_no_double_click(self):
        """A computer's clock can step back by seconds: two grabs of a title, seconds apart, are still two."""
        dash = d.Dashboard.__new__(d.Dashboard)
        with unittest.mock.patch("time.time", side_effect=[100.0, 98.6, 98.8]):
            self.assertFalse(dash.double(("title", "")))
            self.assertFalse(dash.double(("title", "")), "1.6 s later, on a clock set back 3 s")
            self.assertTrue(dash.double(("title", "")), "a real one still counts")

    def test_the_finished_agents_box_double_click_shows_the_sidebar_like_enter(self):
        dash = grid_dash()
        lines = draw(dash)
        x, y = find(lines, lambda m: m.get("hit") == ("node", "finished"))
        press(dash, lines, x + 4, y + 1); press(dash, lines, x + 4, y + 1)       # a line in it (its name maximizes it)
        self.assertTrue(dash.sidebar)                                           # (the tree is the sidebar since phase 3)

    def test_the_wheel_over_a_box_scrolls_that_box_not_the_selection(self):
        dash = grid_dash()
        dash._ns["b2"].lines = [Text(f"line {i}") for i in range(80)]
        dash.sel = "main"
        lines = draw(dash, 200, 60)
        at = find(lines, lambda m: m.get("hit") == ("node", "b2"))
        newest = "line 79" in "\n".join(plain(lines, y) for y in range(len(lines)))
        self.assertTrue(newest)
        press(dash, lines, *at, "wheel_up"); press(dash, lines, *at, "wheel_up")
        self.assertEqual(dash.sel, "main")                                  # the selection stays put
        self.assertEqual(dash.box_scroll("b2"), 2 * d.WHEEL_LINES)
        lines = draw(dash, 200, 60)
        self.assertNotIn("line 79", "\n".join(plain(lines, y) for y in range(len(lines))))   # scrolled back
        for _ in range(5):
            press(dash, lines, *at, "wheel_down")
        self.assertEqual(dash.box_scroll("b2"), 0)                          # back at the newest line: following
        for _ in range(100):
            press(dash, lines, *at, "wheel_up"); lines = draw(dash, 200, 60)
        top = dash.box_scroll("b2")
        press(dash, lines, *at, "wheel_down")
        self.assertEqual(dash.box_scroll("b2"), top - d.WHEEL_LINES)        # clamped at the first line: answers at once

    def test_a_click_on_a_line_selects_it_and_a_double_click_or_enter_drills_into_that_line(self):
        """(converted by design: one
        click drilled in)."""
        for scrolled in (0, 9):
            for how in ("double", "enter"):
                with self.subTest(scrolled=scrolled, how=how):
                    dash = grid_dash()
                    dash._ns["b2"].lines = [Text(f"line {i}") for i in range(80)]
                    dash.sel = "main"
                    if scrolled:
                        dash.box_back = {"b2": scrolled}
                    lines = draw(dash, 200, 60)
                    target = 75 - scrolled
                    at = text_at(lines, f"line {target}")
                    press(dash, lines, *at)
                    self.assertEqual((shown(dash), dash.sel, dash.box_line("b2")), ("grid", "b2", target))
                    lines = draw(dash, 200, 60)
                    self.assertEqual(text_at(lines, f"line {target}"), at, "the line clicked stays where it was")
                    if how == "double":
                        press(dash, lines, *at)
                    else:
                        dash._click = None
                        dash.key("enter")
                    self.assertEqual((shown(dash), dash.sel), ("zoom", "b2"))
                    self.assertEqual(proc_z(dash)["cursor"], target)
                    self.assertFalse(proc_z(dash)["follow"])

    def test_the_right_button_does_nothing(self):
        dash = grid_dash()
        lines = draw(dash)
        at = find(lines, lambda m: m.get("hit") == ("node", "b2"))
        press(dash, lines, *at, button=2)
        self.assertEqual(dash.sel, "a1")


class Tree(unittest.TestCase):
    def test_a_click_on_a_row_selects_it_a_second_drills_in_and_the_wheel_over_the_rows_moves_the_selection(self):
        """a process that is not the one shown "should just show that below the process tree, not
        just drill right into it" (the sidebar's rows: a click selects, a second one zooms)."""
        for icons in d.ICON_SETS:
            for width in WIDTHS:
                with self.subTest(icons=icons, width=width):
                    dash = grid_dash(icons); dash.sidebar = True
                    lines = draw(dash, width, 70)
                    row = tree_top(dash) + 1                                    # past the title line over the tree
                    at = in_tree(dash, lines, "Stuck", row)                     # (its row, not a box's name:
                    press(dash, lines, *at)                                    # a box's name double-clicked maximizes)
                    self.assertEqual((dash.sidebar, dash.sel), (True, "a3"))
                    lines = draw(dash, width, 70)
                    press(dash, lines, *in_tree(dash, lines, "Stuck", row))
                    # (its window beside the tree, standing in for the boxes; it was maximized)
                    self.assertEqual((dash.desk().stand_in_for(dash.DOC), dash.sel), (dash.proc_wid("a3"), "a3"))
                    dash.key("esc"); lines = draw(dash, width, 70)              # its window closes: the boxes again
                    i = dash.tree_order.index("a3")
                    press(dash, lines, 5, at[1], "wheel_down")
                    self.assertEqual(dash.sel, dash.tree_order[i + 1])
                    press(dash, lines, 5, at[1], "wheel_up"); press(dash, lines, 5, at[1], "wheel_up")
                    self.assertEqual(dash.sel, dash.tree_order[i - 1])


class Zoom(unittest.TestCase):
    def zoomed(self, icons="emoji", width=160):
        dash = grid_dash(icons)
        dash._ns["b2"].lines = [Text(f"line {i}") for i in range(60)]
        dash._ns["b2"].details = [f"line {i} in full " + "word " * 80 for i in range(60)]
        dash.sel = "b2"
        dash.key("enter")
        return dash, draw(dash, width)

    def test_a_click_puts_the_cursor_on_that_line_in_every_icon_set(self):
        for icons in d.ICON_SETS:
            for width in WIDTHS:
                with self.subTest(icons=icons, width=width):
                    dash, lines = self.zoomed(icons, width)
                    at = text_at(lines, "line 50")
                    press(dash, lines, at[0] + 2, at[1])
                    self.assertEqual((proc_z(dash)["cursor"], proc_z(dash)["follow"]), (50, False))
                    lines = draw(dash, width)
                    at = text_at(lines, "line 59")
                    press(dash, lines, at[0], at[1])
                    self.assertEqual((proc_z(dash)["cursor"], proc_z(dash)["follow"]), (59, True))   # the last line: follow

    def test_the_title_is_the_windows_and_a_click_on_it_keeps_it(self):
        # zoom's title went back on a click until the process window (redesign phase 2): the title line
        # is its window's now (a drag moves it, a double-click restores it, its ✕ closes it)
        for icons in d.ICON_SETS:
            with self.subTest(icons=icons):
                dash, lines = self.zoomed(icons)
                wid = zoomed(dash)
                self.assertEqual(close_marks(lines, icons), [])        # no pane has a close mark (no pane buttons)
                at = text_at(lines, " test:all ")
                press(dash, lines, at[0] + 2, at[1])
                self.assertEqual(zoomed(dash), wid)

    def test_the_wheel_scrolls_the_pane_under_it_and_a_click_focuses_the_detail(self):
        dash, lines = self.zoomed()
        at = text_at(lines, "line 55")
        top = proc_z(dash)["top"]
        press(dash, lines, at[0], at[1], "wheel_up"); draw(dash)
        z = proc_z(dash)
        self.assertEqual((z["cursor"], z["top"], z["follow"]), (59, top - d.WHEEL_LINES, False))   # the view, not the cursor
        det = find(lines, lambda m: (m.get("hit") or ("",))[0] == "zdetail")
        press(dash, lines, *det, "wheel_down"); press(dash, lines, *det, "wheel_down")
        self.assertEqual(proc_z(dash)["dscroll"], 2 * d.WHEEL_LINES)
        self.assertEqual(proc_z(dash)["focus"], "list")                         # the wheel never moves the focus
        press(dash, lines, *det)
        self.assertEqual(proc_z(dash)["focus"], "detail")

    def test_the_wheel_scrolls_a_listing_as_a_box_and_a_key_brings_the_view_back(self):
        """The cursor stays on its line, out of view too, as new lines come; at the newest line it follows again."""
        dash, lines = self.zoomed()
        at, z = text_at(lines, "line 55"), proc_z(dash)
        end = z["top"]
        turn = lambda k, times=1: [(press(dash, lines, *at, "wheel_" + k), draw(dash)) for _ in range(times)]
        turn("down")
        self.assertEqual((z["top"], z["follow"]), (end, True))                  # at the newest already: nothing
        turn("up", 12)
        self.assertEqual((z["top"], z["cursor"], z["follow"]), (max(0, end - 12 * d.WHEEL_LINES), 59, False))
        self.assertFalse(z["top"] <= z["cursor"] < z["top"] + z["room"])        # out of view, and the view stays
        turn("down", 12)
        self.assertEqual((z["top"], z["follow"]), (end, True))                  # back at the newest: it follows again
        turn("up", 12)
        dash.key("up"); draw(dash)
        self.assertEqual(z["cursor"], 58)                                       # a key: from the cursor's line, in view
        self.assertTrue(z["top"] <= 58 < z["top"] + z["room"])
        turn("up", 12); turn("down", 12)
        self.assertEqual((z["cursor"], z["follow"]), (58, False))               # it did not follow: it stays put


# ---------- overlays ----------
def rows(tasks):
    return [ov.Row(tasks=tasks / f"s{i}", project=f"proj{i}", title=f"title {i}", state="active", last=time.time())
            for i in range(4)]


def opened(name, icons="emoji"):
    dash = grid_dash(icons)
    if name == "settings":
        dash.key("o")
    elif name == "info":
        dash.key("i")
    elif name == "timeline":
        dash.timeline_lines = lambda now: [Text(f"event {i}") for i in range(200)]
        dash.key("H")
    elif name == "waits":
        dash.wait_items = lambda now=None: [dict(tasks=dash.tasks, node=n, kind="question", mark="?", what=f"wait {n}",
                                                 where="here", since=time.time(), dim=False) for n in ("a1", "a2", "b2")]
        dash.key("w")
    elif name == "layouts":
        dash.layouts_saved = lambda: {f"layout {i}": {} for i in range(3)}
        dash.key("L")
    elif name == "help":
        dash.key("?")
    elif name == "overview":
        dash.key("m")
        dash.overview.update(rows=rows(Path("/tmp/x")), at=time.time())
    elif name == "picker":
        tasks = [Path(f"/tmp/s{i}/tasks") for i in range(8)]
        dash.picker = dict(rows=[dict(tasks=t, id=f"s{i}", ago="1m", state="active", agents=1, project="p")
                                 for i, t in enumerate(tasks)], i=0, origin=tasks[0])
        dash.previewed = []   # made-up sessions: record what would show behind the list instead of loading it
        dash.preview_session = dash.previewed.append
    return dash


OVERLAYS = ("settings", "info", "timeline", "waits", "help", "overview", "picker", "layouts")
TITLES = {"settings": " settings ", "info": " info ", "timeline": " history ", "waits": " waiting on you",
          "help": " help ", "overview": " live sessions", "picker": " sessions ",
          "layouts": " saved layouts "}


class Overlays(unittest.TestCase):
    def test_every_overlay_has_a_close_mark_that_closes_it_in_every_icon_set_and_width(self):
        for name in OVERLAYS:
            for icons in d.ICON_SETS:
                for width in WIDTHS:
                    with self.subTest(overlay=name, icons=icons, width=width):
                        dash = opened(name, icons)
                        lines = draw(dash, width, 45)
                        title = text_at(lines, TITLES[name], start_row=2)
                        self.assertIsNotNone(title)
                        marks = [m for m in close_marks(lines, icons) if m[1] == title[1]]
                        self.assertEqual(len(marks), 1)                      # on the title's border row, once
                        self.assertEqual(dash.overlay_name(), name)
                        press(dash, lines, *marks[0])
                        self.assertIsNone(dash.overlay_name())

    def test_a_click_outside_keeps_it_open_and_only_focuses_the_window_clicked(self):
        """Window contract D2: a floating dialog is an ordinary window; a click on the window behind it gives that
        window the keys (a first click: nothing selected) and the dialog stays open."""
        for name in ("settings", "info", "timeline", "waits", "picker", "layouts"):
            with self.subTest(overlay=name):
                dash = opened(name)
                lines = draw(dash, 160, 45)
                at = find(lines, lambda m: m.get("hit", ("",))[0] == "node" and m["hit"][1] != dash.sel and not m.get("area"))
                was = dash.sel
                press(dash, lines, *at)
                opened_ = [name, dash.DETAILS] if name == "info" else [name]   # (info's details open with it)
                self.assertEqual((dash.open_overlays(), dash.overlay_name(), dash.sel, shown(dash)), (opened_, None, was, "grid"))
        dash = opened("help")                                                   # a click on its blank space: nothing
        lines = draw(dash, 160, 45)
        y = next(y for y in range(len(lines)) if "Attention hooks" in plain(lines, y)) + 1
        press(dash, lines, 60, y)
        self.assertEqual(dash.overlay_name(), "help")

    def test_a_click_inside_does_not_close_it(self):
        for name in ("settings", "info", "timeline", "waits", "overview", "picker", "layouts"):
            with self.subTest(overlay=name):
                dash = opened(name)
                lines = draw(dash, 160, 45)
                title = text_at(lines, TITLES[name], start_row=2)
                press(dash, lines, title[0] + 3, title[1] + 1)
                self.assertEqual(dash.overlay_name(), name)

    def test_settings_rows_select_double_click_changes_and_the_wheel_moves(self):
        for icons in d.ICON_SETS:
            with self.subTest(icons=icons):
                dash = opened("settings", icons)
                lines = draw(dash, 160, 45)
                at = text_at(lines, "Token gauge")
                g = [k for k, *_ in d.SETTINGS].index("gauge_at")
                press(dash, lines, *at)
                self.assertEqual(dash.settings["i"], g)
                self.assertEqual(dash.gauge_at, "top")
                press(dash, lines, *at)
                self.assertEqual(dash.gauge_at, "bottom")                   # a double-click: Enter, the next value
                press(dash, lines, *at, "wheel_down")
                self.assertEqual(dash.settings["i"], g + 1)                  # the next row (past no heading)
                self.assertEqual([k for k, *_ in d.SETTINGS][-2:], ["mouse", "mouse_focus"])

    def test_a_single_click_on_the_arrows_or_the_value_steps_the_setting(self):
        """only double click changed a setting; the arrows now step it with one click each."""
        for icons in d.ICON_SETS:
            with self.subTest(icons=icons):
                dash = opened("settings", icons)
                lines = draw(dash, 160, 45)
                y = text_at(lines, "Token gauge")[1]
                g = [k for k, *_ in d.SETTINGS].index("gauge_at")
                right = find(lines, lambda m: m.get("hit") == ("set", g, 1))
                left = find(lines, lambda m: m.get("hit") == ("set", g, -1))
                self.assertEqual((right[1], left[1]), (y, y))
                self.assertEqual(plain(lines, y)[left[0]], d.icon("value_open", icons))
                press(dash, lines, *right)
                self.assertEqual((dash.settings["i"], dash.gauge_at), (g, "bottom"))   # one click, one step
                press(dash, lines, *left)
                self.assertEqual(dash.gauge_at, "top")                              # ‹ steps back
                press(dash, lines, *left)
                self.assertEqual(dash.gauge_at, "off")                              # wrapping, never a double

    def test_the_top_bars_close_mark_quits_whatever_is_open(self):
        for icons in d.ICON_SETS:
            for name in (None, "settings", "help"):
                with self.subTest(icons=icons, overlay=name):
                    dash = opened(name, icons) if name else grid_dash(icons)
                    lines = draw(dash, 160, 45)
                    quit_ = [(x, 0) for x, ch in enumerate(cells(plain(lines, 0)))
                             if ch == d.icon("close", icons) and d.hit_at(lines, x, 0).get("hit") == ("quit",)]
                    self.assertEqual(len(quit_), 1)                                 # on the top bar's border, once
                    self.assertFalse(press(dash, lines, *quit_[0]))                 # False: the loop quits

    def test_the_top_bars_close_mark_lines_up_with_zooms(self):
        """the top bar's ✕ and the panes' ✕ did not line up."""
        for icons in d.ICON_SETS:
            for width in WIDTHS:
                with self.subTest(icons=icons, width=width):
                    dash = grid_dash(icons); dash.key("enter")
                    lines = draw(dash, width, 45)
                    mark = d.icon("close", icons)
                    cols = {x for y in range(len(lines)) for x, ch in enumerate(cells(plain(lines, y)))
                            if ch == mark and d.hit_at(lines, x, y).get("hit") in (("quit",), ("close",))}
                    self.assertEqual(len(cols), 1, cols)

    def test_settings_description_room_holds_with_the_mouse_row(self):
        dash = opened("settings")
        dash.settings["i"] = [k for k, *_ in d.SETTINGS].index("mouse")
        lines = draw(dash, 160, 60)
        desc = text_at(lines, "Shift+drag")
        self.assertIsNotNone(desc)                                          # the whole description shows

    def test_waits_rows_select_and_double_click_jumps(self):
        dash = opened("waits")
        lines = draw(dash, 160, 45)
        at = text_at(lines, "wait a2")
        press(dash, lines, *at)
        self.assertEqual(dash.waits["i"], 1)
        press(dash, lines, *at)
        self.assertIsNone(dash.waits)
        self.assertEqual(dash.sel, "a2")

    def test_a_click_selects_an_info_task_and_a_double_click_zooms_into_it(self):
        """A click on a task row (anywhere along it, past its text too) selects it; a second one zooms."""
        for icons in d.ICON_SETS:
            with self.subTest(icons=icons):
                dash = opened("info", icons)
                dash.bg_rows = lambda now: [(time.time(), "main", "gone", "Bash", "an old one", "done", ""),
                                            (time.time(), "main", "b2", "Bash", "test:all", "running", "")]
                lines = draw(dash, 160, 45)
                at = find(lines, lambda m: m.get("hit") == ("info", 1))
                self.assertIsNotNone(at)
                end = max(x for x in range(160) if (d.hit_at(lines, x, at[1]) or {}).get("hit") == ("info", 1))
                self.assertGreater(end, at[0] + 60)                       # the click area spans the row
                press(dash, lines, end, at[1])
                self.assertEqual(dash.info["i"], 1)
                self.assertEqual(shown(dash), "grid")
                press(dash, lines, end, at[1])                            # the same row again: zoom into it
                self.assertIsNone(dash.info)
                self.assertEqual((shown(dash), dash.sel), ("zoom", "b2"))

    def info_with_tasks(self, icons="emoji"):
        dash = opened("info", icons)
        dash.bg_rows = lambda now: [(time.time(), "main", "gone", "Bash", "an old one", "done", ""),
                                    (time.time(), "main", "b2", "Bash", "test:all", "running", "")]
        return dash

    def test_a_click_on_the_info_details_focuses_them_and_the_wheel_scrolls_the_pane_under_it(self):
        """the selected task's details show under the list; the wheel scrolls the pane it is over."""
        dash = self.info_with_tasks()
        lines = draw(dash, 160, 45)
        det = find(lines, lambda m: m.get("pane") == "details")
        self.assertIsNotNone(det)
        lst = find(lines, lambda m: m.get("hit") == ("info", 0))
        press(dash, lines, det[0] + 5, det[1] + 2, "wheel_up")
        self.assertEqual((dash.info["dback"], dash.info["top"]), (d.WHEEL_LINES, 0))   # over the details: its output
        press(dash, lines, det[0] + 5, det[1] + 2, "wheel_down")
        self.assertEqual(dash.info["dback"], 0)
        press(dash, lines, lst[0] + 5, lst[1])                     # a row: selected, the list keeps the focus
        self.assertEqual((dash.info["i"], dash.info["focus"]), (0, "list"))
        press(dash, lines, det[0] + 5, det[1] + 2)                 # the details: focused
        self.assertEqual(dash.info["focus"], "details")
        self.assertEqual(dash.active_window(), "info:details")
        self.assertIsNotNone(dash.info)

    def test_no_click_in_the_info_overlay_opens_an_editor(self):
        """Every click target in it, pressed twice."""
        with unittest.mock.patch.object(d, "open_in_editor", return_value=True) as op, \
                unittest.mock.patch.object(d, "copy_to_clipboard"):
            dash = self.info_with_tasks()
            lines = draw(dash, 160, 45)
            targets = {}
            for y in range(len(lines)):
                for x in range(160):
                    h = d.hit_at(lines, x, y) or {}
                    if h.get("area") == "info" and h.get("hit") not in targets and h.get("hit") != ("quit",):
                        targets[h.get("hit")] = (x, y)
            self.assertIn(("info", 1), targets)
            for hit, (x, y) in targets.items():
                with self.subTest(hit=hit):
                    dash = self.info_with_tasks()
                    lines = draw(dash, 160, 45)
                    press(dash, lines, x, y); press(dash, lines, x, y)
        op.assert_not_called()

    def test_info_history_and_help_scroll_with_the_wheel(self):
        """Info with no task scrolls its text; history, a list, moves its selection a row a notch."""
        for name, at, step in (("info", "top", d.WHEEL_LINES), ("timeline", "i", 1)):
            with self.subTest(overlay=name):
                dash = opened(name)
                if name == "info":
                    dash.info_lines = lambda now: [Text(f"row {i}") for i in range(200)]
                lines = draw(dash, 160, 45)
                press(dash, lines, 60, 20, "wheel_down"); press(dash, lines, 60, 20, "wheel_down")
                self.assertEqual(getattr(dash, name)[at], 2 * step)
                press(dash, lines, 60, 20, "wheel_up")
                self.assertEqual(getattr(dash, name)[at], step)
        dash = opened("help")
        lines = draw(dash, 160, 30)
        first = plain(lines, 7)
        press(dash, lines, 60, 20, "wheel_down")
        self.assertTrue(dash.help)
        lines = draw(dash, 160, 30)
        self.assertNotEqual(plain(lines, 7), first)                         # it scrolled
        text = "\n".join(plain(lines, y) for y in range(len(lines)))
        self.assertIn("█", text)                                            # help has a scroll bar

    def test_help_scrolls_with_keys_too_ignores_a_key_it_does_not_use_and_esc_closes(self):
        dash = opened("help")
        draw(dash, 160, 30)
        first = dash.help_at
        dash.key("pgdn"); draw(dash, 160, 30)                               # a page of key rows: the view follows
        self.assertNotEqual(dash.help_at, first); self.assertGreater(dash.help_top, 0)
        dash.key("end"); draw(dash, 160, 30)
        bottom, last = dash.help_top, dash.help_at
        dash.key("down"); draw(dash, 160, 30)
        self.assertEqual((dash.help_top, dash.help_at), (bottom, last))     # clamped at the end
        dash.key("x")
        self.assertTrue(dash.help)                                          # floating: a key it does not use, nothing
        dash.key("esc")                                                     # (window contract D2)
        self.assertFalse(dash.help)

    def test_session_list_rows_preview_and_a_double_click_keeps(self):
        dash = opened("picker")
        lines = draw(dash, 160, 45)
        at = text_at(lines, "s2")
        press(dash, lines, *at)                                             # a click selects, a
        self.assertEqual((dash.previewed, dash.picker["i"]), ([], 2))       # double-click opens (one click once chose)
        self.assertIsNotNone(dash.picker)
        press(dash, lines, *at)                                             # a double-click keeps it
        self.assertEqual(dash.previewed, [Path("/tmp/s2/tasks")])
        self.assertIsNone(dash.picker)
        dash = opened("picker"); lines = draw(dash, 160, 45)
        self.assertIn("Stuck agent", "".join(plain(lines, y) for y in range(len(lines))))   # the real view, behind
        press(dash, lines, *text_at(lines, "s0"), "wheel_down")
        self.assertEqual(dash.picker["i"], 1)
        self.assertEqual(dash.previewed, [Path("/tmp/s1/tasks")])          # the wheel previews as ↓ does

    def test_a_click_on_an_overview_row_selects_it_and_a_double_click_switches_to_that_session(self):
        """(converted by design: one click switched)."""
        dash = opened("overview")
        lines = draw(dash, 160, 45)
        at = text_at(lines, "title 2")
        with unittest.mock.patch.object(dash, "switch_to") as sw:
            press(dash, lines, *at)
            sw.assert_not_called()
            self.assertIsNotNone(dash.overview)
            i = dash.overview["i"]
            dash._click = None; lines = draw(dash, 160, 45)
            press(dash, lines, *at)                                          # a second click a while later: still
            sw.assert_not_called()                                           # only selects
            self.assertEqual(dash.overview["i"], i)
            press(dash, lines, *at)                                          # a double-click switches
        sw.assert_called_once_with(Path("/tmp/x/s2"))
        self.assertIsNone(dash.overview)


# ---------- the keys row ----------
class KeyHints(unittest.TestCase):
    def test_each_hint_acts_as_its_key_at_every_width_and_icon_set(self):
        for icons in d.ICON_SETS:
            for width in WIDTHS:
                with self.subTest(icons=icons, width=width):
                    dash = grid_dash(icons)
                    lines = draw(dash, width)
                    at = text_at(lines, "? help")
                    press(dash, lines, at[0] + 3, at[1])
                    self.assertTrue(dash.help)
                    dash.help = False
                    lines = draw(dash, width)
                    at = text_at(lines, "o settings")
                    press(dash, lines, at[0] + 4, at[1])
                    self.assertEqual(dash.settings, {"i": 0})
                    lines = draw(dash, width)
                    at = text_at(lines, "Esc close", start_row=len(lines) - 2)   # the settings screen's own row
                    press(dash, lines, at[0], at[1])
                    self.assertIsNone(dash.settings)
                    lines = draw(dash, width)
                    at = text_at(lines, "v tree")
                    if width < 120:                                          # a narrow row drops that hint
                        self.assertIsNone(at)
                        continue
                    press(dash, lines, at[0], at[1])
                    self.assertTrue(dash.sidebar)

    def test_a_two_key_hint_splits_and_arrows_act_per_glyph(self):
        self.assertEqual([a for _, a in d.hint_pieces("", "n/p", "page")], ["pgdn", None, "pgup", "pgdn", "pgdn"])
        self.assertEqual([a for _, a in d.hint_pieces("", "Home/End", "first/live")],
                         ["home", None, "end", None, "home", None, "end"])
        self.assertEqual([a for _, a in d.hint_pieces("", "@updown", "select", "symbols")], ["up", "down", None, None])
        self.assertEqual([a for _, a in d.hint_pieces("", "@updown", "select", "ascii")], ["up", None, "down", None, None])
        self.assertEqual([a for _, a in d.hint_pieces("", "1-9", "jump")], [None, None, None])
        for icons in d.ICON_SETS:
            for screen in d.KEY_SCREENS:
                self.assertEqual(d.keys_row(screen, icons, 120, "", True).plain, d.screen_keys(screen, icons, 120))

    def test_the_quit_hint_quits(self):
        dash = grid_dash("ascii")
        lines = draw(dash, 200)
        at = text_at(lines, "q quit")
        self.assertFalse(press(dash, lines, *at))


# ---------- mouse off, the screensaver, the filter prompt ----------
class Off(unittest.TestCase):
    def test_mouse_off_or_a_snapshot_tags_nothing_and_shows_no_close_mark(self):
        for setup in ("off", "snapshot", "no tty"):
            with self.subTest(setup=setup):
                dash = opened("settings")
                if setup == "off":
                    dash.a.mouse = False
                elif setup == "snapshot":
                    dash.a.animate = False
                else:
                    dash.a.mouse_tty = False
                self.assertFalse(dash.mouse_on())
                lines = draw(dash)
                self.assertIsNone(find(lines, lambda m: True))
                self.assertFalse(close_marks(lines, "emoji"))
                self.assertNotIn("✕", "".join(plain(lines, y) for y in range(8)))

    def test_a_press_ends_the_screensaver_and_does_nothing_else(self):
        dash = grid_dash()
        lines = draw(dash)
        an = dash.animator(); an.saver = object()
        at = find(lines, lambda m: m.get("hit") == ("node", "b2"))
        press(dash, lines, *at)
        self.assertIsNone(an.saver)
        self.assertEqual(dash.sel, "a1")

    def test_a_press_keeps_the_filter_being_typed_and_then_acts(self):
        # windows would not drag while the / filter was typed (the prompt swallowed every press)
        dash = grid_dash()
        lines = draw(dash)
        dash.key("/")
        try:
            at = find(lines, lambda m: m.get("hit") == ("node", "b2"))
            press(dash, lines, *at)
            self.assertEqual((dash.sel, dash.filter_edit, dash.filter), ("b2", None, ""))
            self.assertFalse(d.TEXT_ENTRY.is_set())
        finally:
            d.TEXT_ENTRY.clear()

    def test_a_press_keeps_the_typed_text_as_the_filter(self):
        dash = grid_dash()
        dash.key("/")
        try:
            for k in "b2":
                dash.key(k)
            lines = draw(dash)
            at = find(lines, lambda m: m.get("hit") == ("node", "b2"))
            self.assertIsNotNone(at)
            press(dash, lines, *at)
            self.assertEqual((dash.sel, dash.filter_edit, dash.filter), ("b2", None, "b2"))
        finally:
            d.TEXT_ENTRY.clear()

    def test_the_wheel_leaves_the_filter_typing(self):
        dash = grid_dash()
        lines = draw(dash)
        dash.key("/")
        try:
            at = find(lines, lambda m: m.get("hit") == ("node", "b2"))
            press(dash, lines, *at, kind="wheel_down")
            self.assertEqual(dash.filter_edit, "")
        finally:
            d.TEXT_ENTRY.clear()


# ---------- cost ----------
class Idle(unittest.TestCase):
    def test_the_wait_between_frames_is_the_same_with_the_mouse_on(self):
        dash = grid_dash()
        draw(dash)
        now = time.time()
        on = d.next_wait(dash, now - 1, now)
        dash.a.mouse = False
        draw(dash)
        self.assertEqual(d.next_wait(dash, now - 1, now), on)
        self.assertIsNone(dash.frame_tick())                                # motion off: no tick, mouse or not

    def test_frames_with_the_mouse_on_stay_well_inside_the_budget(self):
        import statistics
        from test_motion import busy_dash
        from spyrig import motion as m
        dash = busy_dash(); dash.a.mouse, dash.a.mouse_tty = True, True
        screen = d.Screen(Console(file=io.StringIO(), width=160, height=45, force_terminal=True, color_system="truecolor"))
        times = []
        for _ in range(60):
            t = time.perf_counter()
            screen.update(dash.render(160, 45, fresh=False), 160, 45)
            times.append(time.perf_counter() - t)
        self.assertLess(statistics.mean(times), m.FRAME_BUDGET / 2)
        self.assertTrue(find(screen.lines, lambda meta: meta.get("hit", ("",))[0] == "node"))   # tagged

    def test_drawing_a_frame_never_builds_a_hit_map(self):
        dash = grid_dash()
        with unittest.mock.patch.object(d, "hit_at", side_effect=AssertionError("computed per frame")):
            for _ in range(3):
                draw(dash)


class Docs(unittest.TestCase):
    def test_skill_readme_and_help_document_the_mouse(self):
        skill = (HERE.parent / "skills/dashboard/SKILL.md").read_text()
        readme = (HERE.parent / "README.md").read_text()
        for doc in (skill, readme):
            self.assertIn("--no-mouse", doc); self.assertIn("Shift", doc); self.assertIn("✕", doc)
        self.assertIn("## Mouse", skill)
        for icons in d.ICON_SETS:
            dash = grid_dash(icons)
            from test_icons import _render
            text = _render(dash.help_panel(), 160, 240)   # (tall: all of it)
            self.assertIn("Shift+drag", text)
            if icons == "ascii":
                self.assertNotIn("✕", text)
        setting = next(r for r in d.SETTINGS if r[0] == "mouse")
        self.assertIn("Shift+drag", setting[3])


if __name__ == "__main__":
    unittest.main()


class NeedsFocus(unittest.TestCase):
    """Mouse needs focus: the click that focuses the terminal only focuses it; the wheel always
    scrolls, focused or not."""

    def setUp(self):
        self.dash = grid_dash()
        self.dash.a.mouse_focus = True
        self.lines = draw(self.dash)
        self.calls = []
        self.dash.mouse = lambda ev: self.calls.append(ev.kind) or True

    def test_the_focusing_click_is_swallowed_and_the_next_one_acts(self):
        self.dash.key("focus_out")
        self.dash.key("focus_in")
        press(self.dash, self.lines, 10, 8)
        self.assertEqual(self.calls, [])
        self.dash._focus_at -= 1.0                     # later: an ordinary click
        press(self.dash, self.lines, 10, 8)
        self.assertEqual(self.calls, ["press"])

    def test_a_click_while_unfocused_does_nothing(self):
        self.dash.key("focus_out")
        press(self.dash, self.lines, 10, 8)
        self.assertEqual(self.calls, [])

    def test_the_wheel_scrolls_regardless_of_focus(self):
        self.dash.key("focus_out")
        press(self.dash, self.lines, 10, 8, kind="wheel_down")
        self.dash.key("focus_in")
        press(self.dash, self.lines, 10, 8, kind="wheel_up")
        self.assertEqual(self.calls, ["wheel_down", "wheel_up"])

    def test_a_click_just_after_the_wheel_acts_even_when_it_is_the_focusing_click(self):
        self.dash.key("focus_out")
        press(self.dash, self.lines, 10, 8, kind="wheel_down")
        self.dash.key("focus_in")
        press(self.dash, self.lines, 10, 8)
        self.assertEqual(self.calls, ["wheel_down", "press"])
        self.dash._wheel_at -= d.WHEEL_GRANTS_SECONDS            # long after the wheel: the focusing click again
        self.dash.key("focus_out")
        self.dash.key("focus_in")
        press(self.dash, self.lines, 10, 8)
        self.assertEqual(self.calls, ["wheel_down", "press"])

    def test_off_every_click_acts(self):
        self.dash.a.mouse_focus = False
        self.dash.key("focus_out")
        self.dash.key("focus_in")
        press(self.dash, self.lines, 10, 8)
        self.assertEqual(self.calls, ["press"])
