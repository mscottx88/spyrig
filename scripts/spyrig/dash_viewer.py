"""Acting on the selection (e, y) and e's viewer."""
from __future__ import annotations

import io, shlex, time
from pathlib import Path
from rich.console import Console
from rich.text import Text
from rich.cells import cell_len
from rich import box
from spyrig.common import one_line
from spyrig.readers import log_target, FileView
from spyrig.procs import open_in_editor, copy_to_clipboard
from spyrig.keyboard import FLASH_SECS
from spyrig.lists import (
    range_note, scroll_delta, scroll_key, footer, find_matches, light_found, seek_match, find_count, match_dx, hcut,
    Search)


class ViewerMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # ---------- acting on the selection (e opens it in VS Code, y copies it) ----------
    def selection_target(self) -> tuple[Path | None, str]:
        """(the file behind the selected box, what y copies). The main session: its transcript, and the command that
        resumes it (`cd <its folder> && claude --resume <id>` when its folder is known); an agent: its transcript; a
        background command: the .log it writes, else its tasks/<id>.output; a monitor: its output file, else its owner's
        transcript. (None, "") for anything else (the folded finished agents)."""
        sel, sid = getattr(self, "sel", None), self.tasks.parent.name
        if sel == "main":
            u = self.usage_of(self.main)
            cwd = getattr(u, "cwd", "") if u is not None else ""
            return self.main.path, (f"cd {shlex.quote(cwd)} && " if cwd else "") + f"claude --resume {sid}"
        if sel in self.agents:
            return self.agents[sel].path, str(self.agents[sel].path)
        if sel in (self.__dict__.get("wf_tr") or {}):   # a workflow's agent: its transcript
            return self.wf_tr[sel].path, str(self.wf_tr[sel].path)
        return self.task_target(sel)

    def task_target(self, tid) -> tuple[Path | None, str]:
        """(the file behind a background command or monitor, what y copies): a command's .log, else its
        tasks/<id>.output; a monitor's output file, else its owner's transcript. (None, "") when no such task."""
        for _o, owner in self.bg_owners():
            if tid in owner.bg:
                tool, _desc, cmd = owner.bg[tid]
                out = self.tasks / f"{tid}.output"
                p = (log_target(cmd) or out) if tool != "Monitor" else (out if out.exists() else owner.path)
                return p, str(p)
        if (p := self.wf_file(tid)) is not None:
            return p, str(p)
        return None, ""

    def flash(self, text: str, secs: float | None = None) -> None:
        """Say what a key did, for FLASH_SECS (or `secs`): where, the Messages setting (message_marks). A new message
        replaces the one showing and starts its animation over."""
        now = time.time()
        self._flash = (text, now + (FLASH_SECS if secs is None else secs), now)

    def flash_now(self, now: float | None = None) -> tuple[str, float, float] | None:
        """(the message, seconds since it was said, its whole life) while it shows, else None."""
        f = self.__dict__.get("_flash")
        now = time.time() if now is None else now
        if not f or now >= f[1]:
            return None
        t0 = f[2] if len(f) > 2 else f[1] - FLASH_SECS
        return f[0], now - t0, f[1] - t0

    def flash_text(self) -> str | None:
        f = self.__dict__.get("_flash")
        return f[0] if f and time.time() < f[1] else None

    def flash_left(self) -> float | None:
        """Seconds until the flash note goes (the loop redraws then), None when none shows."""
        f = self.__dict__.get("_flash")
        return max(0.05, f[1] - time.time()) if f and time.time() < f[1] else None

    # ---------- e's viewer: the selected box's whole file, here ----------
    def open_viewer(self) -> None:
        """e on a box, a sidebar row or a process window: the selected box's file in a viewer
        over the screen (selection_target: a transcript, a command's log or output, a monitor's output), following its
        new lines; E there opens it in VS Code."""
        path, _ = self.selection_target()
        if path is None:
            self.flash("nothing to show here")
            return
        sel = getattr(self, "sel", None)
        n = (self.__dict__.get("_ns") or {}).get(sel)
        fv = self.open_viewer_file(path, "")
        self.viewer["what"] = ("transcript · " if fv.transcript else "output · ") + (n.title if n is not None else str(sel or ""))
        self.front("viewer")   # (a window clicked after it may cover it, window contract D2: e brings it forward)

    def open_viewer_file(self, path, what: str) -> "FileView":
        """The viewer on `path`, titled `what` (its kind and the process's name), following its new lines: as e opens
        it, and at the next start for a viewer saved docked (open_saved_group). Returns its file's reader."""
        fv = FileView(path)
        fv.poll()
        self.viewer = {"fv": fv, "what": what, "top": 0, "follow": True, "wrap": False, "room": 10, "total": 0}
        return fv

    def viewer_lines(self, width: int) -> list[Text]:
        """The viewer's lines at this text width: a log's lines, or a transcript's steps (one line each, as in its box)
        with their full text below when the line does not show it all (tool input, the "── result ──", long replies)."""
        v, th, fv = self.viewer, self.th, self.viewer["fv"]
        state = (len(fv.t.steps), fv.t.dropped, fv.t.offset) if fv.transcript else (fv.offset, len(fv.buf))
        key = (state, width, v["wrap"], self.theme, self.icon_set())
        if v.get("_cache") and v["_cache"][0] == key:
            return v["_cache"][1]
        out: list[Text] = []
        if fv.transcript:
            t = fv.t
            if t.dropped:
                out.append(Text(f"… the first {t.dropped:,} steps are not shown", th["dim"]))
            pad = " " * 9   # under the time
            for (ts, kind, text, detail), head in zip(t.steps, self.steps_text(t)):
                detail = str(detail).strip("\n")
                if kind in ("say", "you") and "\n" in detail:   # a reply or a message of several lines: as written
                    role = th["warn"] if kind == "you" else th["fg"]
                    first, *rest = detail.splitlines()
                    out.append(Text.assemble((f"{ts} ", th["dim"]),
                                             (f"{self.ic('you')} you: " if kind == "you" else f"{self.ic('say')} ", role),
                                             (first.expandtabs(4), role)))
                    out += [Text(pad + raw.expandtabs(4), style=role) for raw in rest]
                    continue
                out.append(head)
                if "\n" not in detail and " ".join(detail.split()) == text and head.cell_len <= width:
                    continue   # the line shows it all
                result = False
                for raw in detail.splitlines():
                    result = result or raw.startswith("── result")
                    style = th["title"] if raw.startswith("── result") else \
                        th["fail"] if kind in ("error", "tool_error") and result else th["dim"] if result else th["fg"]
                    out.append(Text(pad + raw.expandtabs(4), style=style))
            if not t.steps:
                out.append(Text("  nothing in this transcript yet", th["dim"]))
        else:
            if fv.dropped:
                out.append(Text(f"… the first {fv.dropped:,} lines are not shown", th["dim"]))
            out += [Text(line, style=th["fg"]) for line in fv.text_lines()]
            if not fv.lines and not fv.buf.strip():
                out.append(Text(f"  {'empty so far' if fv.path.exists() else 'no such file yet'}: {fv.path}", th["dim"]))
        if v["wrap"]:
            con = self.__dict__.setdefault("_wrap_con", Console(file=io.StringIO(), width=1000))
            out = [piece for line in out for piece in (line.wrap(con, max(1, width), overflow="fold") or [Text("")])]
        for line in out:
            line.no_wrap, line.overflow = True, "ellipsis"
        v["_cache"] = (key, out)
        return out

    def viewer_panel(self, w: int, h: int) -> Panel:
        v, th = self.viewer, self.th
        fv = v["fv"]
        vw = max(1, w - 5)
        lines = self.viewer_lines(vw)   # the borders, the padding and the scroll bar
        s = v.get("search")
        searching = s is not None and s.active   # the / find: its line on top, its matches lit
        if v["wrap"]:
            widest = 0
        elif (got := v.get("_widest")) is not None and got[0] == (id(lines), len(lines)):
            widest = got[1]
        else:   # (lines are cached: measured once each time they change)
            widest = max((l.cell_len for l in lines), default=0)
            v["_widest"] = ((id(lines), len(lines)), widest)
        sideways = widest > vw   # unwrapped and wider than the viewer: ←→ scroll it, a bar along the bottom
        v["dw"], v["dxmax"] = vw, max(0, widest - vw)
        v["dx"] = max(0, min(v.get("dx", 0), v["dxmax"]))
        room = max(1, h - 2 - searching - sideways)
        last = max(0, len(lines) - room)
        v["room"], v["total"] = room, len(lines)
        if v["follow"]:
            v["top"] = last
        mkey = (id(lines), len(lines), s.q if s is not None else "")   # what the matches were found in (lines are cached)
        if v.get("_mkey") != mkey:
            v["_mkey"], v["_matches"] = mkey, find_matches(s, lines)
        matches = v["_matches"]
        if (at := seek_match(v, "", matches, v.get("origin", v["top"]))) is not None:
            v["top"] = max(0, at - room // 3)
            if sideways:
                v["dx"] = match_dx(lines, matches[v["m"]], v["dx"], vw)
        v["top"] = top = max(0, min(v["top"], last))
        shown = light_found(lines[top:top + room], top, matches, v.get("m"))
        if sideways:   # (the bar goes on the viewer's bottom edge, under the room for lines)
            shown = [hcut(l, v["dx"], vw, th["dim"]) for l in shown] + [Text("")] * (room - len(shown))
        if searching:
            shown.insert(0, self.search_line(s, find_count(s, v, "")))
        if (hbar := self.hbar_row(("hviewer",), vw, widest, v["dx"], th["title"])) is not None:
            shown.append(hbar)
        body = Text("\n").join(shown)
        body.no_wrap, body.overflow = True, "ellipsis"   # join() drops the lines' no_wrap
        where = " · ".join([range_note(top, room, len(lines)), "following" if v["follow"] and len(lines) > room else ""])
        parts = [f"{self.ic('updown')} scroll", f"{self.ic('leftright')} scroll" if sideways else "", *self.find_hints(s),
                 "PgUp/PgDn page", "Home/End oldest/newest", f"«w» {'unwrap' if v['wrap'] else 'wrap'}", "«E» VS Code", "«y» copy"]
        sub = footer(parts, self.list_esc(s, "viewer"), w - 6, where, "viewer")
        title = Text(f" {fv.path.name} · {one_line(v['what'], max(10, w - 12 - cell_len(fv.path.name)))} ", style=th["title"])
        return self.overlay_box(self.with_bar(body, ("viewer",), room, len(lines), top, th["title"], searching), win="viewer", title=title, title_align="left",
                                subtitle=Text(f" {sub} ", style=th["dim"]), subtitle_align="right",
                                border_style=self.frame(th["main"]), box=getattr(box, th["box"]), style=self.base,
                                padding=(0, 1))

    def find_hints(self, find: "Search | None") -> list[str]:
        """A text pane's find hints, the same in a process window's details and the viewer: with a find kept its next / previous
        and how to edit it; else "/ find"."""
        if find is not None and find.kept:
            return [f"{self.ic('enter')} / «]» next", "«[» previous", "«/» edit"]
        return ["«/» find"]

    def find_key(self, state: dict, name: str, p: str, k, origin: int = 0) -> str | None:
        """A text pane's / find (a process window's details, the e viewer, info's details): its Search is state[name], its
        current match state[p + "m"] (seek_match). While typing it takes every key but the moves (Tab, which goes
        to the other pane, ends the typing); `/` opens it, the matches counted from line `origin` (where the view is);
        kept: Esc clears it, Enter or ] go to the next match, [ the previous (n is PgDn, so not n / N). What it did:
        "typed", "open", "clear", "step"; None when the key is the pane's own."""
        f = state.get(name)
        if f is not None and f.typing:
            r = f.key(k)
            if r == "move":
                if k in ("next", "prev"):
                    f.done()
                return None
            if r in ("edit", "clear"):
                state[p + "m"] = None
            return "clear" if r == "clear" else "typed"
        if k == "/":
            if f is None:
                f = state[name] = Search()
            f.open()
            state[p + "origin"], state[p + "m"] = origin, None
            return "open"
        if f is not None and f.kept:
            if k == "esc":
                f.clear()
                state[p + "m"] = None
                return "clear"
            if k in ("enter", "]", "["):
                if state.get(p + "count"):
                    state[p + "m"] = ((state.get(p + "m") or 0) + (-1 if k == "[" else 1)) % state[p + "count"]
                    state[p + "seek"] = True
                return "step"
        return None

    def viewer_scroll(self, step: int) -> None:
        """Scroll by `step` lines: up stops following the file's end; down to the end follows it again."""
        v = self.viewer
        last = max(0, v.get("total", 0) - v.get("room", 10))
        base = last if v["follow"] else v["top"]
        v["top"] = max(0, min(last, base + step))
        s = v.get("search")
        v["follow"] = step > 0 and v["top"] >= last and not (s is not None and s.active)   # a find pauses following

    def viewer_find_key(self, k) -> bool | None:
        """/ in the viewer: find in what it shows (a log's lines, a transcript's rendered steps; find_key); following
        the file pauses while a find is kept and resumes when it is cleared. True when the key was the find's."""
        v = self.viewer
        was = v["follow"]
        r = self.find_key(v, "search", "", k, v["top"])
        if r == "open":
            v["was_follow"] = v.get("was_follow", was) if v["search"].kept else was
            v["follow"] = False
        elif r == "clear":
            v["follow"] = v.pop("was_follow", False)
        return True if r is not None else None

    def viewer_key(self, k: str) -> bool:
        v = self.viewer
        path = v["fv"].path
        if self.viewer_find_key(k):
            return True
        k = scroll_key(k)
        if k == "end" and self.search_of(v).active:   # with a find: the end, but not following
            v["top"], v["follow"] = 10 ** 9, False
            return True
        if k in ("esc", "e", "q", "Q"):   # q closes it; it never quits from here
            self.viewer = None
        elif k == "E":                     # the only place the dashboard opens VS Code
            self.open_selection((path, str(path)))
        elif k == "y":
            self.copy_selection((path, str(path)))
        elif k in ("w", "u"):   # u as everywhere else; w as it was
            self.toggle_wrap()
        elif k in ("left", "right"):
            self.hscroll(v, k)
        elif k == "home":
            v["top"], v["follow"] = 0, False
        elif k == "end":                   # the newest line: following the file again
            v["follow"] = True
        elif (step := scroll_delta(k, v.get("room", 10), v.get("total", 0))) is not None:
            self.viewer_scroll(step)
        return True

    def open_selection(self, target: tuple | None = None) -> None:
        path, _ = target or self.selection_target()
        if path is None:
            self.flash("nothing to open here")
        elif open_in_editor(path):
            self.flash(f"opened in VS Code: {path}")
        else:
            self.flash(f"no `code` on PATH: {path}", secs=FLASH_SECS * 3)

    def copy_selection(self, target: tuple | None = None) -> None:
        _, text = target or self.selection_target()
        if not text:
            self.flash("nothing to copy here")
        else:
            copy_to_clipboard(text)
            self.flash(f"copied: {text}")
