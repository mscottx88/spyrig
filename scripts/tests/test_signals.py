"""The signals track: the newer hook events, the waiting-on-you list (w, !), finish alerts, motion (WCAG 2.2.2)
and errors made apparent."""
import argparse, io, json, mmap, os, re, sys, tempfile, time, unittest, unittest.mock
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
import spyrig_hook as hook
from test_attention import AID, SID, PERM, Session, SessionCase, _render, _sidebar, ev, msg, run_hook, tool_result, tool_use
from test_dashboard import _settings_dash
from proc_help import shown

ROOT = HERE.parent
# Oldest to newest by version number (as text, 2.1.99 would sort after 2.1.100): the last is the newest install.
CC_BINARY = sorted(Path.home().glob(".vscode-server/extensions/anthropic.claude-code-*/resources/native-binary/claude"),
                   key=lambda p: [int(n) for n in re.findall(r"\d+", p.parts[-4].split("claude-code-", 1)[1])])


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def ev_at(event, t, **kw):
    return {"ts": iso(t), "event": event, "session_id": SID, **kw}


def at(role, t, content="x", **extra):
    if role == "assistant" and isinstance(content, str):
        content = [{"type": "text", "text": content}]
    return {"type": role, "timestamp": iso(t), "message": {"role": role, "content": content}, **extra}


def reply_at(t, text="ok"):
    """A real reply (it has usage, so it counts as normal output after an error)."""
    return {"type": "assistant", "timestamp": iso(t), "message": {"id": f"m{t}", "role": "assistant", "model": "claude-opus-5-5",
            "content": [{"type": "text", "text": text}], "usage": {"input_tokens": 10, "output_tokens": 5}}}


def api_error_at(t, text="API Error: The response stopped arriving"):
    return {"type": "assistant", "timestamp": iso(t), "isApiErrorMessage": True,
            "message": {"role": "assistant", "model": "<synthetic>", "content": [{"type": "text", "text": text}]}}


class Bell(unittest.TestCase):
    def test_the_bell_bypasses_lives_stdout_capture(self):
        """rich's Live swaps sys.stdout for a capture that prints through the console, which strips "\\a"."""
        from rich.console import Console
        from rich.live import Live
        real = io.StringIO()
        with unittest.mock.patch.object(sys, "__stdout__", real):
            con = Console(file=io.StringIO(), force_terminal=True, width=40)
            with Live(console=con, redirect_stdout=True, auto_refresh=False):
                d.ring()
                print("\a", end="")                                           # what the old code did
        self.assertEqual(real.getvalue(), "\a")
        self.assertNotIn("\a", con.file.getvalue())                           # the captured one was stripped
        with unittest.mock.patch.object(sys, "__stdout__", None), \
             unittest.mock.patch.object(sys, "stdout", io.StringIO()) as fallback:
            d.ring()
        self.assertEqual(fallback.getvalue(), "\a")


class HookFields(unittest.TestCase):
    def rec(self, **payload):
        return hook.record({"session_id": SID, **payload}, datetime(2026, 11, 30, tzinfo=timezone.utc))

    def test_new_events_keep_names_and_one_word_values_only(self):
        r = self.rec(hook_event_name="PermissionRequest", tool_name="Bash", tool_input={"command": "cat .env"},
                     permission_suggestions=[{"x": 1}], agent_id=AID)
        self.assertEqual((r["tool_name"], r["agent_id"]), ("Bash", AID))
        self.assertNotIn("tool_input", r); self.assertNotIn(".env", json.dumps(r))
        r = self.rec(hook_event_name="StopFailure", error="rate_limit", error_details="429 secret body",
                     last_assistant_message="hello there")
        self.assertEqual(r["error"], "rate_limit")
        self.assertNotIn("secret", json.dumps(r)); self.assertNotIn("hello", json.dumps(r))
        r = self.rec(hook_event_name="PreCompact", trigger="auto", custom_instructions="keep the plan")
        self.assertEqual(r["trigger"], "auto"); self.assertNotIn("plan", json.dumps(r))
        r = self.rec(hook_event_name="PostCompact", trigger="manual", compact_summary="all the context")
        self.assertEqual(r["trigger"], "manual"); self.assertNotIn("context", json.dumps(r))
        r = self.rec(hook_event_name="SessionEnd", reason="prompt_input_exit")
        self.assertEqual(r["reason"], "prompt_input_exit")
        r = self.rec(hook_event_name="SessionStart", source="resume", model="claude-opus-5-5", session_title="my secret plan")
        self.assertEqual(r["source"], "resume"); self.assertNotIn("secret", json.dumps(r))
        r = self.rec(hook_event_name="Elicitation", mcp_server_name="github", message="Pick a repo", url="https://x/?t=1",
                     requested_schema={"type": "object"}, elicitation_id="e1")
        self.assertEqual((r["mcp_server_name"], r["message"], r["elicitation_id"]), ("github", "Pick a repo", "e1"))
        self.assertNotIn("url", r); self.assertNotIn("requested_schema", r)
        r = self.rec(hook_event_name="SubagentStart", agent_id=AID, agent_type="general-purpose")
        self.assertEqual((r["agent_id"], r["agent_type"]), (AID, "general-purpose"))

    def test_free_text_in_a_token_field_is_dropped(self):
        r = self.rec(hook_event_name="PermissionDenied", tool_name="Bash", tool_use_id="toolu_1",
                     reason="Denied: the command reads ~/.ssh/id_rsa")
        self.assertEqual((r["tool_name"], r["tool_use_id"]), ("Bash", "toolu_1"))
        self.assertNotIn("reason", r)                                    # prose, and not SessionEnd's
        r = self.rec(hook_event_name="SessionEnd", reason="Some long reason")
        self.assertNotIn("reason", r)
        r = self.rec(hook_event_name="StopFailure", error="x" * 65)
        self.assertNotIn("error", r)
        r = self.rec(hook_event_name="PermissionRequest", tool_name="Bash; rm -rf /")
        self.assertNotIn("tool_name", r)

    def test_the_script_still_prints_nothing_and_exits_0(self):
        with tempfile.TemporaryDirectory() as t:
            r = run_hook(json.dumps({"session_id": SID, "hook_event_name": "StopFailure", "error": "overloaded"}).encode(), t)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (0, b"", b""))
            self.assertEqual(json.loads((Path(t) / f"{SID}.jsonl").read_text())["error"], "overloaded")


class HooksJson(unittest.TestCase):
    def test_every_hook_is_async_except_session_end(self):
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text())["hooks"]
        for event, (group,) in hooks.items():
            (h,) = group["hooks"]
            self.assertEqual(h.get("async", False), event != "SessionEnd", event)   # SessionEnd: the process is exiting

    @unittest.skipUnless(CC_BINARY, "the installed Claude Code binary was not found")
    def test_every_event_exists_in_the_installed_claude_code(self):
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text())["hooks"]
        with open(CC_BINARY[-1], "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
            i = m.find(b'"PreToolUse","PostToolUse"')
            if i >= 0:   # the event list as a quoted array (the builds before 2.1.346)
                names = m[i:m.find(b"]", i)].decode().replace('"', "").split(",")
                for event in hooks:
                    self.assertIn(event, names)
                return
            # later builds keep the names in a packed string table, run together ("PreCompactTeammateIdle"): each one
            # must be there, and a name that is no event must not (the search can fail)
            self.assertEqual(m.find(b"NoSuchHookEventXyz"), -1)
            for event in hooks:
                with self.subTest(event=event):
                    self.assertGreaterEqual(m.find(event.encode()), 0)


class ExactPermission(SessionCase):
    def test_permission_request_names_the_agent_and_the_notification_after_it_is_ignored(self):
        s = self.session()
        s.write(s.agent, msg("user", 1, "task"), tool_use(2, "t9"))
        s.write(s.main, msg("user", 1, "go"), tool_use(2, "m1", name="Bash"))   # main has a Bash call open too
        s.event(ev("PermissionRequest", 3, agent_id=AID, tool_name="Bash"),
                ev("Notification", 3, **PERM))                                  # no agent_id: would be guessed
        ns = s.nodes()
        self.assertEqual((ns[AID].perm, ns["main"].perm), ("Bash", ""))
        self.assertEqual((s.bells, s.dash.waiting_count()), (1, 1))

    def test_a_sibling_calls_result_does_not_clear_it(self):
        s = self.session()
        s.write(s.main, msg("user", 1, "go"), tool_use(2, "t1", name="Read"), tool_use(2, "t2", name="Bash"))
        s.event(ev("PermissionRequest", 3, tool_name="Bash"))
        self.assertEqual(s.nodes()["main"].perm, "Bash")
        s.write(s.main, tool_result(4, "t1"))                                   # the parallel Read finished
        self.assertEqual(s.nodes()["main"].perm, "Bash")
        s.write(s.main, tool_result(5, "t2"))                                   # approved (or denied): its result
        self.assertEqual(s.nodes()["main"].perm, "")

    def test_permission_denied_clears_it(self):
        s = self.session()
        s.write(s.main, msg("user", 1, "go"), tool_use(2, "t2", name="Bash"))
        s.event(ev("PermissionRequest", 3, tool_name="Bash"), ev("PermissionDenied", 4, tool_name="Bash"))
        self.assertEqual(s.nodes()["main"].perm, "")

    def test_an_mcp_input_request_waits_until_its_result(self):
        s = self.session()
        s.event(ev("Elicitation", 3, mcp_server_name="github", message="Pick a repo"))
        ns = s.nodes()
        self.assertEqual(ns["main"].perm, "MCP input: github")
        frame = _render(s.dash.render(160, 40, fresh=False), 160, 40)
        self.assertIn("! MCP input: github", frame); self.assertNotIn("permission: MCP", frame)
        self.assertEqual(s.bells, 1)
        s.event(ev("ElicitationResult", 4, mcp_server_name="github"))
        self.assertEqual(s.nodes()["main"].perm, "")


class TurnsAgentsSessions(SessionCase):
    def test_a_failed_main_turn_shows_until_the_next_prompt(self):
        s = self.session()
        s.write(s.main, msg("user", 1, "go"))
        s.event(ev("StopFailure", 3, error="rate_limit"))
        ns = s.nodes()
        self.assertEqual(ns["main"].turn_failed, "rate_limit")
        self.assertTrue(ns["main"].idle)
        self.assertIn("✗ turn failed: rate_limit", _render(s.dash.panel(ns, ns["main"], 8), 120))
        self.assertIn("✗ turn failed: rate_limit", _render(_sidebar(s.dash, ns, 20), 160))
        s.event(ev("UserPromptSubmit", 4))
        self.assertEqual(s.nodes()["main"].turn_failed, "")

    def test_a_failed_agent_turn_marks_the_agent_failed(self):
        s = self.session()
        s.write(s.agent, msg("user", 1, "task"))
        s.event(ev("StopFailure", 3, agent_id=AID, error="overloaded"))
        ns = s.nodes()
        self.assertEqual((ns[AID].state, ns[AID].turn_failed, ns["main"].turn_failed), ("failed", "overloaded", ""))

    def test_a_failed_agent_that_runs_again_shows_as_running(self):
        s = self.session()
        now = time.time()
        s.write(s.agent, at("user", now - 60, "task"), api_error_at(now - 50))
        s.event(ev_at("StopFailure", now - 50, agent_id=AID, error="rate_limit"))
        self.assertEqual(s.nodes()[AID].state, "failed")                                  # its own error is no new reply
        s.event(ev_at("SubagentStart", now - 40, agent_id=AID, agent_type="fork"))         # resumed
        s.write(s.agent, at("user", now - 40, "go on"))
        ns = s.nodes()
        self.assertEqual((ns[AID].state, ns[AID].turn_failed, ns[AID].live), ("running", "", True))
        self.assertNotIn("turn failed", _render(_sidebar(s.dash, ns, 20), 160))
        self.assertEqual([r for r in s.dash.wait_items() if r["kind"] == "failed"], [])
        s.event(ev_at("StopFailure", now - 30, agent_id=AID, error="overloaded"))          # and fails again
        s.write(s.agent, api_error_at(now - 30))
        ns = s.nodes()
        self.assertEqual((ns[AID].state, ns[AID].turn_failed), ("failed", "overloaded"))
        s.write(s.agent, reply_at(now - 10))                                               # goes on with no SubagentStart
        self.assertEqual((s.nodes()[AID].turn_failed, s.nodes()[AID].state), ("", "running"))

    def test_a_command_past_its_exit_line_is_running_while_its_process_lives(self):
        s = self.session()
        out = s.tasks / "b1.output"
        out.write_text("EXIT=1\n")
        node = lambda held: s.dash.shell_node("b1", "gate", "run-gate", "main", s.dash.main, "", time.time(), held, False)
        self.assertEqual(node({}).state, "failed")
        with unittest.mock.patch.object(d, "comm", return_value="bash"):
            self.assertEqual(node({str(out.resolve()): [4242]}).state, "running")
        out.write_text("[exited with code 1]\n")                                             # Claude Code says it is over
        s.dash.logs.clear()
        with unittest.mock.patch.object(d, "comm", return_value="cut"):                    # an orphan still holds it
            self.assertEqual(node({str(out.resolve()): [4242]}).state, "failed")
        out.write_text("EXIT=1\n")
        s.dash.logs.clear()
        with unittest.mock.patch.object(d, "comm", return_value="claude"):                 # only the harness holds it
            self.assertEqual(node({str(out.resolve()): [4242]}).state, "failed")

    def test_subagent_start_shows_a_box_before_its_transcript_exists(self):
        s = self.session()
        now = time.time()
        s.event(ev_at("SubagentStart", now - 2, agent_id="azzz9", agent_type="general-purpose"),
                ev_at("SubagentStart", now - 2, agent_id=AID, agent_type="general-purpose"))   # this one has a transcript
        ns = s.nodes()
        self.assertEqual((ns["azzz9"].title, ns["azzz9"].state), ("general-purpose (starting)", "running"))
        self.assertEqual([k for k in ns if k.startswith("a")].count(AID), 1)              # no second box for a known agent
        s.event(ev_at("SubagentStop", now - 1, agent_id="azzz9"))
        self.assertNotIn("azzz9", s.nodes())

    def test_session_end_marks_the_session_dead_and_a_new_start_undoes_it(self):
        s = self.session()
        s.write(s.main, msg("user", 1, "go"), msg("assistant", 2, "done"))
        s.event(ev("SessionEnd", 3, reason="prompt_input_exit"))
        self.assertEqual((s.nodes()["main"].state, s.dash.state), ("dead", "dead"))
        s.event(ev("SessionStart", 4, source="resume"))
        self.assertNotEqual(s.nodes()["main"].state, "dead")

    def test_compaction_shows_while_it_runs(self):
        s = self.session()
        now = time.time()
        s.event(ev_at("PreCompact", now - 3, trigger="auto"))
        ns = s.nodes()
        self.assertEqual(ns["main"].compacting, "auto")
        self.assertIn("⟲ compacting (auto)…", _render(s.dash.panel(ns, ns["main"], 8), 120))
        s.event(ev_at("PostCompact", now - 1, trigger="auto"))
        self.assertEqual(s.nodes()["main"].compacting, "")

    def test_events_are_read_in_time_order(self):
        s = self.session()
        s.event(ev("UserPromptSubmit", 5), ev("Stop", 4))                       # async hooks landed out of order
        self.assertFalse(s.nodes()["main"].idle)


class Motion(SessionCase):
    def frame_reverse(self, s, t):
        ns = s.dash._ns
        with unittest.mock.patch.object(d.time, "time", return_value=t):
            return bool(d.Style.parse(str(s.dash.panel(ns, ns["main"], 8).border_style)).reverse)

    def test_full_blinks_for_five_seconds_then_holds_steady(self):
        s = self.session()
        s.event(ev("Notification", 3, **PERM))
        s.nodes()
        t0 = next(iter(s.dash._wait_seen.values()))
        k = round(t0 / d.BLINK) + 2                                            # a whole number of half-cycles after t0
        on, off = k * d.BLINK if k % 2 == 0 else (k + 1) * d.BLINK, (k + 1) * d.BLINK if k % 2 == 0 else k * d.BLINK
        self.assertTrue(self.frame_reverse(s, on)); self.assertFalse(self.frame_reverse(s, off))
        late = t0 + d.MOTION_SECONDS + 0.01
        self.assertTrue(self.frame_reverse(s, late) and self.frame_reverse(s, late + d.BLINK))   # steady
        with unittest.mock.patch.object(d.time, "time", return_value=t0 + 1):
            self.assertTrue(s.dash.blinking())
        with unittest.mock.patch.object(d.time, "time", return_value=t0 + d.MOTION_SECONDS + 3 * d.BLINK):
            self.assertFalse(s.dash.blinking())                                 # no 0.5 s redraws once steady

    def test_reduced_is_steady_and_off_has_no_highlight(self):
        for motion, want in (("reduced", (True, True)), ("off", (False, False))):
            with self.subTest(motion=motion):
                s = self.session()
                s.dash.a.motion = motion
                s.event(ev("Notification", 3, **PERM))
                s.nodes()
                t0 = next(iter(s.dash._wait_seen.values()))
                self.assertEqual((self.frame_reverse(s, t0), self.frame_reverse(s, t0 + d.BLINK)), want)
                self.assertFalse(s.dash.blinking())
                frame = _render(s.dash.render(160, 40, fresh=False), 160, 40)
                self.assertIn("! permission: Bash", frame)                      # the text mark stays in every mode
                s.close()

    def test_a_acknowledges_the_current_waits_until_a_new_one(self):
        s = self.session()
        s.dash.a.motion = "reduced"
        s.write(s.agent, msg("user", 1, "task"))
        s.event(ev("Notification", 3, **PERM))
        s.nodes()
        self.assertTrue(s.dash.blink_on())
        self.assertTrue(s.dash.key("a"))
        self.assertFalse(s.dash.blink_on())
        self.assertFalse(self.frame_reverse(s, time.time()))
        s.event(ev("PermissionRequest", 4, agent_id=AID, tool_name="Write"))   # a new wait
        ns = s.nodes()
        self.assertTrue(s.dash.blink_on())
        self.assertFalse(self.frame_reverse(s, time.time()))                   # the acknowledged one stays quiet
        with unittest.mock.patch.object(d.time, "time", return_value=time.time()):
            self.assertTrue(d.Style.parse(str(s.dash.panel(ns, ns[AID], 8).border_style)).reverse)

    def test_the_setting_row_and_the_run_only_flag(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            for k, good in (("motion", "reduced"), ("motion", "off"), ("finish_alerts", "failures"), ("finish_alerts", "off")):
                d.save_prefs({k: good}, p); self.assertEqual(d.load_prefs(p), {k: good})
            for bad in ("blink", "", None, 1, True):
                p.write_text(json.dumps({"motion": bad, "finish_alerts": bad})); self.assertEqual(d.load_prefs(p), {})
            a = argparse.Namespace(theme=None, view=None, interval=None, active_only=None, gauge_at=None, bell=None,
                                   stale=None, context_window=None, motion="off")   # --motion off
            d.resolve_prefs(a, {"motion": "reduced"})
            self.assertEqual((a.motion, a.run_only, a.finish_alerts), ("off", {"motion": "reduced"}, "all"))
            with unittest.mock.patch.object(d, "PREFS", p):
                dash = _settings_dash(remember=True, motion="off", run_only={"motion": "reduced"})
                dash.key("t")                                                   # another change saves...
                self.assertEqual(d.load_prefs(p)["motion"], "reduced")          # ...the saved value, not the flag's
                dash.key("o")
                while d.SETTINGS[dash.settings["i"]][0] != "motion":
                    dash.key("down")
                panel = _render(dash.settings_panel(), 120)
                self.assertRegex(panel, re.escape("‹ off") + " +›"); self.assertIn("--motion · this run only", panel)
                dash.key("right")
                self.assertEqual(d.load_prefs(p)["motion"], "full")             # changed here: saved from now on
                while d.SETTINGS[dash.settings["i"]][0] != "finish_alerts":
                    dash.key("up")
                dash.key("right")
                self.assertRegex(_render(dash.settings_panel(), 120), re.escape("‹ failures only") + " +›")
                self.assertEqual(d.load_prefs(p)["finish_alerts"], "failures")


class FinishAlerts(SessionCase):
    def run_states(self, s, *states, title="API gate", kind="shell", prog=None):
        out = []
        for st in states:
            ns = {"main": d.Node("main", "main", "main session", None, "active", 1),
                  "b1": d.Node("b1", kind, title, "main", st, 1, prog=prog, started=time.time())}
            with unittest.mock.patch.object(sys, "__stdout__", io.StringIO()) as o:
                s.dash.check_finishes(ns, time.time())
            out.append(o.getvalue().count("\a"))
        return out

    def test_a_gate_that_passes_rings_once_and_shows_a_toast(self):
        s = self.session()
        s.dash.state = "active"
        self.assertEqual(self.run_states(s, "running", "running", "done", "done"), [0, 0, 1, 0])
        toast = s.dash.toast_line()
        self.assertIn("✓ gate passed · API gate", toast.plain)
        frame = _render(s.dash.render(160, 40, fresh=False) if s.nodes() else None, 160, 40)
        self.assertIn("gate passed · API gate", frame)
        with unittest.mock.patch.object(d.time, "time", return_value=time.time() + d.TOAST_SECONDS + 1):
            self.assertIsNone(s.dash.toast_line())                             # transient
        s.dash.key("a"); self.assertIsNone(s.dash.toast_line())

    def test_wording_and_the_failures_only_and_off_levels(self):
        cases = [("shell", "API gate", "failed", "✗ gate failed · API gate"), ("shell", "sleep 30", "done", "✓ command done · sleep 30"),
                 ("shell", "sleep 30", "dead", "✕ command stopped · sleep 30"),
                 ("agent", "Implement 54-17", "reported", "✓ agent finished · Implement 54-17"),
                 ("agent", "Implement 54-17", "failed", "✗ agent failed · Implement 54-17")]
        for kind, title, end, want in cases:
            for level in ("all", "failures", "off"):
                with self.subTest(kind=kind, end=end, level=level):
                    s = self.session()
                    s.dash.state, s.dash.a.finish_alerts = "active", level
                    bells = self.run_states(s, "running", end, title=title, kind=kind)
                    shown = level == "all" or (level == "failures" and end in ("failed", "dead"))
                    self.assertEqual(bells, [0, 1 if shown else 0])
                    toast = s.dash.toast_line()
                    self.assertEqual(toast.plain.strip().split("   ")[0].strip() if toast else None, want if shown else None)
                    s.close()

    def test_no_alert_for_what_finished_before_or_in_a_dead_session_or_a_peek(self):
        s = self.session()
        s.dash.state = "active"
        ns = {"b1": d.Node("b1", "shell", "old gate", "main", "done", 1, started=1.0)}
        s.dash.check_finishes(ns, time.time()); s.dash.check_finishes(ns, time.time())
        self.assertIsNone(s.dash.toast_line())
        s.dash.state = "dead"
        self.assertEqual(self.run_states(s, "running", "failed"), [0, 0])
        s.dash.state, s.dash.gauges = "active", False
        self.assertEqual(self.run_states(s, "running", "failed", title="other"), [0, 0])

    def test_a_failed_main_turn_alerts(self):
        s = self.session()
        s.write(s.main, msg("user", 1, "go"))
        s.nodes()
        s.event(ev("StopFailure", 3, error="overloaded"))
        s.nodes()
        self.assertEqual(s.bells, 1)
        self.assertIn("✗ turn failed · main session · overloaded", s.dash.toast_line().plain)


class Waiting(SessionCase):
    def test_w_lists_every_wait_with_its_age_and_enter_jumps_to_it(self):
        s = self.session()
        now = time.time()
        s.write(s.main, at("user", now - 60, "go"), at("assistant", now - 50, "done"))
        s.write(s.agent, at("user", now - 40, "task"), tool_use(2, "t9"))
        s.event(ev_at("Stop", now - 30), ev_at("PermissionRequest", now - 20, agent_id=AID, tool_name="Bash"),
                ev_at("SubagentStop", now - 10, agent_id="azz"))
        s.nodes()
        kinds = [r["kind"] for r in s.dash.wait_items()]
        self.assertEqual(kinds, ["permission", "unread", "your_turn"])        # most urgent first
        self.assertTrue(s.dash.key("w"))
        self.assertEqual(s.dash.screen_name(), "waits")
        self.assertIn("! next", d.screen_keys("waits"))
        frame = _render(s.dash.render(160, 40, fresh=False), 160, 40)
        for part in ("waiting on you · 3", "permission: Bash", "report unread", "your turn", "20s", "this session"):
            self.assertIn(part, frame)
        self.assertTrue(s.dash.key("q"))                                        # q closes the list, never quits
        self.assertIsNone(s.dash.waits)
        s.dash.key("w"); s.dash.key("enter")
        self.assertEqual((s.dash.sel, s.dash.waits), (AID, None))

    def test_bang_cycles_through_the_waits_and_zooms_when_zoomed(self):
        s = self.session()
        now = time.time()
        s.write(s.agent, at("user", now - 40, "task"))
        s.event(ev_at("Stop", now - 30), ev_at("Notification", now - 20, agent_id=AID, **PERM))
        s.nodes()
        s.dash.render(160, 40, fresh=False)
        seen = []
        for _ in range(3):
            s.dash.key("!"); seen.append(s.dash.sel)
        self.assertEqual(seen, [AID, "main", AID])
        s.dash.key("enter"); self.assertEqual(shown(s.dash), "zoom")
        s.dash.key("!"); self.assertEqual((shown(s.dash), s.dash.sel), ("zoom", "main"))

    def test_bang_in_the_grid_brings_back_a_closed_collapsed_or_hidden_box(self):
        """A jump goes through the window list's show: the box comes back however it was put away (a closed box used to
        stay closed, and the selection then fell back to another box)."""
        def put_away(dash, how):
            if how == "closed":
                dash.pane_op("close", "main")
            elif how == "collapsed":
                dash.pane_op("min", "main")
            elif how == "another maximized":
                dash.pane_op("max", AID)
            else:                                                               # the session window minimized
                dash.desk().command("m", dash.DOC)
        for how in ("closed", "collapsed", "another maximized", "minimized"):
            with self.subTest(how=how):
                s = self.session()
                now = time.time()
                s.write(s.main, at("user", now - 60, "go"), at("assistant", now - 50, "done"))
                s.write(s.agent, at("user", now - 40, "task"), tool_use(2, "t9"))
                s.event(ev_at("Stop", now - 30))                               # main's turn: a wait nothing reopens
                s.nodes()
                dash = s.dash
                self.assertEqual([(r["kind"], r["node"]) for r in dash.wait_items()], [("your_turn", "main")])
                dash.render(160, 40, fresh=False)
                dash.sel = AID
                put_away(dash, how)
                dash.render(160, 40, fresh=False)
                self.assertEqual(dash.pane_state("main" if how != "another maximized" else AID),
                                 {"closed": "closed", "collapsed": "min", "another maximized": "max", "minimized": "min"}[how])
                dash.key("!")
                dash.render(160, 40, fresh=False)
                self.assertEqual((dash.sel, dash.pane_state("main")), ("main", "max" if how == "another maximized" else "auto"))
                self.assertIn("main", dash._rects)                              # drawn

    def test_bang_with_nothing_waiting_says_so(self):
        s = self.session()
        s.nodes()
        s.dash.key("!")
        self.assertEqual(s.dash.flash_text(), "nothing is waiting on you")

    def test_other_live_sessions_waits_are_listed_and_bang_switches_to_them(self):
        s = self.session()
        other = "99999999-2222-3333-4444-555555555555"
        tasks = s.home / "proj" / other / "tasks"; tasks.mkdir(parents=True)
        tr = s.home / ".claude/projects/proj" / f"{other}.jsonl"
        tr.write_text(json.dumps(msg("user", 1, "go")) + "\n" + json.dumps(tool_use(2, "x1")) + "\n")
        s.events.mkdir(exist_ok=True)
        (s.events / f"{other}.jsonl").write_text(json.dumps({**ev("PermissionRequest", 3, tool_name="Bash"), "session_id": other}) + "\n")
        with unittest.mock.patch.object(d, "live_session_ids", return_value={SID, other}), \
             unittest.mock.patch.object(d, "sessions", return_value=[s.tasks.parent, tasks.parent]):
            s.nodes()
            items = s.dash.wait_items()
            self.assertEqual([(r["kind"], r["where"][:16]) for r in items], [("permission", "session 99999999")])
            s.dash.key("!")
        self.assertEqual((s.dash.tasks, s.dash.sel), (tasks, "main"))

    def test_help_lists_the_keys(self):
        s = self.session()
        s.dash.help = True
        # help grew past 140 rows (search, folding, info details, windows, wrapping); it scrolls there, so draw it tall
        # enough to see all
        frame = _render(s.dash.render(160, 170, fresh=False) if s.nodes() else None, 160, 170)
        for part in ("Waiting on you", "jump to the next thing waiting on you", "acknowledge"):
            self.assertIn(part, frame)


class Errors(SessionCase):
    def test_error_steps_render_in_the_failure_colour_with_the_failed_mark(self):
        s = self.session()
        now = time.time()
        s.write(s.main, at("user", now - 30, "go"), api_error_at(now - 20),
                {"type": "system", "subtype": "api_error", "timestamp": iso(now - 19), "error": {"message": "Overloaded"},
                 "retryAttempt": 2, "maxRetries": 10},
                at("assistant", now - 18, [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "false"}}]),
                at("user", now - 17, [{"type": "tool_result", "tool_use_id": "t1", "content": "exit 1", "is_error": True}]))
        ns = s.nodes()
        kinds = [st[1] for st in s.dash.main.steps]
        self.assertEqual(kinds, ["you", "error", "error", "tool_error"])
        texts = [l.plain for l in ns["main"].lines]
        self.assertTrue(any("✗ API Error: The response stopped arriving" in t for t in texts), texts)
        self.assertTrue(any("✗ Overloaded · retry 2/10" in t for t in texts), texts)
        self.assertTrue(any("✗ ▸ $ false" in t or ("✗ ▸" in t and "false" in t) for t in texts), texts)
        fail = s.dash.th["fail"]
        err_line = next(l for l in ns["main"].lines if "API Error" in l.plain)
        self.assertTrue(any(str(sp.style) == fail for sp in err_line.spans))
        s.dash.a.icons = "emoji"
        self.assertIn("❌ API Error", "\n".join(l.plain for l in s.dash.steps_text(s.dash.main)))
        s.dash.a.icons = "ascii"
        self.assertIn("x API Error", "\n".join(l.plain for l in s.dash.steps_text(s.dash.main)))

    def test_a_box_whose_last_entry_is_an_error_is_loud_everywhere(self):
        s = self.session()
        now = time.time()
        s.write(s.main, at("user", now - 300, "go"), reply_at(now - 290), api_error_at(now - 200))
        ns = s.nodes()
        self.assertEqual(s.dash.box_errors(ns["main"]), (1, False))
        frame = _render(s.dash.render(160, 40, fresh=False), 160, 40)
        self.assertIn("✗ 1 error ·", frame)                                   # the header segment
        self.assertIn("✗ 1 ", _render(s.dash.panel(ns, ns["main"], 8), 120))   # the box title
        self.assertIn("✗ 1", _render(_sidebar(s.dash, ns, 20), 160))
        self.assertEqual([r["kind"] for r in s.dash.wait_items()], ["errors"])
        s.dash.key("!"); self.assertEqual(s.dash.sel, "main")

    def test_a_box_that_replied_after_the_error_reads_recovered_after_a_minute(self):
        s = self.session()
        now = time.time()
        s.write(s.main, at("user", now - 300, "go"), api_error_at(now - 30), reply_at(now - 20))
        ns = s.nodes()
        self.assertEqual(s.dash.box_errors(ns["main"]), (1, False))           # under a minute: still loud
        with unittest.mock.patch.object(d.time, "time", return_value=now + 40):
            self.assertEqual(s.dash.box_errors(ns["main"]), (1, True))
            self.assertEqual(s.dash.loud_errors(ns), 0)
            self.assertIn("✗ 1 recovered", _render(s.dash.panel(ns, ns["main"], 8), 120))
            items = s.dash.wait_items()
            self.assertEqual([(r["kind"], r["dim"]) for r in items], [("errors", True)])
            s.dash.key("!")
            self.assertEqual(s.dash.flash_text(), "nothing is waiting on you")   # ! skips recovered errors

    def test_errors_follow_the_attention_setting(self):
        for level in ("questions", "off"):
            with self.subTest(level=level):
                s = self.session(attention=level)
                now = time.time()
                s.write(s.main, at("user", now - 300, "go"), api_error_at(now - 200))
                ns = s.nodes()
                self.assertIsNone(s.dash.error_mark(ns["main"]))
                self.assertEqual(s.dash.loud_errors(ns), 0)
                self.assertEqual(s.dash.wait_items(), [])
                self.assertIn("✗ 1 error", _render(s.dash.render(160, 40, fresh=False), 160, 40))   # the badge stays
                s.close()

    def test_errors_older_than_the_window_are_not_shown(self):
        s = self.session()
        now = time.time()
        s.write(s.main, at("user", now - 3600, "go"), api_error_at(now - d.ERROR_WINDOW - 60))
        ns = s.nodes()
        self.assertIsNone(s.dash.box_errors(ns["main"]))


class BellPreview(unittest.TestCase):
    def test_switching_bell_on_rings_once_and_off_stays_silent(self):
        from test_dashboard import _settings_dash
        dash = _settings_dash(bell=True)
        dash.a.animate = True                                            # the live screen (snapshots never ring)
        dash.key("o")
        while d.SETTINGS[dash.settings["i"]][0] != "bell":
            dash.key("down")
        with unittest.mock.patch.object(d, "ring") as ring, \
                unittest.mock.patch.object(d, "save_prefs"):
            dash.key("right"); self.assertIs(dash.a.bell, False); ring.assert_not_called()   # off: silent
            dash.key("right"); self.assertIs(dash.a.bell, True); ring.assert_called_once()   # on: one ring
            dash.a.animate = False
            dash.key("right"); dash.key("right"); ring.assert_called_once()                  # not on a snapshot


if __name__ == "__main__":
    unittest.main()
