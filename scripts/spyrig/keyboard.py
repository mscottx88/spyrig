"""The terminal input: KEYS, KeyDecoder, Mouse, Typed and TEXT_ENTRY, the key reader keys(), suspender and next_wait."""
from __future__ import annotations

import contextlib, os, re, sys, threading, time
from spyrig.common import BLINK, TERMINAL


KEYS = {b"\x1b[A": "up", b"\x1b[B": "down", b"\x1b[C": "right", b"\x1b[D": "left", b"\x1b[5~": "pgup",
        b"\x1b[6~": "pgdn", b"\t": "next", b"\x1b[Z": "prev", b"\x1b[H": "home", b"\x1b[F": "end", b"\r": "enter", b"\n": "enter", b"\x1b": "esc",
        b"k": "up", b"j": "down", b"h": "left", b"l": "right", b"n": "pgdn", b"p": "pgup", b"G": "end"}
# < jumps to the first item (g stays the gauge key); Home/End and arrows as other modes and terminals send them
KEYS.update({b"\x1b[I": "focus_in", b"\x1b[O": "focus_out"})   # xterm focus reporting (CSI ?1004h): the animation pauses
KEYS.update({b"<": "home", b"\x1bOA": "up", b"\x1bOB": "down", b"\x1bOC": "right", b"\x1bOD": "left",
             b"\x1bOH": "home", b"\x1bOF": "end", b"\x1b[1~": "home", b"\x1b[7~": "home", b"\x1b[4~": "end", b"\x1b[8~": "end"})
KEYS[b"\x1b[21~"] = "f10"   # the menu bar, as Alt+letter (KeyDecoder)
KEYS.update({f"\x1b[1;{n}{c}".encode(): f"{mod}_{way}" for n, mod in ((5, "ctrl"), (2, "shift"))
             for c, way in (("A", "up"), ("B", "down"), ("C", "right"), ("D", "left"))})
MOD_ARROWS = frozenset(f"{mod}_{way}" for mod in ("ctrl", "shift") for way in ("up", "down", "left", "right"))
WHEELS = ("wheel_up", "wheel_down", "wheel_left", "wheel_right")
ESC_WAIT = 0.05   # how long the key reader waits for the rest of an escape sequence before calling a lone ESC Esc


class Pressed(str):
    """A letter that is a move in Default (k is "up"): equal to the move's name, with the letter itself in `raw`, which a
    keyset may give another command (spyrig.keyset.command)."""

    def __new__(cls, move: str, raw: str):
        p = super().__new__(cls, move)
        p.raw = raw
        return p


class Mouse(str):
    """A mouse event from xterm SGR reporting (CSI < b ; x ; y M press, m release), read like a key: its text is
    "mouse_<kind>" (press, release, drag: moved with the left button held, move: moved with none, reported only while
    the terminal has lost a release, wheel_up, wheel_down, wheel_left, wheel_right), with the button
    (0 left, 1 middle, 2 right), the 0-based cell (x, y), the modifiers (4 Shift, 8 Alt, 16 Ctrl) and `hit`, the meta of the cell clicked in the last frame
    drawn (main() sets it from Screen.lines before the dashboard sees the event; see hit_at)."""

    def __new__(cls, kind: str, x: int, y: int, button: int = 0, mods: int = 0):
        m = super().__new__(cls, "mouse_" + kind)
        m.kind, m.x, m.y, m.button, m.mods, m.hit = kind, x, y, button, mods, None
        return m

    def __repr__(self) -> str:
        return f"Mouse({self.kind!r}, {self.x}, {self.y}, button={self.button}, mods={self.mods})"


def sgr_mouse(params: bytes, final: int) -> Mouse | None:
    """The event an SGR mouse report's parameters ("b;x;y", final M or m) name: a move for motion with no button (asked
    for only while the terminal has lost a release: Screen.set_any_motion), None for motion with another button or a
    garbled report (those are dropped). A drag or a release past
    the screen's top or left edge (a cell of 0 or less: the button let go outside the terminal) counts as on that
    edge: dropping it would lose the release, and a drag never let go keeps its preview and swallows the clicks after
    it (a bug the owner reported: a window dragged to the edge and let go off the screen). A press or the
    wheel there is garbled (the pointer cannot be outside to press): dropped. Past the right or bottom edge the cell
    is kept as reported; what reads it clamps it to what it acts on."""
    try:
        b, x, y = (int(v) for v in params.split(b";"))
    except ValueError:
        return None
    mods, x, y = b & 28, x - 1, y - 1
    if final != 0x4d or b & 32:            # a release or a motion
        x, y = max(0, x), max(0, y)
    if x < 0 or y < 0:
        return None
    if b & 32:                             # motion: a drag with the left button, else ignored; a release reported
        if final != 0x4d:                  # with the motion bit (some terminals, let go mid-move) is still a release
            return Mouse("release", x, y, b & 3, mods) if not b & 192 else None
        if b & ~28 == 35:                  # no button held: only reported under ?1003h (Screen.set_any_motion)
            return Mouse("move", x, y, 0, mods)
        return Mouse("drag", x, y, 0, mods) if not b & ~60 else None
    if b & 64:                             # the wheel: 64 up, 65 down, 66 / 67 sideways (left, right); never released
        kind = ("wheel_up", "wheel_down", "wheel_left", "wheel_right")[b & 3]
        return Mouse(kind, x, y, 0, mods) if final == 0x4d else None
    if b & 128:                            # buttons 8-11 (back / forward): ignored
        return None
    return Mouse("press" if final == 0x4d else "release", x, y, b & 3, mods)


def collapse_drags(events: list) -> list:
    """The events with each run of drags (or of moves) cut to its newest: only where the pointer is now matters."""
    out: list = []
    for e in events:
        if out and e in ("mouse_drag", "mouse_move") and out[-1] == e:
            out[-1] = e
        else:
            out.append(e)
    return out


PASTE_START, PASTE_END = b"\x1b[200~", b"\x1b[201~"   # bracketed paste (CSI ?2004h): the terminal marks pasted text
PASTE_MAX = 4096           # characters of a paste kept for the / prompt; the rest is dropped
PASTE_STALE = 1.0          # seconds a paste may go without its end marker before the keys are keys again


class KeyDecoder:
    """Raw terminal bytes -> key names (and Mouse events), in order. Several keys in one read (a held arrow, fast typing)
    each count, and an escape sequence or UTF-8 character cut between two reads is held until the rest arrives; flush()
    ends the wait (a lone ESC is the Esc key). Unknown escape sequences are dropped, as before.
    Pasted text is never keys (a right-click in VS Code's terminal pastes, and a "/" in the clipboard
    opened search): with bracketed paste on (Screen), everything between the terminal's start and end markers is one
    paste, however many reads it takes. While the / prompt is open it is typed into it (Typed, one line); otherwise it
    is dropped."""

    def __init__(self) -> None:
        self.buf = b""
        self.paste: bytearray | None = None    # inside a bracketed paste: what came so far
        self.paste_at = 0.0                    # when the paste last received bytes

    @property
    def pending(self) -> bool:
        return bool(self.buf)

    def feed(self, data: bytes, typing: bool = False) -> list[str]:
        """typing: a / prompt is open, so printable characters are typed text (Typed), whatever else came in the read,
        and a paste is typed too."""
        if self.paste is not None and time.monotonic() - self.paste_at > PASTE_STALE and PASTE_END not in data:
            self.paste, self.buf = None, b""   # its end never came: what it held back goes with it; these are keys
        self.buf += data
        out = []
        while self.buf:
            if self.paste is not None:         # inside a paste: up to its end marker, which a read may cut in two
                end = self.buf.find(PASTE_END)
                take = end if end >= 0 else max(0, len(self.buf) - len(PASTE_END) + 1)
                if len(self.paste) < PASTE_MAX * 4:
                    self.paste += self.buf[:take]
                self.buf, self.paste_at = self.buf[take:], time.monotonic()
                if end < 0:
                    break
                self.buf = self.buf[len(PASTE_END):]
                text = self.paste.decode("utf-8", "replace")
                self.paste = None
                text = " ".join(text.split())[:PASTE_MAX]   # one line: a search is one line; control characters go
                text = "".join(c for c in text if c.isprintable())
                if typing and text:
                    out.append(Typed(text))
                continue
            if self.buf.startswith(PASTE_START):
                self.buf, self.paste, self.paste_at = self.buf[len(PASTE_START):], bytearray(), time.monotonic()
                continue
            run = re.match(rb"[ -~]+", self.buf) if typing else None
            n, name = (run.end(), Typed(run.group().decode())) if run else self._next(self.buf)
            if n == 0:          # unfinished: wait for more bytes
                break
            self.buf = self.buf[n:]
            if name:
                out.append(name)
        return out

    def flush(self) -> list[str]:
        """Nothing more came: a lone ESC was the Esc key; the rest of an unfinished sequence is dropped. A paste is not
        ended by a pause (a long one arrives in several reads); feed() gives up on one whose end never comes."""
        if self.paste is not None:
            return []
        buf, self.buf = self.buf, b""
        return ["esc"] if buf == b"\x1b" else []

    @staticmethod
    def _next(buf: bytes) -> tuple[int, str | None]:
        """(bytes the first key takes, its name or None to drop it); (0, None) while it is unfinished."""
        b0 = buf[0]
        if b0 == 0x1b:
            if len(buf) == 1:
                return 0, None
            b1 = buf[1]
            if b1 == 0x5b:                       # CSI: ESC [ parameters... final byte
                for j in range(2, len(buf)):
                    c = buf[j]
                    if 0x40 <= c <= 0x7e:
                        if j == 2 and c == 0x4d:     # ESC [ M b x y: a legacy (X10) mouse report: drop it whole
                            return (6, None) if len(buf) >= 6 else (0, None)
                        if buf[2:3] == b"<" and c in (0x4d, 0x6d):   # ESC [ < b ; x ; y M/m: an SGR mouse report
                            return j + 1, sgr_mouse(buf[3:j], c)
                        return j + 1, KEYS.get(buf[:j + 1])
                    if not 0x20 <= c <= 0x3f:
                        return 2, "esc"          # not a sequence after all: an Esc (its [ dropped), then what follows
                return 0, None
            if b1 == 0x4f:                       # SS3: ESC O x (application-mode arrows, Home, End)
                return (3, KEYS.get(buf[:3])) if len(buf) >= 3 else (0, None)
            if 0x61 <= b1 | 0x20 <= 0x7a:        # ESC and a letter in one read: Alt+letter
                return 2, "alt_" + chr(b1).lower()
            return 1, "esc"                      # ESC then another key (Esc pressed, or Alt+key)
        if b0 < 0x80:
            one = bytes([b0])
            name, raw = KEYS.get(one), one.decode()
            return 1, raw if name is None else Pressed(name, raw) if raw.isprintable() else name
        n = 2 if 0xc0 <= b0 < 0xe0 else 3 if 0xe0 <= b0 < 0xf0 else 4 if 0xf0 <= b0 < 0xf8 else 1
        if n == 1 or any(not 0x80 <= c < 0xc0 for c in buf[1:n]):
            return 1, None                       # a stray or broken UTF-8 byte
        if len(buf) < n:
            return 0, None
        return n, buf[:n].decode("utf-8", "ignore") or None


class Typed(str):
    """Text typed into the / filter prompt (letters stay letters there, not hjkl moves)."""


def is_digit_key(k) -> bool:
    """A digit key, 0-9: ASCII only. "²" or "٣" pass str.isdigit, and int("²") raises."""
    return isinstance(k, str) and len(k) == 1 and "0" <= k <= "9"


TEXT_ENTRY = threading.Event()   # set while the / filter prompt is open: keys() passes printable keys through as typed

FLASH_SECS = 3.0   # how long an e / y note shows ahead of the key hints
DOUBLE_CLICK = 0.4   # seconds: a second press on the same target within this is a double-click (Enter)
WHEEL_LINES = 3      # lines a wheel notch scrolls text (zoom, info, history, help); a selection moves one row


def suspender(screen, restore, reenter, wake, kill=None):
    """A SIGTSTP (Ctrl+Z) handler: give the terminal back first (screen.pause(): mouse and focus reporting off, the main
    screen; restore(): the tty modes), stop for real, and on `fg` take it again (reenter(), screen.resume()) and wake
    the loop to repaint. Without it a suspended dashboard would leave the shell in mouse mode. One that comes while the
    terminal is being written to waits for the end of that write (TERMINAL)."""
    import signal
    kill = kill or os.kill

    def handler(*_):
        if TERMINAL.later(handler):
            return
        signal.signal(signal.SIGTSTP, signal.SIG_IGN)   # (a second one while it hands the terminal back)
        if screen is not None:
            screen.pause()
        restore()
        signal.signal(signal.SIGTSTP, signal.SIG_DFL)
        try:
            kill(os.getpid(), signal.SIGTSTP)   # stops here until SIGCONT
        finally:
            signal.signal(signal.SIGTSTP, handler)
            reenter()
            if screen is not None:
                screen.resume()
            wake()
    return handler


@contextlib.contextmanager
def keys(screen=None):
    """Yield read(timeout) -> a key name (or a Mouse event) or None, with the terminal in cbreak mode. With `screen`,
    Ctrl+Z suspends cleanly (suspender)."""
    if not sys.stdin.isatty():
        yield lambda t: (time.sleep(t), None)[1]
        return
    import termios, tty, select, signal
    fd, old = sys.stdin.fileno(), termios.tcgetattr(sys.stdin.fileno())
    tty.setcbreak(fd)
    # A terminal resize (SIGWINCH) wakes the wait through a self-pipe, so the
    # frame is redrawn at the new size at once instead of on the next tick.
    wake_r, wake_w = os.pipe()
    os.set_blocking(wake_w, False)

    def _winch(*_):
        try:
            os.write(wake_w, b"r")
        except BlockingIOError:      # pipe full: a redraw is already pending
            pass
    old_winch = signal.signal(signal.SIGWINCH, _winch)
    old_tstp = signal.signal(signal.SIGTSTP, suspender(screen, lambda: termios.tcsetattr(fd, termios.TCSADRAIN, old),
                                                       lambda: tty.setcbreak(fd), _winch))

    decoder, queue = KeyDecoder(), []

    def take(raw: bytes) -> bytes:
        """A read, copied as it came to the recording if one is open (R, --record: spyrig_record.Recorder.input)."""
        if screen is not None and (rec := screen.recorder) is not None:
            rec.input(raw)
        return raw

    def read(t: float):
        if queue:                     # keys left from an earlier read come first, in order
            return queue.pop(0)
        ready = select.select([fd, wake_r], [], [], t)[0]
        if not ready:
            return None
        if wake_r in ready:
            os.read(wake_r, 64)       # drain: a drag sends a burst of resizes
            return "resize"
        raw = take(os.read(fd, 1024))
        queue.extend(decoder.feed(raw, TEXT_ENTRY.is_set()))
        while decoder.pending:        # an escape sequence cut between reads: wait briefly for its end
            if not select.select([fd], [], [], ESC_WAIT)[0]:
                queue.extend(decoder.flush())
                break
            queue.extend(decoder.feed(take(os.read(fd, 1024)), TEXT_ENTRY.is_set()))
        queue[:] = collapse_drags(queue)
        return queue.pop(0) if queue else None
    try:
        yield read
    finally:
        signal.signal(signal.SIGWINCH, old_winch)
        signal.signal(signal.SIGTSTP, old_tstp)
        os.close(wake_r); os.close(wake_w)
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def next_wait(d: "Dashboard", last: float, now: float) -> float:
    """How long the loop sleeps before its next frame: the next data refresh, a blink, an e / y note going, or the next
    animation frame (Dashboard.frame_tick: None unless something animated is on screen, Motion is full and the
    terminal has focus). With Motion off this is exactly the cadence from before the animation existed."""
    wait = max(0.05, d.interval - (now - last)) if not d.paused else 3600
    if d.blinking():
        wait = min(wait, BLINK)   # redraw (without re-reading) so a question or permission blinks
    if (gone := d.flash_left()) is not None:
        wait = min(wait, gone)    # redraw when an e / y note goes
    if (due := d.message_due()) is not None:
        wait = min(wait, due)     # a message that stood still starts to rise or fade (Messages)
    if (due := d.title_due()) is not None:
        wait = min(wait, due)     # the hidden title name is due to appear (Title name)
    if (tick := d.frame_tick()) is not None:
        wait = min(wait, tick)    # the animation tick
    if d.rec_text() is not None:
        wait = min(wait, 1.01 - d.recorder.elapsed() % 1.0)   # the REC mark's next second
    return wait
