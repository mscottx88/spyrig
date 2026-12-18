#!/usr/bin/env python3
"""spyrig attention hook: record one Claude Code hook event for the dashboard.

Claude Code runs this for Notification, Stop, SubagentStop, UserPromptSubmit, PermissionRequest,
PermissionDenied, StopFailure, SubagentStart, SessionStart, SessionEnd, PreCompact, PostCompact, Elicitation
and ElicitationResult with the hook's JSON on stdin. It appends ONE compact JSON line to
~/.claude/agent-dashboard/events/<session_id>.jsonl (the folder is $SPYRIG_EVENTS when set;
~/.claude is $CLAUDE_CONFIG_DIR when that is set) holding only:
ts (UTC ISO), event, session_id, transcript_path and, when present, notification_type, message (cut to 200
characters), agent_id, agent_transcript_path, agent_type, stop_hook_active, and these names or one-word values:
tool_name, tool_use_id, mcp_server_name, elicitation_id (identifiers), error (StopFailure's error type),
trigger (manual/auto), source (SessionStart, UserPromptSubmit) and reason (SessionEnd). A field whose value
is not such a short token (a free-text reason, say) is dropped. Tool inputs and outputs, prompts, summaries
and last messages are never copied.

It never blocks or fails Claude Code: every error is swallowed, it prints nothing, it always exits 0,
and it uses the standard library only. A session's file is trimmed to its newest ~512 KB once it passes 1 MB.
"""
from __future__ import annotations

import json, os, re, sys
from datetime import datetime, timezone

MAX_BYTES = 1024 * 1024      # past this a session's file is trimmed...
KEEP_BYTES = 512 * 1024      # ...to about its newest half (whole lines only)
MAX_STDIN = 8 * 1024 * 1024  # a payload bigger than this is not read in full (and so not recorded)
MESSAGE_MAX = 200
OPTIONAL = ("notification_type", "message", "agent_id", "agent_transcript_path", "agent_type", "stop_hook_active")
SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
# Names and one-word values, kept only when they look like one (never free text): tool and server names,
# ids, StopFailure's error type, PreCompact/PostCompact's trigger, SessionStart's source, SessionEnd's reason.
TOKENS = {"tool_name": re.compile(r"[A-Za-z0-9_.:-]{1,128}"), "tool_use_id": SAFE_ID,
          "mcp_server_name": re.compile(r"[A-Za-z0-9_.:@/-]{1,128}"), "elicitation_id": SAFE_ID,
          "error": re.compile(r"[a-z0-9_]{1,64}"), "trigger": re.compile(r"[a-z_]{1,32}"),
          "source": re.compile(r"[a-z_]{1,32}"), "reason": re.compile(r"[a-z_]{1,32}")}
TOKEN_EVENTS = {"reason": ("SessionEnd",)}   # a PermissionDenied reason is the classifier's prose: never kept


def events_dir() -> str:
    """$SPYRIG_EVENTS, else <Claude Code's config folder>/agent-dashboard/events ($CLAUDE_CONFIG_DIR, else ~/.claude)."""
    cfg = os.path.expanduser(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join("~", ".claude"))
    return os.environ.get("SPYRIG_EVENTS") or os.path.join(cfg, "agent-dashboard", "events")


def record(payload, now: datetime | None = None) -> dict | None:
    """The line to keep for one hook payload, or None when it is not a usable event."""
    if not isinstance(payload, dict):
        return None
    sid, event = payload.get("session_id"), payload.get("hook_event_name")
    if not isinstance(sid, str) or not SAFE_ID.fullmatch(sid) or not isinstance(event, str) or not event:
        return None
    now = now or datetime.now(timezone.utc)
    out = {"ts": now.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
           "event": event[:64], "session_id": sid}
    if isinstance(payload.get("transcript_path"), str):
        out["transcript_path"] = payload["transcript_path"][:1024]
    for k in OPTIONAL:
        v = payload.get(k)
        if v is None:
            continue
        if k == "stop_hook_active":
            if isinstance(v, bool):
                out[k] = v
        elif isinstance(v, str):
            out[k] = v[:MESSAGE_MAX] if k == "message" else v[:1024]
    for k, pat in TOKENS.items():
        v = payload.get(k)
        if isinstance(v, str) and pat.fullmatch(v) and event in TOKEN_EVENTS.get(k, (event,)):
            out[k] = v
    return out


def trim(path: str) -> None:
    """Keep the newest ~KEEP_BYTES of whole lines once the file passes MAX_BYTES."""
    try:
        if os.path.getsize(path) <= MAX_BYTES:
            return
        with open(path, "rb") as f:
            f.seek(-KEEP_BYTES, os.SEEK_END)
            tail = f.read()
        cut = tail.find(b"\n")
        tail = tail[cut + 1:] if cut >= 0 else b""
        tmp = f"{path}.{os.getpid()}.tmp"
        with open(tmp, "wb") as f:
            f.write(tail)
        os.replace(tmp, path)
    except Exception:
        pass


def append(rec: dict) -> None:
    folder = events_dir()
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, rec["session_id"] + ".jsonl")
    line = (json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        os.write(fd, line)   # one write of one short line: O_APPEND keeps concurrent hooks' lines whole
    finally:
        os.close(fd)
    trim(path)


def main() -> int:
    try:
        raw = sys.stdin.buffer.read(MAX_STDIN)
        rec = record(json.loads(raw.decode("utf-8", "replace")))
        if rec is not None:
            append(rec)
    except BaseException:
        pass
    return 0


if __name__ == "__main__":
    try:
        main()
    finally:
        os._exit(0)
