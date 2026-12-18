"""The multi-session overview (m): one row per live Claude Code session on the machine, across projects.

Standard library only; the dashboard finds the sessions (the same discovery as the `s` list), reads each one with
a read-only Dashboard of its own, and draws the table. This module holds the row, the session title reader and the
"waiting on you" summary."""
from __future__ import annotations

import json, os
from dataclasses import dataclass, field
from pathlib import Path

TITLE_TAIL = 1024 * 1024    # bytes from a transcript's end searched for its title
TITLE_FIELDS = (b'"customTitle"', b'"aiTitle"', b'"lastPrompt"')   # first found wins: /rename, Claude's title, the last prompt


@dataclass
class Row:
    tasks: Path                 # the session's tasks/ folder (Enter switches to it)
    project: str                # its folder's name
    title: str                  # the session's title
    state: str                  # asking | active | input | idle | dead (SESSION_LABEL)
    waits: list = field(default_factory=list)   # what waits on the user: question, permission: Bash, your turn
    agents: int = 0             # agents running (working, quiet or waiting on their own work)
    cmds: int = 0               # background commands and monitors running
    ctx: int | None = None      # the main session's ctx %
    ctx_level: str = "fg"       # its theme role (warn ≥ 70 %, fail > 90 %)
    cost: float | None = None   # ≈ $ over the session and its agents
    last: float = 0.0           # epoch of its last activity
    current: bool = False       # the session the dashboard shows
    counting: bool = False      # its token totals are still being read (ctx and cost partial)


def session_title(transcript: Path, tail: int = TITLE_TAIL) -> str:
    """The newest custom title (/rename), else Claude's own title (ai-title), else the last prompt; "" if none."""
    try:
        with transcript.open("rb") as f:
            size = transcript.stat().st_size
            f.seek(max(0, size - tail))
            data = f.read()
    except OSError:
        return ""
    found: dict[bytes, str] = {}
    for raw in reversed(data.split(b"\n")):
        hit = next((k for k in TITLE_FIELDS if k in raw and k not in found), None)
        if hit is None:
            continue
        try:
            v = json.loads(raw).get(hit.strip(b'"').decode())
        except (ValueError, AttributeError):
            continue
        if isinstance(v, str) and v.strip():
            found[hit] = " ".join(v.split())
            if hit == TITLE_FIELDS[0]:
                break
    return next((found[k] for k in TITLE_FIELDS if k in found), "")


def project_name(cwd: str, slug_folder: str, home_slug: str) -> str:
    """The project folder: the session's own cwd when known (its basename), else its ~/.claude/projects folder name
    with the home folder's slug shortened to `~`."""
    if cwd:
        return os.path.basename(cwd.rstrip("/")) or cwd
    return slug_folder.replace(home_slug, "~", 1) if home_slug else slug_folder


def waits(state: str, permissions: list[str], your_turn: bool) -> list[str]:
    """What the session waits on the user for: a question, each permission prompt, or (nothing else) its turn."""
    out = []
    if state == "asking":
        out.append("question")
    out.extend(f"permission: {p}" for p in permissions)
    if not out and your_turn and state not in ("dead",):
        out.append("your turn")
    return out

