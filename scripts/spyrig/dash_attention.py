"""The Dashboard's attention: hook events applied, how waits are highlighted (and a to acknowledge), finish alerts,
errors."""
from __future__ import annotations

import os, time
from rich.text import Text
from spyrig import keyset
from spyrig.common import BLINK, epoch
from spyrig.attention import ring, PERM_TOOL, NOT_PERMISSION_CALLS, workflow_agent
from spyrig.procs import GATE_WORD
from spyrig.model import Node
from spyrig.prefs import ATTENTION, FINISH_ALERTS, MOTION, MOTION_SECONDS, TOAST_SECONDS, RECOVERED_AFTER


class AttentionMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # ---------- attention (hooks) ----------
    def attn_level(self) -> str:
        v = getattr(getattr(self, "a", None), "attention", "all")
        return v if v in ATTENTION else "all"

    def hooks_installed(self) -> bool:
        tail = self.__dict__.get("events")
        return tail is not None and tail.path.exists()

    def wf_agent_ids(self) -> set[str]:
        """Every agent id the session's workflow runs' journals started."""
        w = self.__dict__.get("workflows")
        return set() if w is None else {aid for r in w.runs.values() for aid in r.journal.agents}

    def owner_tr(self, owner: str) -> "Transcript | None":
        """The transcript of an event's owner: the main session's, a subagent's or a workflow agent's."""
        if owner == "main":
            return self.main
        t = (self.__dict__.get("agents") or {}).get(owner)
        return t if t is not None else (self.__dict__.get("wf_tr") or {}).get(owner)

    def event_owner(self, ev: dict, permission: bool) -> str | None:
        """The agent an event belongs to: by agent_id, agent_transcript_path or transcript_path; a permission
        prompt that names no agent goes to the transcript with the newest call still open at that time. A workflow
        run's agent is its own (its box under the run), not the main session's."""
        agents = self.__dict__.get("agents") or {}
        wf_trs = self.__dict__.get("wf_tr") or {}
        aid = ev.get("agent_id")
        if isinstance(aid, str) and aid:
            bare = aid.removeprefix("agent-")
            for cand in (bare, "a" + bare, bare.removeprefix("a")):
                if cand in agents:
                    return cand
            wf_ids = self.wf_agent_ids()
            for cand in (bare, "a" + bare, bare.removeprefix("a")):
                if cand in wf_ids or cand in wf_trs:
                    return cand
            if workflow_agent(ev):
                return bare   # its run's journal does not name it yet: its box, once it does
        for k in ("agent_transcript_path", "transcript_path"):
            p = ev.get(k)
            if isinstance(p, str) and p:
                name = os.path.basename(p)
                for a, t in (*agents.items(), *wf_trs.items()):
                    if t.path.name == name:
                        return a
        if not permission:
            return None
        at = epoch(ev.get("ts")) or 0.0
        tool = PERM_TOOL.search(ev.get("message") or "") if isinstance(ev.get("message"), str) else None
        want = tool.group(1).rstrip(".") if tool else ""
        best: tuple | None = None   # (matches the named tool, open since, owner)
        for owner, t in [("main", self.main), *agents.items(), *wf_trs.items()]:
            if owner != "main" and t.reported():
                continue
            for name, since in t.open_calls.values():
                if name in NOT_PERMISSION_CALLS or since > at + 5:
                    continue
                cand = (bool(want) and (name == want or name.endswith("__" + want)), since, owner)
                if best is None or cand[:2] > best[:2]:
                    best = cand
        return None if best is None or best[2] == "main" else best[2]

    def last_msg_of(self, owner: str) -> float | None:
        t = self.owner_tr(owner)
        return t.last_msg if t is not None else None

    def reply_of(self, owner: str) -> float | None:
        t = self.owner_tr(owner)
        return t.last_reply if t is not None else None

    def apply_attention(self, ns: dict[str, Node]) -> None:
        """Read new hook events, clear what the transcripts moved past, and mark the boxes (level: all)."""
        att, tail = self.__dict__.get("attn"), self.__dict__.get("events")
        if att is None or tail is None:
            return
        self.read_events()
        att.settle(self.last_msg_of, self.main.last_reply, self.open_calls_of, self.reply_of)
        if self.attn_level() != "all":
            return
        main = ns["main"]
        for owner, w in att.perm.items():
            n = ns.get(owner, main)
            n.perm, n.perm_key = w["label"], "perm|" + w["key"]
            line = Text(f"{self.ic('permission')} {w['label']} · answer it in the Claude Code panel" if w.get("input") else
                        f"{self.ic('permission')} PERMISSION: {w['label']} · approve or deny it in the Claude Code panel",
                        style="reverse " + self.th["warn"])
            n.lines = [*n.lines, line]
            n.details = [*n.details, f"permission prompt waiting: {w['label']}"]
            if w["key"] not in self._rung:
                self._rung.add(w["key"])
                if getattr(self.a, "bell", False) and not getattr(self.a, "once", False) and getattr(self, "gauges", True) \
                        and self.speaks():
                    ring()   # one bell per permission wait
        if att.idle is not None and not main.perm and self.state not in ("asking", "dead"):
            main.idle = True
        for key in att.unread:
            n = ns.get(key)
            if n is not None and n.kind == "agent":
                n.unread = 1
            else:
                main.unread += 1

    def read_events(self) -> None:
        """Feed the hook events appended since the last read (in time order: async hooks can land out of order)."""
        att, tail = self.__dict__.get("attn"), self.__dict__.get("events")
        if att is None or tail is None:
            return
        try:
            new, reset = tail.poll()
        except OSError:   # deleted as it was read
            new, reset = [], False
        if reset:
            att.reset()
        for ev in sorted(new, key=lambda e: str(e.get("ts") or "")):
            att.feed(ev, self.event_owner)

    def open_calls_of(self, owner: str) -> dict:
        t = self.owner_tr(owner)
        return t.open_calls if t is not None else {}

    def session_ended(self) -> bool:
        """A SessionEnd hook was read and nothing happened in the session since."""
        att = self.__dict__.get("attn")
        end = att.session_end if att is not None else None
        return end is not None and end[0] >= att.session_start and self.main.last_msg <= end[0] + 1

    def apply_signals(self, ns: dict[str, Node], now: float) -> None:
        """Failed turns, running compactions and just-started agents (hooks), whatever the attention level."""
        att = self.__dict__.get("attn")
        if att is None or "main" not in ns:
            return
        main, agents = ns["main"], self.__dict__.get("agents") or {}
        for owner, f in att.failed.items():
            n = ns.get(owner, main)
            n.turn_failed = f["error"]
            if n.kind == "agent" and owner in agents and not agents[owner].reported():
                n.state = "failed"   # its turn died on an API error: it will not report
        for owner, c in att.compacting.items():
            ns.get(owner, main).compacting = c["trigger"] or "…"
        if self.state == "dead":
            return
        for aid, st in att.started.items():   # SubagentStart: a box at once, until its transcript is found
            key = aid.removeprefix("agent-")
            if self.event_owner({"agent_id": aid}, False) is not None or key in ns or now - st["ts"] > 60:
                continue
            if st.get("type") == "workflow-subagent" and self.__dict__.get("workflows") is not None:
                continue   # a workflow's agent: it shows under its run once the run's journal names it
            ns[key] = Node(key, "agent", f"{st['type'] or 'agent'} (starting)", "main", "running", max(0.0, now - st["ts"]),
                           [Text("(starting…)", style=self.th["dim"])], ["(starting…)"], started=st["ts"])

    # ---------- motion: how waits are highlighted (WCAG 2.2.2), and `a` to acknowledge ----------
    def motion(self) -> str:
        v = getattr(getattr(self, "a", None), "motion", "full")
        return v if v in MOTION else "full"

    def ask_key(self) -> str:
        m = getattr(self, "main", None)
        return "ask|" + str(m.asking.get("id") if m is not None and m.asking else "?")

    def wait_keys(self) -> set[str]:
        """The highlighted waits now: the question, permission prompts and other sessions' questions."""
        level, keys = self.attn_level(), set()
        if level == "off":
            return keys
        if self.asking():
            keys.add(self.ask_key())
        att = self.__dict__.get("attn")
        if att is not None and level == "all":
            keys |= {"perm|" + w["key"] for w in att.perm.values()}
        keys |= {"other|" + o for o in getattr(self, "others_asking", [])}
        return keys

    def track_waits(self) -> None:
        """Note when each wait was first seen (full motion blinks for MOTION_SECONDS from then); forget the rest."""
        keys, now = self.wait_keys(), time.time()
        seen = self.__dict__.setdefault("_wait_seen", {})
        for k in keys:
            seen.setdefault(k, now)
        for k in list(seen):
            if k not in keys:
                del seen[k]
        acked = self.__dict__.setdefault("_acked", set())
        acked &= keys

    def highlight(self, keys) -> bool:
        """Whether a wait (any of these keys) is drawn in reverse video now, by the motion setting."""
        m, now = self.motion(), time.time()
        seen, acked = self.__dict__.get("_wait_seen", {}), self.__dict__.get("_acked", set())
        for k in keys:
            if not k or m == "off" or k in acked:
                continue
            if m == "reduced" or now - seen.get(k, now) >= MOTION_SECONDS:
                return True
            if int(now / BLINK) % 2 == 0:
                return True
        return False

    def acknowledge(self) -> None:
        """`a`: stop highlighting the waits there are now (a new one is highlighted again), clear the finish alert."""
        self.__dict__.setdefault("_acked", set()).update(self.wait_keys())
        self.toasts = []

    # ---------- finish alerts: a command or agent finished or failed ----------
    def alert_level(self) -> str:
        v = getattr(getattr(self, "a", None), "finish_alerts", "all")
        return v if v in FINISH_ALERTS else "all"

    def finish_text(self, n: Node, failed: bool) -> str:
        if n.kind == "agent":
            if failed:
                return f"{self.ic('failed')} agent failed · {n.title}" + (f" · {n.turn_failed}" if n.turn_failed else "")
            return f"{self.ic('reported')} agent finished · {n.title}"
        gate = bool(n.prog) or bool(GATE_WORD.search(n.title))
        what = "gate" if gate else "command"
        if n.state == "dead":
            return f"{self.ic('dead')} {what} stopped · {n.title}"
        if failed:
            return f"{self.ic('failed')} {what} failed · {n.title}"
        return f"{self.ic('done')} " + ("gate passed" if gate else "command done") + f" · {n.title}"

    def check_finishes(self, ns: dict[str, Node], now: float) -> None:
        """Alert (bell + header line) on a command or agent that went from live to done/failed/reported since the last
        refresh, or appeared finished after the session was opened; a main turn that failed (StopFailure) too."""
        if not getattr(self, "gauges", True) or getattr(getattr(self, "a", None), "once", False):
            return   # gauges off or a snapshot
        prev = self.__dict__.setdefault("_prev_states", {})
        alerted = self.__dict__.setdefault("_alerted", set())
        ready, loaded = self.__dict__.get("_alerts_ready", False), self.__dict__.get("_loaded_at", 0.0)
        level, new = self.alert_level(), []
        wf_ids = self.__dict__.get("_wf_ids") or set()
        for n in ns.values():
            if n.kind not in ("shell", "agent") or n.id in wf_ids:   # a workflow's agents: no alert of their own
                continue
            was, prev[n.id] = prev.get(n.id), n.state
            if not ready or self.state == "dead" or n.state not in ("done", "failed", "reported", "dead"):
                continue
            if (was is None and n.started < loaded) or was in ("done", "failed", "reported", "dead"):
                continue   # finished before the session was opened, or no change
            if n.kind == "agent" and n.state == "dead" or (n.id, n.state) in alerted:
                continue
            alerted.add((n.id, n.state))
            new.append((n.state in ("failed", "dead"), self.finish_text(n, n.state in ("failed", "dead"))))
        att = self.__dict__.get("attn")
        f = att.failed.get("main") if att is not None else None
        if f is not None and ("main", f["ts"]) not in alerted:
            alerted.add(("main", f["ts"]))
            if ready:
                new.append((True, f"{self.ic('failed')} turn failed · main session · {f['error']}"))
        self._alerts_ready = True
        new = [x for x in new if level == "all" or (level == "failures" and x[0])]
        if not new:
            return
        toasts = self.__dict__.setdefault("toasts", [])
        toasts.extend((now, text, bad) for bad, text in new)
        del toasts[:-10]
        if getattr(self.a, "bell", False) and self.speaks():
            ring()   # one bell per refresh that brought alerts

    def toast_line(self) -> Text | None:
        """The header's finish alerts of the last TOAST_SECONDS, newest first."""
        now = time.time()
        live = [t for t in self.__dict__.get("toasts", []) if now - t[0] < TOAST_SECONDS]
        if not live:
            return None
        out = Text()
        for i, (_, text, bad) in enumerate(reversed(live)):
            if i:
                out.append("   ", style=self.th["dim"])
            out.append(f" {text} ", style="bold " + self.th["fail" if bad else "main"])
        out.append(keyset.shown("  («a» clears)"), style=self.th["dim"])
        return out

    # ---------- errors (item: errors made apparent) ----------
    def box_errors(self, n: Node, now: float | None = None) -> tuple[int, bool] | None:
        """(errors in the last ERROR_WINDOW, recovered) for a Claude box: recovered once it replied normally after its
        last error and RECOVERED_AFTER passed; a box whose last entry is an error stays loud."""
        u = n.usage
        if u is None or not self.opt("errors"):
            return None
        now = time.time() if now is None else now
        errs = u.recent_errors(now)
        if not errs:
            return None
        last = errs[-1][0]
        return len(errs), bool(u.reply_ts and u.reply_ts > last and now - last >= RECOVERED_AFTER)

    def error_mark(self, n: Node) -> Text | None:
        """`✗ 2` in the failure colour beside a box's state (attention: all); dim `✗ 2 recovered` once recovered."""
        if self.attn_level() != "all" or (e := self.box_errors(n)) is None:
            return None
        k, rec = e
        return Text(f"{self.ic('errors')} {k}" + (" recovered" if rec else ""), style=self.th["dim" if rec else "fail"])

    def loud_errors(self, ns: dict[str, Node]) -> int:
        """Errors on live boxes (and the main one, or a failed one) that have not recovered (attention: all)."""
        if self.attn_level() != "all":
            return 0
        total = 0
        for n in ns.values():
            if (n.live or n.kind == "main" or n.state == "failed") and (e := self.box_errors(n)) is not None and not e[1]:
                total += e[0]
        return total
