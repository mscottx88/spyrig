"""spyrig motion and delight: the animation clock and everything it draws.

Spinners on running boxes, gradient gauges and borders, a pulse for waits, a comet tracing the border of the active
window (lighting the text on it), a one-shot sweep when a box finishes, shimmer on an advancing progress bar, a gradient wordmark,
the spyrig name coming and going along the title bar, and a rain screensaver. The Motion setting (full / reduced / off)
governs all of it: only `full` animates.

Cheap by construction:
- Frames are drawn from the model the last data refresh built (Dashboard.render(fresh=False)); nothing here reads a
  file, a transcript or /proc. Data keeps its own cadence (the refresh interval).
- The animation tick runs only while something animated was drawn in the last frame, the terminal has focus and
  Motion is full. With nothing moving (or Motion off) the loop waits exactly as it did before this module existed,
  except that the Title name row, when on under Motion full, wakes it when the hidden name is due to appear (TitleName):
  the tick then runs at the name's own steps while it shows, and stops again while it is hidden.
- Gradients and styles are computed once per theme (and bar width) and cached.
- Gradients, the comet's fade and the pulse need truecolor (COLORTERM=truecolor or 24bit); the `terminal` and `mono`
  themes and other terminals get solid colours.
- Frame times are measured; a median over FRAME_BUDGET for BUDGET_WINDOW seconds halves the frame rate, and if that
  is still over, Motion drops to reduced for the run (Animator.record).
"""
from __future__ import annotations

import math, os, random, statistics
from collections import deque
from functools import lru_cache

from rich import box as rich_box
from rich.cells import cell_len
from rich.segment import Segment
from rich.style import Style

# ---------- settings ----------
FPS_CHOICES = (10, 20, 30, 60, 120)   # the settings row "Frame rate" (above 30 costs CPU; capped, the safety net still applies)
FPS_DEFAULT = 20
SAVER_FPS = 15                      # the screensaver's own rate (never above the frame-rate setting)
SCREENSAVER_MINUTES = (0, 5, 10, 20)   # 0 = off
SCREENSAVER_DEFAULT = 10
# Each animation's on/off setting (saved like the other on/off rows); all need Motion full.
ANIMATIONS = ("anim_spinner", "anim_snooze", "anim_comet", "anim_celebrate", "anim_shimmer", "anim_pulse", "anim_title")

# Spinner frames per icon set: every glyph is one cell wide in rich and in VS Code's xterm.js (dashboard.XTERM_WIDTH).
# every spinner turns clockwise (the symbols one, its gap running ⣾⣽⣻…, turned backwards)
SPINNERS = {"emoji": "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏", "symbols": "⣾⣷⣯⣟⡿⢿⣻⣽", "ascii": "|/-\\"}
SPIN_RATE = 10.0                    # spinner frames per second
# The settings row "Spinner style": name -> (frames, frames a second, the icon sets that can show it). `default` is the icon
# set's own SPINNERS row. The rest come from rich's spinner library (rich._spinners), turned clockwise where they
# turn; every frame of a style is as wide as the others (one cell, or two for the emoji ones, which only the emoji
# icons show). A style the icon set cannot show draws that set's default; the ASCII icons always draw |/-\.
SPINNER_STYLES = {
    "default": ("", SPIN_RATE, ("emoji", "symbols", "ascii")),
    "arc": ("◜◠◝◞◡◟", 10.0, ("emoji", "symbols")),
    "halves": ("◐◓◑◒", 8.0, ("emoji", "symbols")),
    "quarters": ("◴◷◶◵", 8.0, ("emoji", "symbols")),
    "orbit": ("⠈⠐⠠⢀⡀⠄⠂⠁", 10.0, ("emoji", "symbols")),
    "bars": ("▁▃▄▅▆▇▆▅▄▃", 10.0, ("emoji", "symbols")),
    "star": ("✶✸✹✺✹✷", 8.0, ("emoji", "symbols")),
    "moon": ("🌑🌒🌓🌔🌕🌖🌗🌘", 6.0, ("emoji",)),
    "clock": ("🕛🕐🕑🕒🕓🕔🕕🕖🕗🕘🕙🕚", 8.0, ("emoji",)),
    "earth": ("🌍🌎🌏", 4.0, ("emoji",)),
}
SPINNER_STYLE_DEFAULT = "default"


def spinner_frames(icons: str, style: str = SPINNER_STYLE_DEFAULT) -> tuple[str, float]:
    """(frames, frames a second) of the spinner style as this icon set draws it: the set's default when the style
    is unknown or needs glyphs the set does not use (emoji for the symbols, anything but ASCII for the ASCII set)."""
    frames, rate, sets = SPINNER_STYLES.get(style, SPINNER_STYLES[SPINNER_STYLE_DEFAULT])
    if not frames or icons not in sets:
        return SPINNERS.get(icons, SPINNERS["emoji"]), SPIN_RATE
    return frames, rate

# An inactive box's mark falls asleep, SNOOZE_STEP seconds a face, and goes round again for as long as it is inactive (it used to settle
# on the last two in turn). superseding "starting with eyes open": "the inactive faces animation
# should not include the two open eyes faces" (🙂 and 😐 are gone). Emoji: droopy, sleepy, yawn, eyes closed, asleep,
# snoozing. Every frame of a set is as wide as that set's static mark (dashboard.ICONS["idle"]).
SNOOZES = {"emoji": "😑😪🥱😌😴💤", "symbols": "◉◒○–z", "ascii": "Oo0-z"}
SNOOZE_STEP = 1.5

PULSE_PERIOD = 2.0                  # seconds per breath: 2 luminance changes per period = 1 a second (WCAG 2.3.1: < 3)
CELEBRATE_SECONDS = 1.0             # a finish sweep's whole life
SHIMMER_PERIOD = 1.4                # seconds for the light to cross a bar
SHIMMER_HOLD = 10.0                 # a bar counts as advancing this long after its count last went up
# The settings row "Comet speed": seconds per lap round the border (a trickle of output, then the cap with a lot).
# Slow is the default (once the comet was easy to see, the old pace, now "fast", was too quick).
COMET_SPEEDS = {"slow": (10.0, 5.0), "medium": (6.0, 2.5), "fast": (4.0, 1.5)}
COMET_SPEED_DEFAULT = "slow"
# The settings row "Comet on": `output` runs it round each box while it produces output (once
# the comet was easy to see: "only work with production"), `focus` round the selected box or active window always.
COMET_ON = ("output", "focus")
COMET_ON_DEFAULT = "output"
COMET_LAP_SLOW, COMET_LAP_FAST = COMET_SPEEDS[COMET_SPEED_DEFAULT]
COMET_HOLD = 15.0                   # seconds after a box's last output that its comet keeps running (the first 2 s hold showed it for a split second only)
OUTPUT_HOLD = 2.0                   # seconds of quiet (beyond the refresh interval) before a box stops counting as busy

# Gradient borders (the settings row "Gradient borders"): every border shades along its perimeter, its own colour
# (the box's state) -> a theme accent at the bottom-right corner -> back. `static` is drawn once per theme, size and
# state (cached: no frames); `rotating` turns it once per GRADIENT_LAP seconds, only while the tick already runs.
GRADIENT_MODES = ("static", "rotating", "off")
GRADIENT_DEFAULT = "static"
GRADIENT_LAP = 12.0                 # seconds per turn of a rotating gradient
GRADIENT_MIX = 0.6                  # how far toward the accent the far corner goes
NON_TEXT_CONTRAST = 3.0             # WCAG 1.4.11: every border cell against the background

FRAME_BUDGET = 0.040                # seconds: a safety net, not a target
BUDGET_WINDOW = 2.0                 # seconds of frames the median is taken over
NOTE_SECONDS = 15.0                 # how long the footer says that motion was reduced


def truecolor_env(env=None) -> bool:
    """Whether the terminal says it has 24-bit colour (VS Code's terminal sets COLORTERM=truecolor)."""
    return (env if env is not None else os.environ).get("COLORTERM", "").lower() in ("truecolor", "24bit")


# ---------- colour ----------
@lru_cache(maxsize=512)
def rgb(style: str | None, part: str = "color") -> tuple[int, int, int] | None:
    """A style string's foreground (or background) as (r, g, b); None for the terminal's default or a bad style."""
    if not style:
        return None
    try:
        s = Style.parse(style)
    except Exception:
        return None
    c = s.bgcolor if part == "bgcolor" else s.color
    if c is None or c.is_default:
        return None
    t = c.get_truecolor()
    return (t.red, t.green, t.blue)


def mix(a, b, t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def hexs(c) -> str:
    return "#%02x%02x%02x" % tuple(c)


@lru_cache(maxsize=8192)
def _style(color: str | None, bgcolor: str | None = None, bold: bool = False, reverse: bool = False) -> Style:
    return Style(color=color, bgcolor=bgcolor, bold=bold or None, reverse=reverse or None)


def luminance(c) -> float:
    def lin(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def at(stops, pos: float):
    """The colour at `pos` along stops ((position, rgb), ...), linear between them."""
    if pos <= stops[0][0]:
        return stops[0][1]
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if pos <= p1:
            return mix(c0, c1, (pos - p0) / (p1 - p0) if p1 > p0 else 1.0)
    return stops[-1][1]


@lru_cache(maxsize=1024)
def ramp(stops: tuple, n: int, bold: bool = False) -> tuple[Style, ...]:
    """n cell styles shading along stops, each cell coloured at its centre; cached per stops and width."""
    return tuple(_style(hexs(at(stops, (i + 0.5) / n)), bold=bold) for i in range(max(0, n)))


WHITE = (255, 255, 255)
BLACK = (0, 0, 0)



def contrast(a, b) -> float:
    """WCAG contrast ratio of two (r, g, b) colours."""
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class Palette:
    """A theme's colours for motion, computed once per theme (palette()). `rich` is False for the themes that use
    the terminal's own palette (mono, terminal): they get solid colours only."""

    def __init__(self, th: dict, warn_at: float = 0.7, fail_at: float = 0.9):
        self.th = th
        self.bg = rgb(th["bg"])
        self.rich = self.bg is not None
        if not self.rich:
            return
        c = lambda role: rgb(th[role]) or rgb(th["fg"])
        self.fg, self.dim, self.warn, self.title = c("fg"), c("dim"), c("warn"), c("title")
        mono = "italic" in th["fail"]       # phosphor, amber: one hue; failures bold and italic
        greens = [c(r) for r in ("done", "agent", "fg", "cmd")]
        green = max(greens, key=lambda x: x[1] - max(x[0], x[2]))
        red = c("title") if mono else c("fail")
        # ctx gauge: green -> amber at the warn level -> red at the fail level (a monochrome theme: its bright hue)
        self.gauge = ((0.0, green), (warn_at, self.warn), (fail_at, red), (1.0, red))
        self.wordmark = ((0.0, self.title), (0.5, c("main")), (1.0, c("agent")))
        # the comet's head: the title hue pushed away from the background (lighter on dark themes, darker on light
        # ones such as paper, where lightening it toward white made it all but vanish), then on
        # until it stands out from the background at 3:1 or more (WCAG non-text contrast)
        away = BLACK if luminance(self.bg) > 0.4 else WHITE
        self.comet = mix(self.title, away, 0.35)
        for k in range(1, 11):
            if contrast(self.comet, self.bg) >= 3.0:
                break
            self.comet = mix(self.title, away, 0.35 + 0.065 * k)
        self.ok = green if not mono else self.title
        self.bad = c("fail")
        # the low of a wait's breath: its text, in the background's color, keeps 3:1 on it
        self.warn_low = next((c for c in (mix(self.bg, self.warn, 0.45 + 0.05 * k) for k in range(12))
                              if contrast(c, self.bg) >= NON_TEXT_CONTRAST), self.warn)
        self.away = away
        # gradient accents, in order of preference: the first far enough from a border's own colour is used
        self.accents = (self.title, c("main"), c("agent"), c("cmd"))

    def accent_for(self, base) -> tuple[int, int, int]:
        """The colour a border of colour `base` shades toward: the theme's title colour, or (a border already in
        it, such as the selected box) the next of its accents that differs; failing all, `base` pushed away from
        the background."""
        for a in self.accents:
            if sum((x - y) ** 2 for x, y in zip(a, base)) >= 70 ** 2:
                return a
        return mix(base, self.away, 0.5)


_PALETTES: dict[str, Palette] = {}


def palette(name: str, th: dict) -> Palette:
    p = _PALETTES.get(name)
    if p is None or p.th is not th:
        p = _PALETTES[name] = Palette(th)
    return p


def bar_stops(pal: Palette, role_style: str, failed: bool = False) -> tuple:
    """A progress bar's stops over its whole width, like the ctx gauge's: from its box colour to the theme's green at
    100% (to the failure colour when tests failed), so the tip says how far it is. Never toward red otherwise: a bar
    that fills is good news, and red means failed on this dashboard."""
    base = rgb(role_style) or pal.fg
    return ((0.0, base), (1.0, pal.bad if failed else pal.ok))


def gradient_text(text, stops: tuple, base_style: str = ""):
    """`text` as a rich Text whose characters shade along stops (the header's wordmark): static, cached styles."""
    from rich.text import Text
    t = Text(style=base_style)
    styles = ramp(stops, len(text), bold=True)
    for ch, st in zip(text, styles):
        t.append(ch, style=st)
    return t


# ---------- pulse ----------
def pulse_level(age: float) -> float:
    """0..1, starting bright and breathing with PULSE_PERIOD."""
    return 0.5 + 0.5 * math.cos(2 * math.pi * age / PULSE_PERIOD)


def pulse_style(pal: Palette, level: float) -> Style:
    """Reverse-video-like: the theme's background on the warn colour, whose brightness breathes (quantised for the
    style cache)."""
    q = round(level * 24) / 24
    return _style(hexs(pal.bg), hexs(mix(pal.warn_low, pal.warn, q)), bold=True)


# ---------- gradient borders ----------
@lru_cache(maxsize=256)
def border_stops(pal: Palette, base: tuple) -> tuple:
    """A closed loop round a border: its own colour at the top-left corner, the accent at the bottom-right, its own
    colour again where the loop closes (so a rotating gradient has no seam)."""
    far = mix(base, pal.accent_for(base), GRADIENT_MIX)
    return ((0.0, base), (0.5, far), (1.0, base))


def readable(c, bg, away) -> tuple[int, int, int]:
    """`c`, pushed away from the background until it reaches NON_TEXT_CONTRAST against it (a mix of two readable
    colours can dip below both)."""
    k = 0
    while contrast(c, bg) < NON_TEXT_CONTRAST and k < 20:
        c = mix(c, away, 0.1)
        k += 1
    return c


GRADIENT_STEP = 5   # the most a channel changes from one band of the gradient to the next (invisible, and runs of
                    # one colour join into one segment: fewer for the frame's later passes)


@lru_cache(maxsize=512)
def gradient_colours(stops: tuple, P: int, bg: tuple, away: tuple) -> tuple:
    """The colour of each of a border's P cells (clockwise from the top-left corner), each readable on bg; banded in
    steps of at most GRADIENT_STEP per channel."""
    if P <= 0:
        return ()
    span = max(abs(x - y) for (_, a), (_, b) in zip(stops, stops[1:]) for x, y in zip(a, b))
    bands = max(2, min(P, round(span / GRADIENT_STEP) * (len(stops) - 1)))
    return tuple(readable(at(stops, (min(bands - 1, int((i + 0.5) / P * bands)) + 0.5) / bands), bg, away) for i in range(P))


@lru_cache(maxsize=2048)
def gradient_cells(stops: tuple, P: int, bg: tuple, away: tuple, shift: int = 0) -> dict[int, Style]:
    """The gradient as border-cell styles, turned `shift` cells clockwise; cached (a static border costs a lookup)."""
    cols = gradient_colours(stops, P, bg, away)
    return {(i + shift) % P: _style(hexs(c)) for i, c in enumerate(cols)} if P else {}


@lru_cache(maxsize=256)
def under_of(stops: tuple, P: int, bg: tuple, away: tuple, shift: int = 0):
    """index -> the gradient's color there (what a comet's tail and a sweep's fade blend back into); cached, so the
    same gradient gives the same function and comet_cells can look its cells up."""
    cols = gradient_colours(stops, P, bg, away)
    return lambda i: cols[(i - shift) % P] if P else None


# ---------- border painting: comet and celebration ----------
def perimeter(w: int, h: int) -> int:
    return 2 * w + 2 * max(0, h - 2) if w > 0 and h > 1 else 0


def cell_at(i: int, w: int, h: int) -> tuple[int, int]:
    """Perimeter index -> (row, column), clockwise from the top-left corner."""
    side = h - 2
    if i < w:
        return 0, i
    i -= w
    if i < side:
        return i + 1, w - 1
    i -= side
    if i < w:
        return h - 1, w - 1 - i
    i -= w
    return h - 2 - i, 0


def comet_tail(P: int) -> int:
    return max(6, min(28, P // 8))   # about an eighth of the border


COMET_HEAVY = 4   # the head and the first tail cells drawn with heavy box-drawing lines (━ ┃ ┏ …): thicker, not filled

# light (and rounded) box drawing -> heavy: one cell wide in rich and in VS Code's xterm.js (XTERM_WIDTH)
HEAVY = {"─": "━", "│": "┃", "┌": "┏", "┐": "┓", "└": "┗", "┘": "┛", "╭": "┏", "╮": "┓", "╰": "┗", "╯": "┛",
         "├": "┣", "┤": "┫", "┬": "┳", "┴": "┻", "┼": "╋",
         # the ASCII box (mono) has no heavy lines: its comet is a trail of = and # (ASCII, so mono stays plain)
         "-": "=", "|": "#", "+": "#"}


def _lab(c):
    """CIE L*a*b* of an (r, g, b) colour (D65), for perceptual colour differences."""
    def lin(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in c)
    x, y, z = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047, 0.2126 * r + 0.7152 * g + 0.0722 * b, \
              (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


@lru_cache(maxsize=4096)
def delta_e(a, b) -> float:
    """CIE76 colour difference: about 2 is just noticeable, 50+ is a different colour."""
    la, lb = _lab(a), _lab(b)
    return sum((p - q) ** 2 for p, q in zip(la, lb)) ** 0.5


@lru_cache(maxsize=256)
def comet_colour(pal: "Palette", border: tuple) -> tuple:
    """The comet's colour on a border of colour `border`: of the theme's own colours (and white, black and the
    border's complement), the one that differs most from the border (CIE76) while keeping 3:1 against the
    background (on many themes the comet was "very very subtle", a near twin of its border)."""
    comp = tuple(255 - v for v in border)
    cands = [pal.comet, pal.title, pal.warn, pal.bad, pal.ok, pal.fg, WHITE, BLACK, comp, *pal.accents]
    ok = [c for c in cands if contrast(c, pal.bg) >= 3.0] or [pal.comet]
    return max(ok, key=lambda c: delta_e(c, border))


def comet_cells(P: int, head: float, pal: Palette | None, border, bright: Style, under=None, cached: bool = True) -> dict:
    """The comet: a head and a fading tail, fading into `border` (or, over a gradient, `under(index)`); the first
    COMET_HEAVY cells are (Style, True): drawn with heavy lines. Without truecolor: a solid 3-cell segment in
    `bright`, its head heavy too. cached=False works the cells out afresh (the dashboard's frame cache off: tests
    compare the cached cells with these)."""
    if P <= 0:
        return {}
    h = int(head) % P
    if pal is None or border is None:
        return {(h - k) % P: (bright + LIT, True) for k in range(3)}   # (LIT: mono's # and = are no letters to light)
    return dict((_comet_cells if cached else _comet_cells.__wrapped__)(P, h, pal, tuple(border), bright, under))


@lru_cache(maxsize=1024)
def _comet_cells(P: int, h: int, pal: Palette, border: tuple, bright: Style, under) -> dict:
    """comet_cells with truecolor, its head at cell h: cached (the comet laps its border, so every place recurs)."""
    n = comet_tail(P)
    lit = comet_colour(pal, border)
    out = {}
    for k in range(n):   # a lit line, never a filled block (was terrible)
        f = (1 - k / n) ** 1.3
        i = (h - k) % P
        st = _style(hexs(mix(under(i) if under else border, lit, f)), bold=k < COMET_HEAVY)
        out[i] = (st, True) if k < COMET_HEAVY else st
    return out


def comet_letters(P: int, head: float, pal: Palette | None, bright: Style, border: tuple | None = None) -> dict:
    """What the comet does to text on the border (titles, badges, the gauge, the close mark): each character under
    it is lit, never filled: (colour, how far toward it, bold, the palette) with truecolor, else `bright` on the
    3-cell head. The colour is the line's, on a border of colour `border`; text near that colour already takes the
    one that stands out most from its own (_lit), so the light is seen on any text."""
    if P <= 0:
        return {}
    h = int(head) % P
    if pal is None:
        return {(h - k) % P: bright for k in range(3)}
    n = comet_tail(P)
    lit = comet_colour(pal, tuple(border)) if border is not None else pal.comet
    return {(h - k) % P: (lit, (1 - k / n) ** 1.6, k < 3, pal) for k in range(n)}


def _hue(s) -> str | None:
    """A style's (or colour's) colour as a name, with bright_ dropped (yellow and bright_yellow read as one hue);
    None for no colour or the terminal's default."""
    if isinstance(s, str):
        s = Style.parse(s)
    c = s.color if isinstance(s, Style) else s
    if c is None or c.is_default:
        return None
    return c.name.removeprefix("bright_")


def letter_style(th: dict, border=None) -> Style:
    """Without truecolor: the style the comet gives text on a border. Bold in the first theme colour that is neither
    the title's nor the border's, so the letters visibly change (bold in the title colour alone left the terminal
    theme's titles, already bold in the default colour, unchanged as the comet passed); else bold in the title colour."""
    avoid = {_hue(th["title"].replace("reverse ", "")), _hue(border) if border is not None else None}
    for role in ("warn", "main", "wait", "agent", "cmd"):
        c = Style.parse(th[role]).color
        if c is not None and not c.is_default and _hue(c) not in avoid:
            return _style(c.name, bold=True)
    # a theme without colours (mono, whose titles are already bold): bold and underlined, still never a fill
    return Style.parse("bold underline " + th["title"].replace("reverse ", ""))


def _sweep(P: int, t: float):
    """(index, at the advancing edge) for each cell a finish sweep covers at t, and how far it has faded."""
    half = P / 2
    reach = half * min(1.0, t / 0.7)
    fade = 0.0 if t < 0.75 else (t - 0.75) / 0.25
    out = []
    for k in range(int(math.ceil(reach)) + 1):
        if k > reach:
            break
        edge = reach - k < 2 and reach < half
        out += [(k % P, edge), ((-k) % P, edge)]
    return out, fade


def sweep_cells(P: int, t: float, colour, pal: Palette | None, border, solid: Style, under=None) -> dict[int, Style]:
    """A finish sweep at t (0..1 of its life): two arms from the top-left corner meet at the bottom-right over the
    first 70 %, the whole ring holds, then (truecolor) fades back to the border colour (or the gradient under it)."""
    if P <= 0 or t >= 1:
        return {}
    cells, fade = _sweep(P, t)
    out = {}
    for i, edge in cells:
        if pal is None or border is None or colour is None:
            out[i] = solid
        else:
            c = mix(colour, WHITE, 0.5) if edge else colour
            out[i] = _style(hexs(mix(c, under(i) if under else border, fade)), bold=True)
    return out


def sweep_letters(P: int, t: float, colour, pal: Palette | None, solid: Style) -> dict:
    """The sweep over text on the border: lit in its colour, fading back to the text's own."""
    if P <= 0 or t >= 1:
        return {}
    cells, fade = _sweep(P, t)
    if pal is None or colour is None:
        solid += Style(meta={"sweep": 1})
        return {i: solid for i, _ in cells}
    return {i: (mix(colour, WHITE, 0.5) if edge else colour, 1 - fade, True) for i, edge in cells}


_PAINTED: dict = {}      # (cache key, size, row, its segments) -> the painted row: a static gradient is a lookup
PAINTED_MAX = 4096
_ROWS: dict = {}         # (cache key, size) -> (a static painter's cells, them sorted into rows [(row, {column: Style})])
ROWS_MAX = 256


def _by_row(cells: dict, w: int, h: int, letters: dict | None = None) -> list:
    """Perimeter cells (and letters) as [(row, [{column: Style}, {column: lit}])], rows off the panel dropped."""
    rows: dict[int, list[dict, dict]] = {}
    for i, st in cells.items():
        y, x = cell_at(i, w, h)
        rows.setdefault(y, [{}, {}])[0][x] = st
    for i, lit in (letters or {}).items():
        y, x = cell_at(i, w, h)
        rows.setdefault(y, [{}, {}])[1][x] = lit
    return [(y, r) for y, r in rows.items() if 0 <= y < h]


def paint(lines: list[list[Segment]], w: int, cells: dict[int, Style], chars: set, letters: dict | None = None,
          plain_bg=None, cache=None) -> list[list[Segment]]:
    """Restyle border cells: `cells` the box drawing's own characters; `letters` (the comet or a sweep passing) the
    text sitting on the border, each character kept as it is (same glyph, same width, its click metadata intact)
    and lit: a color and bold, never a background. Text drawn in reverse or on a background of its own (the
    selected box's title, a wait's highlight) is left as it is: the light passes behind it. `cache`: a key that
    fixes `cells` for this size (a static gradient's), so an unchanged row is painted once and then looked up (and
    the cells are sorted into rows once per size)."""
    h = len(lines)
    if cache is None or letters:
        for y, (cols, lcols) in _by_row(cells, w, h, letters):
            lines[y] = _paint_line(lines[y], cols, chars, lcols, plain_bg)
        return lines
    rk = (cache, w, h)
    ent = _ROWS.get(rk)
    if ent is None or ent[0] is not cells:   # the very same cells (gradient_cells is cached): reuse their rows
        if len(_ROWS) >= ROWS_MAX:
            _ROWS.clear()
        ent = _ROWS[rk] = (cells, [(y, cols) for y, (cols, _) in _by_row(cells, w, h)])
    for y, cols in ent[1]:
        k = (cache, w, h, y, tuple(lines[y]))
        got = _PAINTED.get(k)
        if got is None:
            if len(_PAINTED) >= PAINTED_MAX:
                _PAINTED.clear()
            got = _PAINTED[k] = _paint_line(lines[y], cols, chars, None, plain_bg)
        lines[y] = list(got)
    return lines


LIT = Style(meta={"lit": 1})   # on every letter lit: the box, its window's title line and the lines it shares with a
                               # neighbor may each pass over it, and it is lit once
PLAIN_COLOR = Style(color="default")


def _lit(style: Style | None, lit, plain_bg) -> Style | None:
    """A border letter's style under the comet: None to leave it (reverse, its own background, or nothing to do)."""
    if style is not None and (style.reverse or style.bgcolor is not None and style.bgcolor != plain_bg
                              or style.meta and style.meta.get("lit")):
        return None
    if isinstance(lit, Style):
        got = (style + lit) if style else lit
        if got == style and not lit.meta.get("sweep"):   # (text in the comet's very color already still changes; a
            got += PLAIN_COLOR                           # sweep's color says how it ended, so it stays)
        return got + LIT
    colour, f, bold, *pal = lit
    own = None
    if style is not None and style.color is not None and not style.color.is_default:
        t = style.color.get_truecolor()
        own = (t.red, t.green, t.blue)
    if own is None and f < 0.5:
        return None
    if own and pal and delta_e(own, colour) < 40:   # (as far as the line's colour is from its border)
        colour = comet_colour(pal[0], own)
    add = _style(hexs(mix(own, colour, f) if own else colour), bold=bold)
    return ((style + add) if style else add) + LIT


lit_letter = _lit


def paint_row(line: list[Segment], cols: dict, chars, lcols: dict, plain_bg=None) -> list[Segment]:
    """One row's border cells and text lit, as paint does a whole box."""
    return _paint_line(line, cols, chars, lcols, plain_bg)


def paint_letters(line: list[Segment], lcols: dict, chars: set, plain_bg=None) -> list[Segment]:
    """One row's text lit where `lcols` says ({column: lit}, as paint's letters): the line characters left as
    they are."""
    return _paint_line(line, {}, chars, lcols, plain_bg)


def _paint_line(line: list[Segment], cols: dict[int, Style], chars: set, lcols: dict | None = None,
                plain_bg=None) -> list[Segment]:
    lcols = lcols or {}
    xs = sorted({*cols, *lcols})
    if not xs:
        return line
    nxs = len(xs)
    out, x, j = [], 0, 0
    for si, seg in enumerate(line):
        while j < nxs and xs[j] < x:   # xs[j]: the first painted cell at or after x
            j += 1
        if j >= nxs:                   # past the last painted cell: the rest of the row as it is
            out.extend(line[si:])
            break
        text, style, ctrl = seg
        if ctrl:
            out.append(seg)
            continue
        n = cell_len(text)
        if xs[j] >= x + n:             # no painted cell in this segment (a box's body: one test)
            out.append(seg)
            x += n
            continue
        plain = []   # unpainted characters stay together in one segment
        painted_last = False
        # the box's own line (a title's filler run ends in a space), not a title sharing an ASCII box's - | +
        line_run = None   # worked out the first time a heavy cell needs it
        for ch in text:
            cw = cell_len(ch)
            new = None
            if ch in chars:
                st = cols.get(x)
                if isinstance(st, tuple):   # (style, heavy): the comet's head draws the line heavier
                    st, heavy = st
                    if heavy:
                        if line_run is None:
                            line_run = all(c in chars or c == " " for c in text)
                        if line_run:
                            ch = HEAVY.get(ch, ch)
                        elif lcols.get(x) is not None:   # (a hyphen in a title, in the ASCII box's line character)
                            st, new = None, _lit(style, lcols[x], plain_bg)
                if st is not None:
                    new = (style + st) if style else st
            elif lcols and not ch.isspace():
                lit = lcols.get(x)
                if lit is None and cw > 1:
                    lit = lcols.get(x + 1)
                if lit is not None:
                    new = _lit(style, lit, plain_bg)
            if new is not None:
                if plain:
                    out.append(Segment("".join(plain), style))
                    plain = []
                if out and out[-1][1] is new and painted_last:   # a run of one colour: one segment
                    out[-1] = Segment(out[-1][0] + ch, new)
                else:
                    out.append(Segment(ch, new))
                painted_last = True
                x += cw
                continue
            else:
                plain.append(ch)
                painted_last = False
            x += cw
        if plain:
            out.append(Segment("".join(plain), style))
    return out


def shimmer_boost(n: int, phase: float) -> dict[int, float]:
    """How much each of a bar's n filled cells is lit (0..1) at phase (0..1): a 3-cell light crossing the bar."""
    if n <= 0:
        return {}
    centre = phase * (n + 4) - 2
    out = {}
    for i in range(n):
        d = abs(i - centre)
        if d < 1.6:
            out[i] = 1 - d / 1.6
    return out


# ---------- messages: what a key did, said for a moment (the Messages setting) ----------
# the default
# the owner chose: rise and fade. Where each value draws a message is Dashboard.message_marks (dash_frame.py); here is
# only its clock: where it is and how faded, `age` seconds into its `life` (both from the note, never from a file).
MESSAGES = ("rise", "toast", "marquee", "keys")   # the setting's values, in its order (keys: ahead of the key hints)
MESSAGES_DEFAULT = "rise"
RISE_SECS = 3.0         # a message rises over the last this many seconds of its life (all of a 3 s one) ...
RISE_ROWS = 3           # ... this many rows, easing out ...
RISE_FADE = 2.0         # ... and fades toward the background over its last 2 s (truecolor)
RISE_GONE = 0.15        # its last moment draws nothing: the fade has all but reached the background by then
TOAST_FADE = 0.5        # a toast fades over its last half second (truecolor)
MARQUEE_LONGEST = 10.0  # a message said for longer (a lost release's note) stands still on the status line


def rise_at(age: float, life: float, rows: int = RISE_ROWS) -> tuple[int, float] | None:
    """(rows risen, fade 0..1) of a rising message; None in its last moment (gone). A message said for longer than
    RISE_SECS stands still until its last RISE_SECS."""
    move = min(life, RISE_SECS)
    t = age - (life - move)
    if t < 0:
        return 0, 0.0
    left = life - age
    if left < RISE_GONE:
        return None
    p = min(1.0, t / move) if move > 0 else 1.0
    return round(rows * (1 - (1 - p) ** 2)), max(0.0, min(1.0, 1 - left / RISE_FADE))


def toast_fade(age: float, life: float) -> float:
    """How far a toast has faded (0..1): only over its last TOAST_FADE seconds."""
    return max(0.0, min(1.0, 1 - (life - age) / TOAST_FADE))


def marquee_x(age: float, life: float, span: int, w: int) -> int:
    """A crossing message's first cell on a line `span` cells wide: from just past the right end to just past the left
    once over its life, fast in, slow through the middle (where it is read), fast out."""
    p = max(0.0, min(1.0, age / life)) if life > 0 else 1.0
    q = 0.5 + 4 * (p - 0.5) ** 3
    return round(span - q * (span + w))


def message_moving(style: str, age: float, life: float, fades: bool) -> bool:
    """The message changes from frame to frame now (the animation tick runs): rising, crossing, or a toast fading."""
    if style == "rise":
        return age >= life - RISE_SECS
    if style == "toast":
        return fades and age >= life - TOAST_FADE
    return style == "marquee" and life <= MARQUEE_LONGEST


def message_due(style: str, age: float, life: float, fades: bool) -> float | None:
    """Seconds until a message that stands still starts to move (the loop wakes then); None when it moves already or
    never will before it goes (flash_left wakes the loop for that)."""
    start = life - RISE_SECS if style == "rise" else life - TOAST_FADE if style == "toast" and fades else None
    return start - age if start is not None and start > age else None


def faded(c, bg, t: float) -> str:
    """Color `c` blended toward the background `bg` by t (0 none, 1 all the way), as #rrggbb."""
    return hexs(mix(c, bg, t))


# ---------- the title name: "spyrig" comes, plays, goes, and comes back elsewhere on the title bar ----------
# Drawn on the title bar's own line between the project and the session title (Dashboard.title_name_fill), never over
# text. Each appearance: an entrance, a loop, an exit, then hidden; the next one picks another place and entrance.
TITLE_NAME = "spyrig"
TITLE_ENTER = (2.0, 3.0)     # seconds an entrance plays
TITLE_LOOP = (3.0, 5.0)      # seconds the loop plays
TITLE_EXIT = (2.0, 3.0)      # seconds an exit plays
# seconds hidden between appearances, a random time in the range, by the Title name setting (off is the row's own)
TITLE_EVERY = {"often": (3.0, 20.0), "sometimes": (5.0, 60.0), "rarely": (5.0, 120.0)}
TITLE_EVERY_DEFAULT = "often"
TITLE_HIDE = TITLE_EVERY[TITLE_EVERY_DEFAULT]
TITLE_FIRST = (5.0, 20.0)    # seconds before the first appearance (no longer than the setting's own wait)
TITLE_MARGIN = 2             # border cells kept between the name and the text on either side
TITLE_MOVE = 0.35            # the next place is at least this far (0..1 of the free line) from the last
# The drawing changes only on a step: no cell changes more than 1 / TITLE_STEP times a second (WCAG 2.3.1: < 3).
TITLE_STEP = 0.35
TITLE_ENTRANCES = ("type", "decode", "spread", "slide", "brackets", "spin", "converge")
TITLE_LOOPS = ("wave", "drift", "marquee", "pingpong", "swap")
TITLE_EXITS = ("untype", "dissolve", "collapse", "slide", "brackets", "spin", "scatter")
TITLE_SCRAMBLE = "#%&*+=?@"  # decode's passing glyphs (ASCII: one cell everywhere)
TITLE_SPIN = "|/-\\"         # spin's spinners, a quarter turn a step (ASCII: one cell everywhere)
TITLE_CATCH_UP = 300.0       # seconds behind (the row was off, Motion not full): start over hidden instead


class TitleName:
    """The title name's clock. phase is hidden, enter, loop or exit, from `start` to `end`; `effect` names how it
    plays and `place` is where (0..1 along the free line). cells() draws it from that alone: no file, no data."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.phase, self.effect, self.start, self.end = "new", "", 0.0, 0.0
        self.place, self.entrance = 0.5, ""
        self.order: tuple = ()                  # dissolve and spin: the order the letters land or go
        self.hide = TITLE_HIDE                  # seconds hidden between appearances (the setting: every())
        self._seen: float | None = None         # the last time advance() ran (a held clock moves its phase along)

    def _span(self, lo_hi: tuple) -> float:
        return self.rng.uniform(*lo_hi)

    def _steps(self, lo_hi: tuple) -> float:
        """A shown phase's length: a whole number of steps within lo_hi, so every change falls on one grid of steps
        from the entrance on (no two changes closer than TITLE_STEP, across phases too)."""
        lo, hi = math.ceil(lo_hi[0] / TITLE_STEP - 1e-9), math.floor(lo_hi[1] / TITLE_STEP + 1e-9)
        return self.rng.randint(lo, max(lo, hi)) * TITLE_STEP

    def _set(self, phase: str, start: float, secs: float, effect: str = "") -> None:
        self.phase, self.start, self.end, self.effect = phase, start, start + secs, effect

    def _next(self) -> None:
        """Go on to the next phase, starting where this one ended."""
        t = self.end
        if self.phase == "hidden":
            self.place = self._away(self.place) if self.entrance else self.rng.random()   # the first: anywhere
            self.entrance = self.rng.choice([e for e in TITLE_ENTRANCES if e != self.entrance])
            self.order = tuple(self.rng.sample(range(len(TITLE_NAME)), len(TITLE_NAME)))
            self._set("enter", t, self._steps(TITLE_ENTER), self.entrance)
        elif self.phase == "enter":
            self._set("loop", t, self._steps(TITLE_LOOP), self.rng.choice(TITLE_LOOPS))
        elif self.phase == "loop":
            exit_ = self.rng.choice(TITLE_EXITS)
            self.order = tuple(self.rng.sample(range(len(TITLE_NAME)), len(TITLE_NAME)))
            self._set("exit", t, self._steps(TITLE_EXIT), exit_)
        else:
            self._set("hidden", t, self._span(self.hide))

    def _away(self, prev: float) -> float:
        """A place at least TITLE_MOVE from prev (0..1), else anywhere."""
        lo, hi = max(0.0, prev - TITLE_MOVE), min(1.0, prev + TITLE_MOVE)
        room = lo + (1.0 - hi)
        if room <= 0:
            return self.rng.random()
        x = self.rng.uniform(0, room)
        return x if x < lo else hi + (x - lo)

    def advance(self, now: float, running: bool = True) -> None:
        """Bring the phase up to `now`. Not running (unfocused with "Animate unfocused" off, paused): the clock holds,
        so the name stays as it was and goes on from there."""
        if self.phase == "new":
            self._set("hidden", now, self._span((min(TITLE_FIRST[0], self.hide[0]), min(TITLE_FIRST[1], self.hide[1]))))
        elif not running and self._seen is not None:
            held = max(0.0, now - self._seen)
            self.start += held
            self.end += held
        self._seen = now
        if now - self.end > TITLE_CATCH_UP:
            self._set("hidden", now, self._span(self.hide))
        while now >= self.end:
            self._next()

    def every(self, hide: tuple, now: float) -> None:
        """The Title name setting's wait between appearances; a wait already longer than the new one is cut to it."""
        if hide == self.hide:
            return
        self.hide = hide
        if self.phase == "hidden" and self.end - now > hide[1]:
            self.end = now + self._span(hide)

    def appear_at(self, when: float, now: float) -> None:
        """Hidden from `now` until `when`, then it appears as ever (the demo films it at a moment it chooses)."""
        self._set("hidden", now, max(0.0, when - now))
        self._seen = now

    def shown(self) -> bool:
        return self.phase in ("enter", "loop", "exit")

    def due(self, now: float) -> float:
        """Seconds to the next change: the next step while shown, the end of the phase while hidden."""
        if not self.shown():
            return max(0.05, self.end - now)
        into = now - self.start
        return max(0.05, min(TITLE_STEP - into % TITLE_STEP, self.end - now))

    def cells(self, n: int, now: float) -> list | None:
        """The free line of n cells: None for a cell the border's own line keeps, else (character, kind), kind being
        "letter", "lit" (the loop's light: uppercase too) or "ghost" (on its way in or out). None when hidden or the line
        has no room for the name and its margins (that appearance is skipped)."""
        word, w = TITLE_NAME, len(TITLE_NAME)
        lo, hi = TITLE_MARGIN, n - TITLE_MARGIN           # cells the name may use: [lo, hi)
        if not self.shown() or hi - lo < w:
            return None
        home = lo + round(self.place * (hi - lo - w))
        last = max(1, round((self.end - self.start) / TITLE_STEP) - 1)
        steps = min(last, int((now - self.start) / TITLE_STEP + 1e-6))
        p = min(1.0, steps / last)                        # 0..1 through the phase, a step at a time: 1 on its last step
        letters: list = [(ch, "letter") for ch in word]   # by letter: (character, kind) or None (not drawn)
        at = home
        placed: list | None = None                        # converge and scatter: (cell, (character, kind)) by letter
        e = self.effect
        order = self.order or tuple(range(w))
        if e == "brackets":   # [ and ] stand outside the letters: room for them too when the line has it
            letters = [None] * (w + 2)
            at = min(max(lo, home - 1), hi - w - 2) if hi - lo >= w + 2 else home - 1
        if self.phase == "enter":
            k = p * (w + 1)
            if e == "type":
                letters = [(ch, "letter") if i < int(k) else ("_", "ghost") if i == int(k) else None
                           for i, ch in enumerate(word)]
            elif e == "decode":
                letters = [(ch, "letter") if k >= i + 1 else
                           (TITLE_SCRAMBLE[(i * 7 + steps * 3) % len(TITLE_SCRAMBLE)], "ghost") if k >= i * 0.5 else None
                           for i, ch in enumerate(word)]
            elif e == "spread":
                rank = sorted(range(w), key=lambda i: (abs(i - (w - 1) / 2), i))
                letters = [None] * w
                for r, i in enumerate(rank):
                    letters[i] = (word[i], "letter") if k >= r + 1 else (".", "ghost") if k >= r else None
            elif e == "brackets":   # [] in the middle open outward, the letters between them
                self._bracket(letters, word, round(p * w))
            elif e == "spin":       # a spinner in every cell; the letters land one by one, in a random order
                letters = [(ch, "letter") if k >= order.index(i) + 1 else
                           (TITLE_SPIN[(steps + i) % len(TITLE_SPIN)], "ghost") for i, ch in enumerate(word)]
            elif e == "converge":   # the two halves come in from the ends of the line
                placed = [(round(self._edge(i, lo, hi, w) + p * (home + i - self._edge(i, lo, hi, w))), (ch, "letter"))
                          for i, ch in enumerate(word)]
            else:   # slide in from the left end of the line
                at = round(lo - w + p * (home - lo + w))
        elif self.phase == "loop":
            if e == "wave":
                lit = steps % (w + 2)
                letters = [(ch.upper(), "lit") if i == lit else (ch, "letter") for i, ch in enumerate(word)]
            elif e == "drift":
                sway = (0, 1, 2, 1, 0, -1, -2, -1)[steps % 8]
                at = max(lo, min(hi - w, home + sway))
            elif e == "pingpong":   # the light goes back and forth
                b = steps % (2 * w - 2)
                lit = b if b < w else 2 * w - 2 - b
                letters = [(ch.upper(), "lit") if i == lit else (ch, "letter") for i, ch in enumerate(word)]
            elif e == "swap":       # two neighbors trade places for two steps, then go back, along the name
                letters = list(letters)
                if steps % 4 in (1, 2):
                    j = (steps // 4) % (w - 1)
                    letters[j], letters[j + 1] = letters[j + 1], letters[j]
            else:   # marquee: the letters turn through the name's cells, a gap going round
                ring = word + " "
                r = (steps // 2) % len(ring)
                turned = ring[r:] + ring[:r]
                letters = [(ch, "letter") if ch != " " else None for ch in turned[:w]]
        else:
            k = p * (w + 1)
            if e == "untype":
                letters = [(ch, "letter") if i < w - int(k) else None for i, ch in enumerate(word)]
            elif e == "dissolve":
                letters = [None] * w
                for r, i in enumerate(self.order or range(w)):
                    letters[i] = None if k >= r + 1 else (".", "ghost") if k >= r else (word[i], "letter")
            elif e == "collapse":
                rank = sorted(range(w), key=lambda i: (-abs(i - (w - 1) / 2), i))
                letters = [None] * w
                for r, i in enumerate(rank):
                    letters[i] = None if k >= r + 1 else (".", "ghost") if k >= r else (word[i], "letter")
            elif e == "brackets":   # [ and ] close in on the letters, then go
                if p < 1:
                    self._bracket(letters, word, w - round(p * w))
            elif e == "spin":       # the letters turn to spinners one by one, then the spinners go
                k = p * (w + 2)
                letters = [None if k >= w + 1 else (TITLE_SPIN[(steps + i) % len(TITLE_SPIN)], "ghost")
                           if k >= order.index(i) + 1 else (ch, "letter") for i, ch in enumerate(word)]
            elif e == "scatter":    # the two halves fly off to the ends of the line
                placed = [] if p >= 1 else [(round(home + i + p * (self._edge(i, lo, hi, w) - home - i)), (ch, "letter"))
                                            for i, ch in enumerate(word)]
            else:   # slide out past the right end of the line
                at = round(home + p * (hi - home))
        out: list = [None] * n
        for x, cell in placed if placed is not None else ((at + i, c) for i, c in enumerate(letters)):
            if cell is not None and lo <= x < hi:
                out[x] = cell
        return out

    @staticmethod
    def _bracket(cells: list, word: str, shown: int) -> None:
        """brackets: the middle `shown` letters between [ and ] (cells has one more cell either side of the name)."""
        left = (len(word) - shown) // 2
        for i in range(left, left + shown):
            cells[i + 1] = (word[i], "letter")
        cells[left], cells[left + shown + 1] = ("[", "lit"), ("]", "lit")

    @staticmethod
    def _edge(i: int, lo: int, hi: int, w: int) -> int:
        """converge and scatter: where letter i is at the far end of its half's travel, just past the line's left or
        right end (so the halves come in from out of sight and go out of it)."""
        half = (w + 1) // 2
        return lo - half + i if i < half else hi + i - half


# ---------- the screensaver ----------
RAIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ<>*+=-:;|"   # ASCII: one cell in every font and terminal
# half-width katakana (U+FF66-U+FF9D, one cell in rich and xterm.js; a
# terminal font without them falls back to one that has them) with digits and a few symbols, as the film's rain; the
# ascii icon set keeps RAIN_CHARS
RAIN_MATRIX = "".join(chr(c) for c in range(0xFF66, 0xFF9E)) + "0123456789" + ':."=*+-<>|'


def rain_chars(icons: str) -> str:
    """The rain's glyphs for an icon set: Matrix katakana, or plain ASCII with the ascii icons."""
    return RAIN_CHARS if icons == "ascii" else RAIN_MATRIX
RAIN_LEVELS = 6


def rain_styles(pal: Palette | None, th: dict) -> tuple[Style, Style, tuple[Style, ...]]:
    """(background, head, trail levels bright -> dark) for the rain, tinted by the theme (phosphor: green); without
    a truecolor palette, solid styles from the theme's own roles."""
    if pal is not None and pal.rich:
        bg = hexs(pal.bg)
        hue = max((rgb(th[r]) or pal.fg for r in ("agent", "fg", "main")), key=lambda c: max(c) - min(c) + max(c) / 4)
        head = _style(hexs(mix(hue, WHITE, 0.7)), bg, bold=True)
        trail = tuple(_style(hexs(mix(pal.bg, hue, 1 - k / RAIN_LEVELS * 0.85)), bg) for k in range(RAIN_LEVELS))
        return _style(None, bg), head, trail
    base = Style.parse(th["agent"]) if th["agent"] != "default" else Style()
    dim = Style.parse(th["dim"]) if th["dim"] != "default" else Style(dim=True)
    head = Style(bold=True) + (Style.parse(th["title"]) if th["title"] != "default" else Style())
    return Style(), head, (base + Style(bold=True), base, base, dim, dim, dim)


SAVER_BANDS = 12          # the rain's hue bands across the screen (truecolor): few styles, a smooth sweep
SAVER_LAP = 9.0           # seconds for the comet to lap the screen's frame
SAVER_STARS = (1.8, 4.5)  # seconds between shooting comets crossing the rain
SAVER_WORD = "spyrig"
FRAME = {"tl": "╭", "tr": "╮", "bl": "╰", "br": "╯", "h": "─", "v": "│"}   # a theme with no box of its own


def frame_chars(th: dict) -> dict:
    """The screensaver frame's characters in the theme's own box (th["box"]: ROUNDED, SQUARE, DOUBLE, ASCII), so mono's
    frame is ASCII like its every other frame; FRAME when the theme names none."""
    b = getattr(rich_box, str(th.get("box", "")), None)
    if not isinstance(b, rich_box.Box):
        return dict(FRAME)
    return {"tl": b.top_left, "tr": b.top_right, "bl": b.bottom_left, "br": b.bottom_right, "h": b.top, "v": b.head_left}


class SaverLook:
    """The screensaver's styles for one theme. Truecolor: the rain hued along the theme's gradient across the screen,
    a gradient frame round the screen with a comet lapping it, shooting comets in the comet's colour, the wordmark
    in the gradient; every colour readable on the background (NON_TEXT_CONTRAST). Without truecolor: solid colours
    from the theme's roles, the comets bold in the title colour."""

    def __init__(self, pal: Palette | None, th: dict):
        self.rich = pal is not None and pal.rich
        self.chars = frame_chars(th)
        if not self.rich:
            bg, head, trail = rain_styles(None, th)
            self.bg, self.bands = bg, [(head, trail)]
            self.frame_solid = Style.parse(th["dim"]) if th["dim"] != "default" else Style(dim=True)
            self.lit_solid = head
            self.word_solid = head
            return
        self.pal, bgh = pal, hexs(pal.bg)
        self.bg = _style(None, bgh)
        roles = [*pal.accents] + ([] if "italic" in th["fail"] else [rgb(th["wait"]) or pal.fg])
        hues = []
        for c in (readable(c, pal.bg, pal.away) for c in roles):   # one of each visibly different colour
            if all(delta_e(c, h) >= 18 for h in hues):
                hues.append(c)
        if len(hues) < 2:
            hues.append(readable(mix(hues[0], pal.away, 0.5), pal.bg, pal.away))
        self.stops = tuple((i / len(hues), c) for i, c in enumerate(hues)) + ((1.0, hues[0]),)
        self.bands = []
        for b in range(SAVER_BANDS):
            hue = at(self.stops, (b + 0.5) / SAVER_BANDS)
            head = _style(hexs(mix(hue, WHITE, 0.4)), bgh, bold=True)
            trail = tuple(_style(hexs(mix(pal.bg, hue, 1 - k / RAIN_LEVELS * 0.72)), bgh) for k in range(RAIN_LEVELS))
            self.hues = getattr(self, "hues", []) + [hue]
            self.bands.append((head, trail))
        self.lit = comet_colour(pal, tuple(hues[0]))
        self._frames: dict[int, tuple] = {}

    def band(self, x: int, w: int, phase: float = 0.0):
        """(head, trail) of the hue band at column x of w, the gradient drifted `phase` of a lap across the screen."""
        n = len(self.bands)
        return self.bands[int((x / max(1, w) + phase) * n) % n]

    def frame_colours(self, P: int) -> tuple:
        """The frame's colour at each of its P cells (clockwise from the top-left corner), a closed gradient loop."""
        got = self._frames.get(P)
        if got is None:
            got = self._frames[P] = gradient_colours(self.stops, P, self.pal.bg, self.pal.away)
        return got

    def frame(self, P: int, i: int) -> Style:
        if not self.rich:
            return self.frame_solid
        return _style(hexs(self.frame_colours(P)[i]), hexs(self.pal.bg))

    def comet(self, P: int, head: float) -> dict:
        """The frame's comet: index -> (style, heavy), fading from the comet colour into the frame's gradient."""
        if P <= 0:
            return {}
        h = int(head) % P
        if not self.rich:
            return {(h - k) % P: (self.lit_solid, True) for k in range(3)}
        n, cols, out = comet_tail(P), self.frame_colours(P), {}
        for k in range(n):
            i = (h - k) % P
            st = _style(hexs(mix(cols[i], self.lit, (1 - k / n) ** 0.8)), hexs(self.pal.bg), bold=k < COMET_HEAVY)
            out[i] = (st, k < COMET_HEAVY)
        return out

    def star(self, k: int, n: int, x: int, w: int, phase: float = 0.0) -> Style:
        """A shooting comet's cell k behind its head (0) of a tail n long at column x: white-hot at the head, then the
        hue of the band it crosses, fading into the background."""
        if not self.rich:
            return self.lit_solid if k < 2 else self.frame_solid
        hue = self.hues[int((x / max(1, w) + phase) * len(self.hues)) % len(self.hues)]
        c = mix(hue, WHITE, 0.75) if k < 2 else mix(self.pal.bg, hue, (1 - k / n) ** 0.7)
        return _style(hexs(c), hexs(self.pal.bg), bold=k < 3)

    def word(self, i: int, n: int) -> Style:
        if not self.rich:
            return self.word_solid
        return _style(hexs(at(self.stops, (i + 0.5) / n)), hexs(self.pal.bg), bold=True)


class Rain:
    """The screensaver: Matrix-style rain on every other column (bright heads, fading tails), framed by a border
    round the screen with a comet lapping it, shooting comets now and then and the wordmark in the middle. State
    moves with the clock (dt capped, so a pause does not jump); the glyph grid is drawn once and flickers a little."""

    def __init__(self, seed: int | None = None, chars: str = RAIN_MATRIX):
        self.rng = random.Random(seed)
        self.chars = chars
        self.size = (0, 0)
        self.t = None
        self.cols: list[list[float]] = []   # per drawn column: [head row, rows per second, trail length]
        self.grid: list[list[str]] = []
        self.lap = self.rng.uniform(0, 1)   # the frame comet's place, in laps
        self.stars: list[list[float]] = []  # shooting comets: [head x, row, cells per second, tail length]
        self.next_star = 0.6
        self.drift = 0.0                    # how far the hue gradient has drifted across the screen, in laps

    def _column(self, h: int, start: bool) -> list[float]:
        r = self.rng
        return [r.uniform(-h, h) if start else r.uniform(-h * 0.6, 0), r.uniform(6, 22), r.uniform(h * 0.25, h * 0.9)]

    def step(self, w: int, h: int, now: float) -> None:
        if (w, h) != self.size:
            self.size = (w, h)
            self.cols = [self._column(h, True) for _ in range(0, w, 2)]
            self.grid = [[self.rng.choice(self.chars) for _ in range(w)] for _ in range(h)]
            self.stars = []
            self.t = now
        dt = 0.0 if self.t is None else max(0.0, min(0.2, now - self.t))
        self.t = now
        for c in self.cols:
            c[0] += c[1] * dt
            if c[0] - c[2] > h:
                c[:] = self._column(h, False)
        for _ in range(max(1, w * h // 400)):   # a little flicker in the glyphs
            self.grid[self.rng.randrange(h)][self.rng.randrange(w)] = self.rng.choice(self.chars)
        self.lap = (self.lap + dt / SAVER_LAP) % 1.0
        self.drift = (self.drift + dt / (SAVER_LAP * 3)) % 1.0
        for s in self.stars:
            s[0] += s[2] * dt
        self.stars = [s for s in self.stars if s[0] - s[3] < w]
        self.next_star -= dt
        if self.next_star <= 0 and h > 6 and w > 20:
            r = self.rng
            self.stars.append([-1.0, float(r.randrange(2, h - 2)), r.uniform(w / 2.2, w / 1.2), r.uniform(14, 34)])
            self.next_star = r.uniform(*SAVER_STARS)

    def lines(self, w: int, h: int, look: "SaverLook", label: str = "") -> list[list[Segment]]:
        """The screen as segment lines: rain, then the shooting comets, the frame and its comet, the wordmark and the
        label on the frame's bottom edge; runs of one style are merged."""
        grid = [[(" ", look.bg) for _ in range(w)] for _ in range(h)]
        for x in range(0, w, 2):   # the rain
            if x // 2 >= len(self.cols):
                break
            hy, _, ln = self.cols[x // 2]
            head, trail = look.band(x, w, self.drift)
            n = len(trail)
            for y in range(max(0, int(hy - ln) - 1), min(h, int(hy) + 1)):
                dist = hy - y
                st = head if 0 <= dist < 1 else trail[min(n - 1, int(dist / ln * n))] if 1 <= dist < ln else None
                if st is not None and y < len(self.grid) and x < len(self.grid[y]):
                    grid[y][x] = (self.grid[y][x], st)
        for sx, sy, _, ln in self.stars:   # shooting comets: a heavy streak with a fading tail
            y, n = int(sy), max(2, int(ln))
            for k in range(n):
                x = int(sx) - k
                if 0 < x < w - 1 and 0 < y < h - 1:
                    ch = grid[y][x][0]
                    glyph = "━" if k < 3 else ("─" if k < n // 2 else ch if ch != " " else "·")
                    grid[y][x] = (glyph, look.star(k, n, x, w, self.drift))
        if w >= 4 and h >= 3:   # the frame round the screen, with its comet
            P = perimeter(w, h)
            lit = look.comet(P, self.lap * P)
            for i in range(P):
                y, x = cell_at(i, w, h)
                F = getattr(look, "chars", FRAME)   # the theme's box (frame_chars)
                ch = F["tl"] if (y, x) == (0, 0) else F["tr"] if (y, x) == (0, w - 1) else \
                    F["bl"] if (y, x) == (h - 1, 0) else F["br"] if (y, x) == (h - 1, w - 1) else \
                    F["h"] if y in (0, h - 1) else F["v"]
                st = look.frame(P, i)
                if i in lit:
                    st, heavy = lit[i]
                    ch = HEAVY.get(ch, ch) if heavy else ch
                grid[y][x] = (ch, st)
            if label and w > len(label) + 6:   # on the bottom edge, right-aligned
                x0 = w - len(label) - 4
                for k, ch in enumerate(f" {label} "):
                    grid[h - 1][x0 + k] = (ch, grid[h - 1][x0 + k][1])   # the frame's colour there, lit by the comet
        word = " ".join(SAVER_WORD)
        if h >= 5 and w > len(word) + 6:   # the wordmark, centred, on a clear band
            y, x0 = h // 2, (w - len(word)) // 2
            for x in range(x0 - 2, x0 + len(word) + 2):
                grid[y][x] = (" ", look.bg)
            for k, ch in enumerate(word):
                grid[y][x0 + k] = (ch, look.word(k, len(word)))
        out = []
        for row in grid:
            segs, run, run_style = [], [], None
            for ch, st in row:
                if st is not run_style and run:
                    segs.append(Segment("".join(run), run_style))
                    run = []
                run_style = st
                run.append(ch)
            if run:
                segs.append(Segment("".join(run), run_style))
            out.append(segs)
        return out


class RainView:
    """The screensaver as a renderable, sized to whatever it is given."""

    def __init__(self, rain: Rain, look: SaverLook, now: float, label: str = ""):
        self.rain, self.look, self.now, self.label = rain, look, now, label

    def __rich_console__(self, console, options):
        w = options.max_width
        h = options.height or console.height
        self.rain.step(w, h, self.now)
        for row in self.rain.lines(w, h, self.look, self.label):
            yield from row
            yield Segment.line()


# ---------- the clock ----------
LIVE_STATES = ("running", "active")
FINISH_OK, FINISH_BAD = ("done", "reported"), ("failed", "dead")


class Shared:
    """What every session on one screen has in common: the terminal's focus, the idle clock and the screensaver it
    starts, and the frame-time safety net (a frame draws them all)."""

    def __init__(self) -> None:
        self.focused = True
        self.samples: deque = deque()
        self.stage = 0                             # 0 normal, 1 frame rate halved, 2 motion reduced for the run
        self.last_median = 0.0
        self.note: tuple[str, float] | None = None
        self.saver: Rain | None = None
        self.saver_manual = False                  # Z started it: running work does not end it, a new wait does
        self.saver_waits: set = set()              # what was waiting on you when Z was pressed
        self.idle_since: float | None = None
        self.title = TitleName()                   # the title name's clock: one title bar, whichever session draws it
        self.about = None                          # the about screen (about.About) while it shows: A


def _shared(name: str) -> property:
    return property(lambda self: getattr(self.shared, name), lambda self, v: setattr(self.shared, name, v))


class Animator:
    """Animation state for one Dashboard. begin() starts a frame (what gets drawn registers itself in `drawn`);
    observe() runs on each data refresh and is the only place anything is learnt about the boxes."""

    focused, samples, stage, last_median, note = map(_shared, ("focused", "samples", "stage", "last_median", "note"))
    saver, saver_manual, saver_waits, idle_since = map(_shared, ("saver", "saver_manual", "saver_waits", "idle_since"))
    title, about = _shared("title"), _shared("about")

    def __init__(self, shared: "Shared | None" = None) -> None:
        self.shared = shared or Shared()           # its focus, idle clock, screensaver and safety net (Shared)
        self.now = 0.0
        self.drawn: set[str] = set()
        self.rates: dict[str, float] = {}          # box id -> output lines a second, at the last refresh
        self.busy_until: dict[str, float] = {}     # box id -> time it stops counting as producing output
        self._counts: dict[str, tuple[int, float]] = {}
        self.advanced: dict[str, float] = {}       # box id -> when its progress count last went up
        self._prog: dict[str, int] = {}
        self._states: dict[str, str] = {}
        self._ready = False
        self.celebrations: dict[str, tuple[float, bool]] = {}
        self.comets: dict[str, list[float]] = {}   # box id -> [position in cells, time]
        self.snoozed: dict[str, float] = {}        # box id -> when its mark started to fall asleep
        self.spin_style = SPINNER_STYLE_DEFAULT    # the "Spinner style" setting (the dashboard sets it)
        self.uncapped = False                      # "Resource limits: uncapped" (the dashboard sets it): no safety net
        self.turn = 0.0                            # a rotating gradient's turn (0..1 of a lap)
        self._turn_t: float | None = None

    def begin(self, now: float) -> None:
        self.now = now
        self.drawn = set()

    def rotate(self, ticking: bool) -> float:
        """Advance a rotating gradient to this frame (0..1 of a lap) while the animation tick already runs; it
        never keeps the tick alive itself, and holds where it is while there is no tick (nothing else moving,
        Motion reduced or off, unfocused with "Animate unfocused" off, paused)."""
        if not ticking:
            self._turn_t = None
            return self.turn
        if self._turn_t is not None:
            self.turn = (self.turn + max(0.0, min(0.25, self.now - self._turn_t)) / GRADIENT_LAP) % 1.0
        self._turn_t = self.now
        return self.turn

    # -- learnt at each data refresh --
    def observe(self, ns: dict, now: float, interval: float) -> bool:
        """Note output rates, progress, and finishes (for the sweep). True when anything is going on (the screensaver
        stays away): a live box other than an idle main session, new output or a finish."""
        busy = False
        for n in ns.values():
            count = n.base + len(n.lines)
            prev = self._counts.get(n.id)
            rate = 0.0
            if prev is not None and count > prev[0] and now > prev[1]:
                rate = (count - prev[0]) / max(0.5, now - prev[1])
            self._counts[n.id] = (count, now)
            self.rates[n.id] = rate
            if n.state in LIVE_STATES and (rate > 0 or n.age < interval + COMET_HOLD):
                self.busy_until[n.id] = now + interval + COMET_HOLD
            if n.prog and n.prog[1]:
                if n.prog[0] > self._prog.get(n.id, n.prog[0]):
                    self.advanced[n.id] = now
                self._prog[n.id] = n.prog[0]
            was, self._states[n.id] = self._states.get(n.id), n.state
            if n.state != "idle":
                self.snoozed.pop(n.id, None)       # awake: the next time it starts with its eyes open
            if self._ready and was is not None and was != n.state and n.kind in ("agent", "shell") \
                    and was not in FINISH_OK + FINISH_BAD:
                if n.state in FINISH_OK:
                    self.celebrations[n.id] = (now, True)
                    busy = True
                elif n.state == "failed" or (n.state == "dead" and n.kind == "shell"):
                    self.celebrations[n.id] = (now, False)
                    busy = True
            if n.live and (n.kind != "main" or n.state in ("active", "asking")):
                busy = True
            if rate > 0 and n.kind != "main":
                busy = True
        for k in [k for k in self._counts if k not in ns]:
            for d in (self._counts, self.rates, self.busy_until, self.advanced, self._prog, self._states, self.comets,
                      self.snoozed):
                d.pop(k, None)
        for k in [k for k, (t0, _) in self.celebrations.items() if now - t0 >= CELEBRATE_SECONDS]:
            del self.celebrations[k]
        self._ready = True
        return busy

    def producing(self, nid: str, state: str) -> bool:
        return state in LIVE_STATES and self.busy_until.get(nid, 0) > self.now

    def advancing(self, nid: str) -> bool:
        return 0 <= self.now - self.advanced.get(nid, -1e9) < SHIMMER_HOLD

    def celebration(self, nid: str) -> tuple[float, bool] | None:
        """(0..1 of the sweep's life, passed) while one runs on this box."""
        c = self.celebrations.get(nid)
        if c is None:
            return None
        t = (self.now - c[0]) / CELEBRATE_SECONDS
        return (t, c[1]) if 0 <= t < 1 else None

    # -- per frame --
    def spin(self, icons: str) -> str:
        """The spinner's frame now, in the Spinner style setting (spin_style) as this icon set draws it."""
        frames, rate = spinner_frames(icons, self.spin_style)
        return frames[int(self.now * rate) % len(frames)]

    def snooze(self, nid: str, icons: str) -> str:
        """An inactive box's mark now: its set's faces from the first (droopy, in emoji) to snoozing, then round again."""
        frames = SNOOZES.get(icons, SNOOZES["emoji"])
        k = int((self.now - self.snoozed.setdefault(nid, self.now)) / SNOOZE_STEP)
        return frames[k % len(frames)]

    def snooze_due(self) -> float:
        """Seconds to the next snooze frame (a box's own clock: the soonest)."""
        return max(0.05, min((SNOOZE_STEP - (self.now - t) % SNOOZE_STEP for t in self.snoozed.values()), default=SNOOZE_STEP))

    def comet_speed(self, nid: str, P: int) -> float:
        """Border cells per second for a border of P cells: one lap in the slow lap's seconds for a trickle of
        output, faster with more (log scale) down to the fast lap, so a big box laps as often as a small one. The
        laps are `self.comet_laps` (the "Comet speed" setting's pair; default COMET_LAP_SLOW, COMET_LAP_FAST)."""
        rate = self.rates.get(nid, 0.0)
        slow, fast = getattr(self, "comet_laps", (COMET_LAP_SLOW, COMET_LAP_FAST))
        lap = max(fast, slow / (1 + 0.5 * math.log2(1 + rate)))
        return max(1, P) / lap

    def comet_head(self, nid: str, P: int = 96, rate_of: str | None = None) -> float:
        """The comet's position (border cells from the top-left corner) on a border of P cells. It integrates, so
        a speed change never makes it jump. `nid` keys its place (a box, or "@window"); `rate_of` names the box
        whose output speeds it up (default: nid itself)."""
        speed = self.comet_speed(rate_of or nid, P)
        st = self.comets.get(nid)
        if st is None:   # each box's comet starts at its own place on the border
            st = self.comets[nid] = [float(sum(map(ord, nid)) * 7 % 97), self.now]
        dt = max(0.0, min(0.25, self.now - st[1]))
        st[0] += speed * dt
        st[1] = self.now
        return st[0]

    def fps(self, setting: int, saver: bool = False) -> float:
        f = float(setting if setting in FPS_CHOICES else FPS_DEFAULT)
        if self.uncapped:   # the setting's rate, the screensaver too
            return f
        if saver:
            f = min(f, SAVER_FPS)
        return f / 2 if self.stage >= 1 else f

    def record(self, dur: float, now: float) -> str | None:
        """One animation frame took `dur` seconds. Over FRAME_BUDGET (median of BUDGET_WINDOW seconds of frames):
        "halve" the frame rate the first time, "reduce" motion the second. Never with Resource limits: uncapped."""
        if self.uncapped:
            self.samples.clear()
            return None
        self.samples.append((now, dur))
        while self.samples and now - self.samples[0][0] > BUDGET_WINDOW:
            self.samples.popleft()
        if self.stage >= 2 or len(self.samples) < 5 or now - self.samples[0][0] < BUDGET_WINDOW * 0.9:
            return None
        med = self.last_median = statistics.median(d for _, d in self.samples)
        if med <= FRAME_BUDGET:
            return None
        self.samples.clear()
        self.stage += 1
        return "halve" if self.stage == 1 else "reduce"

    def note_text(self, now: float) -> str | None:
        return self.note[0] if self.note and now < self.note[1] else None
