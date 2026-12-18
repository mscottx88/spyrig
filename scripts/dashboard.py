#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["rich>=13"]
# ///
"""spyrig's launcher: the plugin, bin/spyrig, the skill and your own commands run this file. The app is the spyrig/
folder beside it; spyrig/main.py has the --help text, the flags and main(). Imported as `dashboard` (the tests,
demo/), this module is the app's whole namespace: see spyrig/facade.py."""
import os, sys

if sys.version_info < (3, 10):
    sys.exit("spyrig needs Python 3.10 or newer")
if (here := os.path.dirname(os.path.abspath(__file__))) not in sys.path:
    sys.path.insert(0, here)
try:   # the names the app imports from rich: a missing or too-old rich says so here, in one line
    from rich.console import Console, Group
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
except ImportError:  # pragma: no cover
    sys.exit("dashboard.py needs the 'rich' package: pip install rich")
if __name__ == "__main__":
    from spyrig.main import main
    main()
else:
    from spyrig.facade import install
    install(sys.modules[__name__])
