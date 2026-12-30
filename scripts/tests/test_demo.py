"""The demo covers everything spyrig does (plan:
_bmad-output/demo-video-plan.md, "Coverage: all encompassing").

Every scene in demo/frames.py (SCENES: its keys) is played against the staged swarm world (demo/stage.py), and a trace
records what the film would show: each screen visited, each setting changed (and to what), each key pressed and mouse
event sent, each theme and icon set drawn, each session and process state on screen, the attention signals, and the
flags on the terminal screens. The catalog of what spyrig has is read from the app itself (KEY_SCREENS, SETTINGS,
HELP, THEMES, ICON_SETS, SESSION_LABEL ...), so a new screen, setting or key joins it automatically.

An item the scenes do not show yet is listed in GAPS: the to-do list for the film, so the suite stays green while it
is built. A gap the scenes now cover fails ("remove it from GAPS"), and anything new that is neither shown nor listed
fails too: a user-visible feature adds a scene (or, knowingly, a gap) in the same change.
"""
import re, sys, unittest
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "scripts"), str(ROOT / "demo")]

import dashboard as d                          # noqa: E402

W, H = 160, 45

# ---------- the catalog: what spyrig has ----------
EXTRA_SCREENS = ("saver", "about")                        # the screensaver, the about screen (screen_name() names every other screen)
SEARCH_SCREENS = ("sessions", "overview", "timeline", "waits", "process", "settings", "help", "info", "info:details",
                  "viewer", "layouts", "keysets", "grid")              # where / searches or finds (grid / tree: the filter)
EVERY_VALUE = ("tree_sidebar", "sort", "icons", "hide", "ended", "comet", "spinner_style", "gradient", "motion", "limits")
NODE_STATES = ("running", "idle", "waiting", "reported", "failed", "done", "dead", "asking")
NODE_FLAGS = ("permission", "unread", "your turn", "same file", "turn failed", "compacting", "progress", "eta")
SIGNALS = {   # signal: a regex over the frame's text
    "question": r"QUESTION FOR YOU",
    "permission prompt": r"PERMISSION:",
    "also waiting on you": r"also waiting on you: session",
    "recovered error": r"\d+ recovered",
    "finish alert": r"(agent|command) (finished|failed)",
    "flash note": None,          # a flash message (the trace records dash._flash)
}
FLAGS = ("--list", "--view", "--theme", "--icons", "--motion", "--gh", "--once", "--plain", "--json", "--uncapped",
         "--interval", "--stale", "--context-window", "--no-bell", "--no-mouse", "--fresh", "--install-launcher", "--record",
         "--play")
MOUSE = ("click", "double-click", "wheel", "close")
KEY_NAMES = {"↑": "up", "↓": "down", "←": "left", "→": "right", "Tab": "next", "Shift+Tab": "prev", "Enter": "enter",
             "⏎": "enter", "Esc": "esc", "Home": "home", "End": "end", "PgUp": "pgup", "PgDn": "pgdn", "space": " ", "Ctrl+arrows": "ctrl_left", "F10": "f10"}
HELP_MOUSE = {"click": "click", "double-click": "double-click", "-  □  ✕": "close", "wheel": "wheel",
              "Shift+drag": "shift-drag", "drag": "drag", "window list": "window-list"}
HELP_SEEN = {"dialogs": "window:docked dialog"}   # a HELP row that names no key: shown when a frame shows what it says


def fmt(v) -> str:
    """A setting's value as the catalog names it (20.0 and 20 are one value)."""
    return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)


def help_tokens(keys: str) -> set[str]:
    """The keys a HELP row's key column names ("Home  or  <  /  G  or  End" → home < G end)."""
    if keys in HELP_MOUSE:
        return {"mouse:" + HELP_MOUSE[keys]}
    if keys in HELP_SEEN:
        return {HELP_SEEN[keys]}
    if keys.strip() == "/":
        return {"/"}
    parts = re.split(r"\s+or\s+|\s*/\s*|\s*·\s*|\s{2,}|\s+", keys.strip())
    return {KEY_NAMES.get(p, p) for p in parts if p and p not in ("or", "/", "·")}


def catalog() -> set[str]:
    items = {f"screen:{s}" for s in (*d.KEY_SCREENS, *EXTRA_SCREENS)}
    items |= {f"setting:{k}" for k, *_ in d.SETTINGS}
    items |= {f"search:{s}" for s in SEARCH_SCREENS}
    items |= {f"theme:{t}" for t in d.THEMES} | {f"icons:{i}" for i in d.ICON_SETS}
    items |= {f"session:{s}" for s in d.SESSION_LABEL}
    items |= {f"node:{s}" for s in NODE_STATES} | {f"flag-node:{f}" for f in NODE_FLAGS}
    items |= {f"signal:{s}" for s in SIGNALS} | {f"flag:{f}" for f in FLAGS} | {f"mouse:{m}" for m in MOUSE}
    items |= {f"help:{k}" for _, rows in d.HELP for k, _ in rows}
    probe = d.Dashboard.__new__(d.Dashboard)
    probe.a = d.argparse.Namespace(**d.PREF_DEFAULTS, run_only={})
    probe.theme, probe.interval, probe.active_only = "phosphor", 5.0, False
    for k in EVERY_VALUE:
        items |= {f"value:{k}={fmt(v)}" for v in probe.setting_choices(k)}
    return items


# ---------- the trace: what the scenes show ----------
class Trace:
    def __init__(self):
        self.items: set[str] = set()
        self.keys: set[str] = set()
        self.errors: list[str] = []

    def see(self, item: str) -> None:
        self.items.add(item)


def record_frame(tr: Trace, dash: "d.Dashboard", text: str, start: dict) -> None:
    """What this frame shows. A setting counts as shown when its value differs from the film's start (whether a
    key like t or v changed it, or the settings screen)."""
    for k, *_ in d.SETTINGS:
        v = dash.setting_value(k)
        if k in EVERY_VALUE:
            tr.see(f"value:{k}={fmt(v)}")
        if v != start[k]:
            tr.see(f"setting:{k}")
    tr.see(f"screen:{dash.screen_name()}")
    for name in ("overview", "timeline", "layouts", "keysets"):
        if dash.__dict__.get(name) is not None:
            tr.see(f"screen:{name}")
    if any(dash.docked_dialog(n) for n in dash.open_overlays()):   # a dialog docked like any window (plan 4.6)
        tr.see("window:docked dialog")
    an = dash.__dict__.get("_anim")
    if an is not None and getattr(an, "saver", None) is not None:
        tr.see("screen:saver")
    if an is not None and getattr(an, "about", None) is not None:
        tr.see("screen:about")
    tr.see(f"theme:{dash.theme}")
    tr.see(f"icons:{dash.icon_set()}")
    for n in (dash.__dict__.get("_ns") or {}).values():
        tr.see(f"node:{n.state}")
        for flag, on in (("permission", n.perm), ("unread", n.unread), ("your turn", n.idle), ("same file", n.same),
                         ("turn failed", n.turn_failed), ("compacting", n.compacting),
                         ("progress", n.prog and n.prog[1]), ("eta", n.eta)):
            if on:
                tr.see(f"flag-node:{flag}")
    picker = dash.__dict__.get("picker")
    if picker:
        for n in dash.picker_listed():
            tr.see(f"session:{picker['rows'][n]['state']}")
    for name, pat in SIGNALS.items():
        if pat and re.search(pat, text):
            tr.see(f"signal:{name}")
    if dash.__dict__.get("_flash"):
        tr.see("signal:flash note")


def searching(dash: "d.Dashboard") -> bool:
    """A / search or find is open or kept on the screen in front."""
    for name in ("settings", "info", "picker", "overview", "timeline", "waits", "viewer", "layouts", "keysets"):
        v = dash.__dict__.get(name)
        if isinstance(v, dict) and any(getattr(v.get(key), "active", False) for key in ("search", "dfind")):
            return True
    if getattr((dash.__dict__.get("help_state") or {}).get("search"), "active", False):
        return True
    return bool(dash.__dict__.get("filter") or (dash.__dict__.get("zoom") or {}).get("search"))


@lru_cache(maxsize=1)
def trace() -> Trace:
    import frames, stage
    tr = Trace()
    with stage.open_scenario("swarm", theme=d.PREF_DEFAULTS["theme"], icons="emoji") as sc:   # as frames.render_stage
        dash = sc.dash
        lines, _ = sc.draw(width=W, height=H, fresh=True)
        start = {k: dash.setting_value(k) for k, *_ in d.SETTINGS}
        for sid, keys, _shown, _caption, _secs in frames.SCENES:
            for k in keys:
                screen = dash.screen_name()
                if isinstance(k, d.Mouse):
                    tr.see("mouse:" + {"press": "click", "wheel_up": "wheel", "wheel_down": "wheel"}.get(k.kind, k.kind))
                    sc.click(lines, k.x, k.y, k.kind)
                else:
                    tr.keys.add(k)
                    try:
                        sc.key(k)
                    except Exception as e:          # a scene whose key crashes is a bug, reported by its own test
                        tr.errors.append(f"{sid}: {k!r} raised {e!r}")
                if k == "/" or searching(dash):
                    tr.see(f"search:{screen}")
            try:
                lines, _ = sc.refresh(1.0, W, H)
            except Exception as e:
                tr.errors.append(f"{sid}: drawing raised {e!r}")
                continue
            text = "\n".join("".join(s.text for s in row if not s.control) for row in lines)
            record_frame(tr, dash, text, start)
        start_saver = start
    with stage.open_scenario("solo", theme=d.PREF_DEFAULTS["theme"], icons="emoji") as sc:   # frames.SAVER
        sc.draw(width=W, height=H, fresh=True)
        tr.keys.add(frames.SAVER[1])
        sc.key(frames.SAVER[1])
        lines, _ = sc.refresh(1.0, W, H)
        record_frame(tr, sc.dash, "\n".join("".join(s.text for s in row if not s.control) for row in lines), start_saver)
        for row in d.HELP:
            for k, _ in row[1]:
                if help_tokens(k) & ({*tr.keys} | {i for i in tr.items if i.startswith(("mouse:", "window:"))}):
                    tr.see(f"help:{k}")
        terminal = "\n".join(str(part) for sc_ in (frames.screens_before([]), frames.screens_after()) for s in sc_
                             for part in s[1])
        for f in FLAGS:
            if f in terminal:
                tr.see(f"flag:{f}")
    return tr


# ---------- what the film does not show yet (the to-do list; each entry goes when a scene covers it) ----------
GAPS: set[str] = {   # the first run: the scenes still to build (Phase B of the plan)
    # process flags on screen
    "flag-node:compacting", "flag-node:eta", "flag-node:permission",
    # flags on the terminal screens
    "flag:--context-window", "flag:--fresh", "flag:--interval", "flag:--no-bell", "flag:--no-mouse", "flag:--stale",
    "flag:--uncapped",
    "setting:lock_line",   # (a settings row the film has not shown yet)
    # HELP rows never pressed
    "help:!", "help:Home  or  <  /  G  or  End", "help:Home / End", "help:Shift+drag", "help:a",
    "help:click", "help:double-click", "help:f", "help:g", "help:n / p", "help:wheel", "help:y",
    "help:-  □  ✕", "help:drag", "help:window list",
    # icon sets
    "icons:ascii", "icons:symbols",
    # mouse events
    "mouse:click", "mouse:close", "mouse:double-click", "mouse:wheel",
    # process states
    "node:dead", "node:done", "node:idle",
    # screens
    "screen:info:details",
    "screen:part",   # (a part window's own keys row; the film shows highlights)
    # / search or find on
    "search:help", "search:info", "search:info:details", "search:overview", "search:sessions", "search:settings",
    "search:layouts", "search:keysets", "search:timeline", "search:viewer", "search:waits", "search:process",
    # session states
    "session:idle",
    # settings rows never changed
    "setting:anim_celebrate", "setting:anim_pulse", "setting:anim_shimmer", "setting:anim_snooze", "setting:anim_spinner", "setting:title",
    "setting:anim_unfocused", "setting:attention", "setting:bell", "setting:cache_timer", "setting:comet",
    "setting:comet_speed", "setting:context_window", "setting:cost", "setting:errors",
    "setting:finish_alerts", "setting:fps", "setting:gauge_at", "setting:gradient", "setting:hide", "setting:icons",
    "setting:limits", "setting:model_badge", "setting:motion", "setting:mouse", "setting:mouse_focus", "setting:runway", "setting:same_file",
    "setting:screensaver", "setting:sort", "setting:system", "setting:usage_window",
    # attention signals
    "signal:permission prompt",
    # values never shown
    "value:comet=focus", "value:comet=off", "value:gradient=off", "value:gradient=rotating",
    "value:hide=0", "value:hide=10", "value:hide=30", "value:hide=5", "value:hide=60", "value:hide=inf",
    "value:icons=ascii", "value:icons=symbols", "value:limits=uncapped", "value:motion=off", "value:motion=reduced",
    "value:sort=activity", "value:spinner_style=bars", "value:spinner_style=clock", "value:spinner_style=earth",
    "value:spinner_style=halves", "value:spinner_style=moon", "value:spinner_style=orbit",
    "value:spinner_style=quarters", "value:spinner_style=star",
}


class DemoCoverage(unittest.TestCase):
    def test_every_scene_plays_without_an_error(self):
        self.assertEqual(trace().errors, [])

    def test_the_film_shows_everything_spyrig_has(self):
        """Everything in the catalog is shown by a scene or listed in GAPS."""
        missing = sorted(catalog() - trace().items - GAPS)
        self.assertEqual(missing, [], "shown by no scene and not in GAPS: add a scene (or, knowingly, a gap)")

    def test_the_gaps_list_is_current(self):
        covered = sorted(GAPS & trace().items)
        self.assertEqual(covered, [], "now shown by a scene: remove them from GAPS")
        unknown = sorted(GAPS - catalog())
        self.assertEqual(unknown, [], "not in the catalog any more: remove them from GAPS")


# ---------- the film itself (demo/film.py): a highlight reel, recorded from the running dashboard ----------
HIGHLIGHTS = {   # the owner's list: scene -> the screens it must show
    "grid": {"grid"}, "zoom": {"process"}, "tree": {"tree"}, "waiting": {"waits"}, "sessions": {"sessions"},
    "overview": {"overview"}, "history": {"timeline"}, "search": {"grid"}, "find": {"viewer"}, "info": {"info"},
    "settings": {"settings"}, "help": {"help"}, "layouts": {"layouts", "grid"}, "keysets": {"keysets", "grid"},
    "tree-drill": {"tree", "process:tree"},   # a drill-in shows the process beside the tree
    "tree-window": {"tree", "grid"},          # the tree pulled out, minimized (the boxes have the keys), docked back
}


class Film(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tempfile
        from unittest import mock
        import film
        cls.film = film
        with tempfile.TemporaryDirectory() as t, mock.patch.object(film, "FPS", 3):   # the same actions, fewer frames
            path = Path(t) / "film.cast"
            cls.shot = film.shoot(path, {})
            cls.cast = path.read_text(encoding="utf-8")

    def test_every_scene_has_its_words(self):
        import json
        beats = json.loads((ROOT / "demo" / "av" / "script.json").read_text())["beats"]
        self.assertEqual(sorted(beats), sorted(s[0] for s in self.film.SCENES))

    def test_the_highlights_are_on_screen(self):
        seen = {}
        for sid, screen in self.shot.drawn:
            seen.setdefault(sid, set()).add(screen)
        for sid, want in HIGHLIGHTS.items():
            self.assertLessEqual(want, seen[sid], sid)
        self.assertEqual(sum(k[2] == "t" for k in self.shot.keys), len(d.THEMES))    # round to the first theme again
        self.assertIn("also waiting on you", self.cast)
        self.assertEqual(len(self.shot.clicks), 2)

    def test_nothing_of_this_machine_shows(self):
        self.assertNotIn(str(Path.home()), self.cast)


if __name__ == "__main__":
    unittest.main()
