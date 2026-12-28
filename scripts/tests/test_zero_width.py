"""Zero-width characters (combining accents, variation selectors, zero-width joiners and spaces) on the screen written
by difference: user text (agent descriptions, commands) reaches rows untouched, and the terminal draws such a character
in the cell before it, taking no column. Screen's frames are played into a small terminal emulator and the screen it
ends with is compared with a fresh paint of the same frame."""
import io, random, re, sys, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
from rich.cells import cell_len, get_character_cell_size
from rich.console import Console
from rich.segment import Segment
from rich.style import Style
from rich.text import Text

ACUTE, GRAVE, VS16, ZWJ, ZWSP = "\u0301", "\u0300", "\ufe0f", "\u200d", "\u200b"
MARKS = ACUTE + GRAVE + VS16 + ZWJ + ZWSP
WARN = "\u26a0"   # a one-cell warning sign, often followed by VS16
WIDE = "\U0001f3c3\u754c"   # a runner and a CJK character: two cells each


def _sgr(state: tuple, params: str) -> tuple:
    """The style in effect after ESC [ params m, as a set of attribute codes and the two colors (cumulative)."""
    attrs, fg, bg = state
    ps = params.split(";") if params else ["0"]
    i = 0
    while i < len(ps):
        p = ps[i] or "0"
        if p == "0":
            attrs, fg, bg = frozenset(), None, None
        elif p in ("38", "48"):
            n = 5 if ps[i + 1] == "2" else 3
            v = ";".join(ps[i:i + n])
            i += n - 1
            fg, bg = (v, bg) if p == "38" else (fg, v)
        elif 30 <= int(p) <= 37 or 90 <= int(p) <= 97:
            fg = p
        elif 40 <= int(p) <= 47 or 100 <= int(p) <= 107:
            bg = p
        elif p == "39":
            fg = None
        elif p == "49":
            bg = None
        else:
            attrs = attrs | {p}
        i += 1
    return attrs, fg, bg


PLAIN = (frozenset(), None, None)
TOKEN = re.compile(r"\x1b\[([0-9;]*)m|\x1b\[(\d+);(\d+)H|\x1b\[2J|\x1b\[\?[0-9;]*[hl]|(.)", re.S)


class VT:
    """An xterm-like grid: cumulative SGR, cursor moves, clear, wide characters (two cells; writing over either half
    blanks the other), and a zero-width character joined to the cell before the cursor (the wide character's when that
    is its second half), as xterm does. Each cell is (its characters, the style in effect when its character was
    written); writing a character over a cell replaces its characters, marks included."""

    def __init__(self, w: int, h: int):
        self.w, self.h, self.st, self.x, self.y = w, h, PLAIN, 0, 0
        self.clear()

    def clear(self):
        self.g = [[(" ", self.st) for _ in range(self.w)] for _ in range(self.h)]

    def _put(self, x: int, cell: tuple):
        row = self.g[self.y]
        if row[x][0] == "" and x > 0:                       # over a wide character's second half
            row[x - 1] = (" ", row[x - 1][1])
        if x + 1 < self.w and row[x + 1][0] == "" and row[x][0] != "":   # over a wide character's first half
            row[x + 1] = (" ", row[x + 1][1])
        row[x] = cell

    def feed(self, text: str):
        for m in TOKEN.finditer(text):
            if m.group(1) is not None:
                self.st = _sgr(self.st, m.group(1))
            elif m.group(2):
                self.y, self.x = int(m.group(2)) - 1, int(m.group(3)) - 1
            elif m.group(0) == "\x1b[2J":
                self.clear()
            elif m.group(4) is not None:
                ch = m.group(4)
                cw = get_character_cell_size(ch)
                if cw == 0:
                    x = min(self.x, self.w) - 1
                    if x >= 0 and self.g[self.y][x][0] == "":
                        x -= 1
                    if x >= 0:
                        chars, st = self.g[self.y][x]
                        self.g[self.y][x] = (chars + ch, st)
                    continue
                if self.x + cw <= self.w:
                    self._put(self.x, (ch, self.st))
                    if cw == 2:
                        self._put(self.x + 1, ("", self.st))
                self.x += cw


def _console(w: int, h: int):
    out = io.StringIO()
    return out, Console(file=out, width=w, height=h, force_terminal=True, color_system="truecolor", legacy_windows=False)


def fresh_paint(frame, w: int, h: int) -> VT:
    """The screen a terminal shows after the frame is drawn whole, on a new Screen."""
    out, con = _console(w, h)
    d.Screen(con).update(frame, w, h)
    vt = VT(w, h)
    vt.feed(out.getvalue())
    return vt


class ZeroWidthTest(unittest.TestCase):

    def assert_frames_draw_true(self, frames: list, w: int, h: int):
        """Draws the frames one after another on one Screen (each written by difference from the one before) and
        checks the emulated screen after each equals a fresh paint of that frame, with the style left plain."""
        out, con = _console(w, h)
        screen, vt = d.Screen(con), VT(w, h)
        for n, frame in enumerate(frames):
            out.seek(0)
            out.truncate()
            screen.update(frame, w, h)
            vt.feed(out.getvalue())
            want = fresh_paint(frame, w, h)
            self.assertEqual(vt.st, PLAIN, f"frame {n}: a style is left on")
            for y in range(h):
                self.assertEqual(vt.g[y], want.g[y], f"frame {n}, row {y}: bytes {out.getvalue()!r}")

    def test_a_change_after_zero_width_characters_is_written_in_its_own_column(self):
        # an accented letter (one character), a warning sign with VS16 (two characters, one cell)
        rows = ["\u00e1bc  " + WARN + VS16 + " x  .....Q", "\u00e1bc  " + WARN + VS16 + " x  .....R"]
        out, con = _console(20, 1)
        screen = d.Screen(con)
        screen.update(Text(rows[0]), 20, 1)
        out.seek(0)
        out.truncate()
        screen.update(Text(rows[1]), 20, 1)
        # where rich counted it: the sign with VS16 is one cell or two, by rich's version
        self.assertEqual(out.getvalue(), f"\x1b[1;{15 + cell_len(WARN + VS16)}HR")
        self.assert_frames_draw_true([Text(r) for r in rows], 20, 1)
        self.assert_frames_draw_true([Text("e" + ACUTE + "x" + ZWJ + "y" + ZWSP + "z Q"),
                                      Text("e" + ACUTE + "x" + ZWJ + "y" + ZWSP + "z R")], 12, 1)

    def test_diff_spans_counts_columns_and_rewrites_a_cell_whose_mark_changed(self):
        S = Segment
        self.assertEqual(d.diff_spans([S("e" + ACUTE + "xQ", None)], [S("e" + ACUTE + "xR", None)]), [(2, [S("R", None)])])
        # only the mark changed: the cell is written again, its letter with its new mark
        self.assertEqual(d.diff_spans([S("ae" + ACUTE + "x", None)], [S("ae" + GRAVE + "x", None)]),
                         [(1, [S("e" + GRAVE, None)])])
        # a mark after a wide character goes with it, and the next column is counted after both of its cells
        self.assertEqual(d.diff_spans([S(WIDE[0] + VS16 + "ab", None)], [S(WIDE[0] + VS16 + "aX", None)]),
                         [(3, [S("X", None)])])
        # a mark in the segment after the span's last cell is written with that cell (its own style kept)
        red = Style(color="red")
        self.assertEqual(d.diff_spans([S("..a", None), S(ACUTE + "..", red)], [S("..b", None), S(ACUTE + "..", red)]),
                         None)   # (it opens the row's unchanged end: the whole row is written)
        self.assertEqual(d.diff_spans([S("a..", None), S(ACUTE + "..", red)], [S("b..", None), S(ACUTE + "..", red)]),
                         [(0, [S("b", None)])])   # (the cell it joins is not written: a span will do)
        self.assertEqual(d.diff_spans([S("..a", None), S(ACUTE + ".x", red)], [S("..b", None), S(ACUTE + ".y", red)]),
                         [(2, [S("b", None), S(ACUTE + ".y", red)])])
        self.assertEqual(d.diff_spans([S("ab", None)], [S("ab", None), S(ZWJ, red)]), None)

    def test_frames_with_zero_width_characters_anywhere_draw_what_a_fresh_paint_draws(self):
        rnd = random.Random(7)
        styles = [None, Style(color="red"), Style(bold=True), Style(color="#102030", bgcolor="yellow"),
                  Style(reverse=True), Style(color="red", meta={"hit": 1})]
        plain = "abcxyz .-|\u2588\u280b\u00e9"

        def row(w: int) -> list:
            segs, n = [], 0
            while n < w:
                text = ""
                for _ in range(rnd.randint(1, 5)):
                    r = rnd.random()
                    if r < 0.25:
                        text += rnd.choice(MARKS)                    # anywhere: a segment may open with one
                    elif r < 0.35 and n + 2 <= w:
                        text += rnd.choice(WIDE)
                        n += 2
                    elif n < w:
                        text += rnd.choice(plain)
                        n += 1
                segs.append(Segment(text, rnd.choice(styles)))
            if rnd.random() < 0.3:
                segs.append(Segment(rnd.choice(MARKS), rnd.choice(styles)))   # a row may end with one
            return segs

        def mutate(line: list, w: int) -> list:
            if rnd.random() < 0.2:
                return row(w)
            segs = list(line)
            for _ in range(rnd.randint(1, 3)):
                i = rnd.randrange(len(segs))
                text, style, _ = segs[i]
                r = rnd.random()
                if r < 0.4:
                    segs[i] = Segment(text, rnd.choice(styles))
                elif r < 0.7:   # the same cells, other characters: letters, marks added, dropped or swapped
                    new = []
                    for ch in text:
                        cw = get_character_cell_size(ch)
                        if cw == 0:
                            if rnd.random() < 0.6:
                                new.append(rnd.choice(MARKS))
                        else:
                            new.append(rnd.choice(plain) if cw == 1 else rnd.choice(WIDE))
                            if rnd.random() < 0.2:
                                new.append(rnd.choice(MARKS))
                    segs[i] = Segment("".join(new), style)
                else:           # split a segment in two, so marks land at a segment's edge
                    cut = rnd.randint(0, len(text))
                    segs[i:i + 1] = [Segment(text[:cut], style), Segment(text[cut:], rnd.choice(styles))]
            return segs

        for trial in range(60):
            w, h = rnd.choice([(20, 3), (13, 2), (31, 4)])
            lines = [row(w) for _ in range(h)]
            frames = []
            for _ in range(8):
                frames.append(d.Lines(lines))
                lines = [mutate(l, w) if rnd.random() < 0.6 else l for l in lines]
            with self.subTest(trial=trial):
                self.assert_frames_draw_true(frames, w, h)

    def test_a_joined_emoji_fills_the_cells_rich_counted_in_a_terminal_that_draws_its_parts(self):
        """VS Code's terminal gives each part of a joined emoji its own cells (a skin tone two, VS16 none): with a
        persona's emoji in a message, every row of the box must still end at its border."""
        def apart(text: str) -> int:   # the columns such a terminal fills
            return sum(2 if "\U0001f3fb" <= ch <= "\U0001f3ff" else get_character_cell_size(ch) for ch in text)

        woman, tone, case = "\U0001f469", "\U0001f3fd", "\U0001f4bc"
        for name, s in {"persona": woman + tone + ZWJ + case, "no tone": woman + ZWJ + case, "thumb": "\U0001f44d" + tone,
                        "warning": WARN + VS16, "keycap": "1" + VS16 + "\u20e3", "tone alone": tone,
                        "flag": "\U0001f3f3" + VS16 + ZWJ + "\U0001f308", "letters": "x" + ZWJ + "y",
                        "cut": woman + tone + ZWJ, "judge": woman + tone + ZWJ + "\u2696" + VS16,
                        "family": woman + ZWJ + "\U0001f467", "text": "caf\u00e9"}.items():
            for segs in ([Segment(s + " hi")], [Segment(c) for c in s] + [Segment(" hi")]):
                with self.subTest(name, parts=len(segs)):
                    row = segs + [Segment("|")]
                    w = sum(cell_len(x.text) for x in row)
                    out, con = _console(w, 1)
                    d.Screen(con).update(d.Lines([row]), w, 1)
                    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", out.getvalue())
                    self.assertEqual(apart(text), w, ascii(text))
                    self.assertTrue(text.endswith("hi|"), ascii(text))
                    out, con = _console(w, 1)
                    con.print(d.DrawnTrue(d.Lines([row])), height=1)   # --once
                    self.assertEqual(out.getvalue().rstrip("\n"), text)

    def test_a_person_at_work_is_drawn_as_the_job_and_any_other_joined_emoji_as_its_first_part(self):
        man, woman, person, tone = "\U0001f468", "\U0001f469", "\U0001f9d1", "\U0001f3fb"
        laptop, case, girl, runner = "\U0001f4bb", "\U0001f4bc", "\U0001f467", "\U0001f3c3"
        for s, want in ((woman + tone + ZWJ + laptop, laptop), (woman + ZWJ + case, case), (man + tone + ZWJ + laptop, laptop),
                        (person + ZWJ + "\u2695" + VS16, "\u2695 "), (woman + tone + ZWJ + "\u2708" + VS16, "\u2708 "),
                        (woman + ZWJ + laptop + woman + ZWJ + case, laptop + case),
                        (woman + ZWJ + girl, woman), (woman + ZWJ + "\u2764" + VS16 + ZWJ + man, woman),
                        (runner + tone + ZWJ + "\u2640" + VS16, runner), (woman + tone, woman), (laptop, laptop)):
            with self.subTest(ascii(s)):
                row = [Segment(s + " hi|")]
                w = cell_len(row[0].text)
                out, con = _console(w, 1)
                d.Screen(con).update(d.Lines([row]), w, 1)
                self.assertEqual(re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", out.getvalue()), want + " hi|")


if __name__ == "__main__":
    unittest.main()
