"""The session list (s), ETA, the overview (m) and the history (H)."""
from __future__ import annotations

import argparse, time
from datetime import datetime
from pathlib import Path
from rich.console import Group
from rich.table import Table
from rich.text import Text
from rich.cells import cell_len
from rich import box
from spyrig import eta as spyrig_eta, overview as spyrig_overview, timeline as spyrig_timeline
from spyrig.common import ago, one_line, epoch, transcript_of, last_activity
from spyrig.theme import FINISHED, SESSION_LABEL, session_mark, SESSION_ROLE
from spyrig.usage import money, ctx_pct, ctx_level, compact
from spyrig.readers import log_target
from spyrig.attention import classify, permission_label
from spyrig.procs import live_session_ids, session_state
from spyrig.prefs import PREFS
from spyrig.sessions import sessions, project_slug
from spyrig.render import Overlay
from spyrig.lists import follow_view, range_note, scroll_key, clamp_listed, footer


class ViewsMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    def picker_listed(self) -> list[int]:
        """The session list's rows the / search leaves (indexes into its rows; every row without one): every word in
        the row's id, state, last active, agents or project."""
        p = self.picker
        rows, s = p["rows"], p.get("search")
        shown = [n for n, r in enumerate(rows) if not self.ended_hidden(r)]
        if s is None or not s.kept:
            return shown
        return [n for n in shown for r in (rows[n],)
                if s.matches(f"{r['id']} {r['state']} {SESSION_LABEL.get(r['state'], '')} {r['ago']} ago {r['agents']} agents {r['project']}")]

    def ended_hidden(self, row: dict) -> bool:
        """A session list row the Ended sessions setting hides: dead, and not the session the list opened on."""
        return self.setting_value("ended") == "hide" and row["state"] == "dead" and row["tasks"] != self.picker_origin()

    def picker_clamp(self) -> list[int]:
        """The rows listed; the selection moved onto one of them when the search left it out."""
        return clamp_listed(self.picker, self.picker_listed())

    def picker_panel(self, avail: int, width: int | None = None) -> Panel:
        rows, listed = self.picker["rows"], self.picker_clamp()
        i, s = self.picker["i"], self.picker.get("search")
        searching = s is not None and s.active
        t = Table.grid(expand=True, padding=(0, 2))
        cur = self.ic("current")
        # on a narrow screen the columns needed least are left out, so the ones left (the session's id) show whole
        want = {"#": 2, "session": cell_len(cur) + 9, "last active": 11, "agents": 6, "project": 7,
                "state": max([cell_len(f"{session_mark(rows[n]['state'], self.icon_set())} {SESSION_LABEL[rows[n]['state']]}")
                              for n in listed] + [5])}
        cols = ["#", "session", "state", "last active", "agents", "project"]
        for col in ("project", "agents", "last active", "#"):
            if sum(want[c] + 2 for c in cols) - 2 <= (width or 120) - 6:   # (its borders, padding and scroll bar)
                break
            cols.remove(col)
        for col in cols:
            t.add_column(no_wrap=True, overflow="ellipsis", ratio=1 if col == cols[-1] else None,
                         justify="right" if col in ("#", "agents") else "left")
        t.add_row(*[Text(h, style=self.th["dim"]) for h in cols])
        room = max(1, avail - 3 - searching)   # the borders and the header row
        self.picker["room"] = room             # PgUp / PgDn page by it
        at = listed.index(i) if i in listed else 0
        top = self.picker["top"] = follow_view(self.picker.get("top", 0), at, at, room, len(listed))
        for pos, n in enumerate(listed[top:top + room], top):   # numbered as listed: 1–9 jump to these
            r = rows[n]
            current = r["tasks"] == self.picker_origin()   # where Esc goes back to
            st = r["state"]
            cells = [Text(str(pos + 1)), Text((f"{cur} " if current else " " * (cell_len(cur) + 1)) + r["id"]),
                     Text(f"{session_mark(st, self.icon_set())} {SESSION_LABEL[st]}"), Text(f"{r['ago']} ago"), Text(str(r["agents"])), Text(r["project"])]
            for c in cells:
                c.stylize(self.th[SESSION_ROLE[st]] if st != "active" else self.th["main"])
            if s is not None:   # the letters the search matched, marked (not the # column: it is not searched)
                cells[1:] = [self.mark(c, s) for c in cells[1:]]
            if n == i:   # the name only: the session, as the tree lights its label
                cells[1] = self.lit_name(cells[1])
            cells = [c for c, col in zip(cells, ("#", "session", "state", "last active", "agents", "project")) if col in cols]
            t.add_row(*cells, style=self.row_style(None, ("pick", n)))
        body = self.list_body(t, s, len(listed), len(rows), "session", room, top, "picker")
        hidden = sum(map(self.ended_hidden, rows)) if self.setting_value("ended") == "hide" else 0
        sub = footer([f"{self.ic('updown')} preview", f"{self.ic('enter')} keep", "1–9 jump", "«/» search",
                      "«d» dead" + (f" ({hidden} hidden)" if hidden else ""), "PgUp/PgDn page", f"{cur} where you were"],
                     "Esc clear" if s is not None and s.active else "Esc back", (width or 120) - 6,
                     range_note(top, room, len(listed)), "sessions")
        return self.overlay_box(body, win="picker", title=Text(" sessions ", style=self.th["title"]), title_align="left",
                     subtitle=Text(f" {sub} ", style=self.th["dim"]), subtitle_align="right",
                     border_style=self.frame(self.th["main"]), box=getattr(box, self.th["box"]), style=self.base, padding=(0, 1))

    def picker_view(self, behind, avail: int, width: int | None = None):
        """The session list over the highlighted session itself (chose a live preview): moving in the list switches the dashboard behind it,
        so every key works on what it shows; Enter keeps it, Esc goes back to the session the list opened on."""
        w, h = self.picker_size(avail, width or 120)
        return Overlay(behind, self.tagged(self.picker_panel(h, w), area="picker"), w, h, at_top=True)

    def picker_size(self, avail: int, width: int) -> tuple[int, int]:
        listed = self.picker_clamp()
        s = self.picker.get("search")
        extra = (1 if s is not None and s.active else 0) + (1 if s is not None and s.kept and not listed else 0)
        return min(width - 4, 124), min(len(listed) + 3 + extra, max(5, avail // 3))

    def picker_origin(self) -> Path:
        """The session the list opened on: Esc goes back to it, and it carries the current mark."""
        return (self.picker or {}).get("origin") or self.__dict__.get("tasks")

    def preview_session(self, tasks: Path) -> None:
        """Show another session behind the session list (not a switch yet: ` still goes back to the one before)."""
        if tasks != self.__dict__.get("tasks"):
            self.load(tasks)
            self.force = True

    def switch_to(self, tasks: Path) -> None:
        if tasks != self.tasks:
            self.last_session = self.tasks
            self.load(tasks)
            self.force = True

    def quick_switch(self, k: str) -> None:
        """] next / [ previous session in the recent list (wraps); ` back to the one before."""
        if k == "`":
            back = getattr(self, "last_session", None)
            if back is not None and back.exists():
                self.switch_to(back)
            return
        all_ = [s / "tasks" for s in sessions()]
        if self.setting_value("ended") == "hide":   # the ended ones hidden in the list are skipped here too
            live, now = live_session_ids(), time.time()
            all_ = [t for t in all_ if t == self.tasks or session_state(t.parent, live, now) != "dead"]
        if len(all_) < 2:
            return
        i = all_.index(self.tasks) if self.tasks in all_ else 0
        self.switch_to(all_[(i + (1 if k == "]" else -1)) % len(all_)])

    def open_picker(self) -> None:
        now, rows, live = time.time(), [], live_session_ids()
        for sess in sessions()[:50]:
            outs = list((sess / "tasks").glob("*.output"))
            last = last_activity(sess)
            rows.append(dict(tasks=sess / "tasks", id=sess.name[:8], ago=ago(now - last), state=session_state(sess, live, now),
                             agents=sum(1 for o in outs if o.name.startswith("a")),
                             project=sess.parent.name.replace(project_slug(str(Path.home())), "~")))
        cur = next((n for n, r in enumerate(rows) if r["tasks"] == self.tasks), 0)
        self.picker = dict(rows=rows, i=cur, origin=self.tasks, back=(self.__dict__.get("sidebar"), self.sel))

    def picker_key(self, k: str) -> bool:
        """The session list's keys (plain_list_key). Each move previews the highlighted session behind the list;
        Enter (a click, 1–9) keeps it, so ` goes back to the one the list opened on; Esc, q or s close the list and
        go back to that one, in the view it had."""
        p = self.picker
        rows, origin, kept = p["rows"], self.picker_origin(), []
        got = self.plain_list_key("picker", k, self.picker_listed, "s", kept.append)
        if got is None and k == "d":   # show / hide the ended sessions (the Ended sessions setting, saved)
            self.apply_setting("ended", "show" if self.setting_value("ended") == "hide" else "hide")
            self.remember()
        if self.picker is None:   # closed
            if kept:
                self.preview_session(rows[kept[0]]["tasks"])
                if self.tasks != origin:
                    self.last_session = origin
            elif self.tasks != origin:
                self.load(origin)
                self.sidebar, self.sel = p["back"]
                self.force = True
            return True
        if (listed := self.picker_clamp()) and p["i"] in listed:
            self.preview_session(rows[p["i"]]["tasks"])
        return True

    # progress ETA
    def eta_store(self) -> dict:
        """The run history and the runs recorded (shared by the Dashboards of this process), and this one's rates."""
        store = self.__dict__.setdefault("_eta", {})
        if "hist" not in store:
            store.update(hist=spyrig_eta.History(spyrig_eta.history_path(PREFS)), rates={}, recorded=set())
        return store

    def apply_eta(self, n: Node, cmd: str, now: float, launched: float) -> None:
        """Give a counted progress bar its ETA (spyrig.eta), and remember a completed run's duration. `launched`:
        when the command was started (its Bash result), 0 when unknown (then only the rate is used)."""
        if not n.prog or not n.prog[1]:
            return
        store = self.eta_store()
        done, total, _ = n.prog
        key, hist = spyrig_eta.run_key(log_target(cmd), cmd), store["hist"]
        if n.state in ("done", "failed"):
            store["rates"].pop(n.id, None)
            mark = (key, round(launched))
            if launched and mark not in store["recorded"] and done >= total * spyrig_eta.COMPLETE:
                store["recorded"].add(mark)
                a = getattr(self, "a", None)
                hist.record(key, launched, (now - n.age) - launched, total,
                            save=bool(getattr(a, "remember", False)) and not getattr(a, "once", False))
            return
        if not n.live:
            return
        rate = store["rates"].setdefault(n.id, spyrig_eta.Rate())
        rate.update(now, done, total)
        n.eta = spyrig_eta.fmt(spyrig_eta.estimate(now, done, total, launched, rate, hist.last(key)))

    # the overview (m)
    def overview_probe(self, tasks: Path) -> "Dashboard":
        """A read-only Dashboard of another session (kept between refreshes, so only appended bytes are read):
        token totals on, no bell, no system figures, nothing saved."""
        probes = self.__dict__.setdefault("_ov_probes", {})
        pv = probes.get(tasks)
        if pv is None:
            from spyrig.main import Dashboard   # the composed class, looked up when called (split plan §1.4)
            pv = Dashboard.__new__(Dashboard)
            base = dict(vars(self.a)) if getattr(self, "a", None) is not None else {}
            pv.a = argparse.Namespace(**{"stale": 20, "gh": [], "once": False, **base, "bell": False, "remember": False,
                                         "system": "off", "usage_window": False})
            pv.active_only, pv.help, pv.picker = False, False, None
            pv.sidebar = pv.side_focus = False
            pv.order, pv.per_page, pv.interval, pv.paused, pv.force = [], [], getattr(self, "interval", 5), True, False
            pv.set_theme(self.theme)
            pv.load(tasks)
            probes[tasks] = pv
        pv.a.limits = getattr(self.a, "limits", "capped")   # its poll() sets the process's caps: today's, not the ones it began with
        return pv

    def overview_row(self, dsh: "Dashboard", ns: dict[str, Node], current: bool, home_slug: str) -> "spyrig_overview.Row":
        sess = dsh.tasks.parent
        main = ns.get("main")
        u = main.usage if main is not None else None
        att = dsh.__dict__.get("attn")
        st = getattr(dsh, "state", "dead")
        perms = [w["label"] for w in att.perm.values()] if att is not None and st != "dead" else []
        ctx, level = None, "fg"
        if main is not None and dsh.has_gauge(main):
            c = dsh.ctx(main)
            ctx, level = ctx_pct(u.last, c.compact_at), ctx_level(c.frac(u.last))
        titles = self.__dict__.setdefault("_ov_titles", {})
        tp = transcript_of(sess)
        try:
            size = tp.stat().st_size
        except OSError:
            size = -1
        if titles.get(tp, (None,))[0] != size:
            titles[tp] = (size, spyrig_overview.session_title(tp))
        return spyrig_overview.Row(
            tasks=dsh.tasks, project=spyrig_overview.project_name((u.start_cwd or u.cwd) if u is not None else "", sess.parent.name, home_slug),
            title=titles[tp][1] or sess.name[:8], state=st,
            waits=spyrig_overview.waits(st, perms, bool(main is not None and main.idle) or st == "input"),
            agents=sum(1 for n in ns.values() if n.kind == "agent" and n.live),
            cmds=sum(1 for n in ns.values() if n.kind in ("shell", "monitor") and n.live),
            ctx=ctx, ctx_level=level, cost=dsh.session_cost(), last=last_activity(sess), current=current,
            counting=u is not None and not u.caught_up)

    def overview_rows(self) -> list:
        """One row per live session (the `s` list's discovery, live ones only), most recently active first."""
        live, rows = live_session_ids(), []
        home_slug = project_slug(str(Path.home()))
        for sess in sessions():
            if sess.name not in live:
                continue
            tasks = sess / "tasks"
            if tasks == self.tasks:
                ns = self.__dict__.get("_ns_all") or self.__dict__.get("_ns") or self.nodes()
                rows.append(self.overview_row(self, ns, True, home_slug))
                continue
            pv = self.overview_probe(tasks)
            pv.poll()
            rows.append(self.overview_row(pv, pv.nodes(), False, home_slug))
        probes = self.__dict__.get("_ov_probes") or {}
        for gone in [t for t in probes if t.parent.name not in live]:
            del probes[gone]
        return rows

    OVERVIEW_COLS = ("#", "project", "session", "state", "waiting on you", "agents", "cmds", "ctx", "cost", "last active")
    OVERVIEW_DROP = ("#", "cost", "last active", "cmds", "agents", "project", "ctx")   # left out first when the width is short

    def overview_panel(self, avail: int, fresh: bool = True, width: int | None = None) -> Panel:
        ov, now, icons = self.overview, time.time(), self.icon_set()
        if fresh or not ov["at"]:
            ov["rows"], ov["at"] = self.overview_rows(), now
        rows = ov["rows"]
        if ov["i"] is None:
            ov["i"] = next((n for n, r in enumerate(rows) if r.current), 0)
        ov["i"] = max(0, min(ov["i"], len(rows) - 1))
        listed = self.overview_clamp()
        s = ov.get("search")
        searching = s is not None and s.active
        i, cur = ov["i"], self.ic("current")
        room = max(1, avail - 3 - searching)
        ov["room"] = room                      # PgUp / PgDn page by it
        at = listed.index(i) if i in listed else 0
        top = ov["top"] = follow_view(ov.get("top", 0), at, at, room, len(listed))
        shown = [(n, rows[n]) for n in listed[top:top + room]]
        place = {n: p for p, n in enumerate(listed)}   # numbered as listed: 1–9 jump to these
        cells: dict[str, list[Text]] = {c: [] for c in self.OVERVIEW_COLS}
        for n, r in shown:
            st = r.state
            role = self.th[SESSION_ROLE[st]] if st != "active" else self.th["main"]
            for col, cell in zip(self.OVERVIEW_COLS, (
                    Text(str(place[n] + 1), style=role),
                    Text((f"{cur} " if r.current else " " * (cell_len(cur) + 1)) + r.project, style=role),
                    Text(r.title, style=self.th["fg"]),
                    Text(f"{session_mark(st, icons)} {SESSION_LABEL[st]}", style=role),
                    Text(", ".join(r.waits), style=self.th["warn"]),
                    Text(str(r.agents), style=self.th["agent" if r.agents else "dim"]),
                    Text(str(r.cmds), style=self.th["cmd" if r.cmds else "dim"]),
                    Text(f"{r.ctx}%" + ("…" if r.counting else "") if r.ctx is not None else "", style=self.th[r.ctx_level]),
                    Text(money(r.cost, icons) if r.cost is not None and self.opt("cost") else "", style=self.th["dim"]),
                    Text(f"{ago(now - r.last)} ago" if r.last else "", style=self.th["dim"]))):
                cells[col].append(cell)
        # each column as wide as its widest cell (the title and the waits are capped); the session title takes the
        # rest; when that leaves under 16 columns for it, the least needed columns are left out
        want = {c: max([cell_len(c)] + [x.cell_len for x in cells[c]]) for c in self.OVERVIEW_COLS}
        want["waiting on you"] = min(want["waiting on you"], 30)
        want["project"] = min(want["project"], 28)
        cols = list(self.OVERVIEW_COLS)
        inner = (width or 160) - 4
        for drop in self.OVERVIEW_DROP:
            if sum(want[c] + 2 for c in cols if c != "session") + 16 <= inner:
                break
            cols.remove(drop)
        over = sum(want[c] + 2 for c in cols if c != "session") + 16 - inner
        if over > 0:                      # still too wide: what waits is cut short, or left out (the state says that
            want["waiting on you"] -= over                         # something does)
            if want["waiting on you"] < 10:
                cols.remove("waiting on you")
        t = Table.grid(expand=True, padding=(0, 2))
        for col in cols:
            t.add_column(no_wrap=True, overflow="ellipsis", ratio=1 if col == "session" else None,
                         width=None if col == "session" else want[col],
                         justify="right" if col in ("#", "agents", "cmds", "ctx", "cost") else "left")
        t.add_row(*[Text(h, style=self.th["dim"]) for h in cols])
        searched = {"project", "session", "state", "waiting on you"}   # the columns / searches: their matched letters marked
        for k in range(len(shown)):
            oc = [self.mark(cells[c][k], s) if s is not None and c in searched else cells[c][k] for c in cols]
            if shown[k][0] == i and "session" in cols:   # the name only: the session's title, as the tree its label
                c = cols.index("session")
                oc[c] = self.lit_name(oc[c].copy() if isinstance(oc[c], Text) else Text(str(oc[c])))
            t.add_row(*oc, style=self.row_style(None, ("ov", shown[k][0])))
        body = self.list_body(t, s, len(listed), len(rows), "session", room, top, "overview")
        if not rows:
            body = Group(body, Text("no live Claude Code session found", style=self.th["dim"]))
        sub = footer([f"{self.ic('updown')} move", f"{self.ic('enter')} switch", "1–9 jump", "«/» search", "PgUp/PgDn page",
                      f"{cur} current"], self.list_esc(s, "overview"), (width or 160) - 6, range_note(top, room, len(listed)), "overview")
        return self.overlay_box(body, win="overview", title=Text(f" live sessions ({len(rows)}) ", style=self.th["title"]), title_align="left",
                     subtitle=Text(f" {sub} ", style=self.th["dim"]), subtitle_align="right",
                     border_style=self.frame(self.th["main"]), box=getattr(box, self.th["box"]), style=self.base, padding=(0, 1))

    def overview_listed(self) -> list[int]:
        """The overview's rows the / search leaves (indexes into its rows; every row without one): every word in the
        row's project, session id, title, state or what waits on you."""
        ov = self.overview
        rows, s = ov["rows"], ov.get("search")
        if s is None or not s.kept:
            return list(range(len(rows)))
        return [n for n, r in enumerate(rows)
                if s.matches(f"{r.project} {r.tasks.parent.name} {r.title} {r.state} {SESSION_LABEL.get(r.state, '')} {' '.join(r.waits)}")]

    def overview_clamp(self) -> list[int]:
        """The rows listed; the selection moved onto one of them when the search left it out."""
        return clamp_listed(self.overview, self.overview_listed())

    def overview_key(self, k: str) -> bool:
        ov = self.overview
        rows = ov["rows"]
        if ov["i"] is None:
            ov["i"] = next((n for n, r in enumerate(rows) if r.current), 0)
        self.plain_list_key("overview", k, self.overview_listed, "m", lambda n: self.switch_to(rows[n].tasks))
        return True

    # the history (H)
    def timeline_events(self, now: float) -> list:
        """The session's notable events from what is already read: agent starts and reports (or failures), commands
        and monitors started and ended, questions asked, permission prompts (hook events), compactions and errors."""
        E, evs = spyrig_timeline.Event, []
        agents = self.__dict__.get("agents") or {}
        names = {"main": "main"}
        for aid in agents:
            names[aid] = one_line(self.agent_meta(aid).get("description") or aid, 60)
        for r in (w.runs.values() if (w := self.__dict__.get("workflows")) is not None else ()):
            for aid, rec in r.journal.agents.items():   # a workflow's agents: by their labels
                names.setdefault(aid, one_line(rec["label"] or aid, 60))
        # (a workflow agent's commands too: the shown ones, whose transcripts are read)
        trs = [("main", self.main), *agents.items(), *(self.__dict__.get("wf_tr") or {}).items()]
        status, ended = {}, {}
        for _, t in trs:
            status.update(t.status)
            for k, v in t.ended.items():
                ended.setdefault(k, v)
        nodes = self.__dict__.get("_ns_all") or self.__dict__.get("_ns") or {}
        for aid, t in agents.items():
            u = self.usage_of(t)
            try:
                st_ = t.path.stat()
                ctime, mtime = st_.st_ctime, st_.st_mtime
            except OSError:
                ctime = mtime = 0.0
            evs.append(E((u.first_ts if u is not None and u.first_ts else ctime), "agent_start", names[aid], "main", aid))
            if status.get(aid) in ("failed", "error", "killed"):
                evs.append(E(ended.get(aid) or mtime, "agent_failed", names[aid], "main", aid))
            elif t.reported() or getattr(nodes.get(aid), "state", "") == "reported":
                evs.append(E((u.last_ts if u is not None and u.last_ts else mtime), "agent_done", names[aid], "main", aid))
        for owner, t in trs:
            who = names.get(owner, owner)
            for tid, (tool, desc, cmd) in t.bg.items():
                title, mon = one_line(desc or cmd or tid, 80), tool == "Monitor"
                evs.append(E(t.bg_meta.get(tid, {}).get("ts") or 0.0, "mon_start" if mon else "cmd_start", title, who, tid))
                n, s, end = nodes.get(tid), status.get(tid), None
                if n is not None and n.state in ("done", "failed", "dead"):
                    end = (now - n.age, n.state)
                elif s in FINISHED and ended.get(tid):
                    end = (ended[tid], "failed" if s in ("failed", "error") else "dead" if s in ("killed", "stopped") else "done")
                if end and end[0] < now - 1e8:
                    end = None   # its output is gone: no end time
                if end:
                    kind = "cmd_failed" if end[1] == "failed" else ("mon_done" if mon else "cmd_dead" if end[1] == "dead" else "cmd_done")
                    evs.append(E(end[0], kind, title, who, tid))
        if (w := self.__dict__.get("workflows")) is not None:   # workflow runs: started, and how they ended
            wst = self.wf_status()
            for nid in [*w.runs, *w.orphans()]:
                if nid in w.runs:
                    r = w.runs[nid]
                    _st, outcome, age, started = self.wf_run_state(r, wst, now)
                else:
                    r, _st, age, started = self.wf_orphan(nid, wst, now)
                    outcome = _st if _st in ("done", "failed", "stopped") else None
                evs.append(E(started, "wf_start", r.name(), "main", nid))
                if outcome and age < 1e8:
                    evs.append(E(now - age, f"wf_{outcome}", r.name(), "main", nid))
        scans = self.__dict__.setdefault("_tl_q", {})
        scan = scans.setdefault(self.main.path, spyrig_timeline.QuestionScan(self.main.path))
        evs.extend(E(at, "question", text, "main", "main") for at, text in scan.poll())
        if (tail := self.__dict__.get("events")) is not None:
            for ev in spyrig_timeline.read_events(tail.path):
                if classify(ev) == "permission" and (at := epoch(ev.get("ts"))):
                    owner = self.event_owner(ev, True) or "main"
                    evs.append(E(at, "permission", permission_label(ev), names.get(owner, owner), owner))
        for owner, t in trs:
            u, who = self.usage_of(t), names.get(owner, owner)
            if u is None:
                continue
            for at, trigger, pre in u.compactions:
                evs.append(E(at, "compaction", "context compacted" + (f" ({trigger})" if trigger else "")
                             + (f" · {compact(pre)} tokens before" if pre else ""), who, owner))
            for at, kind, text in u.errors:
                evs.append(E(at, "error", f"{kind}: {text}", who, owner))
        return spyrig_timeline.ordered(evs)

    def timeline_lines(self, now: float) -> list[Text]:
        """A line for each event, newest first; the events themselves, line for line, in _tl_events ([]: none)."""
        cache = self.__dict__.get("_tl_cache")
        key = (id(self.__dict__.get("_ns")), self.theme, self.icon_set())
        if cache is not None and cache[0] == key:
            return cache[1]
        th, out, today = self.th, [], datetime.now().date()
        evs = self.timeline_events(now)
        marks = {k: self.ic(m) for k, (m, _, _) in spyrig_timeline.KINDS.items()}
        mw = max(cell_len(g) for g in marks.values())
        lw = max(len(lbl) for _, _, lbl in spyrig_timeline.KINDS.values())
        for e in evs:
            _, role, label = spyrig_timeline.KINDS[e.kind]
            dt = datetime.fromtimestamp(e.at)
            line = Text(f"{dt.strftime('%H:%M:%S') if dt.date() == today else dt.strftime('%m-%d %H:%M'):>11}  ", style=th["dim"])
            g = marks[e.kind]
            line.append(f"{g}{' ' * (mw - cell_len(g))} {label:<{lw}}  ", style=th[role])
            line.append(one_line(e.text, 72), style=th["fg"])   # short, so whose and when stay in view
            line.append((f" · {e.who}" if e.who else "") + f" · {ago(now - e.at)} ago", style=th["dim"])
            out.append(line)
        if not out:
            out.append(Text("  nothing recorded in this session yet", th["dim"]))
        for l in out:
            l.no_wrap, l.overflow = True, "ellipsis"
        self._tl_cache, self._tl_events = (key, out), evs
        return out

    # History is a plain list (the navigation model beside KEY_SCREENS): one row selected, Enter or a double-click opens
    # its process. New events come in at the top, so a selection someone made ("held") stays on its event; until then it
    # is the newest.
    def timeline_listed(self) -> list[int]:
        """The rows the / search leaves (indexes into the events; every row without one)."""
        every, s = self.timeline_lines(time.time()), self.timeline.get("search")
        return [n for n, l in enumerate(every) if s is None or not s.kept or s.matches(l.plain)]

    def timeline_hold(self, i: int) -> None:
        """Row `i` selected by the user: the selection stays on its event."""
        evs = self.__dict__.get("_tl_events") or []
        self.timeline.update(i=i, held=evs[i] if i < len(evs) else None)

    def timeline_clamp(self) -> list[int]:
        """The rows listed, the selection on the event it was on (its row moves down as new ones come in), else on a row
        that is listed."""
        tl, listed = self.timeline, self.timeline_listed()
        held, evs = tl.get("held"), self.__dict__.get("_tl_events") or []
        i = tl.setdefault("i", 0)
        if held is not None and not (i < len(evs) and evs[i] == held):
            # (an end worked out from an output's age moves by moments at each reading: the nearest such event)
            same = [n for n, e in enumerate(evs) if (e.kind, e.text, e.who, e.node) == (held.kind, held.text, held.who, held.node)]
            if same:
                tl["i"] = min(same, key=lambda n: abs(evs[n].at - held.at))
        return clamp_listed(tl, listed)

    def timeline_panel(self, w: int, h: int) -> Panel:
        every, listed = self.timeline_lines(time.time()), self.timeline_clamp()
        tl, evs = self.timeline, self.__dict__.get("_tl_events") or []
        s = tl.get("search")
        searching = s is not None and s.active
        room = max(1, h - 2 - searching)
        tl["room"], tl["total"] = room, len(listed)   # PgUp / PgDn page by it
        at = listed.index(tl["i"]) if tl["i"] in listed else 0
        top = tl["top"] = follow_view(tl.get("top", 0), at, at, room, len(listed))
        inner = w - 4 - (1 if len(listed) > room and room >= 2 else 0)   # borders, padding, the scroll bar
        shown = []
        for n in listed[top:top + room]:
            line = self.mark(every[n], s) if s is not None and s.kept else every[n]
            line = line.copy()
            if evs:                                # a row's click area spans it; the highlight only what happened
                line.append(" " * max(0, inner - line.cell_len))
                if st := self.row_style(None, ("hist", n)):
                    line.stylize(st)
                if n == tl["i"]:
                    a = line.plain.find(one_line(evs[n].text, 72), 13) if n < len(evs) else 0
                    self.lit(line, max(0, a), end=max(0, a) + max(1, len(one_line(evs[n].text, 72)) if n < len(evs) else 1))
            shown.append(line)
        if s is not None and s.kept and not shown:
            shown = [Text("no event matches", style=self.th["dim"])]
        if searching:
            shown.insert(0, self.search_line(s, f"{len(listed)} of {len(every)}" if s.kept else ""))
        body = Text("\n").join(shown)
        body.no_wrap, body.overflow = True, "ellipsis"
        # newest first: Home is the top (the newest event), End the bottom (the oldest); Home / End are positional
        sub = footer([f"{self.ic('updown')} move", f"{self.ic('enter')} open", "PgUp/PgDn page", "Home newest · End oldest",
                      "«/» search"], self.list_esc(s, "timeline"), w - 6, range_note(top, room, len(listed)), "timeline")
        return self.overlay_box(self.with_bar(body, ("timeline",), room, len(listed), top, self.th["title"], searching), win="timeline", title=Text(" history · newest first ", style=self.th["title"]),
                     title_align="left", subtitle=Text(f" {sub} ", style=self.th["dim"]),
                     subtitle_align="right", border_style=self.frame(self.th["main"]), box=getattr(box, self.th["box"]),
                     style=self.base, padding=(0, 1))

    def timeline_key(self, k: str) -> bool:
        tl = self.timeline
        self.timeline_clamp()
        s = tl.get("search")
        typing = s is not None and s.typing        # (a letter typed is text: k, j, < and G too)
        if k == "enter" and not typing:
            return self.timeline_open()
        was, q = tl["i"], s.q if s is not None else ""
        self.plain_list_key("timeline", k if typing else scroll_key(k), self.timeline_listed, "H", lambda n: None, numbered=False)
        s = tl.get("search")
        if s is not None and s.q != q:             # another search starts at its newest match
            tl.update(i=0, top=0, held=None)
            self.timeline_clamp()
        elif k == "home":                          # the newest: it stays the newest as events come in
            tl["held"] = None
        elif tl["i"] != was:
            self.timeline_hold(tl["i"])
        return True

    def timeline_open(self) -> bool:
        """Enter or a double-click on a row: its process's window (drill). A row with no process now (it is no longer
        listed): a message, and history stays."""
        tl, evs = self.timeline, self.__dict__.get("_tl_events") or []
        nid = evs[tl["i"]].node if self.timeline_listed() and tl["i"] < len(evs) else ""
        if not nid or nid not in (self.__dict__.get("_ns_all") or self.__dict__.get("_ns") or {}):
            self.flash("this event's process is no longer listed" if nid else "no process to open here")
            return True
        self.timeline = None                       # (docked, it stays open: docked_key)
        self.drill(nid)
        return True
