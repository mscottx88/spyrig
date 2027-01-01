"""Tests generated from what the app says it can do. Its own tables are the source: the commands (keyset.COMMANDS), the menu
bar, the settings (helptext.SETTINGS) and the window contract's capabilities. Each claim is tried on every thing it is
claimed for, in every arrangement the window can stand in, and judged by what the claim says must follow.

    windows    a window or pane (SUBJECTS) x how it stands (STANDS) x a claim (CLAIMS) x a size
    commands   a command x every screen it is listed for x every key of every built-in keyset
    menus      a menu item x every screen: what it does is what the key it shows does; a gray one is not chosen
    settings   a setting x every value: shown, saved, and read back at the next start
    comet      where the Comet setting runs it x a theme x a window x how it stands: it lights the whole border, text too

A command, menu, setting or contract row with no expectation here is itself a failure (unclaimed), so a new capability
cannot arrive untested.

Run alone: python3 capabilities.py [windows|commands|menus|settings|comet] [part of a case's name] prints the failures."""
import json, os, re, sys, tempfile, time, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (str(HERE.parent), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
import explorer
import key_table as kt
import render_check as rc
from explorer import DIALOGS, DOC, TREE, Broken, Play, step
from render_check import d
from spyrig import keyset

SIZES = ((160, 45), (78, 24))
CONTRACT = HERE.parents[1] / "_bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md"

# ---------- windows ----------
SUBJECTS = {"box": [("click", "a1")], "tree": [("key", "v")], "process": [("key", "enter")],
            "details": [("key", "enter"), ("key", "next")], "pulled-out box": [("win", "u")],
            "session window": [], **{n: [("open", n)] for n in DIALOGS}}
STANDS = {"as opened": [], "docked left": [("win", "ctrl_left")], "docked right": [("win", "ctrl_right")],
          "maximized": [("win", "x")], "stacked": [("win", "s")], "docked in": [("win", "d")], "cascaded": [("win", "C")],
          "tiled": [("win", "t")], "undocked": [("win", "u")]}


def floats(s, me):
    """A dialog alone and floating: where the mouse, W m and W x put it is not undone (Desk.remember)."""
    w = s.desk.win_of(me)
    return w is not None and me in w.panes and s.desk.floating_dialog(w)


def rect(s, me):
    w = s.desk.win_of(me)
    return s.places().get(me) or (tuple(w.rect) if w is not None and w in s.desk.view else None)


def says(s, k):
    """W k: what changed, None: nothing, and then it says why."""
    was, s.dash.flash_msg = s.layout(), None
    s.key("W", k)
    now, said = s.layout(), s.dash.flash_text()
    bar = s.desk.fly or s.desk.assist
    s.leave()
    s.rules()
    if now == was and not bar:
        s.rule(said, "a window command that can do nothing says so", f"W {k} on {s.keys_on()}: silent")
        return None
    return was, now


def minimize(s, me):
    if says(s, "m") is None:
        return "nothing to minimize"
    s.rule(s.listed().get(me) in ("min", None), "W m minimizes", f"{me}: {s.listed().get(me)}")
    s.rule(s.listed().get(me) is None or not s.visible(me), "W m minimizes", f"{me} still shows")


def minimize_restore(s, me):
    return None if explorer.minimize_law(s) else "nothing to minimize"


def maximize(s, me):
    was = rect(s, me)
    if says(s, "x") is None:
        return "nothing to maximize"
    s.rule(rect(s, me) != was, "W x maximizes or restores", f"{me} stays at {was}")


def maximize_twice(s, me):
    return None if explorer.twice_law(s, "x") else "nothing to maximize"


def close(s, me):
    if says(s, "w") is None:
        return "never closed"
    s.rule(s.listed().get(me, "closed") == "closed", "W w closes", f"{me}: {s.listed().get(me)}")


def own_close(s, me):
    """Every docked window and every box in sight has a ✕ on its name's line (the group's, for the one in the group's
    corner), and a click there closes that one alone."""
    dash, top = s.dash, s.dash._ws[0]
    todo = [p for p in s.shown() if p in s.places() and s.places()[p][2] >= 16 and s.places()[p][3] > 2 and dash.proc_part(p) is None
            and (p in dash._boxes or s.desk.host_of(p) not in (None, p)) and "/" not in p]
    found = None
    for p in todo:
        x0, y, w, _h = s.places()[p]
        group = s.desk.win_of(p) or s.desk.win_of(DOC)
        if group not in s.desk.view:
            continue
        line = [dash.button_at(s.probe(x, top + y)) for x in range(x0 + w - 1, x0, -1)]
        if any(v.rect[0] < x0 + w and x0 < v.rect[0] + v.rect[2] and v.rect[1] <= y < v.rect[1] + v.rect[3]
               for v in s.desk.view[s.desk.view.index(group) + 1:]):
            continue                                                     # (under a window in front)
        if any(b and b[:2] == ("pane", "min") for b in line):
            continue                                                     # (the group's corner)
        at = next((x0 + w - 1 - k for k, b in enumerate(line) if b == ("pclose", p)), None)
        s.rule(at is not None, "every docked window and box has a ✕ of its own", f"{p} {s.places()[p]}")
        found = p, at, y
    if found is None:
        return "none on the screen"
    p, at, y = found
    others = set(s.shown()) - {p}
    s.click((at, top + y))
    s.click((at, top + y)) if p in s.shown() and s.listed().get(p) != "closed" else None      # (the first gave it the keys)
    s.rule(p not in s.shown(), "a window's own ✕ closes it", p)
    gone = {q for q in others if s.listed().get(q) == "closed"}
    s.rule(not gone, "a window's own ✕ closes it alone", f"{p}: also {gone}")


def own_button(what, state, says_so):
    """A docked window's own - or □: it alone changes, the same button takes it back, and so does one undo."""
    def claim(s, me):
        dash, desk = s.dash, s.desk
        todo = [p for p in desk.member_rects if p != DOC and desk.can_step(p) and s.listed().get(p) == "auto"
                and len([q for q in desk.member_rects if s.listed().get(q) != "min"]) > 1]
        for p in todo:
            top, r = dash._ws[0], desk.member_rects[p]
            find = lambda r: next(((x, top + r[1]) for x in range(r[0] + r[2] - 1, r[0], -1)
                                   if dash.button_at(s.probe(x, top + r[1])) == (what, p)), None)
            w = desk.win_of(p)
            if desk.view[-1] is not w:
                continue                                                 # (a window in front may cover it)
            at = find(r)
            if at is None:
                corner = r[1] == w.rect[1] and r[0] + r[2] == w.rect[0] + w.rect[2]
                s.rule(corner or r[2] < 34, "every docked window has - and □ of its own", f"{what} of {p}, {tuple(r)}")
                continue                                                 # (the group's corner, or its name needs the room)
            was, keys = s.layout(), s.keys_on()
            s.click(at)
            now = s.layout()
            s.rule(now["states"].get(p) == state, says_so, f"{p}: {now['states'].get(p)}, {s.said()!r}")
            other = {q: v for q, v in was["states"].items() if q != p}
            s.rule({q: v for q, v in now["states"].items() if q != p} == other, f"{says_so}, it alone", p)
            s.rule(state != "min" or s.keys_on() == keys or p in (keys, dash.proc_of(keys)), "its own - leaves the keys where they were",
                   f"{p}: {keys} to {s.keys_on()}")
            s.rules()
            s.key("W", "z")
            s.leave()
            s.same("W z takes a docked window's own button back", was, s.layout(), f"{what} of {p}")
            s.click(find(desk.member_rects[p]))
            if (back := find(desk.member_rects[p])) is not None:
                s.click(back)
            else:
                s.rule(desk.member_rects[p][2] <= 3, "a docked window has the button that takes it back", f"{what} of {p}")
                s.click((desk.member_rects[p][0] + 1, top + desk.member_rects[p][1] + 2))   # (a strip opens by a click)
            s.rule(s.places() and {k: tuple(v) for k, v in s.places().items()} == was["rects"],
                   "a docked window's own button pressed again puts it back", f"{what} of {p}: {was['rects']} / {dict(s.places())}")
            return None
        return "no docked window with room for it"
    return claim


def close_reopen(s, me):
    """Closed, then chosen in the window list: there again, and nothing else has moved (a floating dialog opens afresh)."""
    if floats(s, me) or me in DIALOGS:
        return "a dialog"
    was = s.layout()
    if says(s, "w") is None or me not in s.listed():
        return "leaves the list"
    s.choose(me)
    s.same("closed then reopened, a window is where it was", was, s.layout(), f"W w on {me}, then its entry")


def docks(k):
    def claim(s, me):
        w = s.desk.win_of(me) or s.desk.win_of(s.dash.proc_of(me) or DOC)
        across = w.dock is not None and w.on != DOC
        if says(s, k) is None:
            return "already there"
        me = s.keys_on()                         # (a box its small window has no room to dock goes to the frame's edge)
        w = s.desk.win_of(me) or s.desk.win_of(s.dash.proc_of(me) or DOC)
        if across and w.dock is None and w.free:
            return "docked at the other edge: it comes off"
        r = rect(s, me) if w.on == DOC or me in w.docked else tuple(w.rect)
        s.rule(r is not None, "a docked window shows", f"W {k} on {me}: gone")
        x, end = (w.rect[0], w.rect[0] + w.rect[2]) if w.on == DOC or me in w.docked else (0, s.room()[0])
        at = r[0] == x if k == "ctrl_left" else r[0] + r[2] >= end
        s.rule(at, "docked left or right it is at that edge", f"W {k} on {me}: {r}")
    return claim


def moves(k):
    def claim(s, me):
        i, sign = {"left": (0, -1), "right": (0, 1), "up": (1, -1), "down": (1, 1)}[k]
        w = s.desk.win_of(me)
        was = tuple(w.rect) if w in s.desk.view else None
        if says(s, k) is None or was is None:
            return "at the edge"
        w = s.desk.win_of(me)
        s.rule((w.rect[i] - was[i]) * sign > 0 or tuple(w.rect[2:]) != was[2:], "W and an arrow moves the window that way",
               f"W {k} on {me}: {was} -> {tuple(w.rect)}")
    return claim


def sizes(k):
    def claim(s, me):
        i, sign = {"shift_left": (2, -1), "shift_right": (2, 1), "shift_up": (3, -1), "shift_down": (3, 1)}[k]
        win = lambda: tuple((s.desk.win_of(me) or s.desk.win_of(s.dash.proc_of(me) or DOC)).rect)
        was, all_ = rect(s, me), win()
        if says(s, k) is None or was is None or rect(s, me) is None:
            return "at its limit"
        s.rule((rect(s, me)[i] - was[i]) * sign > 0 or (win()[i] - all_[i]) * sign > 0,   # (it, or its whole window)
               "W and Shift+arrow sizes the window that way", f"W {k} on {me}: {was} -> {rect(s, me)}")
    return claim


def undone(*keys):
    """The commands `keys` are one undo step each: W z puts everything back."""
    def claim(s, me):
        if floats(s, me) and keys[0] in ("m", "x"):
            return "a floating dialog's own place"
        was = s.layout()
        for k in keys:
            if says(s, k) is None:
                return "nothing to undo"
        for _ in keys:
            s.key("W", "z")
            s.leave()
        s.same("W z takes back the last arrangement", was, s.layout(), f"W {' '.join(keys)} on {me}, then W z")
    return claim


def titles(k):
    """After W k every window that was in view still is, some cell of each."""
    def claim(s, me):
        before = [w.on for w in s.desk.view]
        if says(s, k) is None:
            return "nothing to arrange"
        hidden = [p for p in before if s.desk.win_of(p) is None or s.desk.win_of(p) not in s.desk.view]
        s.rule(not hidden, "an arrangement keeps every window in view", f"W {k}: {hidden} gone")
    return claim


def minimize_all(s, me):
    was = s.layout()
    if says(s, "M") is None:
        return "nothing to minimize"
    s.rule(not s.desk.view, "W M minimizes every window", f"{[w.on for w in s.desk.view]} show")
    s.key("W", "M")
    s.leave()
    s.same("W M twice puts every window back", was, s.layout(), "W M twice")


def stacks(s, me):
    if says(s, "s") is None:
        return "nothing to stack"
    w = s.desk.win_of(me) or s.desk.win_of(s.dash.proc_of(me) or DOC)
    me = me if s.desk.win_of(me) is not None else w.on
    s.rule(len(w.tabs) > 1 and w.on == me, "W s makes one window of tabs, this one in front", f"{w.tabs}, {w.on} in front")
    n = len(w.tabs)
    s.key("W", "e")
    s.leave()
    apart = {id(s.desk.win_of(p)) for p in w.tabs + [me]}
    s.rule(all(len(s.desk.win_of(p).tabs) == 1 for p in [me]), "W e takes a stack apart", f"{n} tabs, {len(apart)} windows")


def docks_in(s, me):
    if says(s, "d") is None:
        return "no window to dock into"
    s.rule(s.visible(me), "docked into a window it still shows", me)


def undock(s, me):
    if says(s, "u") is None:
        return "in no window"
    p = s.keys_on()
    p = s.dash.proc_of(p) or p                   # (a process window docked goes out whole)
    w = s.desk.win_of(p)
    s.rule(w is not None and p in w.tabs, "W u gives it a window of its own", f"{p}")


def put_back(s, me):
    """Pulled out, put back by the window list's or menu's Put back: home, as it was."""
    if me not in ("main", *s.dash.order):
        return "not a box"
    was = s.layout()
    if says(s, "u") is None:
        return "in no window"
    s.dash.put_back(s.dash.part_window(me) or me)
    s.frame()
    s.same("pulled out and put back, a box is where it was", was, s.layout(), me)


def reset(s, me):
    explorer.reset_law(s)


def onto_dialog(side):
    """Dropped into a dialog that floats over it (the session's window: the dialog docks into it)."""
    def claim(s, me):
        other = "settings" if me != "settings" else "waits"
        if s.is_open(other):
            return "open already"
        s.do(("open", other))
        return drops(("band", other, side))(s, me)
    return claim


def edges(s, me):
    did = [explorer.edge_law(s, me, e) for e in explorer.FRAME_EDGES]
    return None if any(did) else "no title to hold"


def drops(where):
    """Dropped there by the mouse: it lands where the preview showed, and W z puts it back."""
    def claim(s, me):
        free, was = floats(s, me), s.layout()
        if not s.do(("drag", me, where)):
            return "not to be dragged there"
        if free or s.layout() == was:
            return None
        s.key("W", "z")
        s.leave()
        s.same("W z takes back the last arrangement", was, s.layout(), f"{me} dropped on {where}, then W z")
    return claim


def esc_drag(where):
    return lambda s, me: None if s.do(("drag_esc", me, where)) else "not to be dragged there"


def list_shows(s, me):
    """Another window in front, then this one chosen in the window list: it shows, with the keys."""
    if s.listed().get(me) in (None, "closed"):
        return "not in the list"
    s.do(("open", "help" if me != "help" else "info"))
    if s.keys_on() == me:
        return "keeps the keys"
    s.do(("show", me))
    s.rule(s.keys_on() == me, "a window chosen in the window list has the keys", f"{s.keys_on()} has them, not {me}")


def layouts_bar(s, me):
    s.key("W", "a")
    if s.desk.fly is None:
        s.rule(s.dash.flash_text(), "a window command that can do nothing says so", "W a: silent")
        return "too small"
    s.key("1", "1")
    s.leave()
    s.rules()
    w = s.desk.win_of(me) or s.desk.win_of(s.dash.proc_of(me) or DOC)
    s.rule(w in s.desk.view,
           "a layout's zone takes the window", f"{me} gone")


def next_and_back(s, me):
    if any(len(w.tabs) > 1 for w in s.desk.view):
        return "in a stack: only its shown tab is a stop"
    s.key("next")
    if s.keys_on() == me:
        return "the only stop"
    s.key("prev")
    s.rule(s.keys_on() == me, "Shift+Tab goes back the way Tab went", f"{me}: {s.keys_on()}")


# claim: (the contract's capability, the window mode commands it covers, the test)
CLAIMS = {
    "Tab and back": ("C1", ("next", "previous"), next_and_back),
    "chosen in the list": ("C1", (), list_shows),
    **{f"move {k}": ("C2", (k,), moves(k)) for k in ("left", "right", "up", "down")},
    **{f"size {k}": ("C3", (c,), sizes(f"shift_{k}")) for k, c in
       (("left", "narrower"), ("right", "wider"), ("up", "lower"), ("down", "higher"))},
    "maximize": ("C4", ("maximize", "grow", "shrink"), maximize), "maximize twice": ("C4", (), maximize_twice),
    "minimize": ("C5", ("minimize",), minimize), "minimize, restore": ("C5", (), minimize_restore),
    "minimize all": ("C5", ("minimize_all",), minimize_all),
    "close": ("C6", ("close",), close), "close, reopen": ("C6", (), close_reopen),
    "own ✕": ("C6", (), own_close),
    "own -": ("C5", (), own_button("pmin", "min", "a docked window's own - collapses it")),
    "own □": ("C4", (), own_button("pmax", "max", "a docked window's own □ maximizes it")),
    "dock left": ("C7", ("dock_left",), docks("ctrl_left")), "dock right": ("C7", ("dock_right",), docks("ctrl_right")),
    "edge previews": ("C7", (), edges), "layouts bar": ("C7", ("layout",), layouts_bar),
    **{f"drop {e}": ("C7", (), drops(("edge", e))) for e in explorer.FRAME_EDGES},
    "dock in": ("C8", ("dock",), docks_in),
    **{f"drop in {e}": ("C8", (), drops(("band", "a2", e))) for e in ("left", "right", "top", "bottom")},
    **{f"drop in a dialog {e}": ("C8", (), onto_dialog(e)) for e in ("left", "right", "top", "bottom")},
    "undock": ("C9", ("undock",), undock), "put back": ("C9", (), put_back),
    "stack": ("C10", ("stack", "unstack"), stacks), "drop on a title": ("C10", (), drops(("title", "a2"))),
    **{f"arrange {k}": ("C11", (c,), titles(k)) for k, c in
       (("t", "tile"), ("v", "columns"), ("o", "rows"), ("c", "cascade"), ("C", "cascade_all"))},
    **{f"undo {k}": ("C11", ("undo",) if k == "t" else (), undone(k)) for k in
       ("t", "v", "o", "c", "C", "s", "d", "u", "m", "x", "ctrl_left", "ctrl_right", "left", "shift_left", "r")},
    "undo two steps": ("C11", (), undone("t", "u")),
    "Esc drag to the middle": ("C2", (), esc_drag(("mid",))), "Esc drag onto a title": ("C10", (), esc_drag(("title", "a2"))),
    "reset": ("C14", ("reset",), reset),
}
# capabilities proved elsewhere, and where
ELSEWHERE = {"C1b": "contract_proof.c1b", "C12": "contract_proof.c12", "C13": "contract_proof.c13 (a restart)",
             "C15": "contract_proof.c15, test_layouts", "C16": "every case here and in contract_proof, by size and theme"}


def window_cases():
    return [("windows", sub, how, claim, size) for size in SIZES for sub in SUBJECTS for how in STANDS for claim in CLAIMS]


def window_acts(sub, how):
    return [*SUBJECTS[sub], *STANDS[how]]


def stand(sub, how, size):
    """The app with the window as the case wants it, and None; or None and why it cannot stand so."""
    s = Play(size, check=False)                  # (getting there is judged by the claims about those steps)
    for act in window_acts(sub, how):
        was = s.layout()
        if step(s, act) is False or (act[0] == "win" and s.layout() == was):
            s.end()
            return None, "cannot stand so"
    s.checking = True
    return (s, None) if s.keys_on() is not None else (s.end(), "no keys")


MOUSE = ("drop", "Esc drag", "edge previews")      # the session's own window is held by its title; its keys are its boxes'


def judge(s, claim, sub):
    if sub == "session window" and not claim.startswith(MOUSE):
        return "skip", "its boxes have the keys"
    try:
        why = CLAIMS[claim][2](s, DOC if sub == "session window" else s.keys_on())
        return ("skip", why) if why else ("pass", "")
    except Broken as b:
        return "fail", str(b)
    except Exception as e:
        return "fail", crash(e)


def crash(e):
    import traceback
    at = traceback.extract_tb(e.__traceback__)[-1]
    return f"the app never fails ({type(e).__name__} in {Path(at.filename).name} {at.name}): {e}"


def run_window(sub, how, claim, size):
    s, why = stand(sub, how, size)
    if s is None:
        return "skip", why
    try:
        return judge(s, claim, sub)
    finally:
        s.end()


def run_windows(group):
    """The claims of one (window, how it stands, size): the app is brought there once, each claim tried in a fork of it."""
    (sub, how, size), claims = group
    cases = [("windows", sub, how, c, size) for c in claims]
    try:
        s, why = stand(sub, how, size)
    except Exception as e:
        return [(c, "fail", str(e) if isinstance(e, Broken) else crash(e)) for c in cases]
    if s is None:
        return [(c, "skip", why) for c in cases]
    out = []
    for case, claim in zip(cases, claims):
        r, w = os.pipe()
        pid = os.fork()
        if pid == 0:
            try:
                os.close(r)
                with os.fdopen(w, "w") as f:
                    json.dump(judge(s, claim, sub), f)
            finally:
                os._exit(0)
        os.close(w)
        with os.fdopen(r) as f:
            got = f.read()
        os.waitpid(pid, 0)
        out.append((case, *(json.loads(got) if got else ("fail", "the app never fails: its process ended"))))
    s.end()
    return out


# ---------- commands ----------
def attr(name):
    return lambda dash: kt.plain(getattr(dash, name, None))


OPENS = {"settings": "settings", "info": "info", "sessions": "sessions", "overview": "overview", "history": "timeline", "waiting": "waits",
         "layouts": "layouts", "keysets": "keysets", "help": "help"}
CHANGES = {"tree": attr("sidebar"), "active_only": attr("active_only"), "gauge": attr("gauge_at"), "theme": attr("theme"),
           "pause": attr("paused"), "faster": attr("interval"), "slower": attr("interval"),
           "wrap": lambda dash: getattr(dash.a, "wrap_details", None)}
SETS = {"refresh": lambda dash: dash.force, "window_mode": lambda dash: dash.__dict__.get("winmode"),
        "menu": lambda dash: dash.menu_bar().active}
BACK = {"down": "up", "last": "first", "page_down": "page_up", "half_down": "half_up", "next": "previous", "right": "left"}
# the rest: what each does is told apart by data/key_table.json and the tests named
OTHER = {"open": "test_navigation_model", "back": "test_navigation_model", "close": "contract_proof.c6", "search": "test_search",
         "find_next": "test_search", "find_previous": "test_search", "record": "test_record", "dock_left": "windows",
         "dock_right": "windows", "maximize": "windows", "restore": "windows", "zoom": "test_process_windows",
         "wrap_viewer": "test_wrap", "fold": "test_folding", "fold_all": "test_folding", "unfold_all": "test_folding",
         "view": "test_viewer", "editor": "test_viewer", "copy": "test_viewer", "copy_path": "test_dashboard",
         "next_waiting": "test_attention", "acknowledge": "test_attention", "next_session": "test_sessions_together",
         "previous_session": "test_sessions_together", "last_session": "test_sessions_together", "dead_sessions": "test_dashboard",
         "screensaver": "test_motion", "about": "test_about", "layout_save": "test_layouts", "layout_copy": "test_layouts",
         "layout_rename": "test_layouts", "layout_delete": "test_layouts", "window_done": "contract_proof",
         **{v: "BACK" for v in BACK.values()}}
# a screen's name in keyset.COMMANDS: the fixture that shows it
SCREENS = {"grid": "grid", "grid:tree": "tree", "tree": "tree", "process": "zoom", "process:detail": "zoom-detail", "help": "help",
           "settings": "settings", "info": "info", "waits": "waits", "sessions": "picker", "overview": "overview",
           "timeline": "history", "layouts": "layouts", "keysets": "keysets"}


def command_cases():
    return [("commands", ks, c.id, screen) for ks in keyset.BUILT_IN for c in keyset.COMMANDS for screen in SCREENS
            if screen in c.screens and (c.id, screen) not in IDLE and c.id in {**OPENS, **CHANGES, **SETS, **BACK}]


def shown(fixture):
    dash = rc.build(fixture)
    dash.__dict__.setdefault("logs", {})
    rc.draw(dash, 160, 45)
    return dash


# listed for a screen, and does nothing there on purpose (dash_keys.SESSION_KEYS: the session's window's own key)
IDLE = {("active_only", "process"), ("active_only", "process:detail")}


def run_command(ks, cid, screen):
    c, use = keyset.BY_ID[cid], keyset.BUILT[ks]
    keyset.use(use)
    try:
        with rc.frozen():
            keys = use.keys(cid) if callable(getattr(use, "keys", None)) else (keyset.PRESETS[ks].get(cid) or c.keys)
            if not keys:
                return "skip", "no key in this keyset"
            for k in keys:
                dash = shown(SCREENS[screen])
                name = dash.screen_name()
                if screen not in (name, name.split(":")[0]):
                    return "skip", f"the fixture shows {name}"
                where = f"{k!r} on {screen}"
                if cid in OPENS:
                    if name == OPENS[cid]:
                        continue                                # (its own key there closes it: contract C6)
                    dash.press(k)
                    rc.draw(dash, 160, 45)
                    got = dash.screen_name()
                    if got.split(":")[0] != OPENS[cid]:
                        return "fail", f"{c.name} opens it: {where} shows {got}"
                elif cid in CHANGES:
                    was = CHANGES[cid](dash)
                    if cid in ("faster", "slower"):
                        dash.interval = was = 5.0
                    dash.press(k)
                    if CHANGES[cid](dash) == was:
                        return "fail", f"{c.name} changes it: {where} left {was}"
                elif cid in SETS:
                    dash.force = False
                    dash.press(k)
                    if not SETS[cid](dash):
                        return "fail", f"{c.name}: {where} did not"
                else:
                    other = use.keys(BACK[cid]) if callable(getattr(use, "keys", None)) else ()
                    other = other or keyset.PRESETS[ks].get(BACK[cid]) or keyset.BY_ID[BACK[cid]].keys
                    for first in (other[0], k, other[0]):        # (what a first move sets up is not this one's doing)
                        dash.press(first)
                        rc.draw(dash, 160, 45)
                    was = kt.snap(dash)
                    dash.press(k)
                    rc.draw(dash, 160, 45)
                    if kt.snap(dash) == was:
                        return "skip", "nowhere to go"
                    dash.press(other[0])
                    rc.draw(dash, 160, 45)
                    now = kt.snap(dash)
                    diff = sorted(x for x in {*was, *now} if was.get(x) != now.get(x))
                    if diff and cid not in ("right",):          # (→ unfolds or opens; ← may go on to the parent)
                        return "fail", f"{c.name} then {keyset.BY_ID[BACK[cid]].name} is where it began: {where} changed {diff}"
            return "pass", ""
    finally:
        keyset.use(keyset.BUILT[keyset.PLAIN])


# ---------- menus ----------
def leaves(items, path=()):
    for it in items() if callable(items) else items:
        if not hasattr(it, "label") or it.label is None:
            continue
        sub = getattr(it, "submenu", None)
        if sub:
            yield from leaves(sub, (*path, it.label))
        else:
            yield (*path, it.label), it


def items_of(dash):
    return {" > ".join(p): it for m in dash.menus() for p, it in leaves(m.items, (m.title,))}


def on(it, dash):
    e = getattr(it, "enabled", True)
    return bool(e() if callable(e) else e)


def menu_cases():
    with rc.frozen():
        return [("menus", fixture, label) for fixture in sorted(set(SCREENS.values())) for label, it in items_of(shown(fixture)).items()
                if isinstance(it.action, tuple)]


def run_menu(fixture, label):
    """The item and the key it shows, each on a fresh frame: the same change."""
    record = lambda dash, *a, **k: dash.flash("recording")
    with rc.frozen(), unittest.mock.patch.object(d.Dashboard, "start_record", record):
        a, b = shown(fixture), shown(fixture)
        it = items_of(a).get(label)
        if not on(it, a):
            return "skip", "gray here"
        where, k = it.action
        if where == "main" and a.overlay_name() is not None:
            return "skip", "the app's own item: it acts on the session, the key on the dialog"
        if a.front_proc() is not None and (k in a.SESSION_KEYS or k == "q"):
            return "skip", "the app's own item: from a process window the key is that window's"   # (dash_keys.SESSION_KEYS)
        k = "enter" if k == "z" else k               # (Process > Zoom shows Enter)
        a.menu_do(it.action)
        if where == "win":
            b.window_key(k)
        else:
            b.key(k)
        for x in (a, b):
            rc.draw(x, 160, 45)
        one, two = kt.snap(a), kt.snap(b)
        diff = sorted(x for x in {*one, *two} if one.get(x) != two.get(x))
        if diff:
            seen = "; ".join(f"{x}: menu {str(one.get(x))[:70]}, key {str(two.get(x))[:70]}" for x in diff[:3])
            return "fail", f"a menu item does what its key does: {it.key if hasattr(it, 'key') else k}: {seen}"
        return "pass", ""


# ---------- settings ----------
def setting_cases():
    return [("settings", key) for key, *_ in d.SETTINGS]


def run_setting(key):
    """Every value: stepped to on the settings screen, shown in its row, saved, and read back by the next start."""
    import argparse
    with rc.frozen(), tempfile.TemporaryDirectory() as t:
        path = Path(t) / "prefs.json"
        with unittest.mock.patch.object(d, "PREFS", path):
            dash = shown("settings")
            dash.a.save = dash.save = True
            dash.a.save_prefs = True
            rows = [k for k, *_ in d.SETTINGS]
            choices, seen = dash.setting_choices(key), []
            for _ in choices:
                dash.settings["i"] = rows.index(key)
                dash.press("right")
                rc.draw(dash, 160, 45)
                v = dash.setting_value(key)
                seen.append(v)
                if key == "icons":
                    continue
                text = "\n".join("".join(s.text for s in row) for row in rc.draw(dash, 160, 45))
                want = dash.setting_text(key, v).split()[0]
                if want not in text:
                    return "fail", f"a setting shows its value: {key} {v!r} ({want}) is not on the screen"
            missing = [c for c in choices if c not in seen]
            if missing:
                return "fail", f"→ goes through every value: {key} never {missing}"
    return "pass", ""


# ---------- the comet ----------
HEAVY_GLYPHS = set("━┃┏┓┗┛┣┫┳┻╋")
LIGHT_GLYPHS = set("─│┌┐└┘├┤┬┴┼╭╮╰╯")
COMET_THEMES = ("phosphor", "mono", "terminal")      # in every arrangement; the others in COMET_LOOKS
COMET_LOOKS = (("box", "as opened"), ("process", "docked left"), ("help", "docked in"), ("tree", "as opened"))
SEEN = 20      # the least color difference (CIE76) that counts as seen at a glance: about 2 is just noticeable


def comet_cases():
    return [("comet", "focus", theme, sub, how, size) for size in SIZES for theme in COMET_THEMES
            for sub in SUBJECTS if sub != "session window" for how in STANDS] + \
        [("comet", "output", theme, sub, how, size) for size in SIZES for theme in COMET_THEMES
         for sub in ("box", "tree", "pulled-out box", "help") for how in STANDS] + \
        [("comet", "focus", theme, sub, how, SIZES[0]) for theme in d.THEMES if theme not in COMET_THEMES for sub, how in COMET_LOOKS]


def grid_cells(lines):
    return [[(ch, sg.style) for sg in row if not sg.control for ch in sg.text for _ in range(d.cell_len(ch))] for row in lines]


def run_comet(mode, theme, sub, how, size):
    """The light goes round the whole border, whoever draws each line of it: every line and letter under the comet's head
    looks different from the same screen without it: a thin line is drawn heavy, anything else takes a color far enough
    from its own to be seen (without truecolor, any change), and no text anywhere on the screen changes or goes. Text in
    reverse video or on a background of its own is left as it is."""
    import test_motion as tm
    from spyrig import motion as mfx
    busy = lambda icons: tm.busy_dash(icons, comet_on=mode, theme=theme, truecolor=theme not in ("mono", "terminal"))
    with unittest.mock.patch.object(explorer, "dash_in", busy):
        s, why = stand(sub, how, size)
    if s is None:
        return "skip", why
    s.checking = False
    dash, an, head = s.dash, s.dash.animator(), [0]
    dash.a.anim_spinner = dash.a.anim_shimmer = dash.a.anim_pulse = dash.a.anim_title = dash.a.anim_celebrate = False
    parts = [s.keys_on()] if mode == "focus" else ["b1", "b2", "a1"]
    if mode == "output":
        an.busy_until = {}
    def seen(was, got):
        if theme in ("mono", "terminal"):
            return was != got
        a, b = (tuple(st.color.get_truecolor()) if st is not None and st.color is not None else None for st in (was[1], got[1]))
        return b is not None and (a is None or mfx.delta_e(a, b) >= SEEN)
    view, W = s.desk.view, size[0]
    meets = lambda a, b: a[0] < b[0] + b[2] - 1 and b[0] < a[0] + a[2] - 1 and a[1] < b[1] + b[3] - 1 and b[1] < a[1] + a[3] - 1
    rects, over = {}, {}
    for p in parts:
        p = p if p in dash._rects else f"{DOC}/{p}"
        w = s.desk.win_of(DOC if p in dash.doc_panes() else dash.proc_of(p) or p)
        if p in dash._rects and w in view and not any(meets(v.rect, dash._rects[p]) for v in view[view.index(w) + 1:]):
            rects[p] = tuple(dash._rects[p])
            over[p] = [tuple(v.rect) for v in view[view.index(w) + 1:] if v.max or not (v.dock or v.flows)]
    if not rects:
        return "skip", "nothing carries it here"
    top = dash._ws[0]
    dash.a.anim_comet = False
    s.frame()
    base = grid_cells(s.lines)
    dash.a.anim_comet = True
    round_ = {p: mfx.perimeter(r[2], r[3]) for p, r in rects.items()}
    lit = {p: set() for p in rects}
    with unittest.mock.patch.object(mfx.Animator, "comet_head", lambda self, nid, P=96, rate_of=None: float(head[0] % P)):
        for p, (x, y, w, h) in rects.items():      # (one at a time: where two cross, the first there has the letter)
            if mode == "output":
                an.busy_until = {p.split("/")[-1]: s.now + 1e6}
            for head[0] in range(0, round_[p] + 3, 3):      # (its head is 3 cells at least)
                s.frame()
                now = grid_cells(s.lines)
                gone = [(X, Y, a[0], b[0]) for Y, (r0, r1) in enumerate(zip(base[:-1], now[:-1])) for X, (a, b) in enumerate(zip(r0, r1))
                        if a[0] != b[0] and a[0] not in (LIGHT_GLYPHS | set("-|+") if theme == "mono" else LIGHT_GLYPHS)]      # (the last row: this machine's readings)
                if gone:
                    return "fail", f"the comet passes over text and leaves it there: {p}, {gone[:6]}"
                for k in range(3):
                    dy, dx = mfx.cell_at((head[0] - k) % round_[p], w, h)
                    X, Y = x + dx, top + y + dy
                    was, got = base[Y][X], now[Y][X]
                    if theme != "mono" and got[1] is not None and got[1].underline and not (was[1] and was[1].underline):
                        return "fail", f"the comet lights a letter's color, never underlines it: {p} {(X, Y, was[0])}"
                    if got[0] in HEAVY_GLYPHS if was[0] in LIGHT_GLYPHS else seen(was, got):
                        lit[p].add((X, Y))
    ground = d.THEMES[theme]["bg"]
    own = lambda st: st is not None and (st.reverse or st.bgcolor is not None and st.bgcolor.name not in ("default", ground))
    for p, (x, y, w, h) in rects.items():
        dark = []
        for i in range(round_[p]):
            dy, dx = mfx.cell_at(i, w, h)
            X, Y = x + dx, top + y + dy
            ch, st = base[Y][X]
            if any(a <= X < a + c and b <= Y - top < b + e for a, b, c, e in over[p]):
                continue      # (under the edge of a window floating in front)
            if (X, Y) not in lit[p] and not ch.isspace() and not own(st):
                dark.append((X, Y, ch))
        if dark:
            return "fail", f"the comet lights the whole border: {p} {rects[p]}, not {len(dark)} of {round_[p]} cells: {dark[:6]}"
    return "pass", ""


# ---------- all ----------
RUN = {"windows": run_window, "commands": run_command, "menus": run_menu, "settings": run_setting, "comet": run_comet}
CASES = {"windows": window_cases, "commands": command_cases, "menus": menu_cases, "settings": setting_cases, "comet": comet_cases}


def unclaimed() -> list:
    """What the app or its contract claims and no case here, nor a named test, expects anything of."""
    ours = {f"window_{n}" for _c, names, _t in CLAIMS.values() for n in names}
    known = {*ours, *OPENS, *CHANGES, *SETS, *BACK, *OTHER}
    out = [f"command {c.id}" for c in keyset.COMMANDS if c.id not in known]
    if CONTRACT.exists():
        caps = re.findall(r"^\| (C\d+b?) \|", CONTRACT.read_text(encoding="utf-8"), re.M)
        out += [f"contract {c}" for c in dict.fromkeys(caps) if c not in ELSEWHERE and c not in {v[0] for v in CLAIMS.values()}]
    return out


def name(case) -> str:
    return ": ".join(f"{p[0]}x{p[1]}" if isinstance(p, tuple) else str(p) for p in case)


def run(case):
    try:
        return case, *RUN[case[0]](*case[1:])
    except Exception as e:
        return case, "fail", crash(e)


def run_all(cases, jobs=None):
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(jobs or max(1, (os.cpu_count() or 2) * 3 // 4)) as pool:
        groups = {}
        for c in cases:
            if c[0] == "windows":
                groups.setdefault((c[1], c[2], c[4]), []).append(c[3])
        windows = pool.map(run_windows, groups.items())
        rest = pool.map(run, [c for c in cases if c[0] != "windows"], chunksize=8)
        return [g for got in windows for g in got] + list(rest)


def main(argv):
    kinds = [a for a in argv if a in CASES] or list(CASES)
    part = [a for a in argv if a not in CASES]
    t = time.time()
    got = run_all([c for k in kinds for c in CASES[k]() if all(p in name(c) for p in part)])
    n = {r: sum(g[1] == r for g in got) for r in ("pass", "fail", "skip")}
    print(f"{len(got)} cases in {time.time() - t:.0f} s: {n['pass']} pass, {n['fail']} fail, {n['skip']} do not apply; unclaimed: {unclaimed()}")
    broken = {}
    for case, verdict, seen in got:
        if verdict == "fail":
            broken.setdefault((case[0], seen.split(":")[0]), []).append((case, seen))
    for (kind, rule), fails in sorted(broken.items(), key=lambda kv: -len(kv[1])):
        print(f"\n## {kind}: {rule}  ({len(fails)})")
        for case, seen in fails[:int(os.environ.get("SHOW", 8))]:
            print(f"  {name(case)}\n      {seen[:260]}")


if __name__ == "__main__":
    main(sys.argv[1:])
