"""The Dashboard's data: poll, the transcripts, the nodes (the boxes' contents), the system sample, deploys and the test
lock."""
from __future__ import annotations

import json, subprocess, time
from datetime import datetime
from rich.text import Text
from spyrig.codes import json_line
from spyrig.common import local_hms, ago, set_limits, poll_safe, mtime_of, tilde, one_line, transcript_of
from spyrig.theme import FINISHED, md_inline, icon
from spyrig.usage import read_line_context, Usage
from spyrig.readers import PW_FAIL, aged_out, Transcript, log_target, LogTail
from spyrig.attention import ring
from spyrig.procs import (
    live_session_ids, QUIET, open_files, proc_cmdlines, command_pids, queued_on_lock, pending_question, session_state,
    comm, test_lock_file, scan_test_lock)
from spyrig.model import Node
from spyrig.system import read_rate_limits, SYSTEM, SysStats
from spyrig.prefs import PREF_DEFAULTS


class DataMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # ---------- data ----------
    def poll(self) -> None:
        self._tick = self.__dict__.get("_tick", 0) + 1   # a new data refresh: per-refresh caches read again
        self.poll_transcripts()
        if getattr(self, "gauges", True):   # gauges off (a light read of the tails) skips the token totals
            once = getattr(getattr(self, "a", None), "once", False)
            for t in (self.main, *self.agents.values(), *self.wf_live()):
                u = self.usage_of(t)
                poll_safe(u)
                while once and not u.caught_up:   # a snapshot waits for the full count
                    u.poll()

    def poll_transcripts(self) -> None:
        """What was appended to the session's transcript and its agents' since the last read."""
        set_limits("uncapped" if self.uncapped() else "capped")   # the readers' caps (Transcript, LogTail, Usage)
        poll_safe(self.main)
        try:
            outs = sorted(self.tasks.glob("a*.output"))   # the directory's order is arbitrary: ties sort the same every run
        except OSError:
            outs = []   # the folder went away while it was listed
        for p in outs:
            aid = p.name[: -len(".output")]
            if aid not in self.agents:
                self.agents[aid] = Transcript(p.resolve())
            poll_safe(self.agents[aid])
        self.poll_workflows()

    def usage_of(self, t: Transcript) -> Usage | None:
        """The token meter of a transcript (made on first use); None where gauges are off."""
        if not getattr(self, "gauges", True):
            return None
        store = self.__dict__.setdefault("usage", {})
        if t.path not in store:
            store[t.path] = Usage(t.path)
        return store[t.path]

    def agent_meta(self, aid: str) -> dict:
        try:
            return json_line(self.agents[aid].path.with_suffix(".meta.json").read_bytes())
        except (OSError, ValueError):
            return {}

    def agent_parent(self, aid: str) -> str:
        """The agent that started agent `aid` (its meta.json's parentAgentId), "" when the session did or it is not known.
        It never changes, so it is read once, when the file is there."""
        known = self.__dict__.setdefault("_agent_parents", {})
        if aid in known:
            return known[aid]
        meta = self.agent_meta(aid) if aid in self.agents else {}
        up = meta.get("parentAgentId")
        up = up if isinstance(up, str) and up != aid else ""
        if meta:
            known[aid] = up
        return up

    def agents_above(self, aid: str) -> list[str]:
        """The agents above agent `aid`, the one that started it first. None for a loop in
        damaged files: under one of its own, an agent would be in no tree."""
        out, up = [], self.agent_parent(aid)
        while up:
            if up == aid or up in out:
                return []
            out.append(up)
            up = self.agent_parent(up)
        return out

    def agent_home(self, aid: str, listed) -> str:
        """Where agent `aid` sits in the tree: under the nearest agent above it that is listed, else the main session."""
        return next((a for a in self.agents_above(aid) if a in listed), "main")

    def steps_text(self, t: Transcript) -> list:
        """Each step of a transcript as a styled line. A refresh formats only the steps it has not seen: the lines are
        cached per transcript, keyed by the step's (time, kind, text) and kept while the theme and icon set stay (a
        step whose kind changes, a tool call whose result is an error, is formatted again). The lines are shared from
        one refresh to the next: copy one before changing it (a process window's cursor line does)."""
        import weakref   # (local: the module's import line is kept short for startup)
        th, icons = self.th, self.icon_set()
        cache = self.__dict__.get("_steps_fmt")
        if cache is None:
            cache = self._steps_fmt = weakref.WeakKeyDictionary()
        entry = cache.get(t)
        old = entry[2] if entry is not None and entry[0] is th and entry[1] == icons else {}
        new, out = {}, []
        for ts, kind, text, _ in t.steps:
            key = (ts, kind, text)
            line = old.get(key) or new.get(key)
            if line is None:
                line = self.step_line(ts, kind, text)
            new[key] = line
            out.append(line)
        cache[t] = (th, icons, new)
        return out

    def step_line(self, ts: str, kind: str, text: str) -> Text:
        """One transcript step as a styled line (steps_text caches these)."""
        line = Text(f"{ts} ", style=self.th["dim"])
        if kind == "you":
            line.append(f"{self.ic('you')} you: ", style=self.th["warn"])
            line.append_text(md_inline(text, self.th["warn"], self.th))
        elif kind == "tool":
            line.append(f"{self.ic('tool')} " + text, style=self.th["dim"])
        elif kind in ("error", "tool_error"):   # an API error, a retry, or a tool call whose result is an error
            mark = self.ic("failed")
            line.append(f"{mark} " + (text if kind == "error" else f"{self.ic('tool')} {text}"), style=self.th["fail"])
        elif kind == "event":   # a compaction, stored with the symbols mark
            old = icon("compacted", "symbols")
            line.append(self.ic("compacted") + text[len(old):] if text.startswith(old) else text, style=self.th["warn"])
        else:
            line.append(f"{self.ic('say')} ", style=self.th["fg"])
            line.append_text(md_inline(text, self.th["fg"], self.th))
        return line

    def question_lines(self, questions: list) -> tuple[list, str]:
        """The pending question(s) and their options, for the bottom of the main box."""
        ask = self.ic("asking")
        lines = [Text(f"{ask} QUESTION FOR YOU · answer it in the Claude Code panel", style="reverse " + self.th["warn"])]
        detail = []
        for q in questions if isinstance(questions, list) else []:
            if not isinstance(q, dict):
                continue
            head = f"[{q.get('header', '')}] " if q.get("header") else ""
            line = Text(f"{ask} ", style=self.th["warn"])
            line.append_text(md_inline(head + one_line(q.get("question", ""), 400), self.th["warn"], self.th))
            lines.append(line)
            detail.append(head + str(q.get("question", "")))
            for k, o in enumerate(q.get("options") or [], 1):
                if not isinstance(o, dict):
                    continue
                opt = Text(f"   {k}. ", style=self.th["dim"])
                opt.append(str(o.get("label", "")), style=self.th["fg"])
                if o.get("description"):
                    opt.append(" — " + one_line(o["description"], 200), style=self.th["dim"])
                lines.append(opt)
                detail.append(f"  {k}. {o.get('label', '')}" + (f" — {o['description']}" if o.get("description") else ""))
            detail.append("")
        return lines, "\n".join(detail).strip()

    def nodes(self) -> dict[str, Node]:
        now, stale = time.time(), self.a.stale * 60
        self._read_at = now
        hidden = self.__dict__.get("hidden", False)   # not drawn: no figures, no look at the other sessions
        mtime = mtime_of
        self.live = live_session_ids()
        held = open_files()
        self.state = session_state(self.tasks.parent, self.live, now)
        self.read_events()
        if self.session_ended():
            self.state = "dead"   # the SessionEnd hook: gone, even while a process still holds its files
        if self.main.asking and self.state != "dead":
            self.state = "asking"
        main_lines, main_details = self.steps_text(self.main), [st[3] for st in self.main.steps]
        if self.state == "asking" and self.main.asking:
            q_lines, q_detail = self.question_lines(self.main.asking["questions"])
            main_lines, main_details = main_lines + q_lines, main_details + [q_detail] * len(q_lines)
        ns: dict[str, Node] = {"main": Node("main", "main", "main session", None, self.state, now - mtime(self.main.path),
                                            main_lines, main_details, usage=self.usage_of(self.main), base=self.main.dropped)}
        ask_id = self.main.asking["id"] if self.state == "asking" and self.main.asking else (self.state == "asking" or None)
        if ask_id and ask_id != getattr(self, "_asked", None) and getattr(self.a, "bell", False) and not self.a.once \
                and self.attn_level() != "off" and self.speaks():
            ring()   # one bell per new question
        self._asked = ask_id
        if not hidden:
            self.others_asking = [s.name[:8] for s in self.sessions_now()
                                  if s.name in self.live and s != self.tasks.parent and pending_question(transcript_of(s))]
        # every background command and monitor, by its owner (the session or the agent that launched it); their
        # states come first, since an agent whose turn ended is "waiting" exactly while one of its own still lives
        status = dict(self.main.status)
        bg = {k: (v, "main", self.main) for k, v in self.main.bg.items()}
        for aid, t in self.agents.items():
            for k, v in t.bg.items():
                bg[k] = (v, aid, t)
            status.update(t.status)
        for aid, t in self.wf_open(status, now, stale).items():   # a workflow's agents launch them too
            for k, v in t.bg.items():
                bg[k] = (v, aid, t)
            status.update(t.status)
        kids: list[Node] = []
        cmdlines: dict[int, bytes] | None = None   # read once, only while a monitor may still be watching
        for tid, ((tool, desc, cmd), owner, t) in bg.items():
            owner_done = owner != "main" and t.reported()
            if tool == "Monitor":
                if cmdlines is None and status.get(tid) not in FINISHED:
                    cmdlines = proc_cmdlines()
                n = self.monitor_node(tid, desc, cmd, owner, t, status.get(tid, ""), now, cmdlines or {}, owner_done)
            else:
                n = self.shell_node(tid, desc, cmd, owner, t, status.get(tid, ""), now, held, owner_done)
                self.apply_eta(n, cmd, now, t.bg_meta.get(tid, {}).get("ts") or 0.0)
            n.cmd = cmd
            if not aged_out(n.state, n.age, stale):
                kids.append(n)
        busy = {n.owner for n in kids if n.live}   # owners with a command, a monitor or an agent still alive
        if self.state != "dead":   # an agent at work, or with something of its own alive, keeps every agent above it busy
            for aid, t in self.agents.items():
                if aid in busy or not (t.reported() or t.finished() and now - mtime(t.path) > 20):
                    busy.update(self.agents_above(aid))
        for aid, t in self.agents.items():
            age = now - mtime(t.path)
            if t.reported():
                state = "reported"
            elif self.state == "dead":
                state = "dead"                       # its session's process is gone
            elif t.finished() and age > 20:
                # turn ended: waiting on its own background work while some of it still lives (however long it is
                # quiet); with none left it is finished, and folds and hides like a reported one
                state = "waiting" if aid in busy else "reported"
            elif age > QUIET:
                state = "idle"                       # mid-turn but quiet (a long tool call, or stuck)
            else:
                state = "running"
            if state == "reported" and age > stale and aid not in busy:
                continue                             # finished long ago, nothing of its own still running
            meta = self.agent_meta(aid)
            title = meta.get("description") or aid   # the model is the badge's (it tracks the model actually used)
            started = t.first_at   # stable: the file's ctime changed on every write, so the tree reordered
            if not started:
                try:
                    started = t.path.stat().st_ctime
                except OSError:
                    started = 0
            ns[aid] = Node(aid, "agent", title, "main", state, age, self.steps_text(t), [st[3] for st in t.steps], started=started,
                           usage=self.usage_of(t), model=str(meta.get("model") or ""), base=t.dropped)
        self.workflow_nodes(ns, status, now, stale, busy)
        for aid in self.agents:   # (here: a workflow's agent can have started one, and one above may be hidden)
            if aid in ns and aid not in self._wf_ids:
                ns[aid].owner = self.agent_home(aid, ns)
        for n in kids:
            if n.owner in ns:
                ns[n.id] = n
        if not hidden:
            self.sample_system(ns)
        if self.opt("usage_window"):
            self._rl = read_rate_limits(now)
        self._line = read_line_context(self.tasks.parent.name)   # the status line's window size, when it ran
        self.mark_same_files(ns)
        self.apply_attention(ns)
        self.apply_signals(ns, now)
        self.track_waits()
        self.check_finishes(ns, now)
        if not hidden:
            self._peer_items = self.peer_waits(now)
        if self.active_only:   # a finished parent stays while something of its own is still alive
            keep = {k for k, n in ns.items() if not n.finished or k == "main" or n.perm}
            for n in [n for n in ns.values() if n.live]:
                while n is not None and n.owner and n.owner not in keep:
                    keep.add(n.owner)
                    n = ns.get(n.owner)
            ns = {k: n for k, n in ns.items() if k in keep}
            for k, n in ns.items():   # a failed agent whose parent is hidden moves up, as under one that aged out
                if n.owner and n.owner not in ns and k in self.agents:
                    n.owner = self.agent_home(k, ns)
        self._ns_all = ns            # before the / filter: the filter re-applies to it while you type
        return self.apply_filter(ns)

    def system_level(self) -> str:
        v = getattr(getattr(self, "a", None), "system", "all")
        return v if v in SYSTEM else "all"

    def sample_system(self, ns: dict[str, Node]) -> None:
        """Read the machine figures, and each command box's CPU/RSS when boxes show them (not with gauges off)."""
        if self.system_level() == "off" or not getattr(self, "gauges", True):
            return
        st = self.__dict__.setdefault("sys", SysStats())
        several = len(self.together()) > 1
        if not several or time.monotonic() - st.__dict__.get("at", -1e9) >= 0.8 * self.interval:
            st.sample()   # with several sessions: once per refresh, by the first of them that gets here
            st.at = time.monotonic()
        if getattr(getattr(self, "a", None), "once", False) and st.cpu is None:
            time.sleep(0.2)   # a snapshot has no earlier sample: take a second one
            st.sample()
        if self.system_level() == "all":
            roots = {n.id: n.pids for n in ns.values() if n.pids}
            if several:   # a process's CPU % is its change since this session's last refresh: samples of its own
                own = self.__dict__.setdefault("_proc_sys", SysStats())
                own.proc, own.btime, st = st.proc, st.btime, own
            for nid, fig in st.proc_figures(roots).items():
                ns[nid].proc = fig

    def opt(self, key: str) -> bool:
        """An on/off setting (BOOL_PREFS, ANIM_PREFS)."""
        return bool(getattr(getattr(self, "a", None), key, PREF_DEFAULTS[key]))

    def mark_same_files(self, ns: dict[str, Node]) -> None:
        """Mark each live (unfinished) agent whose Edit/Write/NotebookEdit paths overlap another live agent's."""
        live = [n for n in ns.values() if n.kind == "agent" and not n.finished and n.usage is not None]
        owners: dict[str, list[Node]] = {}
        for n in live:
            for p in n.usage.files:
                owners.setdefault(p, []).append(n)
        for p, ns_ in sorted(owners.items()):
            if len(ns_) > 1:
                for n in ns_:
                    n.same.append((p, [o.title for o in ns_ if o is not n]))

    def shell_node(self, tid: str, desc: str, cmd: str, owner: str, t: Transcript, st: str, now: float,
                   held: dict[str, list[int]], owner_done: bool) -> Node:
        """A background command: done or failed by its notice or Claude Code's own exit line (`[exited with code 1]`, even
        with an orphan still holding its output), or by a logged exit line once no process of its own holds its output open (a command that logs `EXIT=1` and goes on is running); else running (quiet or not)
        or queued on the test lock while a process holds it open; else dead (killed: no end marker, nothing writing). A
        command of an agent that has reported, with nothing writing, counts as done (it went with its agent)."""
        p = self.tasks / f"{tid}.output"
        log = log_target(cmd)
        src = log or p
        tail = self.logs.setdefault(src, LogTail(src))
        poll_safe(tail)
        mine = held.get(str(p.resolve()), [])
        done = st in FINISHED or tail.ended or (tail.exit is not None and not any(comm(str(x)) not in ("", "claude") for x in mine))
        failed = tail.failed or tail.exit not in (None, "0") or st in ("failed", "error")
        try:
            age = now - src.stat().st_mtime
        except OSError:
            age = 1e9   # its output is gone
        pids: list[int] = []
        if done:
            state = "failed" if failed else "done"
        else:
            pids = mine + (held.get(str(src.resolve()), []) if src != p else [])
            if not pids:
                state = "done" if owner_done else "dead"   # nothing writes its output any more, yet it never finished
            elif queued_on_lock(pids):
                state = "queued"
            else:
                state = "running"                        # alive; quiet past QUIET shows as "running · quiet Nm"
        lines = [Text(l, style=self.th["fail"] if PW_FAIL.search(l) or "FAIL" in l else self.th["fg"]) for l in tail.lines]
        started = t.bg_meta.get(tid, {}).get("ts") or mtime_of(p)
        return Node(tid, "shell", tilde(desc or "") or one_line(tilde(cmd or ""), 80) or tid, owner, state, age, lines or [Text("(no output yet)", style=self.th["dim"])],
                    list(tail.lines) or ["(no output yet)"], (tail.done, tail.total, tail.failed) if tail.total else None,
                    boxed=(bool(log) and bool(tail.lines)) or bool(tail.total) or bool(tail.failed), started=started,
                    base=tail.dropped, pids=[x for x in dict.fromkeys(pids) if comm(str(x)) != "claude"])

    def monitor_node(self, tid: str, desc: str, cmd: str, owner: str, t: Transcript, st: str, now: float,
                     cmdlines: dict[int, bytes], owner_done: bool) -> Node:
        """A monitor (Monitor tool): done when its stream-ended notice, its expiry notice or a stop was read, or its
        expiry time passed; running while a process runs its command, or (no process found) before its expiry
        while its session and owner live; dead with its session. Its lines are the events it delivered."""
        meta = t.bg_meta.get(tid, {})
        launched, exp = meta.get("ts") or 0.0, meta.get("expires")
        pids = command_pids(cmd, cmdlines) if st not in FINISHED else []
        last = t.last_event.get(tid) or launched
        if st in FINISHED:
            state, since = ("failed" if st in ("failed", "error") else "done"), t.ended.get(tid) or last
        elif pids:
            state, since = "running", last
        elif self.state == "dead":
            state, since = "dead", last
        elif exp and exp <= now:
            state, since = "done", exp                   # its watch ran out (no notice read)
        elif owner_done:
            state, since = "done", last                  # its agent reported: the watch went with it
        else:
            state, since = "running", last
        evs = t.events.get(tid, [])
        lines = [Text(f"{datetime.fromtimestamp(at).strftime('%H:%M:%S') if at else ''} {ev}".strip(),
                      style=self.th["fail"] if "FAIL" in ev else self.th["fg"]) for at, ev in evs]
        return Node(tid, "monitor", tilde(desc or "") or one_line(tilde(cmd or ""), 80) or tid, owner, state, max(0.0, now - since) if since else 1e9,
                    lines or [Text("(no events yet)", style=self.th["dim"])], [ev for _, ev in evs] or ["(no events yet)"],
                    boxed=False, started=launched, pids=[x for x in pids if comm(str(x)) != "claude"])

    # ---------- deploys ----------
    def _gh_once(self) -> None:
        for repo in self.a.gh:
            try:
                out = subprocess.run(
                    ["gh", "run", "list", "-R", repo, "--limit", "6", "--json",
                     "status,conclusion,displayTitle,workflowName,createdAt,headBranch"],
                    capture_output=True, text=True, timeout=30).stdout
                rows = []
                for r in json.loads(out or "[]"):
                    # (the state, whose mark render() draws from the icon set; the text)
                    mark = {"success": "done", "failure": "failed", "cancelled": "cancelled"}.get(r["conclusion"], "cmd_running")
                    rows.append((mark, f"{local_hms(r['createdAt'])[:5]} {r['workflowName']} · {r['headBranch']} · {r['displayTitle']}"))
                self.deploys[repo] = rows or ["(no runs)"]
            except (OSError, ValueError, subprocess.SubprocessError) as e:
                self.deploys[repo] = [f"gh failed: {type(e).__name__}"]

    def _gh_loop(self) -> None:
        while True:
            self._gh_once()
            time.sleep(60)

    # ---------- test lock ----------
    def cached_lock_scan(self) -> list[tuple] | None:
        """scan_test_lock() for the lock file in use, done at most once per data refresh (each poll() starts a new
        refresh tick); None when the lock file does not exist."""
        lock = test_lock_file()
        key = (self.__dict__.get("_tick", 0), str(lock))
        cached = self.__dict__.get("_lock_scan")
        if cached is None or cached[0] != key:
            cached = self._lock_scan = (key, scan_test_lock() if lock.exists() else None)
        return cached[1]

    def lock_line(self) -> Text | None:
        # Optional integration: a machine-wide test lock (a `test-lock.sh` wrapper around flock). Without its lock
        # file there is no header row and no info section, so machines without it see nothing of it. The /proc scan
        # runs once per data refresh (poll), not on every redraw (a key press, a blink frame): see cached_lock_scan.
        procs = self.cached_lock_scan()
        if procs is None:
            self.lock_info = None
            return None
        holders, waiting = [], {}
        self.lock_info = {"holders": [], "waiters": []}
        several = sum(1 for p in procs if not p[4]) > 1   # one holder: its whole command, cut by the header's width
        for mode, who, what, age, queued in procs:
            if queued:
                waiting[f"{mode} {who}"] = max(waiting.get(f"{mode} {who}", 0.0), age or 0.0)
                self.lock_info["waiters"].append((mode, who, what, age))
            else:
                holders.append((f"{self.ic('lock_held')} {mode} {who}: {one_line(what, 40) if several else what}", self.th["warn"] if mode == "heavy" else self.th["cmd"]))
                self.lock_info["holders"].append((mode, who, what, age))
        self.lock_info["waiters"].sort(key=lambda w: -(w[3] or 0))
        t = Text("test lock  ", style=self.th["title"])
        if not holders:
            t.append("free", style=self.th["done"])
        for s, style in holders:
            t.append(s + "   ", style=style)
        if waiting:
            ws = self.lock_info["waiters"]
            t.append(f"waiting {len(ws)}: " + ", ".join(f"{k} {ago(v)}" for k, v in sorted(waiting.items(), key=lambda kv: -kv[1])),
                     style=self.th["dim"])
        return t
