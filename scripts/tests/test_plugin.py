"""The plugin packaging: manifests, hooks.json, and the bin/spyrig launcher (Python and rich checks, the shim)."""
import json, os, re, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAUNCHER = ROOT / "bin" / "spyrig"
EVENTS = ("Notification", "Stop", "SubagentStop", "UserPromptSubmit", "PermissionRequest", "PermissionDenied",
          "StopFailure", "SubagentStart", "SessionStart", "SessionEnd", "PreCompact", "PostCompact",
          "Elicitation", "ElicitationResult")


def run(args, env=None, **kw):
    base = {k: v for k, v in os.environ.items() if not k.startswith(("SPYRIG_", "CLAUDE_"))}
    return subprocess.run(["bash", str(LAUNCHER), *args], capture_output=True, text=True, timeout=60,
                          env={**base, **(env or {})}, **kw)


def fake_python(folder: Path, body: str) -> Path:
    p = folder / "fakepy"
    p.write_text("#!/usr/bin/env bash\n" + body + "\n")
    p.chmod(0o755)
    return p


class Manifests(unittest.TestCase):
    def test_marketplace_lists_this_plugin_at_the_root(self):
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
        plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
        self.assertEqual(plugin["name"], "spyrig")
        self.assertRegex(plugin["version"], r"^\d+\.\d+\.\d+$")
        self.assertEqual(market["name"], "spyrig")
        entry, = market["plugins"]
        self.assertEqual((entry["name"], entry["source"]), ("spyrig", "./"))
        self.assertNotIn("version", entry)          # one place only: plugin.json wins and validate warns on both
        self.assertNotIn("email", json.dumps(plugin) + json.dumps(market))

    def test_hooks_run_the_shipped_hook_script_for_each_event(self):
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text())["hooks"]
        self.assertEqual(sorted(hooks), sorted(EVENTS))
        for event in EVENTS:
            (group,) = hooks[event]
            (h,) = group["hooks"]
            self.assertEqual(h["type"], "command")
            m = re.fullmatch(r'python3 "\$\{CLAUDE_PLUGIN_ROOT\}/(.+)"', h["command"])
            self.assertIsNotNone(m, h["command"])
            self.assertTrue((ROOT / m.group(1)).is_file(), m.group(1))
            self.assertLessEqual(h["timeout"], 10)

    def test_no_personal_paths_in_shipped_files(self):
        # what git would ship or pick up (tracked, and untracked but not ignored): installed dependencies such as
        # demo/node_modules are ignored and never shipped; outside a git checkout, every file but those
        try:
            listed = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                                    capture_output=True, check=True).stdout.decode().split("\0")
            files = [ROOT / f for f in listed if f]
        except (OSError, subprocess.CalledProcessError):
            files = [p for p in ROOT.rglob("*") if "node_modules" not in p.parts]
        for p in files:
            if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts:
                text = p.read_text(errors="replace")
                self.assertNotRegex(text, r"/home/[a-z]", str(p.relative_to(ROOT)))


class Launcher(unittest.TestCase):
    def test_help_runs_the_dashboard(self):
        r = run(["--help"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("usage", r.stdout.lower())

    def test_missing_rich_says_how_to_install_it_and_installs_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            py = fake_python(Path(t), f'exec "{sys.executable}" -S "$@"')     # -S: no site-packages, so no rich
            r = run(["--list"], env={"SPYRIG_PYTHON": str(py)})
        self.assertEqual(r.returncode, 1)
        for hint in ("rich", "apt install python3-rich", "pip install --user", "uv", "pipx"):
            self.assertIn(hint, r.stderr)

    def test_old_or_missing_python_is_reported(self):
        with tempfile.TemporaryDirectory() as t:
            r = run(["--list"], env={"SPYRIG_PYTHON": str(fake_python(Path(t), "exit 1"))})
            self.assertEqual(r.returncode, 1); self.assertIn("Python 3.10", r.stderr)
            r = run(["--list"], env={"SPYRIG_PYTHON": str(Path(t) / "nope")})
            self.assertEqual(r.returncode, 1); self.assertIn("was not found", r.stderr)

    def test_statusline_runs_without_rich(self):
        with tempfile.TemporaryDirectory() as t:
            py = fake_python(Path(t), f'exec "{sys.executable}" -S "$@"')
            r = run(["--statusline"], env={"SPYRIG_PYTHON": str(py), "HOME": t}, input="{}")
        self.assertEqual(r.returncode, 0, r.stderr)


class InstallLauncher(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.bin = self.home / "bin"
        self.env = {"HOME": str(self.home), "PATH": f"{self.bin}:{os.environ['PATH']}"}

    def register(self, install_path: Path):
        reg = self.home / ".claude" / "plugins" / "installed_plugins.json"
        reg.parent.mkdir(parents=True, exist_ok=True)
        reg.write_text(json.dumps({"version": 2, "plugins": {"spyrig@spyrig": [
            {"scope": "user", "installPath": str(install_path), "version": "0.1.0"}]}}))

    def test_writes_a_shim_that_finds_the_installed_plugin(self):
        r = run(["--install-launcher", str(self.bin)], env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("not on your PATH", r.stdout)
        shim = self.bin / "spyrig"
        self.assertTrue(os.access(shim, os.X_OK))
        self.assertNotIn(str(ROOT), shim.read_text())         # resolved at run time, never baked in
        base = {k: v for k, v in os.environ.items() if not k.startswith(("SPYRIG_", "CLAUDE_"))}
        go = lambda: subprocess.run([str(shim), "--help"], capture_output=True, text=True, timeout=60, env={**base, **self.env})
        r = go()
        self.assertEqual(r.returncode, 1); self.assertIn("not installed", r.stderr); self.assertIn("/plugin install spyrig@spyrig", r.stderr)
        self.register(ROOT)
        r = go()
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("usage", r.stdout.lower())

    def test_never_replaces_a_spyrig_it_did_not_write_unless_forced(self):
        self.bin.mkdir()
        own = self.bin / "spyrig"
        own.write_text("#!/usr/bin/env bash\necho mine\n")
        r = run(["--install-launcher", str(self.bin)], env=self.env)
        self.assertEqual(r.returncode, 1); self.assertIn("left it alone", r.stderr)
        self.assertIn("echo mine", own.read_text())
        self.assertEqual(run(["--install-launcher", str(self.bin), "--force"], env=self.env).returncode, 0)
        self.assertNotIn("echo mine", own.read_text())
        self.assertEqual(run(["--install-launcher", str(self.bin)], env=self.env).returncode, 0)   # its own shim: replaced freely

    def test_says_when_the_folder_is_not_on_path(self):
        r = run(["--install-launcher", str(self.home / "elsewhere")], env={"HOME": str(self.home)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("not on your PATH", r.stdout)


if __name__ == "__main__":
    unittest.main()
