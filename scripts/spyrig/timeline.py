"""The history overlay (H): a session's notable events in time order, newest first.

Standard library only; the dashboard gathers the events from what it already reads (transcripts and their token
meters, the hook events file, background tasks) and draws the lines. This module holds the event record, the kinds,
the two small readers the dashboard has no incremental copy of (the questions asked in a transcript, and the
whole hook events file), and the sort."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from spyrig.codes import json_line

ASK_TOOL = "AskUserQuestion"
LIMIT = 500          # events kept in the overlay
TAIL = 8 * 1024 * 1024   # bytes of a transcript read for its questions (the tail; then only what is appended)

# kind -> (ICONS meaning, theme role, label)
KINDS = {
    "agent_start":  ("running", "agent", "agent started"),
    "agent_done":   ("reported", "done", "agent finished"),
    "agent_failed": ("failed", "fail", "agent failed"),
    "cmd_start":    ("cmd_running", "cmd", "command started"),
    "cmd_done":     ("done", "done", "command done"),
    "cmd_failed":   ("failed", "fail", "command failed"),
    "cmd_dead":     ("dead", "fail", "command gone"),
    "mon_start":    ("monitor", "cmd", "monitor started"),
    "mon_done":     ("done", "done", "monitor ended"),
    "wf_start":     ("running", "agent", "workflow started"),
    "wf_done":      ("done", "done", "workflow done"),
    "wf_failed":    ("failed", "fail", "workflow failed"),
    "wf_stopped":   ("cancelled", "done", "workflow stopped"),
    "question":     ("asking", "warn", "question"),
    "permission":   ("permission", "warn", "permission prompt"),
    "compaction":   ("compacted", "warn", "compacted"),
    "error":        ("errors", "fail", "error"),
}


@dataclass(frozen=True)
class Event:
    at: float      # epoch
    kind: str      # a KINDS key
    text: str      # what: a title, a command, a question
    who: str = ""  # whose: "main" or an agent's description
    node: str = "" # the process it is about: the box id a row opens ("": none)


def ordered(events, limit: int = LIMIT) -> list[Event]:
    """Newest first, without exact repeats and untimed events; at most `limit`."""
    seen, out = set(), []
    for e in sorted((e for e in events if e.at and e.kind in KINDS), key=lambda e: -e.at):
        k = (round(e.at), e.kind, e.text, e.who)
        if k not in seen:
            seen.add(k)
            out.append(e)
    return out[:limit]


def _epoch(iso) -> float | None:
    from datetime import datetime
    if not isinstance(iso, str) or not iso:
        return None
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


class QuestionScan:
    """The AskUserQuestion calls in a transcript, read from its last TAIL bytes and then incrementally."""

    def __init__(self, path: Path):
        self.path, self.offset, self.buf, self.skip = path, None, b"", False
        self.asked: list[tuple[float, str]] = []

    def poll(self) -> list[tuple[float, str]]:
        try:
            size = self.path.stat().st_size
        except OSError:
            return self.asked
        if self.offset is None or size < self.offset:
            self.offset, self.buf, self.asked = max(0, size - TAIL), b"", []
            self.skip = self.offset > 0
        if size > self.offset:
            with self.path.open("rb") as f:
                f.seek(self.offset)
                chunk = f.read()
            self.offset += len(chunk)
            lines = (self.buf + chunk).split(b"\n")
            self.buf = lines.pop()
            if self.skip:
                lines, self.skip = lines[1:], False
            for raw in lines:
                if ASK_TOOL.encode() in raw:
                    self._line(raw)
        return self.asked

    def _line(self, raw: bytes) -> None:
        try:
            e = json_line(raw)
            c = (e.get("message") or {}).get("content")
        except (ValueError, AttributeError):
            return
        at = _epoch(e.get("timestamp"))
        if at is None or not isinstance(c, list):
            return
        for b in c:
            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == ASK_TOOL:
                qs = (b.get("input") or {}).get("questions") or []
                q = qs[0] if isinstance(qs, list) and qs and isinstance(qs[0], dict) else {}
                text = str(q.get("question") or q.get("header") or "a question")
                more = f" (+{len(qs) - 1} more)" if isinstance(qs, list) and len(qs) > 1 else ""
                entry = (at, " ".join(text.split()) + more)
                if entry not in self.asked:
                    self.asked.append(entry)


def read_events(path: Path) -> list[dict]:
    """Every hook event in a session's events file (trimmed by the hook, so small); [] without one."""
    try:
        raw = path.read_bytes()
    except OSError:
        return []
    out = []
    for line in raw.split(b"\n"):
        try:
            ev = json_line(line)
        except ValueError:
            continue
        if isinstance(ev, dict):
            out.append(ev)
    return out
