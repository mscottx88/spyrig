"""A box's data: Node, progress_text and the meter widths."""
from __future__ import annotations

from dataclasses import dataclass, field
from rich.text import Text
from rich.cells import cell_len
from spyrig import motion as motion_fx
from spyrig.common import ago, bar
from spyrig.theme import icon, state_icon
from spyrig.procs import QUIET


# One bar for the ctx gauge and a progress bar: the same glyphs and width, each cell shading along one scale over the whole width.
METER_CELLS = 8          # a box's ctx gauge and every progress bar
TREE_METER_CELLS = 4     # the ctx gauge on a tree row


def progress_text(prog: tuple, icons: str) -> str:
    """`▓▓▓▓▓▓░░ 75% · 309/413 · 2 failed`: the bar first (style_bar shades it from there). The percentage rounds down,
    so 100% means done."""
    done, total, failed = prog[0], prog[1], prog[2]
    frac = max(0.0, min(1.0, done / total))
    return f"{bar(frac, METER_CELLS, icon('gauge_full', icons), icon('bar_empty', icons))} {int(frac * 100)}% · {done}/{total}" + \
        (f" · {failed} failed" if failed else "")


@dataclass
class Node:
    id: str
    kind: str                 # main | agent | shell | monitor | workflow | finished
    title: str
    owner: str | None         # parent node id (tree)
    state: str                # running | waiting | reported | done | failed | stopped (a workflow run, its agents)
    age: float
    lines: list = field(default_factory=list)
    details: list = field(default_factory=list)   # full text per line, for the zoom detail pane
    prog: tuple | None = None  # (done, total, failed)
    boxed: bool = True         # gets its own box in the grid (else a line in its owner's box)
    started: float = 0.0
    usage: "Usage | None" = None   # token gauges: Claude transcripts only (main session, agents)
    model: str = ""                # the model the agent was started with (meta.json), e.g. opus[1m]
    base: int = 0                  # lines trimmed off the front of `lines` so far (keeps a zoom cursor on its line)
    perm: str = ""                 # a permission prompt waits on this box: what for (hooks)
    unread: int = 0                # subagent reports not acted on yet (an agent: its own; main: unmatched ones)
    idle: bool = False             # main session: Claude finished its turn and waits for you (hooks)
    same: list = field(default_factory=list)   # [(path, [other live agents' titles])] edited by both
    pids: list = field(default_factory=list)   # processes writing a command's output (system indicators)
    proc: tuple | None = None                  # (CPU % or None, RSS bytes) over those and their descendants
    cmd: str = ""                              # a command's or monitor's command text (the / filter matches it)
    eta: str = ""                              # a counted progress bar's ETA ("ETA ~4m"; spyrig.eta), or ""
    turn_failed: str = ""                      # its last turn died on an API error (StopFailure hook): the error type
    compacting: str = ""                       # compaction running (PreCompact hook): its trigger, or "…"
    perm_key: str = ""                         # the permission wait's key (its highlight is acknowledged by key)
    note: str = ""                             # after the progress on the bottom border (a workflow run: agents, tokens)

    @property
    def finished(self) -> bool:
        return self.state in ("reported", "done", "dead", "stopped")

    @property
    def live(self) -> bool:
        """Still running in some form (working, waiting, queued, quiet): what the header's process count counts."""
        return self.state not in ("reported", "done", "dead", "failed", "stopped")

    def sub(self, icons: str = "symbols", spin: str = "", room: int | None = None) -> str:
        """The status on the box's bottom border, its mark from the icon set (a running box: `spin`, the spinner's
        frame; an inactive one: the snooze's; when given). A progress bar comes first, so it takes the text's first cells after the pad.
        With `room` (cells), fitted: the note's parts dropped from its end, then the ETA, then the progress, so the state
        and its age stay whole (cut with an ellipsis only when even they do not fit)."""
        bar = progress_text(self.prog, icons) if self.prog and self.prog[1] else ""
        extra = ([self.eta] if bar and self.eta else []) + [x for x in self.note.split(" · ") if x]
        state = self.sub_state(icons, spin)
        join = lambda head, more: " · ".join(x for x in (head, *more, state) if x)
        out = join(bar, extra)
        if room is None or cell_len(out) <= room:
            return out
        while extra and cell_len(out) > room:
            extra.pop()
            out = join(bar, extra)
        if cell_len(out) > room:
            out = state
        if cell_len(out) > room:
            t = Text(out)
            t.truncate(max(1, room), overflow="ellipsis")
            out = t.plain
        return out

    def sub_state(self, icons: str = "symbols", spin: str = "") -> str:
        """The state part of sub(): its mark, its word and its age."""
        a = ago(self.age)
        running = f"{a} ago"
        if self.kind in ("shell", "monitor") and self.age > QUIET:
            running = f"running · quiet {a}"   # its process is alive (or the watch is on), it just writes nothing
        if self.kind == "monitor":
            running = "watching · " + (f"quiet {a}" if self.age > QUIET else f"{a} ago")
        state = {"running": running, "waiting": f"waiting on its background work · {a}",
                 "reported": f"reported {a} ago", "done": f"done {a} ago", "failed": f"failed {a} ago",
                 "idle": f"inactive · quiet {a}", "queued": f"queued on the test lock · {a}",
                 "active": f"active · {a} ago", "input": f"waiting for input · {a}",
                 "asking": f"QUESTION FOR YOU · answer in Claude Code · {a}",
                 "dead": f"dead · last output {a} ago", "stopped": f"stopped {a} ago"}[self.state]
        mark = spin if spin and self.state in (*motion_fx.LIVE_STATES, "idle") else state_icon(self.state, icons, self.kind)
        return f"{mark} {state}"
