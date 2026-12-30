"""Rendered-output checks: a catalog of the dashboard's screens drawn through the real render path (every theme,
icon set and size we sample), and helpers that read a drawn frame back as cells, styles and click targets.

test_render_invariants.py asserts rules on these
frames; render_catalog.py writes them as an HTML contact sheet for looking around without a live session.

Every frame is drawn on a frozen clock (time.time and the header's datetime.now), so two frames differ only by what
the test changed: theme, icon set, size, or the clock itself (motion checks step it).
"""
from __future__ import annotations

import io, sys, time, unittest.mock
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (str(HERE.parent), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import dashboard as d                      # noqa: E402
from spyrig import motion as motion_fx         # noqa: E402
from rich import box as rbox               # noqa: E402
from rich.cells import cell_len            # noqa: E402
from rich.console import Console           # noqa: E402
from rich.text import Text                 # noqa: E402

import test_icons                           # noqa: E402
from test_icons import xterm_width, cells   # noqa: E402
from test_mouse import live, rows as overview_rows   # noqa: E402

T0 = 1796135400.0                           # the frozen clock (a fixed instant, so frames compare)
THEMES = tuple(d.THEMES)
ICON_SETS = tuple(d.ICON_SETS)
SIZES = ((80, 24), (120, 40), (160, 45), (220, 50))
NO_COLOR_THEMES = tuple(n for n, t in d.THEMES.items() if t["bg"] == "default")   # mono, terminal


class FrozenDT(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime.fromtimestamp(Clock.now, tz)


class Clock:
    now = T0
    effects: list = []


def frozen(at: float | None = None):
    """Patch the clock the dashboard reads (time.time, datetime.now) to `at` (default T0)."""
    Clock.now = T0 if at is None else at
    return _Frozen()


class _Frozen:
    def __enter__(self):
        # and nothing leaves the process: a key a test presses (e, y, Y, the bell) never opens an editor, sets the
        # clipboard or rings; calls are recorded in Clock.effects instead
        Clock.effects = []
        effect = lambda name: (lambda *a, **k: Clock.effects.append((name, a)) or True)
        self._p = [unittest.mock.patch.object(d.time, "time", lambda: Clock.now),
                   unittest.mock.patch.object(d, "datetime", FrozenDT),
                   unittest.mock.patch.object(d.Dashboard, "lock_line", return_value=None),
                   unittest.mock.patch.object(d, "open_in_editor", effect("open_in_editor")),
                   unittest.mock.patch.object(d, "copy_to_clipboard", effect("copy_to_clipboard")),
                   unittest.mock.patch.object(d, "ring", effect("ring")),
                   unittest.mock.patch.object(d.subprocess, "Popen", effect("Popen"))]
        for p in self._p:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in reversed(self._p):
            p.stop()
        d.TEXT_ENTRY.clear()
        return False


# ---------- the fixture, in any theme ----------
def frame_dash(icons: str = "emoji", theme: str = "phosphor") -> d.Dashboard:
    """test_icons._frame_dash (main asking, agents running/waiting/dead/idle, a monitor, a queued gate, a running
    and a failed command, reported agents) built in `theme`, on the live screen with the mouse on, Motion off."""
    orig = test_icons._settings_dash
    with unittest.mock.patch.object(test_icons, "_settings_dash", lambda _theme, **kw: orig(theme, **kw)):
        dash = test_icons._frame_dash(icons)
    live(dash)
    dash.state = "active"
    return dash


def _waits(dash):
    dash.wait_items = lambda now=None: [
        dict(tasks=dash.tasks, node=n, kind=k, mark=dash.ic("asking" if k == "question" else "permission"),
             what=w, where=where, since=Clock.now - 30, dim=False)
        for n, k, w, where in (("main", "question", "Ship it now?", "main session"),
                               ("a2", "permission", "Bash: pnpm test", "Review web 28-24"),
                               ("b3", "failed", "build failed", "main session"))]


def _picker(dash, icons, theme):
    tasks = [Path(f"/tmp/s{i}/tasks") for i in range(8)]
    states = ("active", "asking", "input", "idle", "dead", "active", "dead", "idle")
    dash.picker = dict(rows=[dict(tasks=t, id=f"5e8e697{i}", ago=f"{i * 7 + 3}m", state=states[i], agents=i % 3,
                                  project="~-orders-api" if i % 2 else "~-spyrig") for i, t in enumerate(tasks)],
                       i=1, origin=getattr(dash, "tasks", None))   # a row whose state color is not the text color
    dash.preview_session = lambda tasks: None   # made-up sessions: the frame behind stays the one built


def _overview(dash):
    dash.key("m")
    rs = overview_rows(Path("/tmp/x"))
    for r, st in zip(rs, ("active", "asking", "idle", "dead")):
        r.state, r.last = st, Clock.now - 90
    dash.overview.update(rows=rs, at=Clock.now, i=1)


def _tree(dash):
    dash.sidebar = dash.side_focus = True      # the sidebar, with the keys
    dash.render(160, 45, fresh=False)          # lays out the tree: dash.tree_order
    dash.sel = dash.tree_order[-1]             # a nested row: tree lines in front of it


def _zoom(dash, focus):
    """Zoom: a1's process window, maximized, with the keys (redesign phase 2: it was a view of the session window)."""
    dash.sel = "a1"
    dash.open_proc("a1")
    dash._procs[dash.front_proc()]["z"].update(cursor=0 if focus == "detail" else None, top=0, follow=focus != "detail",
                                               focus=focus, dscroll=0)


def _timeline(dash):
    dash.timeline_lines = lambda now: [Text(f"10:{i // 60:02d}:{i % 60:02d} ▸ event {i}: Bash ran a step", style=dash.th["fg"])
                                       for i in range(80)]
    dash.key("H")


def _filter(dash):
    dash.key("/")
    for ch in "web":
        dash.key(ch)


def _saver(dash):
    dash.a.motion, dash.a.truecolor = "full", True
    an = dash.animator()
    an.saver, an.saver_manual = motion_fx.Rain(seed=3), True
    for i in range(30):                        # a little rain on screen
        an.saver.step(160, 45, Clock.now - 2 + i / 15)


def _layouts(dash, names=("review", "two columns", "logs on the right")):
    dash.layouts_saved = lambda: {n: {} for n in names}
    dash.key("L")


def _keysets(dash, names=("mine", "left hand")):
    dash.keysets_own = lambda: {n: {"from": "Vim", "keys": {"theme": ["T"]}} for n in names}
    dash.key("K")


def _settings(i):
    def go(dash):
        dash.key("o")
        dash.settings["i"] = i % len(d.SETTINGS)
    return go


# name -> (setup(dash, icons, theme), overlay title or None, kind of selectable rows or None)
SCREENS = {
    "grid": (lambda dash, i, t: None, None, None),
    "tree": (lambda dash, i, t: _tree(dash), None, "trow"),
    "zoom": (lambda dash, i, t: _zoom(dash, "list"), None, None),
    "zoom-detail": (lambda dash, i, t: _zoom(dash, "detail"), None, None),
    "help": (lambda dash, i, t: dash.key("?"), " help ", None),
    "settings": (lambda dash, i, t: _settings(0)(dash), " settings ", "set"),
    "settings-mid": (lambda dash, i, t: _settings(len(d.SETTINGS) // 2)(dash), " settings ", "set"),
    "settings-last": (lambda dash, i, t: _settings(-1)(dash), " settings ", "set"),
    "info": (lambda dash, i, t: dash.key("i"), " info ", "info"),
    "waits": (lambda dash, i, t: (_waits(dash), dash.key("w")), " waiting on you", "wait"),
    "picker": (lambda dash, i, t: _picker(dash, i, t), " sessions ", "pick"),
    "overview": (lambda dash, i, t: _overview(dash), " live sessions", "ov"),
    "history": (lambda dash, i, t: _timeline(dash), " history ", None),
    "layouts": (lambda dash, i, t: _layouts(dash), " saved layouts ", "layout"),
    "keysets": (lambda dash, i, t: _keysets(dash), " keysets ", "keyset"),
    "filter": (lambda dash, i, t: _filter(dash), None, None),
    "toast": (lambda dash, i, t: dash.__dict__.update(toasts=[(Clock.now - 1, f"{dash.ic('done')} test:all done", False),
                                                             (Clock.now, f"{dash.ic('failed')} build failed", True)]), None, None),
    "flash": (lambda dash, i, t: dash.flash("copied: /tmp/x/tasks/b2.output"), None, None),
    "saver": (lambda dash, i, t: _saver(dash), None, None),
}
OVERLAY_SCREENS = tuple(k for k, v in SCREENS.items() if v[1])
LIST_SCREENS = tuple(k for k, v in SCREENS.items() if v[2])


# ---------- a drawn frame ----------
@dataclass
class Frame:
    screen: str
    theme: str
    icons: str
    w: int
    h: int
    dash: d.Dashboard
    lines: list                                  # rows of rich Segments (what Screen.update writes, what hit_at reads)
    console: Console | None = field(default=None, repr=False)

    @property
    def where(self) -> str:
        return f"{self.screen} {self.theme} {self.icons} {self.w}x{self.h}"

    def plain(self, y: int) -> str:
        return self.text[y]

    @property
    def text(self) -> list[str]:
        if "_text" not in self.__dict__:
            self._text = ["".join(s.text for s in row if not s.control) for row in self.lines]
        return self._text

    def xcells(self, y: int) -> list[str]:
        """Row y as xterm.js cells (test_icons.cells), cached."""
        cache = self.__dict__.setdefault("_xcells", {})
        if y not in cache:
            cache[y] = cells(self.text[y])
        return cache[y]

    def cells(self, y: int) -> list[tuple[str, object]]:
        """Row y as terminal cells: (glyph, style); a 2-wide glyph's second cell is ("", style). Cached."""
        cache = self.__dict__.setdefault("_cells", {})
        if y in cache:
            return cache[y]
        out = []
        for s in self.lines[y]:
            if s.control:
                continue
            for ch in s.text:
                w = cell_len(ch)
                if w == 0:
                    continue
                out.append((ch, s.style))
                out.extend([("", s.style)] * (w - 1))
        cache[y] = out
        return out

    def box(self):
        return getattr(rbox, self.dash.th["box"])

    def svg(self, title: str | None = None) -> str:
        """The frame as an SVG (rich's export, its own window chrome), drawn from the very segments checked."""
        con = Console(file=io.StringIO(), width=self.w, height=self.h, record=True, force_terminal=True,
                      color_system="truecolor", legacy_windows=False)
        con.print(d.Lines(self.lines), end="")
        return con.export_svg(title=title or self.where, clear=False)


def draw(dash: d.Dashboard, w: int, h: int, fresh: bool = False) -> list:
    con = Console(file=io.StringIO(), width=w, height=h, force_terminal=True, color_system="truecolor", legacy_windows=False)
    return con.render_lines(dash.render(w, h, fresh=fresh), con.options.update(width=w, height=h), pad=True)


def build(screen: str, icons: str = "emoji", theme: str = "phosphor") -> d.Dashboard:
    dash = frame_dash(icons, theme)
    SCREENS[screen][0](dash, icons, theme)
    return dash


_CACHE: dict[tuple, Frame] = {}


def frame(screen: str, theme: str = "phosphor", icons: str = "emoji", size: tuple[int, int] = (160, 45)) -> Frame:
    """The screen drawn once per (screen, theme, icons, size) on the frozen clock (cached: frames are read-only)."""
    key = (screen, theme, icons, size)
    if key not in _CACHE:
        with frozen():
            dash = build(screen, icons, theme)
            lines = draw(dash, *size)
        _CACHE[key] = Frame(screen, theme, icons, size[0], size[1], dash, lines)
    return _CACHE[key]


def matrix(screens=None, themes=None, icon_sets=None, sizes=None):
    """The sampled catalog: every screen in every theme at 160x45 (emoji); in phosphor (truecolor) every size in
    emoji and every icon set at 80x24 and 160x45; in mono (no colors, ASCII boxes) every size in emoji and the
    ascii icons at 160x45. Arguments narrow it (render_catalog.py's filters)."""
    screens = screens or tuple(SCREENS)
    sample = [(t, "emoji", (160, 45)) for t in THEMES]
    sample += [("phosphor", "emoji", z) for z in SIZES]
    sample += [("phosphor", i, z) for i in ICON_SETS for z in ((80, 24), (160, 45))]
    sample += [("mono", "emoji", z) for z in SIZES] + [("mono", "ascii", (160, 45))]
    keep = lambda t, i, z: (not themes or t in themes) and (not icon_sets or i in icon_sets) and (not sizes or z in sizes)
    seen = {(s, t, i, z) for s in screens for t, i, z in sample if keep(t, i, z)}
    for s, t, i, z in sorted(seen, key=lambda k: (list(SCREENS).index(k[0]), THEMES.index(k[1]), k[2], k[3])):
        yield frame(s, t, i, z)


# ---------- reading a frame ----------
def corners(fr: Frame) -> dict:
    """The box's glyphs: its corners (tl tr bl br), its sides (v) and top (h); and, with shared borders (one line between two panes), what each corner may be where lines meet: TL a box's top-left (┌ ├ ┬ ┼), TR its
    top-right (┐ ┤ ┬ ┼), BL (└ ├ ┴ ┼), BR (┘ ┤ ┴ ┼), and V a side (│ ├ ┤ ┼)."""
    b = fr.box()
    j = d.JOINTS[fr.dash.th["box"]]
    tee = {j["top_divider"], j["bottom_divider"], j["row_left"], j["row_right"], j["row_cross"]}
    return dict(tl=b.top_left, tr=b.top_right, bl=b.bottom_left, br=b.bottom_right, v={b.mid_left, b.mid_right,
                b.head_left, b.head_right, b.foot_left, b.foot_right, b.row_left, b.row_right}, h=b.top,
                TL={b.top_left, j["row_left"], j["top_divider"], j["row_cross"]},
                TR={b.top_right, j["row_right"], j["top_divider"], j["row_cross"]},
                BL={b.bottom_left, j["row_left"], j["bottom_divider"], j["row_cross"]},
                BR={b.bottom_right, j["row_right"], j["bottom_divider"], j["row_cross"]},
                V={b.mid_left, b.mid_right, j["row_left"], j["row_right"], j["row_cross"]}, tees=tee)


def overlay_rect(fr: Frame, title: str, stacked: bool = False) -> tuple[int, int, int, int] | None:
    """(top row, bottom row, left col, right col) of the panel whose top border carries `title`; stacked: with the
    panes drawn right under it in the same columns (info's details pane), as the area an overlay covers."""
    c = corners(fr)
    for y, row in enumerate(fr.text):
        i = row.find(title)
        if i < 0:
            continue
        cs = fr.xcells(y)
        x = xterm_width(row[:i])
        # (shared borders: a pane's corners may be junctions, its bottom the line the pane under it shares)
        x0 = next((k for k in range(x - 1, -1, -1) if cs[k] in c["TL"]), None)
        below = fr.xcells(y + 1) if y + 1 < len(fr.lines) else []   # in mono a + is a corner and the maximize button
        x1 = next((k for k in range(x + 1, len(cs)) if cs[k] in c["TR"] and k < len(below) and below[k] in c["V"]), None)
        if x0 is None or x1 is None:
            continue
        y1 = next((k for k in range(y + 1, len(fr.lines)) if x0 < len(fr.xcells(k)) and fr.xcells(k)[x0] in c["BL"]), None)
        if y1 is None:
            continue
        # panes stacked under it in the same columns (info's details pane) belong to the overlay too
        left, right = c["v"] | {c["tl"], c["bl"]}, c["v"] | {c["tr"], c["br"]}
        while stacked and y1 + 1 < len(fr.lines):
            nxt = fr.xcells(y1 + 1)
            if x1 < len(nxt) and nxt[x0] in left and nxt[x1] in right and nxt[x0] in (c["tl"],) and nxt[x0 + 1] == c["h"]:
                y1 = next((k for k in range(y1 + 2, len(fr.lines)) if fr.xcells(k)[x0] == c["bl"]), y1)
            else:
                break
        return y, y1, x0, x1
    return None


def targets(fr: Frame, y: int) -> list[tuple[int, int, tuple]]:
    """(first col, last col, target) runs of click targets on row y (cached per frame)."""
    cache = fr.__dict__.setdefault("_targets", {})
    if y not in cache:
        cache[y] = _targets(fr, y)
    return cache[y]


def _targets(fr: Frame, y: int) -> list[tuple[int, int, tuple]]:
    out, x = [], 0
    for s in fr.lines[y]:
        if s.control:
            continue
        n = cell_len(s.text)
        hit = (s.style.meta or {}).get("hit") if s.style is not None else None
        if hit is not None:
            if out and out[-1][2] == hit and out[-1][1] == x - 1:
                out[-1] = (out[-1][0], x + n - 1, hit)
            else:
                out.append((x, x + n - 1, hit))
        x += n
    return out


def is_reverse(style) -> bool:
    return bool(style is not None and style.reverse)


def lit_runs(fr: Frame, y: int, x0: int = 0, x1: int | None = None) -> list[tuple[int, int]]:
    """Runs of reversed cells on row y between columns x0 and x1 (inclusive)."""
    cs = fr.cells(y)
    x1 = len(cs) - 1 if x1 is None else x1
    runs, start = [], None
    for x in range(x0, x1 + 1):
        on = is_reverse(cs[x][1])
        if on and start is None:
            start = x
        if not on and start is not None:
            runs.append((start, x - 1)); start = None
    if start is not None:
        runs.append((start, x1))
    return runs


def shown_bg(style) -> str | None:
    """The color a cell's background shows as (a reversed cell shows its foreground), as a hex string."""
    if style is None:
        return None
    c = style.color if style.reverse else style.bgcolor
    if c is None:
        return None
    t = c.get_truecolor()
    return "#%02x%02x%02x" % tuple(t)
