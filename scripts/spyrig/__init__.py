"""spyrig, the app. scripts/dashboard.py launches it; main.py has the --help text (its docstring), the flags in main(),
the live loop and class Dashboard. A plain folder of modules: nothing to install or build.

The import order is facade.SPLIT's: a module imports only from the modules before it there, and from the
self-contained modules beside them (menu, windows, panes, motion, ...), which import nothing of the app.

Import rules (scripts/tests/test_split.py checks them):
1. Absolute imports (`from spyrig.common import one_line`), so code moved between modules keeps its bare names; the
   self-contained modules keep the aliases the code uses (`from spyrig import motion as motion_fx`).
2. Downward only, in that order. The dash_*.py modules (Dashboard's methods by concern) never import each other:
   they meet on `self`.
3. A name the app rebinds at run time (a `global` statement: facade.LIVE) is read as `module.NAME` by every other
   module, never imported by name.
"""
