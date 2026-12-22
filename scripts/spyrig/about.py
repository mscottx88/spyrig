"""The about screen (A, Help > About spyrig): a boot log types itself out with the run's figures, then the big spyrig
logo takes the screen, settling out of scrambled glyphs, with the version, license, repo and figures under it; while it
shows, a light crosses the logo now and then and a comet laps the frame. Drawn from what the dashboard gives it, never
from a file (the dashboard's dash_motion.py gathers the figures)."""
from __future__ import annotations

import math
from rich.segment import Segment
from rich.style import Style
from spyrig.motion import (HEAVY, SAVER_LAP, SAVER_WORD, TITLE_SCRAMBLE, WHITE, Palette, SaverLook, _style, at,
                           cell_at, hexs, mix, perimeter)


ABOUT_LOGO = {   # 6 rows; "█" is drawn as "#" with the ascii icon set
    "s": (" ██████", "██     ", " █████ ", "     ██", "     ██", "██████ "),
    "p": ("██████ ", "██   ██", "██████ ", "██     ", "██     ", "██     "),
    "y": ("██   ██", "██   ██", " ██ ██ ", "  ███  ", "  ███  ", "  ███  "),
    "r": ("██████ ", "██   ██", "██████ ", "██  ██ ", "██   ██", "██   ██"),
    "i": ("██████", "  ██  ", "  ██  ", "  ██  ", "  ██  ", "██████"),
    "g": (" ██████", "██     ", "██  ███", "██   ██", "██   ██", " ██████"),
}
ABOUT_CPS = 90.0          # characters a second the boot log types
ABOUT_STEP = 0.35         # every stepped change (a status flip, a spinner, a glyph, the light): under 3 a second
ABOUT_WAKE = 2            # steps the "waking the logo" spinner turns before the logo
ABOUT_ASSEMBLE = 3        # steps the logo takes to settle, column by column, out of scrambled glyphs
ABOUT_SWEEP = 4.0         # seconds from one light across the logo to the next
ABOUT_BAND = 6            # the light's width in columns; it moves its own width a step, so a cell lights once a pass
ABOUT_MIN = (60, 20)      # the smallest screen that shows the big logo


def about_logo(word: str = "spyrig", ascii_only: bool = False) -> list[str]:
    rows = ["  ".join(ABOUT_LOGO[c][r] for c in word) for r in range(6)]
    return [r.replace("█", "#") for r in rows] if ascii_only else rows


class AboutLook(SaverLook):
    """The about screen's styles: the screensaver's frame and comet, the logo in the wordmark's gradient (truecolor)
    or the title color, the light a step toward white and bold (without truecolor: bold on a plain logo)."""

    def __init__(self, pal: "Palette | None", th: dict):
        super().__init__(pal, th)
        bg = self.bg.bgcolor if self.rich else None
        on = (lambda st: st + Style(bgcolor=bg)) if bg is not None else (lambda st: st)
        self.text = on(Style.parse(th["fg"]) if th.get("fg") not in (None, "", "default") else Style())
        self.dim = on(Style.parse(th["dim"]) if th["dim"] != "default" else Style(dim=True))
        self.ok = on(Style.parse(th["done"]) + Style(bold=True))
        self.head = on(Style.parse(th["title"]) + Style(bold=True))
        self._logo: dict = {}

    def logo(self, x: int, w: int, lit: bool) -> Style:
        key = (x, w, lit)
        if key not in self._logo:
            if self.rich:
                c = at(self.pal.wordmark, (x + 0.5) / max(1, w))
                c = mix(c, WHITE, 0.55) if lit else c
                self._logo[key] = _style(hexs(c), hexs(self.pal.bg), bold=lit)
            else:
                self._logo[key] = self.head if lit else self.head + Style(bold=False)
        return self._logo[key]


class About:
    """The about screen's clock: opened at `start`. lines() draws it from what it is given (the boot log, the info
    lines, the time): no file, no data. Two acts: the boot log typing itself out, then the big logo alone, settling out
    of scrambled glyphs, with the info under it; while it shows, a light crosses the logo now and then and a comet laps
    the frame. Not animated (Motion reduced or off): the second act, settled and still."""

    def __init__(self, start: float):
        self.start = start

    def _boot(self, boot: list[str]) -> tuple[list[tuple[float, float]], float]:
        """Each boot line's (typing starts, typing ends) from the start, and when the second act begins."""
        t, out = 0.0, []
        for line in boot:
            out.append((t, t + len(line) / ABOUT_CPS))
            t = out[-1][1]
        return out, t + ABOUT_STEP * (ABOUT_WAKE + 1)

    def lines(self, w: int, h: int, look: AboutLook, boot: list[str], info: list[str], now: float,
              animate: bool = True, ascii_only: bool = False) -> list[list[Segment]]:
        grid = [[(" ", look.bg) for _ in range(w)] for _ in range(h)]

        room = max(1, w - 6)   # the text a line may take inside the frame, a cell clear each side

        def fit(text: str, n: int = room) -> str:
            return text if len(text) <= n else text[:max(0, n - 1)] + ("." if ascii_only else "…")

        def put(y: int, x: int, text: str, st) -> None:
            if 0 < y < h - 1:
                for k, ch in enumerate(text):
                    if 1 < x + k < w - 2:
                        grid[y][x + k] = (ch, st)

        t = max(0.0, now - self.start) if animate else math.inf
        spans, act2 = self._boot(boot)
        if t < act2:   # act one: the boot log
            for i, ((a, b), line) in enumerate(zip(spans, boot)):
                if t < a:
                    break
                shown = line[:int((t - a) * ABOUT_CPS)] if t < b else line
                done = t >= b + ABOUT_STEP
                put(2 + i, 3, "[ ok ]" if done else "[ .. ]", look.ok if done else look.dim)
                put(2 + i, 10, fit(line, room - 7)[:len(shown)], look.text)
            end = spans[-1][1] if spans else 0.0
            if t >= end:   # the last line: a spinner turning a step at a time (ASCII: every font)
                turn = "|/-\\"[int((t - end) / ABOUT_STEP) % 4]
                put(2 + len(boot), 3, f"[ {turn}{turn} ]", look.head)
                put(2 + len(boot), 10, fit("waking the logo", room - 7), look.head)
        else:          # act two: the big logo, then the info
            t2 = t - act2
            steps = int(t2 / ABOUT_STEP + 1e-6) if animate else 10 ** 6
            rows = about_logo(ascii_only=ascii_only)
            lw = len(rows[0])
            big = w >= ABOUT_MIN[0] and h >= ABOUT_MIN[1]
            block = (len(rows) + 2 if big else 2) + len(info)
            y0 = max(2, (h - block) // 2)
            if big:
                x0 = (w - lw) // 2
                settled = lw * min(1.0, steps / ABOUT_ASSEMBLE)   # columns settled so far
                sweep = (t2 - ABOUT_STEP * ABOUT_ASSEMBLE) % ABOUT_SWEEP if animate else -1.0
                band = int(sweep / ABOUT_STEP) * ABOUT_BAND if sweep >= 0 else -10 ** 6   # the light's left column
                for r, row in enumerate(rows):
                    for c, ch in enumerate(row):
                        if ch == " ":
                            continue
                        if c >= settled:   # not settled yet: a glyph that changes each step
                            put(y0 + r, x0 + c, TITLE_SCRAMBLE[(c * 7 + r * 3 + steps * 5) % len(TITLE_SCRAMBLE)],
                                look.dim)
                            continue
                        lit = band <= c < band + ABOUT_BAND
                        glyph = ("%" if ascii_only else "▓") if lit else ch
                        put(y0 + r, x0 + c, glyph, look.logo(c, lw, lit))
                y = y0 + len(rows) + 2
            else:
                word = " ".join(SAVER_WORD.upper())
                put(y0, (w - len(word)) // 2, word, look.head)
                y = y0 + 2
            since = max(0.0, (t2 - ABOUT_STEP * ABOUT_ASSEMBLE)) if animate else math.inf
            typed = int(min(since, 60.0) * ABOUT_CPS * 2)   # the info types in, all lines together, twice as fast
            for i, line in enumerate(fit(x) for x in info):
                put(y + i, max(3, (w - len(line)) // 2), line[:typed], look.text if i < 3 else look.dim)
        if w >= 4 and h >= 3:   # the frame round the screen, with its comet (still: none)
            P = perimeter(w, h)
            lit = look.comet(P, (t / SAVER_LAP % 1.0) * P) if animate else {}
            F = look.chars
            for i in range(P):
                y, x = cell_at(i, w, h)
                ch = F["tl"] if (y, x) == (0, 0) else F["tr"] if (y, x) == (0, w - 1) else \
                    F["bl"] if (y, x) == (h - 1, 0) else F["br"] if (y, x) == (h - 1, w - 1) else \
                    F["h"] if y in (0, h - 1) else F["v"]
                st = look.frame(P, i)
                if i in lit:
                    st, heavy = lit[i]
                    ch = HEAVY.get(ch, ch) if heavy else ch
                grid[y][x] = (ch, st)
            label = " about spyrig · any key returns "
            if w > len(label) + 6:
                x0 = w - len(label) - 4
                for k, ch in enumerate(label):
                    grid[h - 1][x0 + k] = (ch, grid[h - 1][x0 + k][1])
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


class AboutView:
    """The about screen as a renderable, sized to whatever it is given."""

    def __init__(self, about: About, look: AboutLook, boot: list[str], info: list[str], now: float, animate: bool,
                 ascii_only: bool = False):
        self.about, self.look, self.boot, self.info = about, look, boot, info
        self.now, self.animate, self.ascii_only = now, animate, ascii_only

    def __rich_console__(self, console, options):
        w = options.max_width
        h = options.height or console.height
        for row in self.about.lines(w, h, self.look, self.boot, self.info, self.now, self.animate, self.ascii_only):
            yield from row
            yield Segment.line()
