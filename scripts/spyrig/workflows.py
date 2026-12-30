"""Workflow runs (Claude Code's Workflow tool): what a session's runs are, their phases, agents and results.

Standard library only, no drawing: the dashboard turns a Run into a box (a node in the tree under the main session)
and its agents into child boxes, as it does for subagents and background commands.

Where Claude Code keeps a run (one session; <session dir> is ~/.claude/projects/<project>/<session id>/):
  <tmp>/claude-<uid>/<project>/<session id>/tasks/w<id>.output
        one per run (its task id, e.g. ww47yhcon). Empty while the run goes on; at the end a JSON object: summary,
        agentCount, logs, result, workflowProgress (workflow_phase and workflow_agent records: label, phaseTitle,
        agentId, state, model, tokens, toolCalls, durationMs, lastToolName, lastToolSummary, promptPreview,
        resultPreview, ...), totalTokens, totalToolCalls.
  <session dir>/subagents/workflows/wf_<run>/
        journal.jsonl: {"type":"launched"} once, then {"type":"started", agentId, label, phase, key} as each agent
        starts and {"type":"result", agentId, key, result, toolsUsed, ...} as it finishes (other kinds are counted
        and otherwise ignored); agent-<id>.jsonl, each agent's transcript (a subagent transcript's format) and
        agent-<id>.meta.json ({"agentType": "workflow-subagent", "description": <label>, "workflowPhase", "model"}).
  <session dir>/workflows/wf_<run>.json
        written when the run ends: runId, taskId, workflowName, summary, status (completed, ...), phases, result,
        logs, workflowProgress, totalTokens, totalToolCalls, startTime, durationMs.
  <session dir>/workflows/scripts/<name>-wf_<run>.js
        the script, written at launch: its `meta` (name, description, phases) before the first agent starts.

Which task id is which run (the mapping rule), first that answers:
  1. the run's end file (workflows/wf_<run>.json) names both: taskId and runId;
  2. the Workflow call's result in a transcript the dashboard reads (toolUseResult {taskId, runId}, or its text
     "Task ID: w…" and "Transcript dir: …/wf_…"), passed in as `launches`;
  3. a finished w*.output whose workflow_agent records name agent ids that only one unmatched run's journal started;
  4. an empty w*.output (its mtime is its creation: the launch) written within LAUNCH_SLACK seconds of an unmatched
     run's script file (also written at launch), each the other's nearest (a tie matches neither).
Rules 1 and 2 are sure: they replace a guess of rules 3 and 4 (which then frees that guess's task id). A task id a
launch names with its run is never guessed for another run. An end file or w*.output over OUTPUT_CAP is not parsed;
it still says the run ended, and an end file's task id and status are scanned for (_too_big).
A task id none of these match is shown on its own (from the w*.output and the launch: its name, summary and,
once finished, its result); a run dir no task id matches is shown without one.

Polling is cheap: each refresh lists the runs folder and stats each journal, reading only what was appended (a
partial last line waits for the rest); a w*.output, an end file or a script is read again only when its size or
mtime changed; agents' transcripts are read by the dashboard's own incremental Transcript."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from spyrig.codes import json_line

LAUNCH_SLACK = 5.0          # seconds between an empty w*.output and its run's script file (rule 4)
OUTPUT_CAP = 8 * 1024 * 1024   # a finished w*.output or end file larger than this is not parsed
SCRIPT_HEAD = 16 * 1024     # bytes of a script read for its meta

# a run's end status -> the box's state (anything else: by its words, else done)
STATUS_STATE = {"completed": "done", "complete": "done", "done": "done", "success": "done", "succeeded": "done",
                "failed": "failed", "error": "failed", "errored": "failed",
                "killed": "stopped", "stopped": "stopped", "cancelled": "stopped", "canceled": "stopped",
                "aborted": "stopped", "interrupted": "stopped"}
# an agent record's state in workflowProgress -> the agent box's state
AGENT_STATE = {"done": "reported", "completed": "reported", "failed": "failed", "error": "failed",
               "killed": "stopped", "stopped": "stopped", "cancelled": "stopped", "canceled": "stopped"}

_Q = r"""(['"`])((?:\\.|(?!\1).)*)\1"""
META_NAME = re.compile(r"\bname\s*:\s*" + _Q, re.S)
META_DESC = re.compile(r"\bdescription\s*:\s*" + _Q, re.S)
META_TITLE = re.compile(r"\btitle\s*:\s*" + _Q, re.S)
LAUNCH_TASK = re.compile(r"Task ID: (w\w+)")
LAUNCH_RUN = re.compile(r"Transcript dir: \S*?(wf_[\w-]+)")
LAUNCH_SUMMARY = re.compile(r"(?m)^Summary: (.+)$")


def state_of(status) -> str | None:
    """A run's end status as a box state: done, failed or stopped; None for no status."""
    if not isinstance(status, str) or not status.strip():
        return None
    s = status.strip().lower()
    if s in STATUS_STATE:
        return STATUS_STATE[s]
    if "fail" in s or "error" in s:
        return "failed"
    if any(w in s for w in ("kill", "stop", "cancel", "abort")):
        return "stopped"
    return "done"


def text_of(v) -> str:
    """A result as text: a string as it is, anything else as indented JSON."""
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    try:
        return json.dumps(v, indent=2, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(v)


def readable(v) -> str:
    """A result as a person reads it: a string as it is; an object key by key, a string value's own lines kept (not
    JSON's escaped \\n), anything else as compact JSON (indented when long); a list of strings or of records item by
    item."""
    if isinstance(v, dict):
        out = []
        for k, x in v.items():
            if isinstance(x, str) and "\n" in x.strip():
                out += [f"{k}:", *x.strip("\n").splitlines(), ""]
            elif isinstance(x, str):
                out.append(f"{k}: {x}")
            else:
                body = readable(x)
                out += [f"{k}: {body}"] if "\n" not in body else [f"{k}:", *body.splitlines(), ""]
        return "\n".join(out).strip("\n")
    if isinstance(v, list) and v and all(isinstance(x, str) for x in v):
        return "\n".join(f"- {x}" for x in v)
    if isinstance(v, list) and v and all(isinstance(x, (dict, list)) for x in v):
        return "\n\n".join(readable(x) for x in v)   # a list of records: each read the same way, a blank line between
    if v is None or isinstance(v, str):
        return text_of(v)
    try:
        flat = json.dumps(v, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(v)
    return flat if len(flat) <= 160 else text_of(v)


def launch_of(result: dict | None, text: str) -> dict | None:
    """A Workflow call's launch, from its tool_result: {task, run, name, summary}; None when it is not one.
    toolUseResult (Claude Code's own record) first, else the result's text."""
    if isinstance(result, dict) and isinstance(result.get("taskId"), str) and (
            result.get("taskType") == "local_workflow" or isinstance(result.get("runId"), str)):
        return {"task": result["taskId"], "run": str(result.get("runId") or ""),
                "name": str(result.get("workflowName") or ""), "summary": str(result.get("summary") or "")}
    if isinstance(text, str) and "Workflow launched" in text and (mt := LAUNCH_TASK.search(text)):
        mr, ms = LAUNCH_RUN.search(text), LAUNCH_SUMMARY.search(text)
        return {"task": mt.group(1), "run": mr.group(1) if mr else "", "name": "",
                "summary": ms.group(1).strip() if ms else ""}
    return None


END_TASK = re.compile(rb'"taskId"\s*:\s*"(w\w+)"')
END_STATUS = re.compile(rb'"status"\s*:\s*"([\w -]{1,40})"(\s*,\s*"startTime")?')   # the top level's: before startTime
SCAN_CAP = 64 * 1024 * 1024   # bytes of an oversized end file scanned for its status


def _too_big(path: Path, size: int, end_file: bool) -> dict:
    """What an end file or finished w*.output over OUTPUT_CAP still says without parsing it: that the run ended (a
    w*.output is written only at the end), and an end file's task id (near its head) and status (scanned for, in
    chunks: it follows the result, which can be any size)."""
    out: dict = {"oversized": size}
    if not end_file:
        return out
    try:
        with path.open("rb") as f:
            head = f.read(64 * 1024)
            if m := END_TASK.search(head):
                out["taskId"] = m.group(1).decode()
            f.seek(0)
            prev, read, sure, last = b"", 0, None, None
            while read < SCAN_CAP and sure is None and (chunk := f.read(1024 * 1024)):
                read += len(chunk)
                for hit in END_STATUS.finditer(prev + chunk):
                    last = hit.group(1).decode()
                    if hit.group(2):   # Claude Code writes status, then startTime: that one is the run's
                        sure = last
                        break
                prev = chunk[-256:]
            if sure or last:
                out["status"] = sure or last
    except OSError:
        pass
    return out


def _read_json(path: Path, size: int, end_file: bool = False) -> dict | None:
    if size <= 0:
        return None
    if size > OUTPUT_CAP:
        return _too_big(path, size, end_file)
    try:
        data = json_line(path.read_bytes())
    except (OSError, ValueError):
        return None   # missing, or caught half written: read again when it changes
    return data if isinstance(data, dict) else None


def _sig(path: Path) -> tuple | None:
    try:
        st = path.stat()
    except OSError:
        return None
    return (st.st_size, st.st_mtime)


class Journal:
    """A run's journal.jsonl, read incrementally: the agents it started (in order) and the results it logged."""

    def __init__(self, path: Path):
        self.path, self.offset, self.buf = path, 0, b""
        self.reset()

    def reset(self) -> None:
        self.offset, self.buf = 0, b""
        self.launched = False
        self.agents: dict[str, dict] = {}   # agent id -> {label, phase, key, parent, result, failed, tools}
        self.kinds: dict[str, int] = {}     # every line kind read, with its count (unknown ones are only counted)

    def poll(self) -> bool:
        """Read what was appended; True when something was."""
        try:
            size = self.path.stat().st_size
        except OSError:
            return False   # no journal yet (or gone)
        if size < self.offset:   # rewritten: read it again
            self.reset()
        if size == self.offset:
            return False
        with self.path.open("rb") as f:
            f.seek(self.offset)
            chunk = f.read(size - self.offset)
        self.offset += len(chunk)
        lines = (self.buf + chunk).split(b"\n")
        self.buf = lines.pop()   # a partial last line: completed by the next read
        for raw in lines:
            try:
                o = json_line(raw)
            except ValueError:
                continue
            if isinstance(o, dict):
                self.line(o)
        return True

    def line(self, o: dict) -> None:
        kind = str(o.get("type") or "")
        self.kinds[kind] = self.kinds.get(kind, 0) + 1
        if kind == "launched":
            self.launched = True
            return
        aid = o.get("agentId")
        if not isinstance(aid, str) or not aid:
            return
        rec = self.agents.setdefault(aid, {"label": "", "phase": "", "key": "", "parent": "", "result": None,
                                           "failed": False, "tools": []})
        if kind == "started":
            for k in ("label", "phase", "key"):
                if isinstance(o.get(k), str) and o[k]:
                    rec[k] = o[k]
            # a nested workflow()'s agent naming the agent that started it (not seen yet; kept if it ever is)
            parent = o.get("parentAgentId") or o.get("parentId")
            if isinstance(parent, str) and parent != aid:
                rec["parent"] = parent
        elif kind == "result":
            rec["result"] = readable(o.get("result"))
            rec["failed"] = bool(o.get("error")) or o.get("isError") is True or o.get("is_error") is True
            if o.get("error") and not rec["result"]:
                rec["result"] = text_of(o.get("error"))
            if isinstance(o.get("toolsUsed"), list):
                rec["tools"] = [str(t) for t in o["toolsUsed"]]
        elif kind in ("error", "failed"):
            rec["failed"] = True
            rec["result"] = text_of(o.get("error") or o.get("message") or o.get("result")) or kind


def progress(data: dict | None) -> tuple[list[str], dict[str, dict]]:
    """(the phase titles, agent id -> its workflow_agent record) of an end file or a finished w*.output."""
    phases, agents = [], {}
    recs = data.get("workflowProgress") if isinstance(data, dict) else None
    for r in recs if isinstance(recs, list) else []:
        if not isinstance(r, dict):
            continue
        if r.get("type") == "workflow_phase" and isinstance(r.get("title"), str):
            phases.append(r["title"])
        elif r.get("type") == "workflow_agent" and isinstance(r.get("agentId"), str):
            agents[r["agentId"]] = r
    if not phases and isinstance(data, dict) and isinstance(data.get("phases"), list):
        phases = [p["title"] for p in data["phases"] if isinstance(p, dict) and isinstance(p.get("title"), str)]
    return phases, agents


def script_meta(text: str) -> dict:
    """{name, description, phases} from a workflow script's `export const meta = {...}` (what is found)."""
    at = text.find("meta")
    if at < 0:
        return {}
    end = text.find("\n}", at)
    block = text[at:end if end > 0 else len(text)]
    out: dict = {}
    if m := META_NAME.search(block):
        out["name"] = m.group(2)
    if m := META_DESC.search(block):
        out["description"] = m.group(2)
    ph = block.find("phases")
    if ph >= 0:
        out["phases"] = [m.group(2) for m in META_TITLE.finditer(block, ph)]
    return out


class Run:
    """One run: its folder, journal, agents' meta, its script's meta and, once it ended, its end file."""

    def __init__(self, run_id: str, folder: Path, sess_dir: Path):
        self.id, self.dir, self.sess_dir = run_id, folder, sess_dir
        self.journal = Journal(folder / "journal.jsonl")
        self.metas: dict[str, dict] = {}   # agent id -> its meta.json
        self.final: dict | None = None     # workflows/wf_<run>.json, once the run ended
        self._final_sig = None
        self.output: dict | None = None    # its finished tasks/w*.output (when the task id is known)
        self.task_id: str | None = None
        self.task_how = ""                 # which rule gave it: end, launch (sure), agents or time (a guess)
        self.launch: dict = {}             # the Workflow call's launch {task, run, name, summary}, when read
        self.script: dict = {}             # the script's meta {name, description, phases}
        self.script_path: Path | None = None
        self.launched_at = 0.0             # the script file's mtime: when the run was launched (rule 4, its start)

    def poll(self) -> None:
        self.journal.poll()
        for aid in self.journal.agents:
            if not self.metas.get(aid):   # read once; one not written yet is tried again
                try:
                    m = json_line((self.dir / f"agent-{aid}.meta.json").read_bytes())
                except (OSError, ValueError):
                    m = {}
                self.metas[aid] = m if isinstance(m, dict) else {}
        if self.final is None or not self.final.get("status"):
            p = self.sess_dir / "workflows" / f"{self.id}.json"
            sig = _sig(p)
            if sig is not None and sig != self._final_sig:
                self._final_sig = sig
                self.final = _read_json(p, sig[0], end_file=True) or self.final

    def find_script(self, names: list[str]) -> None:
        """The script file among the scripts folder's names: its meta and mtime (read once)."""
        if self.script_path is not None:
            return
        tail = f"-{self.id}.js"
        for n in names:
            if n.endswith(tail):
                self.script_path = self.sess_dir / "workflows" / "scripts" / n
                try:
                    self.launched_at = self.script_path.stat().st_mtime
                    with self.script_path.open("rb") as f:
                        self.script = script_meta(f.read(SCRIPT_HEAD).decode("utf-8", "replace"))
                except OSError:
                    pass
                if not self.script.get("name"):
                    self.script["name"] = n[: -len(tail)]
                return

    # ---------- what the dashboard shows ----------
    def ended(self) -> dict | None:
        """The end record: the end file, else the finished w*.output."""
        return self.final or self.output

    def name(self) -> str:
        for v in ((self.final or {}).get("workflowName"), self.launch.get("name"), self.script.get("name")):
            if isinstance(v, str) and v.strip():
                return v.strip()
        return self.task_id or self.id

    def summary(self) -> str:
        for v in ((self.final or {}).get("summary"), (self.output or {}).get("summary"), self.launch.get("summary"),
                  self.script.get("description")):
            if isinstance(v, str) and v.strip():
                return v.strip()
        return ""

    def phases(self) -> list[str]:
        """Every phase in order: the script's (or the end record's), then any the journal started that they lack."""
        out = list(self.script.get("phases") or []) or progress(self.ended())[0]
        for rec in self.journal.agents.values():
            if rec["phase"] and rec["phase"] not in out:
                out.append(rec["phase"])
        return out

    def agent_records(self) -> dict[str, dict]:
        """agent id -> its workflow_agent record in the end record (tokens, toolCalls, state, ...), when ended."""
        return progress(self.ended())[1]

    def outcome(self, notified: str | None) -> str | None:
        """done, failed or stopped once the run ended (its end file's status, else the notice the session got, else a
        finished w*.output: done, failed when an agent failed); None while it runs."""
        if (st := state_of((self.final or {}).get("status"))) is not None:
            return st
        if (st := state_of(notified)) is not None:
            return st
        if self.ended() is not None:
            recs = self.agent_records().values()
            return "failed" if any(AGENT_STATE.get(str(r.get("state"))) == "failed" for r in recs) else "done"
        return None

    def result_text(self) -> str:
        e = self.ended() or {}
        if e.get("oversized") and "result" not in e:
            return f"(not read: its end record is {e['oversized'] // (1024 * 1024)} MB)"
        return readable(e.get("result"))

    def logs(self) -> list[str]:
        e = self.ended() or {}
        return [text_of(x) for x in e.get("logs") or []] if isinstance(e.get("logs"), list) else []

    def total_tokens(self) -> int | None:
        v = (self.ended() or {}).get("totalTokens")
        return v if isinstance(v, int) and not isinstance(v, bool) else None


class Workflows:
    """A session's workflow runs: its runs folder and its tasks/w*.output files, mapped to each other."""

    def __init__(self, sess_dir: Path, tasks: Path):
        self.sess_dir, self.tasks = sess_dir, tasks
        self.runs: dict[str, Run] = {}
        self.outputs: dict[str, dict] = {}   # task id -> {path, sig, data (a finished one's JSON, else None)}
        self.launches: dict[str, dict] = {}  # task id -> its launch, as last passed in
        self._scripts: tuple = (None, [])    # (the scripts folder's mtime, its names)

    def poll(self, launches: dict[str, dict] | None = None) -> None:
        self.launches = dict(launches or {})
        root = self.sess_dir / "subagents" / "workflows"
        try:
            names = sorted(n for n in os.listdir(root) if n.startswith("wf_"))
        except OSError:
            names = []   # no run yet (or the folder went away while it was listed)
        for n in names:
            if n not in self.runs:
                self.runs[n] = Run(n, root / n, self.sess_dir)
        for r in self.runs.values():
            r.poll()
        try:
            outs = sorted(p for p in self.tasks.glob("w*.output"))
        except OSError:
            outs = []
        for p in outs:
            tid = p.name[: -len(".output")]
            sig = _sig(p)
            o = self.outputs.setdefault(tid, {"path": p, "sig": None, "data": None})
            if sig is not None and sig != o["sig"]:
                o["sig"] = sig
                o["data"] = _read_json(p, sig[0])
        self.match()

    def script_names(self) -> list[str]:
        folder = self.sess_dir / "workflows" / "scripts"
        sig = _sig(folder)
        if sig != self._scripts[0]:
            try:
                names = sorted(os.listdir(folder))
            except OSError:
                names = []
            self._scripts = (sig, names)
        return self._scripts[1]

    def match(self) -> None:
        """Give each run its task id by the mapping rule (see the module notes), and its launch and finished output.
        Rules 1 and 2 are sure and replace an earlier guess (rules 3 and 4); a guess is one-to-one or not made."""
        runs = list(self.runs.values())
        if any(r.script_path is None for r in runs):
            names = self.script_names()
            for r in runs:
                r.find_script(names)
        def give(r: Run, tid: str, how: str) -> None:
            for o in runs:   # a guess that gave this task id to another run is undone
                if o is not r and o.task_id == tid:
                    o.task_id, o.task_how = None, ""
            r.task_id, r.task_how = tid, how
        for r in runs:   # rule 1: the end file
            tid = (r.final or {}).get("taskId")
            if isinstance(tid, str) and tid and (r.task_id, r.task_how) != (tid, "end"):
                give(r, tid, "end")
        sure = lambda: {r.task_id for r in runs if r.task_how in ("end", "launch")}
        for tid, launch in self.launches.items():   # rule 2: the Workflow call's result
            r = self.runs.get(launch.get("run") or "")
            if r is not None and r.task_how != "end" and r.task_id != tid and tid not in sure():
                give(r, tid, "launch")
        named = {tid for tid, l in self.launches.items() if l.get("run")}   # a launch says which run: not guessed
        free = lambda: [r for r in runs if r.task_id is None]
        for tid, o in self.outputs.items():   # rule 3: a finished output's agent ids
            if tid in self.taken() or tid in named or not o["data"]:
                continue
            ids = set(progress(o["data"])[1])
            cands = [r for r in free() if ids & set(r.journal.agents)]
            if len(cands) == 1:
                give(cands[0], tid, "agents")
        while True:   # rule 4: an empty output written at the launch, nearest to one run's script and it to it alone
            outs = {tid: o["sig"][1] for tid, o in self.outputs.items()
                    if tid not in self.taken() and tid not in named and o["sig"] is not None and o["sig"][0] == 0}
            pairs = [(abs(r.launched_at - at), tid, r) for r in free() if r.launched_at
                     for tid, at in outs.items() if abs(r.launched_at - at) <= LAUNCH_SLACK]
            made = False
            for gap, tid, r in pairs:
                if all(g > gap for g, t, x in pairs if (t == tid) != (x is r)):   # nearer than its every rival
                    give(r, tid, "time")
                    made = True
                    break
            if not made:
                break
        for r in runs:
            if r.task_id is not None:
                r.launch = self.launches.get(r.task_id) or (r.launch if r.launch.get("task") == r.task_id else {})
                o = self.outputs.get(r.task_id)
                r.output = o["data"] if o is not None else None
            else:
                r.launch, r.output = {}, None

    def taken(self) -> set[str]:
        return {r.task_id for r in self.runs.values() if r.task_id}

    def orphans(self) -> list[str]:
        """Task ids (w*.output files, or launches read in a transcript) with no run folder matched."""
        taken = self.taken()
        ids = set(self.outputs) | {t for t, l in self.launches.items() if not l.get("run") or l["run"] not in self.runs}
        return sorted(t for t in ids if t not in taken)
