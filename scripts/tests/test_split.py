"""The layout of scripts/spyrig/: imports go downward only, Dashboard's mixins meet only on `self`, `import dashboard`
(the facade) reaches every module that holds a name, and no module grows past 1,500 lines."""
from __future__ import annotations
import ast, re, sys, unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d                                          # noqa: E402
from spyrig import facade                                     # noqa: E402

PKG = HERE / "spyrig"
# The self-contained modules moved in from scripts/ (they import nothing of the app; export.py, which main() imports
# when a text output is asked for, reads the app's names it prints).
MOVED_IN = {"codes", "menu", "windows", "windows_base", "windows_drag", "windows_groups", "windows_stands", "panes", "motion", "record", "play",
            "workflows", "eta", "overview", "timeline", "export", "statusline"}
READS_THE_APP = {"export"}
# Dashboard's bases, in this order (split plan §2.3): each dash_*.py adds its mixin where it stands here.
MIXINS = ("dash_session", "dash_data", "dash_workflows", "dash_attention", "dash_waits", "dash_desk", "dash_panes",
          "dash_drag", "dash_compose", "dash_mouse", "dash_motion", "dash_frame", "dash_gauges", "dash_grid", "dash_tree",
          "dash_sidebar", "dash_info", "dash_process", "dash_layouts", "dash_keysets", "dash_help", "dash_settings", "dash_views", "dash_search", "dash_viewer",
          "dash_menus", "dash_keys")
LIMIT = 1500
OVER: dict = {}   # windows.py was held to 1,800 until the windows rework, split there (phase 2.0)


def mixin_class(mod: str) -> str:
    return "".join(p.capitalize() for p in mod[len("dash_"):].split("_")) + "Mixin"


def modules() -> dict[str, ast.Module]:
    return {p.stem: ast.parse(p.read_text(encoding="utf-8")) for p in sorted(PKG.glob("*.py"))}


def cc_imports(tree: ast.Module, top_only: bool):
    """(module imported, names, at top level) for every import of a spyrig module."""
    nodes = tree.body if top_only else list(ast.walk(tree))
    tops = {id(n) for n in tree.body}
    for n in nodes:
        if isinstance(n, ast.ImportFrom) and n.module == "spyrig":
            for a in n.names:
                yield a.name, [], id(n) in tops
        elif isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("spyrig."):
            yield n.module[len("spyrig."):], [a.name for a in n.names], id(n) in tops
        elif isinstance(n, ast.Import):
            for a in n.names:
                if a.name.startswith("spyrig."):
                    yield a.name[len("spyrig."):], [], id(n) in tops


def top_assigned(tree: ast.Module) -> set[str]:
    out = set()
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
        elif isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            for t in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                out |= {x.id for x in ast.walk(t) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
    return out


class Layout(unittest.TestCase):
    def test_imports_go_downward_only(self):
        split = list(facade.SPLIT)
        for name, tree in modules().items():
            if name in ("__init__", "facade"):
                continue
            for target, names, top in cc_imports(tree, top_only=False):
                with self.subTest(module=name, imports=target):
                    if target == name:                                            # main.py's __main__ block
                        continue
                    if name in MOVED_IN and name not in READS_THE_APP:
                        self.assertIn(target, MOVED_IN)                          # layer 0: nothing of the app
                    elif target == "main":                                        # the composed class, when called
                        self.assertFalse(top)
                        self.assertEqual(names, ["Dashboard"])
                    elif target not in MOVED_IN:
                        self.assertIn(target, split)
                        if name in split:
                            self.assertLess(split.index(target), split.index(name))
                        self.assertFalse(name.startswith("dash_") and target.startswith("dash_"))
                        self.assertFalse(not name.startswith("dash_") and name != "main" and target.startswith("dash_"))

    def test_no_module_is_named_like_a_stdlib_module(self):
        for p in PKG.glob("*.py"):
            self.assertNotIn(p.stem, sys.stdlib_module_names)

    def test_every_carved_module_is_in_the_facade_and_every_mixin_in_the_bases(self):
        carved = {p.stem for p in PKG.glob("*.py")} - MOVED_IN - {"__init__", "facade"}
        self.assertEqual(set(facade.SPLIT), carved)
        self.assertEqual(facade.SPLIT[-1], "main")
        for p in PKG.glob("dash_*.py"):
            self.assertIn(p.stem, MIXINS)

    def test_dashboard_is_its_mixins_in_order_and_none_shadows_another(self):
        import importlib
        bases = tuple(getattr(importlib.import_module("spyrig." + m), mixin_class(m))
                      for m in MIXINS if (PKG / f"{m}.py").exists())
        self.assertEqual(d.Dashboard.__bases__, bases or (object,))
        self.assertEqual(d.Dashboard.__mro__, (d.Dashboard, *bases, object))
        plain = {"__module__", "__doc__", "__dict__", "__weakref__", "__qualname__", "__firstlineno__",
                 "__static_attributes__"}
        seen = {k: "Dashboard" for k in vars(d.Dashboard) if k not in plain}
        for b in bases:
            for k in vars(b):
                if k in plain:
                    continue
                with self.subTest(member=k):
                    self.assertNotIn(k, seen, f"{b.__name__}.{k} is also {seen.get(k)}'s")
                    seen[k] = b.__name__
                    if k == "__init__":
                        self.assertEqual(b.__name__, "SessionMixin")

    def test_no_name_is_defined_in_two_carved_modules(self):
        trees, owner = modules(), {}
        for m in facade.SPLIT:
            for n in top_assigned(trees[m]):
                with self.subTest(name=n):
                    self.assertNotIn(n, owner, f"{n}: {owner.get(n)} and {m}")
                    owner[n] = m

    def test_live_names_are_the_global_statements_and_read_through_their_module(self):
        trees = modules()
        found = {}
        for m in facade.SPLIT:
            for n in ast.walk(trees[m]):
                if isinstance(n, ast.Global):
                    found.update(dict.fromkeys(n.names, m))
        self.assertEqual(found, facade.LIVE)
        for m, tree in trees.items():
            for n in ast.walk(tree):
                if isinstance(n, ast.ImportFrom):
                    self.assertFalse({a.name for a in n.names} & set(facade.LIVE), m)
        writes = re.compile(r"\bd\.(%s)\s*=[^=]|patch\.object\(d,\s*[\"'](%s)" % (("|".join(facade.LIVE),) * 2))
        for p in [*(HERE / "tests").glob("*.py"), *(HERE.parent / "demo").glob("*.py")]:
            self.assertIsNone(writes.search(p.read_text(encoding="utf-8")), p.name)

    def test_a_write_reaches_every_module_holding_the_name_and_is_undone(self):
        for name in ("PREFS", "datetime", "FRAME_CACHE_ON", "live_session_ids"):
            with self.subTest(name=name):
                old = getattr(d, name)
                holders = [m for m in facade._modules() if m.__dict__.get(name, facade._NONE) is old]
                self.assertTrue(holders)
                new = object()
                with mock.patch.object(d, name, new):
                    for m in holders:
                        self.assertIs(m.__dict__[name], new, m.__name__)
                for m in holders:
                    self.assertIs(m.__dict__[name], old, m.__name__)
                self.assertIs(getattr(d, name), old)

    def test_a_live_name_follows_the_app(self):
        old = d.UNCAPPED
        try:
            d.set_limits("uncapped")
            self.assertIs(d.UNCAPPED, True)
            d.set_limits("capped")
            self.assertIs(d.UNCAPPED, False)
            with self.assertRaises(AttributeError):
                setattr(d, "UNCAPPED", True)
        finally:
            d.set_limits("uncapped" if old else "capped")

    def test_docstrings_and_annotations(self):
        self.assertEqual(d.__doc__, sys.modules["spyrig.main"].__doc__)
        for name, tree in modules().items():
            with self.subTest(module=name):
                self.assertIsNotNone(ast.get_docstring(tree))
                if name != "__init__":   # a docstring only
                    self.assertTrue(any(isinstance(n, ast.ImportFrom) and n.module == "__future__"
                                        and [a.name for a in n.names] == ["annotations"] for n in tree.body))

    def test_the_launcher_stays_small_and_keeps_its_python_floor(self):
        text = (HERE / "dashboard.py").read_text(encoding="utf-8")
        self.assertIn('requires-python = ">=3.10"', text)
        self.assertLess(len(text.splitlines()), 40)

    def test_no_module_is_over_the_size_aim(self):
        own = any(callable(v) for k, v in vars(d.Dashboard).items() if not k.startswith("__"))
        for p in PKG.glob("*.py"):
            if p.name == "main.py" and own:   # until the carves have moved Dashboard's methods out (split plan S7-S11)
                continue
            with self.subTest(module=p.name):
                self.assertLessEqual(len(p.read_text(encoding="utf-8").splitlines()), OVER.get(p.name, LIMIT))


if __name__ == "__main__":
    unittest.main()
