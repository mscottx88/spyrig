"""Drawing: the frame cache (FrameCache, FRAME_CACHE_ON, body_sig), the panels (GaugePanel, GridRows, Overlay,
FastLayout, Workspace), the shared borders and their joints, and exact rows (Tag, EXACT, Lines)."""
from __future__ import annotations

from itertools import compress
from operator import is_, is_not
from rich.console import Group
from rich.layout import Layout, LayoutRender
from rich.padding import Padding
from rich.panel import Panel
from rich.segment import Segment
from rich.table import Table
from rich.style import Style
from rich.color import Color
from rich.text import Text
from rich.cells import cell_len
from rich import box
from spyrig import motion as motion_fx
from spyrig import panes
from spyrig.theme import THEMES


def text_sig(t) -> tuple | None:
    """What a Text draws, as a hashable value (its characters, spans, style and layout flags), for the frame cache;
    None for anything that is not a Text (then nothing that holds it is cached)."""
    if not isinstance(t, Text):
        return None
    return (t.plain, tuple(t._spans), t.style, t.justify, t.overflow, t.no_wrap, t.end, t.tab_size)


def body_sig(r) -> tuple | None:
    """text_sig for a panel body that is a Text or a Group of Texts (the header), or what a GridRows or a with_bar table
    says it draws (its `sig`), else None."""
    if isinstance(r, Text):
        return ("t", text_sig(r))
    if isinstance(r, Group):   # Texts, and what says what it draws (wrapped: never equal to a Text's sig)
        parts = [text_sig(x) if isinstance(x, Text) else ("o", body_sig(x)) for x in r.renderables]
        if any(p is None or p == ("o", None) for p in parts):
            return None
        return ("g", r.fit, *parts)
    if isinstance(r, (GridRows, Table, Lines)):
        return getattr(r, "sig", None)
    return None


class FrameCache(dict):
    """A Dashboard's rendered panels by what they draw (content-keyed, so a change of text, style, size or theme is a
    miss, never a stale hit): an animation frame re-emits the rows of every box whose text did not change and redraws
    only what moves (the spinner and status on the border, the comet, a sweep). Bounded: emptied when it grows past
    FRAME_CACHE_MAX entries (a data refresh with many new boxes)."""

    def __init__(self, limit: int | None = None):
        super().__init__()
        self.limit = limit   # None: FRAME_CACHE_MAX

    def put(self, key, value):
        if len(self) >= (self.limit or FRAME_CACHE_MAX):
            self.clear()
        self[key] = value
        return value


FRAME_CACHE_MAX = 600   # entries: about 3 per box (its body rows, its whole drawing) over a few screens and sizes
FRAME_CACHE_ON = True   # tests draw with it off to check a cached frame is the same as one drawn from scratch


class GaugePanel(Panel):
    """A Panel whose border also carries a box's token gauge: on the top border right-aligned
    (the title stays left) or on the bottom border left-aligned (the status stays right).
    `gauge` lists it from fullest to shortest; the first that fits beside the other text is
    drawn, joined by the border's own line; none fits: the border as it was."""

    def __init__(self, *args, gauge: list | None = None, gauge_at: str = "top", badges: list | None = None,
                 painters: list | None = None, cache: "FrameCache | None" = None, body_key=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.gauge = [g for g in (gauge or []) if g is not None]
        self.gauge_at = gauge_at
        self.badges = [b for b in (badges or []) if b is not None]   # top border when the gauge is not there
        # the border's look and motion (gradient, comet, finish sweep): each painter(width, height) -> {perimeter index:
        # Style} for the box drawing, or a pair of that and {perimeter index: lit} for the text on the border too
        self.painters = [p for p in (painters or []) if p is not None]
        # the frame cache (Dashboard.frame_cache) and what the body draws (body_key, else body_sig of a Text body):
        # with both, the body's rows are reused while it is unchanged, and the whole drawing while the borders are too
        self.cache = cache if FRAME_CACHE_ON else None
        self.body_key = body_key if body_key is not None else body_sig(self.renderable)
        # a window's chrome (Dashboard.dress): its - □ X (window_buttons), and the labels of a stack instead of the title
        self.buttons: Text | None = None
        self.tabs: Text | None = None
        # filler(n) -> n cells for the top border's own line between the title and what follows it (the frame's title
        # name: Dashboard.title_name_fill), or None for the plain line; only the line's cells, never the text's
        self.filler = None
        # fit_sub(room) -> the subtitle refitted to `room` cells (a box's status: Node.sub), used when it is wider
        self.fit_sub = None
        self._sub0 = None

    def _draw(self, console, options) -> list:
        """The panel's rows: the gauge or badges fitted on its borders, its painters applied."""
        title, subtitle, align = self.title, self.subtitle, self.subtitle_align
        width = options.max_width if self.width is None else min(options.max_width, self.width)
        room = width - 6   # the corners, one border cell each side, and rich's one-space pad each side
        if self.tabs is not None:
            title = self.tabs
        buttons, hold = self.buttons, (self.title, self.title_align)
        if buttons is not None:   # they keep their cells: what else is on the top border gets the rest
            room -= buttons.cell_len + 1
            title = title.copy() if isinstance(title, Text) else Text()
            if room < title.cell_len:
                title.truncate(max(0, room), overflow="ellipsis")
            self.title, self.title_align = Text.assemble(title, self.fill(max(0, room - title.cell_len) + 1), buttons,
                                                         no_wrap=True, end=""), "left"
        elif self.tabs is not None:
            self.title = title
        if self.fit_sub is not None:   # parts dropped, not a word cut by the corner (from the whole status each time:
            if self._sub0 is None:     # a panel can be drawn at more than one width)
                self._sub0 = self.subtitle
            subtitle = self._sub0
            if isinstance(subtitle, Text) and subtitle.cell_len > width - 6:   # (the bottom border has no buttons)
                subtitle = self.fit_sub(width - 6)
            self.subtitle = subtitle
        top = self.gauge if self.gauge_at == "top" else self.badges
        bottom = self.gauge if self.gauge_at == "bottom" else []
        # the filler has no style of its own: rich lays the border style under the text
        if top and isinstance(title, Text):
            for g in top:
                gap = room - title.cell_len - g.cell_len
                if gap >= 1:
                    tail = (self.box.top, buttons) if buttons is not None else ()
                    self.title = Text.assemble(title, self.fill(gap), g, *tail, no_wrap=True, end="")
                    break
            else:
                self._fill_to_corner(title, room, buttons)
        else:
            self._fill_to_corner(title, room, buttons)
        if bottom and isinstance(subtitle, Text):
            for g in bottom:
                gap = room - subtitle.cell_len - g.cell_len
                if gap >= 1:
                    self.subtitle = Text.assemble(g, self.box.bottom * gap, subtitle, no_wrap=True, end="")
                    self.subtitle_align = "left"
                    break
        try:
            static = [f for f in self.painters if getattr(f, "key", None) is not None]
            cached = self.cache is not None and self.body_key is not None and self.expand and self.width is None \
                and self.height is None
            if not cached and not self.painters:
                return list(Segment.split_lines(super().__rich_console__(console, options)))
            b = self.box
            chars = set(b.top_left + b.top + b.top_right + b.mid_left + b.mid_right + b.bottom_left + b.bottom + b.bottom_right)
            bs = self.border_style
            plain_bg = (Style.parse(bs) if isinstance(bs, str) else bs).bgcolor if bs else None
            full = None
            if cached:   # the whole drawing, static paint included, while its text, borders and size are the same
                full = ("panel", self.body_key, text_sig(self.title) or self.title, text_sig(self.subtitle) or self.subtitle,
                        self.title_align, self.subtitle_align, bs, id(b), self.style, self.padding, self.highlight,
                        self.safe_box, console.safe_box, options.max_width, options.height, options.ascii_only,
                        options.legacy_windows, tuple(f.key for f in static))
                got = self.cache.get(full)
                lines = list(got) if got is not None else self._rows(console, options)
            else:
                got = None
                lines = list(Segment.split_lines(super().__rich_console__(console, options)))
            w = Segment.get_line_length(lines[0]) if lines else 0
            if got is None:
                # first the painters that say what fixes their cells (a static gradient): each row is painted once,
                # then looked up; then the moving ones (comet, sweep) over the rows they touch
                for f in static:   # (without the frame cache every row is painted afresh: what the cached rows must equal)
                    lines = motion_fx.paint(lines, w, f(w, len(lines)), chars, None, plain_bg,
                                            (f.key, b.top_left, b.top, plain_bg) if FRAME_CACHE_ON else None)
                if full is not None:
                    self.cache.put(full, list(lines))
            cells: dict = {}
            letters: dict = {}
            for f in self.painters:
                if getattr(f, "key", None) is not None:
                    continue
                got = f(w, len(lines))
                if isinstance(got, tuple):
                    cells.update(got[0])
                    letters.update(got[1])
                else:
                    cells.update(got)
            if cells or letters:
                lines = motion_fx.paint(lines, w, cells, chars, letters, plain_bg)
            return lines
        finally:
            (self.title, self.title_align), self.subtitle, self.subtitle_align = hold, subtitle, align

    def _fill_to_corner(self, title, room: int, buttons) -> None:
        """No gauge and no buttons on the top border: the title's line runs to the corner, so a filler that gives cells
        draws them there (the line as rich draws it otherwise, so nothing changes while it gives none)."""
        if buttons is not None or self.tabs is not None or self.filler is None or not isinstance(title, Text):
            return
        got = self.filler(max(0, room - title.cell_len))   # (after the space rich's own padding puts there)
        if got is not None:
            self.title, self.title_align = Text.assemble(title, " ", got, no_wrap=True, end=""), "left"

    def fill(self, n: int):
        """The top border's own line, n cells: the filler's when it gives one (exactly n cells), else plain."""
        got = self.filler(n) if self.filler is not None and n > 0 else None
        return got if got is not None else self.box.top * n

    def __rich_console__(self, console, options):
        for line in self._draw(console, options):
            yield from line
            yield Segment.line()

    def rows(self, console, options) -> list | None:
        """Exact rows for render_rows: an expanding panel of no fixed size is exactly the width and height given."""
        if not FRAME_CACHE_ON or not self.expand or self.width is not None or self.height is not None \
                or options.height is None:
            return None
        return self._draw(console, options)

    def _rows(self, console, options) -> list:
        """The panel's rows as rich's Panel draws them (an expanding panel of no fixed size), its body's rows taken
        from the frame cache while the body is unchanged: the body is the costly part (every line laid out), the
        borders are one Text each."""
        _padding = Padding.unpack(self.padding)
        renderable = Padding(self.renderable, _padding) if any(_padding) else self.renderable
        style = console.get_style(self.style)
        partial_border_style = console.get_style(self.border_style)
        border_style = style + partial_border_style
        safe_box = console.safe_box if self.safe_box is None else self.safe_box
        bx = self.box.substitute(options, safe=safe_box)

        def align_text(text: Text, width: int, align: str, character: str, style: Style) -> Text:
            text = text.copy()
            text.truncate(width)
            excess = width - cell_len(text.plain)
            if text.style:
                text.stylize(console.get_style(text.style))
            if excess:
                if align == "left":
                    return Text.assemble(text, (character * excess, style), no_wrap=True, end="")
                if align == "center":
                    left = excess // 2
                    return Text.assemble((character * left, style), text, (character * (excess - left), style),
                                         no_wrap=True, end="")
                return Text.assemble((character * excess, style), text, no_wrap=True, end="")
            return text

        title_text = self._title
        if title_text is not None:
            title_text.stylize_before(partial_border_style)
        child_width = options.max_width - 2
        child_height = options.height or None
        if child_height:
            child_height -= 2
        if title_text is not None:
            child_width = min(options.max_width - 2, max(child_width, title_text.cell_len + 2))
        width = child_width + 2
        child_options = options.update(width=child_width, height=child_height, highlight=self.highlight)
        bkey = ("body", self.body_key, child_width, child_height, style, _padding, self.highlight,
                options.ascii_only, options.legacy_windows)
        lines = self.cache.get(bkey)
        if lines is None:
            lines = self.cache.put(bkey, console.render_lines(renderable, child_options, style=style))
        out = []
        if title_text is None or width <= 4:
            top = [Segment(bx.get_top([width - 2]), border_style)]
        else:
            title_text = align_text(title_text, width - 4, self.title_align, bx.top, border_style)
            top = [Segment(bx.top_left + bx.top, border_style),
                   *console.render(title_text, child_options.update_width(width - 4)),
                   Segment(bx.top + bx.top_right, border_style)]
        out.append(top)
        line_start, line_end = Segment(bx.mid_left, border_style), Segment(f"{bx.mid_right}", border_style)
        for line in lines:
            out.append([line_start, *line, line_end])
        subtitle_text = self._subtitle
        if subtitle_text is not None:
            subtitle_text.stylize_before(partial_border_style)
        if subtitle_text is None or width <= 4:
            out.append([Segment(bx.get_bottom([width - 2]), border_style)])
        else:
            subtitle_text = align_text(subtitle_text, width - 4, self.subtitle_align, bx.bottom, border_style)
            out.append([Segment(bx.bottom_left + bx.bottom, border_style),
                        *console.render(subtitle_text, child_options.update_width(width - 4)),
                        Segment(bx.bottom + bx.bottom_right, border_style)])
        return out


class GridRows:
    """A Table.grid(expand=True, padding=(0, 1)) of one no-wrap column (`column`: add_column's keyword arguments) whose
    rows are (Text, row style), drawn row by row: each row is drawn as a table of that one row and kept in `cache` by
    its text, style and the options it is drawn with, so a frame where a spinner turned draws only the rows it is in.
    The segments are the whole table's: a single flexible column of an expanding grid is as wide as the table whatever
    its rows hold, and a grid draws each row on its own. That holds for this shape only: a second column, row_styles or
    a measured (not expanding) width would need rich's whole table again. It is never measured to size anything (the
    panel and with_bar give it their full width), so it has no __rich_measure__."""

    def __init__(self, rows: list, cache: "FrameCache", **column):
        self.rows, self.cache, self.column = rows, cache, column
        sigs = [(text_sig(t), st) for t, st in rows]
        self.sig = None if any(t is None for t, _ in sigs) else ("rows", tuple(sigs), tuple(sorted(column.items())))

    def __rich_console__(self, console, options):
        if not FRAME_CACHE_ON:   # the whole table, as rich draws it (the tests compare the two)
            t = Table.grid(expand=True, padding=(0, 1))
            t.add_column(**self.column)
            for text, style in self.rows:
                t.add_row(text, style=style)
            yield from console.render(t, options)
            return
        o = options
        okey = (o.size, o.legacy_windows, o.min_width, o.max_width, o.is_terminal, o.encoding, o.max_height, o.justify,
                o.overflow, o.no_wrap, o.highlight, o.markup, o.height)
        col = tuple(sorted(self.column.items()))
        cache = self.cache
        for text, style in self.rows:
            sig = text_sig(text)
            k = (sig, style, col, okey)
            got = cache.get(k) if sig is not None else None
            if got is None:
                t = Table.grid(expand=True, padding=(0, 1))
                t.add_column(**self.column)
                t.add_row(text, style=style)
                got = list(console.render(t, options))
                if sig is not None:
                    cache.put(k, got)
            yield from got


class Overlay:
    """`top` drawn centered over `base`, `width` × `height` cells (cut to the space there is): both are
    rendered to lines and the panel's rows are spliced in, so the screen behind stays visible around it.
    `at_top`: one row below the top edge instead of centered (the session list, over the session it previews)."""

    def __init__(self, base, top, width: int, height: int, at_top: bool = False):
        self.base, self.top, self.width, self.height, self.at_top = base, top, width, height, at_top

    def rows(self, console, options) -> list:
        """The frame's rows, exactly W wide and H high (render_rows takes them as they are)."""
        W = options.max_width
        H = options.height or console.height
        rows = render_rows(console, self.base, options.update(width=W, height=H))
        w, h = min(self.width, W), min(self.height, H)
        top = render_rows(console, self.top, options.update(width=w, height=h))
        x, y = (W - w) // 2, (min(1, H - h) if self.at_top else (H - h) // 2)
        out = []
        for i, row in enumerate(rows):
            if y <= i < y + h:
                left, _, right = Segment.divide(row, [x, x + w, W])
                row = [*left, *top[i - y], *right]
            out.append(row)
        return out

    def __rich_console__(self, console, options):
        for row in self.rows(console, options):
            yield from row
            yield Segment.line()


def render_rows(console, r, options) -> list:
    """console.render_lines(r, options): the rows of `r` cut and padded to the options' size; taken as they are
    from what draws exact rows itself (`rows()`: a cached panel, a tag on one, a FastLayout, an Overlay), which
    skips laying every segment out again at each level of nesting (the frame cache is off: always render_lines)."""
    if FRAME_CACHE_ON and isinstance(r, EXACT):   # not rich's Table: its .rows is data
        got = r.rows(console, options)
        if got is not None:
            return got
    return console.render_lines(r, options)


class FastLayout(Layout):
    """rich's Layout, its leaves drawn through render_rows: the same rows, without re-cutting rows that are exact."""

    def render(self, console, options):
        render_width = options.max_width
        render_height = options.height or console.height
        region_map = self._make_region_map(render_width, render_height)
        update_dimensions = options.update_dimensions
        render_map = {}
        for layout, region in region_map.items():
            if not layout.children:
                render_map[layout] = LayoutRender(region, render_rows(console, layout.renderable,
                                                                      update_dimensions(region.width, region.height)))
        return render_map

    def rows(self, console, options) -> list:
        """Layout.__rich_console__'s rows, without the newlines (exact: its regions tile its size)."""
        with self._lock:
            width = options.max_width or console.width
            height = options.height or console.height
            render_map = self.render(console, options.update_dimensions(width, height))
            self._render_map = render_map
            out: list[list] = [[] for _ in range(height)]
            for region, lines in render_map.values():
                _x, y, _w, h = region
                for row, line in zip(out[y:y + h], lines):
                    row.extend(line)
            return out


# ---------- windows: the MDI frame's drawing (the rules are spyrig.windows; the state is Dashboard's) ----------
def splice(rows: list, x: int, y: int, w: int, lines: list, W: int) -> None:
    """Put `lines` (each exactly w cells) into `rows` (each W cells) at column x, row y, cut at the right edge: the
    terminal may have shrunk since the frame was laid out."""
    if x >= W:
        return
    if x + w > W:
        w = W - x
        lines = [Segment.adjust_line_length(line, w) for line in lines]
    for i, line in enumerate(lines):
        if 0 <= y + i < len(rows):
            left, _, right = Segment.divide(rows[y + i], [x, x + w, W])
            rows[y + i] = [*left, *line, *right]


def put_over(rows: list, x: int, y: int, segs: list, lo: int, hi: int) -> None:
    """Draw one row's segments `segs` over rows[y] from column x, only within columns lo..hi (cut at either end). Each
    cell keeps the meta (the click target) of the cell it covers, so it is drawn only: a click on it reaches what is
    under it (a message, the Messages setting)."""
    if not 0 <= y < len(rows):
        return
    w = sum(cell_len(s.text) for s in segs if not s.control)
    a, b = max(x, lo), min(x + w, hi)
    if a >= b:
        return
    if a > x or b < x + w:
        segs = list(Segment.divide(segs, [a - x, b - x]))[1]
    W = sum(cell_len(s.text) for s in rows[y] if not s.control)
    if b > W:
        return
    left, under, right = Segment.divide(rows[y], [a, b, W])
    cuts, metas, at = [], [], 0
    for s in under:
        if s.control or not s.text:
            continue
        at += cell_len(s.text)
        cuts.append(at)
        metas.append(s.style.meta if s.style is not None and s.style._meta else None)
    if any(metas):   # (no click targets under it: the mouse is off, or a blank cell)
        out = []
        for piece, meta in zip(Segment.divide(segs, cuts), metas):
            out += [Segment(s.text, (s.style or Style()) + Style.from_meta(meta), s.control) for s in piece] if meta else piece
        segs = out
    rows[y] = [*left, *segs, *right]


class Workspace:
    """A view's windows, back to front, each drawn in its rect: `wins` is [((x, y, w, h), renderable)]. Cells no window
    covers are blank in `style`. `post(rows, console, W)` finishes the rows once every window is in (a window's title
    line, tails and junctions: shared borders), `under(rows, W)` draws on what is behind the last window (a dragged
    one's preview), `over(rows, W)` on everything. Windows that do not overlap (the layouts nobody touched, a window's
    cropped parts) are only put side by side."""

    def __init__(self, wins: list, style, under=None, over=None, post=None):
        self.wins, self.style, self.under, self.over, self.post = wins, style, under, over, post
        self.joints = frozenset()   # (x, y) where three or four lines meet: Frame blends their colors there
        self.focus = None           # the rect of the part with the keys (its border is the focus mark: never blended)
        self.comets: list = []      # [(rect, painter, shared, covers)]: the comets of the parts drawn (trace_comets)
        self.chars = frozenset()    # the characters that are a line's, for them (line_chars)

    def rows(self, console, options) -> list:
        W, H = options.max_width, options.height or console.height
        wins = [((max(0, x), max(0, y), min(w, W - max(0, x)), min(h, H - max(0, y))), r) for (x, y, w, h), r in self.wins]
        wins = [(b, r) for b, r in wins if b[2] > 0 and b[3] > 0]
        top = wins.pop() if self.under is not None and wins else None
        parts: list[list] = [[] for _ in range(H)]   # per row: (first cell, end, segments), none overlapping another
        drawn: list[tuple] = []
        for i, ((x, y, w, h), r) in enumerate(wins):
            if any(a <= x and b <= y and a + c >= x + w and b + d >= y + h for (a, b, c, d), _ in wins[i + 1:]):
                continue   # wholly behind another window
            lines = render_rows(console, r, options.update(width=w, height=h))
            cut = any(a < x + w and x < a + c and b < y + h and y < b + d for a, b, c, d in drawn)
            drawn.append((x, y, w, h))
            for row, line in zip(parts[y:y + h], lines):
                if cut:
                    keep = []
                    for a, b, segs in row:
                        if b <= x or a >= x + w:
                            keep.append((a, b, segs))
                            continue
                        left, _, right = Segment.divide(segs, [max(0, x - a), min(b, x + w) - a, b - a])
                        if a < x:
                            keep.append((a, x, left))
                        if b > x + w:
                            keep.append((x + w, b, right))
                    row[:] = keep
                row.append((x, x + w, line))
        st = console.get_style(self.style) if isinstance(self.style, str) else self.style
        out = []
        for row in parts:
            row.sort(key=lambda p: p[0])
            line, at = [], 0
            for a, b, segs in row:
                if a > at:
                    line.append(Segment(" " * (a - at), st))
                line.extend(segs)
                at = b
            if at < W:
                line.append(Segment(" " * (W - at), st))
            out.append(line)
        if self.post is not None:
            self.post(out, console, W)
        if self.comets:
            trace_comets(out, self.comets, W, self.chars, st.bgcolor)
        if self.under is not None:
            self.under(out, W)
        if top is not None:
            (x, y, w, h), r = top
            splice(out, x, y, w, render_rows(console, r, options.update(width=w, height=h)), W)
        if self.over is not None:
            self.over(out, W)
        return out

    def __rich_console__(self, console, options):
        for row in self.rows(console, options):
            yield from row
            yield Segment.line()


# ---------- shared borders (no double borders, one line between neighbors) ----------
# A window's parts are laid out by a shared-mode panes.Grid: their boxes overlap by the line they share. Each part is
# drawn whole and cropped of the line a neighbor draws (Crop), so the parts of a window tile and Workspace only puts them
# side by side; then the window's title line, the tails and the junctions (┬ ┴ ├ ┤ ┼, by panes.joints) go on.
def _joints_table(b: "box.Box") -> dict:
    """A box's glyphs by panes.glyph's names. rich's ASCII box has - and | for its dividers, so every junction is +."""
    if b.ascii:
        return {**dict.fromkeys(("top_left", "top_right", "bottom_left", "bottom_right"), "+"), "horizontal": "-",
                "vertical": "|", **dict.fromkeys(("top_divider", "bottom_divider", "row_left", "row_right", "row_cross"), "+")}
    return {"top_left": b.top_left, "top_right": b.top_right, "bottom_left": b.bottom_left, "bottom_right": b.bottom_right,
            "horizontal": b.top, "vertical": b.mid_left, "top_divider": b.top_divider, "bottom_divider": b.bottom_divider,
            "row_left": b.row_left, "row_right": b.row_right, "row_cross": b.row_cross}


# per box a theme draws (THEMES[...]["box"]): the icon set never changes the box, so paper with ascii icons is ROUNDED
JOINTS = {name: _joints_table(getattr(box, name)) for name in {t["box"] for t in THEMES.values()}}
DASH_LINES = "╌╎╍╏"   # dashed_box's lines (a part being moved), and "." ":" "+" under the ascii icon set
_LINE_SETS: dict = {}


def line_chars(name: str, plain: bool) -> frozenset:
    """The characters that are a line's (a cell a junction may be drawn on) for a box, dashed lines included; any other
    character on a line is text (a label, a tail) and stays."""
    got = _LINE_SETS.get((name, plain))
    if got is None:
        b = getattr(box, name)
        got = _LINE_SETS[(name, plain)] = frozenset(
            "".join(JOINTS[name].values()) + b.top_left + b.top + b.top_right + b.mid_left + b.mid_right + b.bottom_left
            + b.bottom + b.bottom_right + DASH_LINES + (".:+" if plain else ""))
    return got


def trace_comets(rows: list, comets: list, W: int, chars, plain_bg=None) -> None:
    """Each comet on what a neighbor draws of its border: the parts and the placed windows share their lines, drawn by
    one of the two, and the comet goes round the whole border all the same, over its lines and the text on them (a
    title, a label, a tail) as motion.paint lights a box's own. `comets`: [(rect, painter, shared, covers)]: the boxes
    a line may be shared with, and the ones in front, which hide it. The part paints the other lines itself; text it
    lit already stays as it is (motion.LIT). `chars`: the characters that are a line's."""
    for (x0, y0, w, h), paint, shared, covers in comets:
        cells, letters = paint(w, h)
        at: dict = {}   # row -> ({x: line style}, {x: letter})
        for k, got in enumerate((cells, letters)):
            for i, st in got.items():
                dy, dx = motion_fx.cell_at(i, w, h)
                x, y = x0 + dx, y0 + dy
                if not (0 <= y < len(rows) and 0 <= x < W) or any(panes.inside(r, x, y) for r in covers) \
                        or k == 0 and not any(panes.inside(r, x, y) for r in shared):
                    continue
                at.setdefault(y, ({}, {}))[k][x] = st
        for y, (lines, text) in at.items():
            if lines:   # (a button drawn with a line's character, the ASCII - and +, stays one)
                for x, (ch, st) in cells_at(rows[y], set(lines)).items():
                    if ch in "-+" and st is not None and st.meta.get("hit"):
                        lines[x] = x in text and motion_fx.lit_letter(st, text[x], plain_bg) or st
            rows[y] = motion_fx.paint_row(rows[y], lines, chars, text, plain_bg)


JOINED: dict = {}   # (boxes, box, plain) -> {row: {column: glyph}}: the junctions of a layout, worked out once


def join_cells(boxes: tuple, name: str, skip: tuple = ()) -> dict:
    """{y: {x: glyph}} where three or four lines meet among these boxes (panes.joints), in this box's glyphs; none on a
    cell inside a rect of `skip` (a window in front). A corner or a straight line is drawn right by the box it belongs
    to, so only tees and crossings change. Cached by layout: rects do not move between animation frames."""
    key = (boxes, name, skip)
    got = JOINED.get(key)
    if got is None:
        table, got = JOINTS[name], {}
        for (x, y), m in panes.joints(boxes).items():
            if bin(m).count("1") >= 3 and not any(panes.inside(r, x, y) for r in skip):
                got.setdefault(y, {})[x] = panes.glyph(m, table)
        if len(JOINED) >= 256:
            JOINED.clear()
        JOINED[key] = got
    return got


def recell(row: list, edits: dict, lines: frozenset, plain: bool = False) -> list:
    """`row` with some line cells changed in one pass, no Segment.divide: edits {x: (glyph or None, style or None)}.
    A cell holding anything but a line character (a label's or a tail's letter) keeps it, and so does a - or + that is
    a button (ascii draws its lines with the same characters). `plain` (the ascii icon
    set): a junction on a dotted line (a part being moved, whose corners are +) is a + too."""
    xs = sorted(edits)
    out, at, k, n = [], 0, 0, len(xs)
    for i, seg in enumerate(row):
        if k >= n:
            out.extend(row[i:])
            break
        if seg.control:
            out.append(seg)
            continue
        text = seg.text
        w = cell_len(text)
        if xs[k] >= at + w:
            out.append(seg)
            at += w
            continue
        piece, start, pos = [], 0, at
        for j, ch in enumerate(text):
            cw = 1 if len(text) == w else cell_len(ch)
            got = edits.get(pos) if cw == 1 and ch in lines else None
            if got is not None and ch in "-+" and seg.style and (seg.style.meta.get("hit") or ("",))[0] in ("pmin", "pmax", "pane"):
                got = None
            if got is not None:
                if j > start:
                    piece.append(Segment(text[start:j], seg.style))
                g = got[0] if got[0] is None or not plain or ch not in ".:+" else "+"
                piece.append(Segment(g or ch, got[1] if got[1] is not None else seg.style))
                start = j + 1
            pos += cw
        if start == 0:
            out.append(seg)
        else:
            out.extend(piece)
            if start < len(text):
                out.append(Segment(text[start:], seg.style))
        at += w
        while k < n and xs[k] < at:
            k += 1
    return out


def row_cells(row: list) -> str:
    """A row's characters, one per cell (a wide character's second cell is a space)."""
    out = []
    for seg in row:
        if not seg.control:
            t = seg.text
            out.append(t if len(t) == cell_len(t) else "".join(ch + " " * (cell_len(ch) - 1) for ch in t))
    return "".join(out)


def cell_styles(row: list, x0: int = 0, x1: int | None = None) -> dict:
    """{x: style} of a row's cells from x0 to x1."""
    out, at = {}, 0
    for seg in row:
        if seg.control:
            continue
        w = cell_len(seg.text)
        for x in range(max(at, x0), min(at + w, x1 if x1 is not None else at + w)):
            out[x] = seg.style
        at += w
    return out


RUNS: dict = {}   # (Text signature, cells) -> its segments: a title line's or a tail's text, drawn once while unchanged


def run_segments(console, t: Text) -> list:
    """A one-row Text's segments, its own style applied (Text.render leaves a Text with no spans unstyled)."""
    sig = text_sig(t)
    got = RUNS.get(sig) if FRAME_CACHE_ON and sig is not None else None
    if got is None:
        got = list(t.render(console)) if t._spans else [Segment(t.plain, console.get_style(t.style, default=Style.null()))]
        if FRAME_CACHE_ON and sig is not None:
            if len(RUNS) >= 512:
                RUNS.clear()
            RUNS[sig] = got
    return got


def put_runs(row: list, runs: list, W: int) -> list:
    """`row` with text put in at its cells: runs [(x, segments, cells)], sorted and apart; one divide for the row."""
    cuts = [c for x, _s, n in runs for c in (x, x + n)]
    pieces = list(Segment.divide(row, cuts + [W]))
    out = list(pieces[0])
    for i, (_x, segs, _n) in enumerate(runs):
        out += segs
        out += pieces[2 * i + 2]
    return out


CROPPED: dict = {}   # id of a part's row as drawn -> (that row, what was put on it, the row shown, its junctions, cut,
CROPPED_MAX = 4096   # marks): rows are never changed in place once drawn (the frame cache relies on it), so an unchanged
#                      part costs nothing
STYLED: dict = {}    # id of the focused part's row -> (the row, {x: style}): its line styles, read once per row


def crop_layout(joins: dict, marks: dict, tails, fw: int = 0) -> tuple:
    """What a Crop works out from its layout alone: ((the rows of the part with the keys its focus marks read, {row:
    those that row reads}, {read row: the rows that read it}, the rows whose marks all read that part's right column
    (fw: its width), the rows of that part read only there), the rows with junctions, marks or tails on them)."""
    by: dict = {}
    for i, m in marks.items():
        for _x, fy, _fx in m:
            by.setdefault(fy, set()).add(i)
    edge = frozenset(i for i, m in marks.items() if fw and all(fx == fw - 1 for _x, _fy, fx in m))
    return ((tuple(sorted(by)), {i: tuple(sorted({fy for _x, fy, _fx in m})) for i, m in marks.items()}, by, edge,
             frozenset(fy for fy, rs in by.items() if rs <= edge)),
            frozenset(joins) | frozenset(marks) | frozenset(tails))


def last_cell(row: list):
    """A row's last segment, the one holding its last cell (a panel's right line)."""
    return row[-1] if row and not row[-1].control else next((seg for seg in reversed(row) if not seg.control), None)


def cut_last(line: list) -> list:
    """A row less its last cell (the line a neighbor draws): the last segment's last character dropped, without a
    divide when that character is one cell wide (a panel's border glyph always is)."""
    k = len(line) - 1
    while k >= 0 and line[k].control:
        k -= 1
    if k >= 0:
        seg = line[k]
        t = seg.text
        if len(t) == 1 and k == len(line) - 1 and cell_len(t) == 1:   # a border glyph alone, last: the usual row
            return line[:k]
        if t and cell_len(t[-1]) == 1:
            return line[:k] + ([Segment(t[:-1], seg.style)] if len(t) > 1 else []) + line[k + 1:]
    w = Segment.get_line_length(line)
    return list(next(iter(Segment.divide(line, [w - 1, w]))))


def cell_style(row: list, x: int, w: int):
    """The style of cell x of a row w cells wide: its last cell from its last segment (a part's right line, one cell
    per row of it), any other from the whole row's styles, worked out once per row."""
    if x == w - 1:
        return next((seg.style for seg in reversed(row) if not seg.control), None)
    return line_styles(row).get(x)


def line_styles(row: list) -> dict:
    got = STYLED.get(id(row))
    if got is None or got[0] is not row:
        if len(STYLED) >= 1024:
            STYLED.clear()
        got = STYLED[id(row)] = (row, cell_styles(row))
    return got[1]


class Fixed:
    """A renderable whose rows are drawn once and kept, by size (a line of a window that never changes: the grid's line
    under the title line): the same row objects every frame, so what is drawn over them can be kept too."""

    def __init__(self, renderable):
        self.renderable, self.got = renderable, None

    def rows(self, console, options) -> list:
        size = (options.max_width, options.height)
        if self.got is None or self.got[0] != size:
            self.got = (size, console.render_lines(self.renderable, options))
        return self.got[1]

    def __rich_console__(self, console, options):
        yield self.renderable


class Crop:
    """A part of a window drawn whole (its four lines) and shown less the line a neighbor draws: its right column
    (`right`), its bottom row (`bottom`). Then, on its own cells (shared borders): `joins` {row: {x:
    glyph}}, the junctions on its lines; `marks` {row: [(x, focused row, focused x)]}, its cells on the line the part
    with the keys shares with it, in that part's style (`focus`, the Crop of that part, drawn first); `tails` [(row,
    first x, end x, Text, fit, style)], an upper part's bottom text right in its span on this part's top line, a label
    winning. A row is put together once and reused while the part draws the same row (CROPPED). `memo`: a one-item list
    the caller keeps for this part while its layout stays (shared_window's scaffold), holding last frame's rows: a part
    whose rows are all the same objects as last frame shows the same rows, with no work per row. `full`: its rows as
    drawn whole, after rows()."""

    def __init__(self, renderable, right: int, bottom: int, joins: dict | None = None, marks: dict | None = None,
                 focus: "Crop | None" = None, tails: list | None = None, lines: frozenset = frozenset(),
                 flat: frozenset = frozenset(), plain: bool = False, memo: list | None = None, layout: tuple | None = None):
        self.renderable, self.right, self.bottom, self.full, self.width = renderable, right, bottom, None, 0
        self.joins, self.marks, self.focus, self.lines, self.flat, self.plain = joins or {}, marks or {}, focus, lines, flat, plain
        self.memo, self.tails = memo, {}
        for t in tails or ():
            self.tails.setdefault(t[0], []).append(t)
        # (what the marks read, the rows with anything on them besides the right cut): worked out once per layout by
        # the caller (crop_layout), else here
        self.layout = layout if layout is not None else crop_layout(self.joins, self.marks, self.tails)

    def rows(self, console, options) -> list:
        w, h = options.max_width + self.right, (options.height or console.height) + self.bottom
        full = self.full = render_rows(console, self.renderable, options.update(width=w, height=h))
        self.width = w
        n = len(full) - self.bottom if self.bottom else len(full)
        fo = self.focus.full if self.focus is not None else None
        fw = self.focus.width if fo is not None else 0
        right, joins_, tails_ = self.right, self.joins, self.tails
        (fys, row_fys, readers, edge, edge_fy), special = self.layout
        marks_ = self.marks if fo is not None else {}
        if fo is None:
            fys = ()
        # the focused part's rows the marks read, the tails' texts: with the same rows drawn, the same rows shown
        reads = tuple(fo[fy] for fy in fys if fy < len(fo)) if fys else ()
        said = tuple((text_sig(t[3]), t[1], t[2], t[5]) for ts in tails_.values() for t in ts) if tails_ else ()
        memo = self.memo if FRAME_CACHE_ON else None
        last = memo[0] if memo is not None else None
        # last frame's rows of this part (put together the same way: the memo is its layout's): a row drawn as the
        # same object again shows as it did, with no work (an animating part changes a few rows a frame; the 1.3 bench
        # gate)
        if last is not None and len(last[0]) != len(full):
            last = None
        same_reads = last is not None and len(last[2]) == len(reads) and all(map(is_, last[2], reads))
        same_said = last is not None and last[1] == said
        if same_reads and same_said and all(map(is_, last[0], full)):
            return last[3]
        # the last cells of the focused rows read only there (its right line), to tell a row repainted elsewhere (a
        # comet on its left line) from one whose right cell changed
        lcs = last[4] if last is not None and len(last[2]) == len(reads) else \
            {fy: last_cell(fo[fy]) for fy in edge_fy if fy < len(fo)} if fo is not None else {}
        if last is not None:   # only the rows drawn anew, and those whose marks or tails changed (found in C)
            out = list(last[3])
            todo = list(compress(range(n), map(is_not, full, last[0])))
            if not (same_reads and same_said):
                more = set(todo)
                if not same_reads:   # the rows whose marks read a focused row drawn anew
                    if len(last[2]) == len(reads):
                        for fy, row in compress(zip(fys, reads), map(is_not, reads, last[2])):
                            if fy in edge_fy:
                                lc = last_cell(row)
                                if lc == lcs.get(fy):
                                    continue
                                lcs[fy] = lc
                            more.update(readers[fy])
                    else:
                        more.update(marks_)
                if not same_said:
                    more.update(tails_)
                todo = sorted(i for i in more if i < n)
        else:
            out, todo = [None] * n, range(n)
        for i in todo:
            line = full[i]
            if i not in special:   # only its right column off
                out[i] = cut_last(line) if right else line
                continue
            joins, marks, tails = joins_.get(i), marks_.get(i), tails_.get(i)
            if not (joins or marks or tails):
                out[i] = cut_last(line) if right else line
                continue
            # what goes on the row besides its own cells: the focused part's rows its marks read (equal rows give
            # equal styles: a moving comet repaints them on every frame, mostly to the same cells, and comparing the
            # rows costs less than reading their styles), or only their last cells when the marks read nothing else
            # (the focused part's right line: one compare a row), the tails' texts
            extra = (tuple(last_cell(fo[fy]) if i in edge else fo[fy] for fy in row_fys[i] if fy < len(fo)) if marks else (),
                     tuple((text_sig(t[3]), t[1], t[2], t[5]) for t in tails) if tails else ())
            # the same row object can be drawn in another place with other junctions and marks (a box moved to another
            # column at the same size: its panel's rows come from the frame cache), so they and the cut are in the key
            k = id(line)
            got = CROPPED.get(k) if FRAME_CACHE_ON else None
            if got is not None and got[0] is line and got[1] == extra and got[3] == joins and got[4] == right and got[5] == marks:
                out[i] = got[2]
                continue
            row = cut_last(line) if right else line
            edits: dict = {}
            for x, g in (joins or {}).items():
                edits[x] = (g, None)
            for x, fy, fx in marks or ():
                st = cell_style(fo[fy], fx, fw) if fy < len(fo) else None
                if st is not None:
                    edits[x] = (edits.get(x, (None, None))[0], st)
            if edits:
                row = recell(row, edits, self.lines, self.plain)
            if tails:
                row = self.put_tails(row, tails, console, w - self.right)
            if FRAME_CACHE_ON and all(sig[0] is not None for sig in extra[1]):
                if len(CROPPED) >= CROPPED_MAX:
                    CROPPED.clear()
                CROPPED[k] = (line, extra, row, joins, right, marks)
            out[i] = row
        if memo is not None and all(sig[0] is not None for sig in said):
            memo[0] = (full, said, reads, out, lcs)
        return out

    def put_tails(self, row: list, tails: list, console, W: int) -> list:
        """Each tail right-aligned before `end` (its text, its pad, then a line cell and the junction or corner), in
        the room the line leaves there: a label, a gauge or a junction ends it; refitted by its footer's ladder, else
        left out whole."""
        chars, put = row_cells(row), []
        for _y, x0, end, text, fit, bs in tails:
            end = min(end, W)
            room = 0
            while end - room - 1 > x0 + 1 and chars[end - room - 1] in self.flat:
                room += 1
            room -= 2   # a line cell stays between it and what is before it, and the pad after it
            if not isinstance(text, Text):
                continue
            t = text if text.cell_len <= room else fit(room) if fit is not None and room > 2 else None
            if t is None or not 0 < t.cell_len <= room:
                continue
            t = Text.assemble(t, " ")
            t.stylize_before(bs)
            put.append((end - t.cell_len, run_segments(console, t), t.cell_len))
        return put_runs(row, sorted(put, key=lambda v: v[0]), W) if put else row

    def __rich_console__(self, console, options):
        for row in self.rows(console, options):
            yield from row
            yield Segment.line()


class Frame:
    """The app's frame, filling the terminal: the top of a panel (the title bar, the menu bar and the rows under it), the
    workspace across the full width, and the bottom of a panel (the window list, the keys, the state on the bottom
    border). `head` / `foot`: rows between their borders. The frame's side lines run its whole height, beside the
    workspace too: the workspace's first and last columns are the frame's,
    and a window's line that reaches one meets it there (├ ┤), so the frame and the windows share their lines (owner
    "SHARED BORDERS"). `edges`: (the theme's box name, the frame's border style, the base style, the whole
    frame's border painters, the ascii icon set, blend the joints' colors: a theme with colors of its own, color on).
    `marks`: [(x, y, Text, lo, hi)] drawn over the frame under the open menus, only within columns lo..hi, each cell
    keeping the click of the cell it covers (a message: Dashboard.message_marks)."""

    def __init__(self, top, body, bottom, head: int, foot: int, drops=(), edges=None, marks=()):
        self.top, self.body, self.bottom, self.head, self.foot, self.drops = top, body, bottom, head, foot, drops
        self.edges, self.marks = edges, marks

    def rows(self, console, options) -> list:
        W, H = options.max_width, options.height or console.height
        room = max(0, H - self.head - self.foot - 2)
        top = render_rows(console, self.top, options.update(width=W, height=self.head + 2))[:-1]
        body = render_rows(console, self.body, options.update(width=W, height=room)) if room else []
        tees: list = []
        if self.edges is not None and W >= 4:
            tees = self.side_lines(console, body, W, H)
        bottom = render_rows(console, self.bottom, options.update(width=W, height=self.foot + 2))[1:]
        out = [*top, *body, *bottom][:H]
        if self.edges is not None and self.edges[5]:
            y0 = self.head + 1
            pts = {(x, y + y0) for x, y in getattr(self.body, "joints", ())}
            f = getattr(self.body, "focus", None)
            blend_joints(out, pts.union(tees), self.edges[0], self.edges[4], console.get_style(self.edges[2]).bgcolor,
                         (f[0], f[1] + y0, f[2], f[3]) if f else None)
        for x, y, t, lo, hi in self.marks:   # a message: over the frame, never over an open menu, never a click target
            base = console.get_style(t.style) if t.style else None   # (Text.render leaves its own style out)
            put_over(out, x, y, list(Segment.apply_style(t.render(console), base)), lo, hi)
        for x, y, row in self.drops:   # the open menus, over everything: [(x, y, Text)]
            splice(out, x, y, row.cell_len, [list(row.render(console))], W)
        return out

    def side_lines(self, console, body: list, W: int, H: int) -> list:
        """The frame's side lines over the workspace's rows `body`, in place: on its first column ├ where a window's
        line goes on to the right from it (its top or bottom line, a seam), else │, whatever was there; on its last
        column ┤ or │ the same way. A window's line there keeps its style (the part with the keys lights its whole perimeter);
        a cell that held no line takes the frame's border colors (its gradient at that row). Any click on it is kept."""
        name, border, base, paints, plain, _blend = self.edges
        tees = []
        t = JOINTS[name]
        lines = line_chars(name, plain)
        to_left, to_right = side_sets(name)
        ascii_ = t["vertical"] == "|"   # (only that box's comet is drawn in = and #: anywhere else they are text)
        st = console.get_style(base) + console.get_style(border)
        whole: dict = {}
        for f in paints:
            got = f(W, H)
            whole.update(got[0] if isinstance(got, tuple) else got)
        for i, row in enumerate(body):
            at = self.head + 1 + i
            ls, rs = whole.get(2 * W + (H - 2) + (H - 2 - at)), whole.get(W + at - 1)
            ls, rs = (ls[0] if isinstance(ls, tuple) else ls), (rs[0] if isinstance(rs, tuple) else rs)
            ls, rs = (st + ls if ls is not None else st), (st + rs if rs is not None else st)
            # a row's ends are the same from frame to frame: its first two and last two segments, edited, are kept
            ok = len(row) >= 4 and all(x.text and not x.control for x in (row[0], row[1], row[-2], row[-1]))
            key = (row[0], row[1], row[-2], row[-1], ls, rs, name, plain) if ok else None
            got = SIDE_ROWS.get(key) if ok else None
            if got is not None:
                tees += [(x, at) for x, on in ((0, got[2][0]), (W - 1, got[2][1])) if on]
            else:
                (c0, c1), (c2, c3) = edge_cells(row[:2] if ok else row)[0], edge_cells(row[-2:] if ok else row)[1]
                # (the comet's head passing there: the same line, drawn heavier, and it stays so)
                h0, h3 = c0 in HEAVY_LINES and (ascii_ or c0 not in "=#"), c3 in HEAVY_LINES and (ascii_ or c3 not in "=#")
                c0, c3 = lighter(c0, name) if h0 else c0, lighter(c3, name) if h3 else c3
                # the window's own cell there says whether a line goes on into the workspace: a corner, a tee or a
                # line across (its seams already end on its side in a tee); a line down, text or nothing: no
                left = t["row_left"] if c0 in to_right else t["vertical"]
                right = t["row_right"] if c3 in to_left else t["vertical"]
                left, right = motion_fx.HEAVY.get(left, left) if h0 else left, motion_fx.HEAVY.get(right, right) if h3 else right
                sides = (c0 in to_right, c3 in to_left)   # (kept as sides: the same row ends come at any width)
                tees += [(x, at) for x, on in ((0, sides[0]), (W - 1, sides[1])) if on]
                if not ok:
                    body[i] = set_right(set_left(row, left, None if c0 in lines else ls), W, right,
                                        None if c3 in lines else rs)
                    continue
                got = (set_left(row[:2], left, None if c0 in lines else ls),
                       set_right(row[-2:], 2, right, None if c3 in lines else rs), sides)
                if len(SIDE_ROWS) >= 512:
                    SIDE_ROWS.clear()
                SIDE_ROWS[key] = got
            body[i] = got[0] + row[2:-2] + got[1]
        return tees

    def __rich_console__(self, console, options):
        for row in self.rows(console, options):
            yield from row
            yield Segment.line()


HEAVY_LINES = frozenset(motion_fx.HEAVY.values())   # the comet's head draws a line heavier


def lighter(ch: str, name: str) -> str:
    """The line of the box `name` that the comet's head draws as `ch`."""
    t = JOINTS[name]   # (the ASCII box's | and + are both drawn as #: a line down, the usual one at a side)
    return next((c for c in (t["vertical"], t["horizontal"], *t.values()) if motion_fx.HEAVY.get(c) == ch), ch)


SIDE_SETS: dict = {}
SIDE_ROWS: dict = {}   # a row's first two and last two segments with the frame's sides drawn -> (its new head, tail,
                       # (a tee at the left, at the right))


def side_sets(name: str) -> tuple:
    """For a box: (the characters with a line going left from them, those with one going right), dashed and ASCII
    lines included."""
    got = SIDE_SETS.get(name)
    if got is None:
        t, b, ends = JOINTS[name], getattr(box, name), "╌╍-.+"   # (dashed: a part being moved; ASCII's lines)
        both = t["horizontal"] + t["top_divider"] + t["bottom_divider"] + t["row_cross"] + b.top + b.bottom + ends
        got = SIDE_SETS[name] = (frozenset(both + t["top_right"] + t["bottom_right"] + t["row_right"]),
                                 frozenset(both + t["top_left"] + t["bottom_left"] + t["row_left"]))
    return got


BLEND_STYLES: dict = {}   # (a cell's style, its color, the mix, its weight) -> its new style (None: unchanged)
BLEND_NEED: dict = {}     # joints -> {row: the cells read there}
BLEND_CELLS: dict = {}    # (a row, the cells read) -> {x: (character, style)}
BLEND_ROWS: dict = {}     # (a row, its changes) -> the row changed
BLEND_FRAMES: dict = {}   # (joints, box, rows read) -> ((row, changed row), ...)
BLEND_DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def cells_at(row: list, xs: set) -> dict:
    """{x: (character, style)} of a row's cells at `xs` (a wide character: its first cell): one walk over the
    segments, indexing into each (a segment of narrow characters only: straight to the cell)."""
    out, at = {}, 0
    want = sorted(xs)
    k, n_ = 0, len(want)
    for seg in row:
        if k >= n_:
            break
        if seg.control:
            continue
        text = seg.text
        n = cell_len(text)
        end = at + n
        while k < n_ and want[k] < at:
            k += 1
        if k < n_ and want[k] < end:
            if n == len(text):
                while k < n_ and want[k] < end:
                    out[want[k]] = (text[want[k] - at], seg.style)
                    k += 1
            else:
                pos = at
                for ch in text:
                    if k < n_ and pos == want[k]:
                        out[pos] = (ch, seg.style)
                        k += 1
                    pos += cell_len(ch)
                    while k < n_ and want[k] < pos:
                        k += 1
        at = end
    return out


def blend_joints(out: list, pts, name: str, plain: bool, bg=None, focus=None) -> None:
    """At each joint (x, y) of the screen's rows `out`, in place: the joint takes the even mix of the colors of the
    line cells next to it (its arms, as drawn: gradient, comet and sweep included), and on each arm the cell 1 away
    goes 2/3 of the way from its own color to that mix, the cell 2 away 1/3, so the lines run into each other. Only
    line cells in an RGB color change (a label beside a joint, reverse video, a background other than the frame's
    `bg`: never). The border of the part with the keys (`focus`, its rect) is its focus mark, lit whole: its cells
    keep their colors, and a joint on it takes the color of that border there, the other lines blending toward it.
    Cached three ways, since rows mostly repeat from frame to frame (a moving comet changes a few):
    the whole blend by the rows it reads, each row's cells read, each row's cells changed."""
    if not pts:
        return
    pts = frozenset(pts)
    lines = line_chars(name, plain) | HEAVY_LINES
    need = BLEND_NEED.get(pts)
    if need is None:
        nd: dict = {}
        for x, y in pts:
            nd.setdefault(y, set()).add(x)
            for dx, dy in BLEND_DIRS:
                for k in (1, 2):
                    nd.setdefault(y + dy * k, set()).add(x + dx * k)
        need = {y: frozenset(xs) for y, xs in nd.items()}
        if len(BLEND_NEED) >= 64:
            BLEND_NEED.clear()
        BLEND_NEED[pts] = need
    H = len(out)
    keys = {y: tuple(out[y]) for y in need if 0 <= y < H}
    fk = (pts, name, plain, bg, focus, tuple(keys.values()))
    got = BLEND_FRAMES.get(fk)
    if got is not None:
        for y, row in got:
            out[y] = row
        return
    info = {}
    for y, rk in keys.items():
        ck = (rk, need[y])
        c = BLEND_CELLS.get(ck)
        if c is None:
            if len(BLEND_CELLS) >= 2048:
                BLEND_CELLS.clear()
            c = BLEND_CELLS[ck] = cells_at(out[y], need[y])
        info[y] = c

    def rgb(x, y):
        c = info.get(y, {}).get(x)
        if c is None or c[0] not in lines:
            return None
        st = c[1]
        if st is None or st.reverse or st.bgcolor != bg or st.color is None or st.color.triplet is None:
            return None
        return tuple(st.color.triplet)
    if focus is not None:
        fx, fy, fw, fh = focus
        on_focus = lambda x, y: (fx <= x < fx + fw and fy <= y < fy + fh
                                 and (x in (fx, fx + fw - 1) or y in (fy, fy + fh - 1)))
    else:
        on_focus = lambda x, y: False
    edits: dict = {}
    for x, y in pts:
        if rgb(x, y) is None:
            continue
        arms = [(dx, dy, c) for dx, dy in BLEND_DIRS if (c := rgb(x + dx, y + dy)) is not None]
        if len(arms) < 2 or len({c for _dx, _dy, c in arms}) == 1:
            continue                                   # one line, or lines of one color: nothing to blend
        lit = [c for dx, dy, c in arms if on_focus(x + dx, y + dy)] if on_focus(x, y) else []
        pool = lit or [c for _dx, _dy, c in arms]      # (on the focus mark: its color is the joint's)
        n = len(pool)
        mid = tuple(round(sum(c[i] for c in pool) / n) for i in range(3))
        if not lit:
            edits[(x, y)] = (1.0, mid)
        for dx, dy, _c in arms:
            for k, w in ((1, 2 / 3), (2, 1 / 3)):
                at = (x + dx * k, y + dy * k)
                if at in pts or rgb(*at) is None:
                    break                              # (another joint, or the line ends)
                if on_focus(*at):
                    continue                           # the focus mark keeps its light
                if edits.get(at, (0.0,))[0] < w:
                    edits[at] = (w, mid)
    rows: dict = {}
    for (x, y), (w, mid) in edits.items():
        own = rgb(x, y)
        st = info[y][x][1]
        k = (st, own, mid, w)
        got = BLEND_STYLES.get(k)
        if got is None:
            new = motion_fx.mix(own, mid, w)
            if len(BLEND_STYLES) >= 4096:
                BLEND_STYLES.clear()
            got = BLEND_STYLES[k] = None if new == own else st + Style(color=Color.from_rgb(*new))
        if got is not None:
            rows.setdefault(y, {})[x] = (None, got)
    done = []
    for y, ed in rows.items():
        rk = (keys[y], tuple(sorted(ed.items(), key=lambda e: e[0])))
        new = BLEND_ROWS.get(rk)
        if new is None:
            if len(BLEND_ROWS) >= 1024:
                BLEND_ROWS.clear()
            new = BLEND_ROWS[rk] = recell(out[y], ed, lines)
        out[y] = new
        done.append((y, new))
    if len(BLEND_FRAMES) >= 64:
        BLEND_FRAMES.clear()
    BLEND_FRAMES[fk] = tuple(done)


def edge_cells(row: list) -> tuple:
    """A row's first two and last two cells' characters ((first, second), (second last, last)); a wide character's
    second cell is a space."""
    head, tail = [], []
    for seg in row:
        if seg.control:
            continue
        for ch in seg.text:
            head.append(ch)
            if cell_len(ch) == 2:
                head.append(" ")
            if len(head) >= 2:
                break
        if len(head) >= 2:
            break
    for seg in reversed(row):
        if seg.control:
            continue
        for ch in reversed(seg.text):
            if cell_len(ch) == 2:
                tail.append(" ")
            tail.append(ch)
            if len(tail) >= 2:
                break
        if len(tail) >= 2:
            break
    head, tail = (head + [" ", " "])[:2], (tail + [" ", " "])[:2]
    return (head[0], head[1]), (tail[1], tail[0])


def _keep_meta(style, old) -> Style:
    """`style` with the click (meta) of the cell it replaces."""
    return style + Style.from_meta(old.meta) if old is not None and old.meta else style


def set_left(row: list, left: str, ls) -> list:
    """`row` with its first cell `left` in style `ls` (None: the cell's own), whatever it held; a wide character cut
    keeps its other cell as a space. Only the first segment with text is split."""
    a = next((k for k, seg in enumerate(row) if seg.text and not seg.control), None)
    if a is None:
        return list(row)
    text, style = row[a].text, row[a].style
    rest = (" " if cell_len(text[0]) == 2 else "") + text[1:]
    head = [Segment(left, style if ls is None else _keep_meta(ls, style))]
    if rest:
        head.append(Segment(rest, style))
    return row[:a] + head + row[a + 1:]


def set_right(row: list, W: int, right: str, rs) -> list:
    """`row` with its last cell `right` in style `rs` (None: the cell's own), the same way; nothing below 2 cells."""
    z = next((k for k in range(len(row) - 1, -1, -1) if row[k].text and not row[k].control), None)
    if z is None or W < 2:
        return list(row)
    text, style = row[z].text, row[z].style
    rest = text[:-1] + (" " if cell_len(text[-1]) == 2 else "")
    tail = ([Segment(rest, style)] if rest else []) + [Segment(right, style if rs is None else _keep_meta(rs, style))]
    return row[:z] + tail + row[z + 1:]


PARTS: dict = {}   # (part_painter key, size) -> (the whole frame's cells, the part's): reused while the whole frame's
# cells are the very same dict (gradient_cells is cached, so a static gradient's are); off with FRAME_CACHE_ON


def part_painter(paint, y0: int, H: int):
    """A border painter for a panel that shows rows y0.. of a taller frame's border (its top or its bottom): the
    colors the whole frame, H rows high, has there (worked out once while the whole frame's cells are the same: a
    gradient's are cached, so the part is too and motion_fx.paint looks its rows up)."""
    def part(w, h):
        whole = paint(w, H)
        got = PARTS.get((part.key, w, h)) if FRAME_CACHE_ON else None
        if got is not None and got[0] is whole:
            return got[1]
        out = {}
        for i in range(motion_fx.perimeter(w, h)):
            y, x = motion_fx.cell_at(i, w, h)
            at = y + y0
            j = x if at == 0 else w + (H - 2) + (w - 1 - x) if at == H - 1 else w + at - 1 if x == w - 1 else \
                2 * w + (H - 2) + (H - 2 - at) if x == 0 else None   # None: its own hidden border row
            if j in whole:
                out[i] = whole[j]
        if FRAME_CACHE_ON:
            if len(PARTS) >= 64:
                PARTS.clear()
            PARTS[(part.key, w, h)] = (whole, out)
        return out
    part.key = (*paint.key, y0, H)
    return part


DASHES: dict = {}   # (box, plain) -> its dashed form (the theme's boxes are rich's constants)


def dashed_box(b: "box.Box", plain: bool) -> "box.Box":
    """A box with its straight lines dashed (a window being moved or resized): told by its glyphs, so it shows in every
    theme. `plain`: the ASCII icon set, whose lines are dotted."""
    got = DASHES.get((id(b), plain))
    if got is None:
        heavy = b.top in "━═"
        if plain or b.ascii:
            tl, h, v, tr, bl, br = "+.:+++"
        else:
            tl, h, v, tr, bl, br = b.top_left, "╍" if heavy else "╌", "╏" if heavy else "╎", b.top_right, b.bottom_left, b.bottom_right
        mid, div = f"{v} {v}{v}", f"{v}{h}{h}{v}"
        got = box.Box("\n".join([f"{tl}{h}{h}{tr}", mid, div, mid, div, div, mid, f"{bl}{h}{h}{br}"]) + "\n", ascii=plain or b.ascii)
        DASHES[(id(b), plain)] = got
    return got


TAGGED: dict = {}   # (tag style, id of a row) -> (the row, the row tagged): a cached panel's rows are the same lists
TAGGED_MAX = 4096   # frame after frame (FrameCache), so tagging one again is a lookup; the row is held, so its id stays its own


class Tag:
    """Draw `renderable` with `meta` on every cell (Style meta, invisible on screen), under any meta the cells carry
    themselves: an inner tag (a row, a close mark) wins over an outer one (the box, the overlay) for the same key."""

    def __init__(self, renderable, **meta):
        self.renderable, self.style = renderable, Style(meta=meta)

    def rows(self, console, options) -> list | None:
        """Exact rows when what it tags draws exact rows (render_rows), else None: cut and padded by render_lines,
        whose padding carries no tag."""
        r = self.renderable
        got = r.rows(console, options) if FRAME_CACHE_ON and isinstance(r, EXACT) else None
        if got is None:
            return None
        style, memo, out = self.style, TAGGED, []
        for line in got:   # rows are never changed in place once drawn (the frame cache relies on it too)
            k = (style, id(line))
            hit = memo.get(k)
            if hit is None or hit[0] is not line:
                if len(memo) >= TAGGED_MAX:
                    memo.clear()
                hit = memo[k] = (line, list(Segment.apply_style(line, style)))
            out.append(hit[1])
        return out

    def __rich_console__(self, console, options):
        yield from Segment.apply_style(console.render(self.renderable, options), self.style)


EXACT = (GaugePanel, Overlay, FastLayout, Tag, Workspace, Frame, Crop, Fixed)   # what draws exact rows itself (render_rows)


def exact_frame(console, r, options) -> list | None:
    """A whole frame's rows taken from what draws exact rows (render_rows) when they are what render_lines would make
    of them: as many rows as the height, each exactly the width, no line break inside a segment; else None (then
    render_lines lays the frame out). Skips flattening the frame to segments and cutting it into rows again."""
    if not FRAME_CACHE_ON or not isinstance(r, EXACT):
        return None
    rows = r.rows(console, options)
    W, H = options.max_width, options.height
    if rows is None or len(rows) != H:
        return None
    for row in rows:
        n = 0
        for seg in row:
            if not seg.control:
                if "\n" in seg.text:
                    return None
                n += cell_len(seg.text)
        if n != W:
            return None
    return [row[:] for row in rows]   # copies: the frame cache's rows stay as they are


class Lines:
    """Rendered rows (lists of segments) drawn as they are: the scrolled slice of the help screen. `sig` says which rows
    they are (body_sig), so the panel holding them is drawn from the frame cache while they are the same."""

    def __init__(self, lines: list, sig: tuple | None = None):
        self.lines, self.sig = lines, sig

    def __rich_console__(self, console, options):
        for line in self.lines:
            yield from line
            yield Segment.line()
