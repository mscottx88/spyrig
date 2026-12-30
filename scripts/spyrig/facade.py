"""`import dashboard as d`: every name of the modules carved out of the old dashboard.py, as one namespace (tests,
demo/, render_check.py, bench.py; never the app). Reading d.X gives the object. Writing d.X (d.X = v, or
mock.patch.object(d, "X", v) and its undo) also sets X in every one of those modules that holds the same object, so
the code sees it wherever it looks it up, as when the app was one module. LIVE names are rebound by the app itself:
read through their module, never written here."""
from __future__ import annotations
import importlib, sys, types

SPLIT = ("common", "theme", "usage", "readers", "attention", "procs", "model", "system", "prefs", "named", "sessions", "render", "about", "screen", "keyboard", "keyset", "helptext", "lists", "dash_session", "dash_data", "dash_workflows", "dash_attention", "dash_waits", "dash_desk", "dash_panes", "dash_drag", "dash_compose", "dash_mouse", "dash_motion", "dash_frame", "dash_gauges", "dash_grid", "dash_tree", "dash_sidebar", "dash_info", "dash_process", "dash_layouts", "dash_keysets", "dash_help", "dash_settings", "dash_views", "dash_search", "dash_viewer", "dash_menus", "dash_keys", "main")   # carved out of dashboard.py, in import order (main last); each carve adds its modules
LIVE = {"UNCAPPED": "common"}   # rebound at run time by the app (a `global` statement): name -> its module
_NONE = object()


def _modules() -> list:
    return [sys.modules["spyrig." + n] for n in SPLIT]


class Facade(types.ModuleType):
    def __setattr__(self, name, value):
        if name in LIVE:
            raise AttributeError(f"{name} is the app's to change (set_limits()), not a test's")
        old = self.__dict__.get(name, _NONE)
        if old is not _NONE and not name.startswith("__"):
            for m in _modules():
                if m.__dict__.get(name, _NONE) is old:
                    setattr(m, name, value)
        super().__setattr__(name, value)


def install(mod) -> None:
    """Make `mod` (the launcher, imported as `dashboard`) the facade: every carved module's names, the --help text as
    its __doc__, LIVE names read through their module."""
    for n in SPLIT:
        importlib.import_module("spyrig." + n)
    for m in _modules():
        for k, v in vars(m).items():
            if not k.startswith("__") and k not in LIVE:
                mod.__dict__.setdefault(k, v)

    def __getattr__(name):
        if name in LIVE:
            return getattr(sys.modules["spyrig." + LIVE[name]], name)
        raise AttributeError(f"module 'dashboard' has no attribute {name!r}")

    mod.__getattr__ = __getattr__
    mod.__doc__ = sys.modules["spyrig.main"].__doc__   # the --help text, as before
    mod.__class__ = Facade
