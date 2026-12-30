"""Info (i): stories, background tasks, the test lock, and their details."""
from __future__ import annotations

import textwrap, time
from pathlib import Path
from rich.layout import Layout
from rich.text import Text
from rich.cells import cell_len
from rich import box
from spyrig.codes import no_codes
from spyrig.common import hms, ago, tilde, one_line
from spyrig.theme import FINISHED, state_icon
from spyrig.readers import EXIT, HARNESS_EXIT, log_target
from spyrig.procs import copy_to_clipboard
from spyrig.model import progress_text
from spyrig.render import GaugePanel, FastLayout
from spyrig.keyboard import Typed, TEXT_ENTRY
from spyrig.lists import (
    follow_view, grouped_entries, grouped_stops, grouped_step, grouped_wraps, fit_keys, range_note, SCROLL_KEYS, scroll_delta,
    find_matches, light_found, seek_match, find_count, Search)


class InfoMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    def info_lines(self, now: float) -> list[Text]:
        th, out = self.th, []
        srch = self.info_search() or Search()
        q, words, searching = srch.q, srch.q.lower().split(), srch.active
        match = lambda text: all(w in text.lower() for w in words)
        # a / search shows its matches unfolded
        fold = set() if searching else self.__dict__.setdefault("_info_fold", set())
        # what ↑↓ walk, (("head", section) or ("task", n), line): the tasks, and a folded section's heading in its place;
        # an open heading is never a stop (sections fold; only where a stop is needed)
        nav = self._info_nav = []
        def head(sec: str, s: str, n: int) -> bool:
            """A section's heading (▾ open, ▸ folded with how many rows it hides); True while it is open."""
            folded = sec in fold
            self.__dict__.setdefault("_info_heads", {})[sec] = len(out)
            if folded:
                nav.append((("head", sec), len(out)))
            out.append(self.group_head(s, folded, n))
            return not folded
        self._info_heads = {}
        rows = self.bg_rows(now)
        rows = rows if self.uncapped() else rows[:40]   # uncapped: every task
        notes: dict[str, str] = {}   # a row found only in its details: where ("command", "output", "events")

        def task_match(r) -> bool:   # id, description, owner, state, detail; else its details
            label = f"{r[2]} {r[4]} {r[1]} {r[5]} {r[6]}"
            if match(label):
                return True
            task = self.info_task(r[2])
            if task is None:
                return False
            cmd = f"{label} {task['tool']} {task['cmd']}"
            if match(cmd):
                notes[r[2]] = "command"
                return True
            mon = task["tool"] == "Monitor"
            body = [ev for _, ev in task["events"]] if mon else self.info_output(task)[1]
            if match(cmd + "\n" + "\n".join(body)):
                notes[r[2]] = "events" if mon else "output"
                return True
            return False
        hits = [r for r in rows if task_match(r)]
        self._info_hits = len(hits)   # the tasks section's items, folded or not (info_groups)
        if searching:   # the search line on top: what you typed (a cursor while typing) and how many tasks match
            out += [self.search_line(srch, f"{len(hits)} of {len(rows)}"), Text("")]
        # Optional: shown only when some agent's description names a story key (a key like 54-17).
        stories = [(f"  {key:<12} {agents:>3} agent{'s' if agents > 1 else ' '}  {hours:7.1f} h  {pts:>3} pt")
                   for key, agents, hours, pts in self.story_rows()]
        stories = [l for l in stories if match(l)]
        if stories:
            if head("stories", "Stories · agent-hours = each agent's first to last transcript entry · 1 pt = 10 agent-hours, Fibonacci", len(stories)):
                out.extend(self.mark(Text(l, th["fg"]), q) for l in stories)   # the letters / matched, marked
            out.append(Text(""))
        if not head("tasks", "Background tasks & monitors", len(hits)):
            hits = []
        ns = getattr(self, "_ns", None) or {}
        for at, who, tid, tool, desc, state, detail in hits:
            glyph = self.ic("monitor") if tool == "Monitor" else state_icon(state, self.icon_set(), "workflow" if tool == "Workflow" else "shell")
            # a running task's mark spins as its box's does (the same frame, the Spinners setting), padded to the
            # static mark's width so the columns stay put
            if tid in ns and (spin := self.spin_mark(ns[tid])):
                glyph = spin + " " * max(0, cell_len(glyph) - cell_len(spin))
            style = th[self.task_role(state, ns.get(tid))]   # the color its box has
            nav.append((("task", len(self.__dict__.setdefault("_info_rows", []))), len(out)))
            self.__dict__.setdefault("_info_rows", []).append((len(out), tid))   # selectable: ↑↓ or a click shows its details
            self.__dict__.setdefault("_info_bg", {})[tid] = (at, who, tid, tool, desc, state, detail)
            line = Text(f"  {glyph} {tid:<10} ", style)
            line.append(one_line(desc, 50), style)
            self.__dict__.setdefault("_info_name", {})[len(out)] = len(line)   # the name ends here: lit_name lights to it
            line.append(f" · {state}", style)
            if tid in notes:   # found only in its details: where (they show it, found, once opened); before the
                line.append(f" · in {notes[tid]}", th["dim"])   # owner and last line, which the row's end may cut
            line.append(f" · {one_line(who, 30)}" + (f" · {hms(at)}" if at else ""), th["dim"])
            if detail:
                line.append(f" · {detail}", th["dim"])
            out.append(self.mark(line, q))   # the letters / matched, marked
        if not hits and "tasks" not in fold:
            out.append(Text("  no task matches" if words and rows else "  none in this session", th["dim"]))
        info = getattr(self, "lock_info", None)
        if info is not None:   # optional: only when the test lock's file exists (lock_line)
            lock = [(f"  {self.ic('lock_held')} holds   {mode:<5} {who} · {('running ' + ago(age)) if age is not None else ''} · {what}", th["warn"])
                    for mode, who, what, age in info["holders"]]
            lock += [(f"  {self.ic('queued')} waiting {mode:<5} {who} · {('waited ' + ago(age)) if age is not None else ''} · {what}", th["fg"])
                     for mode, who, what, age in info["waiters"]]
            if not lock:
                lock = [("  free", th["done"])]
            lock = [l for l in lock if match(l[0])]
            if lock:
                out.append(Text(""))
                if head("lock", "Test lock · test-lock.sh", len(info["holders"]) + len(info["waiters"])):
                    out.extend(self.mark(Text(l, st), q) for l, st in lock)
        for l in out:
            l.no_wrap, l.overflow = True, "ellipsis"
        return out

    def info_panel(self, w: int, h: int):
        """("I can't just see the info"): the list (stories, tasks and monitors, the test lock); the selected task's
        details are a window of their own, info:details (details_panel), docked under it when it opens, like a process
        window's line and its details: selecting a row (a key or one click) shows its details at once."""
        self._info_rows, self._info_bg, self._info_nav, self._info_name = [], {}, [], {}   # info_lines lists the stops (tasks, folded headings)
        lines = self.info_lines(time.time())
        rows, v = self._info_rows, self.info
        v["i"] = max(0, min(v.get("i", 0), len(rows) - 1))
        if not (v.get("focus") == "details" and rows):
            v["focus"] = "list"
        return self.info_list(lines, rows, w, h)

    def details_panel(self, w: int, h: int):
        """Info's details (info:details): the task selected in its list."""
        rows, v = self.info_targets(), self.info
        if not rows:
            return GaugePanel(Text(" no task", style=self.th["dim"]), title=Text(" details ", style=self.th["title"]),
                              title_align="left", border_style=self.frame(self.th["dim"]),
                              box=getattr(box, self.th["box"]), style=self.base)
        return self.tagged(self.info_details(rows[max(0, min(v.get("i", 0), len(rows) - 1))][1], w, h), pane="details",
                           hit=("idetail",))

    def details_place(self) -> bool:
        """At a frame, info's details open and placed by nobody (info just opened, or after W r): docked at info's
        bottom, the list taking what it needs up to about half, as before they were a window. Not an undo step. Whether
        it docked."""
        desk = self.desk()
        w = desk.win_of(self.DETAILS)
        if self.DETAILS not in self.open_overlays() or w is None or not w.default or desk.host_of(self.DETAILS) is not None:
            return False
        iw = desk.win_of("info")
        h = iw.rect[3] if iw is not None else desk.H - 2
        self._info_rows, self._info_bg, self._info_nav, self._info_name = [], {}, [], {}   # (as info_panel reads them)
        list_h = min(len(self.info_lines(time.time())) + 2, max(5, h // 2))
        return desk.join(self.DETAILS, "info", "bottom", max(.1, min(.9, (h - list_h) / max(1, h))))

    def info_keys_to(self, part: str) -> None:
        """The keys to info's list ("list") or its details ("details", when they are open)."""
        v = self.info
        part = part if part == "list" or self.DETAILS in self.open_overlays() else "list"
        v["focus"] = part
        self.front(self.DETAILS if part == "details" else "info")

    def info_list(self, lines: list, rows: list, w: int, h: int) -> Panel:
        """The info panel's list: its task rows selectable (the highlight and the click area span the row)."""
        v = self.info
        room = max(1, h - 2)
        v["i"] = max(0, min(v.get("i", 0), len(rows) - 1))
        heads = self.__dict__.get("_info_heads") or {}
        head = v.get("head") if v.get("head") in heads else None   # a heading holds the cursor (Tab, a fold or a click)
        cur_at = heads.get(head) if head else (rows[v["i"]][0] if rows else None)
        if cur_at is not None and v.pop("follow", False):   # a key moved the selection: the view follows it (the wheel only scrolls)
            v["top"] = follow_view(v["top"], cur_at, cur_at, room, len(lines))
        v["top"] = max(0, min(v["top"], len(lines) - room))
        top = v["top"]
        inner = w - 4 - (1 if len(lines) > room and room >= 2 else 0)   # borders, padding, the scroll bar
        marked = [(at, not head and n == v["i"], ("info", n)) for n, (at, _tid) in enumerate(rows)]
        marked += [(at, sec == head, ("ihead", sec)) for sec, at in heads.items()]   # a click folds
        names = self.__dict__.get("_info_name") or {}
        for at, lit, hit in marked:
            if at >= len(lines):
                continue
            line = lines[at]
            if line.cell_len < inner:   # the click area spans the row; the highlight only the name, as on every list
                line.append(" " * (inner - line.cell_len))
            if st := self.row_style(None, hit):
                line.stylize(st)
            if lit and (end := names.get(at)) is not None:   # a task: its mark, id and description
                self.lit(line, len(line.plain) - len(line.plain.lstrip()), end=end)
            elif lit:                                        # a heading: its text
                self.lit_name(line)
        body = Text("\n").join(lines[top:top + room])
        body.no_wrap, body.overflow = True, "ellipsis"   # join() drops the lines' no_wrap: a wrapped line would push rows off the bottom
        note = range_note(top, room, len(lines))
        more = f" {note} · " if note else " "
        v["room"], v["total"] = room, len(lines)   # (the view's size and the list's, test_navigation_model)
        ud, lr = self.ic("updown"), self.ic("leftright")
        srch = self.info_search()
        searching = srch is not None and srch.active
        # the shared wording (KEY_SCREENS' model), fitted: the least useful dropped first, the Esc hint last ("Esc clear"
        # while a search is typed or kept: Esc clears it before it closes the panel)
        if searching and srch.typing:
            hints = ["type to search", f"{ud} move", f"{self.ic('enter')} done"]
        elif searching:   # (Tab moves a row while a search shows its matches: no heading is a stop then)
            hints = [f"{ud} move", *([f"{self.ic('enter')} zoom", "«y»/«Y» copy"] if rows else []), "«/» search"]
        elif rows:
            hints = [f"{ud} move", f"{self.ic('enter')} zoom", "«y»/«Y» copy", "Tab group", "«/» search", f"{lr} fold",
                     "«Space» fold", "«-»/«=» all"]
        elif self.__dict__.get("_info_heads"):
            hints = [f"{ud} move", "Tab group", f"{lr} fold", "«/» search", "«-»/«=» all"]
        else:
            hints = [f"{ud} scroll"]
        keys = fit_keys(more, hints, "Esc clear" if searching else self.esc_close("info"), w - 6, "info")
        # the focused pane's border in the title color, as a process window's parts show theirs
        border = self.th["title"] if rows and v.get("focus") != "details" else self.th["main"]
        return self.overlay_box(self.with_bar(body, ("info",), room, len(lines), top, self.th["title"]), win="info", title=Text(" info ", style=self.th["title"]), title_align="left",
                     subtitle=Text(f"{keys} ", style=self.th["dim"]), subtitle_align="right",
                     border_style=self.frame(border), box=getattr(box, self.th["box"]), style=self.base, padding=(0, 1))

    def info_task(self, tid: str) -> dict | None:
        """What the transcripts say about a background command or monitor: its owner, call, launch metadata,
        notified status and end, and a monitor's events. None when no transcript has it."""
        for owner, t in self.bg_owners():
            if tid in t.bg:
                tool, desc, cmd = t.bg[tid]
                who = self.owner_title(owner)
                return dict(t=t, who=who, tool=tool, desc=desc or tid, cmd=cmd, meta=t.bg_meta.get(tid, {}),
                            status=t.status.get(tid, ""), ended=t.ended.get(tid), events=t.events.get(tid, []))
        return self.wf_task(tid)

    def info_output(self, task: dict, n: int = 400) -> tuple[str, list[str]]:
        """(the file, its last n lines) for a task's output: the harness's output file, else the .log the command
        writes; terminal codes dropped, a progress line's last \\r frame kept; never from a .env* file. Read once per change. A
        workflow run's: its box's lines with its whole result (wf_task)."""
        if task.get("lines") is not None:
            return task.get("path", ""), task["lines"]
        meta, cands = task["meta"], []
        if meta.get("out"):
            cands.append(Path(meta["out"]))
        if task["tool"] != "Monitor" and (log := log_target(task["cmd"])) is not None:
            cands.append(log)
        cache = self.__dict__.setdefault("_info_tail", {})
        for p in cands:
            try:
                if p.name.startswith(".env") or p.resolve().name.startswith(".env"):
                    continue
                st = p.stat()
            except OSError:
                continue
            key = (str(p), st.st_size, st.st_mtime)
            if cache.get(str(p), (None,))[0] != key:
                try:
                    with p.open("rb") as f:
                        f.seek(max(0, st.st_size - 64 * 1024))
                        text = f.read().decode("utf-8", "replace")
                except OSError:
                    continue
                lines = [no_codes(l).split("\r")[-1].rstrip() for l in text.splitlines()]
                cache[str(p)] = (key, lines[-n:])
            if cache[str(p)][1] or p == cands[-1]:
                return str(p), cache[str(p)][1]
        return (str(cands[0]) if cands else ""), []

    def info_details(self, tid: str, w: int, h: int) -> Panel:
        """The selected task's details: its title and state, id · tool · owner, when it started and ended (or how
        long it has run), its exit, a monitor's expiry, the full command, its output file, progress, then the tail
        of its output (a monitor: its recent events). The header stays; the output scrolls (⏎ or Tab focuses it)."""
        v, th, now = self.info, self.th, time.time()
        ns = self.__dict__.get("_ns") or {}
        node, task = ns.get(tid), self.info_task(tid)
        row = (self.__dict__.get("_info_bg") or {}).get(tid)
        at, who, _tid, tool, desc, state, detail = row or (0.0, "", tid, "", tid, "", "")
        if task is not None:
            at, who, tool, desc = task["meta"].get("ts", at) or at, task["who"], task["tool"], task["desc"]
        mark = self.ic("monitor") if tool == "Monitor" else state_icon(state, self.icon_set(), "workflow" if tool == "Workflow" else "shell")
        if node is not None and (spin := self.spin_mark(node)):
            mark = spin
        role = th[self.task_role(state, node)]   # the color its box has (and its row in the list)
        inner = max(10, w - 4)
        head: list[Text] = [Text(f"{mark} {desc}", style=f"bold {role}"),
                            Text(f"{tid} · {tool or '?'} · {who or '?'} · {state or '?'}", style=th["dim"])]
        ended = task["ended"] if task else None
        when = []
        if at:
            when.append(f"launched {hms(at)}")
        if ended:
            when.append(f"ended {hms(ended)}" + (f" · took {ago(max(0.0, ended - at))}" if at else ""))
        elif at and state not in FINISHED | {"done", "failed", "expired"}:
            when.append(f"running {ago(max(0.0, now - at))}")
        exit_ = (HARNESS_EXIT.match(detail) or EXIT.match(detail)) if detail else None
        if exit_:
            when.append(f"exit code {exit_.group(1)}")
        if task and task["status"]:
            when.append(f"notified: {task['status']}")
        if task and tool == "Monitor":
            exp = task["meta"].get("expires")
            if exp:
                when.append(f"expires in {ago(exp - now)}" if exp > now else f"expired {hms(exp)}")
            if task["events"]:
                when.append(f"last event {hms(task['events'][-1][0])}")
        if when:
            head.append(Text(" · ".join(when), style=th["fg"]))
        if task and task["cmd"]:   # the full command, wrapped, never cut
            for n, part in enumerate(textwrap.wrap(task["cmd"], max(10, inner - 2), replace_whitespace=False,
                                                   drop_whitespace=False) or [""]):
                head.append(Text(("$ " if n == 0 else "  ") + part, style=th["fg"]))
        path, out = self.info_output(task) if task else ("", [])
        if path:
            head.append(Text(f"{'script' if path.endswith('.js') else 'output'}: {tilde(path)}", style=th["dim"]))   # (a workflow's: its script)
        if node is not None and node.prog and node.prog[1]:
            done_, total = node.prog[0], node.prog[1]
            p = Text.assemble((progress_text(node.prog, self.icon_set()) + (f" · {node.eta}" if node.eta else ""), th["fg"]))
            self.style_bar(p, node, th["fg"], at=0)
            head.append(p)
        if task and tool == "Monitor":
            body_lines = [f"{hms(t_)}  {one_line(ev, 400)}" for t_, ev in task["events"]]
            what = "events"
        else:
            body_lines, what = out, "output"
        room = max(1, h - 2)
        if body_lines and len(head) > max(1, room - 2):   # a short pane: its header's last lines give way to the
            head = head[:max(1, room - 2)]                 # output's newest line (never "10–10 of 10" over nothing)
        oroom = max(1, room - len(head) - 1)
        v["oroom"] = oroom   # the output lines in view: a page of the details' scroll keys (info_key, scroll_delta)
        total = len(body_lines)
        focused = v.get("focus") == "details"
        # the / find: every word, in the header (command, output
        # path) and every output line or event, not only those in view; the current match scrolled into view
        find = self.info_find_seed(tid) if focused else v.get("dfind")
        on = find is not None and find.kept
        nh = len(head)   # the find searches the header lines, then every output line (find_matches over both)
        ms = find_matches(find, [l.plain for l in head] + body_lines) if on else []
        if v.get("dm_tid") != tid:   # another task's details: their first match
            v["dm"], v["dm_tid"] = None, tid
        # the first match: one in the header, else the first at or below the output in view
        start = 0 if any(i < nh for i, _, _ in ms) else nh + max(0, total - v.get("dback", 0) - oroom)
        if (i := seek_match(v, "d", ms, start)) is not None and i >= nh:
            i -= nh
            if not (total - v.get("dback", 0) - oroom <= i < total - v.get("dback", 0)):
                v["dback"] = total - min(total, max(0, i - oroom // 3) + oroom)
        v["dback"] = max(0, min(v.get("dback", 0), max(0, total - oroom)))   # lines back from the newest
        end = total - v["dback"]
        shown = body_lines[max(0, end - oroom):end]
        v["shown_out"] = list(shown)   # y copies these while the details have the focus
        head = light_found(head, 0, ms, v.get("dm"))
        count = find_count(find, v, "d")
        span = f"{max(0, end - oroom) + 1}–{end} of {total}" if total > oroom else f"{total} line{'' if total == 1 else 's'}"
        head.append(Text(f"── {what} · {span} " + ("· newest " if not v["dback"] else "") + (f"· {count} " if count else ""),
                         style=th["dim"]))
        lines = head + light_found([Text(l, style=th["fg"]) for l in shown], nh + max(0, end - oroom), ms, v.get("dm"))
        if not body_lines:
            lines.append(Text("  (nothing yet)" if task else "  (no transcript entry for this task)", style=th["dim"]))
        for l in lines:
            l.no_wrap, l.overflow = True, "ellipsis"
        body = Text("\n").join(lines[:room])
        body.no_wrap, body.overflow = True, "ellipsis"
        ud = self.ic("updown")
        if focused:   # the shared wording, fitted (fit_keys): the Esc hint last, "Esc back" to the list
            typing = find is not None and find.typing
            fkeys = (["type to find", f"{ud} scroll", f"{self.ic('enter')} done"] if typing else
                     [f"{ud} scroll", f"{self.ic('enter')}/«]» next", "«[» previous"] if on else [f"{ud} scroll", "«/» find"])
            sub = " " + fit_keys("", [*fkeys, "PgUp/PgDn page", "End newest", "Tab list", "«y»/«Y» copy/path"],
                                 "Esc clear" if find is not None and find.active else "Esc back", w - 8, "info:details") + " "
        else:
            sub = f" {self.ic('enter')} zoom it " if node is not None else f" {self.ic('enter')} or a click: scroll here "
        border = th["title"] if focused else th["main"]
        title = Text(" details ", style=th["title"])
        if find is not None and find.active:   # what is found: / and the words (a cursor while typing), match N of M
            title.append_text(self.search_line(find, count))
            title.append(" ")
        return GaugePanel(body, title=title, title_align="left",
                          subtitle=Text(sub, style=th["dim"]), subtitle_align="right", border_style=self.frame(border),
                          box=getattr(box, th["box"]), style=self.base, padding=(0, 1),
                          painters=self.frame_painters(self.frame(border), "info:details"),
                          cache=self.frame_cache("text"))   # its Text body: laid out again only when it changes

    def info_find_seed(self, tid: str) -> "Search | None":
        """The details' find, the list's / search carried into it: opening a task's details while the list is
        searched finds the same words there at once (once per task and search: Esc clearing it sticks)."""
        v, ls = self.info, self.info_search()
        q, f = (ls.q if ls is not None else "").strip(), v.get("dfind")
        if q and not ls.typing and (f is None or not f.active) and v.get("dseed") != (tid, q):
            f = v["dfind"] = Search()
            f.q = q
            v.update(dm=0, dm_tid=tid, dseek=True)   # its first match, found and in view
        if q:
            v["dseed"] = (tid, q)
        return f

    def info_find_key(self, k):
        """/ in the info details (focused): find in what they show (find_key, the same find as a process window's
        details and the viewer). While typing the find takes every key but the moves (Tab back to the list ends the typing); kept:
        ⏎ or ] next match, [ previous (n is PgDn, so not n / N), Esc clears it (the next Esc goes back to the list).
        None: the key is the pane's own."""
        return True if self.find_key(self.info, "dfind", "d", k) is not None else None

    def info_search(self) -> "Search | None":
        """The info list's / search (Search, as every screen's), None while the panel is closed or has none."""
        return (getattr(self, "info", None) or {}).get("search")

    def info_groups(self) -> list[tuple[str, list]]:
        """The info list's sections for grouped_step, from its last draw, top to bottom: (section, its items); only the
        tasks are items (("task", n)), the stories and the test lock are text under their headings."""
        heads = self.__dict__.get("_info_heads") or {}
        n = self.__dict__.get("_info_hits", 0)
        return [(sec, [("task", j) for j in range(n)] if sec == "tasks" else []) for sec in sorted(heads, key=heads.get)]

    def info_targets(self) -> list[tuple[int, str]]:
        """The info panel's selectable rows, (line index, task id): from its last draw, else read now."""
        rows = self.__dict__.get("_info_rows")
        if rows is None:
            self._info_rows = []
            self.info_lines(time.time())
            rows = self._info_rows
        return rows

    def info_open(self, tid: str) -> None:
        """⏎ (or a double click) on a task in the info panel: zoom it (its process window, maximized); one with no box
        (aged out of the view) focuses the details pane instead, where its output scrolls. Nothing here opens an editor. """
        ns = self.__dict__.get("_ns") or {}
        if tid not in ns:
            self.info_keys_to("details")
            return
        if self.docked_dialog("info"):   # docked, it stays (plan 4.6): behind the window it opens
            self.give_back("info")
        else:
            self.info = None
        self.drill(tid)

    def info_copy(self, what: str) -> None:
        """y / Y in the info panel: "cmd" the selected task's full
        command line, "out" the output its details pane shows (plain text), "path" its output file's path."""
        rows, v = self.info_targets(), self.info
        if not rows:
            self.flash("nothing to copy here")
            return
        tid = rows[max(0, min(v.get("i", 0), len(rows) - 1))][1]
        if what == "path":
            self.copy_selection(self.task_target(tid))
            return
        if what == "out":
            lines = list(v.get("shown_out") or [])
            text, note = "\n".join(lines), f"{len(lines)} line{'' if len(lines) == 1 else 's'} of output"
        else:
            task = self.info_task(tid)
            text = task["cmd"] if task else ""
            note = one_line(text, 60)
        if not text:
            self.flash("nothing to copy here")
            return
        copy_to_clipboard(text)
        self.flash(f"copied: {note}")

    def info_wraps(self, k: str) -> bool:
        """Whether Tab (Shift+Tab) goes on to the next window: from its details, or from its task list where it would
        go round its sections."""
        v = self.info
        if v.get("focus") == "details":
            return True
        fold, groups, srch = self.__dict__.setdefault("_info_fold", set()), self.info_groups(), self.info_search()
        searching = srch is not None and srch.active
        if not grouped_stops(groups, fold, searching):
            return True
        rows = self.info_targets()
        i = max(0, min(v.get("i", 0), len(rows) - 1)) if rows else 0
        cur = ("head", v["head"]) if v.get("head") in (self.__dict__.get("_info_heads") or {}) else ("task", i)
        return grouped_wraps(groups, fold, cur, k, searching)

    def info_key(self, k: str) -> bool:
        """the info panel's tasks are selected and drilled into like the other screens' rows, their
        details shown below as the selection moves: ↑↓ select, PgUp/PgDn a page, Home/End the first / last, ⏎ zooms
        into the task's box (one with no box: focuses the details). Its sections fold and it navigates like help and
        settings (grouped_step, the model beside KEY_SCREENS): Tab / Shift+Tab go to the next /
        previous section's heading (wrapping; while a search shows its matches, a task); on a heading ← folds, →
        unfolds (open: into its first task), Space or ⏎ toggle; ← or Space on a task folds its section (the cursor
        waits on the heading); ↑↓ never stop on an open heading, a folded one is a stop; - / = (or +) fold / unfold
        all; a click on a heading toggles it and puts the cursor there. y copies the task's command line (the list
        focused) or the output its details show (the details focused); Y copies its output file's path. With the
        details focused (⏎ on a task with no box, or a click on them) ↑↓ PgUp/PgDn scroll its output, Home / End go to
        the oldest / newest line (scroll_delta), and Tab or Esc go back to the list. With nothing to stop on the keys
        scroll the list. / searches the list (Search): a task's id, description, owner, state and last line, else its
        command and output ("· in command", "· in output"); with the details focused / finds in them, the header and
        every output line: ⏎ or ] next match, [ previous (not
        n / N: n is PgDn), Esc clears it first; opening a task's details while the list is searched finds the same
        words there at once."""
        v = self.info
        df = v.get("dfind")
        if v.get("focus") == "details" or (df is not None and df.typing):   # the details' / find first
            if (r := self.info_find_key(k)) is not None:
                return r
        if v.get("focus") != "details":           # the list's / search and its typing (Search; q i ? are typed)
            s = self.search_of(v)
            before = s.q
            if self.list_search_key(v, k):        # Esc clears a kept search first
                if k == "/":
                    v["head"] = None
                if s.q != before:                 # the first match, its details below
                    v.update(i=0, head=None, top=0, focus="list", dback=0)
                    self._info_rows = None
                return True
        if k in ("i", "q", "Q") or (k == "esc" and v.get("focus") != "details"):
            self.info = None
            TEXT_ENTRY.clear()
            return True
        if isinstance(k, str) and not isinstance(k, Typed):   # h j k l as the arrows, z as ⏎ (zoom; a heading: toggle)
            k = {"k": "up", "j": "down", "h": "left", "l": "right", "z": "enter"}.get(k, k)
        rows = self.info_targets()
        if k == "Y":
            self.info_copy("path")
            return True
        if rows and v.get("focus") == "details":
            if k in ("esc", "next", "prev"):
                self.info_keys_to("list")
            elif k in ("enter", "z"):             # the task's own window, as ⏎ on its row
                self.info_open(rows[max(0, min(v.get("i", 0), len(rows) - 1))][1])
            elif k in SCROLL_KEYS:                # up goes back in the output, down towards the newest
                step = scroll_delta(k, v.get("oroom", v.get("room", 10)), 10 ** 6)
                v["dback"] = max(0, v.get("dback", 0) - step)
            elif k == "y":
                self.info_copy("out")
            return True
        fold = self.__dict__.setdefault("_info_fold", set())
        groups = self.info_groups()
        srch = self.info_search()
        searching = srch is not None and srch.active
        if not grouped_stops(groups, fold, searching) and k in SCROLL_KEYS:
            # nothing to stop on: the keys scroll the list
            v["top"] = max(0, v.get("top", 0) + scroll_delta(k, v.get("room", 10), v.get("total", 10 ** 6)))
            return True
        i = max(0, min(v.get("i", 0), len(rows) - 1)) if rows else 0
        heads = self.__dict__.get("_info_heads") or {}
        cur = ("head", v["head"]) if v.get("head") in heads else ("task", i)
        if k == "y":                              # the selected task's command, wherever the cursor is
            if rows:
                self.info_copy("cmd")
            return True
        if k == "enter" and cur[0] == "task" and rows and cur in grouped_entries(groups, fold, searching):
            self.info_open(rows[i][1])
            return True
        before = set(fold)
        new = grouped_step(groups, fold, cur, k, max(1, v.get("room", 10) - 1), searching)
        if new is None:
            return True
        if fold != before:
            self._info_rows = None                # read again: the folded rows are gone (or back)
        if new[0] == "task" and new != ("task", i):
            v["dback"] = 0                        # another task: its details start at the newest output
        v["head"] = new[1] if new[0] == "head" else None
        if new[0] == "task":
            v["i"] = new[1]
        v["follow"] = True
        return True
