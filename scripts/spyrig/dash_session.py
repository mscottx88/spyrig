"""The Dashboard's set-up and its sessions: __init__, open_state, several sessions in one process (together, sibling,
close), the shared settings, load, the theme and icon set."""
from __future__ import annotations

import math, threading, time
from rich.style import Style
from spyrig import motion as motion_fx
from spyrig import workflows as wf
from spyrig import keyset
from spyrig.common import set_limits, transcript_of
from spyrig.theme import THEMES, FINISHED, ICON_SETS, ICON_DEFAULT, icon, icon_sp
from spyrig.readers import Transcript
from spyrig.attention import events_dir, EventTail, Attention
from spyrig.procs import live_session_ids
from spyrig.model import Node
from spyrig.system import SysStats
from spyrig.prefs import (
    BOOL_PREFS, PREF_DEFAULTS, RUN_ONLY_FLAGS, sidebar_wanted, SIGNAL_PREFS, MOTION_NUMBERS, ANIM_PREFS, save_prefs)
from spyrig.sessions import find_session
from spyrig.keyboard import TEXT_ENTRY


class SessionMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""
    def __init__(self, a: argparse.Namespace):
        self.a = a
        self.set_theme(a.theme)
        self.load(find_session(a.session))
        self.deploys: dict[str, list[str]] = {r: ["(loading…)"] for r in a.gh}
        self.active_only = bool(getattr(a, "active_only", False))
        self.gauge_at = getattr(a, "gauge_at", None) or "top"
        self.interval = a.interval
        self.open_state(sidebar_wanted(a))
        if a.gh and not a.once:
            threading.Thread(target=self._gh_loop, daemon=True).start()
        elif a.gh:
            self._gh_once()

    def open_state(self, tree_sidebar: bool) -> None:
        """What is open and selected at the start: this Dashboard's own (a sibling has its own too)."""
        self.picker: dict | None = None   # the session picker overlay (s)
        self.sel, self.page, self.scroll = "main", 0, 0
        self.help = False
        self.settings: dict | None = None   # the settings overlay (o): {"i": selected row}
        self.paused, self.force, self.hidden = False, False, False
        self.order: list[str] = []   # selectable ids in the current view: the grid's boxes
        self.sidebar = self.side_focus = bool(tree_sidebar)   # the process tree as a sidebar of the session's window (SidebarMixin), the keys in it at the start
        self.tree_order: list[str] = []   # the sidebar's rows
        self.per_page: list[list[str]] = []

    # ---------- several sessions in one process (sessions as child windows) ----------
    # One Dashboard per session, the first the lead. Each has its own transcripts, events, waits, sidebar, selection,
    # process windows, searches and overlays. Together they have: `a` (the settings object), the settings kept on the
    # Dashboard (APP_WIDE: remember() copies a change to the others; only the lead writes prefs.json, with the lead's
    # sidebar), the machine's readings (sys), the deploys, the ETA history, and the other sessions' waits. A Dashboard
    # alone behaves exactly as before.
    APP_WIDE = ("theme", "th", "base", "interval", "gauge_at", "active_only")

    def together(self) -> list["Dashboard"]:
        """Every Dashboard of this process that shares settings with this one (the lead first); itself when alone."""
        return self.__dict__.get("_together") or [self]

    def sibling(self, tasks: Path) -> "Dashboard":
        """Another Dashboard, on another session (its tasks/ folder), sharing this one's settings and readings. Its
        first render(fresh=True) reads the session; close() takes it out again."""
        family = self.__dict__.setdefault("_together", [self])
        from spyrig.main import Dashboard   # the composed class, looked up when called (split plan §1.4)
        s = Dashboard.__new__(Dashboard)
        s.a = self.a
        s.set_theme(self.theme)
        s.load(tasks)
        s.open_state(bool(self.__dict__.get("sidebar")))
        s.active_only, s.gauge_at, s.interval = self.active_only, self.gauge_at, self.interval
        s.deploys = self.deploys
        s.sys = self.__dict__.setdefault("sys", SysStats())
        s._peers = self.__dict__.setdefault("_peers", {})
        store = self.eta_store()
        s._eta = {"hist": store["hist"], "recorded": store["recorded"], "rates": {}}
        s._together = family
        s._anim = motion_fx.Animator(self.animator().shared)
        family.append(s)
        self.share_app()
        return s

    def close(self) -> None:
        """Take this Dashboard out of the group (its window closed) and drop what it read; the next one is the lead
        when this was it. The last one left stays."""
        family = self.together()
        if len(family) < 2:
            return
        if self.typing_now():
            TEXT_ENTRY.clear()
        family.remove(self)
        for k in ("_together", "_ns_all", "_frame_caches", "_steps_fmt", "_boxes", "_ov_probes", "_peers"):
            self.__dict__.pop(k, None)
        self._ns = None
        self.main, self.agents, self.logs, self.usage = Transcript(self.main.path), {}, {}, {}
        self.workflows, self.wf_tr = None, {}

    def typing_now(self) -> bool:
        """Letters go to a / search or the filter prompt here."""
        return self.__dict__.get("filter_edit") is not None or self.search_typing_key() is not None

    def take_keys(self) -> None:
        """This Dashboard has the keys now (its window became the active one): the key reader passes letters through
        as typed text exactly when they are typed here (TEXT_ENTRY is the keyboard's, one for the process)."""
        if self.typing_now():
            TEXT_ENTRY.set()
        else:
            TEXT_ENTRY.clear()

    def share_settings(self) -> None:
        """A setting changed here: the others take it at once and rebuild their boxes (styled text, what is shown)."""
        for m in self.together():
            if m is not self:
                m.__dict__.update({k: self.__dict__[k] for k in self.APP_WIDE if k in self.__dict__})
                m._ns = None

    # what is the app's, one for every session of the frame: the screens that are about the app, the pause, the held mouse
    # press, the recorder (one screen, one recording). The animator's focus, idle clock, screensaver and frame-time
    # safety net are too (motion_fx.Shared). Only the Dashboard that takes the keys changes these: key() copies them.
    APP_STATE = ("help", "help_state", "help_top", "help_cur", "help_at", "_help_fold", "settings", "_set_fold", "picker",
                 "_help_free", "overview", "layouts", "keysets", "recorder", "rec_mark", "paused", "held", "winmode")

    def share_app(self) -> None:
        for m in self.together():
            if m is not self:
                for k in self.APP_STATE:
                    if k in self.__dict__:
                        m.__dict__[k] = self.__dict__[k]
                    else:
                        m.__dict__.pop(k, None)

    def speaks(self) -> bool:
        """Rings for its session: when two Dashboards show the same one, only the first does."""
        tasks = self.__dict__.get("tasks")
        return next((m for m in self.together() if m.__dict__.get("tasks") == tasks), self) is self

    HIDDEN_EVERY = 15.0   # seconds between a hidden Dashboard's full reads when nothing that matters changed

    def watch(self) -> bool:
        """A data refresh while hidden (not drawn): the transcripts and hook events only (what was appended), and a
        full read (nodes(): bells, finish alerts, waits) when something that matters changed (a question, a permission
        prompt, a failed or finished turn, a finished task or agent, the session's end) or after HIDDEN_EVERY (a
        command that ended with no notice). Whether it read in full."""
        self.poll_transcripts()
        self.read_events()
        att = self.__dict__.get("attn")
        if att is not None:
            att.settle(self.last_msg_of, self.main.last_reply, self.open_calls_of, self.reply_of)
        ask = self.main.asking
        key = (ask["id"] if ask else None, self.session_ended(), sorted(self.main.status.items()),
               sorted((aid, t.reported(), t.finished(), sorted(t.status.items())) for aid, t in self.agents.items()),
               self.workflows_key(), sorted((aid, sorted(t.status.items())) for aid, t in (self.__dict__.get("wf_tr") or {}).items()),
               None if att is None else (sorted(w["key"] for w in att.perm.values()), sorted(att.unread), att.idle,
                                         sorted((o, f["ts"]) for o, f in att.failed.items())))
        now = time.time()
        due = not 0 <= now - self.__dict__.get("_read_at", 0.0) < max(self.HIDDEN_EVERY, self.interval)
        if key == self.__dict__.get("_watched") and not due:
            return False
        self._watched = key
        self._tick = self.__dict__.get("_tick", 0) + 1
        self._ns = self.nodes()
        return True

    def set_hidden(self, hidden: bool) -> None:
        """Hidden (minimized, covered): refresh it with watch(), not render(). Shown again: a full data refresh next."""
        if self.__dict__.get("hidden", False) and not hidden:
            self.force = True
        self.hidden = hidden

    def load(self, tasks: Path) -> None:
        """Point the dashboard at a session (its tasks/ folder) and forget the old one's state."""
        self.tasks = tasks
        sess = tasks.parent
        ended = sess.name not in live_session_ids()
        set_limits("uncapped" if self.uncapped() else "capped")
        # an ended session's history: its last 4 MB, quickly (uncapped: the whole file)
        self.main = Transcript(transcript_of(sess), tail_bytes=4 * 1024 * 1024 if ended and not self.uncapped() else None)
        self.agents: dict[str, Transcript] = {}
        self.logs: dict[Path, LogTail] = {}
        self.usage: dict[Path, Usage] = {}   # per transcript: running token totals (whole file)
        self.workflows = wf.Workflows(self.main.path.with_suffix(""), tasks)   # its Workflow runs (spyrig.workflows)
        self.wf_tr: dict[str, Transcript] = {}   # a shown workflow agent's transcript, by agent id
        self.sel, self._ns = "main", None
        self.events, self.attn, self._rung = EventTail(events_dir() / f"{sess.name}.jsonl"), Attention(), set()
        self._prev_states, self._alerted, self._alerts_ready, self._loaded_at = {}, set(), False, time.time()
        self._wait_seen, self._acked = {}, set()
        if self.__dict__.get("_procs"):
            self.park_procs()   # (the other sessions' process windows wait for theirs to be shown again)

    def remember(self) -> None:
        """Save the key-changed settings for the next start (only when main() asked for it). With several Dashboards
        the others take them too, and the lead writes them (with its own sidebar)."""
        self.share_settings()
        self.together()[0].write_prefs()

    def write_prefs(self) -> None:
        a = getattr(self, "a", None)
        if not getattr(a, "remember", False) or getattr(a, "once", False):
            return
        prefs = {"theme": self.theme, "tree_sidebar": bool(self.__dict__.get("sidebar")), "interval": self.interval, "active_only": self.active_only,
                 "gauge_at": getattr(self, "gauge_at", "top"), "attention": self.attn_level(),
                 **{k: self.opt(k) for k in BOOL_PREFS}, "system": self.system_level()}
        prefs.update({k: getattr(a, k, PREF_DEFAULTS[k]) for k in (*SIGNAL_PREFS, *MOTION_NUMBERS)})
        prefs.update({k: self.opt(k) for k in (*ANIM_PREFS, "mouse_focus", "wrap_details")})
        prefs["keyset"] = getattr(a, "keyset", PREF_DEFAULTS["keyset"])
        for k in RUN_ONLY_FLAGS:   # a run-only flag's value is not saved: the saved one is kept
            prefs[k] = getattr(a, "run_only", {}).get(k, getattr(a, k, PREF_DEFAULTS[k]))
        prefs["windows"] = dict(getattr(a, "windows", None) or {})
        if beside := self.beside_merged(prefs["windows"].pop("beside", None)):
            prefs["windows"]["beside"] = beside
        if prefs.get("stale") == math.inf:
            prefs["stale"] = "never"   # JSON has no infinity
        save_prefs(prefs)

    def set_theme(self, name: str) -> None:
        self.theme, self.th, self._ns = name, THEMES[name], None
        self.base = "" if self.th["bg"] == "default" else f"{self.th['fg']} on {self.th['bg']}"

    def icon_set(self) -> str:
        """The `icons` setting. main() always sets it (saved, flag or ICON_DEFAULT); a Dashboard built without
        it (a test's) draws the symbols, the look from before the setting."""
        v = getattr(getattr(self, "a", None), "icons", "symbols")
        return v if v in ICON_SETS else ICON_DEFAULT

    ARROWS = {"updown": ("up", "down"), "leftright": ("left", "right"), "arrows": ("up", "down", "left", "right")}

    def ic(self, meaning: str) -> str:
        """The glyph for a meaning. The arrows and Enter name keys: the active keyset's, should it have others."""
        if not keyset.ACTIVE.now.plain and (meaning in self.ARROWS or meaning == "enter"):
            own = self.ARROWS.get(meaning, (meaning,))
            if (keys := [keyset.hint_key(k, "grid") for k in own]) != list(own):
                return "/".join(keyset.NO_KEY if k is None else keyset.key_name(k) for k in keys)
        return icon(meaning, self.icon_set())

    def icp(self, meaning: str) -> str:
        """The glyph and a space, or nothing when the set has none for it."""
        return icon_sp(meaning, self.icon_set())

    def frame(self, style: str) -> Style | str:
        """A border style on the theme's background: rich draws a panel's title and subtitle in the
        border style alone, so without this they sit on the terminal's own background (a light
        theme's dark titles would vanish in a dark terminal)."""
        if not self.base:
            return style
        return Style.parse(self.base) + (Style.parse(style) if isinstance(style, str) else style)   # a pulse is a Style

    def role(self, n: Node) -> str:
        if n.state == "dead":
            return "fail"
        if n.state == "idle":
            return "dim"
        if n.state in ("queued", "waiting"):
            return "wait"
        if n.state in ("input", "asking"):
            return "warn"
        if n.state == "active":
            return "main"
        if n.state == "running":
            return {"main": "main", "agent": "agent", "workflow": "agent"}.get(n.kind, "cmd")
        return {"waiting": "wait", "failed": "fail"}.get(n.state, "done")

    def task_role(self, state: str, n: "Node | None" = None) -> str:
        """A background task's theme role, as its box shows it (role): from its box when it has one, else from the
        state info read for it (a running command or a watching monitor in cmd, a queued one in wait)."""
        if isinstance(n, Node):
            return self.role(n)
        if state in ("failed", "error", "dead"):
            return "fail"
        if state in FINISHED | {"done", "expired"}:
            return "done"
        return "wait" if state in ("queued", "waiting") else "cmd"
