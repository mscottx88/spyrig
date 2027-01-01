"""What the app promises to show, judged on the finished screen: each effect the help describes (the headings of the skill's
"Motion and delight" and every row of the settings' Motion section) x a theme x how the windows stand. An effect must be seen
(a color far enough from what was there, not merely another one), be whole (every cell it is said to cover, whoever draws
that cell), touch nothing else, and leave the screen as it was when it is over.

A promise with no check here is itself a failure (unclaimed). The comet's check is capabilities.run_comet.

Run alone: python3 visuals.py [part of a case's name] prints the failures."""
import re, sys, time, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (str(HERE.parent), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
import capabilities as cap
import explorer
import test_motion as tm
from capabilities import SEEN, SIZES, crash, grid_cells
from explorer import DOC
from render_check import d
from spyrig import motion as mfx

SKILL = HERE.parents[1] / "skills/dashboard/SKILL.md"
SOLID = ("mono", "terminal")                                  # (the terminal's own colors: no shades, no fades)
STANDS = ("as opened", "docked left", "docked right", "maximized", "docked in", "tiled")
LINES = set("─│┌┐└┘├┤┬┴┼╭╮╰╯═║╔╗╚╝╠╣╦╩╬━┃┏┓┗┛┣┫┳┻╋╌╎╍╏")
BREATH = 15                                                    # (of a whole title's ground, and moving: seen sooner than a letter)
READABLE, NON_TEXT = 4.5, 3.0                                  # WCAG 1.4.3 and 1.4.11
OFF = ("anim_spinner", "anim_snooze", "anim_comet", "anim_celebrate", "anim_shimmer", "anim_pulse", "anim_title")


class Bad(Exception):
    """A promise broken on the screen."""


class Screen:
    """The busy fixture standing as asked, everything that moves off but the settings named `on`."""

    def __init__(self, theme, sub="box", how="as opened", size=SIZES[0], on=(), **settings):
        busy = lambda icons: tm.busy_dash(icons, comet_on="focus", theme=theme, truecolor=theme not in SOLID)
        with unittest.mock.patch.object(explorer, "dash_in", busy):
            self.play, self.why = cap.stand(sub, how, size)
        if self.play is None:
            return
        self.play.checking = False
        self.theme, self.dash, self.an = theme, self.play.dash, self.play.dash.animator()
        self.dash._flash = None
        ns, th = self.dash._ns, d.THEMES[theme]           # (the question's lines in this theme's colors, as a refresh has them)
        q, _ = self.dash.question_lines([{"header": "Ship", "question": "Ship it now? " + "and more words " * 12,
                                          "options": [{"label": "yes", "description": "go"}, {"label": "no"}]}])
        ns["main"].lines[:] = [ns["main"].lines[0], *q]
        self.dash._wait_seen = {k: self.play.now - 60 for k in self.dash.wait_keys()}      # (long since steady)
        for k in OFF:
            setattr(self.dash.a, k, k in on)
        for k, v in {"gradient": "off", **settings}.items():
            setattr(self.dash.a, k, v)

    def cells(self, after=0.0):
        """The screen `after` seconds from now, as [(character, style)] rows."""
        self.play.now += after
        self.play.frame()
        return grid_cells(self.play.lines)

    def rects(self):
        """The boxes seen whole, {id: its rect on the screen}: none behind a window in front."""
        dash, desk, top, out = self.dash, self.play.desk, self.dash._ws[0], {}
        meets = lambda a, b: a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]
        for p, r in dash._rects.items():
            w = desk.win_of(DOC if p in dash.doc_panes() else dash.proc_of(p) or p)
            if w in desk.view and not any(meets(v.rect, r) and (v.max or not (v.dock or v.flows))
                                          for v in desk.view[desk.view.index(w) + 1:]):
                over = [v.rect for v in desk.view[desk.view.index(w) + 1:]]
                if not any(a < r[0] + r[2] - 1 and r[0] < a + c - 1 and b < r[1] + r[3] - 1 and r[1] < b + e - 1 for a, b, c, e in over):
                    out[p] = (r[0], r[1] + top, r[2], r[3])
        return out

    def ground(self):
        return d.THEMES[self.theme]["bg"]

    def highlighted(self, st):
        return st is not None and (st.reverse or st.bgcolor is not None and st.bgcolor.name not in ("default", self.ground()))

    def seen(self, was, got):
        """Whether a cell looks different at a glance."""
        if was[0] != got[0]:
            return True
        if self.theme in SOLID:
            return looks(was[1]) != looks(got[1])
        return any(p != q and (p is None or q is None or mfx.delta_e(p, q) >= SEEN) for p, q in zip(colors(was[1], self.theme), colors(got[1], self.theme)))


def looks(st):
    return st and (st.color and st.color.name, st.bgcolor and st.bgcolor.name, st.bold, st.dim, st.underline, st.reverse, st.blink)


def colors(st, theme):
    """(letter, ground) as shown: reverse video swapped, the theme's own where the style has none."""
    th = d.THEMES[theme]
    rgb = lambda c, other: tuple(c.get_truecolor()) if c is not None and not c.is_default else mfx.rgb(other, "color")
    a, b = rgb(st.color if st else None, th["fg"]), rgb(st.bgcolor if st else None, th["bg"])
    return (b, a) if st is not None and st.reverse else (a, b)


def ring(r):
    """The cells of a border, clockwise from its top-left corner."""
    x, y, w, h = r
    return [(x + dx, y + dy) for dy, dx in (mfx.cell_at(i, w, h) for i in range(mfx.perimeter(w, h)))]


def near_joints(cells, r):
    """The cells of a border within three of a corner or a junction, where the lines' colors run into each other."""
    line = ring(r)
    at = [i for i, (x, y) in enumerate(line) if cells[y][x][0] in LINES - set("─│═║━┃") or cells[y][x][0] == "+"]
    return {line[(i + k) % len(line)] for i in at for k in range(-3, 4)}


def around(cells, r, by=3):
    """A border and the lines that run into it, for `by` cells."""
    out = set(ring(r))
    for _ in range(by):
        out |= {(x + a, y + b) for x, y in out for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))
                if 0 <= y + b < len(cells) and 0 <= x + a < len(cells[0]) and cells[y + b][x + a][0] in LINES | set("-|+=#")}
    return out


def changed(a, b):
    """The cells that differ, the status line's readings of this machine apart."""
    return {(x, y) for y, (p, q) in enumerate(zip(a[:-1], b[:-1])) for x, (m, n) in enumerate(zip(p, q)) if m[0] != n[0] or looks(m[1]) != looks(n[1])}


def some(cells, at):
    return [(x, y, at[y][x][0]) for x, y in sorted(cells, key=lambda c: (c[1], c[0]))[:6]]


def need(ok, why):
    if not ok:
        raise Bad(why)


# ---------- the checks: each raises Bad, or returns why it does not apply ----------
def sweep(s, ok):
    """Round the whole border of each box, in the theme's green or its red, then gone without a trace."""
    base, boxes = s.cells(), s.rects()
    s.dash.a.anim_celebrate, done = True, 0
    th = d.THEMES[s.theme]
    pal = mfx.palette(s.theme, th)
    for p, r in boxes.items():
        n = s.dash._ns.get(p.split("/")[-1])
        if n is None or p.startswith("proc:"):
            continue
        done += 1
        s.an.celebrations = {n.id: (s.play.now - 0.72 * mfx.CELEBRATE_SECONDS, ok)}
        got = s.cells()
        gone = [(x, y) for x, y in changed(base, got) if base[y][x][0] != got[y][x][0] and base[y][x][0] not in LINES | set("-|+=#")]
        need(not gone, f"the finish sweep passes over text and leaves it there: {p}, {some(gone, base)}")
        dark, mixed = [], near_joints(base, r)
        for x, y in ring(r):
            ch, st = got[y][x]
            if ch.isspace() or (x, y) in mixed or s.highlighted(base[y][x][1]):
                continue
            if s.theme in SOLID:
                want = s.dash.solid_sweep(ok)
                hue = lambda z: z.color.name if z.color is not None and not z.color.is_default else None
                hit = hue(st) == hue(want) and all(getattr(st, a) or not getattr(want, a) for a in ("bold", "italic"))
            else:
                hit = mfx.delta_e(colors(st, s.theme)[0], pal.ok if ok else pal.bad) < SEEN
            if not hit:
                dark.append((x, y))
        need(not dark, f"the finish sweep goes round the whole border: {p} {r}, not {len(dark)} cells: {some(dark, got)}")
        out = changed(base, got) - around(base, r)
        need(not out, f"the finish sweep touches its border only: {p}, also {some(out, got)}")
        s.an.celebrations = {n.id: (s.play.now - 1.01 * mfx.CELEBRATE_SECONDS, ok)}
        out = changed(base, s.cells())
        need(not out, f"the finish sweep leaves nothing behind: {p}, {some(out, base)}")
    return None if done else "no box on the screen"


def marks(kind, states, step, frames):
    """Every box in one of `states` turns its mark, and nothing but marks moves."""
    def check(s):
        shots = [s.cells(step) for _ in range(frames)]
        moved = set().union(*(changed(shots[0], z) for z in shots[1:]))
        n_, lost = 0, []
        for p, (x, y, w, h) in s.rects().items():
            n = s.dash._ns.get(p.split("/")[-1])
            if n is None or n.state not in states or p.startswith("proc:") or h < 2:
                continue
            n_ += 1
            if not any(x <= a < x + w and y <= b < y + h for a, b in moved):
                lost.append(p)
        need(not lost, f"{kind}: each such box's mark moves, not {lost}")
        text = {(a, b) for a, b in moved if any(z[b][a][0].isalnum() and ord(z[b][a][0]) < 128 for z in shots)}
        need(not text, f"{kind}: only marks move, also {some(text, shots[0])}")
        return None if n_ else "no such box on the screen"
    return check


def snooze(s):
    """An inactive box's mark goes through its faces."""
    s.dash._ns["b3"].state = "idle"
    s.dash._ns["b3"].age = 300
    return marks("snooze", ("idle",), 1.5, 4)(s)


def shimmer(s):
    """The light crosses every filled cell of an advancing bar, and touches nothing but bars."""
    s.dash.a.anim_shimmer = False
    base = s.cells()
    s.dash.a.anim_shimmer = True
    s.an.advanced = {"b2": s.play.now}
    lit, all_ = set(), set()
    for _ in range(24):
        got = s.cells(mfx.SHIMMER_PERIOD / 24)
        s.an.advanced = {"b2": s.play.now}
        diff = {c for c in changed(base, got) if base[c[1]][c[0]][0] == got[c[1]][c[0]][0]}
        all_ |= changed(base, got)
        lit |= {(x, y) for x, y in diff if s.seen(base[y][x], got[y][x])}
    if "b2" not in {p.split("/")[-1] for p in s.rects()}:
        return "its bar is not on the screen"
    if not all_:
        return "no bar on the screen" if not any("45%" in "".join(c for c, _ in row) for row in base) else need(False, "shimmer: a light crosses an advancing bar: nothing changes")
    other = {c for c in all_ if base[c[1]][c[0]][0] not in "▓█▒#="}
    need(not other, f"shimmer: only the bar lights, also {some(other, base)}")
    dark = all_ - lit
    need(not dark, f"shimmer: the light is seen on each filled cell, not {some(dark, base)}")


def pulse(s):
    """A wait breathes: seen between its low and its high, its text readable all along, then steady and still marked."""
    now = s.play.now
    s.dash._wait_seen = {k: now for k in s.dash.wait_keys()}
    shots = [s.cells(0.25) for _ in range(16)]
    moved = set().union(*(changed(shots[0], z) for z in shots[1:]))
    if s.theme in SOLID:                                     # (it blinks there: reverse video and back)
        need(moved, "pulse: without truecolor a wait blinks")
    else:
        need(moved, "pulse: a wait breathes: nothing changes")
        need(any(mfx.delta_e(*(colors(z[y][x][1], s.theme)[1] for z in (a, b))) >= BREATH for x, y in moved for a, b in zip(shots, shots[4:])), "pulse: its breath is seen")
        for z in shots:
            for x, y in moved:
                if z[y][x][0].isalnum():
                    c = mfx.contrast(*colors(z[y][x][1], s.theme))
                    need(c >= NON_TEXT, f"pulse: a wait's text stays readable: {c:.1f} at {(x, y, z[y][x][0])}")
    a = s.cells(4)
    need(any(s.highlighted(a[y][x][1]) for x, y in moved), "pulse: after 5 s it holds a steady highlight")
    need(not changed(a, s.cells(1)), "pulse: after 5 s it is still")


def gradient(s):
    """Every line shades and stays readable, on the same characters; solid without truecolor."""
    base = s.cells()
    s.dash.a.gradient = "static"
    got = s.cells()
    moved = changed(base, got)
    if s.theme in SOLID:
        return need(not moved, f"gradient: solid without truecolor: {some(moved, got)}")
    need(not [c for c in moved if base[c[1]][c[0]][0] != got[c[1]][c[0]][0]], "gradient: the same characters")
    dull = [(x, y) for y, row in enumerate(got) for x, (ch, st) in enumerate(row) if ch in LINES and not s.highlighted(st)
            and (x, y) in moved and mfx.contrast(*colors(st, s.theme)) < NON_TEXT - .05]
    need(not dull, f"gradient: every cell keeps 3:1: {some(dull, got)}")
    for p, r in s.rects().items():
        cells = [c for c in ring(r) if got[c[1]][c[0]][0] in LINES and not s.highlighted(got[c[1]][c[0]][1])]
        if len(cells) > 30:
            shades = {looks(got[y][x][1])[0] for x, y in cells}
            need(len(shades) > 3, f"gradient: every border shades: {p} has {len(shades)} colors")
    s.dash.a.gradient = "rotating"
    s.dash.a.anim_comet = False
    s.dash.a.anim_spinner = True                             # (something else moves: it turns with that)
    a = s.cells(.1)
    for _ in range(20):
        b = s.cells(.2)
    turned = [c for c in changed(a, b) if a[c[1]][c[0]][0] in LINES]
    need(len(turned) > 30, f"gradient: rotating turns: {len(turned)} cells changed in 4 s")


def focus_mark(s):
    """The window with the keys is told from the others: its whole border and name in the focus look, no other's."""
    me, base, boxes = s.play.keys_on(), s.cells(), s.rects()
    if me not in boxes or len(boxes) < 2:
        return "nothing to tell it from"
    named = {p: any(base[r[1]][x][1] is not None and base[r[1]][x][1].reverse for x in range(r[0] + 1, r[0] + r[2] - 1)) for p, r in boxes.items()}
    waits = {p for p in boxes if s.highlighted(base[boxes[p][1]][boxes[p][0] + 3][1]) and p.split("/")[-1] in {k for k, n in s.dash._ns.items() if n.state in ("asking", "waiting")}}
    line = lambda r: [(x, y) for x, y in ring(r) if base[y][x][0] in (LINES | set("-|=#") if s.theme == "mono" else LINES) and (x, y) not in near_joints(base, r)]
    # (an alarm's border has the title's color in some themes: its mark and its state tell it; the selected box of the
    # session's window stays marked by its reversed name)
    waits |= {p for p in boxes if (n := s.dash._ns.get(p.split("/")[-1])) is not None and n.state in ("failed", "dead", "asking")}
    waits.add(s.dash.sel)
    mine = {}
    for x, y in line(boxes[me]):
        mine.setdefault(looks(base[y][x][1])[:1] + looks(base[y][x][1])[2:3], []).append((x, y))
    need(len(mine) == 1, "focus mark: one look round the whole border: " + str({k: (len(v), some(v, base)[:3]) for k, v in mine.items()}))
    look = next(iter(mine))
    own = set(ring(boxes[me])).union(*(ring(boxes[p]) for p in waits & set(boxes)))    # (a line two share is the marked one's)
    for p, r in boxes.items():
        if p != me:
            rest = [(x, y) for x, y in line(r) if (x, y) not in own]
            same = [c for c in rest if looks(base[c[1]][c[0]][1])[:1] + looks(base[c[1]][c[0]][1])[2:3] == look]
            need(not rest or len(same) < len(rest) / 2 or p in waits or named[me] and (not named[p] or p in me or me in p), f"focus mark: {me} has the keys, and {p}'s border looks the same")


def message(style):
    def check(s):
        s.dash.a.messages = style
        base = s.cells()
        s.dash.flash("copied: a message")
        said, worst = 0, 99
        for i in range(12):
            got = s.cells(.1)
            for y, row in enumerate(got):
                t = "".join(ch for ch, _ in row)
                k = t.find("copied: a message")
                if k >= 0:
                    said += 1
                    if i < 6 and s.theme not in SOLID:
                        worst = min(worst, *(mfx.contrast(*colors(st, s.theme)) for ch, st in row[k:k + 17] if ch.isalnum()))
        need(said, f"messages: {style}: what a key did is on the screen")
        need(worst >= READABLE, f"messages: {style}: readable while it is said: {worst:.1f}:1")
        out = changed(base, s.cells(6))
        need(not out, f"messages: {style}: gone without a trace: {some(out, base)}")
    return check


def title_name(s):
    """The name comes on the title bar's line, readable, never over text, and goes without a trace."""
    s.dash.a.anim_title = False
    base = s.cells()
    s.dash.a.anim_title, s.dash.a.title_every = True, "often"
    shown, best = 0, {}
    for _ in range(140):
        got = s.cells(.25)
        s.dash.a.anim_title = False                          # (the same moment without it: the clocks go on)
        base = s.cells()
        s.dash.a.anim_title = True
        for x, y in changed(base, got):
            need(y == 0 and base[y][x][0] in LINES | set("-"), f"title name: on the title bar's line only: {(x, y, base[y][x][0])}")
            if got[y][x][0].isalpha() and s.theme not in SOLID:      # (it fades in and out: at its brightest)
                best[x] = max(best.get(x, 0), mfx.contrast(*colors(got[y][x][1], s.theme)))
        shown += "spyrig" in "".join(ch for ch, _ in got[0])[12:].lower()
    s.dash.a.anim_title = False
    need(all(c >= NON_TEXT for c in best.values()), f"title name: readable: {best}")
    need(not changed(base, s.cells()), "title name: gone without a trace")
    return None if shown or s.play.W < 100 else need(False, "title name: the name shows")


def whole_screen(open_, name):
    def check(s):
        base = s.cells()
        s.dash.key(open_)
        prev, moved = None, 0
        for _ in range(14):
            got = s.cells(.7)
            need(len(got) == s.play.H and all(len(r) == s.play.W for r in got), f"{name}: fills the screen exactly")
            moved += prev is not None and bool(changed(prev, got))
            prev = got
            if s.theme not in SOLID:
                faint = [(x, y) for y, r in enumerate(got) for x, (ch, st) in enumerate(r) if y in (0, s.play.H - 1) and ch in LINES
                         and mfx.contrast(*colors(st, s.theme)) < NON_TEXT - .05]
                need(not faint, f"{name}: its frame is seen: {some(faint, got)}")
        need(moved >= 10, f"{name}: it moves")
        s.dash.key(" ")
        out = changed(base, s.cells(-14 * .7))
        need(not out, f"{name}: a key brings the same screen back: {some(out, base)}")
    return check


def readable(s):
    """No text on the screen is lost in its ground (what is dimmed on purpose keeps 3:1)."""
    if s.theme in SOLID:
        return "the terminal's own colors"
    bad = {}
    for y, row in enumerate(s.cells()):
        for x, (ch, st) in enumerate(row):
            if ch.isalnum() and (c := mfx.contrast(*colors(st, s.theme))) < NON_TEXT - .05:
                bad.setdefault((colors(st, s.theme), round(c, 1)), []).append((x, y, ch))
    need(not bad, "readable: text keeps 3:1: " + "; ".join(f"{c}:1 {k} {''.join(z[2] for z in v)[:20]!r} at {v[0][:2]}" for (k, c), v in list(bad.items())[:3]))


def gauges(s):
    """A gauge's filled cells are told from its empty ones and from the ground."""
    n = 0
    for y, row in enumerate(s.cells()):
        for x in range(1, len(row)):
            (a, sa), (b, sb) = row[x - 1], row[x]
            if a in "▓█" and b in "░" and s.theme not in SOLID:
                n += 1
                need(mfx.contrast(*colors(sa, s.theme)) >= NON_TEXT - .05, f"gauges: the filled part is seen: {(x, y)}")
    return None if n else "no gauge on the screen"


THEMES = tuple(d.THEMES)
FEW = (("box", "as opened"), ("box", "docked left"), ("process", "as opened"), ("help", "docked in"))
MANY = tuple((sub, how) for sub in ("box", "tree", "help", "pulled-out box") for how in STANDS)
DIALOGS = tuple((n, "as opened") for n in cap.DIALOGS)
# name: (what the help or settings call it, how the windows stand, its settings on, the check)
CHECKS = {
    "comet": (("Comet trace", "comet", "comet_speed"), (), (), None),                       # capabilities.run_comet
    "sweep passed": (("Celebrations", "anim_celebrate"), MANY, (), lambda s: sweep(s, True)),
    "sweep failed": (("Celebrations",), FEW, (), lambda s: sweep(s, False)),
    "spinners": (("Spinners", "anim_spinner", "spinner_style"), MANY, ("anim_spinner",), marks("spinners", mfx.LIVE_STATES, .13, 8)),
    "snooze": (("Snooze", "anim_snooze"), FEW, ("anim_snooze",), snooze),
    "shimmer": (("Shimmer", "anim_shimmer"), MANY, ("anim_shimmer",), shimmer),
    "pulse": (("Pulse", "anim_pulse"), FEW, ("anim_pulse",), pulse),
    "gradient": (("Gradient borders", "gradient"), MANY, (), gradient),
    "focus mark": ((), MANY + DIALOGS, (), focus_mark),
    **{f"message {k}": (("Messages", "messages") if k == "rise" else (), FEW[:2] + FEW[3:], (), message(k)) for k in mfx.MESSAGES},
    "title name": (("Title name", "title"), FEW[:1], (), title_name),
    "screensaver": (("Screensaver", "screensaver"), FEW[:1], (), whole_screen("Z", "screensaver")),
    "about": (("About screen",), FEW[:1], (), whole_screen("A", "about")),
    "readable": ((), FEW + DIALOGS, (), readable),
    "gauges": (("Gradients",), FEW, (), gauges),
}
# settings of the Motion section that are no effect of their own, and what proves them
ELSEWHERE = {"motion": "test_motion", "anim_unfocused": "test_motion", "fps": "test_motion",
             "Recording": "test_record", "Playing a recording": "test_play", "Motion off or reduced costs nothing": "test_motion",
             "A separate animation tick": "test_motion", "Data keeps its own cadence": "test_motion", "Frame budget": "test_motion",
             "Resource limits": "test_motion", "Focus": "test_motion", "Partial updates": "test_motion"}


def promises() -> list:
    """Every effect the help names: the headings of "Motion and delight" and the Motion section's settings."""
    text = SKILL.read_text(encoding="utf-8")
    part = text[text.index("### Motion and delight"):]
    part = part[:next((m.start() for m in re.finditer(r"^#{2,3} ", part, re.M) if m.start()), len(part))]
    heads = re.findall(r"^(?:- )?\*\*([^*]+?)\*\*", part, re.M)
    return [*heads, *dict(d.SETTING_SECTIONS)["Motion"]]


def unclaimed() -> list:
    known = {n for names, *_ in CHECKS.values() for n in names} | set(ELSEWHERE)
    return [p for p in promises() if p not in known]


def cases():
    out = []
    for name, (_n, stands, _on, check) in CHECKS.items():
        if check is None:
            continue
        for theme in THEMES:
            full = theme in ("phosphor", "terminal", "mono")
            out += [(name, theme, sub, how, SIZES[0]) for sub, how in (stands if full or name == "readable" else stands[:4])]
        out += [(name, "phosphor", sub, how, SIZES[1]) for sub, how in stands]
    return out


def run(case):
    name, theme, sub, how, size = case
    _names, _stands, on, check = CHECKS[name]
    s = None
    try:
        s = Screen(theme, sub, how, size, on)
        if s.play is None:
            return case, "skip", s.why
        why = check(s)
        return (case, "skip", why) if why else (case, "pass", "")
    except Bad as b:
        return case, "fail", str(b)
    except Exception as e:
        return case, "fail", crash(e)
    finally:
        if s is not None and s.play is not None:
            s.play.end()


def run_all(todo, jobs=None):
    import os
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(jobs or max(1, (os.cpu_count() or 2) * 3 // 4)) as pool:
        return list(pool.map(run, todo, chunksize=4))


def main(argv):
    import os
    t = time.time()
    got = run_all([c for c in cases() if all(p in cap.name(c) for p in argv)])
    n = {r: sum(g[1] == r for g in got) for r in ("pass", "fail", "skip")}
    print(f"{len(got)} cases in {time.time() - t:.0f} s: {n['pass']} pass, {n['fail']} fail, {n['skip']} do not apply; unclaimed: {unclaimed()}")
    print({k: (sum(g[1] == 'pass' for g in got if g[0][0] == k), sum(g[1] == 'fail' for g in got if g[0][0] == k)) for k in CHECKS})
    broken = {}
    for case, verdict, why in got:
        if verdict == "fail":
            broken.setdefault(":".join(why.split(":")[:2])[:90], []).append((case, why))
    for rule, fails in sorted(broken.items(), key=lambda kv: -len(kv[1])):
        print(f"\n## {rule}  ({len(fails)})")
        for case, why in fails[:int(os.environ.get("SHOW", 4))]:
            print(f"  {cap.name(case)}\n      {why[:330]}")


if __name__ == "__main__":
    main(sys.argv[1:])
