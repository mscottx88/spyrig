"""Keysets: every command with its keys, the built-in keysets (Default, Vim, Arrows), the key pressed turned into the
command's own key, and the texts that name keys. Pure: it reads and writes no file.

A command is known everywhere in the app by one key, its own ("pgdn" for the next page, "g" for the gauge), whatever the
user presses for it: a keyset is a table for each screen from the key pressed to that one, applied once, before any screen
sees the key (Dashboard.press). The handlers compare the commands' own keys and never ask which keyset is active.
A key hint clicked and a menu's item name a command already, so they are not translated."""
from __future__ import annotations

import re
from functools import lru_cache
from typing import NamedTuple

BUILT_IN = ("Default", "Vim", "Arrows")
PLAIN = BUILT_IN[0]
UNBOUND = "unbound"      # what a key the active keyset gives no command arrives as: no screen's key
FIXED = ("up", "down", "left", "right", "enter", "esc", "next")   # with no command of a keyset's they keep their own

# ---------- the screens a command works on (Dashboard.screen_name) ----------
# "+find": a text pane's with a find kept, where ] and [ step through its matches instead of the sessions
FIND = "+find"
_GRID = ("grid", "grid:tree", "tree", "tree:process", "part")
_PROC = ("process", "process:tree", "process:detail", "process:tree:detail")
FINDS = ("process:detail", "process:tree:detail")
_PROC_FIND = tuple(s + FIND for s in FINDS)
MAIN = (*_GRID, *_PROC, *_PROC_FIND)
_LISTS = ("sessions", "overview", "waits", "timeline", "layouts", "keysets")
_GROUPED = ("help", "settings", "info")
_TREE = ("tree", "tree:process")
WINDOWS = "windows:many"
ALL = (*MAIN, *_LISTS, *_GROUPED, "info:details", "viewer")


class Command(NamedTuple):
    id: str             # as a saved keyset names it: never renamed
    name: str           # as the user reads it
    key: str            # its own key, the one the handlers compare
    keys: tuple         # Default's keys for it, the one shown first
    screens: tuple


_C = Command
COMMANDS = (
    _C("up", "Up", "up", ("up", "k"), ALL), _C("down", "Down", "down", ("down", "j"), ALL),
    _C("left", "Left, fold", "left", ("left", "h"), ALL), _C("right", "Right, unfold", "right", ("right", "l"), ALL),
    _C("first", "First", "home", ("home", "<"), ALL), _C("last", "Last", "end", ("end", "G"), ALL),
    _C("page_down", "Page down", "pgdn", ("pgdn", "n"), ALL), _C("page_up", "Page up", "pgup", ("pgup", "p"), ALL),
    _C("half_down", "Half a page down", "half_down", (), ALL), _C("half_up", "Half a page up", "half_up", (), ALL),
    _C("next", "Next window or group", "next", ("next",), ALL), _C("previous", "Previous window or group", "prev", ("prev",), ALL),
    _C("open", "Open, choose", "enter", ("enter",), ALL), _C("back", "Back", "esc", ("esc",), ALL),
    _C("close", "Close, quit", "q", ("q", "Q"), (*ALL, WINDOWS)), _C("search", "Search, filter, find", "/", ("/",), ALL),
    _C("find_next", "Next match", "]", ("]",), (*_PROC_FIND, "info:details", "viewer")),
    _C("find_previous", "Previous match", "[", ("[",), (*_PROC_FIND, "info:details", "viewer")),
    _C("menu", "Menu bar", "f10", ("f10",), (*ALL, WINDOWS)), _C("help", "Help", "?", ("?",), ALL),
    _C("record", "Record the screen", "R", ("R",), ALL), _C("window_mode", "Window mode", "W", ("W",), (*ALL, WINDOWS)),
    _C("dock_left", "Dock left", "ctrl_left", ("ctrl_left",), ALL), _C("dock_right", "Dock right", "ctrl_right", ("ctrl_right",), ALL),
    _C("maximize", "Maximize or expand", "ctrl_up", ("ctrl_up",), ALL),
    _C("restore", "Restore or collapse", "ctrl_down", ("ctrl_down",), ALL),
    # the session's window, the process windows
    _C("zoom", "Zoom", "z", ("z",), (*MAIN, "info", "info:details")),
    _C("tree", "Process tree", "v", ("v",), MAIN), _C("active_only", "Hide finished", "f", ("f",), MAIN),
    _C("gauge", "Token gauge", "g", ("g",), MAIN), _C("theme", "Next theme", "t", ("t", "T"), MAIN),
    _C("wrap", "Wrap lines", "u", ("u",), (*MAIN, "viewer")), _C("wrap_viewer", "Wrap lines (viewer)", "w", ("w",), ("viewer",)),
    _C("pause", "Pause", " ", (" ",), MAIN), _C("refresh", "Refresh now", "r", ("r",), MAIN),
    _C("faster", "Refresh faster", "}", ("}",), MAIN), _C("slower", "Refresh slower", "{", ("{",), MAIN),
    _C("fold", "Fold or unfold the group", " ", (" ",), _GROUPED),
    _C("fold_all", "Fold all", "-", ("-",), (*_TREE, *_GROUPED)), _C("unfold_all", "Unfold all", "=", ("=", "+"), (*_TREE, *_GROUPED)),
    _C("view", "Transcript or log", "e", ("e",), (*MAIN, "viewer")), _C("editor", "Open in VS Code", "E", ("E",), ("viewer",)),
    _C("copy", "Copy", "y", ("y",), (*MAIN, "viewer", "info", "info:details")),
    _C("copy_path", "Copy the output path", "Y", ("Y",), ("info", "info:details")),
    # the screens and the sessions
    _C("settings", "Settings", "o", ("o", ","), (*MAIN, "settings")), _C("info", "Info", "i", ("i",), (*MAIN, "info", "info:details")),
    _C("sessions", "Sessions", "s", ("s",), (*MAIN, "sessions")), _C("overview", "Overview", "m", ("m",), (*MAIN, "overview")),
    _C("history", "History", "H", ("H",), (*MAIN, "timeline")), _C("waiting", "Waiting on you", "w", ("w",), (*MAIN, "waits")),
    _C("layouts", "Saved layouts", "L", ("L",), (*MAIN, "layouts")), _C("keysets", "Keysets", "K", ("K",), (*MAIN, "keysets")),
    _C("next_waiting", "Next waiting on you", "!", ("!",), (*MAIN, "waits")),
    _C("acknowledge", "Acknowledge", "a", ("a",), (*MAIN, "waits")),
    _C("next_session", "Next session", "]", ("]",), (*_GRID, *_PROC)),
    _C("previous_session", "Previous session", "[", ("[",), (*_GRID, *_PROC)),
    _C("last_session", "Last session", "`", ("`",), MAIN),
    _C("dead_sessions", "Show or hide dead sessions", "d", ("d",), ("sessions",)),
    _C("screensaver", "Screensaver", "Z", ("Z",), MAIN), _C("about", "About spyrig", "A", ("A",), MAIN),
    _C("layout_save", "Save the layout", "s", ("s",), ("layouts",)), _C("layout_copy", "Copy the layout", "c", ("c",), ("layouts",)),
    _C("layout_rename", "Rename the layout", "r", ("r",), ("layouts",)),
    _C("layout_delete", "Delete the layout", "d", ("d",), ("layouts",)),
    # window mode
    *(_C(f"window_{i}", name, k, (k,), (WINDOWS,)) for i, name, k in (
        ("layout", "Next arrangement", "a"), ("tile", "Tile", "t"), ("columns", "Columns", "v"), ("rows", "Rows", "o"),
        ("cascade", "Cascade", "c"), ("cascade_all", "Cascade all", "C"), ("stack", "Stack", "s"), ("unstack", "Unstack", "e"),
        ("minimize", "Minimize", "m"), ("maximize", "Maximize or restore", "x"), ("close", "Close the window", "w"),
        ("minimize_all", "Minimize all", "M"), ("undo", "Undo", "z"), ("reset", "Reset", "r"),
        ("dock", "Dock into the previous window", "d"), ("undock", "Undock", "u"),
        ("next", "Next pane or window", "next"), ("previous", "Previous pane or window", "prev"),
        ("dock_left", "Dock left (window mode)", "ctrl_left"), ("dock_right", "Dock right (window mode)", "ctrl_right"),
        ("grow", "Maximize or expand (window mode)", "ctrl_up"), ("shrink", "Restore or collapse (window mode)", "ctrl_down"),
        ("narrower", "Narrower", "shift_left"), ("wider", "Wider", "shift_right"),
        ("lower", "Less high", "shift_up"), ("higher", "Higher", "shift_down"))),
    *(_C(f"window_{k}", f"Move {k}", k, (k, v), (WINDOWS,)) for k, v in (("up", "k"), ("down", "j"), ("left", "h"), ("right", "l"))),
    _C("window_done", "Leave window mode", "esc", ("esc",), (WINDOWS,)),
)
BY_ID = {c.id: c for c in COMMANDS}
WINDOW_KEYS = frozenset(c.key for c in COMMANDS if WINDOWS in c.screens)   # window mode's own: they never mean a screen's there

# what each built-in keyset changes of Default. A command's first key is the one shown
PRESETS: dict[str, dict[str, tuple]] = {
    "Default": {},
    "Vim": {"first": ("g", "home"), "last": ("G", "end"), "half_down": ("\x04",), "half_up": ("\x15",),
            # PgDn and PgUp are shown: VS Code's terminal keeps Ctrl+F for itself
            "page_down": ("pgdn", "\x06"), "page_up": ("pgup", "\x02"),
            "find_next": ("n", "]"), "find_previous": ("N", "["), "menu": (":", "f10"), "gauge": ("b",),
            "window_dock_left": ("H", "ctrl_left"), "window_dock_right": ("L", "ctrl_right"),
            "window_grow": ("K", "ctrl_up"), "window_shrink": ("J", "ctrl_down")},
    "Arrows": {"first": ("home",), "menu": ("\\", "f10"),
               "dock_left": ("<", "ctrl_left"), "dock_right": (">", "ctrl_right"),
               "maximize": ("^", "ctrl_up"), "restore": ("_", "ctrl_down"),
               "window_dock_left": ("<", "ctrl_left"), "window_dock_right": (">", "ctrl_right"),
               "window_grow": ("^", "ctrl_up"), "window_shrink": ("_", "ctrl_down")},
}

# ---------- a key's name ----------
NAMES = {"up": "↑", "down": "↓", "left": "←", "right": "→", "pgup": "PgUp", "pgdn": "PgDn", "home": "Home", "end": "End",
         "next": "Tab", "prev": "Shift+Tab", "enter": "Enter", "esc": "Esc", "f10": "F10", " ": "Space", "\x7f": "Backspace",
         **{f"{m}_{w}": f"{m.title()}+{a}" for m in ("ctrl", "shift")
            for w, a in (("up", "↑"), ("down", "↓"), ("left", "←"), ("right", "→"))},
         **{chr(c): f"Ctrl+{chr(c + 64)}" for c in range(1, 27)}}
_KEYS = {v.lower(): k for k, v in NAMES.items()}


def key_name(k: str) -> str:
    """A key as the user reads it, and as a saved keyset spells it: "Ctrl+D", "Space", "PgDn", "g"."""
    return NAMES.get(k, k)


def read_key(s) -> str | None:
    """The key a saved keyset spells (key_name the other way); None: not a key."""
    if not isinstance(s, str) or not s:
        return None
    if len(s) == 1 and s not in "↑↓←→":
        return s if s.isprintable() and not s.isspace() and not s.isdigit() else None   # (a digit picks a row, always)
    return _KEYS.get(s.lower())


# ---------- a keyset ----------
class Keyset:
    """A keyset ready to use: `tables`, for each screen the key pressed to the command's own key (None for Default: every
    key is what it is)."""

    def __init__(self, name: str, base: str = PLAIN, changes: dict | None = None):
        self.name, self.base, self.changes = name, base, changes or {}
        preset = PRESETS[base]
        self.keys = {c.id: tuple(self.changes.get(c.id, preset.get(c.id, c.keys))) for c in COMMANDS}
        # a key two commands claim on a screen is the user's change's first, then the built-in keyset's, then Default's
        rank = lambda c: 0 if c.id in self.changes else 1 if c.id in preset else 2
        self.maps: dict[str, dict] = {s: {} for s in (*ALL, WINDOWS)}
        for c in sorted(COMMANDS, key=rank):
            for s in c.screens:
                for k in self.keys[c.id]:
                    self.maps[s].setdefault(k, c.key)
        for s, m in self.maps.items():
            for k in FIXED:
                m.setdefault(k, k)
        # help docked hands a key it has no use for back to the window behind, so there the main screen's keys go on
        self.maps["help"] = {**{k: c for k, c in self.maps["grid"].items() if c not in self.maps["help"].values()}, **self.maps["help"]}
        self.plain = name == PLAIN
        self._under: dict[str, dict] = {}

    def windows_map(self, under: str) -> dict:
        """Window mode's keys over screen `under`: a key that is not window mode's is the screen's, unless what it does
        there would be taken for a command of window mode."""
        got = self._under.get(under)
        if got is None:
            rest = self.maps.get(under, self.maps["grid"])
            got = self._under[under] = {**{k: c for k, c in rest.items() if c not in WINDOW_KEYS}, **self.maps[WINDOWS]}
        return got

    def shown(self, c: Command, screen: str) -> str | None:
        """The key shown for a command: the first of its keys that does it on `screen`; None: it has none there."""
        m = self.maps.get(screen) or self.maps["grid"]
        return next((k for k in self.keys[c.id] if m.get(k) == c.key), None)


BUILT = {name: Keyset(name, name) for name in BUILT_IN}


def read_keyset(name: str, rec) -> Keyset:
    """A saved keyset, {"from": the built-in one it was made from, "keys": {command id: [keys]}}, read leniently: a command
    this version does not have and a key it cannot read are passed over (they stay in the file)."""
    rec = rec if isinstance(rec, dict) else {}
    base, keys = rec.get("from"), rec.get("keys")
    changes = {}
    for cid, spelled in keys.items() if isinstance(keys, dict) else ():
        if cid in BY_ID and isinstance(spelled, list):
            got = [k for k in map(read_key, spelled) if k is not None]
            if got or not spelled:
                changes[cid] = tuple(dict.fromkeys(got))
    return Keyset(name, base if isinstance(base, str) and base in PRESETS else PLAIN, changes)


class _Active:
    """The keyset in use, one for the whole app. `rev` goes up with each switch: a cache of drawn keys takes it in its key."""
    now: Keyset = BUILT[PLAIN]
    rev = 0


ACTIVE = _Active()


def use(ks: Keyset) -> None:
    ACTIVE.now, ACTIVE.rev = ks, ACTIVE.rev + 1


def command(k: str, screen: str, under: str = "grid") -> str:
    """The key pressed as the command's own key, on `screen` (window mode's: over screen `under`)."""
    ks = ACTIVE.now
    if ks.plain:
        return k
    raw = getattr(k, "raw", k)          # (the letter itself, where the key reader made a move of it)
    if len(raw) == 1 and "0" <= raw <= "9":
        return k
    m = ks.windows_map(under) if screen == WINDOWS else ks.maps.get(screen) or ks.maps["grid"]
    return m.get(raw, UNBOUND)


# ---------- texts that name keys ----------
# A text names a command's key as «key», the key as Default has it, and is drawn with the active keyset's:
#   «n»        the key shown for what n does on the text's screen ("grid", or the one the text is drawn on)
#   «n@help»   ... for what n does on that screen
#   «n|next»   with Default these words instead of the key's name
#   «*n»       every key of it, "or" between them; several keys, with spaces between them, too: «*n p|n / p»
# The keys with a name of their own (Esc, Tab, PgDn, F10, Ctrl+arrows ...) need no mark. With Default a text comes out as
# written, less its marks.
_NAMED = {**{NAMES[k]: (k,) for k in ("up", "down", "left", "right", "pgup", "pgdn", "home", "end", "next", "prev", "enter", "esc", "f10",
                                     *(f"ctrl_{w}" for w in ("up", "down", "left", "right")),
                                     *(f"shift_{w}" for w in ("up", "down", "left", "right")))},
          "⏎": ("enter",), "Ctrl+arrows": ("ctrl_left", "ctrl_right", "ctrl_up", "ctrl_down"),
          "Shift+arrows": ("shift_left", "shift_right", "shift_up", "shift_down")}
_MARK = re.compile(r"«(\*?)(.[^«»@|]*)(?:@([^«»|]+))?(?:\|([^«»]*))?»")
_WORDS = re.compile(r"(?<![\w+])(?:" + "|".join(re.escape(w) for w in sorted(_NAMED, key=len, reverse=True)) + r")(?!\w)")
NO_KEY = "no key"


@lru_cache(maxsize=None)
def command_at(key: str, screen: str) -> Command | None:
    """The command `key` (as Default has it) is on `screen`, else on the main screen, else wherever it is one."""
    own = [c for c in COMMANDS if key in c.keys or key == c.key]
    return next((c for s in (screen, "grid") for c in own if s in c.screens), own[0] if own else None)


def _name(keys: tuple, screen: str, text: str, every: bool = False) -> str:
    """What stands for Default's `keys` with the active keyset: `text` itself while they are the keys shown for it (`every`:
    while its commands have Default's keys)."""
    ks, out = ACTIVE.now, []
    cs = [command_at(k, screen) for k in keys]
    if None in cs:
        return text
    if every:
        if all(ks.keys[c.id] == c.keys for c in cs):
            return text
        names = [[key_name(k) for k in ks.keys[c.id]] or [NO_KEY] for c in cs]
        return "  or  ".join(names[0]) if len(cs) == 1 else " ".join("/".join(n) for n in names)
    out = [ks.shown(c, screen if screen in c.screens else c.screens[0]) for c in cs]
    return text if out == list(keys) else " ".join(NO_KEY if k is None else key_name(k) for k in out)


@lru_cache(maxsize=4096)
def _shown(text: str, screen: str, rev: int) -> str:
    plain = ACTIVE.now.plain

    def marked(m) -> str:
        every, key, at, words = m.groups()
        if plain:
            return key if words is None else words
        keys = _NAMED.get(key) or tuple(BY_ID[x].key if x in BY_ID else read_key(x) or x for x in key.split(" "))
        return _name(keys, at or screen, key if words is None else words, bool(every))
    if plain:
        return _MARK.sub(marked, text)
    words = lambda s: _WORDS.sub(lambda m: _name(_NAMED[m.group()], screen, m.group()), s)
    out, at = [], 0
    for m in _MARK.finditer(text):
        out += [words(text[at:m.start()]), marked(m)]
        at = m.end()
    return "".join([*out, words(text[at:])])


def shown(text: str, screen: str = "grid") -> str:
    """`text`, drawn on `screen`, with the active keyset's keys for the ones it names."""
    return _shown(text, screen, ACTIVE.rev)


def unmarked(text: str) -> str:
    """`text` as it is with Default, whatever keyset is active."""
    return _MARK.sub(lambda m: m.group(2) if m.group(4) is None else m.group(4), text)


def hint_key(own: str, screen: str) -> str | None:
    """The key shown on `screen` for the command whose own key is `own`; None: it has none there."""
    ks = ACTIVE.now
    m = ks.windows_map("grid") if screen == WINDOWS else ks.maps.get(screen) or ks.maps["grid"]
    for c in COMMANDS:
        if c.key == own and screen in c.screens and (k := next((k for k in ks.keys[c.id] if m.get(k) == own), None)) is not None:
            return k
    return None
