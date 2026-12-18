"""Phase 2: model and cost badges, stories, same-file warning, compaction ETA, cache countdown,
background tasks, test-lock queue, error counts and the usage window."""
import argparse, io, json, os, subprocess, sys, tempfile, time, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard as d
# Hermetic ctx gauges: no Claude Code settings (autoCompactWindow) and no status-line files from this machine.
os.environ[d.CLAUDE_SETTINGS_ENV] = ""
os.environ[d.CONTEXT_DIR_ENV] = os.path.join(tempfile.gettempdir(), "spyrig-tests-no-context")
from rich.console import Console
from rich.text import Text
from test_attention import Session, SessionCase, AID, msg, ts, _render


def reply(mid, sec=0, inp=0, w5=0, w1h=0, read=0, out=0, model="claude-opus-5-5", effort=None, speed=None, content=None):
    u = {"input_tokens": inp, "cache_creation_input_tokens": w5 + w1h, "cache_read_input_tokens": read, "output_tokens": out,
         "cache_creation": {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1h}}
    if speed:
        u["speed"] = speed
    e = {"type": "assistant", "timestamp": ts(sec), "requestId": "r" + mid,
         "message": {"id": mid, "role": "assistant", "model": model, "content": content or [{"type": "text", "text": "x"}], "usage": u}}
    if effort:
        e["effort"] = e["perTurnEffort"] = effort
    return e


def feed(*entries) -> d.Usage:
    u = d.Usage()
    u.feed(b"".join(json.dumps(e, separators=(",", ":")).encode() + b"\n" for e in entries))
    return u


class Prices(unittest.TestCase):
    def test_one_table_and_the_longest_match(self):
        self.assertEqual(d.price_of("claude-opus-5-5")[0], "claude-opus-5-5")
        self.assertEqual(d.price_of("claude-opus-5")[0], "claude-opus-5")
        self.assertEqual(d.price_of("claude-opus-5-5[1m]")[0], "claude-opus-5-5")
        self.assertEqual(d.price_of("claude-haiku-4-5-20251001")[0], "claude-haiku-4-5")
        self.assertIsNone(d.price_of("gpt-x")); self.assertIsNone(d.price_of("<synthetic>")); self.assertIsNone(d.price_of(""))

    def test_reply_cost_by_token_kind(self):
        # opus 5.5: $4 in, $20 out, $0.20 cache read; writes 1.25x (5 min) and 2x (1 h) input
        self.assertAlmostEqual(d.reply_cost("claude-opus-5-5", 1_000_000, 0, 0, 0, 0), 4.0)
        self.assertAlmostEqual(d.reply_cost("claude-opus-5-5", 0, 1_000_000, 0, 0, 0), 5.0)
        self.assertAlmostEqual(d.reply_cost("claude-opus-5-5", 0, 0, 1_000_000, 0, 0), 8.0)
        self.assertAlmostEqual(d.reply_cost("claude-opus-5-5", 0, 0, 0, 1_000_000, 0), 0.2)
        self.assertAlmostEqual(d.reply_cost("claude-opus-5-5", 0, 0, 0, 0, 1_000_000), 20.0)
        self.assertAlmostEqual(d.reply_cost("claude-opus-5-5", 0, 0, 0, 0, 1_000_000, fast=True), 40.0)
        self.assertAlmostEqual(d.reply_cost("claude-haiku-5-5", 100_000, 0, 0, 0, 0), 0.01)
        self.assertAlmostEqual(d.reply_cost("claude-haiku-5-5", 100_001, 0, 0, 0, 0), 0.0500005)   # past 100K: 5x
        self.assertIsNone(d.reply_cost("mystery", 1, 0, 0, 0, 1))

    def test_short_model(self):
        self.assertEqual(d.short_model("claude-opus-5-5", "high"), "Opus·high")
        self.assertEqual(d.short_model("claude-sonnet-5-5[1m]"), "Sonnet")
        self.assertEqual(d.short_model("sonnet", "low"), "sonnet·low")


class UsageExtras(unittest.TestCase):
    def test_cost_effort_span_and_replacement(self):
        u = feed(msg("user", 1, "go"), reply("m1", 2, inp=1_000_000, effort="high"),
                 reply("m1", 2, inp=1_000_000, effort="high"),                      # the same reply logged again
                 reply("m2", 5, out=1_000_000, model="mystery"), msg("user", 9, "later"))
        self.assertAlmostEqual(u.cost, 4.0); self.assertEqual(u.unpriced, 1); self.assertEqual(u.messages, 2)
        self.assertEqual(u.effort, "high")
        self.assertEqual(u.last_ts - u.first_ts, 8.0)
        u.feed(json.dumps(reply("m2", 5, out=2_000_000, model="claude-opus-5-5")).encode() + b"\n")   # re-logged, priced now
        self.assertAlmostEqual(u.cost, 44.0); self.assertEqual(u.unpriced, 0)

    def test_cache_ttl_and_countdown(self):
        u = feed(reply("m1", 0, w1h=5000))
        self.assertEqual(u.ttl, 3600)
        start = d.epoch(ts(0))
        self.assertEqual(u.cache_left(start + 60), 3540)
        u = feed(reply("m1", 0, w5=5000), reply("m2", 10, read=5000))     # a read keeps the TTL it had
        self.assertEqual(u.ttl, 300)
        self.assertLess(u.cache_left(d.epoch(ts(10)) + 400), 0)
        self.assertIsNone(d.Usage().cache_left(0))

    def test_errors_from_api_retries_api_messages_and_tool_results(self):
        u = feed({"type": "system", "subtype": "api_error", "timestamp": ts(1), "error": {"formatted": "Overloaded"},
                  "retryAttempt": 2, "maxRetries": 10},
                 {"type": "assistant", "timestamp": ts(2), "isApiErrorMessage": True,
                  "message": {"role": "assistant", "model": "<synthetic>", "content": [{"type": "text", "text": "API Error: 529"}],
                              "usage": {"input_tokens": 0, "output_tokens": 0}}},
                 msg("user", 3, [{"type": "tool_result", "tool_use_id": "t", "is_error": True, "content": "Exit code 1"}]),
                 msg("user", 4, [{"type": "tool_result", "tool_use_id": "u", "is_error": False, "content": "ok"}]))
        self.assertEqual([(k, t) for _, k, t in u.errors],
                         [("api", "Overloaded · retry 2/10"), ("api", "API Error: 529"), ("tool", "Exit code 1")])
        self.assertEqual(len(u.recent_errors(d.epoch(ts(4)))), 3)
        self.assertEqual(u.recent_errors(d.epoch(ts(4)) + d.ERROR_WINDOW + 10), [])
        self.assertEqual(u.messages, 0)

    def test_edited_files(self):
        edit = lambda name, key, p: [{"type": "tool_use", "id": p, "name": name, "input": {key: p}}]
        u = feed(reply("m1", 1, inp=1, content=edit("Edit", "file_path", "/a.py")),
                 reply("m2", 2, inp=1, content=edit("NotebookEdit", "notebook_path", "/n.ipynb")),
                 reply("m3", 3, inp=1, content=edit("Read", "file_path", "/r.py")))
        self.assertEqual(set(u.files), {"/a.py", "/n.ipynb"})

    def test_runway_only_when_steady_and_compaction_resets_it(self):
        grow = [reply(f"m{i}", i, read=100_000 + i * 10_000) for i in range(8)]
        u = feed(*grow)
        # last 170k, +10k a reply; runway takes the auto-compact point (Ctx.compact_at)
        self.assertEqual(u.runway(d.compact_point(1_000_000, 128_000)), 80)   # 967k - 170k = 797k: 80 replies
        self.assertEqual(u.runway(d.compact_point(200_000, 32_000)), 0)       # 167k: already past it
        self.assertEqual(u.runway(184_000), 2)                                # 184k - 170k = 14k: 2 replies
        self.assertIsNone(feed(*grow[:5]).runway(1_000_000))         # too few replies
        jumpy = feed(*[reply(f"m{i}", i, read=100_000 + (i * 2_000 if i < 6 else 12_000 + (i - 5) * 60_000)) for i in range(10)])
        self.assertIsNone(jumpy.runway(1_000_000))                   # the recent half grows much faster
        u.feed(json.dumps({"type": "system", "subtype": "compact_boundary", "timestamp": ts(9),
                           "compactMetadata": {"trigger": "auto", "preTokens": 170_000}}).encode() + b"\n")
        self.assertIsNone(u.runway(1_000_000))
        self.assertEqual(u.compactions[-1][1:], ("auto", 170_000))
        dropped = feed(*grow, reply("m9", 9, read=30_000))         # a big drop without a marker also resets
        self.assertEqual(dropped.ctx_hist, [30_000])


class TranscriptExtras(unittest.TestCase):
    def test_compaction_step_and_background_launch_details(self):
        rows = [
            {"type": "system", "subtype": "compact_boundary", "timestamp": ts(1), "compactMetadata": {"trigger": "manual", "preTokens": 348745}},
            msg("assistant", 2, [{"type": "tool_use", "id": "u1", "name": "Bash", "input": {"run_in_background": True, "description": "gate", "command": "x"}},
                                 {"type": "tool_use", "id": "u2", "name": "Monitor", "input": {"description": "watch", "command": "y"}}]),
            msg("user", 3, [{"type": "tool_result", "tool_use_id": "u1", "content":
                             "Command running in background with ID: bxv3o8g9c. Output is being written to: /tmp/x/bxv3o8g9c.output. You will be notified"},
                            {"type": "tool_result", "tool_use_id": "u2", "content":
                             "Monitor started (task b8xpu19ou, expires in 30m unless the source ends first)"}]),
        ]
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.jsonl"
            p.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
            tr = d.Transcript(p); tr.poll()
        self.assertEqual(tr.steps[0][1:3], ["event", "⟲ context compacted (manual) · 349k tokens before"])
        self.assertEqual(tr.bg_meta["bxv3o8g9c"]["out"], "/tmp/x/bxv3o8g9c.output")
        self.assertEqual(tr.bg["b8xpu19ou"][0], "Monitor")
        self.assertEqual(tr.bg_meta["b8xpu19ou"]["expires"] - tr.bg_meta["b8xpu19ou"]["ts"], 1800)


class Stories(unittest.TestCase):
    def test_story_key(self):
        for text, key in (("Review API 54-20 (Sonnet)", "API 54-20"), ("Review web 28-12", "web 28-12"),
                          ("fix(story-28-12): x", "28-12"), ("Implement 54-17", "54-17"),
                          ("Deferred sweep API (AJO)", ""), ("run on 2026-11-26", ""), ("api and web 54-1", "54-1"),
                          ("version 1.2-3", "")):
            with self.subTest(text=text):
                self.assertEqual(d.story_key(text), key)

    def test_points_are_fibonacci_at_10_agent_hours_each_minimum_1(self):
        self.assertEqual([d.story_points(h) for h in (0, 4, 10, 10.1, 25, 31, 80, 81)], [1, 1, 1, 2, 3, 5, 8, 13])


class SessionFeatures(SessionCase):
    def second_agent(self, s, aid="a2222"):
        p = s.agent.parent / f"agent-{aid}.jsonl"
        p.write_text("")
        (s.tasks / f"{aid}.output").symlink_to(p)
        return aid, p

    def test_same_file_marks_both_live_agents_and_lists_the_paths(self):
        s = self.session()
        a2, p2 = self.second_agent(s)
        now_ts = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
        edit = [{"type": "tool_use", "id": "e", "name": "Edit", "input": {"file_path": "/repo/x.ts"}}]
        live = lambda i: {**reply(i, content=edit, inp=1), "timestamp": now_ts}
        s.write(s.agent, live("m1")); s.write(p2, live("m2"))
        ns = s.nodes()
        self.assertEqual(ns[AID].same, [("/repo/x.ts", [ns[a2].title])])
        self.assertEqual(ns[a2].same, [("/repo/x.ts", [ns[AID].title])])
        self.assertIn("⇆ same file", _render(s.dash.panel(ns, ns[AID], 6), 140))
        self.assertTrue(any("same file as" in r.plain and "/repo/x.ts" in r.plain for r in s.dash.zoom_rows(ns[AID], time.time())))
        s.write(p2, {**reply("m3", content=[{"type": "tool_use", "id": "h", "name": "SubagentHandback", "input": {}}], inp=1),
                     "timestamp": now_ts})
        ns = s.nodes()
        self.assertEqual((ns[AID].same, ns[a2].state), ([], "reported"))       # a finished agent no longer counts
        s.dash.a.same_file = False
        s.write(p2, live("m4"))

    def test_story_rows_sum_agent_spans(self):
        s = self.session()
        a2, p2 = self.second_agent(s)
        s.agent.with_suffix(".meta.json").write_text(json.dumps({"description": "Implement web 28-12"}))   # beside the transcript
        p2.with_suffix(".meta.json").write_text(json.dumps({"description": "Review web 28-12 (Sonnet)"}))
        hour = lambda h: f"2026-11-26T{h:02d}:00:00.000Z"
        s.write(s.agent, {**msg("user", 0, "go"), "timestamp": hour(1)}, {**msg("user", 0, "end"), "timestamp": hour(13)})
        s.write(p2, {**msg("user", 0, "go"), "timestamp": hour(2)}, {**msg("user", 0, "end"), "timestamp": hour(5)})
        s.nodes()
        self.assertEqual(s.dash.story_rows(), [("web 28-12", 2, 15.0, 2)])
        text = "\n".join(l.plain for l in s.dash.info_lines(time.time()))
        self.assertIn("web 28-12", text); self.assertIn("15.0 h", text); self.assertIn("2 pt", text)

    def test_background_rows_monitor_expiry_last_line_and_no_env_files(self):
        s = self.session()
        out = s.root / "bx1.output"; out.write_text("step 1\n\x1b[32mall 12 passed\x1b[0m\n\n")
        env = s.root / ".env.e2e"; env.write_text("SECRET_TOKEN=abc\n")
        link = s.root / "b3.output"; link.symlink_to(env)
        ended = s.root / "b4.output"; ended.write_text("x\n[exited with code 1]\n")
        now = float(int(time.time()))
        iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(t))
        launch = lambda tid, name, sec, result: [
            {**msg("assistant", 0, [{"type": "tool_use", "id": "u" + tid, "name": name,
                                     "input": {"run_in_background": True, "description": name + " " + tid, "command": "x"}}]), "timestamp": iso(sec)},
            {**msg("user", 0, [{"type": "tool_result", "tool_use_id": "u" + tid, "content": result}]), "timestamp": iso(sec)}]
        s.write(s.main, *launch("bx1", "Bash", now - 60, f"Command running in background with ID: bx1. Output is being written to: {out}. ok"),
                *launch("b3", "Bash", now - 50, f"Command running in background with ID: b3. Output is being written to: {link}. ok"),
                *launch("b4", "Bash", now - 40, f"Command running in background with ID: b4. Output is being written to: {ended}. ok"),
                *launch("m1", "Monitor", now - 600, "Monitor started (task m1, expires in 30m unless the source ends first)"),
                *launch("m2", "Monitor", now - 3600, "Monitor started (task m2, expires in 30m unless the source ends first)"))
        s.nodes()
        rows = {r[2]: r for r in s.dash.bg_rows(now)}
        self.assertEqual(rows["bx1"][6], "all 12 passed")
        self.assertEqual(rows["b3"][6], "")                                   # never read from a .env file
        self.assertEqual(rows["m1"][5:], ("watching", "expires in 20m"))
        self.assertEqual(rows["m2"][5], "expired")
        self.assertEqual(rows["b4"][5], "failed")                             # its exit line, no notice read
        self.assertEqual(rows["bx1"][5], "dead")                              # no notice, no process: never "running"
        text = "\n".join(l.plain for l in s.dash.info_lines(now))
        self.assertNotIn("SECRET", text)
        self.assertIn("all 12 passed", text)

    def test_cache_countdown_on_an_idle_box_and_cold_after(self):
        s = self.session()
        s.dash.a.cost = s.dash.a.model_badge = False
        now = float(int(time.time()))
        iso = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(now - 120))
        s.write(s.main, {**reply("m1", w5=5000, inp=1), "timestamp": iso})
        ns = s.nodes()
        n = ns["main"]
        for state, want in (("active", None), ("input", "cache 3m"), ("idle", "cache 3m")):
            n.state = state
            got = [f.plain.strip() for f in s.dash.badge_forms(n, now)]
            self.assertEqual(got[:1], [want] if want else [])
        n.state = "input"
        self.assertEqual(s.dash.badge_forms(n, now + 400)[0].plain.strip(), "cache cold")
        s.dash.a.cache_timer = False
        self.assertEqual(s.dash.badge_forms(n, now), [])

    def test_badges_shorten_to_fit_and_every_setting_hides_its_badge(self):
        s = self.session()
        now_ts = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
        s.write(s.agent, {**reply("m1", read=120_000, out=5000, effort="xhigh"), "timestamp": now_ts},
                {**msg("user", 0, [{"type": "tool_result", "tool_use_id": "t", "is_error": True, "content": "boom"}]), "timestamp": now_ts})
        ns = s.nodes()
        n = ns[AID]
        top = lambda w: _render(s.dash.panel(ns, n, 5), w).splitlines()[0]
        wide = top(160)
        for want in ("✗ 1 error", "Opus·xhigh", "≈$", "ctx"):
            self.assertIn(want, wide)
        self.assertNotIn("est.", wide)                               # the cost badge is the mark and the amount
        mid = top(70)
        self.assertIn("✗1", mid); self.assertIn("ctx", mid)
        self.assertNotIn("Opus·xhigh", mid)
        self.assertEqual(len(top(30)), 30)
        s.dash.gauge_at = "off"
        self.assertIn("Opus·xhigh", top(160)); self.assertNotIn("ctx", top(160))
        for key, gone in (("errors", "✗"), ("model_badge", "Opus"), ("cost", "≈$")):
            setattr(s.dash.a, key, False)
            self.assertNotIn(gone, top(160), key)
        s.dash.gauge_at = "bottom"
        for key in ("errors", "model_badge", "cost"):
            setattr(s.dash.a, key, True)
        self.assertIn("✗ 1 error", top(160))
        self.assertIn("ctx", _render(s.dash.panel(ns, n, 5), 160).splitlines()[-1])
        rows = "\n".join(r.plain for r in s.dash.zoom_rows(n, time.time()))
        self.assertIn("✗ 1 error in the last 15 min · 0 API · 1 tool", rows)
        self.assertIn("boom", rows); self.assertIn("effort xhigh", rows)

    def test_every_theme_renders_the_badges_info_and_header(self):
        for name in d.THEMES:
            with self.subTest(theme=name):
                s = Session(tempfile.mkdtemp(), theme=name)
                try:
                    now_ts = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
                    s.write(s.main, {**reply("m1", read=50_000, inp=10, effort="high"), "timestamp": now_ts})
                    s.write(s.agent, {**reply("m2", read=50_000, inp=10), "timestamp": now_ts},
                            {**msg("user", 0, [{"type": "tool_result", "tool_use_id": "t", "is_error": True, "content": "x"}]), "timestamp": now_ts})
                    s.agent.with_suffix(".meta.json").write_text(json.dumps({"description": "Implement 54-17"}))
                    (lock := s.root / "tests.lock").write_text("")
                    rate = s.root / "rate.json"
                    rate.write_text(json.dumps({"rate_limits": {"five_hour": {"used_percentage": 23.4, "resets_at": time.time() + 7200},
                                                                "seven_day": {"used_percentage": 97, "resets_at": time.time() + 86400 * 3}}}))
                    with unittest.mock.patch.dict(os.environ, {d.RATE_FILE_ENV: str(rate), "SPYRIG_TEST_LOCK": str(lock)}):
                        s.nodes()
                        frame = _render(s.dash.render(170, 40, fresh=False), 170, 40)
                        self.assertIn("≈$", frame); self.assertNotIn("est.", frame); self.assertRegex(frame, r"5h 23% ↻(2h00m|1h59m)"); self.assertIn("7d 97%", frame)
                        self.assertIn("✗", frame); self.assertIn("Opus·high", frame)
                        s.dash.key("i")
                        frame = _render(s.dash.render(170, 40, fresh=False), 170, 40)
                        self.assertIn("Stories", frame); self.assertIn("Background tasks & monitors", frame); self.assertIn("Test lock", frame)
                        out = io.StringIO()
                        Console(file=out, width=170, height=40, force_terminal=True, color_system="truecolor").print(
                            s.dash.render(170, 40, fresh=False), height=40)
                        self.assertIn("\x1b[", out.getvalue())
                        s.dash.key("esc"); self.assertIsNone(s.dash.info)
                finally:
                    s.close()
                    __import__("shutil").rmtree(s.root, ignore_errors=True)


class InfoPanel(SessionCase):
    def test_i_opens_scrolls_and_closes_and_takes_every_key(self):
        s = self.session()
        s.nodes()
        self.assertTrue(s.dash.key("i")); self.assertEqual(s.dash.info, {"top": 0, "i": 0})
        s.dash.key("down"); s.dash.key("j"); self.assertEqual(s.dash.info["top"], 2)
        s.dash.key("up"); self.assertEqual(s.dash.info["top"], 1)
        self.assertTrue(s.dash.key("t")); self.assertEqual(s.dash.theme, "phosphor")   # swallowed
        self.assertTrue(s.dash.key("q")); self.assertIsNone(s.dash.info)               # q closes, never quits
        s.dash.key("i"); s.dash.key("i"); self.assertIsNone(s.dash.info)

    def test_optional_sections_are_hidden_when_absent(self):
        """No story key in any agent description and no test-lock file: no stories or test-lock section, no header row."""
        s = self.session()
        with tempfile.TemporaryDirectory() as t, \
                unittest.mock.patch.dict(os.environ, {"SPYRIG_TEST_LOCK": str(Path(t) / "absent.lock")}):
            s.nodes()
            s.dash.lock_info = {"holders": [], "waiters": []}     # a stale value from when the file existed
            self.assertIsNone(s.dash.lock_line())
            self.assertIsNone(s.dash.lock_info)
            text = "\n".join(l.plain for l in s.dash.info_lines(time.time()))
            self.assertIn("Background tasks & monitors", text)
            self.assertNotIn("Stories", text); self.assertNotIn("Test lock", text); self.assertNotIn("54-17", text)
            frame = _render(s.dash.render(140, 30, fresh=False), 140, 30)
            self.assertNotIn("test lock", frame)

    def test_lock_file_present_shows_the_section(self):
        s = self.session()
        with tempfile.TemporaryDirectory() as t:
            (lock := Path(t) / "tests.lock").write_text("")
            s.nodes()
            with unittest.mock.patch.dict(os.environ, {"SPYRIG_TEST_LOCK": str(lock)}), \
                    unittest.mock.patch.object(Path, "glob", return_value=iter([])):   # no live test-lock.sh processes
                self.assertIsNotNone(s.dash.lock_line())
                text = "\n".join(l.plain for l in s.dash.info_lines(time.time()))
                self.assertIn("Test lock", text); self.assertIn("free", text)

    def test_the_test_lock_line_setting_hides_the_row_and_info_keeps_it(self):

        s = self.session()
        with tempfile.TemporaryDirectory() as t:
            (lock := Path(t) / "tests.lock").write_text("")
            s.nodes()
            with unittest.mock.patch.dict(os.environ, {"SPYRIG_TEST_LOCK": str(lock)}), \
                    unittest.mock.patch.object(Path, "glob", return_value=iter([])):
                self.assertTrue(s.dash.opt("lock_line"))                      # on by default: the row shows
                self.assertIn("test lock", _render(s.dash.render(140, 30, fresh=False), 140, 30))
                s.dash.a.lock_line = False
                self.assertNotIn("test lock", _render(s.dash.render(140, 30, fresh=False), 140, 30))
                text = "\n".join(l.plain for l in s.dash.info_lines(time.time()))
                self.assertIn("Test lock", text)                               # info still lists it
                self.assertIn("lock_line", dict(d.SETTING_SECTIONS)["Header"])   # a row in the Header section

    def test_lock_queue_rows(self):
        s = self.session()
        s.nodes()
        s.dash.lock_info = {"holders": [("heavy", "orch", "pnpm run test:all", 300.0)],
                            "waiters": [("light", "api-dw", "vitest run x", 190.0), ("light", "web", "tsc", None)]}
        text = "\n".join(l.plain for l in s.dash.info_lines(time.time()))
        self.assertIn("■ holds   heavy orch · running 5m · pnpm run test:all", text)
        self.assertIn("◆ waiting light api-dw · waited 3m · vitest run x", text)
        self.assertIn("◆ waiting light web ·  · tsc", text)

    def test_proc_start_parses_stat_and_is_silent_when_gone(self):
        with tempfile.TemporaryDirectory() as t:
            pid = Path(t) / "123"; pid.mkdir()
            ticks = os.sysconf("SC_CLK_TCK")
            (pid / "stat").write_text("123 (test-lock.sh) S 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 " + str(50 * ticks) + " 99 100\n")
            stat = Path(t) / "stat"; stat.write_text("cpu 1 2 3\nbtime 1000\n")
            self.assertEqual(d.proc_start(pid, stat), 1050.0)
            self.assertIsNone(d.proc_start(Path(t) / "gone", stat))
            (pid / "stat").write_text("garbage")
            self.assertIsNone(d.proc_start(pid, stat))


class UsageWindow(unittest.TestCase):
    def test_reader_drops_reset_windows_and_missing_file_is_none(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "r.json"
            self.assertIsNone(d.read_rate_limits(1000, p))
            p.write_text(json.dumps({"rate_limits": {"five_hour": {"used_percentage": 50, "resets_at": 900},
                                                     "seven_day": {"used_percentage": 10.5, "resets_at": 5000}}}))
            self.assertEqual(d.read_rate_limits(1000, p), [("7d", 10.5, 4000)])
            p.write_text("nope")
            self.assertIsNone(d.read_rate_limits(1000, p))

    def run_script(self, stdin: bytes, path: str):
        return subprocess.run([sys.executable, str(HERE / "spyrig" / "statusline.py")], input=stdin, capture_output=True,
                              env=dict(os.environ, SPYRIG_RATE=path, HOME=str(Path(path).parent.parent)), timeout=20)

    def test_status_line_script_saves_only_the_windows_and_prints_a_line(self):
        with tempfile.TemporaryDirectory() as t:
            path = str(Path(t) / "sub" / "r.json")
            payload = {"session_id": "s1", "model": {"display_name": "Opus 5.5"}, "cost": {"total_cost_usd": 9},
                       "rate_limits": {"five_hour": {"used_percentage": 23.5, "resets_at": 1738425600},
                                       "seven_day": {"used_percentage": "x", "resets_at": 1}}}
            r = self.run_script(json.dumps(payload).encode(), path)
            self.assertEqual((r.returncode, r.stdout.decode()), (0, "Opus 5.5 · 5h 24%\n"))
            saved = json.loads(Path(path).read_text())
            self.assertEqual(saved["rate_limits"], {"five_hour": {"used_percentage": 23.5, "resets_at": 1738425600.0}})
            self.assertEqual(saved["session_id"], "s1"); self.assertNotIn("cost", json.dumps(saved))
            os.remove(path)
            r = self.run_script(json.dumps({"model": {"display_name": "Opus 5.5"}}).encode(), path)   # no windows: no file
            self.assertEqual((r.returncode, r.stdout.decode()), (0, "Opus 5.5\n")); self.assertFalse(Path(path).exists())
            for raw in (b"", b"garbage", b"[1]"):
                r = self.run_script(raw, path)
                self.assertEqual((r.returncode, r.stderr), (0, b""))


class BoolPrefs(unittest.TestCase):
    def test_each_on_off_setting_loads_only_as_a_bool(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            for k in d.BOOL_PREFS:
                d.save_prefs({k: False}, p); self.assertEqual(d.load_prefs(p), {k: False})
                for bad in ("no", 0, None, [True]):
                    p.write_text(json.dumps({k: bad})); self.assertEqual(d.load_prefs(p), {}, (k, bad))
            self.assertTrue(all(d.PREF_DEFAULTS[k] is True for k in d.BOOL_PREFS))
            self.assertTrue(set(d.BOOL_PREFS) <= {k for k, *_ in d.SETTINGS})

    def test_usage_window_row_says_when_the_status_line_is_missing(self):
        from test_dashboard import _settings_dash
        with tempfile.TemporaryDirectory() as t, unittest.mock.patch.dict(os.environ, {d.RATE_FILE_ENV: str(Path(t) / "none.json")}):
            dash = _settings_dash(); dash.key("o")
            self.assertIn("status line not installed · see SKILL.md", _render(dash.settings_panel(), 120))


if __name__ == "__main__":
    unittest.main()
