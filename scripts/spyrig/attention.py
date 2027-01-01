"""Hook events (spyrig_hook.py writes them): classify, EventTail, Attention, PeerWaits, the bell."""
from __future__ import annotations

import json, os, re, sys, time
from pathlib import Path
from spyrig.codes import json_line
from spyrig.common import dash_dir, poll_safe, one_line, ASK_TOOL, TERMINAL, epoch, transcript_of
from spyrig.readers import Transcript


def ring() -> None:
    """The terminal bell, written to the real stdout (sys.__stdout__): a capture of sys.stdout (rich's Live had one) prints
    through the console, which strips control codes, so a bell written there would never ring."""
    out = sys.__stdout__ or sys.stdout
    try:
        with TERMINAL.whole():
            out.write("\a"); out.flush()
    except (OSError, ValueError):
        pass


# ---------- attention: what Claude Code's hooks say is waiting on you ----------
# scripts/spyrig_hook.py (registered for Notification, Stop, SubagentStop, UserPromptSubmit) appends one
# line per event to events/<session id>.jsonl. No file: no hooks, and everything works as before.
PERM_MSG = re.compile(r"needs your permission", re.I)
IDLE_MSG = re.compile(r"waiting for your input", re.I)
PERM_TOOL = re.compile(r"permission to use ([^\s,;:!?]+)", re.I)
NOT_PERMISSION_CALLS = {"Agent", "Task", ASK_TOOL}   # open calls that are not waiting on a permission


def events_dir() -> Path:
    return Path(os.environ.get("SPYRIG_EVENTS") or dash_dir() / "events")


def classify(ev: dict) -> str | None:
    """A Notification's wait: permission, idle, or None. notification_type decides when it names one;
    without it (older Claude Code) the message does."""
    if not isinstance(ev, dict) or ev.get("event") != "Notification":
        return None
    nt = ev.get("notification_type")
    if isinstance(nt, str) and "permission" in nt:
        return "permission"
    if isinstance(nt, str) and "idle" in nt:
        return "idle"
    msg = ev.get("message") if isinstance(ev.get("message"), str) else ""
    if PERM_MSG.search(msg):
        return "permission"
    if IDLE_MSG.search(msg):
        return "idle"
    return None


def permission_label(ev: dict) -> str:
    """`Bash` from "Claude needs your permission to use Bash", else the message itself, short."""
    msg = ev.get("message") if isinstance(ev.get("message"), str) else ""
    if m := PERM_TOOL.search(msg):
        return one_line(m.group(1).rstrip("."), 60)
    return one_line(msg, 60) or "a tool"


class EventTail:
    """The session's hook events, read incrementally; a trimmed (shorter) file is read again from the start."""

    def __init__(self, path: Path):
        self.path, self.offset, self.buf = path, 0, b""

    def poll(self) -> tuple[list[dict], bool]:
        """(the new events, whether the file was trimmed so everything was read again)."""
        try:
            size = self.path.stat().st_size
        except OSError:
            return [], False
        reset = size < self.offset
        if reset:
            self.offset, self.buf = 0, b""
        if size == self.offset:
            return [], reset
        with self.path.open("rb") as f:
            f.seek(self.offset)
            chunk = f.read()
        self.offset += len(chunk)
        lines = (self.buf + chunk).split(b"\n")
        self.buf = lines.pop()
        out = []
        for raw in lines:
            try:
                ev = json_line(raw)
            except ValueError:
                continue
            if isinstance(ev, dict):
                out.append(ev)
        return out, reset


class Attention:
    """The waits the hook events describe, and when each clears.

    permission  starts at a permission Notification, on the box it came from; clears when that box's
                transcript gains a message after it, on UserPromptSubmit or Stop (main), or SubagentStop (agent)
    idle        starts at an idle Notification or a Stop; clears on UserPromptSubmit or a newer main message
    unread      starts at SubagentStop; read once the main session has an assistant reply after it

    With the newer hooks (each optional; without them the above is unchanged):
    permission  PermissionRequest starts it exactly (tool name, agent id: no guessing); the permission Notification
                that follows is then ignored; it clears once the call it was for has its result (a sibling call's
                result no longer clears it), on PermissionDenied, or as above
    input       Elicitation (an MCP server asks you something) waits like a permission; ElicitationResult clears it
    failed      StopFailure: the turn died on an API error (main: also your turn); a later prompt or Stop clears it, and
                an agent's clears when it runs again (SubagentStart, or a reply after it)
    started     SubagentStart: an agent that has no transcript yet (shown at once as "starting")
    compacting  PreCompact until PostCompact
    session     SessionEnd marks the session dead (a later SessionStart or prompt undoes it)"""

    def __init__(self):
        self.reset()

    def reset(self) -> None:
        self.perm: dict[str, dict] = {}    # owner (agent id or "main") -> {ts, key, label}
        self.idle: float | None = None
        self.unread: dict[str, float] = {}  # agent id, or "?<agent>" when no box matched -> stop time
        self.failed: dict[str, dict] = {}   # owner -> {ts, error}: a turn that died on an API error (StopFailure)
        self.started: dict[str, dict] = {}  # agent_id -> {ts, type}: SubagentStart, until its SubagentStop
        self.compacting: dict[str, dict] = {}   # owner -> {ts, trigger}: PreCompact until PostCompact
        self.session_start, self.session_end = 0.0, None   # epoch of the last SessionStart; (epoch, reason) of a SessionEnd

    def feed(self, ev: dict, owner_of) -> None:
        """owner_of(ev, permission: bool) -> the agent id the event belongs to, or None (main / no match)."""
        t = epoch(ev.get("ts"))
        if t is None:
            return
        event, kind = ev.get("event"), classify(ev)
        if kind == "permission":
            if any(w.get("exact") and 0 <= t - w["ts"] <= 30 for w in self.perm.values()):
                return   # the PermissionRequest hook already named this prompt exactly
            if permission_label(ev) == ASK_TOOL:
                return   # the question's own dialog: shown as the question, not also as a permission
            owner = owner_of(ev, True) or "main"
            self.perm[owner] = {"ts": t, "key": f"{ev.get('ts')}|{ev.get('message', '')}", "label": permission_label(ev)}
        elif kind == "idle":
            self.idle = max(self.idle or 0.0, t)
        elif event == "Stop":
            self.idle = max(self.idle or 0.0, t)
            self.perm.pop("main", None)
        elif event == "UserPromptSubmit":
            self.idle = None
            self.perm.pop("main", None)
        elif event == "SubagentStop":
            owner = owner_of(ev, False)
            if owner:
                self.perm.pop(owner, None)
            if workflow_agent(ev):
                pass   # a workflow's agent reports to its run's script, not to the session: nothing for you to read
            else:
                key = owner or "?" + str(ev.get("agent_id") or ev.get("agent_transcript_path") or ev.get("ts"))
                self.unread[key] = t
        self.feed_more(ev, t, owner_of)

    def feed_more(self, ev: dict, t: float, owner_of) -> None:
        """The newer hook events (PermissionRequest … SessionEnd); see the class notes."""
        event = ev.get("event")
        owner = lambda: owner_of(ev, False) or "main"
        if event == "PermissionRequest":
            tool = ev.get("tool_name") if isinstance(ev.get("tool_name"), str) else ""
            if tool == ASK_TOOL:   # an AskUserQuestion's dialog is the question itself: "? QUESTION FOR YOU" shows it
                return
            self.perm[owner()] = {"ts": t, "key": f"{ev.get('ts')}|request|{tool}", "label": one_line(tool, 60) or "a tool",
                                  "exact": True, "tool": tool}
        elif event == "PermissionDenied":
            self.perm.pop(owner(), None)
        elif event == "Elicitation":
            server = ev.get("mcp_server_name") if isinstance(ev.get("mcp_server_name"), str) else ""
            self.perm[owner()] = {"ts": t, "key": f"{ev.get('ts')}|input|{server}", "label": f"MCP input: {server or 'an MCP server'}",
                                  "exact": True, "input": True}
        elif event == "ElicitationResult":
            o = owner()
            if self.perm.get(o, {}).get("input"):
                del self.perm[o]
        elif event == "StopFailure":
            o = owner()
            self.failed[o] = {"ts": t, "error": str(ev.get("error") or "unknown")}
            self.perm.pop(o, None)
            if o == "main":
                self.idle = max(self.idle or 0.0, t)
        elif event in ("Stop", "UserPromptSubmit"):
            self.failed.pop("main", None)
            if event == "UserPromptSubmit":
                self.session_end = None
        elif event == "SubagentStart":
            aid = ev.get("agent_id")
            if isinstance(aid, str) and aid:
                self.started[aid] = {"ts": t, "type": str(ev.get("agent_type") or "")}
                self.failed.pop(owner_of(ev, False), None)   # resumed after a failed turn: running
        elif event == "SubagentStop":
            self.started.pop(str(ev.get("agent_id")), None)
        elif event == "SessionStart":
            self.session_start = max(self.session_start, t)
            if self.session_end is not None and self.session_end[0] <= t:
                self.session_end = None
        elif event == "SessionEnd":
            self.session_end = (t, str(ev.get("reason") or ""))
        elif event == "PreCompact":
            self.compacting[owner()] = {"ts": t, "trigger": str(ev.get("trigger") or "")}
        elif event == "PostCompact":
            self.compacting.pop(owner(), None)

    def settle(self, last_msg, last_reply: float, open_calls=None, reply_of=None) -> None:
        """Clear the waits the transcripts have moved past. last_msg(owner) -> epoch of its newest message;
        open_calls(owner) -> its calls with no result yet {id: (tool, epoch)} (exact permission waits);
        reply_of(owner) -> epoch of its newest reply (an agent that replies after its failed turn is running again;
        the error itself is logged as a reply at the moment of the failure, hence the margin)."""
        now = time.time()
        if reply_of is not None:
            for owner, f in list(self.failed.items()):
                if owner != "main" and (reply_of(owner) or 0.0) > f["ts"] + 5:
                    del self.failed[owner]
        for owner, w in list(self.perm.items()):
            calls = open_calls(owner) if open_calls is not None and w.get("tool") else None
            if calls is not None:
                if not w.get("calls"):   # the calls of that tool open when it asked (found once its call is read)
                    w["calls"] = [cid for cid, (name, since) in calls.items()
                                  if tool_matches(name, w["tool"]) and since <= w["ts"] + 5]
                if w["calls"]:   # waits until that call has its result: a parallel call's result does not clear it
                    if not any(c in calls for c in w["calls"]):
                        del self.perm[owner]
                    continue
            lm = last_msg(owner)
            if lm is not None and lm > w["ts"]:
                del self.perm[owner]
        for aid, st in list(self.started.items()):
            if now - st["ts"] > 120:
                del self.started[aid]
        for owner, c in list(self.compacting.items()):
            if now - c["ts"] > 15 * 60:   # no PostCompact read: never shown for ever
                del self.compacting[owner]
        if self.idle is not None and (last_msg("main") or 0.0) > self.idle:
            self.idle = None
        for k, t in list(self.unread.items()):
            if last_reply > t:
                del self.unread[k]


def workflow_agent(ev: dict) -> bool:
    """A hook event from an agent a Workflow run started (its type, or its transcript under subagents/workflows/)."""
    path = ev.get("agent_transcript_path")
    return ev.get("agent_type") == "workflow-subagent" or (
        isinstance(path, str) and "/subagents/workflows/" in path.replace(os.sep, "/"))


def tool_matches(name: str, tool: str) -> bool:
    """A transcript's tool name is the one a hook named (an MCP tool may be named in full or by its last part)."""
    return bool(name and tool) and (name == tool or name.endswith("__" + tool) or tool.endswith("__" + name))


class PeerWaits:
    """Another live session's waits, read from its hook events and the tails of its transcripts (for `w` and `!`)."""

    def __init__(self, sess: Path):
        self.sess = sess
        self.events, self.attn = EventTail(events_dir() / f"{sess.name}.jsonl"), Attention()
        self.main = Transcript(transcript_of(sess), tail_bytes=256 * 1024)
        self.agents: dict[str, Transcript] = {}

    def owner_of(self, ev: dict, permission: bool = False) -> str | None:
        aid = ev.get("agent_id")
        if not isinstance(aid, str) or not aid:
            return None
        bare = aid.removeprefix("agent-")
        for cand in (bare, "a" + bare, bare.removeprefix("a")):
            if (self.sess / "tasks" / f"{cand}.output").exists():
                return cand
        return None

    def agent(self, owner: str) -> Transcript | None:
        if owner not in self.agents:
            p = self.sess / "tasks" / f"{owner}.output"
            if not p.exists():
                return None
            self.agents[owner] = Transcript(p.resolve(), tail_bytes=256 * 1024)
        return self.agents[owner]

    def last_msg(self, owner: str) -> float | None:
        t = self.main if owner == "main" else self.agent(owner)
        return t.last_msg if t is not None else None

    def reply_of(self, owner: str) -> float | None:
        t = self.main if owner == "main" else self.agent(owner)
        return t.last_reply if t is not None else None

    def open_calls(self, owner: str) -> dict:
        t = self.main if owner == "main" else self.agent(owner)
        return t.open_calls if t is not None else {}

    def poll(self) -> None:
        poll_safe(self.main)
        for t in self.agents.values():
            poll_safe(t)
        try:
            new, reset = self.events.poll()
        except OSError:   # deleted as it was read
            new, reset = [], False
        if reset:
            self.attn.reset()
        for ev in sorted(new, key=lambda e: str(e.get("ts") or "")):
            self.attn.feed(ev, self.owner_of)
        self.attn.settle(self.last_msg, self.main.last_reply, self.open_calls, self.reply_of)
