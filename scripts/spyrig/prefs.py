"""The settings file: the choices (INTERVALS ... PREF_DEFAULTS, GAUGE_AT), load_prefs, save_prefs, resolve_prefs."""
from __future__ import annotations

import json, math, os
from pathlib import Path
from spyrig import motion as motion_fx
from spyrig.common import dash_dir, LIMITS, _number
from spyrig.theme import THEMES, ICON_SETS, ICON_DEFAULT
from spyrig.usage import CTX_LARGE, CTX_SMALL
from spyrig.system import SYSTEM


INTERVALS = [1, 2, 5, 10, 30]
UNCAPPED_INTERVALS = [0.25, 0.5, *INTERVALS]   # with Resource limits: uncapped (refresh, `+` / `-`, the settings row)
STALE_MINUTES = [5, 10, 20, 30, 60, math.inf]  # Hide finished's "after N min" choices (0 = at once, inf = never)
# inf keeps finished processes; saved and given (--stale never) as "never"
CONTEXT_WINDOWS = [None, CTX_SMALL, CTX_LARGE]  # None = auto (context_window's own rule)

# The settings changed with keys (t, v, { / }, f, g) or on the settings screen (o) are remembered here
# and restored on the next start; a flag given on the command line wins over the saved value for that run.
PREFS = Path(os.environ.get("SPYRIG_PREFS") or dash_dir() / "prefs.json")
# On/off settings for what a box's border and the header show; each one has a row on the settings screen.
BOOL_PREFS = ("model_badge", "cost", "errors", "same_file", "runway", "cache_timer", "usage_window", "lock_line")
PREF_DEFAULTS = {"theme": "phosphor", "tree_sidebar": False, "interval": 5.0, "active_only": False, "gauge_at": "top",
                 "bell": True, "stale": 20.0, "context_window": None, "attention": "all",
                 **{k: True for k in BOOL_PREFS}, "system": "all", "icons": ICON_DEFAULT}
ATTENTION = ("all", "questions", "off")   # attention signals: every wait, questions only, none
# Settings whose flag (--no-bell, --stale, --context-window, --icons) holds for that run only: the saved value is
# kept until the setting is changed on the settings screen.
RUN_ONLY_FLAGS = ("bell", "stale", "context_window", "icons")
# Finish alerts (a bell and a header line when a command or an agent finishes) and motion (how a wait is
# highlighted: full = reverse-video blink that stops after MOTION_SECONDS and holds steady, reduced = steady from
# the start, off = the text mark only; WCAG 2.2.2). `a` acknowledges the current waits: no highlight until a new one.
FINISH_ALERTS = ("all", "failures", "off")
MOTION = ("full", "reduced", "off")
ENDED = ("show", "hide")         # the session list's ended (dead) sessions
# the header's cpu, memory and disk readings: numbers (memory as used/total), percent (memory too), or bars
# (the ctx gauge's short meter, then the percent)
SYSTEM_STYLES = ("numbers", "percent", "bars")
SORTS = ("started", "activity")   # the order of processes: where each first appeared (stable), or latest activity first
MOTION_SECONDS = 5.0      # full motion pulses (or blinks) this long, then holds a steady highlight
TOAST_SECONDS = 15.0      # how long a finish alert stays in the header
RECOVERED_AFTER = 60.0    # seconds after its last error a box that produced normal output since reads "recovered"
SIGNAL_CHOICES = {"finish_alerts": FINISH_ALERTS, "motion": MOTION, "gradient": motion_fx.GRADIENT_MODES,
                  "comet_speed": tuple(motion_fx.COMET_SPEEDS), "comet_on": motion_fx.COMET_ON,
                  "spinner_style": tuple(motion_fx.SPINNER_STYLES), "sort": SORTS, "limits": LIMITS, "ended": ENDED,
                  "system_style": SYSTEM_STYLES, "messages": motion_fx.MESSAGES,
                  "title_every": tuple(motion_fx.TITLE_EVERY)}
SIGNAL_PREFS = ("finish_alerts", "gradient", "comet_speed", "comet_on", "spinner_style", "sort", "limits", "ended", "system_style",
                "messages", "title_every")   # saved like the others; motion is saved through RUN_ONLY_FLAGS (--motion)
PREF_DEFAULTS.update(finish_alerts="all", motion="full", gradient=motion_fx.GRADIENT_DEFAULT, sort="started", limits="capped", ended="show", system_style="numbers",
                     comet_speed=motion_fx.COMET_SPEED_DEFAULT, comet_on=motion_fx.COMET_ON_DEFAULT,
                     spinner_style=motion_fx.SPINNER_STYLE_DEFAULT,
                     messages=motion_fx.MESSAGES_DEFAULT,
                     title_every=motion_fx.TITLE_EVERY_DEFAULT)   # how often the title name comes (anim_title: on/off)   # where a message (what a key did) shows: Dashboard.message_marks
# Motion's own numbers: the animation frame rate and the screensaver's idle minutes (0 = off).
MOTION_NUMBERS = {"fps": motion_fx.FPS_CHOICES, "screensaver": motion_fx.SCREENSAVER_MINUTES}
PREF_DEFAULTS.update(fps=motion_fx.FPS_DEFAULT, screensaver=motion_fx.SCREENSAVER_DEFAULT)
# each animation on/off (saved; they need Motion full), and whether they keep running while the terminal is unfocused
ANIM_PREFS = (*motion_fx.ANIMATIONS, "anim_unfocused")
PREF_DEFAULTS.update({k: True for k in ANIM_PREFS})
RUN_ONLY_FLAGS += ("motion",)
# The saved layout: one for the one workspace, the same for every session (redesign phase 4: no entry is a view's).
#   "grid":    {"panes": the first page of boxes (spyrig.panes.Grid.to_json), only once moved; "closed": box ids, newest last}
#   "sidebar": {"panes": the sidebar beside the boxes: its width}
#   "zoom":    {"panes": the split a new process window opens with (its listing over its details), wide and narrow apart}
#   "group":   the dialogs docked and the session window's place (Dashboard.group_record)
#   "beside":  {session: its process windows beside the tree, how they are laid out and split (Dashboard.beside_record)}
# Each key is optional: a missing or unreadable one is the default (saved_panes gives {}, Grid.from_json never raises).
# Written by save_panes and save_group, through the lead's write_prefs (never with --fresh or --once). No longer written,
# dropped on load: "tree" (the tree view's panes, phase 3 step 3.5); the top-level "view" became tree_sidebar (step 3.1).
PREF_DEFAULTS["windows"] = {}
SAVED_WINDOWS = ("grid", "zoom", "group", "sidebar", "treewin", "beside")   # its keys (the names are kept: a file stays readable going back)
PREF_DEFAULTS["mouse"] = True   # clicks, double-clicks and the wheel (xterm SGR reporting); --no-mouse: off for one run
# "Mouse needs focus":
# the click that focuses the terminal only focuses it. The wheel always scrolls
PREF_DEFAULTS["mouse_focus"] = False
PREF_DEFAULTS["wrap_details"] = True   # the details panes wrap long lines; off: whole lines, scrolled sideways (u)
FOCUS_CLICK_SECONDS = 0.4   # a press this soon after the terminal gained focus is the click that focused it
# the wheel can't move the editor's focus, but scrolling the dashboard shows it's being looked at: a press this soon
# after a wheel event acts, focusing click or not
WHEEL_GRANTS_SECONDS = 3.0
PREF_DEFAULTS["keyset"] = "Default"   # the keyset in use, by its name (spyrig.keyset; the user's own are in a file of their own)
RUN_ONLY_FLAGS += ("mouse",)
RUN_ONLY_FLAGS += ("limits",)   # --uncapped: Resource limits uncapped for one run


def load_prefs(path: Path | None = None) -> dict:
    """The saved settings, each kept only if still valid (an unknown theme or a bad file is ignored)."""
    try:
        raw = json.loads(Path(path or PREFS).read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    out: dict = {}
    if raw.get("theme") in THEMES:
        out["theme"] = raw["theme"]
    if isinstance(raw.get("tree_sidebar"), bool):
        out["tree_sidebar"] = raw["tree_sidebar"]
    elif raw.get("view") in ("grid", "tree"):   # saved before redesign phase 3: the tree view became the sidebar
        out["tree_sidebar"] = raw["view"] == "tree"
    if isinstance(raw.get("interval"), (int, float)) and not isinstance(raw["interval"], bool) and raw["interval"] in UNCAPPED_INTERVALS:
        out["interval"] = float(raw["interval"])   # 0.25 / 0.5 s are saved only while uncapped (capping raises them)
    if isinstance(raw.get("active_only"), bool):
        out["active_only"] = raw["active_only"]
    if raw.get("gauge_at") in GAUGE_AT:
        out["gauge_at"] = raw["gauge_at"]
    if isinstance(raw.get("bell"), bool):
        out["bell"] = raw["bell"]
    if raw.get("stale") == "never" or (_number(raw.get("stale")) and raw["stale"] in STALE_MINUTES):
        out["stale"] = math.inf if raw["stale"] == "never" else float(raw["stale"])
    cw = raw.get("context_window", "missing")
    if cw is None or (_number(cw) and cw in CONTEXT_WINDOWS):
        out["context_window"] = None if cw is None else int(cw)
    if isinstance(raw.get("attention"), str) and raw["attention"] in ATTENTION:
        out["attention"] = raw["attention"]
    for k in BOOL_PREFS:
        if isinstance(raw.get(k), bool):
            out[k] = raw[k]
    if isinstance(raw.get("system"), str) and raw["system"] in SYSTEM:
        out["system"] = raw["system"]
    if isinstance(raw.get("icons"), str) and raw["icons"] in ICON_SETS:
        out["icons"] = raw["icons"]
    for k, allowed in SIGNAL_CHOICES.items():
        if isinstance(raw.get(k), str) and raw[k] in allowed:
            out[k] = raw[k]
    for k, allowed in MOTION_NUMBERS.items():
        if _number(raw.get(k)) and raw[k] in allowed:
            out[k] = int(raw[k])
    for k in (*ANIM_PREFS, "mouse", "mouse_focus", "wrap_details"):
        if isinstance(raw.get(k), bool):
            out[k] = raw[k]
    if isinstance(raw.get("keyset"), str) and raw["keyset"]:   # (one that is gone: Default, start_keyset)
        out["keyset"] = raw["keyset"]
    if isinstance(raw.get("windows"), dict):   # each layout is read leniently when it is used (saved_panes, Grid.from_json)
        # "group": the dialogs saved docked (plan 4.13 [C1]: dropped here, the next save would wipe it from the file)
        out["windows"] = {k: v for k, v in raw["windows"].items() if k in SAVED_WINDOWS and isinstance(v, dict)}
    return out


def save_prefs(prefs: dict, path: Path | None = None) -> None:
    """Write the settings atomically; a failure to save never stops the dashboard."""
    p = Path(path or PREFS)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(prefs, indent=2) + "\n")
        tmp.replace(p)
    except OSError:
        pass


def sidebar_wanted(a: argparse.Namespace) -> bool:
    """Whether the process tree starts as the sidebar: `tree_sidebar` (resolve_prefs sets it from --view, the saved
    setting or the default)."""
    return bool(getattr(a, "tree_sidebar", False))


def resolve_prefs(a: argparse.Namespace, saved: dict) -> None:
    """Fill each setting the command line left unset from the saved one, else the default.
    `a.run_only` keeps the saved value of each RUN_ONLY_FLAGS setting a flag gave, so saving
    another change does not store the flag's value."""
    a.run_only = {k: saved.get(k, PREF_DEFAULTS[k]) for k in RUN_ONLY_FLAGS if getattr(a, k, None) is not None}
    if getattr(a, "tree_sidebar", None) is None and getattr(a, "view", None) is not None:
        a.tree_sidebar = a.view == "tree"   # --view tree|grid: the sidebar on or off for this run (saved with the next change)
    for key, default in PREF_DEFAULTS.items():
        if getattr(a, key, None) is None:
            setattr(a, key, saved.get(key, default))


GAUGE_AT = ("top", "bottom", "off")   # where a box's token gauge sits: top border right, bottom border left
