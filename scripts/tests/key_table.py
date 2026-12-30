"""What every key does on every screen with the Default keyset, as data: each key as a terminal sends it, pressed on a
fresh frame of each screen, and what it changed. test_key_table.py compares it with data/key_table.json, recorded before
the keysets existed, so Default keeps every key as it was.

    python3 scripts/tests/key_table.py --record     writes the table anew (only when a key's command changes on purpose)
"""
import hashlib, json, sys, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_check as rc                     # noqa: E402
from render_check import d                    # noqa: E402

TABLE = Path(__file__).resolve().parent / "data" / "key_table.json"
SIZE = (160, 45)
# every printable key, the control keys an app can get (not Ctrl+C, Ctrl+Z, and Ctrl+S, Ctrl+Q, Ctrl+V, Ctrl+O: the
# terminal's own), and the keys that send a sequence
BYTES = [bytes([c]) for c in range(0x20, 0x7f)] + [bytes([c]) for c in (*range(1, 3), *range(4, 15), 16, 18, 20, 21, 23, 24, 25, 0x7f)] + [
    b"\x1b", b"\x1b[A", b"\x1b[B", b"\x1b[C", b"\x1b[D", b"\x1b[5~", b"\x1b[6~", b"\x1b[H", b"\x1b[F", b"\x1b[Z", b"\x1b[21~",
    *(f"\x1b[1;{n}{c}".encode() for n in (2, 5) for c in "ABCD")]


def _find(dash, q="a"):
    dash.key("/")
    for ch in q:
        dash.key(d.Typed(ch))
    dash.key("enter")


def _mode(dash):
    dash.key("W")


STATES = {**{n: () for n in ("grid", "tree", "zoom", "zoom-detail", "help", "settings", "info", "waits", "picker", "overview",
                             "history", "layouts")},
          "grid+W": ("grid", _mode), "tree+W": ("tree", _mode), "zoom+W": ("zoom", _mode), "info+W": ("info", _mode),
          "zoom-detail+find": ("zoom-detail", _find), "info+find": ("info", _find), "settings+find": ("settings", _find),
          "help docked": ("help", lambda dash: dash.key("ctrl_right"))}


def build(state: str):
    base, *more = STATES[state] or (state,)
    dash = rc.build(base)
    rc.draw(dash, *SIZE)
    for f in more:
        f(dash)
        rc.draw(dash, *SIZE)
    dash.key("\x10")            # no screen's key: what a screen sets up on its first key is not the pressed key's doing
    rc.draw(dash, *SIZE)
    return dash


def plain(v, deep=0):
    """A value as plain data; an object by its type (its own state is read through window_state)."""
    if v is None or isinstance(v, (bool, int, float)):
        return v
    if isinstance(v, (str, Path)):
        return str(v)
    if deep > 5:
        return "…"
    if isinstance(v, dict):
        return {str(k): plain(x, deep + 1) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [plain(x, deep + 1) for x in v]
    if isinstance(v, (set, frozenset)):
        return sorted(str(x) for x in v)
    if isinstance(v, d.Search):
        return ["search", v.q, v.typing]
    return type(v).__name__


# not a key's doing (read on any key), or a place in help's text, which new help rows move
SKIP = {"help_top", "help_at", "help_cur", "desks", "a"}
ALSO = ("_procs", "_help_fold", "_info_fold", "_settings_fold", "_layout_on", "_acked", "_chosen", "_tree_fold")


def snap(dash) -> dict:
    out = {k: plain(v) for k, v in dash.__dict__.items() if (not k.startswith("_") or k in ALSO) and k not in SKIP}
    out["windows"] = plain(dash.window_state())
    out["screen"] = dash.screen_name()
    out["menu"] = bool(getattr(dash.__dict__.get("_menu"), "active", False))
    out["options"] = {k: plain(v) for k, v in vars(dash.a).items()}
    return out


def press(dash, raw: bytes, typing=None) -> list:
    """The key as the main loop gives it to the dashboard: decoded, and pressed."""
    dec = d.KeyDecoder()
    keys = [*dec.feed(raw, d.TEXT_ENTRY.is_set()), *dec.flush()]
    return [getattr(dash, "press", dash.key)(k) for k in keys]


def effect(state: str, raw: bytes) -> str:
    """What the key did: "" for nothing, else a short digest of what it changed, after the screen it left."""
    # R opens a real file in the user's folder: here it is only noted
    note_record = lambda dash, *a, **k: rc.Clock.effects.append(("record", ()))
    with rc.frozen(), unittest.mock.patch.object(d.Dashboard, "start_record", note_record):
        dash = build(state)
        was, said = snap(dash), dash.flash_text()
        rc.Clock.effects.clear()
        got = press(dash, raw)
        now = snap(dash)
        changed = {k: now.get(k) for k in {*was, *now} if was.get(k) != now.get(k)}
        note = dash.flash_text() if dash.flash_text() != said else None
        acts = [e[0] for e in rc.Clock.effects]
        if not changed and not note and not acts and all(got):
            return ""
        data = json.dumps([changed, note, acts, got], sort_keys=True, default=str)
        return f"{now['screen']} {hashlib.sha1(data.encode()).hexdigest()[:8]}"


def table(states=None, keys=None) -> dict:
    return {s: {repr(b)[2:-1]: effect(s, b) for b in keys or BYTES} for s in states or STATES}


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor() as pool:
        got = dict(kv for t in pool.map(table, [[s] for s in STATES]) for kv in t.items())
    if "--record" in sys.argv:
        TABLE.write_text(json.dumps(got, indent=0, sort_keys=True) + "\n")
    else:
        was = json.loads(TABLE.read_text())
        for s in STATES:
            for k, v in got[s].items():
                if was.get(s, {}).get(k) != v:
                    print(s, k, was.get(s, {}).get(k), "->", v)
