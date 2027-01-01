"""The list and pane conventions: moves (list_step, grouped_*, scroll_*), footers and key hints, finds (find_*, Search,
mark_matches) and scroll bars."""
from __future__ import annotations

import math, re
from functools import lru_cache
from rich.table import Table
from rich.style import Style
from rich.text import Text
from rich.cells import cell_len
from spyrig.theme import icon
from spyrig.render import body_sig, FRAME_CACHE_ON
from spyrig.keyboard import Typed, TEXT_ENTRY
from spyrig import keyset
from spyrig.keyset import shown
from spyrig.helptext import KEY_SCREENS, HINT_KEYS


def follow_view(top: int, y0: int, y1: int, room: int, total: int, margin: int = 1) -> int:
    """The first line to show so lines y0..y1 (the cursor) are in view, moving the view no further than needed and
    keeping `margin` lines beyond the cursor when there is room for them: one rule for every list and grouped screen.
A cursor already in view leaves the view where it was; one below it ends at the bottom margin, one
    above it starts at the top margin. `total` lines in all, `room` shown.

    A cursor taller than the room (a wrapped help row in a room of a few lines) shows its first lines when it starts in
    or below the view and its last lines when it ends in or above it, and a view inside it stays: the two rules above
    fought over such a cursor, so the view moved on every frame, and ↑↓ scroll through it (help_key)."""
    if y1 - y0 + 1 > room:
        if y0 >= top:
            top = y0
        elif y1 < top + room:
            top = y1 - room + 1
        return max(0, min(top, max(0, total - room)))
    m = max(0, min(margin, (room - (y1 - y0 + 1)) // 2))
    if y0 - m < top:
        top = y0 - m
    elif y1 + m >= top + room:
        top = y1 + m - room + 1
    return max(0, min(top, max(0, total - room)))


HALF_PAGES = {"half_down": "pgdn", "half_up": "pgup"}   # half a page (a keyset's: Default has no key for it)


def half_page(k: str, page: int) -> tuple[str, int]:
    """A move key and the page it moves by: half a page is a page of half the rows."""
    return (HALF_PAGES[k], max(1, page // 2)) if k in HALF_PAGES else (k, page)


def list_step(p: int, n: int, k: str, page: int = 10) -> int | None:
    """A plain list's move (the navigation model beside KEY_SCREENS): the new position for a move key, None for any
    other key. ↑↓ one row, clamped at the ends; Tab / Shift+Tab one row, wrapping; Home / End the ends; PgUp / PgDn a
    page, clamped. n rows, p the current position."""
    if n <= 0:
        return None
    k, page = half_page(k, page)
    last = n - 1
    moves = {"up": max(0, p - 1), "k": max(0, p - 1), "down": min(last, p + 1), "j": min(last, p + 1),
             "prev": (p - 1) % n, "next": (p + 1) % n, "home": 0, "end": last,
             "pgup": max(0, p - page), "pgdn": min(last, p + page)}
    return moves.get(k)


def grouped_entries(groups: list, fold: set, searching: bool = False) -> list:
    """A grouped list's lines, top to bottom: ("head", name) before each group's items; a folded group lists its heading
    alone, except while a / search shows its matches (folds ignored). `groups` is [(name, [item, ...])], the items any
    hashable keys that are not ("head", ...) (help's ("item", gi, ri), settings' ("row", n), info's ("task", n))."""
    out: list = []
    for name, items in groups:
        out.append(("head", name))
        if searching or name not in fold:
            out += items
    return out


def grouped_stops(groups: list, fold: set, searching: bool = False) -> list:
    """Where ↑↓ stop in a grouped list: every item listed, and a folded group's heading in its place; an open heading
    is never a stop, and while a / search shows its matches no heading is."""
    return [e for e in grouped_entries(groups, fold, searching)
            if e[0] != "head" or (not searching and e[1] in fold)]


GROUPED_MOVES = ("up", "down", "home", "end", "pgup", "pgdn", "next", "prev")


def grouped_wraps(groups: list, fold: set, cur, k: str, searching: bool = False) -> bool:
    """Whether Tab ("next") or Shift+Tab ("prev") at `cur` would go round a grouped list's end: Tab in its last group
    (its last match while a / search shows them), Shift+Tab on its first heading (its first match). There the windows'
    Tab ring goes on to the next window instead (window contract C1)."""
    if k not in ("next", "prev"):
        return False
    entries = grouped_entries(groups, fold, searching)
    new = grouped_step(groups, set(fold), cur, k, 10, searching)
    if not entries or new not in entries:
        return True
    group = {e: name for name, items in groups for e in items}
    if cur not in entries:   # (as grouped_step reads it: an item of a folded group on its heading, else the first stop)
        stops = grouped_stops(groups, fold, searching)
        cur = ("head", group[cur]) if cur in group and ("head", group[cur]) in entries else stops[0] if stops else new
    at, to = entries.index(cur), entries.index(new)
    return to <= at if k == "next" else to >= at


def grouped_step(groups: list, fold: set, cur, k: str, page: int = 10, searching: bool = False):
    """A grouped list's move (help, settings and info; the navigation model beside KEY_SCREENS), on top of list_step:
    the new cursor for key k, None for a key the screen acts on itself (help closes, settings changes a value, info
    zooms or copies). `fold` (group names) changes in place.
    - ↑↓ Home End PgUp PgDn walk the stops (list_step); from an open heading (Tab put the cursor there) they count from
      where the heading sits, so ↓ is the first stop under it and PgDn a page on from there.
    - Tab / Shift+Tab go heading to heading, wrapping (Shift+Tab on an item: its own heading); while a search shows its
      matches (no heading is a stop then) they go one item, wrapping, as on a plain list.
    - On a heading ← folds, → unfolds (an open one: into its first item), Space or Enter toggle; on an item ← or Space
      fold its group onto its heading (settings takes ← → Enter on a row first: they change its value).
    - - folds every group (an item's cursor goes to its heading), = (or +) unfolds every group: the cursor stays where
      it was, a folded heading's going onto that group's first item."""
    if k == "+":
        k = "="
    k, page = half_page(k, page)
    heads = [("head", name) for name, _ in groups]
    group = {e: name for name, items in groups for e in items}
    first = {name: (items[0] if items else None) for name, items in groups}
    entries, stops = grouped_entries(groups, fold, searching), grouped_stops(groups, fold, searching)
    if not entries:
        return cur if k in GROUPED_MOVES + ("-", "=") else None
    # where the cursor is: an item inside a folded group stands on its heading; a heading while searching (not a stop
    # then) on its group's first match; anything gone on the first stop
    if cur in group and cur not in entries:
        cur = ("head", group[cur])
    elif searching and cur in heads:
        cur = first[cur[1]] if first[cur[1]] in stops else (stops[0] if stops else cur)
    if cur not in entries:
        cur = stops[0] if stops else heads[0]
    on_head = cur[0] == "head"
    name = cur[1] if on_head else group.get(cur)
    if k in ("next", "prev") and not searching:
        j = heads.index(("head", name))
        return heads[(j + 1) % len(heads)] if k == "next" else (heads[(j - 1) % len(heads)] if on_head else heads[j])
    if k == "-":
        fold.update(n for n, _ in groups)
        return ("head", name) if not searching else cur
    if k == "=":
        was_folded = on_head and name in fold
        fold.clear()
        return (first[name] or cur) if was_folded else cur
    if on_head and name not in fold:                  # an open heading: not a stop; the moves count from where it sits
        if k in ("left", " ", "enter"):
            fold.add(name)
            return cur
        if k == "right":
            return first[name] or cur
        if k in GROUPED_MOVES:
            if not stops:
                return cur
            at = entries.index(cur)
            below = next((p for p, e in enumerate(stops) if entries.index(e) > at), None)
            above = max((p for p, e in enumerate(stops) if entries.index(e) < at), default=None)
            p = {"down": below, "up": above, "home": 0, "end": len(stops) - 1,
                 "pgdn": None if below is None else min(len(stops) - 1, below + page - 1),
                 "pgup": None if above is None else max(0, above - page + 1)}.get(k)
            return cur if p is None else stops[p]
        return None
    if k in GROUPED_MOVES:
        p = list_step(stops.index(cur), len(stops), k, page)
        return cur if p is None else stops[p]
    if on_head:                                       # a folded heading: → Space Enter unfold it (the cursor stays)
        if k in ("right", " ", "enter"):
            fold.discard(name)
            return cur
        return cur if k == "left" else None
    if k in ("left", " "):                            # an item: fold its group onto its heading (not while searching)
        if searching:
            return cur
        fold.add(name)
        return ("head", name)
    return None


def fit_keys(lead: str, parts: list[str], last: str, room: int, screen: str = "grid") -> str:
    """A footer's key hints: `lead` (a position), then as many of `parts` as fit in order, then `last` (the way out),
    so a narrow overlay drops the least useful hints instead of cutting the footer mid-word. Each names its keys as
    keyset.shown reads them, on `screen`."""
    out, parts, last = [], [shown(p, screen) for p in parts], shown(last, screen)
    for part in parts:
        if cell_len(lead + " · ".join([*out, part, last])) > room:
            break
        out.append(part)
    return lead + " · ".join([*out, last])


def range_note(top: int, room: int, total: int) -> str:
    """Where a scrolling list or pane is: `12–42 of 101` (the rows in view), or "" when everything fits. One format for
    every screen."""
    return f"{top + 1}–{min(total, top + room)} of {total}" if total > room else ""


# What a key moves a scrolling pane by, on every screen: a line, a page (the rows in view less one, so a line of context
# stays), or to an end. End is the newest line everywhere, a newest-first list included.
SCROLL_KEYS = ("up", "down", "pgup", "pgdn", "half_up", "half_down", "home", "end")


def scroll_delta(k: str, page: int, total: int) -> int | None:
    """The scroll change for key k in a pane showing `page` rows of `total`; None for a key that does not scroll."""
    step = max(1, page - 1)
    k, step = half_page(k, step)
    return {"up": -1, "down": 1, "pgup": -step, "pgdn": step, "home": -total, "end": total}.get(k)


def scroll_key(k: str) -> str:
    """A key as scroll_delta names it: k / j (a handler can still be given them) are ↑ / ↓."""
    return {"k": "up", "j": "down", "<": "home", "G": "end"}.get(k, k)


def clamp_listed(state: dict, listed: list[int]) -> list[int]:
    """A plain list's rows listed (`listed`: indexes into its rows), the selection (state["i"]) moved onto the first of
    them when the / search left it out: one rule for the session list, the overview and the waiting list."""
    if listed and state.get("i") not in listed:
        state["i"] = listed[0]
    return listed


def footer(parts: list[str], last: str, room: int, lead: str = "", screen: str = "grid") -> str:
    """A footer's text, fitted (fit_keys): `lead` (where the view is: range_note, "following"; empty parts left out),
    then the key hints that fit, the way out (`last`, the Esc hint) always last."""
    lead = " · ".join(p for p in lead.split(" · ") if p) if lead else ""
    return fit_keys(lead + " · " if lead else "", [p for p in parts if p], last, room, screen)


# The / find of a text pane (a process window's details, the e viewer, info's details), one rule for all three (owner
# "search for any inconsistencies across screens"): a line matches when it holds every word typed (any
# case, as the list searches filter), and each place a word appears in it is a match, lit (FIND_STYLE), the current
# one underlined too; "match 2 of 7" or "no match"; Enter or ] the next, [ the previous (n is PgDn).
def find_matches(find: "Search | None", texts: list) -> list[tuple[int, int, int]]:
    """(line, start, end) of every match of a kept find in these lines (Text or str); [] without one."""
    if find is None or not find.kept:
        return []
    out = []
    for i, line in enumerate(texts):
        plain = line.plain if isinstance(line, Text) else str(line)
        if find.matches(plain):
            out += [(i, a, b) for a, b in find.word_spans(plain)]
    return out


def light_found(lines: list[Text], at: int, matches: list, current: int | None) -> list[Text]:
    """`lines` (lines at, at+1, ... of what the find searched) with their matches lit: reverse and bold, readable
    without color, the current one underlined too. Copies where lit; the others as they were."""
    lit: dict[int, list] = {}
    for m, (i, a, b) in enumerate(matches):
        if at <= i < at + len(lines):
            lit.setdefault(i, []).append((a, b, m == current))
    out = []
    for i, line in enumerate(lines, at):
        if i in lit:
            line = line.copy()
            for a, b, cur in lit[i]:
                line.stylize(FIND_STYLE + (" underline" if cur else ""), a, b)
        out.append(line)
    return out


def seek_match(state: dict, p: str, matches: list, start: int) -> int | None:
    """Keep a find's current match (state[p + "m"]; its count in state[p + "count"]): a new find (or one whose match
    is gone) takes the first match on line `start` or after it. The line to bring into view when the view must move
    to the current match (a new find; Enter, ] or [), else None."""
    state[p + "count"] = len(matches)
    if not matches:
        state[p + "m"] = None
        state.pop(p + "seek", None)
        return None
    if state.get(p + "m") is None or state[p + "m"] >= len(matches):
        state[p + "m"] = next((m for m, (i, _, _) in enumerate(matches) if i >= start), 0)
        state[p + "seek"] = True
    return matches[state[p + "m"]][0] if state.pop(p + "seek", False) else None


def find_count(find: "Search | None", state: dict, p: str) -> str:
    """What the find line shows after the words: "match 2 of 7", "no match", or "" while nothing is typed."""
    if find is None or not find.kept:
        return ""
    return f"match {state[p + 'm'] + 1} of {state[p + 'count']}" if state.get(p + "m") is not None else "no match"


def hint_pieces(meaning: str, key: str, what: str, icons: str = "symbols", screen: str = "grid") -> list[tuple[str, str | None]]:
    """A key hint as (text, the key a click on it presses or None) pieces; their texts join to the hint itself. The keys
    are the active keyset's on `screen`; a click presses the command's own key whatever they are."""
    if not keyset.ACTIVE.now.plain and (pieces := _hint_in_keyset(meaning, key, what, icons, screen)) is not None:
        return pieces
    g = icon(meaning, icons) if meaning else ""
    label = icon(key[1:], icons) if key.startswith("@") else key
    acts = HINT_KEYS.get(key, [key] if len(key) == 1 else [])
    first = acts[0] if acts else None
    out: list[tuple[str, str | None]] = [(g + " ", first)] if g else []
    if len(acts) > 1 and label.count("/") == len(acts) - 1 and label != "/":
        parts = label.split("/")
        for i, (part, act) in enumerate(zip(parts, acts)):
            out += [("/", None)] * (i > 0) + [(part, act)]
    elif len(acts) > 1 and label.count(" ") == len(acts) - 1:
        for i, (part, act) in enumerate(zip(label.split(" "), acts)):
            out += [(" ", None)] * (i > 0) + [(part, act)]
    elif len(acts) > 1 and len(label) == len(acts):
        out += list(zip(label, acts))
    else:
        out.append((label, first if len(acts) <= 1 else None))
    whats, arrows = what.split("/"), key in ("@updown", "@leftright", "@arrows")   # "↑↓ select": only the glyphs act
    if len(acts) > 1 and len(whats) == len(acts) and not arrows:
        for i, (part, act) in enumerate(zip(whats, acts)):
            out += [("/" if i else " ", None)] + [(part, act)]
    else:
        out += [(" ", None if arrows else first), (what, None if arrows else first)]
    return out


GROUP_KEYS = {"Ctrl+arrows": ("ctrl_left", "ctrl_right", "ctrl_up", "ctrl_down"),
              "Shift+arrows": ("shift_left", "shift_right", "shift_up", "shift_down")}   # (a click on them presses nothing)


def _hint_in_keyset(meaning: str, key: str, what: str, icons: str, screen: str) -> list | None:
    """hint_pieces where the active keyset has other keys than Default for the hint; None: it has the same."""
    acts = HINT_KEYS.get(key, [key] if len(key) == 1 else GROUP_KEYS.get(key, []))
    first = lambda own: next((c.keys[0] for c in keyset.COMMANDS if c.key == own and screen in c.screens), own)
    keys = [keyset.hint_key(own, screen) for own in acts]
    as_written = {"n/p": ["n", "p"]}.get(key, [first(own) for own in acts])
    if not acts or keys == as_written:
        return None
    labels = [keyset.NO_KEY if k is None else keyset.key_name(k) for k in keys]
    if key in GROUP_KEYS:
        return [(" ".join(labels), None), (" ", None), (what, None)]
    g, whats = icon(meaning, icons) if meaning else "", what.split("/")
    out: list[tuple[str, str | None]] = [(g + " ", acts[0])] if g else []
    for i, (label, act) in enumerate(zip(labels, acts)):
        out += [("/", None)] * (i > 0) + [(label, act)]
    if len(acts) > 1 and len(whats) == len(acts):
        for i, (part, act) in enumerate(zip(whats, acts)):
            out += [("/" if i else " ", None), (part, act)]
        return out
    act = acts[0] if len(acts) == 1 else None
    return [*out, (" ", act), (what, act)]


# a docked dialog's keys row (plan 4.6): its Esc gives the keys back (docked help passes a key it does not use back
# too, where it acts)
DOCKED_HINTS = {("", "Esc", "close"): ("", "Esc", "back")}


def screen_key_hints(screen: str, icons: str = "symbols", width: int | None = None,
                     docked: bool = False) -> list[list[tuple[str, str | None]]]:
    """The keys row's hints for a screen (KEY_SCREENS) as hint_pieces, fitted to `width` cells by dropping hints from
    the end (the first and the last always stay). `docked`: a docked dialog's (DOCKED_HINTS). A screen with ":empty"
    after its name: the session's window with every box pulled out, where Enter puts them back."""
    empty, screen = screen.endswith(":empty"), screen.removesuffix(":empty")
    rows = KEY_SCREENS.get(screen, KEY_SCREENS["grid"])
    if empty:
        rows = [(h[0], h[1], "put back") if h[1] == "@enter" else h for h in rows]
    hints = [hint_pieces(*(DOCKED_HINTS.get(h, h) if docked else h), icons, screen if screen in KEY_SCREENS else "grid") for h in rows]
    text = lambda h: "".join(t for t, _ in h)
    out, last = hints[:1], hints[-1]
    for h in hints[1:-1]:
        if width is not None and cell_len(" · ".join(text(x) for x in [*out, h, last])) > width:
            break
        out.append(h)
    return [*out, last]


def screen_keys(screen: str, icons: str = "symbols", width: int | None = None, docked: bool = False) -> str:
    """The keys row for a screen (KEY_SCREENS), fitted to `width` cells by dropping hints from the end."""
    return " · ".join("".join(t for t, _ in h) for h in screen_key_hints(screen, icons, width, docked))


KEYS_ROWS: dict = {}   # keys_row's rows by its arguments: built once, copied out (the caller may change its copy)


def keys_row(screen: str, icons: str, width: int | None, style: str, clickable: bool = False, held: tuple | None = None,
             docked: bool = False) -> Text:
    """The keys row as Text; `clickable` tags each piece with the key a click on it presses (hit_at); `held`: the button
    held down (Dashboard.held_button); `docked`: a docked dialog's. Built once per set of arguments: it depends on
    nothing else (KEY_SCREENS is complete once the module is loaded), and every frame draws it."""
    k = (screen, icons, width, style, clickable, held, docked)
    if not FRAME_CACHE_ON:   # the tests' frames drawn from scratch: a stale row would show as a difference
        return _keys_row(*k)
    at = (*k, keyset.ACTIVE.rev)
    got = KEYS_ROWS.get(at)
    if got is None:
        if len(KEYS_ROWS) >= 256:
            KEYS_ROWS.clear()
        got = KEYS_ROWS[at] = _keys_row(*k)
    return got.copy()


def _keys_row(screen: str, icons: str, width: int | None, style: str, clickable: bool, held: tuple | None,
              docked: bool = False) -> Text:
    if not clickable:
        return Text(screen_keys(screen, icons, width, docked), style=style)
    out = Text(style=style)
    for n, h in enumerate(screen_key_hints(screen, icons, width, docked)):
        if n:
            out.append(" · ")
        for t, act in h:
            hit = ("key", act)
            out.append(t, style=Style(meta={"hit": hit}, reverse=True if hit == held else None) if act else None)
    return out


def scrollbar(height: int, total: int, first: int, track: str = "│", knob: str = "█") -> list[str]:
    """A 1-column bar: track `│`, thumb `█` (the icon set's bar_track and bar_thumb: `|` and `#` in ascii) sized to the
    visible share and placed at `first`."""
    if total <= height or height < 2:
        return []
    pos, thumb = bar_thumb(height, total, first)
    return [knob if pos <= i < pos + thumb else track for i in range(height)]


def bar_thumb(height: int, total: int, first: int) -> tuple[int, int]:
    """A scroll bar's thumb: its first row and its rows (a bar is only drawn with total > height >= 2)."""
    thumb = max(1, round(height * height / total))
    return round(first / (total - height) * (height - thumb)), thumb


def bar_first(height: int, total: int, pos: int) -> int:
    """bar_thumb the other way: the first line that puts the thumb at row `pos`, the nearest it can be."""
    free = height - bar_thumb(height, total, 0)[1]
    return round(max(0, min(pos, free)) / free * (total - height)) if free > 0 else 0


@lru_cache(maxsize=2048)
def bar_meta(pane: tuple, row: int) -> Style:
    return Style(meta={"bar": (pane, row)})


# Line wrapping in a text pane (superseded the same day: "go without an Alt+Z combo,
# that also does not collide with existing keybindings", as Alt+Z never reaches the terminal in VS Code): u wraps or
# unwraps the details (a process window's and the tree's, one saved setting) and the e viewer (w there too); unwrapped, ←→ scroll
# sideways and a bar along the bottom shows where.
HBAR_PANES = ("htext", "hviewer")   # the sideways bars' panes: the details pane on screen, the e viewer
WHEEL_COLS = 8                      # columns a sideways wheel notch (or Shift+wheel) scrolls an unwrapped pane


def hscrollbar(width: int, total: int, first: int, track: str = "─", knob: str = "█") -> str:
    """A 1-row bar under a pane whose lines are `total` cells wide, `width` of them shown from cell `first`: track `─`,
    thumb `█` (as scrollbar's, turned on its side; `-` and `#` in ascii); "" when everything fits."""
    if total <= width or width < 2:
        return ""
    pos, thumb = bar_thumb(width, total, first)
    return "".join(knob if pos <= i < pos + thumb else track for i in range(width))


def cells_slice(line: Text, a: int, b: int) -> Text:
    """Cells a..b of a line, styles kept: a wide character cut by either edge becomes spaces, a zero-width one goes
    with the character before it."""
    plain, pos, start, end, lead = line.plain, 0, None, len(line.plain), 0
    for i, ch in enumerate(plain):
        w = cell_len(ch)
        if start is None and w and pos >= a:
            start, lead = i, pos - a
        if start is not None and w and pos + w > b:
            end = i
            break
        pos += w
    if start is None or a >= b:
        return Text(" " * max(0, b - a) if start is not None else "", style=line.style)
    out = Text(" " * lead, style=line.style) if lead else Text("", style=line.style)
    out.append_text(line[start:end])
    if (short := (b - a) - out.cell_len) > 0 and end < len(plain):
        out.append(" " * short)   # a wide character cut at the right edge
    return out


def match_dx(lines: list[Text], match: tuple[int, int, int], dx: int, width: int) -> int:
    """The sideways offset that shows a find's match (line, start, end) in an unwrapped pane `width` cells wide: `dx`
    when the match shows already (clear of the ellipses), else one with the match a third of the way in."""
    i, a, b = match
    plain = lines[i].plain
    ca, cb = cell_len(plain[:a]), cell_len(plain[:b])
    if ca >= dx + (dx > 0) and cb <= dx + width - 1:
        return dx
    return max(0, ca - width // 3)


def hcut(line: Text, x: int, width: int, mark: str = "") -> Text:
    """What an unwrapped line shows scrolled `x` cells sideways in `width` cells: an ellipsis (style `mark`) stands at
    a side whose text goes on beyond the edge; a line that ends before the view shows nothing."""
    total = line.cell_len
    left, right = x > 0 and total > x, total > x + width
    out = Text("", style=line.style)
    if left:
        out.append("…", style=mark)
    out.append_text(cells_slice(line, x + left, min(total, x + width - right)))
    if right:
        out.append("…", style=mark)
    out.no_wrap, out.overflow = True, "crop"
    return out


def with_bar(body, bar: list[str], style: str, track: str, pane: tuple | None = None, knob: str = "█"):
    """Put a scroll bar column to the right of a renderable that is `len(bar)` rows tall; its cells tagged with the
    pane and the bar's row for the mouse (Dashboard.bar_press), when `pane` is given."""
    if not bar:
        return body
    t = Table.grid(expand=True)
    t.add_column(ratio=1, no_wrap=True, overflow="ellipsis")
    t.add_column(width=1, no_wrap=True)
    lead = bar.count(" ")   # blank rows on top, beside a search line or a heading: not the bar's
    cells = [Text(c, style=style if c == knob else track) for c in bar]
    if pane is not None:
        for row, cell in enumerate(cells[lead:]):
            cell.stylize(bar_meta(pane, row))
    t.add_row(body, Text("\n").join(cells))
    b = body_sig(body)   # what it draws, for the frame cache (body_sig): its body's, and the bar's
    t.sig = None if b is None else ("bar", b, tuple(bar), style, track, pane)
    return t


def row_counts(n: int, cols: int) -> list[int]:
    """Boxes per grid row: as many rows as `cols` columns would need, with the extra boxes going to the later
    rows (5 boxes, 3 columns: 2 then 3), so no row has an empty cell and no row holds more than `cols`."""
    if n <= 0:
        return []
    rows = math.ceil(n / max(1, cols))
    base, extra = divmod(n, rows)
    return [base] * (rows - extra) + [base + 1] * extra


def paginate(needs: list[int], avail: int, min_h: int = 5) -> list[list[tuple[int, int]]]:
    """Pack rows (each wanting `needs[i]` lines) into pages of `avail` lines.

    Every row gets at least min(need, min_h); spare lines go first to rows still short of
    their need, then evenly to rows with more content. Returns pages of (row index, height).
    """
    pages, cur, used = [], [], 0
    floors = [max(3, min(n, min_h)) for n in needs]
    for i, f in enumerate(floors):
        if cur and used + f > avail:
            pages.append(cur); cur, used = [], 0
        cur.append(i); used += f
    if cur:
        pages.append(cur)
    out = []
    for page in pages:
        h = {i: floors[i] for i in page}
        spare = avail - sum(h.values())
        while spare > 0:
            short = [i for i in page if h[i] < needs[i]]
            if not short:
                break
            for i in short:
                if spare == 0:
                    break
                h[i] += 1; spare -= 1
        if spare > 0:
            h[page[-1]] += spare
        out.append([(i, h[i]) for i in page])
    return out


class Search:
    """A screen's / search: what was typed, and whether it is
    still being typed. `/` opens it (TEXT_ENTRY: letters stay letters, not h j k l n p moves; q and ? are typed),
    Backspace edits, Enter keeps it and gives the keys back to the screen, Esc clears it (the screen's own Esc then
    closes it); the arrows, Tab, Home/End and PgUp/PgDn still move while you type. A list filters its rows by it
    (`matches`: every word, any case, somewhere in the row); a text pane finds it by the same rule (find_matches: a
    line holding every word, each place a word appears a match: `word_spans`).
    Used by every screen with a / search: the session list, the overview, history, the waiting list, the e viewer,
    a process window, help, settings and info (list_search_key; key() gives a search being typed every key: search_typing_key)."""
    MOVES = ("up", "down", "left", "right", "next", "prev", "home", "end", "pgup", "pgdn", "half_up", "half_down")

    def __init__(self) -> None:
        self.q, self.typing = "", False

    @property
    def kept(self) -> bool:
        """A search is in force (typed text, being typed or kept)."""
        return bool(self.q.strip())

    @property
    def active(self) -> bool:
        """The search line shows: typing, or a search kept."""
        return self.typing or self.kept

    def open(self) -> None:
        self.typing = True
        TEXT_ENTRY.set()

    def done(self) -> None:
        self.typing = False
        TEXT_ENTRY.clear()

    def clear(self) -> None:
        self.q = ""
        self.done()

    def key(self, k) -> str:
        """A key while typing: "edit" (the text changed), "done" (Enter: kept), "clear" (Esc), "move" (a move key:
        the screen acts on it as usual), "ignore" (anything else)."""
        if isinstance(k, Typed):            # typed text first: a pasted "esc" is three letters, not Esc
            self.q += k
            return "edit"
        if k == "esc":
            self.clear()
            return "clear"
        if k == "enter":
            self.done()
            return "done"
        if k in ("\x7f", "\x08"):           # Backspace
            self.q = self.q[:-1]
            return "edit"
        if isinstance(k, str) and len(k) == 1 and k.isprintable():
            self.q += k
            return "edit"
        return "move" if k in self.MOVES else "ignore"

    def matches(self, text: str) -> bool:
        t = text.lower()
        return all(w in t for w in self.q.lower().split())

    def spans(self, text: str) -> list[tuple[int, int]]:
        """(start, end) of each place the phrase appears in `text`, any case, not overlapping."""
        q, t, out, at = self.q.strip().lower(), text.lower(), [], 0
        if not q:
            return out
        while (j := t.find(q, at)) >= 0:
            out.append((j, j + len(q)))
            at = j + len(q)
        return out

    def word_spans(self, text: str) -> list[tuple[int, int]]:
        """(start, end) of each place any of the words appears in `text`, any case, touching or overlapping ones
        merged: the runs mark_matches marks (the info details' find steps through these)."""
        spans = sorted((m.start(), m.end()) for w in set(self.q.split())
                       for m in re.finditer(re.escape(w), text, re.IGNORECASE))
        out: list[tuple[int, int]] = []
        for a, b in spans:
            if out and a <= out[-1][1]:
                out[-1] = (out[-1][0], max(out[-1][1], b))
            else:
                out.append((a, b))
        return out


FIND_STYLE = "bold reverse"   # a found match: reverse and bold, never color alone (mono, terminal)


def mark_matches(text, words, style: str) -> Text:
    """`text` (a Text or str) with every place a search word appears marked letter by letter: each word, any case, every occurrence, overlapping
    words merged into one run. A copy: the caller's Text is left as it was. `style` carries underline and bold, so
    it reads in mono and terminal and on a reversed (selected) row, never by color alone."""
    out = Text(text) if isinstance(text, str) else text.copy()
    plain, spans = out.plain, []
    for w in {w for w in (words.split() if isinstance(words, str) else words) if w}:
        spans += [(m.start(), m.end()) for m in re.finditer(re.escape(w), plain, re.IGNORECASE)]
    spans.sort()
    merged: list[list[int]] = []
    for a, b in spans:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    for a, b in merged:
        out.stylize(style, a, b)
    return out
