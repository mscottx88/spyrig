"""Play a recording back in the terminal (--play [FILE]; with no FILE, a list of the saved ones to choose from).

Reads the asciicast v2 files spyrig.record writes, plain or gzipped (told apart by their first bytes, not the name).
A frame in one is only the cells that changed, so nothing of the file is ever written to the terminal: each event is
applied to a Grid of cells in memory, and the grid is drawn by dashboard.Screen, as a live frame is. So
  - a skip is exact: the grid is restored from the last keyframe (a copy kept every KEYFRAME seconds played) at or before
    the new position and the events after it are applied; a skip ahead applies the events in between;
  - a file cannot act on the terminal: the grid knows text, colors, the cursor's position and clearing, and everything
    else in the file (titles, the clipboard, links, modes, control characters) is dropped.

A pause between events longer than IDLE seconds is played as IDLE seconds. The file's index (each event's time and
place) is held in memory, its text is not; a gzipped one is unpacked to an unnamed temporary file. A file that is cut
short, or still being recorded, plays up to its last whole event.
"""
from __future__ import annotations

import bisect
import json
import math
import re
import signal
import sys
import tempfile
import time
import zlib
from array import array
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from rich.ansi import AnsiDecoder
from rich.cells import cell_len
from rich.segment import Segment
from rich.style import Style

from spyrig import record as spyrig_record

IDLE, KEYFRAME, SKIP = 2.0, 5.0, 5.0      # seconds: the longest pause played; between keyframes; what ← → skip
SPEEDS = (0.25, 0.5, 1, 2, 4, 8)
CAPTION = 2.0                             # seconds (of playback) a recorded key stays in the caption
MAX_SIZE = (1000, 500)                    # the largest screen a file may ask for
NULL = Style.null()
BLANK = (" ", NULL)
TOKEN = re.compile(r"\x1b\[([0-?]*)([ -/]*)([@-~])"                # a control sequence
                   r"|\x1b[\]PX^_].*?(?:\x07|\x1b\\|\Z)"            # a string one (title, clipboard, link): dropped whole
                   r"|\x1b[ -/]*[0-~]?|[\x00-\x1f\x7f-\x9f]"        # any other escape or control character: dropped
                   r"|[^\x00-\x1f\x7f-\x9f]+", re.S)
EVENT = re.compile(rb'\s*\[\s*([0-9][0-9.eE+-]{0,30})\s*,\s*"([a-z])"\s*,')
SIZE = re.compile(r"(\d{1,4})x(\d{1,4})")


class PlayError(Exception):
    """The file cannot be played; its text is the reason."""


def plain(text: str) -> str:
    """Text safe to show in a row: control characters as ?."""
    return "".join(c if c.isprintable() else "?" for c in text)


def clock_text(seconds: float) -> str:
    s = int(min(max(0.0, seconds), 359999))
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


# ---------- reading ----------
def chunks(f):
    """A file's bytes, unpacked when it is gzipped; ends quietly where a gzipped file is cut short or damaged."""
    data = f.read(1 << 16)
    if data[:2] != b"\x1f\x8b":
        while data:
            yield data
            data = f.read(1 << 16)
        return
    z = zlib.decompressobj(31)
    while data:
        try:
            out = z.decompress(data)
        except zlib.error:
            return
        if out:
            yield out
        if z.eof:                         # the next member, if any
            data, z = z.unused_data or f.read(1 << 16), zlib.decompressobj(31)
        else:
            data = f.read(1 << 16)


def lines(f):
    """The whole lines of a recording, as bytes with no newline (a last line with none is given too)."""
    rest: list[bytes] = []
    for data in chunks(f):
        first, *more = data.split(b"\n")
        rest.append(first)
        for part in more:
            yield b"".join(rest)
            rest = [part]
    if any(rest):
        yield b"".join(rest)


def header(line: bytes) -> tuple[int, int]:
    """(width, height) from a recording's first line; PlayError when it is not an asciicast v2 header."""
    try:
        head = json.loads(line[:1 << 20])
        ok = isinstance(head, dict) and head.get("version") == 2
        w, h = (int(head[k]) if type(head.get(k)) is int else 0 for k in ("width", "height")) if ok else (0, 0)
    except (ValueError, RecursionError):
        ok, w, h = False, 0, 0
    if not ok:
        raise PlayError("not an asciicast v2 recording")
    if not (0 < w <= MAX_SIZE[0] and 0 < h <= MAX_SIZE[1]):
        raise PlayError("its screen size is missing or too large")
    return w, h


def event_at(line: bytes) -> tuple[float, str] | None:
    """(time, kind) of an event's line, without reading its text; None for a line that is not a whole event."""
    m = EVENT.match(line)
    if m is None or not line.rstrip().endswith(b"]"):
        return None
    try:
        t = float(m[1])
    except ValueError:
        return None
    return (t, m[2].decode()) if math.isfinite(t) else None


def open_file(path: Path):
    if path.exists() and not path.is_file():
        raise PlayError("not a file")
    try:
        return open(path, "rb")
    except OSError as e:
        raise PlayError(e.strerror or str(e)) from None


def probe(path: Path) -> tuple[float, int, int]:
    """(recorded seconds, width, height) for the list; PlayError when it cannot be played."""
    with open_file(path) as f:
        rows, last = lines(f), 0.0
        w, h = header(next(rows, b""))
        for line in rows:
            if (e := event_at(line)) is not None:
                last = max(last, e[0])
        return last, w, h


class Recording:
    """A recording's index: every event's time on the shortened clock, and where its text is."""

    def __init__(self, path: Path):
        src = open_file(path)
        self.text = src                   # where the events are read from: the file, or its unpacked copy
        if src.read(2) == b"\x1f\x8b":
            self.text = tempfile.TemporaryFile()
        src.seek(0)
        try:
            self.times, self.offsets, self.keys = array("d"), array("Q"), []   # keys: (time, label), the "i" events
            rows, at, clock, last = lines(src), 0, 0.0, 0.0
            for n, line in enumerate(rows):
                if self.text is not src:
                    self.text.write(line + b"\n")
                if n == 0:
                    self.width, self.height = header(line)
                elif (e := event_at(line)) is not None:
                    t = max(e[0], last)
                    clock, last = clock + min(t - last, IDLE), t
                    if e[1] == "i":
                        self.keys.extend((clock, label) for label in key_labels(self.parse(line)[1]))
                    elif e[1] in "or":
                        self.times.append(clock)
                        self.offsets.append(at)
                at += len(line) + 1
            if not at:
                raise PlayError("not an asciicast v2 recording")
            if not self.times:
                raise PlayError("no frames in it")
        except BaseException:
            self.close()
            raise
        finally:
            if self.text is not src:
                src.close()
        self.key_times = [t for t, _ in self.keys]
        self.duration, self.recorded = clock, last

    @staticmethod
    def parse(line: bytes) -> tuple[str, str]:
        try:
            e = json.loads(line)
        except (ValueError, RecursionError):
            return "", ""
        ok = isinstance(e, list) and len(e) > 2 and isinstance(e[1], str) and isinstance(e[2], str)
        return (e[1], e[2]) if ok else ("", "")

    def event(self, n: int) -> tuple[str, str]:
        """(kind, text) of the n-th "o" or "r" event; ("", "") for one that cannot be read."""
        self.text.seek(self.offsets[n])
        return self.parse(self.text.readline())

    def caption(self, pos: float) -> str:
        """The keys pressed in the CAPTION seconds up to pos."""
        lo, hi = bisect.bisect_right(self.key_times, pos - CAPTION), bisect.bisect_right(self.key_times, pos)
        return " ".join(label for _, label in self.keys[lo:hi][-8:])

    def close(self) -> None:
        self.text.close()


KEY_LABELS = {data: {"next": "tab", "prev": "shift+tab"}.get(name, name.replace("_", "+"))
              for name, data in spyrig_record.KEY_BYTES.items()} | {" ": "space", "\x7f": "backspace", "\b": "backspace"}


def key_label(data: str) -> str:
    """A recorded key as the caption names it; typed text as itself."""
    if data in KEY_LABELS:
        return KEY_LABELS[data]
    return plain(data)[:40] if data and "\x1b" not in data else ""


# one read of the terminal's input (spyrig_record.Recorder.input) split into what it holds: a bracketed paste, a mouse
# report, an OSC string, an escape sequence, Alt and a key, or one character
INPUT_PART = re.compile(r"\x1b\[200~(.*?)\x1b\[201~|\x1b\[<[\d;]*[Mm]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?"
                        r"|\x1b\[[\d;?]*[A-Za-z~]|\x1bO.|\x1b.?|.", re.S)


def key_labels(data: str) -> list[str]:
    """The captions one recorded input event makes: its keys, typed or pasted text as itself; the mouse and focus
    reports make none (what they did is on the screen)."""
    if data in KEY_LABELS or "\x1b" not in data:
        return [label] if (label := key_label(data)) else []
    out = []
    for m in INPUT_PART.finditer(data):
        part = m.group(0)
        label = plain(m.group(1))[:40] if m.group(1) is not None else "" if part.startswith(("\x1b[<", "\x1b]")) \
            or (len(part) == 1 and part < " " and part not in KEY_LABELS) else key_label(part)
        if label:
            out.append(label)
    return out


# ---------- the screen the events make ----------
@lru_cache(maxsize=1 << 16)
def styled(style: Style, params: str) -> Style:
    """The style after `ESC [ params m`."""
    dec = AnsiDecoder()
    dec.style = style
    dec.decode_line(f"\x1b[{params}m")
    return dec.style


class Grid:
    """The cells a recording's events leave on screen: (text, style), None for the second half of a wide character."""

    def __init__(self, width: int, height: int):
        self.width, self.height = width, height
        self.x = self.y = 0
        self.style = NULL
        self.clear()

    def clear(self) -> None:
        self.rows = [[BLANK] * self.width for _ in range(self.height)]
        self.drawn: dict[int, list] = {}  # row -> its segments, until it changes

    def resize(self, width: int, height: int) -> None:
        rows = [(r + [BLANK] * width)[:width] for r in self.rows[:height]]
        self.width, self.height = width, height
        self.clear()
        self.rows[:len(rows)] = rows
        self.x, self.y = min(self.x, width - 1), min(self.y, height - 1)

    def save(self) -> tuple:
        return self.width, self.height, self.x, self.y, self.style, [r[:] for r in self.rows]

    def restore(self, saved: tuple) -> None:
        self.width, self.height, self.x, self.y, self.style, rows = saved
        self.rows, self.drawn = [r[:] for r in rows], {}

    def apply(self, kind: str, data: str) -> None:
        if kind == "r":
            if m := SIZE.fullmatch(data):
                w, h = int(m[1]), int(m[2])
                if 0 < w <= MAX_SIZE[0] and 0 < h <= MAX_SIZE[1]:
                    self.resize(w, h)
            return
        if kind != "o":
            return
        for m in TOKEN.finditer(data):
            tok = m[0]
            if tok[0] >= " " and not "\x7f" <= tok[0] <= "\x9f":
                self.put(tok)
            elif m[3] and not m[2] and len(m[1]) <= 200:
                self.control(m[1], m[3])

    def control(self, params: str, final: str) -> None:
        if final == "m" and not params.strip("0123456789;"):
            if all(len(p) <= 4 for p in params.split(";")):
                self.style = styled(self.style, params) if params.strip("0;") else NULL
        elif final == "H" and not params.strip("0123456789;"):
            at = [int(p[:6]) if p else 1 for p in params.split(";")] + [1]
            self.y = min(max(at[0], 1), self.height) - 1
            self.x = min(max(at[1], 1), self.width) - 1
        elif final == "J" and params in ("2", "3"):
            self.clear()

    def put(self, text: str) -> None:
        """Text at the cursor; what does not fit on the row is cut (a frame's rows never wrap)."""
        row, w, st, x = self.rows[self.y], self.width, self.style, self.x
        self.drawn.pop(self.y, None)
        for ch in text:
            n = 1 if ch < "̀" else cell_len(ch)
            if n == 0:                    # a combining mark joins the character before it
                back = x - 1 if x and row[x - 1] is not None else x - 2
                if back >= 0 and row[back] is not None and len(row[back][0]) < 16:
                    row[back] = (row[back][0] + ch, row[back][1])
                continue
            if x + n > w:
                x = w
                break
            if row[x] is None:            # the second half of a wide one: its first half goes
                row[x - 1] = BLANK
            row[x] = (ch, st)
            if n == 2:
                if x + 2 < w and row[x + 2] is None:
                    row[x + 2] = BLANK
                row[x + 1] = None
            elif x + 1 < w and row[x + 1] is None:
                row[x + 1] = BLANK
            x += n
        self.x = min(x, w - 1)

    def segments(self, y: int, width: int) -> list[Segment]:
        """Row y as segments, cut to `width` cells."""
        if width < self.width:
            return self.runs(self.rows[y][:width], self.rows[y][width] is None)
        if y not in self.drawn:
            self.drawn[y] = self.runs(self.rows[y], False)
        return self.drawn[y]

    @staticmethod
    def runs(cells: list, cut: bool) -> list[Segment]:
        if cut:                           # a wide character across the edge
            cells = cells[:-1] + [BLANK]
        out, buf, cur = [], [], None
        for c in cells:
            if c is None:
                continue
            if c[1] is not cur and c[1] != cur:
                if buf:
                    out.append(Segment("".join(buf), cur))
                buf, cur = [], c[1]
            buf.append(c[0])
        if buf:
            out.append(Segment("".join(buf), cur))
        return out


# ---------- playing ----------
class Player:
    """A recording, its grid and its position. The clock is given, so tests drive it."""

    def __init__(self, rec: Recording, icons: str = "symbols", clock=time.monotonic, name: str = ""):
        self.rec, self.icons, self.clock, self.name = rec, icons, clock, name
        self.grid = Grid(rec.width, rec.height)
        self.next = 0                     # the next event to apply
        self.frames: list[tuple[int, float, tuple]] = [(0, 0.0, self.grid.save())]   # keyframes: (next event, time, grid)
        self.speed, self.paused = 1, False
        self.base, self.since = 0.0, clock()   # the position at `since`, and that moment
        self.advance()

    def pos(self) -> float:
        run = 0.0 if self.paused else (self.clock() - self.since) * self.speed
        return min(self.base + max(0.0, run), self.rec.duration)

    def ended(self) -> bool:
        return self.pos() >= self.rec.duration

    def move(self, pos: float) -> None:
        self.base, self.since = min(max(0.0, pos), self.rec.duration), self.clock()

    def advance(self) -> None:
        """Make the grid the screen at the current position."""
        rec, pos = self.rec, self.pos()
        target = bisect.bisect_right(rec.times, pos)
        at = bisect.bisect_right([f[0] for f in self.frames], target) - 1
        start, _, saved = self.frames[at]
        if target < self.next or start > self.next:   # back, or ahead past a keyframe
            self.grid.restore(saved)
            self.next = start
        while self.next < target:
            t = rec.times[self.next]
            if t >= self.frames[-1][1] + KEYFRAME and self.next > self.frames[-1][0]:
                self.frames.append((self.next, t, self.grid.save()))
            self.grid.apply(*rec.event(self.next))
            self.next += 1

    def wait(self) -> float:
        """Seconds until something changes: the next event, or the clock in the row."""
        if self.paused or self.ended():
            return 3600.0
        gap = (self.rec.times[self.next] - self.pos()) / self.speed if self.next < len(self.rec.times) else 0.25
        return min(max(gap, 1 / 60), 0.25)

    def key(self, k) -> str | None:
        """Act on a key; "quit" or "back" to leave."""
        if k == "q":
            return "quit"
        if k == "esc":
            return "back"
        if k == " ":
            if self.ended():              # from the end, play again
                self.move(0.0)
                self.paused = False
            else:
                self.move(self.pos())
                self.paused = not self.paused
        elif k in ("left", "right"):
            self.move(self.pos() + (SKIP if k == "right" else -SKIP))
        elif k in ("+", "=", "-"):
            n = SPEEDS.index(self.speed) + (-1 if k == "-" else 1)
            self.move(self.pos())
            self.speed = SPEEDS[min(max(0, n), len(SPEEDS) - 1)]
        return None

    def row(self, width: int, height: int) -> str:
        """The status row (bottom of the terminal): the state in words, so it reads without color."""
        dot, arrows = (" | ", "left/right") if self.icons == "ascii" else (" · ", "←→")
        rec, g = self.rec, self.grid
        state = "paused" if self.paused else "ended" if self.ended() else "playing"
        parts = [f"{state} {clock_text(self.pos())} / {clock_text(rec.duration)}{dot}{self.speed:g}x"]
        if g.width > width or g.height > height - 1:
            parts.append(f"needs {g.width}x{g.height + 1}")
        if keys := rec.caption(self.pos()):
            parts.append(f"keys: {keys}")
        if rec.recorded - rec.duration >= 1:
            parts.append(f"{clock_text(rec.recorded)} recorded, pauses shortened")
        parts.append(f"space {'play' if self.paused or state == 'ended' else 'pause'}{dot}{arrows} 5 s{dot}+/- speed{dot}q quit")
        while len(parts) > 1 and cell_len(dot.join(parts)) > width - 2:
            parts.pop()
        return bar(dot.join(parts), width)

    def __rich_console__(self, console, options):
        width, height = options.max_width, options.height or console.height
        for y in range(height - 1):
            if y < self.grid.height:
                yield from self.grid.segments(y, width)
            yield Segment.line()
        yield Segment(self.row(width, height), Style(reverse=True))


def bar(text: str, width: int) -> str:
    """A row's text, one cell in, cut and padded to the width."""
    out, used = "", 0
    for ch in f" {text}":
        if (used := used + cell_len(ch)) > width:
            used -= cell_len(ch)
            break
        out += ch
    return out + " " * max(0, width - used)


def play(player: Player, screen, read) -> str:
    """Play until q ("quit") or Esc ("back")."""
    while True:
        player.advance()
        screen.update(player)
        k = read(player.wait())
        while k is not None:              # drain bursts, so a held key does not lag
            if (out := player.key(k)) is not None:
                return out
            if k in ("resize", "focus_in"):
                screen.invalidate()
            k = read(0)


# ---------- the list ----------
class Listing:
    """The saved recordings, newest first; lengths are read one at a time while the list is open."""

    def __init__(self, paths: list[Path], icons: str = "symbols"):
        self.rows = []
        for p in paths:
            try:
                st = p.stat()
                self.rows.append({"path": p, "at": st.st_mtime, "size": st.st_size, "info": None})
            except OSError:
                pass
        self.rows.sort(key=lambda r: (r["at"], r["path"].name), reverse=True)
        self.icons, self.sel, self.top, self.page, self.note = icons, 0, 0, 10, ""

    def read_one(self) -> bool:
        """Read the next visible row's length; False when none is left to read."""
        for r in self.rows[self.top:self.top + self.page]:
            if r["info"] is None:
                try:
                    secs, w, h = probe(r["path"])
                    r["info"] = f"{clock_text(secs):>8}  {w}x{h}"
                except PlayError as e:
                    r["info"] = f"{'':>8}  {e}"
                return True
        return False

    def key(self, k) -> str | Path | None:
        last = len(self.rows) - 1
        self.note = "" if k in ("up", "down", "pgup", "pgdn", "home", "end") else self.note
        if k in ("q", "esc"):
            return "quit"
        if k == "enter":
            return self.rows[self.sel]["path"]
        to = {"up": self.sel - 1, "down": self.sel + 1, "pgup": self.sel - self.page, "pgdn": self.sel + self.page,
              "home": 0, "end": last}.get(k, self.sel)
        self.sel = min(max(0, to), last)
        return None

    def __rich_console__(self, console, options):
        width, height = options.max_width, options.height or console.height
        self.page = max(1, height - 3)
        self.top = min(max(self.top, self.sel - self.page + 1), self.sel)
        yield Segment(bar("spyrig recordings", width), Style(bold=True))
        yield Segment.line()
        yield Segment.line()
        for n in range(self.top, self.top + self.page):
            if n < len(self.rows):
                r = self.rows[n]
                when = datetime.fromtimestamp(r["at"]).strftime("%Y-%m-%d %H:%M")
                text = (f"{'>' if n == self.sel else ' '} {when}  {size_text(r['size']):>7}  {r['info'] or '':<18}  "
                        f"{plain(r['path'].name)}")
                yield Segment(bar(text, width), Style(reverse=n == self.sel))
            yield Segment.line()
        hint = "up/down choose | enter play | q quit" if self.icons == "ascii" else "↑↓ choose · ⏎ play · q quit"
        yield Segment(bar(self.note or hint, width), Style(reverse=True))


def size_text(n: int) -> str:
    return f"{n / 2 ** 30:.1f} GB" if n >= 2 ** 30 else f"{n / 2 ** 20:.1f} MB" if n >= 2 ** 20 else f"{max(1, n // 1024)} KB"


def choose(listing: Listing, screen, read) -> str | Path:
    while True:
        screen.update(listing)
        k = read(0 if listing.read_one() else 3600)
        while k is not None:
            if (out := listing.key(k)) is not None:
                return out
            if k in ("resize", "focus_in"):
                screen.invalidate()
            k = read(0)


def recordings(folder: Path) -> list[Path]:
    return [p for p in sorted(Path(folder).glob("*.cast*")) if p.name.endswith((".cast", ".cast.gz")) and p.is_file()]


def main(file: str, folder: Path, console, screen_of, keys, icons: str = "symbols") -> None:
    """--play: `file`, or ("") the list of `folder`. screen_of and keys are dashboard.Screen and dashboard.keys (the app
    runs as __main__, so it is not imported again here)."""
    rec = listing = None
    if file:
        try:
            rec = Recording(Path(file).expanduser())
        except PlayError as e:
            sys.exit(f"spyrig: cannot play {plain(file)}: {e}")
    else:
        listing = Listing(recordings(folder), icons)
        if not listing.rows:
            sys.exit("spyrig: no recordings yet (R on the dashboard records one)")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))   # a kill: unwind, so the screen restores the terminal
    try:
        with screen_of(console) as screen, keys(screen) as read:
            while True:
                if rec is None:
                    pick = choose(listing, screen, read)
                    if not isinstance(pick, Path):
                        return
                    try:
                        rec = Recording(pick)
                    except PlayError as e:
                        listing.note = f"cannot play {plain(pick.name)}: {e}"
                        continue
                if play(Player(rec, icons), screen, read) == "quit" or listing is None:
                    return
                rec.close()
                rec = None
    except KeyboardInterrupt:
        pass
    finally:
        if rec is not None:
            rec.close()
