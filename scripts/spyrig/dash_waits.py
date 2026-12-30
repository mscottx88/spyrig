"""Everything waiting on you (w), the jump to the next one (!), and the plain lists' keys."""
from __future__ import annotations

import time
from pathlib import Path
from rich.console import Group
from rich.table import Table
from rich.text import Text
from rich import box
from spyrig.common import ago, one_line, epoch, transcript_of, last_activity
from spyrig.attention import events_dir, PeerWaits
from spyrig.procs import pending_question
from spyrig.sessions import sessions, project_slug
from spyrig.keyboard import is_digit_key
from spyrig.lists import (
    follow_view, list_step, range_note, clamp_listed, footer, scrollbar, bar_meta, hscrollbar, with_bar)


class WaitsMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # ---------- everything waiting on you (w) and the jump to the next one (!) ----------
    WAIT_RANK = {"question": 0, "permission": 1, "input": 1, "failed": 2, "unread": 3, "your_turn": 4, "errors": 5}

    def wait_items(self, now: float | None = None) -> list[dict]:
        """Everything waiting on you, this session's and (where known) other live sessions', most urgent first:
        dict(kind, mark, what, where, since, tasks, node, dim)."""
        now = time.time() if now is None else now
        ns, out = getattr(self, "_ns", None) or {}, []
        title = lambda nid: ns[nid].title if nid in ns else "main session"
        here = lambda nid: nid if nid in ns else "main"
        add = lambda **kw: out.append({"tasks": self.tasks, "dim": False, **kw})
        if self.asking() and self.main.asking:
            qs = self.main.asking.get("questions") or []
            q = qs[0] if qs and isinstance(qs[0], dict) else {}
            add(kind="question", mark=self.ic("asking"), what="question: " + one_line(str(q.get("header") or q.get("question") or "?"), 60),
                where="this session · main session", since=epoch(self.main.asking.get("ts")) or now, node="main")
        att = self.__dict__.get("attn")
        if att is not None:
            out += self.attn_items(att, self.tasks, "this session", title, here)
        if self.attn_level() == "all":
            for n in ns.values():
                if (n.live or n.kind == "main" or n.state == "failed") and (e := self.box_errors(n, now)) is not None:
                    errs = n.usage.recent_errors(now)
                    add(kind="errors", mark=self.ic("errors"), what=f"{e[0]} recent error{'s' if e[0] > 1 else ''}" + (" (recovered)" if e[1] else ""),
                        where=f"this session · {n.title}", since=errs[-1][0], node=n.id, dim=e[1])
        out += getattr(self, "_peer_items", [])
        out.sort(key=lambda r: (self.WAIT_RANK.get(r["kind"], 9), r["dim"], r["since"]))
        return out

    def attn_items(self, att: "Attention", tasks: Path, label: str, title, here) -> list[dict]:
        """One session's hook waits as wait items (see wait_items)."""
        out = []
        add = lambda **kw: out.append({"tasks": tasks, "dim": False, **kw})
        for owner, w in att.perm.items():
            add(kind="input" if w.get("input") else "permission", mark=self.ic("permission"),
                what=w["label"] if w.get("input") else f"permission: {w['label']}", where=f"{label} · {title(owner)}",
                since=w["ts"], node=here(owner))
        for owner, f in att.failed.items():
            add(kind="failed", mark=self.ic("failed"), what=f"turn failed: {f['error']}", where=f"{label} · {title(owner)}",
                since=f["ts"], node=here(owner))
        for key, t in att.unread.items():
            add(kind="unread", mark=self.ic("unread"), what="report unread", where=f"{label} · {title(key)}", since=t, node=here(key))
        if att.idle is not None and not att.perm.get("main"):
            add(kind="your_turn", mark=self.ic("your_turn"), what="your turn", where=f"{label} · main session", since=att.idle, node="main")
        return out

    def sessions_now(self) -> list[Path]:
        """sessions(), read once per data refresh (nodes() and peer_waits() both walk them: two globs and a stat of
        every task file each, per refresh); a new refresh, or a patched sessions(), reads again."""
        key = (self.__dict__.get("_tick", 0), sessions)
        got = self.__dict__.get("_sessions_now")
        if got is None or got[0] != key:
            got = self._sessions_now = (key, sessions())
        return got[1]

    def peer_waits(self, now: float) -> list[dict]:
        """Other live sessions' waits: questions always; permission prompts, failed turns, unread reports and your
        turn from their hook events when there are some."""
        if not getattr(self, "gauges", True) or getattr(getattr(self, "a", None), "once", False):
            return []
        peers = self.__dict__.setdefault("_peers", {})
        live = getattr(self, "live", set())
        out, keep = [], set()
        for sess in self.sessions_now():
            if sess.name not in live or sess == self.tasks.parent:
                continue
            keep.add(sess)
            label = f"session {sess.name[:8]} · {sess.parent.name.replace(project_slug(str(Path.home())), '~')}"
            tasks = sess / "tasks"
            if pending_question(transcript_of(sess)):
                out.append({"tasks": tasks, "dim": False, "kind": "question", "mark": self.ic("asking"), "what": "question",
                            "where": label, "since": last_activity(sess), "node": "main"})
            if not (events_dir() / f"{sess.name}.jsonl").exists():
                continue
            pw = peers.get(sess) or peers.setdefault(sess, PeerWaits(sess))
            pw.poll()
            out += self.attn_items(pw.attn, tasks, label, lambda o: "main session" if o == "main" else f"agent {o[:8]}",
                                   lambda o: o)
        for sess in list(peers):
            # (several Dashboards share them: one's own session is the others' peer)
            if sess not in keep and not (sess.name in live and any(m.tasks.parent != sess for m in self.together())):
                del peers[sess]
        return out

    def jump_to(self, item: dict) -> None:
        """Select the box an item is on (a process window had the keys: open the item's, maximized), switching session
        first when it is another one."""
        zoomed = self.__dict__.get("_procs") and self.front_proc() is not None
        if item["tasks"] != self.tasks:
            self.switch_to(item["tasks"])
        ns = getattr(self, "_ns", None) or {}
        node = item["node"]
        if zoomed:
            if node not in ns:   # (a session just switched to: its processes read now, as its first frame would)
                ns = self._ns = self.nodes()
            if node in ns and node != "finished" and self.drill(node):
                return
        if ns and node in ns and ns[node].state == "reported":
            node = "finished"   # folded into the finished agents box
        self.sel = node
        self.front("")
        # as the window list's click: a closed or collapsed box comes back, a minimized session window too (a box id is
        # no Desk pane, so asking the Desk to show it did nothing)
        self.show_pane(node)

    def jump_next(self) -> None:
        """`!`: the next waiting item after the last one jumped to (cycling); recovered errors are skipped."""
        items = [r for r in self.wait_items() if not r["dim"]]
        if not items:
            self.flash("nothing is waiting on you")
            return
        key = lambda r: (str(r["tasks"]), r["kind"], r["node"], r["since"])
        last = getattr(self, "_jump_last", None)
        keys = [key(r) for r in items]
        i = (keys.index(last) + 1) % len(items) if last in keys else 0
        self._jump_last = keys[i]
        self.jump_to(items[i])

    def waits_listed(self, items: list[dict]) -> list[int]:
        """The waiting list's rows the / search leaves (indexes into items; every row without one): every word in
        what waits, where, or its kind."""
        s = (self.__dict__.get("waits") or {}).get("search")
        if s is None or not s.kept:
            return list(range(len(items)))
        return [n for n, r in enumerate(items) if s.matches(f"{r['what']} {r['where']} {r['kind']}")]

    def waits_panel(self, w: int, h: int) -> Panel:
        items, now = self.wait_items(), time.time()
        v = self.waits
        listed = clamp_listed(v, self.waits_listed(items))
        s = v.get("search")
        searching = s is not None and s.active
        t = Table.grid(expand=True, padding=(0, 2))
        for col in ("mark", "what", "where", "age"):
            t.add_column(no_wrap=True, overflow="ellipsis", ratio=1 if col == "where" else None,
                         justify="right" if col == "age" else "left")
        room = max(1, h - 4 - searching)
        v["room"] = room   # PgUp / PgDn page by it
        at = listed.index(v["i"]) if v["i"] in listed else 0
        top = v["top"] = follow_view(v.get("top", 0), at, at, room, len(listed))
        for n in listed[top:top + room]:
            r = items[n]
            style = self.th["dim"] if r["dim"] else self.th["fail"] if r["kind"] in ("failed", "errors") else \
                self.th["warn"] if r["kind"] in ("question", "permission", "input") else self.th["fg"]
            cells = [Text(r["mark"]), Text(r["what"]), Text(r["where"]), Text(ago(max(0.0, now - r["since"])))]
            for c in cells:
                c.stylize(style)
            if s is not None:   # the letters the search matched, in what and where
                cells[1:3] = [self.mark(c, s) for c in cells[1:3]]
            if n == v["i"]:   # the name only: what waits, as the tree lights its label
                cells[1] = self.lit_name(cells[1])
            t.add_row(*cells, style=self.row_style(None, ("wait", n)))
        if not items:
            t.add_row(Text(""), Text("nothing is waiting on you", style=self.th["dim"]), Text(""), Text(""))
        body = self.list_body(t, s, len(listed), len(items), "item", room, top, "waits", header=False)
        hooks = "" if self.hooks_installed() else "hooks not installed: questions and errors only"
        sub = footer([f"{self.ic('updown')} move", f"{self.ic('enter')} jump", "«!» next", "«a» acknowledge", "«/» search",
                      "PgUp/PgDn page", hooks], self.list_esc(s, "waits"), w - 6, range_note(top, room, len(listed)), "waits")
        return self.overlay_box(body, win="waits", title=Text(f" waiting on you · {len(items)} ", style=self.th["title"]), title_align="left",
                     subtitle=Text(f" {sub} ", style=self.th["dim"]), subtitle_align="right",
                     border_style=self.frame(self.th["main"]), box=getattr(box, self.th["box"]), style=self.base, padding=(0, 1))

    def waits_key(self, k: str) -> bool:
        items = self.wait_items()
        got = self.plain_list_key("waits", k, lambda: self.waits_listed(items), "w",
                                  lambda n: self.jump_to(items[n]), numbered=False)
        if got is not None:
            return got
        if k == "a":
            self.acknowledge()
        elif k == "!":
            self.waits = None
            self.jump_next()
        return True

    # ---------- the plain lists: the waiting list (w), the session list (s), the overview (m) ----------
    def plain_list_key(self, name: str, k, listed_of, opener: str, act, numbered: bool = True) -> bool | None:
        """A plain list's keys, one handler for the session list, the overview and the waiting list (the navigation
        model beside KEY_SCREENS): its / search and the typing (Esc clears a kept search first); Esc, q, Q and the key
        that opened it (`opener`) close it; the moves (list_step: ↑↓ clamped, Tab wrapping, Home / End, PgUp / PgDn a
        page); 1–9 the numbered row as listed, acted on (`numbered`); Enter acts on the selected row: the list closes
        and `act(row index)` runs. The state is self.<name> (i, room, search); `listed_of()` gives the rows listed.
        True when the key was the list's, None when it is the screen's own (a, !, d)."""
        state = self.__dict__[name]
        searched = self.list_search_key(state, k)
        listed = clamp_listed(state, listed_of())
        if searched:
            return True
        if k in ("esc", "q", "Q", opener):
            setattr(self, name, None)
            return True
        p = listed.index(state["i"]) if state["i"] in listed else 0
        if (np := list_step(p, len(listed), k, max(1, state.get("room", 11) - 1))) is not None:
            p = np
        elif numbered and isinstance(k, str) and is_digit_key(k) and 1 <= int(k) <= len(listed):
            p, k = int(k) - 1, "enter"   # the number shown: the row's place in the list as listed
        elif k != "enter":
            return None
        if listed:
            state["i"] = listed[p]
            if k == "enter":
                setattr(self, name, None)
                act(state["i"])
        return True

    def list_body(self, table, s: "Search | None", listed: int, total: int, noun: str, room: int, top: int,
                  pane: str, header: bool = True):
        """A plain list's body: the / search line on top while it is typed or kept ("N of M"), the table, "no <noun>
        matches" under it when the search leaves no row, and a scroll bar beside the rows when they overflow (the
        table's column headings, `header`, and the search line have none)."""
        parts = [table]
        if s is not None and s.active:
            parts.insert(0, self.search_line(s, f"{listed} of {total}" if s.kept else ""))
            if s.kept and total and not listed:
                parts.append(Text(f"no {noun} matches", style=self.th["dim"]))
        body = Group(*parts) if len(parts) > 1 else table
        return self.with_bar(body, (pane,), room, listed, top, self.th["title"], lead=(s is not None and s.active) + header)

    def hbar_row(self, pane: tuple, width: int, total: int, first: int, style: str) -> Text | None:
        """The sideways scroll bar under an unwrapped pane (hscrollbar): its cells tagged for the mouse as a scroll
        bar's (bar_press, with the cell's column for a row), kept in _bars as with_bar keeps a bar; None when it all fits."""
        knob = self.ic("bar_thumb")
        bar, bars = hscrollbar(width, total, first, self.ic("hbar_track"), knob), self.__dict__.setdefault("_bars", {})
        if not bar:
            bars.pop(pane, None)
            return None
        bars[pane] = (width, total, first)
        row, tag = Text("", no_wrap=True, overflow="crop"), self.mouse_on()
        for i, c in enumerate(bar):
            row.append(c, style=style if c == knob else self.th["dim"])
            if tag:
                row.stylize(bar_meta(pane, i), i, i + 1)
        return row

    def with_bar(self, body, pane: tuple, height: int, total: int, first: int, style: str, lead: int = 0):
        """with_bar() for a pane showing `height` of its `total` lines from `first` on, below `lead` rows that do not
        scroll. What it shows is kept (_bars) for a press on it: (pane's name, or ("box", node id))."""
        knob = self.ic("bar_thumb")
        bar, bars = scrollbar(height, total, first, self.ic("bar_track"), knob), self.__dict__.setdefault("_bars", {})
        if not bar:
            bars.pop(pane, None)
            return body
        bars[pane] = (height, total, first)
        return with_bar(body, [" "] * lead + bar, style, self.th["dim"], pane if self.mouse_on() else None, knob)

    def list_esc(self, s: "Search | None", name: str | None = None) -> str:
        """A list's last footer hint: "Esc clear" while a search is typed or kept, else "Esc close" (the dialog `name`
        docked: "Esc back", plan 4.6: it stays and gives the keys back)."""
        return "Esc clear" if s is not None and s.active else self.esc_close(name)

    def esc_close(self, name: str | None) -> str:
        """What Esc's last step does in a dialog: closes a floating one, gives a docked one's keys back."""
        return "Esc back" if name is not None and self.docked_dialog(name) else "Esc close"
