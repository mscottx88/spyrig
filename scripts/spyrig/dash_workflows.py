"""The Dashboard's Workflow runs (Claude Code's Workflow tool; workflows.py reads them)."""
from __future__ import annotations

import time
from pathlib import Path
from rich.text import Text
from spyrig import workflows as wf
from spyrig.common import ago, poll_safe, mtime_of, tilde, one_line
from spyrig.theme import state_icon
from spyrig.usage import short_model, compact
from spyrig.readers import aged_out, Transcript
from spyrig.procs import QUIET
from spyrig.model import Node


class WorkflowsMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # ---------- workflow runs (Claude Code's Workflow tool; spyrig.workflows reads them) ----------
    WF_TAIL = 1024 * 1024   # bytes of an agent's transcript read when it had already finished (its last steps)
    WF_RESULT_LINES = 3     # lines of a run's result in its box, last (a small box shows its newest lines: the
                            # result's first ones, blank lines left out); the details (a process window's, info's) show it whole

    def wf_launches(self) -> dict[str, dict]:
        """Every Workflow call's launch read in the session's transcripts (the main session's win a tie)."""
        out: dict[str, dict] = {}
        for t in (*(self.__dict__.get("agents") or {}).values(), self.main):
            out.update(getattr(t, "workflows", {}))
        return out

    def poll_workflows(self) -> None:
        """The runs folder and w*.output files (what changed), then the shown agents' transcripts (what was appended)."""
        w = self.__dict__.get("workflows")
        if w is None:
            return
        try:
            w.poll(self.wf_launches())
        except OSError:
            pass   # a folder went away while it was read: the next refresh reads it again
        trs = self.__dict__.setdefault("wf_tr", {})
        if self.__dict__.get("state") not in (None, "dead"):   # a running run's working agents: read from the start,
            for r, aid in self.wf_working():                    # as subagents are (wf_open: the rest, and the first frame)
                if aid not in trs:
                    trs[aid] = Transcript(r.dir / f"agent-{aid}.jsonl")
        for t in trs.values():
            poll_safe(t)

    def wf_working(self) -> list:
        """(run, agent id) of every agent with no result yet in a run that has not ended."""
        w = self.__dict__.get("workflows")
        return [] if w is None else [(r, aid) for r in w.runs.values() if r.ended() is None
                                     for aid, rec in r.journal.agents.items() if rec["result"] is None]

    def wf_live(self) -> list:
        """The shown workflow agents' transcripts (the working ones from the first read): their token meters are kept
        up to date (poll), as every subagent's is."""
        return list((self.__dict__.get("wf_tr") or {}).values())

    def workflows_key(self) -> tuple:
        """What changes when a run starts, an agent starts or ends, or a run ends (watch() reads in full then)."""
        w = self.__dict__.get("workflows")
        if w is None:
            return ()
        return tuple(sorted((r.id, r.task_id or "", len(r.journal.agents),
                             sum(a["result"] is not None for a in r.journal.agents.values()), r.ended() is not None)
                            for r in w.runs.values())) + tuple(w.orphans())

    def wf_ended_at(self, tid: str | None) -> float | None:
        if not tid:
            return None
        for t in (self.main, *(self.__dict__.get("agents") or {}).values()):
            if tid in t.ended:
                return t.ended[tid]
        return None

    def wf_run_state(self, r: "wf.Run", status: dict, now: float) -> tuple[str, str | None, float, float]:
        """(state, outcome, age, started) of a run: done, failed or stopped once it ended (outcome), else running (dead
        with its session); its age from its end, or while it runs from its newest write (journal or a live agent)."""
        outcome = r.outcome(status.get(r.task_id or ""))
        state = outcome or ("dead" if self.state == "dead" else "running")
        out = self.workflows.outputs.get(r.task_id or "") if self.__dict__.get("workflows") else None
        if outcome:
            end = self.wf_ended_at(r.task_id) or (r._final_sig[1] if r._final_sig else 0.0) or \
                  (out["sig"][1] if out and out["sig"] else 0.0) or mtime_of(r.journal.path)
        else:
            end = max([mtime_of(r.journal.path), (out["sig"][1] if out and out["sig"] else 0.0),
                       *(mtime_of(r.dir / f"agent-{a}.jsonl") for a, rec in r.journal.agents.items() if rec["result"] is None)])
        started = r.__dict__.get("_started")
        if not started:
            fin = r.ended() or {}
            started = r.launch.get("ts") or (fin["startTime"] / 1000 if isinstance(fin.get("startTime"), (int, float)) else 0) \
                or r.launched_at or mtime_of(r.journal.path) or now
            r._started = started
        return state, outcome, (max(0.0, now - end) if end else 1e9), started

    def wf_agent_state(self, rec: dict, prog: dict, outcome: str | None, t: Transcript, age: float) -> str:
        """A workflow agent's state: its journal's result (or the end record's state), else what the run's end says of
        an agent that never reported, else as a subagent's: reported, inactive past QUIET, running."""
        mapped = wf.AGENT_STATE.get(str(prog.get("state") or ""))
        if rec.get("failed") or mapped == "failed":
            return "failed"
        if rec.get("result") is not None or mapped == "reported":
            return "reported"
        if mapped == "stopped" or outcome == "stopped":
            return "stopped"
        if outcome == "failed":
            return "failed"
        if outcome == "done":
            return "reported"
        if self.state == "dead":
            return "dead"
        if t.reported():
            return "reported"
        return "idle" if age > QUIET else "running"

    def wf_open(self, status: dict, now: float, stale: float) -> dict[str, Transcript]:
        """The transcripts of the shown runs' agents, opened here when new (before the session's commands are listed:
        a workflow agent's background commands show as an agent's do): a working one read from the start, one that had
        finished, or any of a dead session, from its tail only. Each run's (state, outcome, age, started) is kept for
        workflow_nodes."""
        w = self.__dict__.get("workflows")
        trs = self.__dict__.setdefault("wf_tr", {})
        self._wf_states = {}
        if w is None:
            return trs
        once = getattr(getattr(self, "a", None), "once", False)
        for r in list(w.runs.values()):
            st = self._wf_states[r.id] = self.wf_run_state(r, status, now)
            if aged_out(st[0], st[2], stale):
                continue
            for aid, rec in r.journal.agents.items():
                if aid in trs:
                    continue
                done = rec["result"] is not None or st[1] is not None or self.state == "dead"
                t = trs[aid] = Transcript(r.dir / f"agent-{aid}.jsonl", tail_bytes=self.WF_TAIL if done and not self.uncapped() else None)
                poll_safe(t)
                u = self.usage_of(t) if once else None
                while u is not None and not u.caught_up:   # a snapshot waits for the full count (as poll() does)
                    u.poll()
        return trs

    def workflow_nodes(self, ns: dict[str, Node], status: dict, now: float, stale: float, busy: set | None = None) -> None:
        """Each workflow run a node under the main session (a box in the grid), its agents nodes under it (a nested
        workflow()'s agent under the agent that started it). A run that ended hides after `stale`, as a finished
        command does, and its agents end as reported subagents do. Only the shown runs' transcripts are kept."""
        w = self.__dict__.get("workflows")
        trs = self.__dict__.setdefault("wf_tr", {})
        self._wf_ids = set()
        if w is None:
            return
        keep: set[str] = set()
        states = self.__dict__.get("_wf_states") or {}
        for r in list(w.runs.values()):
            state, outcome, age, started = states.get(r.id) or self.wf_run_state(r, status, now)
            if aged_out(state, age, stale):
                continue
            recs, agents = r.agent_records(), []
            for aid, rec in r.journal.agents.items():
                path = r.dir / f"agent-{aid}.jsonl"
                t = trs.get(aid)
                if t is None:   # (wf_open opens them; a run that appeared since: its tail, as a finished agent's)
                    t = trs[aid] = Transcript(path, tail_bytes=None if self.uncapped() else self.WF_TAIL)
                    poll_safe(t)
                keep.add(aid)
                prog = recs.get(aid) or {}
                a_age = max(0.0, now - (mtime_of(path) or now))
                a_state = self.wf_agent_state(rec, prog, outcome, t, a_age)
                agents.append((aid, rec, prog, t, a_state))
                self._wf_ids.add(aid)
                if (a_state == "reported" or aged_out(a_state, a_age, stale)) and a_age > stale and aid not in (busy or ()):
                    continue   # finished long ago, nothing of its own still running: hidden, as a reported subagent
                               # is (the run's box still lists it)
                if aid in ns:
                    continue   # (the same agent read as a subagent: shown once)
                meta = r.metas.get(aid) or {}
                steps = self.steps_text(t)
                owner = rec["parent"] if rec["parent"] in r.journal.agents else r.id
                ns[aid] = Node(aid, "agent", rec["label"] or str(meta.get("description") or aid), owner, a_state, a_age,
                               steps or [Text("(starting…)", style=self.th["dim"])],
                               [st[3] for st in t.steps] or ["(starting…)"], started=t.first_at or started,
                               usage=self.usage_of(t),
                               model=str(meta.get("model") or prog.get("model") or ""), base=t.dropped)
            ns[r.id] = self.workflow_node(r, r.id, state, age, started, agents)
        for tid in w.orphans():   # a task id with no run folder: from its w*.output and its launch
            r, state, age, started = self.wf_orphan(tid, status, now)
            if aged_out(state, age, stale) or tid in ns:
                continue
            ns[tid] = self.workflow_node(r, tid, state, age, started, [])
        for aid in [a for a in trs if a not in keep]:
            del trs[aid]   # its run hid: read again from its tail if it shows again

    def workflow_node(self, r: "wf.Run", nid: str, state: str, age: float, started: float, agents: list) -> Node:
        """A run's box: its summary, ids, phases with their agents done / started (the current one marked), each agent
        (state, phase, model, tokens, its last step or result), then its result and log once it ended. The bottom
        border: agents done of started as a bar, the current phase, agents running, tokens."""
        th, icons = self.th, self.icon_set()
        lines: list[Text] = []
        details: list[str] = []
        def add(text: str, style: str, detail: str | None = None) -> None:
            t = Text(text, style=style)
            t.no_wrap, t.overflow = True, "ellipsis"
            lines.append(t)
            details.append(detail if detail is not None else text)
        summary = r.summary()
        if summary:
            add(one_line(tilde(summary), 400), th["fg"], summary)
        ids = " · ".join(x for x in (f"task {r.task_id}" if r.task_id else "", f"run {r.id}" if r.id != r.task_id else "") if x)
        if ids:
            add(ids, th["dim"], ids + (f"\nfolder: {tilde(str(r.dir))}" if r.dir != Path() else ""))
        # phases: agents done (reported, failed or stopped) of those started in each; one not reached yet is dim
        recs = r.agent_records()
        rows = [(aid, rec, prog, t, st) for aid, rec, prog, t, st in agents]
        if not rows and recs:   # no run folder (an orphan task): its end record's agents
            for aid, prog in recs.items():
                mapped = wf.AGENT_STATE.get(str(prog.get("state") or ""), "running" if state == "running" else "stopped")
                rows.append((aid, {"label": str(prog.get("label") or aid), "phase": str(prog.get("phaseTitle") or ""),
                                   "result": prog.get("resultPreview")}, prog, None, mapped))
        per: dict[str, list[int]] = {}
        for _aid, rec, _prog, _t, st in rows:
            c = per.setdefault(rec["phase"], [0, 0, 0])
            c[1] += 1
            c[0] += st in ("reported", "failed", "stopped", "done", "dead")
            c[2] += st in ("running", "idle")
        phases = r.phases() or [p for p in per if p]
        current = ""
        if phases:
            line = Text("phases ", style=th["dim"])
            for k, ph in enumerate(phases):
                if k:
                    line.append(" · ", style=th["dim"])
                done_, total, running = per.get(ph, [0, 0, 0])
                if not total:
                    line.append(ph, style=th["dim"])
                    continue
                current = f"{ph} {done_}/{total}"
                st = "running" if running else "done" if done_ == total else "idle"
                line.append(f"{state_icon(st, icons, 'workflow')} {ph} {done_}/{total}", style=th["agent" if running else "fg"])
            line.no_wrap, line.overflow = True, "ellipsis"
            lines.append(line)
            details.append("phases: " + ", ".join(f"{p} {per[p][0]}/{per[p][1]}" if p in per else f"{p} (not started)" for p in phases))
        tokens_sum, running_n, idle_n, done_n, failed_n = 0, 0, 0, 0, 0
        for aid, rec, prog, t, st in rows:
            u = self.usage_of(t) if t is not None else None
            tok = prog.get("tokens") if isinstance(prog.get("tokens"), int) else (u.last if u is not None and u.messages else 0)
            tokens_sum += tok or 0
            running_n += st == "running"
            idle_n += st == "idle"   # mid-turn but quiet (a long tool call): inactive, as its row says
            done_n += st in ("reported", "failed", "stopped", "done", "dead")
            failed_n += st == "failed"
            meta = r.metas.get(aid) or {}
            model = short_model(str(meta.get("model") or prog.get("model") or ""))
            if st in ("running", "idle") and t is not None and t.steps:
                last = t.steps[-1][2]
            elif rec.get("result"):
                last = one_line(str(rec["result"]), 200)
            else:
                last = str(prog.get("lastToolSummary") or prog.get("resultPreview") or "")
            word = {"reported": "done", "idle": "inactive"}.get(st, st)
            text = " · ".join(x for x in (f"{state_icon(st, icons, 'agent')} {rec['label'] or aid}", rec["phase"], word, model,
                                          f"{compact(tok)} tokens" if tok else "", tilde(one_line(last, 200))) if x)
            detail = "\n".join(x for x in (
                f"{rec['label'] or aid} · {rec['phase'] or '?'} · {word} · {meta.get('model') or prog.get('model') or '?'}",
                f"agent {aid}" + (f" · {prog['toolCalls']} tool calls" if isinstance(prog.get("toolCalls"), int) else "")
                + (f" · took {ago(prog['durationMs'] / 1000)}" if isinstance(prog.get("durationMs"), (int, float)) else ""),
                f"prompt: {prog['promptPreview']}" if prog.get("promptPreview") else "",
                ("── result ──\n" + str(rec["result"])) if rec.get("result") else (f"last: {last}" if last else "")) if x)
            add(text, th[{"running": "agent", "idle": "dim", "failed": "fail", "dead": "fail"}.get(st, "done")], detail)
        if not rows:
            add("(no agent started yet)" if state == "running" else "(no agent recorded)", th["dim"])
        total_tokens = r.total_tokens() or tokens_sum
        if r.ended() is not None:
            for l in r.logs()[-10:]:
                add(f"log: {one_line(tilde(l), 300)}", th["dim"], l)
            result = r.result_text()
            if result:   # last: a small box shows its newest lines, so the result's first ones (no trailing note)
                body = [l for l in result.splitlines() if l.strip()]
                more = len(result.splitlines()) > self.WF_RESULT_LINES and len(body) > self.WF_RESULT_LINES
                add("── result" + (f" · {len(result.splitlines())} lines, the details show them all" if more else "") + " ──",
                    th["dim"], result)
                for l in body[:self.WF_RESULT_LINES]:
                    add(tilde(l), th["fg"], result)
        note = " · ".join(x for x in (current, f"{running_n} running" if running_n else "",
                                      f"{idle_n} inactive" if idle_n else "",
                                      f"{compact(total_tokens)} tokens" if total_tokens else "") if x)
        title = r.name()
        return Node(nid, "workflow", title, "main", state, age, lines, details,
                    prog=(done_n, len(rows), failed_n) if rows else None, started=started, note=note,
                    cmd=summary)

    def wf_orphan(self, tid: str, status: dict, now: float) -> tuple:
        """(a Run standing for a task id with no run folder, its state, age, start): from its w*.output and launch."""
        w = self.workflows
        o, launch = w.outputs.get(tid) or {}, w.launches.get(tid) or {}
        r = wf.Run(tid, Path(), w.sess_dir)
        r.task_id, r.output, r.launch = tid, o.get("data"), launch
        outcome = r.outcome(status.get(tid))
        state = outcome or ("dead" if self.__dict__.get("state") == "dead" else "running")
        at = (o.get("sig") or (0, 0.0))[1]
        end = (self.wf_ended_at(tid) or at) if outcome else at or launch.get("ts") or 0.0
        return r, state, (max(0.0, now - end) if end else 1e9), launch.get("ts") or at or now

    def wf_status(self) -> dict:
        """Every task's notified status, the session's and its agents' (a run's end notice is the session's)."""
        status = {}
        for t in (*(self.__dict__.get("agents") or {}).values(), self.main):
            status.update(t.status)
        return status

    def wf_info_rows(self, status: dict, ns: dict, now: float) -> list[tuple]:
        """The info panel's rows for the workflow runs, as bg_rows has them: (launched, owner, id, "Workflow", name and
        summary, state, its bottom border's counts). A run with a box has its box's state."""
        w = self.__dict__.get("workflows")
        if w is None:
            return []
        out = []
        for nid in [*w.runs, *w.orphans()]:
            n = ns.get(nid)
            if nid in w.runs:
                r = w.runs[nid]
                state, outcome, age, started = self.wf_run_state(r, status, now)
            else:
                r, state, age, started = self.wf_orphan(nid, status, now)
                outcome = None if state in ("running", "dead") else state
            if n is not None:
                state, started = n.state, n.started or started
            else:   # hidden (finished, aged out): its counts from its journal and end record, as its box had them
                n = self.wf_brief(r, nid, state, age, started, outcome)
            summary = r.summary()
            out.append((started, "main", nid, "Workflow", r.name() + (f" · {summary}" if summary else ""), state,
                        n.note if n is not None else ""))
        return out

    def wf_task(self, nid: str) -> dict | None:
        """A workflow run as info_task has a task: its details' output is its box's lines, its whole result and log."""
        w = self.__dict__.get("workflows")
        if w is None or (nid not in w.runs and nid not in w.orphans()):
            return None
        now, status = time.time(), self.wf_status()
        ns = self.__dict__.get("_ns_all") or self.__dict__.get("_ns") or {}
        if nid in w.runs:
            r = w.runs[nid]
            state, outcome, age, started = self.wf_run_state(r, status, now)
        else:
            r, state, age, started = self.wf_orphan(nid, status, now)
            outcome = None if state in ("running", "dead") else state
        n = ns.get(nid)
        if n is None or n.kind != "workflow":   # not shown (aged out): its agents from the journal alone
            n = self.wf_brief(r, nid, state, age, started, outcome)
        lines = [l.plain for l in n.lines]
        at = next((k for k, l in enumerate(lines) if l.startswith("── result")), None)
        if at is not None:   # the box shows the result's first lines (its last): the details have all of it
            lines = lines[:at] + ["── result ──", *r.result_text().splitlines()]
        path = self.wf_file(nid)
        return dict(t=self.main, who="main", tool="Workflow", desc=n.title, cmd="", meta={"ts": started},
                    status=status.get(r.task_id or "", ""), ended=self.wf_ended_at(r.task_id), events=[], lines=lines,
                    path=str(path) if path is not None else "")

    def wf_brief(self, r: "wf.Run", nid: str, state: str, age: float, started: float, outcome: str | None) -> Node:
        """The box of a run that is not shown (aged out, or hidden as finished): its agents from the journal alone.
        Kept while the run's files are unchanged (the info list asks for it on every draw)."""
        o = self.workflows.outputs.get(r.task_id or "") if self.__dict__.get("workflows") else None
        key = (nid, state, outcome, r.journal.offset, r._final_sig, (o or {}).get("sig"), r.task_id)
        cache = self.__dict__.setdefault("_wf_brief", {})
        hit = cache.get(nid)
        if hit is not None and hit[0] == key:
            hit[1].age = age
            return hit[1]
        brief = [(aid, rec, {}, None, "failed" if rec["failed"] else "reported" if rec["result"] is not None
                  else (outcome if outcome in ("stopped", "failed") else "stopped" if outcome else "running"))
                 for aid, rec in r.journal.agents.items()]
        n = self.workflow_node(r, nid, state, age, started, brief)
        cache[nid] = (key, n)
        return n

    def wf_file(self, nid: str) -> Path | None:
        """The file behind a workflow run's box (e shows it, y copies its path): its script, else its w*.output."""
        w = self.__dict__.get("workflows")
        if w is None:
            return None
        r = w.runs.get(nid)
        if r is not None and r.script_path is not None:
            return r.script_path
        tid = r.task_id if r is not None else nid if nid in w.orphans() else None
        o = w.outputs.get(tid or "")
        return o["path"] if o else None
