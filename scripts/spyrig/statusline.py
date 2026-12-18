#!/usr/bin/env python3
"""spyrig status line: save what the dashboard needs from Claude Code's status-line payload, and print a short line.

Claude Code runs a `statusLine` command with a JSON payload on stdin (the terminal UI does; the VS Code extension
may never run it). This script keeps, without any other value from the payload:

- the plan usage windows: for claude.ai Pro, Max and Ultra subscribers (after the session's first API response)
  `rate_limits.five_hour` / `rate_limits.seven_day` = {used_percentage, resets_at (epoch seconds)}, written to
  ~/.claude/agent-dashboard/rate-limits.json ($SPYRIG_RATE overrides the path) for the dashboard's header;
- the session's context window: `model.id` and the numbers of `context_window` (context_window_size,
  total_input_tokens, used_percentage, remaining_percentage) plus `exceeds_200k_tokens`, written per session to
  ~/.claude/agent-dashboard/context/<session_id>.json ($SPYRIG_CONTEXT overrides the folder). The dashboard takes
  the window size from it for the main session's ctx gauge. Note: Claude Code computes used_percentage against
  the whole window, not against the auto-compact point its own "% until auto-compact" counts down to;
- the payload's shape (key names and value types only, never values) in
  ~/.claude/agent-dashboard/statusline-shape.json, to check what this Claude Code version sends.

It prints one line: the model and the windows. Standard library only; it never fails the status line: every error
is swallowed and it always exits 0.
"""
from __future__ import annotations

import json, os, re, sys
from datetime import datetime, timezone

WINDOWS = (("five_hour", "5h"), ("seven_day", "7d"))
CONTEXT_FIELDS = ("context_window_size", "total_input_tokens", "used_percentage", "remaining_percentage")


def base_dir() -> str:
    """<Claude Code's config folder>/agent-dashboard: $CLAUDE_CONFIG_DIR, else ~/.claude."""
    return os.path.join(os.path.expanduser(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join("~", ".claude")), "agent-dashboard")


def rate_path() -> str:
    return os.environ.get("SPYRIG_RATE") or os.path.join(base_dir(), "rate-limits.json")


def context_dir() -> str:
    return os.environ.get("SPYRIG_CONTEXT") or os.path.join(base_dir(), "context")


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _write(path: str, rec) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        json.dump(rec, f)
    os.replace(tmp, path)


def windows(payload) -> dict:
    """{window: {used_percentage, resets_at}} for each well-formed window in the payload."""
    rl = payload.get("rate_limits") if isinstance(payload, dict) else None
    out = {}
    for key, _ in WINDOWS:
        w = rl.get(key) if isinstance(rl, dict) else None
        if isinstance(w, dict) and _num(w.get("used_percentage")) and _num(w.get("resets_at")):
            out[key] = {"used_percentage": float(w["used_percentage"]), "resets_at": float(w["resets_at"])}
    return out


def context(payload) -> dict:
    """The model id and the context_window numbers, or {} when the payload has no usable window size."""
    cw = payload.get("context_window") if isinstance(payload, dict) else None
    if not isinstance(cw, dict) or not _num(cw.get("context_window_size")) or cw["context_window_size"] <= 0:
        return {}
    out = {k: cw[k] for k in CONTEXT_FIELDS if _num(cw.get(k))}
    model = payload.get("model")
    if isinstance(model, dict) and isinstance(model.get("id"), str):
        out["model_id"] = model["id"][:100]
    if isinstance(payload.get("exceeds_200k_tokens"), bool):
        out["exceeds_200k_tokens"] = payload["exceeds_200k_tokens"]
    return out


def shape(v, depth: int = 0):
    """The payload's key tree with each value replaced by its type name (no values: nothing secret)."""
    if isinstance(v, dict) and depth < 6:
        return {str(k)[:80]: shape(x, depth + 1) for k, x in list(v.items())[:80]}
    if isinstance(v, list):
        return [shape(v[0], depth + 1)] if v and depth < 6 else []
    return "null" if v is None else "bool" if isinstance(v, bool) else "number" if _num(v) else \
        "string" if isinstance(v, str) else type(v).__name__


def save(ws: dict, session_id) -> None:
    _write(rate_path(), {"ts": _now(), "session_id": session_id if isinstance(session_id, str) else "", "rate_limits": ws})


def save_context(ctx: dict, session_id) -> None:
    if not isinstance(session_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", session_id):
        return
    _write(os.path.join(context_dir(), f"{session_id}.json"), {"ts": _now(), "session_id": session_id, **ctx})


def save_shape(payload) -> None:
    _write(os.path.join(base_dir(), "statusline-shape.json"),
           {"ts": _now(), "version": payload.get("version") if isinstance(payload.get("version"), str) else "",
            "shape": shape(payload)})


def line(payload, ws: dict) -> str:
    model = payload.get("model") if isinstance(payload, dict) else None
    name = model.get("display_name") if isinstance(model, dict) else None
    parts = [name] if isinstance(name, str) and name else []
    parts += [f"{label} {ws[key]['used_percentage']:.0f}%" for key, label in WINDOWS if key in ws]
    return " · ".join(parts)


def main() -> None:
    try:
        payload = json.loads(sys.stdin.buffer.read(4 * 1024 * 1024).decode("utf-8", "replace"))
    except BaseException:
        return
    ws = {}
    try:
        ws = windows(payload)
        if ws:
            save(ws, payload.get("session_id"))
    except BaseException:
        pass
    for step in (lambda: (c := context(payload)) and save_context(c, payload.get("session_id")),
                 lambda: isinstance(payload, dict) and save_shape(payload)):
        try:
            step()
        except BaseException:
            pass
    try:
        sys.stdout.write(line(payload, ws) + "\n")
        sys.stdout.flush()
    except BaseException:
        pass


if __name__ == "__main__":
    try:
        main()
    finally:
        os._exit(0)
