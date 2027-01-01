"""The terminal output: Screen, which writes only the cells that changed (diff_spans), and hit_at."""
from __future__ import annotations

import re
import time
from functools import lru_cache
from itertools import repeat
from rich.segment import Segment
from rich.style import Style
from rich.cells import cell_len, set_cell_size
from spyrig.common import TERMINAL
from spyrig.render import exact_frame


EMOJI_JOINS = re.compile("[\u200d\ufe0f\U0001f3fb-\U0001f3ff]")   # joiner, emoji-style selector (VS16), skin tones
# a person joined with what they work with, and nothing after it: farmer, cook, student, singer, artist, teacher, factory
# worker, technologist, office worker, mechanic, scientist, astronaut, firefighter; health worker, judge, pilot
JOB = re.compile("[\U0001f468\U0001f469\U0001f9d1]\u200d([\U0001f33e\U0001f373\U0001f393\U0001f3a4\U0001f3a8\U0001f3eb"
                 "\U0001f3ed\U0001f4bb\U0001f4bc\U0001f527\U0001f52c\U0001f680\U0001f692\u2695\u2696\u2708])\ufe0f?(?!\u200d)")


@lru_cache(maxsize=4096)
def _apart(text: str) -> str:
    """`text` (holding one of EMOJI_JOINS) in characters every terminal draws in the cells rich counted for it. rich
    counts a joined emoji (a woman, a skin tone, a joiner, a briefcase) as the one picture some terminals draw; VS
    Code's draws each part, so the row came out wider than its window, its right border moved and its end wrapped onto
    the row below. The first part stands for the whole, but for a person at work the job's (a laptop, a briefcase):
    it tells one persona from another. A character rich widened for VS16 gets a space after it."""
    cells = cell_len(text)
    text = re.sub("[\U0001f3fb-\U0001f3ff]", "", text)
    if cell_len(EMOJI_JOINS.sub("", text)) != cells:   # else this rich counts every part: they all stay
        text = JOB.sub(lambda m: m[1] + " " * (2 - cell_len(m[1])), text)
        text = re.sub("\u200d.?", "", text, flags=re.S)
        text = re.sub("(.)\ufe0f+\u20e3?", lambda m: m[1] + " " * (cell_len(m[0]) - cell_len(m[1])), text, flags=re.S)
    text = EMOJI_JOINS.sub("", text)
    return text if cell_len(text) == cells else set_cell_size(text, cells)


def drawn_true(line: list) -> list:
    """A row's segments with every joined emoji taken apart (_apart); the row itself when it has none."""
    if not any(EMOJI_JOINS.search(seg.text) for seg in line if not seg.text.isascii()):
        return line
    return [seg if seg.control or seg.text.isascii() or not EMOJI_JOINS.search(seg.text)
            else Segment(_apart(seg.text), seg.style) for seg in line]


class DrawnTrue:
    """A frame printed once (--once), its rows as Screen writes them (drawn_true)."""

    def __init__(self, renderable):
        self.renderable = renderable

    def __rich_console__(self, console, options):
        for line in console.render_lines(self.renderable, options, pad=True):
            yield from drawn_true(line)
            yield Segment.line()


@lru_cache(maxsize=4096)
def _cell_info(text: str) -> tuple:
    """(how many terminal cells `text` fills, each character's cells or None) for text that is not ASCII (ASCII fills
    one cell a character, which callers count without asking). The count is how many entries _cell_keys makes of it:
    a wide character fills two cells, a zero-width one (a combining accent, a variation selector, a zero-width joiner
    or space) none. The widths are None when every character fills one (box drawing, braille, accented letters: most
    text that is not ASCII), so it is cut by index."""
    from rich.cells import get_character_cell_size
    w = tuple(get_character_cell_size(ch) for ch in text)
    return (len(text), None) if all(x == 1 for x in w) else (sum(w), w)


def _cell_keys(segs: list, key=hash) -> list | None:
    """The row's cells, one entry per terminal column: (characters, key(style)), None for a wide character's second
    cell. The style is keyed (by default its hash: rich's Style compares by hash, so equal keys are equal cells) so the
    cells are compared in C, not by Style.__eq__ for every cell; Screen passes what the terminal is sent for the style,
    so two cells that look the same are equal whatever their meta. A zero-width character joins the cell before it,
    where the terminal draws it, so an entry's index is its column (counting it as a cell of its own put every column
    after it one off, and a change there was written that far to the right). None when `segs` open with one: it
    belongs to a cell before them."""
    from rich.cells import get_character_cell_size
    out = []
    for text, style, ctrl in segs:
        if ctrl:
            continue
        h = None if style is None else key(style)
        if text.isascii():
            out.extend(zip(text, repeat(h)))
            continue
        for ch in text:   # (cheaper than asking _cell_info first: these are mostly a glyph or two)
            w = get_character_cell_size(ch)
            if w == 1:
                out.append((ch, h))
                continue
            if w == 2:
                out.append((ch, h))
                out.append(None)
                continue
            i = len(out) - 1
            if i >= 0 and out[i] is None:
                i -= 1   # after a wide character: it joins that character's first cell
            if i < 0:
                return None
            chars, k = out[i]
            # its own style counts too (when it differs), so restyling just the mark rewrites the cell
            out[i] = (chars + ch, k if k == h else (k, h))
    return out


def _leads_zero_width(segs: list, start: int) -> bool:
    """Whether segs[start:] open with a zero-width character (the first character not in a control segment), which
    the terminal joins to the cell before segs[start]."""
    for i in range(start, len(segs)):
        text, _, ctrl = segs[i]
        if ctrl or not text:
            continue
        return not text[0].isascii() and _cell_info(text[0])[0] == 0
    return False


# Unchanged cells between two changes on a row that split its write in two; fewer are written over. A cursor move
# (ESC [ row ; col H) costs 6 to 8 bytes, about what a few cells cost again (measured on the busy fixture: 2 to 6 write
# about the same, 8 or more up to 2% more).
SPAN_GAP = 4


def _span_segments(mid: list, i0: int, i1: int) -> list:
    """The segments of `mid` (a row's segments) in cells i0..i1, one per run of one style (adjacent segments of one
    style join). A zero-width character goes with the cell before it, the one the terminal joins it to."""
    segs, run, style, at = [], [], None, 0
    for text, st, ctrl in mid:
        if ctrl:
            continue
        size, w = (len(text), None) if text.isascii() else _cell_info(text)
        if at + size <= i0:
            at += size
            continue
        if at > i1 + 1:   # (a segment starting at i1 + 1 may open with zero-width characters that belong to cell i1)
            break
        if w is None:
            part = text[max(0, i0 - at):i1 + 1 - at]   # (at is at most i1 + 1: the end is never negative)
        else:
            part, j = [], at
            for ch, cw in zip(text, w):
                if cw:
                    if i0 <= j <= i1:
                        part.append(ch)
                    j += cw
                elif i0 <= j - 1 <= i1:   # zero-width: with the cell before it (a wide one's, whose span has both)
                    part.append(ch)
            part = "".join(part)
        at += size
        if not part:
            continue
        if run and st != style:
            segs.append(Segment("".join(run), style))
            run = []
        run.append(part)
        style = st
    if run:
        segs.append(Segment("".join(run), style))
    return segs


def diff_spans(old: list, new: list, key=hash, gap: int = SPAN_GAP) -> list | None:
    """[(first column, segments), ...] covering every cell that differs between two rendered rows of one width (a cell
    is its character and key(style)), left to right; [] when none differs, None when the rows do not line up (rewrite
    the row). More than `gap` unchanged cells between two changes split them into two spans (spinners at either end
    of a row are two short writes, not the whole row between them). A span is widened so it never splits a wide
    character. The segments both rows open and end with are skipped whole; only the cells between are compared."""
    na, nb = len(old), len(new)
    k, col = 0, 0
    while k < na and k < nb and old[k] == new[k]:
        text, _, ctrl = new[k]
        if not ctrl:
            col += len(text) if text.isascii() else _cell_info(text)[0]
        k += 1
    ea, eb = na, nb
    while ea > k and eb > k and old[ea - 1] == new[eb - 1]:
        ea -= 1
        eb -= 1
    mid = new[k:eb]
    a, b = _cell_keys(old[k:ea], key), _cell_keys(mid, key)
    # None from _cell_keys: the compared cells open with a zero-width character, which belongs to the cell before them,
    # one a span cannot rewrite; so the whole row is written (rare: a style change right before a combining mark)
    if a is None or b is None or len(a) != len(b):
        return None
    n = len(b)
    runs = []
    for i in [i for i in range(n) if a[i] != b[i]]:
        if runs and i - runs[-1][1] <= gap + 1:
            runs[-1][1] = i
        else:
            runs.append([i, i])
    out = []
    for i0, i1 in runs:
        if a[i0] is None or b[i0] is None:
            i0 -= 1
        if i1 + 1 < n and (a[i1 + 1] is None or b[i1 + 1] is None):
            i1 += 1
        if out and i0 <= out[-1][1]:   # widened into the span before: one span
            out[-1][1] = i1
        else:
            out.append([i0, i1])
    if out and out[-1][1] == n - 1 and eb < nb and _leads_zero_width(new, eb):
        return None   # rewriting the last compared cell would drop the zero-width characters the row's end joins to it
    return [(col + i0, _span_segments(mid, i0, i1)) for i0, i1 in out]


def hit_at(lines: list, x: int, y: int) -> dict:
    """What the cell at (x, y) of a drawn frame (Screen.lines: rows of segments) is: the meta of its style (the
    dashboard tags what can be clicked as it renders: Tag, and Style(meta=...) on rows, key hints and close marks),
    so a click is matched against the frame on screen, never against model state; {} for an untagged cell or one off
    the frame. When the cell is in a `region` (a pane whose rows count from its top border), `_top` is the screen row
    of that border (the first row of the region in column x). Read only when a click arrives: drawing a frame,
    animation frames included, computes nothing for it."""
    def meta_at(row: list) -> dict | None:
        at = 0
        for seg in row:
            if seg.control:
                continue
            n = cell_len(seg.text)
            if at <= x < at + n:
                return seg.style.meta if seg.style is not None else {}
            at += n
        return None
    if not 0 <= y < len(lines) or x < 0:
        return {}
    meta = meta_at(lines[y])
    if not meta:
        return {}
    out = dict(meta)
    if "region" in out:
        top = y
        while top > 0 and (meta_at(lines[top - 1]) or {}).get("region") == out["region"]:
            top -= 1
        out["_top"] = top
    return out


PLAIN_SGR = (frozenset(), "", "", "")   # Screen._style's sgr for a style that sends no codes


class Screen:
    """The alternate screen, written by difference: a frame rewrites only the cells that changed since the last one (an
    animation frame touches a few: a spinner, the cells a comet passes), the whole screen after a resize or
    invalidate(). A cell has changed when what the terminal is sent for it has: a change of meta alone (the tags
    hit_at reads) is kept in `lines`, for clicks, but not written. Focus reporting (CSI ?1004h, which VS Code's
    terminal supports) and bracketed paste (?2004h: a paste is never keys, see KeyDecoder) are on while it is open,
    and so is mouse reporting when `mouse` is set: clicks, the wheel and motion while a button is held (?1002h) in
    SGR encoding (?1006h), never other motion (?1003h would report every move and wake the loop for it), but while
    the terminal has lost a release (set_any_motion: Dashboard.wants_any_motion). All go off
    on every way out: a normal exit, Ctrl+C, a crash (__exit__ runs as the exception passes), a suspend (pause /
    resume, see suspender) and SIGTERM (main()). A Ctrl+Z waits for the frame being written (TERMINAL)."""

    FOCUS_ON, FOCUS_OFF = "\x1b[?1004h\x1b[?2004h", "\x1b[?2004l\x1b[?1004l"   # with bracketed paste (KeyDecoder)
    MOUSE_ON, MOUSE_OFF = "\x1b[?1002h\x1b[?1006h", "\x1b[?1006l\x1b[?1002l"
    ANY_ON, ANY_OFF = "\x1b[?1003h", "\x1b[?1003l\x1b[?1002h"   # every motion reported; back to motion while held

    def __init__(self, console: Console, mouse: bool = False):
        self.console, self.lines, self.size = console, [], None
        self._looks, self._alike, self._moves, self._looks_for = {}, {}, {}, None   # see _style() and paint()
        self.want_mouse, self.mouse, self.open = mouse, False, False
        self.want_any, self.any = False, False   # every motion reported too (set_any_motion)
        self.recorder = None   # R / --record (spyrig_record.Recorder): every frame's bytes go to it too

    def set_recorder(self, rec) -> None:
        """Start or stop copying frames to a recording (Dashboard.recorder); a new one starts with the whole screen."""
        if rec is not self.recorder:
            self.recorder = rec
            if rec is not None:
                self.size = None   # the next frame clears and draws every row, so the recording starts complete

    @TERMINAL.whole()
    def __enter__(self) -> "Screen":
        self.console.set_alt_screen(True)
        self.console.show_cursor(False)
        self.write(self.FOCUS_ON)
        self.open = True
        self.set_mouse(self.want_mouse)
        return self

    def __exit__(self, *exc) -> None:
        self.pause()

    @TERMINAL.whole()
    def set_mouse(self, on: bool) -> None:
        """Turn mouse reporting on or off now (the Mouse setting changed); nothing is written when it already is."""
        self.want_mouse = bool(on)
        if self.open and self.want_mouse != self.mouse:
            self.mouse = self.want_mouse
            self.write(self.MOUSE_ON if self.mouse else ("\x1b[?1003l" if self.any else "") + self.MOUSE_OFF)
            self.any = False
        self.set_any_motion(self.want_any)

    @TERMINAL.whole()
    def set_any_motion(self, on: bool) -> None:
        """Report every motion of the pointer (?1003h), not only motion with a button held: only while the terminal has
        lost a release (Dashboard.wants_any_motion), when VS Code's reports no motion with a button at all."""
        self.want_any = bool(on)
        if self.open and self.mouse and self.want_any != self.any:
            self.any = self.want_any
            self.write(self.ANY_ON if self.any else self.ANY_OFF)

    @TERMINAL.whole()
    def pause(self) -> None:
        """Hand the terminal back as it was: mouse and focus reporting off, the cursor shown, the main screen."""
        if not self.open:
            return
        self.open = False
        if self.mouse:
            self.write(("\x1b[?1003l" if self.any else "") + self.MOUSE_OFF)
            self.mouse = self.any = False
        self.write(self.FOCUS_OFF)
        self.console.show_cursor(True)
        self.console.set_alt_screen(False)

    @TERMINAL.whole()
    def resume(self) -> None:
        """Back from a suspend: the alternate screen, the reporting modes again, and a full repaint."""
        if self.open:
            return
        self.console.set_alt_screen(True)
        self.console.show_cursor(False)
        self.write(self.FOCUS_ON)
        self.open = True
        self.set_mouse(self.want_mouse)
        self.size = None
        self.invalidate()

    RESET_GAP = 0.15   # seconds between handing the terminal back and taking it again (reset_terminal)

    def reset_terminal(self) -> None:
        """Hand the terminal back and take it again, as quitting and starting the app does: the owner found that a
        restart of the app cures VS Code's terminal after it lost a release, where re-sending the mouse
        modes alone did not (their capture). The screen is drawn again whole."""
        if not self.open:
            return
        self.pause()
        time.sleep(self.RESET_GAP)
        self.resume()

    def write(self, text: str) -> None:
        f = self.console.file
        f.write(text)
        f.flush()

    def invalidate(self) -> None:
        self.lines = []

    def _style(self, style) -> tuple:
        """(look, sgr, style) for a style. look: what the terminal is sent for it (as Console._render_buffer sends it,
        around a placeholder), so two cells with one character and one look are drawn alike, whatever their meta.
        sgr: its SGR parameters as (attributes, foreground, background, all of them): the attributes as a set of
        codes, the colors and all as text ("" for none), so paint() can send only what changed; PLAIN_SGR for a style
        that sends no codes, None for one paint() leaves to rich (a link). Remembered by the style's id, with the
        style kept so the id stays its own, and by its value (animations make new styles every frame, mostly equal
        to earlier ones); forgotten when the console's colors change or there are more than 8192 (a few MB; the
        busy fixture adds about 5 a frame)."""
        got = self._looks.get(id(style))
        if got is not None:
            return got
        c = self.console
        cs, legacy = c._color_system, c.legacy_windows
        if (cs, legacy, c.no_color) != self._looks_for or len(self._looks) > 8192:
            self._looks, self._alike, self._moves, self._looks_for = {}, {}, {}, (cs, legacy, c.no_color)
        alike = self._alike.get(style)
        if alike is not None:
            got = self._looks[id(style)] = (alike[0], alike[1], style)
            return got
        st = style.without_color if c.no_color and cs else style
        look = st.render("\0", color_system=cs, legacy_windows=legacy) if st else "\0"
        if look == "\0":
            sgr = PLAIN_SGR
        elif st.link:
            sgr = None
        else:
            codes = lambda s: s.render("\0", color_system=cs)[2:-6] if s else ""   # ESC [ codes m \0 ESC [ 0 m
            attrs, fg, bg = codes(st.without_color), codes(Style(color=st.color)), codes(Style(bgcolor=st.bgcolor))
            sgr = (frozenset(attrs.split(";")) - {""}, fg, bg, look[2:-6])
            if ";".join(p for p in (attrs, fg, bg) if p) != sgr[3] or look != f"\x1b[{sgr[3]}m\0\x1b[0m":
                sgr = None   # not laid out as rich lays it out today: let rich write it
        got = self._looks[id(style)] = self._alike[style] = (look, sgr, style)
        return got

    def look(self, style) -> str:
        """What the terminal is sent for a style: see _style. Called for every segment diffed: the lookup inlined."""
        return (self._looks.get(id(style)) or self._style(style))[0]

    def paint(self, segs: list, out: list, cur: tuple = PLAIN_SGR) -> tuple:
        """Append segments to `out` as text for the terminal, as Console._render_buffer writes them but shorter, and
        return the style left in effect (cur: the one in effect before, as _style's sgr). rich sets every segment's
        style and resets it after; here a style is sent only where it changes, and as the least that changes it: the
        attributes it adds and the colors that differ, when it turns nothing off (codes that turn one thing off, as
        22 or 39, are not used: --play reads them, through rich's AnsiDecoder, as a style of their own, so a replayed
        cell would not equal the live one), else a reset and the whole style in one sequence (ESC[0;...m). The caller
        resets the style when it has written everything. Each change's sequence is remembered (self._moves), as the
        same few changes recur on every row."""
        looks, moves = self._looks, self._moves
        for text, style, ctrl in segs:
            if not text:
                continue   # rich writes nothing for it
            sgr = PLAIN_SGR if style is None else (looks.get(id(style)) or self._style(style))[1]
            if ctrl or sgr is None:   # a control code or a link: as rich writes it, from no style
                if cur is not PLAIN_SGR:
                    out.append("\x1b[0m")
                    cur = PLAIN_SGR
                out.append(self.console._render_buffer([Segment(text, style, ctrl)]))
                continue
            if sgr is not cur and sgr != cur:
                move = moves.get((cur, sgr))
                if move is None:
                    if len(moves) > 8192:
                        moves.clear()
                    move = moves[(cur, sgr)] = self._move(cur, sgr)
                out.append(move)
                cur = sgr
            out.append(text)
        return cur

    @staticmethod
    def _move(cur: tuple, sgr: tuple) -> str:
        """The SGR sequence from style cur to style sgr (both as _style's sgr, and different): see paint()."""
        if sgr is PLAIN_SGR or not sgr[3]:
            return "\x1b[0m"
        if cur is PLAIN_SGR or not cur[3]:
            return f"\x1b[{sgr[3]}m"
        if cur[0] <= sgr[0] and (sgr[1] or not cur[1]) and (sgr[2] or not cur[2]):
            return "\x1b[" + ";".join([*sorted(sgr[0] - cur[0]), *(p for p, q in zip(sgr[1:3], cur[1:3]) if p != q)]) + "m"
        return f"\x1b[0;{sgr[3]}m"

    @TERMINAL.whole()
    def update(self, renderable, width: int | None = None, height: int | None = None) -> int:
        """Draw a frame; returns how many rows were written (in whole or in part)."""
        c = self.console
        width, height = width or c.width, height or c.height
        lines = exact_frame(c, renderable, c.options.update(width=width, height=height))
        if lines is None:
            lines = c.render_lines(renderable, c.options.update(width=width, height=height), pad=True)[:height]
        lines = [drawn_true(line) for line in lines]
        out = []
        if (width, height) != self.size:
            self.size, self.lines = (width, height), []
            out.append("\x1b[2J")
        # one style state for the whole frame: a cursor move leaves it as it is, so a span starts from the style the
        # one before it ended with, and it is reset once, at the end (a clear or anything written later starts plain)
        old, look, written, cur = self.lines, self.look, 0, PLAIN_SGR
        for y, line in enumerate(lines):
            if y < len(old) and line == old[y]:
                continue   # the same segments as last frame's: most rows of an animation frame
            spans = diff_spans(old[y], line, look) if y < len(old) else None
            if spans is None:   # a new row: all of it
                out.append(f"\x1b[{y + 1};1H")
                cur = self.paint(line, out, cur)
            for x, segs in spans or ():
                out.append(f"\x1b[{y + 1};{x + 1}H")
                cur = self.paint(segs, out, cur)
            written += spans != []
        self.lines = lines
        if cur is not PLAIN_SGR:
            out.append("\x1b[0m")
        if out:
            text = "".join(out)
            self.write(text)
            if self.recorder is not None:
                self.recorder.resize(width, height)
                self.recorder.output(text)
        return written
