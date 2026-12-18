"""A recording read back (spyrig.record: asciicast v2, the screen as drawn and, now, every read of the
terminal's input as an "i" event): the screens it shows, and the mouse gestures in it with what each did on screen.

    python3 scripts/tests/cast_tools.py FILE      # each gesture: where it was pressed, on what, and what moved

A press, its drags and its release make a gesture; a press that comes before the last one's release ends that one as
"lost" (the terminal never reported its release)."""
from __future__ import annotations

import gzip, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from spyrig.play import Grid


def load(path) -> tuple[int, int, list[tuple[float, str, str]]]:
    """A recording's size and events, (seconds, kind, data), plain or gzipped."""
    raw = Path(path).read_bytes()
    text = (gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw).decode("utf-8", "replace")
    lines = text.splitlines()
    head = json.loads(lines[0])
    events = []
    for ln in lines[1:]:
        try:
            t, kind, data = json.loads(ln)
        except ValueError:
            continue                                  # a line cut short (a recording still being written)
        events.append((float(t), kind, data))
    return head["width"], head["height"], events


def screens(w: int, h: int, events, times) -> dict[float, list[str]]:
    """The screen's rows as they stood at each of `times` (every "o" and "r" event at or before it applied)."""
    grid, out, i = Grid(w, h), {}, 0
    for t in sorted(set(times)):
        while i < len(events) and events[i][0] <= t:
            grid.apply(events[i][1], events[i][2])
            i += 1
        out[t] = ["".join(c[0] for c in row if c) for row in grid.rows]
    return out


def mouse(events) -> list[tuple[float, d.Mouse]]:
    """The mouse events the input holds, decoded as the app decodes them, each with its time."""
    dec, out = d.KeyDecoder(), []
    for t, kind, data in events:
        if kind == "i":
            out += [(t, k) for k in dec.feed(data.encode("utf-8")) if isinstance(k, d.Mouse)]
    return out


def gestures(events) -> list[dict]:
    """Each left press with its drags and how it ended: "release" (at its place), "lost" (another press came first)
    or "open" (the recording ended)."""
    out, cur = [], None
    for t, m in mouse(events):
        if m.kind == "press" and m.button == 0:
            if cur is not None:
                cur["end"] = "lost"
            cur = {"t": t, "at": (m.x, m.y), "drags": [], "end": "open", "until": t}
            out.append(cur)
        elif cur is not None and m.kind in ("drag", "move"):
            cur["drags"].append((m.x, m.y))
            cur["until"] = t
        elif cur is not None and m.kind == "release":
            cur.update(end="release", up=(m.x, m.y), until=t)
            cur = None
    return out


def snippet(row: str, x: int, half: int = 8) -> str:
    return row[max(0, x - half):x + half]


def find(rows: list[str], text: str):
    """Where `text` is on the screen (x, y), the first place; None when it is nowhere."""
    for y, row in enumerate(rows):
        if text and (x := row.find(text)) >= 0:
            return x, y
    return None


SETTLE = 0.5   # seconds after a gesture's end its result is read from the screen (or just before the next one)


def analyze(path) -> list[dict]:
    """Each gesture with what was under its press (the text around it before) and where that text is after: moved by
    (dx, dy), still where it was, or gone."""
    w, h, events = load(path)
    gs = gestures(events)
    inputs = [t for t, kind, _ in events if kind == "i"]
    for g in gs:                                 # read before the next input (a key, the next press), however soon
        later = [t for t in inputs if t > g["until"]]
        g["read_at"] = min(g["until"] + SETTLE, later[0] - 1e-6) if later else g["until"] + SETTLE
    times = [g["t"] - 1e-6 for g in gs] + [g["read_at"] for g in gs]
    shot = screens(w, h, events, times)
    for g in gs:
        before, after = shot[g["t"] - 1e-6], shot[g["read_at"]]
        x, y = g["at"]
        text = snippet(before[y], x).strip() if y < len(before) else ""
        g["on"] = text
        where = find(after, text) if len(text) >= 4 else None
        was = find(before, text) if len(text) >= 4 else None
        g["moved"] = None if where is None or was is None else (where[0] - was[0], where[1] - was[1])
    return gs


def describe(g: dict) -> str:
    to = g["drags"][-1] if g["drags"] else None
    moved = "gone" if g["moved"] is None else "stayed" if g["moved"] == (0, 0) else f"moved {g['moved']}"
    end = f"released at {g['up']}" if g["end"] == "release" else g["end"]
    return (f"{g['t']:8.3f}s press {g['at']} on {g['on']!r}: {len(g['drags'])} drags"
            f"{f' to {to}' if to else ''}, {end}; {moved}")


if __name__ == "__main__":
    for g in analyze(sys.argv[1]):
        print(describe(g))
