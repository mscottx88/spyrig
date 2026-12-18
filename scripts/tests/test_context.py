"""The ctx gauge's scale: Claude Code's status-line payload, its settings (autoCompactWindow), the model table and
spyrig's own context window setting; read like Claude Code's "N% until auto-compact"."""
import argparse, importlib.util, json, math, os, subprocess, sys, tempfile, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
os.environ[d.CLAUDE_SETTINGS_ENV] = ""
os.environ[d.CONTEXT_DIR_ENV] = os.path.join(tempfile.gettempdir(), "spyrig-tests-no-context")

_spec = importlib.util.spec_from_file_location("spyrig_statusline", HERE / "spyrig" / "statusline.py")
sl = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(sl)

# A status-line payload as Claude Code 2.1.332 builds it (its statusLine builder and documented schema; field
# names exact, values made up: no real ids, paths or costs). The main session of: Opus 5.5 at 320k
# tokens of a 1M window, so the payload's own used_percentage is 32 while Claude Code's UI said "31% until
# auto-compact" (its auto-compact window was 500k).
SAMPLE = {
    "session_id": "00000000-0000-4000-8000-000000000000", "transcript_path": "/x/s.jsonl", "cwd": "/x",
    "model": {"id": "claude-opus-5-5", "display_name": "Opus 5.5"},
    "workspace": {"current_dir": "/x", "project_dir": "/x", "added_dirs": []},
    "version": "2.1.332", "output_style": {"name": "default"},
    "cost": {"total_cost_usd": 1.0, "total_duration_ms": 1, "total_api_duration_ms": 1, "total_lines_added": 0,
             "total_lines_removed": 0},
    "context_window": {"total_input_tokens": 320_000, "total_output_tokens": 900, "context_window_size": 1_000_000,
                       "current_usage": {"input_tokens": 10, "output_tokens": 900, "cache_creation_input_tokens": 1_990,
                                         "cache_read_input_tokens": 318_000},
                       "used_percentage": 32, "remaining_percentage": 68},
    "exceeds_200k_tokens": True, "fast_mode": False, "effort": {"level": "high"}, "thinking": {"enabled": True},
}


def _reply(mid, read, model="claude-opus-5-5", cwd=""):
    e = {"type": "assistant", "requestId": "r" + mid, "message": {
        "id": mid, "role": "assistant", "model": model, "content": [{"type": "text"}],
        "usage": {"input_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": read, "output_tokens": 10}}}
    if cwd:
        e["cwd"] = cwd
    return json.dumps(e).encode() + b"\n"


def _dash(context_window=None, line=None):
    dash = d.Dashboard.__new__(d.Dashboard); dash.set_theme("mono")
    dash.a = argparse.Namespace(context_window=context_window)
    dash._line = line
    return dash


def _node(read, model="claude-opus-5-5", kind="main", cwd=""):
    u = d.Usage(); u.feed(_reply("m1", read, model, cwd))
    return d.Node("main" if kind == "main" else "a1", kind, "x", None, "active", 0, usage=u)


class Settings(tempfile.TemporaryDirectory):
    """Claude Code settings files for one test: Settings({...}, {...}) -> the env pointing spyrig at them."""
    def __init__(self, *contents):
        super().__init__(); self.contents = contents

    def __enter__(self):
        root = Path(super().__enter__())
        paths = []
        for i, c in enumerate(self.contents):
            p = root / f"s{i}.json"; p.write_text(json.dumps(c)); paths.append(str(p))
        self.patch = unittest.mock.patch.dict(os.environ, {d.CLAUDE_SETTINGS_ENV: os.pathsep.join(paths)})
        self.patch.start()
        return root

    def __exit__(self, *exc):
        self.patch.stop(); return super().__exit__(*exc)


OPUS_500K = {"modelSettings": {"claude-opus-5-5": {"autoCompactWindow": 500_000}}}


class Payload(unittest.TestCase):
    def test_context_keeps_the_window_numbers_and_the_model_only(self):
        self.assertEqual(sl.context(SAMPLE), {"context_window_size": 1_000_000, "total_input_tokens": 320_000,
                                              "used_percentage": 32, "remaining_percentage": 68,
                                              "model_id": "claude-opus-5-5", "exceeds_200k_tokens": True})
        self.assertEqual(sl.context({"context_window": {"context_window_size": 0}}), {})
        self.assertEqual(sl.context({"context_window": {"used_percentage": None}}), {})
        self.assertEqual(sl.context([1]), {})

    def test_the_shape_has_key_names_and_types_but_no_values(self):
        shape = json.dumps(sl.shape(SAMPLE))
        self.assertIn('"context_window_size": "number"', shape)
        self.assertIn('"current_usage": {"input_tokens": "number"', shape)
        for value in ("claude-opus-5-5", "Opus 5.5", "/x", "2.1.332", "00000000"):
            self.assertNotIn(value, shape)

    def test_the_script_saves_the_context_per_session_and_the_shape(self):
        with tempfile.TemporaryDirectory() as t:
            env = dict(os.environ, HOME=t, SPYRIG_RATE=str(Path(t) / "r.json"), SPYRIG_CONTEXT=str(Path(t) / "ctx"))
            r = subprocess.run([sys.executable, str(HERE / "spyrig" / "statusline.py")], input=json.dumps(SAMPLE).encode(),
                               capture_output=True, env=env, timeout=20)
            self.assertEqual((r.returncode, r.stdout.decode()), (0, "Opus 5.5\n"))
            saved = json.loads((Path(t) / "ctx" / f"{SAMPLE['session_id']}.json").read_text())
            self.assertEqual((saved["context_window_size"], saved["model_id"]), (1_000_000, "claude-opus-5-5"))
            self.assertNotIn("cost", saved); self.assertNotIn("transcript_path", saved)
            shape = json.loads((Path(t) / ".claude/agent-dashboard/statusline-shape.json").read_text())
            self.assertEqual((shape["version"], shape["shape"]["context_window"]["used_percentage"]), ("2.1.332", "number"))
            self.assertEqual(d.read_line_context(SAMPLE["session_id"], Path(t) / "ctx" / f"{SAMPLE['session_id']}.json")
                             ["context_window_size"], 1_000_000)
            bad = dict(SAMPLE, session_id="../escape")                     # a session id that is not a plain name
            subprocess.run([sys.executable, str(HERE / "spyrig" / "statusline.py")], input=json.dumps(bad).encode(),
                           capture_output=True, env=env, timeout=20)
            self.assertEqual(len(list((Path(t) / "ctx").iterdir())), 1)
            self.assertFalse((Path(t) / "escape.json").exists())

    def test_read_line_context_rejects_what_has_no_window(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "c.json"
            self.assertIsNone(d.read_line_context("s", p))
            for bad in ("nope", "[1]", json.dumps({"context_window_size": 0}), json.dumps({"model_id": "x"})):
                p.write_text(bad)
                self.assertIsNone(d.read_line_context("s", p), bad)


class Regression(unittest.TestCase):
    def test_320k_on_opus_5_5_reads_69_percent_like_claude_code_not_32(self):
        """spyrig said `ctx 32%` while Claude Code said "31% until auto-compact"."""
        with Settings(OPUS_500K):
            c = d.context_info("claude-opus-5-5", 320_000, None, None, *d.settings_compact_window("claude-opus-5-5"))
            self.assertEqual((c.window, c.compact_window, c.compact_at), (1_000_000, 500_000, 467_000))
            self.assertEqual(d.ctx_pct(320_000, c.compact_at), 69)
            # Claude Code: round((467000 - 320000) / 467000 * 100) = 31 % left
            self.assertEqual(100 - d.ctx_pct(320_000, c.compact_at), round((467_000 - 320_000) / 467_000 * 100))
            for line in (None, sl.context(SAMPLE)):                     # with or without the status line
                with self.subTest(status_line=bool(line)):
                    dash = _dash(line=line)
                    t = dash.gauge_line(_node(320_000)).plain
                    self.assertIn(" 69%", t); self.assertNotIn(" 32%", t)
                    self.assertEqual(dash.ctx_text(_node(320_000)).spans[-1].style, dash.th["fg"])   # under 70 %
            self.assertEqual(_dash().ctx_text(_node(338_883)).spans[-1].style, _dash().th["warn"])  # 73 %: warn
            self.assertEqual(_dash().ctx_text(_node(430_000)).spans[-1].style, _dash().th["fail"])  # 92 %: fail
            src = _dash(line=sl.context(SAMPLE)).gauge_full(_node(320_000))[2].plain
            self.assertIn("window from status line", src); self.assertIn("auto-compact window 500k from settings", src)

    def test_the_same_model_in_a_subagent_reads_the_same(self):
        with Settings(OPUS_500K):
            self.assertIn(" 69%", _dash().gauge_line(_node(320_000, kind="agent")).plain)


class Rules(unittest.TestCase):
    def test_ctx_pct_mirrors_claude_codes_rounding(self):
        # JS Math.round((T - t) / T * 100) evaluated the same way: half rounds up, then 100 minus it, never over 100
        self.assertEqual([d.ctx_pct(t, 1000) for t in (0, 4, 6, 685, 994, 995, 1000, 1400)], [0, 0, 1, 68, 99, 99, 100, 100])   # 685: 31.5 % left -> 32
        self.assertEqual(d.ctx_pct(320_000, 467_000), 69)

    def test_without_settings_the_auto_compact_window_is_the_window(self):
        c = d.context_info("claude-opus-5-5")
        self.assertEqual((c.compact_at, c.compact_src), (967_000, "window"))
        self.assertEqual(d.context_info("claude-opus-4-5").compact_at, 200_000 - 20_000 - 13_000)
        self.assertIn("an estimate", c.source())

    def test_settings_precedence(self):
        model = "claude-opus-5-5"
        with Settings({"autoCompactWindow": 400_000}):
            self.assertEqual(d.settings_compact_window(model)[0], 400_000)                       # top level
        with Settings({"autoCompactWindow": 400_000, **OPUS_500K}):
            self.assertEqual(d.settings_compact_window(model)[0], 500_000)                       # per model first
            self.assertEqual(d.settings_compact_window("claude-sonnet-5-5")[0], 400_000)
        with Settings(OPUS_500K, {"autoCompactWindow": 300_000}):
            self.assertEqual(d.settings_compact_window(model)[0], 300_000)                       # a later top level drops it
        with Settings(OPUS_500K, {"modelSettings": {"claude-opus-5-5": {"autoCompactWindow": 600_000}}}):
            self.assertEqual(d.settings_compact_window(model)[0], 600_000)                       # the later file wins
        with Settings({**OPUS_500K, "env": {"CLAUDE_CODE_AUTO_COMPACT_WINDOW": "250000"}}):
            self.assertEqual(d.settings_compact_window(model)[0], 250_000)                       # env first
        with Settings({"modelSettings": {"claude-opus-5-5": {"autoCompactWindow": "auto"}}}):
            self.assertEqual(d.settings_compact_window(model), (None, ""))
        with Settings({"autoCompactWindow": 50_000}, {"autoCompactWindow": True}):
            self.assertEqual(d.settings_compact_window(model), (None, ""))                       # under 100k / not a number
        with Settings(OPUS_500K):
            self.assertEqual(d.settings_compact_window("claude-opus-5-5[1m]")[0], 500_000)       # the [1m] id too
            self.assertEqual(d.settings_compact_window("claude-opus-4-5"), (None, ""))

    def test_the_auto_compact_window_is_clamped_to_the_window(self):
        c = d.context_info("claude-opus-4-5", 0, None, None, 500_000)
        self.assertEqual((c.compact_window, c.compact_at), (200_000, 167_000))

    def test_the_status_line_window_counts_only_for_the_main_session_and_its_model(self):
        line = {"context_window_size": 400_000, "model_id": "claude-opus-5-5"}
        self.assertEqual(_dash(line=line).ctx(_node(1)).window, 400_000)
        self.assertEqual(_dash(line=line).ctx(_node(1)).window_src, "status line")
        self.assertEqual(_dash(line=line).ctx(_node(1, kind="agent")).window, 1_000_000)        # an agent: the table
        self.assertEqual(_dash(line={**line, "model_id": "claude-sonnet-5"}).ctx(_node(1)).window, 1_000_000)

    def test_the_spyrig_setting_wins_over_the_status_line_and_settings(self):
        with Settings(OPUS_500K):
            c = _dash(context_window=200_000, line=sl.context(SAMPLE)).ctx(_node(100_000))
            self.assertEqual((c.window, c.compact_at, c.window_src), (200_000, 167_000, "setting"))
            self.assertIn(" 60%", _dash(context_window=200_000).gauge_line(_node(100_000)).plain)

    def test_project_settings_of_the_sessions_folder_are_read(self):
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as proj:
            (Path(proj) / ".claude").mkdir()
            (Path(proj) / ".claude/settings.local.json").write_text(json.dumps(OPUS_500K))
            env = {k: v for k, v in os.environ.items() if k != d.CLAUDE_SETTINGS_ENV}
            with unittest.mock.patch.dict(os.environ, {**env, "HOME": home}, clear=True):
                self.assertEqual(d.claude_settings_files(proj)[0], Path(home) / ".claude/settings.json")
                n = _node(320_000, cwd=proj)
                self.assertEqual(n.usage.cwd, proj)
                self.assertIn(" 69%", _dash().gauge_line(n).plain)
                self.assertIn(" 33%", _dash().gauge_line(_node(320_000)).plain)   # no folder: 320k of 967k

    def test_a_compaction_drops_the_gauge_to_its_post_tokens_at_once(self):
        u = d.Usage(); u.feed(_reply("m1", 349_700))
        u.feed(json.dumps({"type": "system", "subtype": "compact_boundary", "timestamp": "2026-11-28T18:10:32Z",
                           "compactMetadata": {"trigger": "manual", "preTokens": 349_835, "postTokens": 25_719}}).encode() + b"\n")
        self.assertEqual((u.last, u.peak), (25_719, 349_700))
        u.feed(_reply("m2", 31_000))
        self.assertEqual(u.last, 31_000)

    def test_unknown_models_and_ids(self):
        self.assertEqual(d.model_key("us.anthropic.claude-opus-5-5"), "claude-opus-5-5")
        self.assertEqual(d.model_key("claude-sonnet-4-5@20250929"), "claude-sonnet-4-5")
        self.assertEqual(d.model_key("anthropic.claude-opus-4-1-20250805-v1:0"), "claude-opus-4-1")
        self.assertIsNone(d.model_key("opus")); self.assertIsNone(d.model_key("gpt-x"))

    def test_the_compaction_eta_counts_down_to_the_same_point(self):
        with Settings(OPUS_500K):
            u = d.Usage()
            for i in range(8):
                u.feed(_reply(f"m{i}", 300_000 + i * 10_000))         # 370k last, +10k a reply
            n = d.Node("main", "main", "x", None, "active", 0, usage=u)
            dash = _dash(); dash.opt = lambda k: True
            want = math.ceil((467_000 - 370_000) / 10_000)
            self.assertEqual(u.runway(dash.ctx(n).compact_at), want)
            self.assertIn(f"compacts in ~{want} replies", dash.gauge_line(n).plain)


if __name__ == "__main__":
    unittest.main()
