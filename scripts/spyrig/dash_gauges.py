"""A box's badges and its token and system gauges."""
from __future__ import annotations

import os, time
from rich.text import Text
from spyrig import motion as motion_fx
from spyrig.common import ago
from spyrig.usage import (
    money, short_model, CTX_FAIL, model_key, context_info, ctx_pct, settings_compact_window, ctx_level, compact)
from spyrig.model import METER_CELLS, TREE_METER_CELLS
from spyrig.system import size
from spyrig.render import FRAME_CACHE_ON


class GaugesMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # ---------- badges (a box's border, beside the gauge) ----------
    IDLE_STATES = ("input", "idle", "waiting", "asking", "reported")

    def badge_items(self, n: Node, now: float) -> list[tuple[Text, Text, bool]]:
        """(full, short, a warning that stays when space is short) per badge, in the order drawn."""
        u, th, items, icons = n.usage, self.th, [], self.icon_set()
        if n.proc is not None and self.system_level() == "all":
            cpu, rss = n.proc
            full = Text()
            if cpu is not None:
                full.append(f"{self.icp('cpu')}{cpu:.0f}%", th["warn" if cpu >= 85 * (os.cpu_count() or 1) else "fg"])
                full.append(" · ", th["dim"])
            full.append(size(rss), th["fg"])
            short = Text(f"{cpu:.0f}% {size(rss)}" if cpu is not None else size(rss), th["fg"])
            items.append((full, short, False))
        if u is not None and self.opt("errors") and (errs := u.recent_errors(now)):
            k, mark = len(errs), self.ic("errors")
            items.append((Text(f"{mark} {k} error{'s' if k > 1 else ''}", th["fail"]), Text(f"{mark}{k}", th["fail"]), True))
        if n.same and self.opt("same_file"):
            k, mark = len(n.same), self.ic("same_file")
            items.append((Text(f"{mark} same file" + (f" ×{k}" if k > 1 else ""), th["warn"]), Text(f"{mark}{k if k > 1 else ''}", th["warn"]), True))
        if u is not None and self.opt("cache_timer") and n.state in self.IDLE_STATES and (left := u.cache_left(now)) is not None:
            mark = self.icp("cache")
            if left > 0:
                style = th["fg"] if left > u.ttl / 2 else th["dim"]
                items.append((Text(f"{mark}cache {ago(left)}", style), Text(f"{mark or 'c'}{ago(left)}", style), False))
            else:
                items.append((Text(f"{mark}cache cold", th["done"]), Text(f"{mark}cold", th["done"]), False))
        if u is not None and u.messages and self.opt("model_badge"):
            model, mark = u.model or n.model, self.icp("model")
            items.append((Text(mark + short_model(model, u.effort), th["dim"]), Text(mark + short_model(model), th["dim"]), False))
        if u is not None and u.messages and self.opt("cost"):
            items.append((Text(money(u.cost, icons), th["dim"]), Text(money(u.cost, icons).split(".")[0], th["dim"]), False))
        return items

    def form_key(self) -> tuple:
        """What a box's border forms (badges, gauge) depend on besides the box's own data, which a data refresh
        rebuilds with the box (a new Node): the theme, icons, colors and the settings that add or drop a part."""
        a = getattr(self, "a", None)
        return (self.theme, id(self.th), self.icon_set(), self.pal() is not None, self.system_level(),
                getattr(a, "context_window", None),
                *(self.opt(k) for k in ("errors", "same_file", "cache_timer", "model_badge", "cost", "runway")))

    def badge_clock(self, n: Node, now: float) -> tuple:
        """Everything a box's badges are drawn from (badge_items): its process figures, same-file count, state, model,
        effort and cost, and what moves with the clock alone (its error count over the last 15 minutes, its cache
        countdown as drawn). Equal values draw equal badges, so a box changed in place (a test, a refresh) is redrawn."""
        u = n.usage
        out = [n.proc, len(n.same or ()), n.state, n.model]
        if u is None:
            return tuple(out)
        out += [u.messages, u.model, u.effort, u.cost]
        if self.opt("errors"):
            out.append(len(u.recent_errors(now)))
        if self.opt("cache_timer") and n.state in self.IDLE_STATES and (left := u.cache_left(now)) is not None:
            out.append((ago(left), left > u.ttl / 2) if left > 0 else "cold")
        return tuple(out)

    def gauge_print(self, n: Node) -> tuple:
        """Everything a box's gauge is drawn from: its model, token figures, cache-hit rate, counting state, the
        session's status-line window and the data refresh (the compaction runway's history moves with it)."""
        u = n.usage
        if u is None:
            return (n.model,)
        return (n.model, u.model, u.messages, u.peak, u.last, u.out, u.tokens_in, u.hit_rate, u.caught_up, u.cwd,
                self.__dict__.get("_tick", 0), id(self.__dict__.get("_line")) if n.kind == "main" else 0)

    def memo_forms(self, n: Node, key: tuple, build):
        """A box's border forms, built once per box (Node: rebuilt at every data refresh) and key, not per frame."""
        if not FRAME_CACHE_ON:
            return build()
        memo = n.__dict__.get("_forms")
        if memo is None:
            memo = n._forms = {}
        got = memo.get(key)
        if got is None:
            if len(memo) > 16:
                memo.clear()
            got = memo[key] = build()
        return got

    def badge_forms(self, n: Node, now: float | None = None) -> list[Text]:
        """Every badge in full, then short, then only the warnings; each padded like a border title."""
        memo = self.__dict__.get("_frame_memo")
        if memo is not None and (got := memo.get(("badges", id(n)))) is not None and got[0] is n:
            return got[1]
        now = time.time() if now is None else now
        got = self.memo_forms(n, ("badges", self.form_key(), self.badge_clock(n, now)), lambda: self._badge_forms(n, now))
        if memo is not None:
            memo[("badges", id(n))] = (n, got)
        return got

    def _badge_forms(self, n: Node, now: float) -> list[Text]:
        items = self.badge_items(n, now)
        sets = [[f for f, _, _ in items], [s for _, s, _ in items], [s for _, s, w in items if w]]
        forms: list[Text] = []
        for parts in sets:
            if parts:
                t = Text.assemble(" ", Text(" · ", self.th["dim"]).join(parts), " ")
                if not forms or t.plain != forms[-1].plain:
                    forms.append(t)
        return forms

    def top_forms(self, n: Node) -> list[Text]:
        """The top border's right-hand text when the gauge is there: badges and gauge together, shortening
        the gauge first, then the badges, then the gauge alone (or the warnings alone)."""
        memo = self.__dict__.get("_frame_memo")
        if memo is not None and (got := memo.get(("top", id(n)))) is not None and got[0] is n:
            return got[1]
        now = time.time()
        got = self.memo_forms(n, ("top", self.form_key(), self.badge_clock(n, now), self.gauge_print(n)),
                              lambda: self._top_forms(n, now))
        if memo is not None:
            memo[("top", id(n))] = (n, got)
        return got

    def _top_forms(self, n: Node, now: float) -> list[Text]:
        g, b = self.gauge_forms(n), self.badge_forms(n, now)
        if not b or not g:
            return g or b
        combos = [(0, 0), (0, 1), (0, 2), (1, 2), (1, 3), (1, 4), (2, 4)]
        sep = Text("· ", self.th["dim"])
        out = [Text.assemble(b[bi], sep, g[gi][1:]) for bi, gi in combos if bi < len(b) and gi < len(g)]
        return out + g[3:] + b[-1:]

    # ---------- token gauges ----------
    def ctx(self, n: Node) -> Ctx:
        """The ctx gauge's scale for a box (context_info): the main session takes the window size from the
        status line when spyrig/statusline.py saved one for this session and model; every box takes the
        auto-compact window from Claude Code's settings (user, then the session folder's project ones)."""
        u = n.usage
        model = n.model if n.model.endswith("[1m]") else (u.model or n.model)
        override = getattr(getattr(self, "a", None), "context_window", None)
        line, line_window = getattr(self, "_line", None) if n.kind == "main" else None, None
        if line and (model_key(str(line.get("model_id") or "")) or "") == (model_key(model) or "?"):
            line_window = line["context_window_size"]
        # the settings files are stat'ed once per data refresh, not on every frame (animation frames redraw often)
        key = (self.__dict__.get("_tick", 0), model, u.cwd)
        cache = self.__dict__.setdefault("_cw_cache", {})
        if key not in cache:
            if len(cache) > 64:
                cache.clear()
            cache[key] = settings_compact_window(model, u.cwd)
        cw, src = cache[key]
        return context_info(model, u.peak, override, line_window, cw, src)

    def has_gauge(self, n: Node) -> bool:
        return n.usage is not None and n.usage.messages > 0

    def ctx_text(self, n: Node, width: int = METER_CELLS) -> Text:
        """`ctx ▓▓▓▓▓░░░ 62%`, coloured by how close the context is to full."""
        c = self.ctx(n)
        frac = c.frac(n.usage.last)
        style = self.th[ctx_level(frac)]
        t = Text("ctx ", style=self.th["dim"])
        pal = self.pal()   # truecolor: each filled cell shades green -> amber -> red along the bar
        t.append_text(self.meter(frac, width, pal.gauge if pal else None, style))
        t.append(f" {ctx_pct(n.usage.last, c.compact_at)}%", style=style)
        return t

    def sys_meter(self, frac: float, kind: str, role: str) -> Text:
        """A header reading's bar (System style: bars): the tree's short ctx meter, shading green -> amber at 85 % ->
        red at 95 %, the levels sys_level colors the figures by (truecolor; else the reading's role, solid)."""
        pal = self.pal()
        stops = None
        if pal is not None:
            green, red = pal.gauge[0][1], pal.gauge[2][1]
            stops = ((0.0, green), (0.85, pal.warn), (0.95, red if kind != "cpu" else pal.warn), (1.0, red if kind != "cpu" else pal.warn))
        return self.meter(frac, TREE_METER_CELLS, stops, role)

    def meter(self, frac: float, width: int, stops: tuple | None, style: str) -> Text:
        """One bar (the ctx gauge; progress_text draws a progress bar's same cells): `width` cells, filled then empty;
        with stops (truecolor) each filled cell takes its place on one scale over the whole width, so the tip's color
        says how far it is; else `style`, solid."""
        filled = round(max(0.0, min(frac, 1.0)) * width)
        full, t = self.ic("gauge_full"), Text()
        if stops and filled:
            for st in motion_fx.ramp(stops, width)[:filled]:
                t.append(full, style=st)
        else:
            t.append(full * filled, style=style)
        t.append(self.ic("bar_empty") * (width - filled), style=style)
        return t

    def gauge_line(self, n: Node) -> Text | None:
        """The compact gauge row of a box: context fill, tokens out / in, cache-hit rate."""
        if not self.has_gauge(n):
            return None
        u = n.usage
        t = self.ctx_text(n)
        t.append(f" · out {compact(u.out)} · in {compact(u.tokens_in)}", style=self.th["dim"])
        if u.hit_rate is not None:
            t.append(f" · cache {u.hit_rate * 100:.0f}%", style=self.th["dim"])
        if self.opt("runway") and (r := u.runway(self.ctx(n).compact_at)) is not None:
            t.append(f" · {self.icp('compaction_soon')}compacts in ~{r} replies", style=self.th["warn" if r <= 5 else "dim"])
        if not u.caught_up:
            t.append(" · counting…", style=self.th["dim"])
        return t

    def gauge_forms(self, n: Node) -> list[Text]:
        """The gauge for a box's top border, fullest first: the panel draws the first that fits.
        Each is padded by a space either side so it reads as a title on the border."""
        return self.memo_forms(n, ("gauge", self.form_key(), self.gauge_print(n)), lambda: self._gauge_forms(n))

    def _gauge_forms(self, n: Node) -> list[Text]:
        if not self.has_gauge(n):
            return []
        u = n.usage
        full = self.gauge_line(n)
        tokens = self.ctx_text(n)
        tokens.append(f" · out {compact(u.out)} · in {compact(u.tokens_in)}", style=self.th["dim"])
        if self.opt("runway") and (r := u.runway(self.ctx(n).compact_at)) is not None:
            tokens.append(f" · {self.icp('compaction_soon')}~{r} to compact", style=self.th["warn" if r <= 5 else "dim"])
        c = self.ctx(n)
        frac = c.frac(u.last)
        pct = Text("ctx ", style=self.th["dim"])
        pct.append(f"{ctx_pct(u.last, c.compact_at)}%", style=self.th[ctx_level(frac)])
        forms = [full, tokens, self.ctx_text(n), self.ctx_text(n, 4), pct]
        return [Text.assemble(" ", f, " ") for f in forms]

    def gauge_full(self, n: Node) -> list[Text]:
        """A process window's two gauge rows (its listing's header): every figure in full."""
        if not self.has_gauge(n):
            return []
        u, c = n.usage, self.ctx(n)
        frac = c.frac(u.last)
        one = self.ctx_text(n, 24)
        one.append(f" · {u.last:,} of {c.compact_at:,} tokens to auto-compact", style=self.th[ctx_level(frac)])
        if frac > CTX_FAIL:
            one.append(" · near auto-compact", style=self.th["fail"])
        one.append(f" · window {c.window:,} · peak {u.peak:,} · {u.model or n.model or 'model ?'}", style=self.th["dim"])
        two = Text(f"out {u.out:,}" + (f" (thinking {u.thinking:,})" if u.thinking else ""), style=self.th["fg"])
        two.append(f" · in {u.tokens_in:,}", style=self.th["fg"])
        if u.hit_rate is not None:
            two.append(f" · cache hit {u.hit_rate * 100:.1f}%", style=self.th["fg"])
        two.append(("" if u.caught_up else " · counting…") + f" · {u.messages:,} replies · in = {compact(u.fresh_in)} uncached + "
                   f"{compact(u.cache_write)} cache write + {compact(u.cache_read)} cache read", style=self.th["dim"])
        src = Text(f"ctx source: {c.source()}", style=self.th["dim"])
        for r in (one, two, src):
            r.no_wrap, r.overflow = True, "ellipsis"
        return [one, two, src]
