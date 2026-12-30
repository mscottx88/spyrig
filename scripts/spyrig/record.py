"""Record the live screen to an asciicast v2 file (R starts and stops it; --record FILE records the whole run).

The recording is what the terminal received, not pictures of it: the dashboard draws the alternate screen by
difference (dashboard.Screen), and every frame's bytes (the changed cells, with their colors) go into the file as one
line, `[seconds, "o", text]`, at the moment they were written. So it keeps every frame exactly, each character and
its 24-bit color, at the dashboard's own frame rate (Motion full: the Frame rate setting), with nothing resampled.
Pixels are made only on playback: `asciinema play FILE` in a terminal, asciinema-player in a page, or agg (asciinema's
GIF renderer) and ffmpeg for a video. A file named *.gz is written plain beside it (its name without .gz, so a crash
leaves a playable file) and compressed when the recording stops: gunzip it first for those players. A size change is an
`"r"` event, and everything the terminal sent the app an `"i"` event, one per read, as it came: keys, typed and pasted text, and the mouse and focus reports too, so a
recording shows what was pressed and clicked and when, a player captions the keys, and a test can replay it.

Format: https://docs.asciinema.org/manual/asciicast/v2/ (a JSON header line, then one JSON event per line).
"""
from __future__ import annotations

import gzip
import json
import os
import shutil
import time
from pathlib import Path

# the keys the dashboard names (dashboard.KEYS) as a terminal sends them, so an "i" event replays as typed (h j k l,
# n p, G and < arrive named as the arrows, PgDn PgUp, End and Home, and are recorded as those)
KEY_BYTES = {
    "up": "\x1b[A", "down": "\x1b[B", "right": "\x1b[C", "left": "\x1b[D", "home": "\x1b[H", "end": "\x1b[F",
    "pgup": "\x1b[5~", "pgdn": "\x1b[6~", "enter": "\r", "esc": "\x1b", "next": "\t", "prev": "\x1b[Z", "f10": "\x1b[21~",
    "ctrl_up": "\x1b[1;5A", "ctrl_down": "\x1b[1;5B", "ctrl_right": "\x1b[1;5C", "ctrl_left": "\x1b[1;5D",
    "shift_up": "\x1b[1;2A", "shift_down": "\x1b[1;2B", "shift_right": "\x1b[1;2C", "shift_left": "\x1b[1;2D",
}


def keystroke(k) -> str | None:
    """A key as the terminal sends it: a printable key as itself, a named one by KEY_BYTES, typed text (the / prompt)
    as its text; None for what is not a keystroke (a click, the wheel, focus, a resize)."""
    if not isinstance(k, str):
        return None
    if type(k).__name__ == "Pressed":         # a letter that is a move: recorded as the move
        k = str(k)
    if type(k) is not str:                    # str subclasses: dashboard.Typed is typed text, dashboard.Mouse is not
        return str(k) if type(k).__name__ == "Typed" else None
    if k in KEY_BYTES:
        return KEY_BYTES[k]
    if k.startswith("alt_") and len(k) == 5:  # Alt and a letter
        return "\x1b" + k[4]
    return k if len(k) == 1 else None         # a letter, a digit, Space, Backspace (\x7f)...


class Recorder:
    """An open asciicast v2 file. Opening raises OSError (FileExistsError: a recording is never overwritten); a write
    that fails later (a full disk) ends the recording, with the reason in `error`, and never the dashboard."""

    def __init__(self, path: Path, width: int, height: int, title: str = "spyrig", clock=None):
        self.target, self.size, self.error = Path(path), (width, height), None
        self.path = self.target.with_suffix("") if self.target.suffix == ".gz" else self.target
        self.clock = clock or (lambda: time.time())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.target.exists():
            raise FileExistsError(17, "already exists", str(self.target))
        self.f = open(self.path, "x", encoding="utf-8", newline="\n")
        self.t0 = self.clock()
        self.write({"version": 2, "width": width, "height": height, "timestamp": int(self.t0), "title": title,
                    "env": {"TERM": os.environ.get("TERM") or "xterm-256color"}})
        self.output("\x1b[?25l")              # the cursor hidden, as on the live screen

    def elapsed(self) -> float:
        return max(0.0, self.clock() - self.t0)

    def write(self, row) -> None:
        if self.error is None and not self.f.closed:
            try:
                self.f.write(json.dumps(row, ensure_ascii=False) + "\n")
            except OSError as e:
                self.error = e.strerror or str(e)

    def event(self, kind: str, data: str) -> None:
        self.write([round(self.elapsed(), 6), kind, data])

    def output(self, text: str) -> None:
        """What was written to the screen (a frame's changed cells)."""
        if text:
            self.event("o", text)

    def resize(self, width: int, height: int) -> None:
        if (width, height) != self.size:
            self.size = (width, height)
            self.event("r", f"{width}x{height}")

    def key(self, k) -> None:
        """A key, as the terminal sends it (keystroke)."""
        if (data := keystroke(k)) is not None:
            self.event("i", data)

    def input(self, raw: bytes) -> None:
        """One read of what the terminal sent, as it came: keys, text, mouse and focus reports (a character cut between
        two reads is replaced)."""
        if raw:
            self.event("i", raw.decode("utf-8", "replace"))

    def close(self) -> Path:
        """Finish the file, compressed when its name ends in .gz; the path it is at (the plain file when that failed)."""
        if not self.f.closed:
            try:
                self.f.close()
            except OSError as e:
                self.error = self.error or e.strerror or str(e)
            if self.target != self.path and self.error is None:
                try:
                    with open(self.path, "rb") as src, gzip.open(self.target, "xb") as dst:
                        shutil.copyfileobj(src, dst)
                    self.path.unlink()
                    self.path = self.target
                except OSError as e:
                    self.error = e.strerror or str(e)
        return self.path


def default_path(folder: Path, now: float | None = None) -> Path:
    """<folder>/recordings/YYYY-MM-DD-HHMMSS.cast.gz, with -2, -3... when that second already has one."""
    stamp = time.strftime("%Y-%m-%d-%H%M%S", time.localtime(time.time() if now is None else now))
    base, n, name = Path(folder) / "recordings", 2, stamp
    while (base / f"{name}.cast.gz").exists() or (base / f"{name}.cast").exists():
        name, n = f"{stamp}-{n}", n + 1
    return base / f"{name}.cast.gz"
