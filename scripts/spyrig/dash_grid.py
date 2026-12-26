"""The grid of boxes and a box's contents: the panel, the listing header, story and background rows."""
from __future__ import annotations

import time
from rich.text import Text
from rich import box
from spyrig.common import hms, ago
from spyrig.theme import as_border, FINISHED, state_icon
from spyrig.usage import money, ERROR_WINDOW, compact
from spyrig.readers import EXIT, HARNESS_EXIT, log_target
from spyrig.procs import story_key, story_points, last_line
from spyrig.model import Node
from spyrig.render import text_sig, GaugePanel
from spyrig.lists import scrollbar


class GridMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    def grid(self, ns: dict[str, Node], width: int, avail: int):
        """The grid's windows in width x avail cells, and how many pages its boxes take."""
        return self.workspace(ns, width, avail), len(self.per_page)

    def grid_boxes(self, ns: dict[str, Node]) -> None:
        """The grid's boxes (_boxes) and what the keys move through (order: not the closed ones)."""
        main = ns["main"]
        agents = sorted((n for n in ns.values() if n.kind == "agent" and n.state != "reported"), key=self.order_key)
        shells = sorted((n for n in ns.values() if n.kind == "shell" and n.boxed), key=lambda n: (n.finished, *self.order_key(n)))
        flows = sorted((n for n in ns.values() if n.kind == "workflow"), key=lambda n: (n.finished, *self.order_key(n)))
        boxes = [main, *[s for s in shells if not s.finished], *[f for f in flows if not f.finished], *agents,
                 *[f for f in flows if f.finished], *[s for s in shells if s.finished]]
        reported = [n for n in ns.values() if n.state == "reported"]
        if reported:
            lines = []
            for r in sorted(reported, key=self.order_key):
                t = Text(f"{self.ic('reported')} {r.title}", style=self.th["done"]); t.append(f" · {ago(r.age)} ago", style=self.th["dim"])
                if r.unread:
                    t.append(f" · {self.ic('unread')} report unread", style=self.th["warn"])
                lines.append(t)
            # its age: the newest report's (it was always 0: "done 0s ago")
            boxes.append(Node("finished", "finished", f"finished agents ({len(reported)})", None, "done",
                              min(r.age for r in reported), lines))
        self._boxes = {b.id: b for b in boxes}
        self.order = [b.id for b in boxes if b.id not in self.shut()]
        # (every box closed: none in the grid, and the session's window says so, NO_BOX; the window list brings one
        # back. Every box closed is a box closed as any other, the last one too)
        if self.order and self.sel not in self.order and not (self.__dict__.get("sidebar") and self.sel in ns):
            self.sel = self.order[0]                    # (the sidebar lists processes with no box)



    def grid_move(self, k: str) -> bool:
        """Arrows in the grid: to the nearest box that way on the screen (the one that faces the selected one most; the
        first on a tie); ↑ ↓ past the page's end go to the page before or after. False when no layout is known."""
        # (shared borders: boxes overlap by the line they share, so each is taken one cell less each way)
        rects = {p: (x, y, w - 1, h - 1) for p, (x, y, w, h) in (self.__dict__.get("_rects") or {}).items() if p in self.order}
        if self.sel in rects:
            x, y, w, h = rects[self.sel]
            side = k in ("left", "right")
            best = []
            for p, (a, b, c, e) in rects.items():
                near = {"left": x - a, "right": a + c - x - w, "up": y - b, "down": b + e - y - h}[k]
                if p == self.sel or near <= 0:
                    continue
                apart = max(b - y - h, y - b - e) if side else max(a - x - w, x - a - c)   # below 0: they face each other
                gap = {"left": x - a - c, "right": a - x - w, "up": y - b - e, "down": b - y - h}[k]
                best.append((apart >= 0, max(0, gap), round(apart / 4), b if side else a, p))   # (a cell of rounding is a tie)
            if best:
                self.sel = min(best)[4]
                return True
            at = self.page + (1 if k == "down" else -1)
            if not side and 0 <= at < len(self.per_page):
                self.focus_pane(self.per_page[at][0 if k == "down" else -1])
        return bool(rects)

    def box_line(self, nid: str) -> int | None:
        """The line clicked in box `nid` (lit; Enter opens the box's process window with the cursor on it), None: none,
        or the box is not the selected one (a click selects, a double-click or Enter opens)."""
        bl = self.__dict__.get("_box_line")
        return bl[1] if bl is not None and bl[0] == nid == self.sel else None

    def panel(self, ns: dict[str, Node], n: Node, h: int, scroll: int = 0) -> Panel:
        """A process box, `h` rows high."""
        kids, body = self.box_lines(ns, n)
        if scroll:
            scroll += self.box_anchor(n)       # scrolled back: new lines below leave the view where it is
        else:
            self.box_anchor(n)
        room = max(1, h - 2)
        kids = kids[:max(0, room - 1)] if len(kids) >= room else kids
        rest = room - len(kids)
        scroll = max(0, min(scroll, len(body) - rest))   # never past the first line
        back = self.__dict__.get("box_back")
        if back and n.id in back:   # keep the wheel's offset clamped too, so scrolling down answers at once
            back[n.id] = scroll
        end = len(body) - scroll
        shown = kids + body[max(0, end - rest):max(0, end)]
        if (bl := self.__dict__.get("_box_line")) is not None and bl[0] != self.sel:
            self._box_line = bl = None             # (another box selected since: the line clicked is let go)
        if bl is not None and bl[0] == n.id and max(0, end - rest) <= bl[1] < max(0, end):
            i = len(kids) + bl[1] - max(0, end - rest)   # the line clicked, lit as a list's selected row
            shown[i] = self.lit(shown[i].copy())
        # what a click on a row means: the box's first body row shows body[first] (a click selects that line, a double-click opens it)
        self.__dict__.setdefault("_box_rows", {})[n.id] = (len(kids), max(0, end - rest), max(0, min(rest, end)))
        txt = Text("\n").join(shown) if shown else Text(" ")
        txt.no_wrap, txt.overflow = True, "ellipsis"
        role = self.th[self.role(n)]
        # bar over the body rows only (the nested command lines above it do not scroll)
        bar = scrollbar(rest, len(body), max(0, end - rest), self.ic("bar_track"), self.ic("bar_thumb"))
        body_key = None   # a Text body is keyed by its own signature (GaugePanel); a body with a scroll bar by this
        if bar:
            body_key = ("bar", n.id if self.mouse_on() else None, text_sig(txt), tuple(bar), len(kids), role, self.th["dim"])   # its cells name the box
            txt = self.with_bar(txt, ("box", n.id), rest, len(body), max(0, end - rest), as_border(role), lead=len(kids))
        sel = n.id == self.sel
        icons, pick = self.icon_set(), self.icp("selected") if sel else ""
        spin = self.spin_mark(n)
        # its state's mark ahead of its name, the spinner while it runs:
        # with shared borders its status is a tail on the line it shares, which gives way to the names there
        title = Text(f" {pick}{spin or state_icon(n.state, icons, n.kind)} {n.title} ",
                     style=("reverse " if sel else "") + self.th["title"])
        border = self.th["title"] if sel else as_border(role)
        # the role as the first span, not the Text's style: rich's panel border (align_text) lays a Text's own style
        # last, over every span, which turned the bar's gradient one flat color (owner screenshot)
        def fitted(room: int, n=n, icons=icons, spin=spin, role=role) -> Text:   # the status, its parts that fit
            t = Text.assemble((f" {n.sub(icons, spin, max(1, room - 2))} ", role))
            self.style_bar(t, n, role)
            return t
        sub = Text.assemble((f" {n.sub(icons, spin)} ", role))
        self.style_bar(sub, n, role)
        plain_sub = True   # the status alone (no wait or signal before it): refitted when the border is short
        if n.state == "asking" or n.perm:   # blink or pulse (motion setting), then a steady reverse highlight
            keys = [self.ask_key() if n.state == "asking" else n.perm_key]
            lit = bool(n.perm) or self.attn_level() != "off"
            hl = lambda st: self.wait_style(keys, st) if lit else st
            mark = self.ic("asking" if n.state == "asking" else "permission")
            title = Text(f" {pick}{mark} {n.title} ", style=hl(self.th["warn"]))
            sub = Text(f" {n.sub(icons) if n.state == 'asking' else self.ic('permission') + (' ' if n.perm.startswith('MCP input') else ' permission: ') + n.perm} ",
                       style=hl(self.th["warn"]))
            border = hl(self.th["warn"].replace("reverse ", ""))
            plain_sub = False
        if n.unread:   # quieter: a mark in the title, no blink
            mark = self.ic("unread")
            title.append((f"{mark} report unread" if n.kind != "main" else
                          f"{mark} {n.unread} unread report{'s' if n.unread > 1 else ''}") + " ", style=self.th["warn"])
        if n.idle:
            sub = Text.assemble(Text(f" {self.ic('your_turn')} your turn ", style=self.th["dim"]), sub)
        if n.turn_failed:
            sub = Text.assemble(Text(f" {self.ic('failed')} turn failed: {n.turn_failed} ", style=self.th["fail"]), sub)
        if n.compacting:
            c = n.compacting if n.compacting != "…" else ""
            sub = Text.assemble(Text(f" {self.ic('compacted')} compacting{f' ({c})' if c else ''}… ", style=self.th["warn"]), sub)
        plain_sub = plain_sub and not (n.idle or n.turn_failed or n.compacting)
        if (em := self.error_mark(n)) is not None:
            title.append_text(Text.assemble(em, " "))
        if sel and not (n.state == "asking" or n.perm):   # one color: the badges (unread, errors) too, not striped
            self.lit(title, role="title")
        at = getattr(self, "gauge_at", "top")
        # the main session's box at home in the grid: its window's title line shows its figures (doc_title), so the
        # box does not repeat them
        said = self.part_window(n.id) is None and \
            (n.kind == "main" or self.__dict__.get("_grid_alone") == n.id)
        out = GaugePanel(txt, title=title, title_align="left", subtitle=sub, subtitle_align="right",
                          border_style=self.frame(border), box=getattr(box, self.th["box"]), style=self.base,
                          gauge=([] if said else self.top_forms(n)) if at == "top" else self.gauge_forms(n), gauge_at=at,
                          badges=[] if said else self.badge_forms(n), painters=self.box_painters(ns, n, border, role),
                          cache=self.frame_cache(), body_key=body_key)
        if plain_sub:
            out.fit_sub = fitted
        return out

    def box_painters(self, ns: dict[str, Node], n: Node, border, role: str) -> list:
        """A process box's painters: its gradient (in its state's colour), then the sweep or the comet over it."""
        grad = self.gradient_of(border)
        motion = self.border_painters(ns, n, border if isinstance(border, str) else role, grad)
        return [f for f in (self.gradient_painter(grad), *motion) if f is not None]

    def asking(self) -> bool:
        return getattr(self, "state", "") == "asking"

    def blink_on(self) -> bool:
        """Whether the waits are drawn in reverse video now: by the motion setting, unless acknowledged (`a`)."""
        return self.highlight(self.wait_keys())



    LIST_KEEP = 3   # the list lines a listing keeps under its header: header rows give way first

    def listing_head(self, n: Node, width: int, rows: int) -> list[Text]:
        """The listing's header: the process's figures (gauge_full, zoom_rows), each
        cut to `width` cells, for a listing `rows` rows high inside its borders. It keeps LIST_KEEP list lines: the
        figures drop from the bottom to make room, and the rule under them goes with the last one. No rule here: the
        caller draws it (listing_rule), once it knows whether a scroll bar takes a column."""
        room = rows - self.LIST_KEEP - 1
        if room <= 0:
            return []
        head = []
        for r in (self.gauge_full(n) + self.zoom_rows(n, time.time()))[:room]:
            head.append(r.copy())
            head[-1].no_wrap = True
            head[-1].truncate(max(1, width), overflow="ellipsis")
        return head

    def listing_rule(self, width: int, role: str) -> Text:
        """The line between a listing's header and its list: the theme's own horizontal line."""
        return Text(getattr(box, self.th["box"]).top * max(1, width), style=as_border(role))

    def zoom_rows(self, n: Node, now: float) -> list[Text]:
        """A process window's detail rows under the gauge: model and cost, compaction ETA and history, the prompt
        cache, files shared with another live agent, recent errors."""
        th, rows, u = self.th, [], n.usage
        if u is not None and u.messages:
            r = Text(f"{self.icp('model')}model {u.model or n.model or '?'}" + (f" · effort {u.effort}" if u.effort else ""), th["fg"])
            if self.opt("cost"):
                r.append(f" · {money(u.cost, self.icon_set())} at API list prices over {u.messages:,} replies", th["fg"])
                if u.unpriced:
                    r.append(f" ({u.unpriced} with no price)", th["dim"])
            rows.append(r)
            parts = []
            if self.opt("runway"):
                rw = u.runway(self.ctx(n).compact_at)
                parts.append(f"{self.icp('compaction_soon')}compacts in ~{rw} replies at the recent growth" if rw is not None
                             else "compaction ETA: growth not steady yet")
            if u.compactions:
                t, trig, pre = u.compactions[-1]
                parts.append(f"{self.ic('compacted')} compacted {len(u.compactions)}× · last {hms(t)}" + (f" {trig}" if trig else "") +
                             (f", {compact(pre)} tokens before" if pre else ""))
            if self.opt("cache_timer") and (left := u.cache_left(now)) is not None:
                ttl = "1 h" if u.ttl >= 3600 else "5 min"
                parts.append(self.icp("cache") + (f"prompt cache {ago(left)} left ({ttl} TTL)" if left > 0 else f"prompt cache cold for {ago(-left)}"))
            if parts:
                rows.append(Text(" · ".join(parts), th["dim"]))
        if self.opt("same_file"):
            for p, others in n.same[:4]:
                rows.append(Text(f"{self.ic('same_file')} same file as {', '.join(others)}: {p}", th["warn"]))
        if u is not None and self.opt("errors") and (errs := u.recent_errors(now)):
            api = sum(1 for e in errs if e[1] == "api")
            rows.append(Text(f"{self.ic('errors')} {len(errs)} error{'s' if len(errs) > 1 else ''} in the last {ERROR_WINDOW // 60} min"
                             f" · {api} API · {len(errs) - api} tool", th["fail"]))
            for t, kind, text in errs[-3:]:
                rows.append(Text(f"  {hms(t)} {kind}: {text}", th["dim"]))
        for r in rows:
            r.no_wrap, r.overflow = True, "ellipsis"
        return rows

    # ---------- info (i): stories, background tasks, test lock ----------
    def story_rows(self) -> list[tuple[str, int, float, int]]:
        """(story key, agents, agent-hours, points) over every agent of the session whose description names one."""
        per: dict[str, list] = {}
        for aid, t in (self.__dict__.get("agents") or {}).items():
            key = story_key(str(self.agent_meta(aid).get("description") or ""))
            u = self.usage_of(t)
            if not key or u is None:
                continue
            span = (u.last_ts - u.first_ts) if u.first_ts is not None and u.last_ts is not None else 0.0
            row = per.setdefault(key, [0, 0.0])
            row[0] += 1
            row[1] += span / 3600
        return sorted((k, v[0], v[1], story_points(v[1])) for k, v in per.items())

    def bg_owners(self) -> list[tuple]:
        """(owner, transcript) of everything that launches background commands and monitors: the main session, its
        subagents and the shown workflow runs' agents."""
        return [("main", self.main), *(self.__dict__.get("agents") or {}).items(), *(self.__dict__.get("wf_tr") or {}).items()]

    def owner_title(self, owner: str) -> str:
        """An owner's name in the info list: main, a subagent's description, a workflow agent's label."""
        if owner == "main":
            return "main"
        if owner in (self.__dict__.get("agents") or {}):
            return str(self.agent_meta(owner).get("description") or owner)
        w = self.__dict__.get("workflows")
        for r in (w.runs.values() if w is not None else ()):
            if owner in r.journal.agents:
                return r.journal.agents[owner]["label"] or owner
        return owner

    def bg_rows(self, now: float) -> list[tuple]:
        """(launched, owner, id, tool, description, state, detail) for every background command and monitor. One with a
        box has its box's state; one with no box and no notice has ended (a live one always has a box, whatever the /
        filter hides): done when its agent reported, else dead, as shell_node says. Never running, which it would show
        with a still mark."""
        status, rows = dict(self.main.status), []
        known = self.__dict__.get("_ns_all")
        ns = known or getattr(self, "_ns", None) or {}
        owners = self.bg_owners()
        for _o, t in owners[1:]:
            status.update(t.status)
        for owner, t in owners:
            who = self.owner_title(owner)
            for tid, (tool, desc, cmd) in t.bg.items():
                meta, st = t.bg_meta.get(tid, {}), status.get(tid, "")
                if tool == "Monitor":
                    exp = meta.get("expires")
                    state = st if st in FINISHED else "expired" if exp and exp < now else "watching"
                    detail = f"expires in {ago(exp - now)}" if state == "watching" and exp else ""
                else:
                    n = ns.get(tid)
                    gone = "running" if known is None else "done" if owner != "main" and t.reported() else "dead"
                    # a notified one with no box: in its box's words (done or failed), not the notice's ("completed")
                    state = n.state if n is not None else ("failed" if st in ("failed", "error") else "done") \
                        if st in FINISHED else gone
                    detail = last_line(meta.get("out"))
                    if not detail and (log := log_target(cmd)) is not None:
                        detail = last_line(str(log))
                    if state not in FINISHED | {"done", "failed"} and (mx := HARNESS_EXIT.match(detail) or EXIT.match(detail)):
                        state = "done" if mx.group(1) == "0" else "failed"   # its exit line, though no notice was read
                rows.append((meta.get("ts", 0.0), who, tid, tool, desc or tid, state, detail))
        rows.extend(self.wf_info_rows(status, ns, now))
        return sorted(rows, key=lambda r: -r[0])
