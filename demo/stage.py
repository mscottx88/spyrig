"""A staged world for the demo film: synthetic Claude Code sessions on disk that the real dashboard reads.

Nothing here reads the viewer's ~/.claude or /proc. A World is a temp folder holding a fake HOME (transcripts,
subagents, hook events, the status line's context and rate files) and a fake Claude Code temp folder (sessions'
tasks/ with background output files). patched(world) points dashboard.py at it and swaps the machine readers
(liveness, open files, CPU and memory, the test lock), the clock and the time zone (UTC) for the world's own, so
every frame is the same on every machine and every run.

    with stage.open_scenario("busy-deep", theme="neon") as sc:
        lines, svg = sc.draw(fresh=True)            # a data refresh, as the live screen does each interval
        sc.h["e2e"].tests(3)                        # more output: the gate's bar rises (shimmer)
        sc.h["unit"].finish()                       # running -> done between two fresh draws: the finish sweep
        lines, svg = sc.draw(t=sc.clock.t + 1, fresh=True)
        frames = sc.burst(seconds=2, fps=30)        # animation frames from the cached model (spinners, comet)
        sc.click(lines, x, y)                       # a mouse press on the drawn frame (hit_at), as main() does

Scenarios (SCENARIOS): solo, pair, busy-deep, many-sessions, swarm. Each returns a Scene with named handles (sc.h) for
the sessions, agents, commands and monitors it made, so a shot can change them between frames. swarm is the owner's
level of detail (the live "some screens"): seven agents with full boxes, ctx 76–90 %, same-file marks, a
recovered error, a failed command, a waiting, a reported (unread) and a failed agent, a gate at 74/120, your turn.

The content matches the film's editor scene: project orders-api on feat/rate-limits, the chat adding rate limiting.
Paths written into the world live under its temp folder; nothing personal is written anywhere.
"""
from __future__ import annotations

import argparse, contextlib, hashlib, io, json, os, shutil, sys, tempfile, time, unittest.mock
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"   # the repo's own dashboard.py
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import dashboard as d
from spyrig import eta as spyrig_eta
from rich.console import Console

T0 = 1796135400.0            # 14:30:00 UTC: the film's "now"
W, H = 160, 45               # the editor terminal panel's size in cells
WIDE = 220                   # three grid columns need 210+

OPUS, SONNET, HAIKU = "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"


# ---------- time ----------
class Clock:
    """The world's clock: time.time() and datetime.now() while patched; every write is stamped with it."""

    def __init__(self, t: float = T0):
        self.t = float(t)

    def __call__(self) -> float:
        return self.t

    def advance(self, dt: float) -> float:
        self.t += dt
        return self.t

    @contextlib.contextmanager
    def at(self, t: float):
        """Write something as of another time (an older session), then come back."""
        was, self.t = self.t, float(t)
        try:
            yield self
        finally:
            self.t = was


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + f"{int(t * 1000) % 1000:03d}Z"


def stable_id(*parts: str, n: int = 32) -> str:
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:n]


def uuid_of(name: str) -> str:
    h = stable_id("session", name)
    return f"{h[:8]}-{h[8:12]}-4{h[13:16]}-8{h[17:20]}-{h[20:32]}"


# ---------- the world ----------
class World:
    """A temp HOME and Claude Code temp folder, and what the patched machine readers report."""

    def __init__(self, root: str | Path | None = None, clock: Clock | None = None):
        self.owned = root is None
        self.root = Path(root or tempfile.mkdtemp(prefix="spyrig-stage-"))
        self.clock = clock or Clock()
        self.home = self.root / "home"
        self.claude = self.home / ".claude"
        self.tmp = self.root / "tmp"
        self.dash = self.claude / "agent-dashboard"
        self.events = self.dash / "events"
        self.context = self.dash / "context"
        self.rate_path = self.dash / "rate-limits.json"
        self.eta_path = self.dash / "eta-history.json"
        self.prefs = self.dash / "prefs.json"
        self.lock = self.root / "tests.lock"
        for p in (self.claude / "projects", self.tmp, self.events, self.context):
            p.mkdir(parents=True, exist_ok=True)
        self.sessions: list[Sess] = []
        self.live: set[str] = set()                  # session ids a Claude Code process holds
        self.held: dict[str, list[int]] = {}         # output path -> pids writing it (live background commands)
        self.queued: set[int] = set()                # pids blocked on the test lock
        self.figures: dict[str, tuple[float, int]] = {}   # node id -> (CPU %, RSS bytes)
        self.cmdlines: dict[int, bytes] = {}
        self.clipboard: list[str] = []
        self.opened: list[str] = []
        self._pid = 41000

    def pid(self) -> int:
        self._pid += 17
        return self._pid

    def touch(self, path: Path) -> None:
        os.utime(path, (self.clock(), self.clock()), follow_symlinks=True)

    def append(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as f:
            f.write(text)
        self.touch(path)

    def session(self, project: str = "orders-api", name: str | None = None, branch: str = "feat/rate-limits",
                title: str = "", live: bool = True, model: str = OPUS) -> "Sess":
        s = Sess(self, project, name or project, branch, model)
        if title:
            s.title(title)
        if live:
            self.live.add(s.sid)
        self.sessions.append(s)
        return s

    def rate(self, five: float = 42.0, five_left: float = 2 * 3600 + 13 * 60, seven: float = 18.0,
             seven_left: float = 3 * 86400 + 5 * 3600) -> None:
        """The status line's rate-limit file (the header's 5h / 7d usage)."""
        now = self.clock()
        self.rate_path.write_text(json.dumps({"rate_limits": {
            "five_hour": {"used_percentage": five, "resets_at": now + five_left},
            "seven_day": {"used_percentage": seven, "resets_at": now + seven_left}}}))
        self.touch(self.rate_path)

    def eta(self, command: str, duration: float, total: int, log: Path | None = None) -> None:
        """A completed earlier run of a command (the ETA history), so its progress bar shows an ETA."""
        h = spyrig_eta.History(self.eta_path)
        h.record(spyrig_eta.run_key(log, command), self.clock() - 86400, duration, total, save=True)

    def close(self) -> None:
        if self.owned:
            shutil.rmtree(self.root, ignore_errors=True)


# ---------- transcripts ----------
class Log:
    """One transcript (the main session's or an agent's): entries stamped with the world's clock."""

    def __init__(self, sess: "Sess", path: Path, model: str, agent_id: str | None = None):
        self.sess, self.world, self.path, self.model, self.agent_id = sess, sess.world, path, model, agent_id
        self.ctx = 24_000          # the context the next reply reports (grows with each reply)
        self.step_grow: int | None = None   # when set, every reply grows the context by this (aim() sets it)
        self._n = 0
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        self.world.touch(path)

    def _id(self, kind: str) -> str:
        self._n += 1
        return f"{kind}_{stable_id(self.sess.sid, self.agent_id or 'main', kind, str(self._n), n=20)}"

    def rows(self, *entries: dict) -> "Log":
        """Raw entries, given the fields Claude Code writes on each (timestamp, cwd, gitBranch, session, agent)."""
        out = []
        for e in entries:
            e = dict(e)
            e.setdefault("timestamp", iso(self.world.clock()))
            e.setdefault("cwd", self.sess.cwd)
            e.setdefault("gitBranch", self.sess.branch)
            e.setdefault("sessionId", self.sess.sid)
            if self.agent_id:
                e.setdefault("agentId", self.agent_id)
                e.setdefault("isSidechain", True)
            out.append(json.dumps(e) + "\n")
        self.world.append(self.path, "".join(out))
        return self

    def _assistant(self, content: list, out_tokens: int = 400, grow: int = 1800, model: str | None = None,
                   **extra) -> "Log":
        if self.step_grow is not None:
            grow = self.step_grow
        self.ctx += grow
        write = min(grow, self.ctx)
        u = {"input_tokens": 6, "cache_creation_input_tokens": write, "cache_read_input_tokens": self.ctx - write,
             "output_tokens": out_tokens, "cache_creation": {"ephemeral_5m_input_tokens": 0, "ephemeral_1h_input_tokens": write}}
        e = {"type": "assistant", "requestId": self._id("req"),
             "message": {"id": self._id("msg"), "role": "assistant", "model": model or self.model, "content": content, "usage": u},
             "perTurnEffort": "high", **extra}
        return self.rows(e)

    def aim(self, frac: float, replies: int, line_window: int | None = None) -> "Log":
        """Spread the context's growth over the next `replies` replies so the last one reports `frac` of the
        model's auto-compact point (the ctx gauge's 100 %)."""
        at = d.context_info(self.model, line_window=line_window).compact_at
        self.step_grow = max(0, int((frac * at - self.ctx) / max(1, replies)))
        return self

    def you(self, text: str) -> "Log":
        return self.rows({"type": "user", "message": {"role": "user", "content": text}})

    def say(self, text: str, **kw) -> "Log":
        return self._assistant([{"type": "text", "text": text}], **kw)

    def spend(self, replies: int, grow: int = 2600, out_tokens: int = 900) -> "Log":
        """Earlier work that shows only in the totals (cost, tokens, cache): replies with no text."""
        for _ in range(replies):
            self._assistant([], out_tokens=out_tokens, grow=grow)
        return self

    def call(self, name: str, **inp) -> str:
        """A tool call; returns its id (for result())."""
        uid = self._id("toolu")
        self._assistant([{"type": "tool_use", "id": uid, "name": name, "input": inp}], out_tokens=180, grow=900)
        return uid

    def result(self, uid: str, text: str = "ok", error: bool = False) -> "Log":
        b = {"type": "tool_result", "tool_use_id": uid, "content": text}
        if error:
            b["is_error"] = True
        return self.rows({"type": "user", "message": {"role": "user", "content": [b]}})

    def tool(self, name: str, text: str = "ok", error: bool = False, **inp) -> str:
        """A tool call and its result."""
        uid = self.call(name, **inp)
        self.result(uid, text, error)
        return uid

    def ask(self, question: str, header: str, options: list[tuple[str, str]]) -> str:
        """An AskUserQuestion with no answer yet: the session is asking (the question pulses, the bell rings)."""
        return self.call(d.ASK_TOOL, questions=[{"question": question, "header": header, "multiSelect": False,
                                                 "options": [{"label": l, "description": x} for l, x in options]}])

    def compact(self, trigger: str = "auto", pre: int = 168_000, post: int = 31_000) -> "Log":
        self.ctx = post
        return self.rows({"type": "system", "subtype": "compact_boundary",
                          "compactMetadata": {"trigger": trigger, "preTokens": pre, "postTokens": post}})

    def api_error(self, text: str = "Overloaded (529)", attempt: int = 1, of: int = 10) -> "Log":
        return self.rows({"type": "system", "subtype": "api_error", "error": {"message": text},
                          "retryAttempt": attempt, "maxRetries": of})

    def note(self, tid: str, status: str | None = None, summary: str = "", event: str | None = None) -> "Log":
        """A <task-notification> (a background task ended, or a monitor delivered an event)."""
        parts = [f"<task-id>{tid}</task-id>"]
        if status:
            parts += [f"<output-file>{self.sess.tasks / (tid + '.output')}</output-file>", f"<status>{status}</status>"]
        parts.append(f"<summary>{summary}</summary>")
        if event is not None:
            parts.append(f"<event>{event}</event>")
        text = "<task-notification>\n" + "\n".join(parts) + "\n</task-notification>"
        return self.rows({"type": "user", "message": {"role": "user", "content": text}})

    def bg(self, desc: str, command: str, alive: bool = True, cpu: float = 38.0, rss_mb: int = 310) -> "Task":
        """A Bash call launched with run_in_background: its task, output file, and (alive) a process writing it."""
        uid = self.call("Bash", command=command, description=desc, run_in_background=True)
        tid = "b" + stable_id(self.sess.sid, uid, n=8)
        task = Task(self, "shell", tid, desc, command)
        self.result(uid, f"Command running in background with ID: {tid}. Output is being written to: {task.out_path}. "
                         "You will be notified when it completes.")
        if alive:
            task.alive(cpu, rss_mb)
        return task

    def monitor(self, desc: str, command: str, minutes: int = 30) -> "Task":
        uid = self.call("Monitor", command=command, description=desc)
        tid = "b" + stable_id(self.sess.sid, uid, "mon", n=8)
        self.result(uid, f"Monitor started (task {tid}, expires in {minutes}m unless the source ends first). "
                         "You will be notified on each event.")
        return Task(self, "monitor", tid, desc, command)


class Agent(Log):
    """A subagent: its own transcript under the session's subagents/, a tasks/<id>.output link to it, its meta."""

    def handback(self, summary: str) -> "Agent":
        """SubagentHandback: the agent reported (its box is "reported"; main has it unread until it replies)."""
        self.tool("SubagentHandback", "delivered", result=summary)
        self.sess.event("SubagentStop", agent_id=self.agent_id, agent_transcript_path=str(self.path))
        return self

    def fail(self, error: str = "Overloaded (529) after 10 retries") -> "Agent":
        """StopFailure: the agent's turn died on an API error."""
        self.sess.event("StopFailure", agent_id=self.agent_id, error=error)
        return self

    def permission(self, tool: str = "Bash") -> "Agent":
        """A permission prompt from this agent (the hook's Notification)."""
        self.sess.event("Notification", agent_id=self.agent_id, notification_type="permission_prompt",
                        message=f"Claude needs your permission to use {tool}")
        return self


class Task:
    """A background command (shell) or monitor: append output, keep it alive, end it."""

    def __init__(self, owner: Log, kind: str, tid: str, desc: str, command: str):
        self.owner, self.world, self.kind, self.id, self.desc, self.command = owner, owner.world, kind, tid, desc, command
        self.out_path = owner.sess.tasks / f"{tid}.output"
        if kind == "shell":
            self.world.append(self.out_path, "")
        self.pids: list[int] = []
        self.started = self.world.clock()

    # output
    def out(self, *lines: str) -> "Task":
        self.world.append(self.out_path, "".join(l + "\n" for l in lines))
        return self

    def playwright(self, total: int, workers: int = 4) -> "Task":
        return self.out(f"Running {total} tests using {workers} workers", "")

    def tests(self, n: int, start: int = 0, failed: tuple[int, ...] = (), spec: str = "rate-limit.spec.ts") -> "Task":
        """n Playwright result lines (✓, or ✘ for the numbers in `failed`), numbered from start+1."""
        names = ("allows 100 requests a minute", "returns 429 past the limit", "sets Retry-After", "counts per API key",
                 "resets the bucket each minute", "keeps orders writes under the limit", "exempts health checks",
                 "shares the bucket across pods")
        rows = []
        for k in range(start + 1, start + n + 1):
            mark = "✘" if k in failed else "✓"
            rows.append(f"  {mark}  {k} [chromium] › {spec}:{3 + k % 40}:5 › rate limits › {names[k % len(names)]} "
                        f"({0.4 + (k * 37 % 23) / 10:.1f}s)")
        self.done = start + n
        return self.out(*rows)

    def event(self, text: str) -> "Task":
        """A monitor's event (a task-notification with <event>)."""
        self.owner.note(self.id, summary=f'Monitor "{self.desc}" event', event=text)
        return self

    # life
    def alive(self, cpu: float = 38.0, rss_mb: int = 310) -> "Task":
        self.pids = [self.world.pid()]
        self.world.held[str(self.out_path.resolve())] = self.pids
        self.world.figures[self.id] = (cpu, rss_mb * 2 ** 20)
        return self

    def queue(self) -> "Task":
        """Blocked on the test lock (its state is "queued")."""
        if not self.pids:
            self.alive(0.0, 12)
        self.world.queued.update(self.pids)
        return self

    def finish(self, code: int = 0, summary: str | None = None) -> "Task":
        """It ends: the exit line, nothing writing any more, and the harness's notice in its owner's transcript."""
        if self.kind == "shell":
            self.out(f"[exited with code {code}]")
        self.world.held.pop(str(self.out_path.resolve()), None)
        self.world.queued.difference_update(self.pids)
        status = "completed" if code == 0 else "failed"
        what = "Background command" if self.kind == "shell" else "Monitor"
        self.owner.note(self.id, status, summary or f'{what} "{self.desc}" {status} (exit code {code})')
        return self

    def kill(self) -> "Task":
        """Stopped (TaskStop): killed, nothing writing."""
        self.world.held.pop(str(self.out_path.resolve()), None)
        uid = self.owner.call("TaskStop", task_id=self.id)
        self.owner.result(uid, f"Successfully stopped task: {self.id}")
        return self


class Workflow:
    """A Workflow tool run (spyrig_workflows reads it): its script, empty tasks/w<id>.output, journal and agents under
    the session's subagents/workflows/wf_<run>/, launched from the main session's transcript."""

    def __init__(self, sess: "Sess", name: str, summary: str, phases: list[str]):
        self.sess, self.world, self.name = sess, sess.world, name
        self.run = f"wf_{stable_id(sess.sid, name, n=8)}-{stable_id(name, 'run', n=3)}"
        self.task = "w" + stable_id(sess.sid, name, "task", n=8)
        self.dir = sess.subagents / "workflows" / self.run
        self.journal = self.dir / "journal.jsonl"
        meta = "export const meta = {\n  name: '%s',\n  description: '%s',\n  phases: [\n%s  ],\n}\n" % (
            name, summary, "".join(f"    {{ title: '{t}' }},\n" for t in phases))
        script = sess.subagents.parent / "workflows" / "scripts" / f"{name}-{self.run}.js"
        self.world.append(script, meta)
        uid = sess.call("Workflow", script=meta)
        self.world.append(sess.tasks / f"{self.task}.output", "")
        self.world.append(self.journal, json.dumps({"type": "launched"}) + "\n")
        sess.rows({"type": "user", "toolUseResult": {"status": "async_launched", "taskId": self.task,
                                                     "taskType": "local_workflow", "workflowName": name,
                                                     "runId": self.run, "summary": summary},
                   "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": uid,
                               "content": f"Workflow launched in background. Task ID: {self.task}\nSummary: {summary}"}]}})

    def agent(self, label: str, phase: str, prompt: str, model: str = SONNET) -> "Agent":
        """An agent of the run: its transcript and meta in the run's folder, a started line in the journal."""
        aid = "a" + stable_id(self.run, label, n=16)
        path = self.dir / f"agent-{aid}.jsonl"
        a = Agent(self.sess, path, model, aid)
        path.with_suffix(".meta.json").write_text(json.dumps({"agentType": "workflow-subagent", "description": label,
                                                              "workflowPhase": phase, "model": model,
                                                              "inWorkflowRun": True}))
        self.world.append(self.journal, json.dumps({"type": "started", "key": "v2:" + aid, "agentId": aid,
                                                    "label": label, "phase": phase}) + "\n")
        a.you(prompt)
        self.sess.event("SubagentStart", agent_id=aid, agent_type="workflow-subagent")
        return a

    def result(self, a: "Agent", text: str) -> "Workflow":
        """The agent finished: its result in the journal."""
        self.world.append(self.journal, json.dumps({"type": "result", "key": "v2:" + a.agent_id, "agentId": a.agent_id,
                                                    "result": text, "toolsUsed": ["Bash"]}) + "\n")
        return self


class Sess(Log):
    """A session: its transcript (the main session's Log), tasks/ folder, subagents and hook events."""

    def __init__(self, world: World, project: str, name: str, branch: str, model: str):
        self.world, self.project, self.name, self.branch = world, project, name, branch
        self.sid = uuid_of(name)
        self.cwd = str(world.home / project)   # listed as ~-<project>
        slug = d.project_slug(self.cwd)
        self.dir = world.tmp / f"claude-{os.getuid()}" / slug / self.sid
        self.tasks = self.dir / "tasks"
        self.tasks.mkdir(parents=True, exist_ok=True)
        self.subagents = world.claude / "projects" / slug / self.sid / "subagents"
        self.events_path = world.events / f"{self.sid}.jsonl"
        world.append(self.events_path, "")                 # the hooks are installed
        self.agents: list[Agent] = []
        super().__init__(self, world.claude / "projects" / slug / f"{self.sid}.jsonl", model)

    def title(self, text: str) -> "Sess":
        return self.rows({"type": "ai-title", "aiTitle": text})

    def event(self, name: str, **kw) -> "Sess":
        """A hook event (what spyrig_hook.py writes): Notification, Stop, SubagentStop, StopFailure, PreCompact…"""
        self.world.append(self.events_path, json.dumps({"ts": iso(self.world.clock()), "event": name,
                                                        "session_id": self.sid, **kw}) + "\n")
        return self

    def permission(self, tool: str = "Bash") -> "Sess":
        return self.event("Notification", notification_type="permission_prompt",
                          message=f"Claude needs your permission to use {tool}")

    def your_turn(self) -> "Sess":
        return self.event("Stop")

    def context(self, window: int = 200_000) -> "Sess":
        """The status line's context file (the ctx gauge's window)."""
        p = self.world.context / f"{self.sid}.json"
        p.write_text(json.dumps({"context_window_size": window, "model_id": self.model}))
        self.world.touch(p)
        return self

    def workflow(self, name: str, summary: str, phases: list[str]) -> Workflow:
        """Launch a Workflow run from the main session."""
        return Workflow(self, name, summary, phases)

    def agent(self, description: str, prompt: str, model: str = SONNET, subagent_type: str = "general-purpose") -> Agent:
        """Launch a subagent from the main session (the Agent call; the agent's transcript gets the prompt)."""
        uid = self.call("Agent", description=description, prompt=prompt, subagent_type=subagent_type,
                        run_in_background=True)
        aid = "a" + stable_id(self.sid, uid, n=16)
        path = self.subagents / f"agent-{aid}.jsonl"
        a = Agent(self, path, model, aid)
        path.with_suffix(".meta.json").write_text(json.dumps({"description": description, "model": model,
                                                              "agentType": subagent_type}))
        link = self.tasks / f"{aid}.output"
        link.symlink_to(path)
        self.result(uid, f"Async agent launched successfully. agentId: {aid}")
        a.you(prompt)
        self.event("SubagentStart", agent_id=aid, agent_type=subagent_type)
        self.agents.append(a)
        return a


# ---------- patching the dashboard onto the world ----------
def namespace(sess: Sess, theme: str = "neon", view: str = "grid", icons: str | None = None, **opts) -> argparse.Namespace:
    """`spyrig <session> --fresh` on the live screen: every setting at its default, motion and mouse on."""
    a = argparse.Namespace(session=str(sess.dir), session_opt=None, list=False, log=[], gh=[], interval=None, stale=None,
                           context_window=None, theme=theme, view=view, icons=icons, gauge_at=None, fresh=True,
                           once=False, bell=None, motion=None, mouse=None, help_keys=False, width=None, height=None,
                           no_color=False, plain=False, announce=False, json=False)
    a.active_only = None
    d.resolve_prefs(a, {})
    a.remember = False                                  # never writes prefs or ETA history
    a.animate, a.truecolor, a.mouse_tty = True, True, True
    for k, v in opts.items():
        setattr(a, k, v)
    return a


def _fixed_sample(st) -> None:
    st.cpu, st.load, st.mem, st.disk, st.win_disk = 9.0, 0.62, (int(5.4 * 2 ** 30), int(15.6 * 2 ** 30)), 41.0, None


@contextlib.contextmanager
def patched(w: World):
    """Point dashboard.py at the world: its folders, its clock (UTC), its processes. Everything is restored on exit."""
    clock = w.clock

    class FrozenDT(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.fromtimestamp(clock(), tz)

    real_rain = d.motion_fx.Rain
    env = {"HOME": str(w.home), "CLAUDE_CODE_TMPDIR": str(w.tmp), "SPYRIG_EVENTS": str(w.events),
           "SPYRIG_RATE": str(w.rate_path), "SPYRIG_CONTEXT": str(w.context), "SPYRIG_ETA_HISTORY": str(w.eta_path),
           "SPYRIG_TEST_LOCK": str(w.lock), "SPYRIG_PREFS": str(w.prefs), "SPYRIG_CLAUDE_SETTINGS": "",
           "TZ": "UTC", "COLORTERM": "truecolor"}

    def figures(self, roots, now=None):
        return {nid: w.figures.get(nid, (12.0, 200 * 2 ** 20)) for nid, pids in roots.items() if pids}

    with contextlib.ExitStack() as stack:
        stack.enter_context(unittest.mock.patch.dict(os.environ, env))
        for k in ("CLAUDE_CONFIG_DIR", "TMPDIR"):
            if k in os.environ:
                stack.enter_context(unittest.mock.patch.dict(os.environ, {k: ""}))
                del os.environ[k]
        stack.callback(time.tzset)                     # after the env is restored (callbacks run in reverse)
        time.tzset()
        P = lambda *a, **k: stack.enter_context(unittest.mock.patch.object(*a, **k))
        P(d.time, "time", clock)
        P(d, "datetime", FrozenDT)
        P(d, "PREFS", w.prefs)
        P(d, "live_session_ids", lambda: set(w.live))
        P(d, "open_files", lambda: {k: list(v) for k, v in w.held.items()})
        P(d, "proc_cmdlines", lambda: dict(w.cmdlines))
        P(d, "queued_on_lock", lambda pids: any(p in w.queued for p in pids))
        P(d, "comm", lambda pid: "node")
        P(d, "scan_test_lock", lambda *a, **k: [])
        P(d.SysStats, "sample", _fixed_sample)
        P(d.SysStats, "proc_figures", figures)
        P(d, "ring", lambda: None)
        P(d, "copy_to_clipboard", lambda text, out=None: w.clipboard.append(text))
        P(d, "open_in_editor", lambda path: w.opened.append(str(path)) or True)
        P(d.motion_fx, "Rain", lambda seed=None, **kw: real_rain(seed=7, **kw))   # seeded: the same rain every run
        yield w


def dashboard(sess: Sess, theme: str = "neon", view: str = "grid", icons: str | None = None, **opts) -> "d.Dashboard":
    """A Dashboard on this session, as `spyrig <session> --fresh` opens it. Call inside patched(world)."""
    return d.Dashboard(namespace(sess, theme, view, icons, **opts))


# ---------- drawing ----------
def draw(dash: "d.Dashboard", clock: Clock, t: float | None = None, width: int = W, height: int = H,
         fresh: bool = False, title: str = "spyrig") -> tuple[list, str]:
    """One frame at time t: (rows of segments, as Screen.update draws them and hit_at reads them; the SVG).
    fresh=True is a data refresh (files read, motion observed); False redraws from the last data (animation)."""
    if t is not None:
        clock.t = float(t)
    con = Console(file=io.StringIO(), width=width, height=height, force_terminal=True, color_system="truecolor",
                  record=True, legacy_windows=False)
    lines = con.render_lines(dash.render(width, height, fresh=fresh), con.options.update(width=width, height=height),
                             pad=True)[:height]
    con.print(d.Lines(lines), end="")
    return lines, con.export_svg(title=title, clear=False)


def plain(lines: list) -> str:
    """The frame's text, one row per line."""
    return "\n".join("".join(s.text for s in row if not s.control) for row in lines)


def find(lines: list, pred) -> tuple[int, int] | None:
    """(x, y) of the first cell whose click meta satisfies pred (e.g. lambda m: m.get("hit") == ("node", "main"))."""
    for y, row in enumerate(lines):
        x = 0
        for s in row:
            if s.control:
                continue
            if s.style is not None and s.style.meta and pred(s.style.meta):
                return x, y
            x += d.cell_len(s.text)
    return None


def click(dash: "d.Dashboard", lines: list, x: int, y: int, kind: str = "press") -> bool:
    """A mouse event at cell (x, y) of the drawn frame: press (with its release, a click), wheel_up or wheel_down."""
    ev = d.Mouse(kind, x, y)
    ev.hit = d.hit_at(lines, x, y)
    out = dash.key(ev)
    if kind == "press":
        up = d.Mouse("release", x, y)
        up.hit = ev.hit
        if dash.mouse_hold(up):
            out = dash.key(up) and out
    return out


def burst(dash: "d.Dashboard", clock: Clock, t0: float, seconds: float, fps: int = 30, width: int = W,
          height: int = H) -> list[tuple[list, str]]:
    """Animation frames from the cached model at t0, t0 + 1/fps, ... (no file is read): spinners, comet, sweeps."""
    return [draw(dash, clock, t0 + i / fps, width, height, fresh=False) for i in range(int(seconds * fps))]


@dataclass
class Scene:
    """A built scenario: its world, the session the dashboard opens, the dashboard, and named handles."""
    world: World
    sess: Sess
    dash: "d.Dashboard"
    h: dict = field(default_factory=dict)

    @property
    def clock(self) -> Clock:
        return self.world.clock

    def draw(self, t: float | None = None, width: int = W, height: int = H, fresh: bool = False):
        return draw(self.dash, self.clock, t, width, height, fresh)

    def refresh(self, dt: float = 1.0, width: int = W, height: int = H):
        """Advance dt seconds and draw a data refresh (a fresh frame)."""
        return draw(self.dash, self.clock, self.clock.t + dt, width, height, fresh=True)

    def burst(self, seconds: float, fps: int = 30, width: int = W, height: int = H):
        return burst(self.dash, self.clock, self.clock.t, seconds, fps, width, height)

    def key(self, *keys) -> None:
        for k in keys:
            self.dash.key(k)

    def click(self, lines: list, x: int, y: int, kind: str = "press") -> bool:
        return click(self.dash, lines, x, y, kind)


# ---------- the scenarios ----------
CHAT = "Add rate limiting to the orders API: 100 requests a minute per API key, a 429 with Retry-After past it, and tests."
E2E = "npx playwright test --project=chromium"
UNIT = "npx vitest run src/middleware"
TSC = "npx tsc --noEmit -p ."


def _opening(s: Sess) -> None:
    """The chat so far: the ask, the plan, the reads and the edits."""
    s.you(CHAT)
    s.say("I'll add a **token-bucket** limiter as Express middleware, keyed by API key, with an in-memory store "
          "for tests and Redis in production.")
    s.tool("Read", "export const middleware = [auth, json(), audit];", file_path=f"{s.cwd}/src/middleware/index.ts")
    s.tool("Grep", "src/app.ts:14: app.use(middleware)", pattern="app.use\\(", path="src")
    s.tool("Write", "File created", file_path=f"{s.cwd}/src/middleware/rate-limit.ts", content="export function rateLimit() {}")
    s.tool("Edit", "File updated", file_path=f"{s.cwd}/src/middleware/index.ts", old_string="audit]",
           new_string="audit, rateLimit({ perMinute: 100 })]")


def solo(w: World) -> dict:
    """The main session alone, its turn over: your turn."""
    s = w.session(title="Rate limiting for the orders API")
    with w.clock.at(T0 - 420):
        _opening(s)
        s.spend(18)
        s.tool("Bash", "Tests  42 passed (42)", command=UNIT, description="Run the middleware unit tests")
        s.say("Done: `rateLimit()` is wired in, 100 requests a minute per key, and the unit tests pass. "
              "Want me to add the Playwright gate next?")
        s.your_turn()
    s.context()
    w.rate()
    return {"main": s}


def pair(w: World) -> dict:
    """The main session working, and the first agent it just started."""
    s = w.session(title="Rate limiting for the orders API")
    with w.clock.at(T0 - 240):
        _opening(s)
        s.spend(12)
        s.say("I'll have an agent write the Redis store while I add the Playwright tests.")
    with w.clock.at(T0 - 30):
        redis = s.agent("Write the Redis store for the token bucket",
                        "Implement a Redis-backed TokenBucketStore (INCR + PEXPIRE, Lua for atomicity) with tests.")
        redis.say("Reading the store interface first.")
        redis.tool("Read", "export interface TokenBucketStore { take(key: string): Promise<Take> }",
                   file_path=f"{s.cwd}/src/middleware/store.ts")
    with w.clock.at(T0 - 8):
        redis.tool("Glob", "src/lib/redis.ts", pattern="src/**/redis*.ts")
        s.tool("Write", "File created", file_path=f"{s.cwd}/e2e/rate-limit.spec.ts", content="test.describe('rate limits')")
    s.context()
    w.rate()
    return {"main": s, "redis": redis}


def busy_deep(w: World) -> dict:
    """Everything at once: four agents, each with its own commands and monitors; gates with progress (one failed,
    one done, one queued), a question for you, a permission prompt, a compaction, an API error retry, cost,
    context and rate-limit data in the header."""
    s = w.session(title="Rate limiting for the orders API")
    h: dict = {"main": s}
    with w.clock.at(T0 - 1500):
        _opening(s)
        s.spend(60, grow=2400)
        s.compact("auto", pre=171_000, post=38_000)
        s.say("Context compacted; picking up with the Redis store and the gates.")
    with w.clock.at(T0 - 900):
        h["unit"] = s.bg("Run the middleware unit tests", UNIT).out(" RUN  v3.2.4 orders-api", " ✓ src/middleware/rate-limit.test.ts (18)")
        h["tsc"] = s.bg("Typecheck the API", TSC, cpu=71.0, rss_mb=640)
        h["redis"] = a = s.agent("Write the Redis store for the token bucket",
                                 "Implement a Redis-backed TokenBucketStore with atomic Lua and integration tests.",
                                 model=OPUS)
        a.say("Writing `RedisTokenBucketStore` with a Lua script so take() is atomic.")
        a.tool("Write", "File created", file_path=f"{s.cwd}/src/middleware/redis-store.ts", content="…")
        h["redis-it"] = a.bg("Run the Redis integration tests", "npx vitest run test/redis --reporter=dot", cpu=24.0)
        h["redis-it"].out(" RUN  v3.2.4", " ·····························")
    with w.clock.at(T0 - 600):
        h["review"] = r = s.agent("Review the rate-limit middleware", "Review src/middleware/rate-limit.ts for "
                                  "correctness, clock skew and header names.", model=SONNET)
        r.tool("Read", "…", file_path=f"{s.cwd}/src/middleware/rate-limit.ts")
        r.say("Two findings: `Retry-After` must be whole seconds, and the bucket refills per key, not per IP. Fixed both.")
        h["unit"].out(" Test Files  3 passed (3)", "      Tests  42 passed (42)").finish(0)
        h["tsc"].out("src/middleware/redis-store.ts(41,7): error TS2322: Type 'string | null' is not assignable to type 'number'.",
                     "src/middleware/rate-limit.ts(88,19): error TS2345: Argument of type 'Take' is not assignable.",
                     "Found 2 errors in 2 files.").finish(2)
    with w.clock.at(T0 - 420):
        h["docs"] = o = s.agent("Update the OpenAPI docs for 429", "Document the 429 response and Retry-After in "
                                "openapi.yaml for every orders endpoint.", model=HAIKU)
        o.tool("Read", "…", file_path=f"{s.cwd}/openapi.yaml")
        o.api_error("Overloaded (529)", 3, 10)
        o.fail("Overloaded (529) after 10 retries")
        r.handback("Reviewed: two fixes made (Retry-After seconds, per-key refill); no other issues.")
        a.say("Store written; the integration tests are running. I'll report when they finish.")   # waiting on its own work
    with w.clock.at(T0 - 300):
        w.eta(E2E, duration=430, total=120)
        h["e2e"] = s.bg("Run the Playwright e2e gate", E2E, cpu=86.0, rss_mb=1450)
        h["e2e"].playwright(120).tests(46, failed=(31,))
        h["load"] = L = s.agent("Load-test the limiter at 200 rps", "Run k6 against staging at 200 rps for 5 minutes "
                                "and report the 429 rate and p99.", model=SONNET)
        L.say("Starting k6 at 200 rps against staging; watching the API log for 429s.")
        h["k6"] = L.bg("k6 load test at 200 rps", "k6 run load/orders.js --vus 50 --duration 5m", cpu=55.0, rss_mb=180)
        h["k6"].out("  execution: local", "     script: load/orders.js", "running (1m12.0s), 50/50 VUs, 14211 complete iterations",
                    "  ✓ status is 200 or 429", "  http_req_duration..: avg=38ms p(99)=212ms")
        h["429s"] = L.monitor("Watch the 429 rate in the API log", "tail -F logs/api.log | grep --line-buffered ' 429 '")
        h["webkit"] = s.bg("Run e2e on webkit (queued on the test lock)", "npx playwright test --project=webkit").queue()
    with w.clock.at(T0 - 120):
        h["429s"].event("429 rate 4.1% · p99 212ms")
        h["deploy"] = s.monitor("Watch the staging deploy", "gh run watch --exit-status")
        h["deploy"].event("deploy #812 · build ✓ · migrate ✓ · rollout 2/4 pods")
        s.api_error("Overloaded (529)", 1, 10)
        s.say("The typecheck failed on two lines in the Redis store; I'll fix those once you choose the store default.")
    with w.clock.at(T0 - 40):
        h["429s"].event("429 rate 6.8% · p99 236ms")
        L.tool("Bash", "", command="kubectl -n staging scale deploy/orders-api --replicas=6", description="Scale staging up")
        L.permission("Bash")
        h["e2e"].tests(22, start=46)
    with w.clock.at(T0 - 12):
        s.ask("Which store should production use by default?", "Store",
              [("Redis (Recommended)", "shared across pods; needs REDIS_URL"),
               ("In-memory", "per pod; limits multiply with replicas")])
        s.event("PreCompact", trigger="auto")
        s.event("PostCompact", trigger="auto")
    s.context()
    w.rate(five=78.0)
    return h


MANY = [   # (project, state, branch, title)
    ("orders-api", "active", "feat/rate-limits", "Rate limiting for the orders API"),
    ("payments-web", "permission", "fix/3ds-redirect", "3-D Secure redirect loop"),
    ("checkout-ui", "asking", "feat/apple-pay", "Apple Pay button on checkout"),
    ("inventory-svc", "input", "main", "Nightly stock sync is slow"),
    ("docs-site", "idle", "docs/api-v2", "API v2 migration guide"),
    ("legacy-batch", "dead", "chore/cron-cleanup", "Retire the old CSV export cron"),
]


def many_sessions(w: World) -> dict:
    """Six sessions across the six states (active, active waiting on a permission, asking, your turn, idle, dead):
    the session picker (s), the live-sessions overview (m), ] [ ` switching and the waiting-on-you list (w)."""
    h: dict = {}
    ages = {"active": 4, "permission": 9, "asking": 15, "input": 6 * 60, "idle": 50 * 60, "dead": 3 * 3600}
    for project, state, branch, title in reversed(MANY):   # oldest first: mtimes order the list
        s = w.session(project, branch=branch, title=title, live=state != "dead")
        with w.clock.at(T0 - ages[state] - 300):
            s.you(f"Let's work on: {title.lower()}.")
            s.spend(8 + len(project) % 5)
        with w.clock.at(T0 - ages[state]):
            if state == "asking":
                s.ask("Show Apple Pay above or beside the card form?", "Layout",
                      [("Above (Recommended)", "first thing on mobile"), ("Beside", "desktop only")])
            elif state in ("input", "idle", "dead"):
                s.say("Done for now; over to you.")
                s.your_turn()
            else:
                s.tool("Bash", "", command="npm run build", description="Build the app")
                if state == "permission":
                    s.permission("Bash")
                if project == "orders-api":
                    h["e2e"] = s.bg("Run the Playwright e2e gate", E2E).playwright(120).tests(64)
                    s.agent("Write the Redis store for the token bucket", "Implement a Redis TokenBucketStore.").say(
                        "Writing the Lua script.")
                    s.agent("Load-test the limiter at 200 rps", "Run k6 at 200 rps.").say("Starting k6.")
                if project == "payments-web":
                    s.agent("Trace the 3-D Secure redirect", "Find why the 3DS return URL loops.").say("Reading the logs.")
        s.context()
        h[project] = s
    w.rate()
    h["main"] = h["orders-api"]
    return h


# ---------- swarm: the owner's level of detail ----------
# the live dashboard watching a session with 6–7 agents, every box full of timestamped steps, ctx gauges at 77–92 %,
# costs, same-file warnings, a recovered error, a failed command, an unread report, your turn, a compaction.
# The steps come from small vocabularies through a seeded generator, so the world is the same on every run.
SWARM_FILES = {   # short name -> path under the project
    "limit": "src/middleware/rate-limit.ts", "store": "src/middleware/redis-store.ts", "auth": "src/middleware/auth.ts",
    "redis": "src/lib/redis.ts", "orders": "src/routes/orders.ts", "config": "src/config.ts",
    "checkout": "e2e/checkout.spec.ts", "e2e-limit": "e2e/rate-limit.spec.ts", "openapi": "openapi.yaml",
    "ref": "docs/api/orders.md", "bench": "bench/limiter.bench.ts", "store-test": "test/redis/store.test.ts",
    "limit-test": "src/middleware/rate-limit.test.ts", "errors": "docs/api/errors.md", "pool": "src/lib/pool.ts",
}

# (description, model, prompt, edits, reads, bash descriptions, replies, ctx at the end, hidden replies for cost)
SWARM_AGENTS = [
    ("Rate limiter: token bucket", OPUS,
     "Implement the token-bucket limiter as Express middleware: per API key, 100 a minute, 429 with Retry-After.",
     ("limit", "limit-test", "config"), ("store", "orders", "auth", "limit-test", "errors"),
     ("Run the limiter unit tests", "Typecheck the middleware", "Show the failing assertion", "Rerun the boundary tests",
      "Grep for other app.use calls", "Check the Retry-After header in a curl"),
     ("The bucket refills per key now; adding a test for the minute boundary.",
      "Retry-After was in milliseconds; it must be whole seconds. Fixed.",
      "Two boundary tests were flaky because of the fake timer; pinned the clock.",
      "Health checks bypass the limiter; documented why in a comment.",
      "All 18 limiter tests pass. Next: the 429 body shape."), 0.82, 60),
    ("Review: auth middleware", SONNET,
     "Review src/middleware/auth.ts and the new limiter for ordering, error paths and header names.",
     ("auth", "limit"), ("auth", "limit", "orders", "config"),
     ("Diff the middleware chain", "Run the auth tests", "Search for req.user before auth", "List middleware order"),
     ("The limiter runs before auth, so anonymous traffic shares one bucket. Moving it after auth.",
      "Found an unhandled rejection in auth's token refresh; wrapped it.",
      "Header names are consistent now: X-RateLimit-Limit, -Remaining, -Reset.",
      "No other ordering issues in the chain."), 0.92, 25),
    ("E2E: checkout flow", SONNET,
     "Write Playwright tests for checkout under the rate limit: burst, 429 page, retry after the reset.",
     ("checkout", "e2e-limit"), ("checkout", "orders", "e2e-limit"),
     ("Run the checkout spec headed", "Run the e2e gate", "Show the trace for the flaky test", "List Playwright projects",
      "Rerun the failed test with retries"),
     ("The 429 page renders, but the retry button ignores Retry-After. Filing it in the spec.",
      "The burst test needed a fresh API key per worker; added a fixture.",
      "Checkout passes on chromium; running the full gate now.",
      "One flaky test: the toast closes before the assertion. Waiting for it explicitly."), 0.86, 30),
    ("Migrate: Redis client v5", OPUS,
     "Move src/lib/redis.ts and the store to redis v5: new connect API, typed commands, pooled clients.",
     ("redis", "store", "pool", "limit"), ("redis", "store", "pool", "store-test"),
     ("Install redis@5", "Run the store integration tests", "Typecheck after the upgrade", "Grep for createClient",
      "Start a local Redis", "Check the Lua script loads"),
     ("v5 returns numbers from INCR, not strings; the store's parse is gone.",
      "evalSha moved to client.evalSha with typed args; updated the store.",
      "The pool reconnects on ECONNRESET now; added a test.",
      "Integration tests pass against a local Redis 7.4."), 0.89, 55),
    ("Perf: limiter hot path", SONNET,
     "Benchmark the limiter's hot path and remove allocations; target p99 under 1 ms at 5k rps.",
     ("limit", "bench"), ("limit", "bench", "store"),
     ("Run the limiter benchmarks", "Profile take() with --cpu-prof", "Compare against the baseline",
      "Count allocations per request"),
     ("take() allocated a key string per call; cached the prefix. p99 0.8 ms.",
      "The Lua round trip dominates; batching won't help under 5k rps.",
      "Baseline 1.9 ms p99 → 0.8 ms. Benchmarks are running again to confirm."), 0.86, 20),
    ("Docs: API reference", HAIKU,
     "Document the 429 response, Retry-After and the X-RateLimit headers for every orders endpoint.",
     ("openapi", "ref", "errors"), ("openapi", "ref", "orders"),
     ("Lint the OpenAPI file", "Render the docs site"),
     ("Added the 429 response to all six orders endpoints.",
      "The errors page now explains Retry-After with an example."), 0.78, 10),
    ("Load test: 200 rps", SONNET,
     "Run k6 against staging at 200 rps for 5 minutes; report the 429 rate and p99.",
     ("bench",), ("bench", "config"),
     ("Run k6 at 200 rps", "Tail the staging API log", "Scale staging to 4 pods"),
     ("429s at 4.1 % with p99 212 ms at 200 rps.",
      "Rate climbs to 6.8 % after the scale-up; checking the shared bucket."), 0.83, 15),
]

SWARM_OUTPUT = {   # a bash description's result: a short, plausible tool output
    "test": "Test Files  4 passed (4)\n     Tests  38 passed (38)", "Typecheck": "", "Grep": "src/app.ts:14: app.use(middleware)",
    "Diff": " src/middleware/index.ts | 4 ++--", "List": "chromium\nwebkit", "Install": "added 1 package in 2s",
}


# a Workflow run's agents: (label, phase, prompt,
# edits, reads, bash descriptions, replies, ctx at the end, steps)
SWARM_WORKFLOW = ("verify-rate-limits", "Probe the limiter from two sides, fix what holds up, then re-run the gate",
                  ["Probe", "Fix", "Verify"])
SWARM_WORKFLOW_AGENTS = [
    ("probe:clock-skew", "Probe", "Try to break the limiter with clock skew between pods: a refill early or twice.",
     ("limit-test",), ("limit", "store", "redis", "limit-test"),
     ("Run the limiter unit tests", "Show the failing assertion", "Rerun the boundary tests"),
     ("Two pods a second apart both refill at the minute: no double refill, the store's Lua guards it.",
      "Skewing the clock 30 s back gives one early refill; adding a test for it."), 0.81, 30),
    ("probe:burst", "Probe", "Try to break the limiter with bursts: 500 requests in 100 ms on one key, then on many keys.",
     ("e2e-limit",), ("limit", "orders", "e2e-limit", "config"),
     ("Run the checkout spec headed", "Typecheck the middleware", "Check the Retry-After header in a curl"),
     ("A burst on one key stops at 100 with 429s and Retry-After; holds.",
      "Many keys at once: the pool runs dry at 400 keys. Writing it up."), 0.84, 28),
]
SWARM_ERRORS = {0: (30,), 2: (56,)}   # agent index -> step numbers that fail: the limiter's recovered long ago, e2e's fresh


def _swarm_output(desc: str) -> str:
    for k, v in SWARM_OUTPUT.items():
        if k.lower() in desc.lower():
            return v
    return "ok"


SWARM_SAID = (   # short replies about the file just touched ({f}); mixed with each agent's own notes
    "Reading {f} before changing it.", "{f} looks right; checking its callers next.", "Updated {f}; rerunning the tests.",
    "{f} had a stale import; removed it.", "Tests pass after the change to {f}.", "Small fix in {f}: an off-by-one in the window.",
    "Typecheck is clean again after {f}.", "Left a comment in {f} explaining the ordering.")


def _swarm_steps(rnd, n: int, edits, reads, bashes, replies) -> list[tuple]:
    """n steps for an agent: tool calls (Bash with a description, Read, Grep, Edit of its files) and short replies,
    about a quarter of them replies: the agent's own notes in turn, else a line about the file it last touched."""
    out, said, last = [], 0, edits[0]
    for k in range(n):
        r = rnd.random()
        if r < 0.26 and out and out[-1][0] != "say":
            if said < len(replies) and rnd.random() < 0.6:
                out.append(("say", replies[said])); said += 1
            else:
                out.append(("say", rnd.choice(SWARM_SAID).format(f=SWARM_FILES[last].rsplit("/", 1)[-1])))
        elif r < 0.52:
            out.append(("bash", rnd.choice(bashes)))
        elif r < 0.70:
            last = rnd.choice(reads)
            out.append(("read", last))
        elif r < 0.78:
            out.append(("grep", rnd.choice(("app.use\\(", "retryAfter", "createClient", "X-RateLimit", "take\\(", "429"))))
        else:
            last = rnd.choice(edits)
            out.append(("edit", last))
    return out


def _swarm_do(log: Log, cwd: str, step: tuple, error: bool = False) -> None:
    kind, what = step
    if kind == "say":
        log.say(what)
    elif kind == "bash":
        log.tool("Bash", "Error: exit code 1\n" + _swarm_output(what) if error else _swarm_output(what),
                 error=error, command=f"npm run {what.split()[0].lower()}", description=what)
    elif kind == "read":
        log.tool("Read", "…", file_path=f"{cwd}/{SWARM_FILES[what]}")
    elif kind == "grep":
        log.tool("Grep", "src/middleware/rate-limit.ts:41", pattern=what, path="src")
    else:
        log.tool("Edit", "File updated", file_path=f"{cwd}/{SWARM_FILES[what]}", old_string="…", new_string="…")


def swarm(w: World) -> dict:
    """The owner's level of detail: seven agents launched over the last ~25 minutes, each with 25–70 steps (tool calls
    and short replies) interleaved in time; several editing the same file; ctx 77–92 %; costs from $1 to tens of
    dollars; a Playwright gate with progress, a vitest watch, benchmarks and a monitor of their own; one agent
    waiting on its benchmarks, one reported (unread), one failed on an API error; an earlier error recovered and a
    fresh failed command; the main session with prompts, launches, messages, a compaction and your turn."""
    import random
    rnd = random.Random(20261201)
    s = w.session(title="Rate limiting for the orders API")
    s.context(window=200_000)
    h: dict = {"main": s}
    start = T0 - 1560
    with w.clock.at(start):
        _opening(s)
        s.aim(0.97, 170, line_window=200_000)
        s.spend(170, out_tokens=1200)                    # the morning's work: cost and a full context, then compacted
        s.compact("auto", pre=164_000, post=36_000)
        s.say("Context compacted; picking up with the agents.")
        s.aim(0.84, 33, line_window=200_000)
    # the agents' launch times and step counts
    plan = [(start + 60 + 75 * k, (64, 48, 58, 70, 40, 26, 30)[k]) for k in range(len(SWARM_AGENTS))]
    agents, events = [], []
    for k, (desc, model, prompt, edits, reads, bashes, replies, frac, hidden) in enumerate(SWARM_AGENTS):
        at, n = plan[k]
        with w.clock.at(at):
            s.say(f"Starting an agent: {desc}.")
            a = s.agent(desc, prompt, model=model)
        a.aim(frac, n + hidden + 2)
        with w.clock.at(at + 2):
            a.spend(hidden, out_tokens=700)
        agents.append(a)
        h[("limiter", "review", "e2e", "redis", "perf", "docs", "load")[k]] = a
        end = {4: T0 - 262, 5: T0 - 302, 6: T0 - 422}.get(k, T0 - 3 - 4 * k)   # perf waits, docs reported, load failed
        steps = _swarm_steps(rnd, n, edits, reads, bashes, replies)
        for e in SWARM_ERRORS.get(k, ()):                # the planned errors are Bash calls
            steps[e] = ("bash", bashes[0])
        span = end - (at + 5)
        for j, st in enumerate(steps):
            events.append((at + 5 + span * (j + 1) / n, k, j, st))
    # a Workflow run the main session launched: its two probes run, interleaved with the rest
    wrnd = random.Random(20261203)
    with w.clock.at(start + 640):
        s.say("Launching a workflow to probe the limiter while the agents work.")
        h["workflow"] = run = s.workflow(*SWARM_WORKFLOW)
    for k2, (label, phase, prompt, edits, reads, bashes, replies, frac, n) in enumerate(SWARM_WORKFLOW_AGENTS):
        at = start + 650 + 25 * k2
        with w.clock.at(at):
            a = run.agent(label, phase, prompt, model=SONNET)
        a.aim(frac, n + 14)
        with w.clock.at(at + 2):
            a.spend(12, out_tokens=700)
        if label == "probe:burst":   # a workflow agent's own background command: under it, as a subagent's is
            with w.clock.at(at + 4):
                h["burst"] = a.bg("Burst 500 requests on 400 keys", "npx autocannon -c 400 -a 500 localhost:3000/orders",
                                  cpu=64.0, rss_mb=220)
        h[label] = a
        agents.append(a)
        steps = _swarm_steps(wrnd, n, edits, reads, bashes, replies)
        span = (T0 - 8 - 5 * k2) - (at + 5)
        for j, st in enumerate(steps):
            events.append((at + 5 + span * (j + 1) / n, len(agents) - 1, j, st))
    # the main session's own steps between launches: prompts, messages to agents, checks
    mains = [("you", "Keep the store default configurable; Redis in production, memory in tests."),
             ("send", "Rate limiter: token bucket"), ("bash", "Check git status"), ("read", "config"),
             ("you", "Run the e2e gate once the checkout spec is in."), ("send", "E2E: checkout flow"),
             ("bash", "Run the full unit suite"), ("say", "The review moved the limiter after auth; rerunning the gate."),
             ("send", "Migrate: Redis client v5"), ("you", "What's the p99 at 200 rps?"), ("bash", "Show recent commits"),
             ("say", "Load test: 4.1 % 429s at p99 212 ms; the perf agent is shaving the hot path."),
             ("send", "Perf: limiter hot path"), ("read", "limit"), ("bash", "Typecheck the API"),
             ("say", "Docs reported; the load test died on an API error. I'll restart it after the migration.")]
    for j, st in enumerate(mains):
        events.append((start + 700 + j * 52, -1, j, st))
    lim, e2e, redis, perf, docs, load = (h[x] for x in ("limiter", "e2e", "redis", "perf", "docs", "load"))

    def vitest():
        h["vitest"] = lim.bg("Watch the limiter unit tests", "npx vitest --watch src/middleware", cpu=22.0, rss_mb=260)
        h["vitest"].out(" RUN  v3.2.4 orders-api", " ✓ src/middleware/rate-limit.test.ts (18)", " Test Files  1 passed (1)",
                        "      Tests  18 passed (18)", " Waiting for file changes...")

    def gate():
        w.eta(E2E, duration=430, total=120)
        h["gate"] = e2e.bg("Run the Playwright e2e gate", E2E, cpu=86.0, rss_mb=1450)
        h["gate"].playwright(120).tests(48, failed=(31,), spec="checkout.spec.ts")

    def redis_log():
        h["redis-log"] = redis.monitor("Watch Redis for errors", "tail -F logs/redis.log | grep --line-buffered -i error")

    def bench():
        h["bench"] = perf.bg("Run the limiter benchmarks", "npx vitest bench bench/limiter.bench.ts", cpu=97.0, rss_mb=410)
        h["bench"].out(" BENCH  limiter", " ✓ take() hot path   1,204,331 ops/sec  p99 0.81ms",
                       " ✓ take() cold key    412,880 ops/sec  p99 2.10ms")

    def deploy():
        h["deploy"] = s.monitor("Watch the staging deploy", "gh run watch --exit-status")
        h["deploy"].event("deploy #812 · build ✓ · migrate ✓ · rollout 3/4 pods")

    acts = [(T0 - 610, vitest), (T0 - 600, gate), (T0 - 590, redis_log),
            (T0 - 255, bench), (T0 - 250, lambda: perf.say("Benchmarks are running to confirm the 0.8 ms p99; "
                                                           "I'll report when they finish.")),
            (T0 - 240, lambda: h["redis-log"].event("ERR READONLY You can't write against a read only replica")),
            (T0 - 300, lambda: docs.handback("Documented 429, Retry-After and X-RateLimit-* on all six orders "
                                             "endpoints; the errors page is updated.")),
            (T0 - 420, lambda: (load.api_error("Overloaded (529)", 10, 10), load.fail("Overloaded (529) after 10 retries"))),
            (T0 - 90, lambda: h["gate"].tests(26, start=48, spec="checkout.spec.ts")),
            (T0 - 88, lambda: h["redis-log"].event("reconnected · pool 8/8")),
            (T0 - 80, deploy),
            (T0 - 40, lambda: (s.say("Six agents are on it: limiter, review, e2e, Redis v5, perf and load; docs is "
                                     "done. I'll merge once the gate passes."), s.your_turn())),
            (T0 - 30, lambda: s.event("SubagentStop", agent_id=docs.agent_id,       # after main's last reply: unread
                                      agent_transcript_path=str(docs.path)))]
    events += [(t, 99, j, fn) for j, (t, fn) in enumerate(acts)]
    events.sort(key=lambda e: (e[0], e[1], e[2]))
    for t, k, j, st in events:
        with w.clock.at(t):
            if callable(st):
                st()
                continue
            log = s if k < 0 else agents[k]
            if st[0] == "you":
                log.you(st[1])
            elif st[0] == "send":
                log.tool("SendMessage", "Message queued for delivery.", to=st[1], message="Status, and anything blocking?")
            else:
                _swarm_do(log, s.cwd, st, error=j in SWARM_ERRORS.get(k, ()))
    # other sessions on the machine: one
    # asking a question raises the header's "also waiting on you: session … (s to switch)"; one with your turn; two
    # dead ones for the session list's d (Dead sessions: show / hide)
    others = [("checkout-ui", "asking", "feat/apple-pay", "Apple Pay button on checkout", 20),
              ("docs-site", "input", "main", "API reference for rate limits", 8 * 60),
              ("billing-jobs", "dead", "fix/retry-storm", "Retry storm in the invoice job", 3 * 3600),
              ("orders-api-spike", "dead", "spike/leaky-bucket", "Leaky bucket spike", 26 * 3600)]
    for project, state, branch, title, age in reversed(others):
        o = w.session(project, branch=branch, title=title, live=state != "dead")
        with w.clock.at(T0 - age - 240):
            o.you(f"Let's work on: {title.lower()}.")
            o.spend(6 + len(project) % 5)
        with w.clock.at(T0 - age):
            if state == "asking":
                o.ask("Show Apple Pay above or beside the card form?", "Layout",
                      [("Above (Recommended)", "first thing on mobile"), ("Beside", "desktop only")])
            else:
                o.say("Done for now; over to you.")
                o.your_turn()
        o.context()
        h[project] = o
    w.rate(five=64.0, seven=31.0)
    return h


SCENARIOS = {"solo": solo, "pair": pair, "busy-deep": busy_deep, "many-sessions": many_sessions, "swarm": swarm}


@contextlib.contextmanager
def open_scenario(name: str, theme: str = "neon", view: str = "grid", icons: str | None = None,
                  root: str | Path | None = None, **opts):
    """Build a scenario's world, patch the dashboard onto it and open the dashboard on its main session."""
    w = World(root)
    try:
        with patched(w):
            h = SCENARIOS[name](w)
            yield Scene(w, h["main"], dashboard(h["main"], theme, view, icons, **opts), h)
    finally:
        w.close()


if __name__ == "__main__":   # a quick look: python3 demo/stage.py busy-deep [theme] [width] [height]
    name = sys.argv[1] if len(sys.argv) > 1 else "busy-deep"
    with open_scenario(name, *(sys.argv[2:3] or ["neon"])) as sc:
        wdt = int(sys.argv[3]) if len(sys.argv) > 3 else W
        hgt = int(sys.argv[4]) if len(sys.argv) > 4 else H
        sc.draw(fresh=True, width=wdt, height=hgt)
        lines, _ = sc.refresh(1, wdt, hgt)
        print(plain(lines))
