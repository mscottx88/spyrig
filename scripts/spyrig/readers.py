"""Reading transcripts and logs: Transcript and its patterns, the tool lines (tool_detail, describe), LogTail, FileView."""
from __future__ import annotations

import html, json, os, re, shlex
from pathlib import Path
from spyrig import workflows as wf
from spyrig import common
from spyrig.codes import no_codes, json_line
from spyrig.common import local_hms, READ_BLOCK, clip, tilde, one_line, _number, ASK_TOOL, epoch
from spyrig.theme import FINISHED, MD, icon
from spyrig.usage import compact


# A Bash call's result naming its background task: launched with run_in_background, or a foreground call Claude
# Code moved to the background ("Command was moved to the background (ID: x) after running for 180s", "... did not
# complete within its 120s timeout and was moved to the background (ID: x)").
# The harness writes it as a line of its own that starts with "Command" (after any partial output): a command whose
# output only shows the sentence (a test fixture printed, a grep of a transcript) does not start a task.
BG_ID = re.compile(r"(?m)^Command (?:running in background with ID: |(?:did not complete within its \w+ timeout and )?"
                   r"was moved to the background \(ID: )(\w+)")
MON_ID = re.compile(r"(?m)^Monitor started \(task (\w+)")
BG_OUT = re.compile(r"Output is being written to: (\S+?)\.?(?:\s|$)")
EXPIRES = re.compile(r"expires in (\d+)\s*(s|m|h)", re.I)
NOTE_BLOCK = re.compile(r"<task-notification>(.*?)(?:</task-notification>|$)", re.S)
NOTE_TAG = {k: re.compile(rf"<{k}>(.*?)</{k}>", re.S) for k in ("task-id", "status", "summary", "event")}
STOPPED = re.compile(r"Successfully stopped task: (\w+)")   # a TaskStop call's result
PARKED = "is waiting on its own background work"           # an agent's notice: turn ended, its own work still runs
EXPIRED = "[Monitor expired"                                 # a monitor's last event (it carries no <status>)


def notifications(text: str) -> list[dict]:
    """Each <task-notification> in a message: {id, status, summary, event} (the tags it has). One block at a time,
    so a monitor event (no <status>) never takes the status of the notice after it."""
    if "<task-id>" not in text:
        return []
    blocks = NOTE_BLOCK.findall(text) or [text]
    out = []
    for b in blocks:
        n = {k: m.group(1).strip() for k, rx in NOTE_TAG.items() if (m := rx.search(b))}
        if re.fullmatch(r"\w+", n.get("task-id", "")):
            n["id"] = n.pop("task-id")
            out.append(n)
    return out
PW_TOTAL = re.compile(r"Running (\d+) tests? using")
PW_DONE = re.compile(r"^\s+(✓|✘|×|-)\s+\d+ ")
PW_FAIL = re.compile(r"^\s+(✘|×)\s+\d+ ")
EXIT = re.compile(r"^EXIT=(\d+)")
HARNESS_EXIT = re.compile(r"^\[exited with code (\d+)\]")


def aged_out(state: str, age: float, stale: float) -> bool:
    """A command that ended, failed or died (killed: no end marker, nothing writing), or a workflow run that ended
    (stopped too), hides after `stale` seconds."""
    return state in ("done", "failed", "dead", "stopped") and age > stale


TITLE_ENTRIES = (("custom-title", "customTitle"), ("ai-title", "aiTitle"), ("summary", "summary"))   # by precedence


class Transcript:
    """Incrementally parsed JSONL transcript: steps, background-task titles, notifications."""
    keep = 300   # steps kept (a box's view); the e viewer reads the whole file with a larger one (VIEW_KEEP)
    skip_blobs = True   # request blobs without a task notification are not parsed (a test turns it off to compare)

    def __init__(self, path: Path, tail_bytes: int | None = None):
        """tail_bytes: start that far from the end (an ended session's history, read quickly)."""
        self.path, self.offset, self.buf = path, 0, b""
        self.skip_partial = False
        if tail_bytes:
            try:
                size = path.stat().st_size
            except OSError:
                size = 0
            if size > tail_bytes:
                self.offset, self.skip_partial = size - tail_bytes, True
        self.steps: list[list] = []   # [time, kind, one-line text, full detail] kind: tool|say
        self.dropped = 0              # steps trimmed off the front so far (zoom anchors its cursor by it)
        self.by_tool_id: dict[str, list] = {}   # tool_use id -> its step, to attach the result
        self.pending_bg: dict[str, tuple[str, str, str]] = {}  # tool_use_id -> (tool, desc, command): every Bash/Monitor call
        self.pending_fg: set[str] = set()                      # those not launched in the background (Claude Code may move them there)
        self.bg: dict[str, tuple[str, str, str]] = {}          # task id -> (tool, desc, command)
        self.status: dict[str, str] = {}                       # task id -> notified status ("waiting": an agent parked)
        self.ended: dict[str, float] = {}                      # task id -> epoch its end was notified
        self.events: dict[str, list] = {}                      # monitor task id -> [(epoch, event text)], newest last
        self.last_event: dict[str, float] = {}                 # monitor task id -> epoch of its newest event
        self.seen_notes: dict[int, None] = {}                  # notices read already (a request blob repeats them)
        self.last_role = ""
        self.last_ts = ""
        self.first_at = 0.0   # epoch of the first timestamped entry read: when an agent started (its file's ctime moves on every write)
        self.asking: dict | None = None   # an unanswered AskUserQuestion: {id, ts, questions}
        self.seen_tools: set[str] = set()   # tool_use ids already shown
        self.bg_meta: dict[str, dict] = {}   # task id -> {ts: launched (epoch), out: output file, expires: epoch}
        self.workflows: dict[str, dict] = {}   # workflow task id -> its launch {task, run, name, summary, ts} (Workflow calls)
        self.last_msg = 0.0     # epoch of the newest user/assistant entry (clears a permission or idle wait)
        self.last_reply = 0.0   # epoch of the newest assistant entry (marks a subagent's report as read)
        self.open_calls: dict[str, tuple[str, float]] = {}   # tool_use id -> (tool, epoch): no result yet
        self.cwd = ""                       # the session's folder, as of its latest entry
        self.start_cwd = ""                 # where it started: the header's project name (a later `cd` into a
                                            # subfolder renamed the project for a moment)
        self.branch = ""                    # its git branch (gitBranch, newest entry): the top bar's border
        self.titles: dict[str, str] = {}    # custom-title (/rename), ai-title, summary entries: the newest of each
        self.first_prompt = ""              # the first message you sent that was read (the title's fallback)

    def poll(self) -> None:
        try:
            size = self.path.stat().st_size
        except OSError:
            return
        if size < self.offset:
            self.offset, self.buf = 0, b""
        if size == self.offset:
            return
        with self.path.open("rb") as f:
            f.seek(self.offset)
            # READ_BLOCK at a time, trimming the steps after each: a first read of a big transcript never holds the
            # whole file, its lines and every step at once (the dedupe window, 40 steps, is far inside `keep`)
            while chunk := f.read(READ_BLOCK):
                self.offset += len(chunk)
                lines = (self.buf + chunk).split(b"\n")
                self.buf = lines.pop()
                if self.skip_partial and lines:   # started mid-file: the first piece is half a line
                    lines, self.skip_partial = lines[1:], False
                for raw in lines:
                    # a request blob is an untimestamped copy of a message (no cwd or branch either): only its task
                    # notifications are read, so one without any (most of them, and the biggest lines) is not parsed
                    # (notifications() reads nothing from a text without "<task-id>": that is the exact gate)
                    if self.skip_blobs and raw.startswith(b'{"type":"api-request-blob"') and b"task-id" not in raw:
                        continue
                    try:
                        self._entry(json_line(raw))
                    except (ValueError, AttributeError, TypeError):
                        continue
                del lines
                extra = len(self.steps) - self.keep
                if extra > 0 and not common.UNCAPPED:   # uncapped: every step kept
                    del self.steps[:extra]
                    self.dropped += extra

    def _entry(self, e: dict) -> None:
        m = e.get("message") or {}
        role, c, ts = m.get("role"), m.get("content"), local_hms(e.get("timestamp") or "")
        if e.get("timestamp"):
            self.last_ts = e["timestamp"]
            if not self.first_at:
                self.first_at = epoch(e["timestamp"]) or 0.0
        if isinstance(e.get("cwd"), str) and e["cwd"]:
            self.cwd = e["cwd"]
            self.start_cwd = self.start_cwd or e["cwd"]
        if isinstance(e.get("gitBranch"), str) and e["gitBranch"]:
            self.branch = e["gitBranch"]
        for kind, key in TITLE_ENTRIES:
            if e.get("type") == kind and isinstance(e.get(key), str) and e[key].strip():
                self.titles[kind] = " ".join(e[key].split())
        if e.get("type") == "queue-operation" and isinstance(e.get("content"), str):
            # a message the user typed while a turn was running
            if text := user_text(e["content"]):
                self.add(local_hms(e.get("timestamp") or ""), "you", " ".join(text.split()), text)
            return
        if e.get("type") == "system" and e.get("subtype") == "compact_boundary":
            meta = e.get("compactMetadata") if isinstance(e.get("compactMetadata"), dict) else {}
            pre = meta.get("preTokens")
            # stored with the symbols mark; steps_text swaps in the icon set's
            text = icon("compacted", "symbols") + " context compacted" +(f" ({meta['trigger']})" if isinstance(meta.get("trigger"), str) else "") + \
                   (f" · {compact(pre)} tokens before" if _number(pre) else "")
            self.add(ts, "event", text, text, unique=True)
            return
        at = epoch(e.get("timestamp")) or epoch(self.last_ts) or 0.0
        if e.get("type") == "system" and e.get("subtype") == "api_error":   # an API error or a retry: an error step
            err = e.get("error") if isinstance(e.get("error"), dict) else {}
            what = str(err.get("formatted") or err.get("message") or "API error")
            if _number(e.get("retryAttempt")):
                what += f" · retry {e['retryAttempt']}" + (f"/{e['maxRetries']}" if _number(e.get("maxRetries")) else "")
            self.add(ts, "error", one_line(what, 400), what, unique=True)
            return
        if e.get("type", "assistant") not in ("user", "assistant"):
            # e.g. `api-request-blob`: an untimestamped copy of a message already logged; read
            # as a step it shows with no time, out of order, and can stand in for the real one. A subagent's
            # task notifications are often logged only there, so those are read (and nothing else).
            if e.get("type") == "api-request-blob" and role == "user":
                for text in [c] if isinstance(c, str) else [b.get("text", "") for b in c or [] if isinstance(b, dict)]:
                    if isinstance(text, str):
                        self._notes(text, at)
            return
        if (t_ := epoch(e.get("timestamp"))) is not None and role in ("user", "assistant"):
            self.last_msg = max(self.last_msg, t_)
            if role == "assistant":
                self.last_reply = max(self.last_reply, t_)
        if isinstance(c, str):
            self._notes(c, at)
            if role == "user" and (text := user_text(c)):
                self.add(ts, "you", " ".join(text.split()), text)
            return
        if role in ("assistant", "user") and c:
            self.last_role = role
        if role == "assistant" and e.get("isApiErrorMessage") and isinstance(c, list):   # "API Error: …": an error step
            text = " ".join(b.get("text", "") for b in c if isinstance(b, dict) and isinstance(b.get("text"), str)).strip()
            if text:
                self.add(ts, "error", " ".join(text.split()), text)
                self.last_role = "assistant-text"
                return
        for b in c or []:
            t = b.get("type")
            if t == "text" and role == "assistant" and b.get("text", "").strip():
                self.add(ts, "say", " ".join(b["text"].replace("```", "").split()), b["text"].strip())
                self.last_role = "assistant-text"
            elif t == "text" and role == "user":
                text = b.get("text", "")
                self._notes(text, at)
                if said := user_text(text):
                    self.add(ts, "you", " ".join(said.split()), said)
            elif t == "thinking" and role == "assistant" and b.get("thinking", "").strip():
                # some replies are stored only as this short summary of what was said
                self.add(ts, "say", " ".join(b["thinking"].split()), b["thinking"].strip())
            elif t == "tool_use":
                self.last_role = "assistant-tool"
                name, i = b.get("name", ""), b.get("input") or {}
                if name in ("Bash", "Monitor") and b.get("id"):
                    # every call: a foreground Bash call can be moved to the background by Claude Code
                    self.pending_bg[b["id"]] = (name, i.get("description", ""), i.get("command", ""))
                    if name == "Bash" and not i.get("run_in_background"):
                        self.pending_fg.add(b["id"])
                    if len(self.pending_bg) > 256:   # results that never came (an interrupted turn)
                        self.pending_fg.discard(old := next(iter(self.pending_bg)))
                        del self.pending_bg[old]
                if name == ASK_TOOL:
                    self.asking = {"id": b.get("id", ""), "ts": e.get("timestamp") or "",
                                   "questions": i.get("questions") or []}
                tid = b.get("id", "")
                if tid:
                    self.open_calls[tid] = (name, epoch(e.get("timestamp")) or 0.0)
                    if len(self.open_calls) > 64:
                        del self.open_calls[next(iter(self.open_calls))]
                if tid and tid in self.seen_tools:   # the same call logged twice: show it once
                    continue
                self.seen_tools.add(tid)
                # a real call is never merged with an earlier one that reads the same
                step = self.add(ts, "tool", describe(name, i), tool_detail(name, i), unique=bool(tid))
                if step is not None and b.get("id"):
                    self.by_tool_id[b["id"]] = step
            elif t == "tool_result":
                call = self.open_calls.pop(b.get("tool_use_id", ""), None)
                if self.asking and b.get("tool_use_id") == self.asking["id"]:
                    self.asking = None   # answered (or declined)
                rc = b.get("content")
                text = rc if isinstance(rc, str) else " ".join(x.get("text", "") for x in rc or [] if isinstance(x, dict))
                step = self.by_tool_id.pop(b.get("tool_use_id", ""), None)
                if step is not None:
                    step[3] += "\n\n── result" + (" (error)" if b.get("is_error") else "") + " ──\n" + clip(text, 8000)
                    if b.get("is_error") is True and step[1] == "tool":
                        step[1] = "tool_error"   # drawn in the failure colour with the failed mark
                # a Workflow call's result: its run's task and run ids (its call unread: a tail's first lines)
                if (call is None or call[0] == "Workflow") and \
                        (launch := wf.launch_of(e.get("toolUseResult"), text[:2000])) is not None:
                    # a repeat of the same result (with no toolUseResult) fills only what the first lacked
                    old = self.workflows.get(launch["task"]) or {}
                    self.workflows[launch["task"]] = {**launch, "ts": at, **{k: v for k, v in old.items() if v}}
                if call is not None and call[0] == "TaskStop":   # the task was killed (its notice may never come)
                    for tid_ in STOPPED.findall(text[:400]):
                        self._end(tid_, "killed", at)
                use = b.get("tool_use_id", "")
                pend = self.pending_bg.pop(use, None)
                fg = use in self.pending_fg
                self.pending_fg.discard(use)
                mt = None
                if pend is not None:
                    # a moved call's partial output comes before the harness's sentence; the loose form only
                    # for a call launched in the background (a foreground command's own output must not match)
                    mt = BG_ID.search(text) or MON_ID.search(text) or \
                        (None if fg else re.search(r"(?:task|monitor)[ _-]?id[\"': ]+(\w+)", text, re.I))
                if mt:
                    self.bg[mt.group(1)] = pend
                    meta = {"ts": at}
                    if mo := BG_OUT.search(text):
                        meta["out"] = mo.group(1)
                    if mx := EXPIRES.search(text):
                        meta["expires"] = at + int(mx.group(1)) * {"s": 1, "m": 60, "h": 3600}[mx.group(2).lower()]
                    self.bg_meta[mt.group(1)] = meta

    def _end(self, tid: str, status: str, at: float) -> None:
        """A task ended (notified, expired or stopped): its status, and the time of the first end read."""
        self.status[tid] = status
        self.ended.setdefault(tid, at)

    def _notes(self, text: str, at: float) -> None:
        """Read the task notifications in a message: statuses, a parked agent, monitor events and expiry."""
        for n in notifications(text):
            key = hash((n["id"], n.get("status"), n.get("summary"), n.get("event")))
            if key in self.seen_notes:   # the same notice again (a request blob repeats the message)
                continue
            self.seen_notes[key] = None
            if len(self.seen_notes) > 4096:
                del self.seen_notes[next(iter(self.seen_notes))]
            tid, st, ev = n["id"], n.get("status"), n.get("event")
            if st and PARKED in (n.get("summary") or ""):
                if self.status.get(tid) not in FINISHED:
                    self.status[tid] = "waiting"   # an agent's turn ended while its own background work runs
            elif st:
                self._end(tid, st, at) if st in FINISHED else self.status.__setitem__(tid, st)
            if ev is None:
                continue
            ev = html.unescape(ev)
            if ev.startswith(EXPIRED):
                self._end(tid, "completed", at)   # a monitor's watch ran out
                continue
            evs = self.events.setdefault(tid, [])
            evs.append((at, ev))
            del evs[:-50]
            self.last_event[tid] = max(self.last_event.get(tid, 0.0), at)

    def add(self, ts: str, kind: str, text: str, detail: str = "", unique: bool = False) -> list | None:
        # the transcript repeats some entries (a queued message and its delivery, a reply also
        # stored as its summary); show each step once. `unique`: the caller already deduplicated
        if kind == "you" and not self.first_prompt:
            self.first_prompt = text
        if not unique:
            for s in self.steps[-40 if kind == "you" else -8:]:   # a plain loop: half the cost of any(generator)
                if s[2] == text and s[1] == kind:
                    return None
        detail = detail or text
        step = [ts, kind, text, MD(detail) if kind in ("say", "you") else detail]
        self.steps.append(step)
        return step

    def reported(self) -> bool:
        return bool(self.steps and self.steps[-1][2].startswith("SubagentHandback"))

    def title(self) -> str:
        """The session's name: a /rename title, else Claude Code's own (ai-title, then summary), else the first prompt."""
        return next((self.titles[k] for k, _ in TITLE_ENTRIES if k in self.titles), self.first_prompt)

    def finished(self) -> bool:
        """Reported, or ended its turn (an agent waiting on its own background work)."""
        return self.reported() or self.last_role == "assistant-text"


MIDTURN = re.compile(r"^The user sent a new message while you were working:\s*(.*?)\s*(?:This is how Claude Code surfaces.*)?$", re.S)


def user_text(text: str) -> str | None:
    """What the user typed, or None for harness text (notifications, reminders, command wrappers)."""
    text = text.strip()
    if m := MIDTURN.match(text):
        text = m.group(1).strip()
    return text if text and not text.startswith("<") else None


def tool_detail(name: str, i: dict) -> str:
    """The full tool call for the zoom detail pane: name, then each input field in full."""
    out = [name.removeprefix("mcp__").replace("claude_ai_", "")]
    for k, v in i.items():
        v = v if isinstance(v, str) else json.dumps(v, indent=2, ensure_ascii=False)
        out.append(f"\n{k}:\n{clip(v, 12000)}" if "\n" in v or len(v) > 80 else f"{k}: {v}")
    return "\n".join(out)


def describe(name: str, i: dict) -> str:
    name = name.removeprefix("mcp__").replace("claude_ai_", "")
    if name == "Bash":
        cmd = (i.get("command") or "").strip().splitlines()
        return f"{name}: {one_line(tilde(i.get('description') or (cmd[0] if cmd else '')))}"
    for k in ("file_path", "pattern", "query", "skill", "url", "id", "description"):
        if i.get(k):
            v = str(i[k])
            return f"{name}: {one_line(os.path.basename(v) if k == 'file_path' else v)}"
    return name


def log_target(command: str) -> Path | None:
    """The .log file a background command writes, with simple VAR= assignments expanded."""
    env = dict(re.findall(r"(?:^|[;&\s])(\w+)=([^\s;&]+)", command))
    def expand(tok: str) -> str:
        tok = re.sub(r"\$\{?(\w+)\}?", lambda m: env.get(m.group(1), os.environ.get(m.group(1), m.group(0))), tok)
        return os.path.expanduser(tok.strip("\"'"))
    try:
        toks = shlex.split(command, posix=True)
    except ValueError:
        toks = command.split()
    for tok in toks:
        tok = tok.lstrip(">")
        if tok.endswith(".log"):
            p = Path(expand(tok))
            if p.exists():
                return p
    return None


class LogTail:
    def __init__(self, path: Path):
        self.path, self.offset, self.lines = path, 0, []
        self.dropped = 0   # lines trimmed off the front so far (zoom anchors its cursor by it)
        self.total = self.done = self.failed = 0
        self.exit: str | None = None
        self.ended = False   # Claude Code's own exit line was read: the command is over, whatever it left behind

    def poll(self) -> None:
        try:
            size = self.path.stat().st_size
        except OSError:
            return
        if size < self.offset:
            self.__init__(self.path)
        if size == self.offset:
            return
        with self.path.open("rb") as f:
            f.seek(self.offset)
            chunk = f.read()
        self.offset += len(chunk)
        for line in chunk.decode("utf-8", "replace").splitlines():
            line = no_codes(line).replace("\r", "")
            if not line.strip():
                continue
            if m := PW_TOTAL.search(line):
                self.total, self.done, self.failed = int(m.group(1)), 0, 0
            if PW_DONE.search(line):
                self.done += 1
            if PW_FAIL.search(line):
                self.failed += 1
            if m := EXIT.match(line) or HARNESS_EXIT.match(line):
                self.exit = m.group(1)
                self.ended = self.ended or m.re is HARNESS_EXIT
            self.lines.append(line)
        extra = len(self.lines) - 300
        if extra > 0 and not common.UNCAPPED:   # a box keeps its last 300 lines; uncapped, every line
            del self.lines[:extra]
            self.dropped += extra


VIEW_KEEP = 20_000   # lines (a log) or steps (a transcript) the e viewer keeps; it says how many earlier ones it dropped


class FileView:
    """What the e viewer shows: a log or output file's whole text, read
    as it grows (terminal codes dropped; a line rewritten with \\r shows its last state, as a terminal would), or a transcript
    (.jsonl) as readable steps with their full input and results, never the raw JSON lines."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.offset, self.buf, self.lines, self.dropped = 0, b"", [], 0
        self.t: Transcript | None = None
        if self.path.suffix == ".jsonl":
            self.t = Transcript(self.path)
            self.t.keep = VIEW_KEEP

    @property
    def transcript(self) -> bool:
        return self.t is not None

    def poll(self) -> None:
        if self.t is not None:
            self.t.poll()
            return
        try:
            size = self.path.stat().st_size
        except OSError:
            return
        if size < self.offset:   # truncated or replaced: read it again from the start
            self.offset, self.buf, self.lines, self.dropped = 0, b"", [], 0
        if size == self.offset:
            return
        with self.path.open("rb") as f:
            f.seek(self.offset)
            chunk = f.read()
        self.offset += len(chunk)
        parts = (self.buf + chunk).split(b"\n")
        self.buf = parts.pop()
        for raw in parts:
            self.lines.append(self.clean(raw))
        extra = len(self.lines) - VIEW_KEEP
        if extra > 0 and not common.UNCAPPED:   # uncapped: the whole file
            del self.lines[:extra]
            self.dropped += extra

    @staticmethod
    def clean(raw: bytes) -> str:
        line = no_codes(raw.decode("utf-8", "replace")).rstrip("\r")
        return line.rsplit("\r", 1)[-1].expandtabs(4)

    def text_lines(self) -> list[str]:
        """The log's lines, the unfinished last one too (a progress line still being written)."""
        return self.lines + ([self.clean(self.buf)] if self.buf.strip() else [])
