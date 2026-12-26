"""The menu bar: the row under the frame's title, its drop-downs and submenus, as in Windows.

Menus are data the caller gives (Menu, Item); this module knows nothing of the dashboard. Labels, keys, marks, enabled
and the item lists may be callables, read when a menu opens, so what is shown is the state at that moment.

    bar = MenuBar([Menu("&File", [Item("&Quit", key="q", action="q")])], THEMES["dracula"])
    bar.place(x, y, width, screen_w, screen_h)      # before each frame, and after a resize
    row = bar.row()                                 # the bar, exactly `width` cells
    drops = bar.drops()                             # [(x, y, Text)]: paint these over the frame, in order
    got = bar.handle(key_or_mouse)                  # None: not the menu's. USED: it took it. An Item: run its action

A key is its name (dashboard.KEYS) or one character, Alt+letter is "alt_x" and F10 "f10"; a mouse event has kind
(press, release, drag, wheel_up, wheel_down), x, y and button. While `active`, every key and mouse event is the menu's
(focus_in and focus_out are not). Letters must arrive as letters then, not as hjkl moves (keyboard.TEXT_ENTRY).
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from rich import box as boxes
from rich.cells import cell_len, set_cell_size
from rich.style import Style
from rich.text import Text

USED = "used"          # handle(): the menu took the event and nothing was chosen
PASS = ("focus_in", "focus_out")
MIN_LABEL = 8          # a drop-down too narrow for this many label cells beside its keys drops the keys
KEY_WORDS = {"…": "...", "⏎": "Enter", "↑": "Up", "↓": "Down", "←": "Left", "→": "Right", "–": "-"}   # the ascii set


@dataclass
class Item:
    """One row of a menu. `&` in the label marks its mnemonic (`&&` is an &). check / radio: None for no mark, else
    whether it is on. submenu: a list of items, or a callable giving one. Any field but action may be a callable."""
    label: Any = ""
    key: Any = ""              # the key that does it today, shown at the right
    action: Any = None         # the caller's: handle() returns the item, nothing here calls it
    check: Any = None
    radio: Any = None
    enabled: Any = True
    submenu: Any = None
    sep: bool = False


SEP = Item(sep=True)


@dataclass
class Menu:
    title: str                 # `&` marks the Alt+letter
    items: Any = ()            # a list of items, or a callable giving one
    enabled: bool = True


@dataclass
class Level:
    """An open drop-down: its items as they were when it opened, the selected one (-1: none can be), the first shown."""
    items: list
    sel: int = -1
    top: int = 0
    row: int = 0               # the item of the level before it that it hangs on
    rect: tuple = (0, 0, 0, 0)


def value(v):
    return v() if callable(v) else v


def resolve(items) -> list[Item]:
    """The items as they are now. A submenu's own items are read when it opens."""
    out = [i if i.sep else replace(i, label=value(i.label), key=value(i.key), check=value(i.check), radio=value(i.radio),
                                   enabled=bool(value(i.enabled)))
           for i in value(items) or ()]
    return out or [Item("(nothing here)", enabled=False)]


def clean(s) -> str:
    return "".join(c for c in " ".join(str(s or "").split()) if c.isprintable())


def mnemonic(label) -> tuple[str, int]:
    """A label without its `&`, and where its mnemonic is (-1: none)."""
    out, at, s, i = "", -1, clean(label), 0
    while i < len(s):
        if s[i] == "&" and i + 1 < len(s) and s[i + 1] != " ":
            i += 1
            if s[i] != "&" and at < 0:
                at = len(out)
        out += s[i]
        i += 1
    return out, at


def letter(label) -> str:
    s, at = mnemonic(label)
    return s[at].lower() if at >= 0 else ""


def usable(i: Item) -> bool:
    return not i.sep and bool(i.enabled)


def stops(items: list[Item]) -> list[int]:
    return [j for j, i in enumerate(items) if usable(i)]


class MenuBar:
    def __init__(self, menus, th: dict, icons: str = "symbols", brackets: bool | None = None, tags: bool = True):
        self.menus, self.tags = menus, tags
        self.look(th, icons, brackets)
        self.geom = (0, 0, 0, 0, 0)
        self.shown: list = []              # (menu, x, w) on the bar, left to right; the » menu last when there is one
        self.hidden: list = []             # the menus behind it
        self.bar: int | None = None        # the bar's entry marked (the menu has the keyboard), None when it is closed
        self.levels: list[Level] = []      # the drop-downs open under it
        self.pressed: tuple | None = None  # a button held since a press the menu took: (x, y, it opened a menu or submenu)

    # ---------- looks ----------
    def look(self, th: dict, icons: str = "symbols", brackets: bool | None = None) -> None:
        """Set the theme and icon set. Mnemonics are underlined, or in [brackets] where an underline may not show
        (the ascii icons, and the mono theme, unless `brackets` says)."""
        self.th, self.icons = th, icons
        self.ascii = icons == "ascii" or th.get("box") == "ASCII"
        self.brackets = self.ascii if brackets is None else brackets
        b = getattr(boxes, th.get("box", "SQUARE"), boxes.SQUARE)
        self.line = ("+", "-", "+", "|", "|", "+", "-", "+", "+", "-", "+") if self.ascii else \
            (b.top_left, b.top, b.top_right, b.mid_left, b.mid_right, b.row_left, b.row_horizontal, b.row_right,
             b.bottom_left, b.bottom, b.bottom_right)
        self.base = Style.parse(f"{th['fg']} on {th['bg']}")
        self.dim = Style.parse(f"{th['dim']} on {th['bg']}")
        self.strong = Style.parse(f"{th['title'].replace('reverse ', '')} on {th['bg']}")
        self.lit = Style(color=Style.parse(th["main"]).color, bgcolor=self.base.bgcolor, reverse=True, bold=True)

    def words(self, label) -> tuple[str, int]:
        """A label as drawn, and the place of the character to underline (-1: none)."""
        s, at = mnemonic(label)
        if self.ascii:
            at = len(s[:at].replace("…", "...")) if at >= 0 else at
            s = s.replace("…", "...")
        if at >= 0 and self.brackets:
            return s[:at] + "[" + s[at] + "]" + s[at + 1:], -1
        return s, at

    def keyname(self, i: Item) -> str:
        s = clean(i.key)
        if self.ascii:
            for a, b in KEY_WORDS.items():
                s = s.replace(a, b)
        return s

    def cut(self, s: str, w: int) -> str:
        if cell_len(s) <= w:
            return s
        return set_cell_size(s, w - 1) + ("." if self.ascii else "…") if w > 0 else ""

    def more(self) -> str:
        return ">>" if self.ascii else "»"

    def put(self, row: Text, s: str, style: Style, hit: tuple | None = None, under: int = -1) -> None:
        if hit is not None and self.tags:
            style = style + Style(meta={"hit": hit})
        if 0 <= under < len(s):
            row.append(s[:under], style)
            row.append(s[under], style + Style(underline=True))
            row.append(s[under + 1:], style)
        else:
            row.append(s, style)

    # ---------- where things are ----------
    def place(self, x: int, y: int, width: int, W: int, H: int) -> None:
        """Put the bar at (x, y), `width` cells wide, on a W x H screen. Titles that do not fit go behind a » menu; an
        open menu closes when that changes which titles show."""
        before = ([m.title for m, *_ in self.shown], len(self.hidden))
        width = max(0, width)
        self.geom = (x, y, width, W, H)
        menus = list(value(self.menus) or ())
        sizes = [cell_len(self.words(m.title)[0]) + 2 for m in menus]
        n, more = len(menus), len(self.more()) + 2
        if sum(sizes) > width:
            n, used = 0, more
            while n < len(menus) and used + sizes[n] <= width:
                used += sizes[n]
                n += 1
        self.hidden, self.shown, at = menus[n:], [], x
        for m, w in zip(menus[:n], sizes):
            self.shown.append((m, at, w))
            at += w
        if self.hidden:
            rest = [Item(m.title, submenu=m.items, enabled=m.enabled) for m in self.hidden]
            self.shown.append((Menu(self.more(), rest), at, max(0, min(more, x + width - at))))
        if self.active and before != ([m.title for m, *_ in self.shown], len(self.hidden)):
            self.close()

    def columns(self, items: list[Item], room: int) -> tuple[int, int, int]:
        """The cells of a drop-down's labels, keys and submenu marks, in `room` cells inside its borders."""
        label = max((cell_len(self.words(i.label)[0]) for i in items if not i.sep), default=0)
        key = max((cell_len(self.keyname(i)) for i in items if not i.sep), default=0)
        arrow = 2 if any(i.submenu is not None for i in items) else 0
        free = room - 4 - arrow            # a space, the mark and a space before the label, a space at the end
        if key and free - key - 2 < min(label, MIN_LABEL):
            key = 0
        return max(0, min(label, free - (key + 2 if key else 0))), key, arrow

    def lay(self) -> None:
        """Place the open drop-downs on the screen, each scrolled to show its selected row."""
        x, y, _width, W, H = self.geom
        top = y + 1 if H - y - 1 >= 3 else max(0, H - 3)          # a screen too short for one below the bar: over it
        for n, lv in enumerate(self.levels):
            lab, key, arrow = self.columns(lv.items, W - 2)
            w = min(max(0, W), 6 + lab + (key + 2 if key else 0) + arrow)
            h = min(len(lv.items) + 2, max(0, H - top))
            if n == 0:
                px, py = (self.shown[self.bar][1] if self.bar < len(self.shown) else x), top
            else:
                ax, ay, aw, _ah = self.levels[n - 1].rect
                px, py = ax + aw - 1, ay + lv.row - self.levels[n - 1].top
                if px + w > W and ax - w + 1 >= 0:                # no room at its right: at its left, else over it
                    px = ax - w + 1
            lv.rect = (max(0, min(px, W - w)), max(top, min(py, H - h)), w, h) if w >= 6 and h >= 3 else (0, 0, 0, 0)
            view = max(1, h - 2)
            if lv.sel >= 0:
                lv.top = min(max(lv.top, lv.sel - view + 1), lv.sel)
            lv.top = max(0, min(lv.top, len(lv.items) - view))

    def hit(self, x: int, y: int) -> tuple | None:
        """What is at a cell: ("menu", entry), ("menu_item", level, item), ("menu_more", level, -1 / 1) (the border of a
        drop-down with more rows that way), ("menu_box", level), or None."""
        self.lay()
        for n in range(len(self.levels) - 1, -1, -1):
            lv = self.levels[n]
            px, py, w, h = lv.rect
            if not (px <= x < px + w and py <= y < py + h):
                continue
            if y == py and lv.top > 0:
                return ("menu_more", n, -1)
            if y == py + h - 1 and lv.top + h - 2 < len(lv.items):
                return ("menu_more", n, 1)
            if px < x < px + w - 1 and py < y < py + h - 1:
                return ("menu_item", n, lv.top + y - py - 1)
            return ("menu_box", n)
        if y == self.geom[1]:
            for i, (_m, at, w) in enumerate(self.shown):
                if at <= x < at + w:
                    return ("menu", i)
        return None

    # ---------- drawing ----------
    def row(self, memo: bool = True) -> Text:
        """The bar, exactly as wide as it was placed. memo=False draws it afresh (the dashboard's frame cache off:
        tests compare the remembered row with this)."""
        # drawn again only when what it shows changed: the dashboard asks for it every frame, and it rarely changes
        key = (tuple((m.title, m.enabled, w) for m, _at, w in self.shown), self.bar, self.geom[2], self.lit, self.strong,
               self.dim, self.base, self.tags, self.ascii, self.brackets)
        got = self.__dict__.get("_row_memo") if memo else None
        if got is not None and got[0] == key:
            return got[1].copy()   # a copy: the caller may change it (its end, its overflow)
        row = self.draw_row()
        self._row_memo = (key, row.copy())
        return row

    def draw_row(self) -> Text:
        row = Text(no_wrap=True, overflow="crop", end="")
        for i, (m, _at, w) in enumerate(self.shown):
            s, at = self.words(m.title)
            self.put(row, set_cell_size(" " + s + " ", w), self.lit if i == self.bar else self.strong if m.enabled else self.dim,
                     ("menu", i), at + 1 if at >= 0 else -1)
        row.append(" " * max(0, self.geom[2] - row.cell_len), self.base)
        return row

    def drops(self) -> list[tuple[int, int, Text]]:
        """The open drop-downs' rows with their places, in the order to paint them."""
        self.lay()
        out = []
        for n, lv in enumerate(self.levels):
            x, y, w, h = lv.rect
            if w:
                out += [(x, y + i, r) for i, r in enumerate(self.box(n, lv, w, h))]
        return out

    def box(self, n: int, lv: Level, w: int, h: int) -> list[Text]:
        tl, t, tr, l, r, sl, s, sr, bl, b, br = self.line
        lab, key, arrow = self.columns(lv.items, self.geom[3] - 2)
        view, pad = h - 2, max(0, w - 6 - lab - (key + 2 if key else 0) - arrow)

        def edge(left, mid, right, more, mark):
            row = Text(no_wrap=True, overflow="crop", end="")
            body, half = mid * (w - 2), (w - 2) // 2
            if more:
                body = body[:half] + mark + body[half + 1:]
            self.put(row, left + body + right, self.base, ("menu_more", n, more) if more else ("menu_box", n))
            return row
        rows = [edge(tl, t, tr, -1 if lv.top > 0 else 0, "^" if self.ascii else "▲")]
        for j in range(lv.top, lv.top + view):
            i, hit = lv.items[j], ("menu_item", n, j)
            row = Text(no_wrap=True, overflow="crop", end="")
            self.put(row, sl if i.sep else l, self.base, ("menu_box", n))
            if i.sep:
                self.put(row, s * (w - 2), self.base, hit)
            else:
                st = self.lit if j == lv.sel else self.base if i.enabled else self.dim
                on = ("x" if self.ascii else "✓") if i.check else ("*" if self.ascii else "•") if i.radio else " "
                words, at = self.words(i.label)
                words = self.cut(words, lab)
                self.put(row, " " + on + " ", st, hit)
                self.put(row, words, st, hit, at if i.enabled and at < len(words) - (words != self.words(i.label)[0]) else -1)
                self.put(row, " " * (lab - cell_len(words) + pad), st, hit)
                if key:
                    k = self.keyname(i)
                    self.put(row, " " * (2 + key - cell_len(k)) + k, st if j == lv.sel else self.dim, hit)
                if arrow:
                    self.put(row, " " + ((">" if self.ascii else "▸") if i.submenu is not None else " "), st, hit)
                self.put(row, " ", st, hit)
            self.put(row, sr if i.sep else r, self.base, ("menu_box", n))
            rows.append(row)
        rows.append(edge(bl, b, br, 1 if lv.top + view < len(lv.items) else 0, "v" if self.ascii else "▼"))
        return rows

    # ---------- state ----------
    @property
    def active(self) -> bool:
        """The menu has the keyboard (a menu is open, or the bar is focused)."""
        return self.bar is not None

    def close(self) -> None:
        self.bar, self.levels = None, []

    def open(self, i: int, last: bool = False) -> None:
        """Open the bar's entry i; `last`: its last item selected."""
        self.bar, m = i, self.shown[i][0]
        self.levels = [self.level(m.items, 0, last)] if m.enabled else []

    def level(self, items, row: int, last: bool = False) -> Level:
        lv = Level(resolve(items), row=row)
        if on := stops(lv.items):
            lv.sel = on[-1] if last else on[0]
        return lv

    def enter(self, n: int) -> bool:
        """Open the submenu of level n's selected item."""
        lv = self.levels[n]
        if lv.sel < 0 or lv.items[lv.sel].submenu is None:
            return False
        del self.levels[n + 1:]
        self.levels.append(self.level(lv.items[lv.sel].submenu, lv.sel))
        return True

    def over(self, got: tuple) -> None:
        """The button is down over part of a drop-down: an item is selected (its submenu opens, what hung on another
        closes), a scrolling border moves on."""
        if got[0] == "menu_item":
            n, j = got[1:]
            lv = self.levels[n]
            if usable(lv.items[j]):
                if j != lv.sel:
                    del self.levels[n + 1:]
                    lv.sel = j
                if len(self.levels) == n + 1:
                    self.enter(n)
        elif got[0] == "menu_more":
            del self.levels[got[1] + 1:]
            self.step(got[2], wrap=False)

    def choose(self):
        """Enter on the deepest level's selected item: a submenu opens, else the menu closes and the item is returned."""
        n = len(self.levels) - 1
        lv = self.levels[n]
        if lv.sel < 0 or self.enter(n):
            return USED
        self.close()
        return lv.items[lv.sel]

    def step(self, d: int, wrap: bool = True) -> None:
        """Move the deepest level's selection d usable items on."""
        lv = self.levels[-1]
        if on := stops(lv.items):
            p = on.index(lv.sel) + d
            lv.sel = on[p % len(on)] if wrap else on[max(0, min(p, len(on) - 1))]

    def move_bar(self, d: int, drop: bool) -> None:
        i = (self.bar + d) % len(self.shown)
        if drop:
            self.open(i)
        else:
            self.bar = i

    def open_title(self, ch: str) -> bool:
        """Open the menu whose mnemonic is `ch`, one behind » too."""
        fit = len(self.shown) - bool(self.hidden)
        for i, (m, *_r) in enumerate(self.shown[:fit]):
            if letter(m.title) == ch:
                self.open(i)
                return True
        for j, m in enumerate(self.hidden):
            if letter(m.title) == ch:
                self.open(fit)
                if m.enabled:
                    self.levels[0].sel = j
                    self.enter(0)
                return True
        return False

    # ---------- events ----------
    def handle(self, ev):
        """A key or a mouse event: None when it is not the menu's, USED when it took it, the Item when one was chosen
        (the menu has closed; the caller runs its action)."""
        kind = getattr(ev, "kind", None)
        if kind is not None:
            return self.mouse(ev, kind)
        return None if ev in PASS or not self.shown else self.key(str(ev))

    def key(self, k: str):
        if len(k) == 5 and k.startswith("alt_"):
            return USED if self.open_title(k[4].lower()) or self.active else None
        if k == "f10":
            if self.active:
                self.close()
            else:
                self.bar = 0
            return USED
        if not self.active:
            return None
        if k == "esc":
            if len(self.levels) > 1:
                self.levels.pop()
            else:
                self.close()
        elif not self.levels:
            self.bar_key(k)
        elif k in ("up", "down"):
            self.step(1 if k == "down" else -1)
        elif k in ("home", "end"):
            if on := stops(self.levels[-1].items):
                self.levels[-1].sel = on[0 if k == "home" else -1]
        elif k in ("pgup", "pgdn"):
            self.lay()
            page = max(1, self.levels[-1].rect[3] - 3)
            self.step(page if k == "pgdn" else -page, wrap=False)
        elif k == "right":
            if not self.enter(len(self.levels) - 1):
                self.move_bar(1, True)
        elif k == "left":
            if len(self.levels) > 1:
                self.levels.pop()
            else:
                self.move_bar(-1, True)
        elif k in ("enter", " "):
            return self.choose()
        elif len(k) == 1:
            return self.type(k.lower())
        return USED

    def bar_key(self, k: str) -> None:
        """A key with the bar focused and nothing dropped down."""
        if k in ("left", "right"):
            self.move_bar(1 if k == "right" else -1, False)
        elif k in ("home", "end"):
            self.bar = 0 if k == "home" else len(self.shown) - 1
        elif k in ("down", "up", "enter", " "):
            self.open(self.bar, last=k == "up")
        elif len(k) == 1:
            self.open_title(k.lower())

    def type(self, ch: str):
        """A letter: the item whose mnemonic it is, else one without a mnemonic that starts with it. One such item is
        chosen; with several the next one is selected."""
        lv = self.levels[-1]
        on = stops(lv.items)
        got = [j for j in on if letter(lv.items[j].label) == ch] or \
              [j for j in on if not letter(lv.items[j].label) and mnemonic(lv.items[j].label)[0][:1].lower() == ch]
        if not got:
            return USED
        lv.sel = next((j for j in got if j > lv.sel), got[0])
        return self.choose() if len(got) == 1 else USED

    def mouse(self, ev, kind: str):
        x, y = ev.x, ev.y
        if kind == "press":
            got = self.hit(x, y)
            if not self.active and (got is None or ev.button != 0):
                self.pressed = None
                return None
            self.pressed = (x, y, False)
            if got is None:
                self.close()
            elif ev.button != 0:
                pass
            elif got[0] != "menu":
                n = len(self.levels)
                self.over(got)
                self.pressed = (x, y, len(self.levels) > n)   # (a submenu opened: over the item on a narrow screen)
            elif got[1] == self.bar and self.levels:
                self.close()
            else:
                self.open(got[1])
                self.pressed = (x, y, True)
            return USED
        if not self.active and self.pressed is None:
            return None
        if kind == "release":
            held, self.pressed = self.pressed, None
            if not self.active or held is None:
                return USED
            moved, got = (x, y) != held[:2], self.hit(x, y)
            if got is None:
                if moved:
                    self.close()
            elif got[0] == "menu_item" and (moved or not held[2]):
                item = self.levels[got[1]].items[got[2]]
                self.over(got)
                if usable(item) and item.submenu is None:
                    self.close()
                    return item
            return USED
        if kind == "drag":
            if self.active and self.pressed is not None and (x, y) != self.pressed[:2] and (got := self.hit(x, y)) is not None:
                if got[0] != "menu":
                    self.over(got)
                elif got[1] != self.bar or not self.levels:
                    self.open(got[1])
            return USED
        if not self.active:                # the wheel, after a press that closed the menu
            return None
        if kind in ("wheel_up", "wheel_down") and self.levels:
            self.step(1 if kind == "wheel_down" else -1, wrap=False)
        return USED
