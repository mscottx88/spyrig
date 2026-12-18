"""Attention signals from Claude Code hooks: the hook script, the waits it feeds, and how they render."""
import argparse, io, json, os, re, subprocess, sys, tempfile, unittest, unittest.mock
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
import spyrig_hook as hook
from rich.console import Console
from rich.text import Text

SID = "11111111-2222-3333-4444-555555555555"
AID = "a1cadd5d9a3859423"


def run_hook(stdin: bytes, events: str):
    env = dict(os.environ, SPYRIG_EVENTS=events)
    return subprocess.run([sys.executable, str(HERE / "spyrig_hook.py")], input=stdin, capture_output=True,
                          env=env, timeout=20)


def ts(sec: int) -> str:
    return f"2026-11-26T20:00:{sec:02d}.000Z"


def msg(role, sec, content="x", **extra):
    if role == "assistant" and isinstance(content, str):
        content = [{"type": "text", "text": content}]
    return {"type": role, "timestamp": ts(sec), "message": {"role": role, "content": content}, **extra}


def tool_use(sec, tid, name="Bash"):
    return msg("assistant", sec, [{"type": "tool_use", "id": tid, "name": name, "input": {"command": "ls"}}])


def tool_result(sec, tid):
    return msg("user", sec, [{"type": "tool_result", "tool_use_id": tid, "content": "ok"}])


def ev(event, sec, **kw):
    return {"ts": ts(sec), "event": event, "session_id": SID, **kw}


PERM = dict(notification_type="permission_prompt", message="Claude needs your permission to use Bash")
IDLE = dict(notification_type="idle_prompt", message="Claude is waiting for your input")


REAL_SAMPLE = d.SysStats.sample   # for a test that samples a fake /proc while Session holds the fixed figures


def fixed_sample(st) -> None:
    """SysStats.sample for tests: the same figures every time, nothing read from the machine."""
    st.cpu, st.load, st.mem, st.disk, st.win_disk = 12.0, 0.5, (4 * 2 ** 30, 16 * 2 ** 30), 40.0, None


class Session:
    """A fake session on disk (HOME, transcripts, events) and a Dashboard pointed at it."""

    def __init__(self, root: str, attention="all", bell=True, theme="phosphor"):
        self.root = Path(root)
        self.home, self.events = self.root / "home", self.root / "events"
        self.tasks = self.home / "proj" / SID / "tasks"
        self.tasks.mkdir(parents=True)
        self.main = self.home / ".claude/projects/proj" / f"{SID}.jsonl"
        self.main.parent.mkdir(parents=True)
        self.main.write_text("")
        self.agent = self.home / ".claude/projects/proj" / SID / "subagents" / f"agent-{AID}.jsonl"
        self.agent.parent.mkdir(parents=True)
        self.agent.write_text("")
        (self.tasks / f"{AID}.output").symlink_to(self.agent)
        self.patches = [unittest.mock.patch.dict(os.environ, {"HOME": str(self.home), "SPYRIG_EVENTS": str(self.events)}),
                        unittest.mock.patch.object(d, "live_session_ids", return_value={SID}),
                        unittest.mock.patch.object(d, "sessions", return_value=[]),
                        unittest.mock.patch.object(d, "open_files", return_value={}),
                        # hermetic: no live /proc scan for test-lock.sh processes, fixed system figures (no /proc/stat,
                        # no statvfs, no /mnt/c probe), so a frame never depends on what else the machine is running
                        unittest.mock.patch.object(d, "scan_test_lock", return_value=[]),
                        unittest.mock.patch.object(d.SysStats, "sample", fixed_sample)]
        for p in self.patches:
            p.start()
        for k in ("CLAUDE_CONFIG_DIR", "CLAUDE_CODE_TMPDIR"):   # the fake HOME's ~/.claude, whatever the shell sets
            os.environ.pop(k, None)
        dash = d.Dashboard.__new__(d.Dashboard)
        dash.a = argparse.Namespace(stale=20, once=False, bell=bell, attention=attention, gh=[], context_window=None,
                                    remember=False, run_only={})
        dash.set_theme(theme)
        dash.active_only, dash.help, dash.picker, dash.settings = False, False, None, None
        dash.interval, dash.paused, dash.force, dash.gauge_at, dash.deploys = 5.0, False, False, "top", {}
        dash.order, dash.per_page, dash.page = [], [], 0
        dash.load(self.tasks)
        self.dash = dash

    def close(self):
        for p in reversed(self.patches):
            p.stop()

    def write(self, path: Path, *rows):
        with path.open("a") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")

    def event(self, *rows):
        self.events.mkdir(exist_ok=True)
        self.write(self.events / f"{SID}.jsonl", *rows)

    def nodes(self):
        self.dash.poll()
        with unittest.mock.patch.object(sys, "__stdout__", io.StringIO()) as out:   # ring() writes there
            ns = self.dash.nodes()
        self.bells = out.getvalue().count("\a")
        self.dash._ns = ns
        return ns


class SessionCase(unittest.TestCase):
    def session(self, **kw) -> Session:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        s = Session(tmp.name, **kw)
        self.addCleanup(s.close)
        return s


class HookScript(unittest.TestCase):
    def test_stdin_becomes_one_line_with_only_the_allowed_fields(self):
        payload = {"session_id": SID, "hook_event_name": "Notification", "transcript_path": "/x/s.jsonl", "cwd": "/secret",
                   "notification_type": "permission_prompt", "message": "Claude needs your permission to use Bash " + "y" * 400,
                   "tool_input": {"command": "cat .env"}, "tool_response": "TOKEN=1", "agent_id": AID,
                   "agent_transcript_path": "/x/agent.jsonl", "agent_type": "general-purpose", "stop_hook_active": False,
                   "permission_mode": "default"}
        with tempfile.TemporaryDirectory() as t:
            r = run_hook(json.dumps(payload).encode(), t)
            self.assertEqual((r.returncode, r.stdout), (0, b""))
            lines = (Path(t) / f"{SID}.jsonl").read_text().splitlines()
        self.assertEqual(len(lines), 1)
        rec = json.loads(lines[0])
        self.assertEqual(set(rec), {"ts", "event", "session_id", "transcript_path", "notification_type", "message",
                                    "agent_id", "agent_transcript_path", "agent_type", "stop_hook_active"})
        self.assertEqual(len(rec["message"]), 200)
        self.assertEqual(rec["event"], "Notification")
        self.assertTrue(rec["ts"].endswith("Z"))
        self.assertIsNotNone(d.epoch(rec["ts"]))
        self.assertNotIn("TOKEN", lines[0]); self.assertNotIn(".env", lines[0]); self.assertNotIn("secret", lines[0])

    def test_absent_fields_are_left_out(self):
        rec = hook.record({"session_id": SID, "hook_event_name": "Stop", "stop_hook_active": True,
                           "agent_id": None, "message": 5},
                          datetime(2026, 11, 26, 20, 0, tzinfo=timezone.utc))
        self.assertEqual(rec, {"ts": "2026-11-26T20:00:00.000Z", "event": "Stop", "session_id": SID, "stop_hook_active": True})

    def test_garbage_never_raises_prints_or_writes(self):
        cases = [b"", b"not json", b"\xff\xfe\x00", b"[1,2]", b"null", json.dumps({"hook_event_name": "Stop"}).encode(),
                 json.dumps({"session_id": "../../etc/passwd", "hook_event_name": "Stop"}).encode(),
                 json.dumps({"session_id": SID}).encode()]
        with tempfile.TemporaryDirectory() as t:
            for raw in cases:
                with self.subTest(raw=raw[:20]):
                    r = run_hook(raw, t)
                    self.assertEqual((r.returncode, r.stdout, r.stderr), (0, b"", b""))
            self.assertEqual(list(Path(t).iterdir()), [])
        for bad in (None, [], "x", {"session_id": 1, "hook_event_name": "Stop"}):
            self.assertIsNone(hook.record(bad))

    def test_an_unwritable_folder_still_exits_0(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "file").write_text("")
            r = run_hook(json.dumps({"session_id": SID, "hook_event_name": "Stop"}).encode(), str(Path(t) / "file" / "sub"))
            self.assertEqual((r.returncode, r.stdout, r.stderr), (0, b"", b""))

    def test_a_file_past_1mb_is_trimmed_to_whole_newest_lines(self):
        with tempfile.TemporaryDirectory() as t, unittest.mock.patch.dict(os.environ, {"SPYRIG_EVENTS": t}):
            p = Path(t) / f"{SID}.jsonl"
            p.write_text("".join(json.dumps({"n": i, "pad": "z" * 90}) + "\n" for i in range(12000)))
            self.assertGreater(p.stat().st_size, hook.MAX_BYTES)
            hook.append(hook.record({"session_id": SID, "hook_event_name": "Stop"}))
            size = p.stat().st_size
            self.assertLessEqual(size, hook.KEEP_BYTES)
            self.assertGreater(size, hook.KEEP_BYTES // 2)
            rows = [json.loads(l) for l in p.read_text().splitlines()]   # every line whole
            self.assertEqual(rows[-1]["event"], "Stop")
            self.assertEqual(rows[-2]["n"], 11999)
            hook.append(hook.record({"session_id": SID, "hook_event_name": "Stop"}))
            self.assertEqual(p.stat().st_size, size + len(p.read_text().splitlines()[-1]) + 1)   # small: no trim


class Classify(unittest.TestCase):
    def test_with_notification_type(self):
        self.assertEqual(d.classify(ev("Notification", 1, notification_type="permission_prompt", message="?")), "permission")
        self.assertEqual(d.classify(ev("Notification", 1, notification_type="idle_prompt", message="")), "idle")
        self.assertIsNone(d.classify(ev("Notification", 1, notification_type="auth_success", message="ok")))

    def test_without_notification_type_the_message_decides(self):
        self.assertEqual(d.classify(ev("Notification", 1, message="Claude needs your permission to use Write")), "permission")
        self.assertEqual(d.classify(ev("Notification", 1, message="Claude is waiting for your input")), "idle")
        self.assertIsNone(d.classify(ev("Notification", 1, message="Something else")))
        self.assertIsNone(d.classify(ev("Notification", 1)))
        self.assertIsNone(d.classify(ev("Stop", 1, message="Claude needs your permission to use Bash")))

    def test_the_label_names_the_tool_or_falls_back_to_the_message(self):
        self.assertEqual(d.permission_label({"message": "Claude needs your permission to use Bash"}), "Bash")
        self.assertEqual(d.permission_label({"message": "Claude needs your permission to use mcp__x__y."}), "mcp__x__y")
        self.assertEqual(d.permission_label({"message": "Approve the plan?"}), "Approve the plan?")


class Waits(SessionCase):
    def test_permission_on_main_clears_on_a_newer_transcript_entry(self):
        s = self.session()
        s.write(s.main, msg("user", 1, "go"), tool_use(2, "t1"))
        s.event(ev("Notification", 3, **PERM))
        ns = s.nodes()
        self.assertEqual(ns["main"].perm, "Bash")
        self.assertIn("! PERMISSION: Bash", ns["main"].lines[-1].plain)
        self.assertEqual(s.dash.waiting_count(), 1)
        s.write(s.main, tool_result(4, "t1"))
        self.assertEqual(s.nodes()["main"].perm, "")
        self.assertEqual(s.dash.waiting_count(), 0)

    def test_a_questions_own_dialog_is_not_also_a_permission(self):
        """screenshot: an asking session showed "? QUESTION FOR YOU" and "! PERMISSION: AskUserQuestion".
        Claude Code raises a permission prompt for the question's dialog; the question already shows it."""
        s = self.session()
        s.event(ev("Notification", 3, message="Claude needs your permission to use AskUserQuestion",
                   notification_type="permission_prompt"))
        s.event(ev("PermissionRequest", 3, tool_name="AskUserQuestion"))
        ns = s.nodes()
        self.assertEqual(ns["main"].perm, "")
        self.assertFalse(any("PERMISSION" in l.plain for l in ns["main"].lines))

    def test_an_older_entry_does_not_clear_it(self):
        s = self.session()
        s.event(ev("Notification", 10, **PERM))
        s.write(s.main, msg("user", 9, "late but older"))
        self.assertEqual(s.nodes()["main"].perm, "Bash")

    def test_permission_on_main_clears_on_user_prompt_submit_or_stop(self):
        for clear in ("UserPromptSubmit", "Stop"):
            with self.subTest(clear=clear):
                s = self.session()
                s.event(ev("Notification", 3, **PERM))
                self.assertEqual(s.nodes()["main"].perm, "Bash")
                s.event(ev(clear, 4))
                self.assertEqual(s.nodes()["main"].perm, "")

    def test_a_subagent_permission_clears_on_its_own_transcript_not_on_main_or_stop(self):
        s = self.session()
        s.write(s.agent, msg("user", 1, "task", agentId=AID), tool_use(2, "t9"))
        s.event(ev("Notification", 3, agent_id=AID, **PERM))
        ns = s.nodes()
        self.assertEqual((ns[AID].perm, ns["main"].perm), ("Bash", ""))
        s.write(s.main, msg("assistant", 5, "meanwhile"))
        s.event(ev("Stop", 6))
        self.assertEqual(s.nodes()[AID].perm, "Bash")
        s.write(s.agent, tool_result(7, "t9"))
        self.assertEqual(s.nodes()[AID].perm, "")

    def test_a_permission_without_agent_id_goes_to_the_box_with_the_open_call(self):
        s = self.session()
        s.write(s.main, msg("user", 1, "go"), tool_use(2, "ag", name="Agent"))     # waiting on the agent itself
        s.write(s.agent, msg("user", 2, "task"), tool_use(3, "t9", name="Bash"))
        s.event(ev("Notification", 4, message="Claude needs your permission to use Bash"))   # older Claude Code
        ns = s.nodes()
        self.assertEqual((ns[AID].perm, ns["main"].perm), ("Bash", ""))

    def test_idle_starts_at_stop_or_idle_notification_and_clears_on_prompt_or_newer_entry(self):
        s = self.session()
        s.write(s.main, msg("user", 1, "go"), msg("assistant", 2, "done"))
        s.event(ev("Stop", 3))
        ns = s.nodes()
        self.assertTrue(ns["main"].idle)
        self.assertEqual(s.dash.waiting_count(), 0)          # idle never blinks
        self.assertEqual(s.bells, 0)                          # nor rings
        s.event(ev("UserPromptSubmit", 4))
        self.assertFalse(s.nodes()["main"].idle)
        s.event(ev("Notification", 5, **IDLE))
        self.assertTrue(s.nodes()["main"].idle)
        s.write(s.main, msg("user", 6, "<task-notification>x</task-notification>"))
        self.assertFalse(s.nodes()["main"].idle)

    def test_idle_shows_only_on_the_main_box(self):
        s = self.session()
        s.write(s.agent, msg("user", 1, "task"))
        s.event(ev("Notification", 3, agent_id=AID, **IDLE))
        ns = s.nodes()
        self.assertTrue(ns["main"].idle)
        self.assertFalse(ns[AID].idle)

    def test_unread_report_marks_the_agent_until_main_replies_after_it(self):
        s = self.session()
        s.write(s.agent, msg("user", 1, "task"), msg("assistant", 2, "done"))
        s.write(s.main, msg("assistant", 1, "launched"))
        s.event(ev("SubagentStop", 3, agent_id=AID, agent_transcript_path=str(s.agent)))
        ns = s.nodes()
        self.assertEqual((ns[AID].unread, ns["main"].unread), (1, 0))
        self.assertEqual(s.bells, 0)
        s.write(s.main, msg("user", 4, "<task-notification>done</task-notification>"))   # a user entry: still unread
        self.assertEqual(s.nodes()[AID].unread, 1)
        s.write(s.main, msg("assistant", 5, "read it"))
        self.assertEqual(s.nodes()[AID].unread, 0)

    def test_subagent_stop_clears_that_agents_permission(self):
        s = self.session()
        s.write(s.agent, msg("user", 1, "task"))
        s.event(ev("Notification", 2, agent_id=AID, **PERM), ev("SubagentStop", 3, agent_id=AID))
        self.assertEqual(s.nodes()[AID].perm, "")

    def test_a_trimmed_events_file_is_read_again_without_a_second_bell(self):
        s = self.session()
        s.event(ev("Notification", 3, **PERM))
        s.nodes(); self.assertEqual(s.bells, 1)
        (s.events / f"{SID}.jsonl").write_text(json.dumps(ev("Notification", 3, **PERM)) + "\n")   # shorter
        self.assertEqual(s.nodes()["main"].perm, "Bash"); self.assertEqual(s.bells, 0)


class Matching(SessionCase):
    def test_subagent_stop_matches_by_agent_id_or_transcript_path(self):
        for kw in ({"agent_id": AID}, {"agent_id": AID.removeprefix("a")}, {"agent_id": "agent-" + AID},
                   {"agent_transcript_path": f"/elsewhere/agent-{AID}.jsonl"}):
            with self.subTest(kw=kw):
                s = self.session()
                s.write(s.agent, msg("user", 1, "task"))
                s.event(ev("SubagentStop", 3, **kw))
                ns = s.nodes()
                self.assertEqual((ns[AID].unread, ns["main"].unread), (1, 0))

    def test_an_unmatched_stop_counts_on_the_main_box(self):
        s = self.session()
        s.event(ev("SubagentStop", 3, agent_id="azzzz"), ev("SubagentStop", 4))   # unknown, and no agent_id at all
        ns = s.nodes()
        self.assertEqual(ns["main"].unread, 2)
        self.assertIn("◈ 2 unread reports", _render(s.dash.panel(ns, ns["main"], 8)))


class Bell(SessionCase):
    def test_once_per_permission_wait(self):
        s = self.session()
        s.event(ev("Notification", 3, **PERM))
        s.nodes(); self.assertEqual(s.bells, 1)
        s.nodes(); self.assertEqual(s.bells, 0)                 # the same wait: no second ring
        s.event(ev("UserPromptSubmit", 4), ev("Notification", 5, **PERM))
        s.nodes(); self.assertEqual(s.bells, 1)                 # a new wait rings again

    def test_the_bell_pref_and_attention_setting_silence_it(self):
        for kw in ({"bell": False}, {"attention": "questions"}, {"attention": "off"}):
            with self.subTest(kw=kw):
                s = self.session(**kw)
                s.event(ev("Notification", 3, **PERM))
                ns = s.nodes()
                self.assertEqual(s.bells, 0)
                self.assertEqual(ns["main"].perm, "" if "attention" in kw else "Bash")

    def test_the_question_bell_follows_the_attention_setting(self):
        ask = msg("assistant", 2, [{"type": "tool_use", "id": "q1", "name": "AskUserQuestion", "input": {"questions": []}}])
        for level, rings, count in (("all", 1, 1), ("questions", 1, 1), ("off", 0, 0)):
            with self.subTest(level=level):
                s = self.session(attention=level)
                s.write(s.main, ask)
                s.nodes()
                self.assertEqual((s.bells, s.dash.waiting_count()), (rings, count))


class SettingRow(unittest.TestCase):
    def test_load_prefs_validates_attention(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            for good in ("all", "questions", "off"):
                d.save_prefs({"attention": good}, p)
                self.assertEqual(d.load_prefs(p), {"attention": good})
            for bad in ("some", "", None, 1, True, ["all"]):
                p.write_text(json.dumps({"attention": bad}))
                self.assertEqual(d.load_prefs(p), {}, bad)

    def test_the_row_cycles_shows_and_saves(self):
        from test_dashboard import _settings_dash
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            with unittest.mock.patch.object(d, "PREFS", p):
                dash = _settings_dash(remember=True); dash.key("o")
                while d.SETTINGS[dash.settings["i"]][0] != "attention":
                    dash.key("down")
                self.assertRegex(_render(dash.settings_panel()), re.escape("‹ all") + " +›")
                self.assertIn("hooks not installed · see SKILL.md", _render(dash.settings_panel()))
                dash.key("right")
                self.assertEqual(dash.a.attention, "questions")
                self.assertRegex(_render(dash.settings_panel()), re.escape("‹ questions only") + " +›")
                self.assertEqual(d.load_prefs(p)["attention"], "questions")
                dash.key("right"); self.assertEqual(d.load_prefs(p)["attention"], "off")
                a = argparse.Namespace(theme=None, view=None, interval=None, active_only=None, gauge_at=None,
                                       bell=None, stale=None, context_window=None)
                d.resolve_prefs(a, d.load_prefs(p))
                self.assertEqual(a.attention, "off")


class Rendering(SessionCase):
    def test_every_theme_renders_each_signal_and_mono_reads_without_colour(self):
        for name in d.THEMES:
            with self.subTest(theme=name):
                s = self.session(theme=name)
                s.write(s.main, msg("user", 1, "go"), msg("assistant", 2, "done"))
                s.write(s.agent, msg("user", 1, "task"), tool_use(2, "t9"))
                s.event(ev("Stop", 3), ev("Notification", 4, agent_id=AID, **PERM), ev("SubagentStop", 5, agent_id="azz"))
                ns = s.nodes()
                frame = _render(s.dash.render(160, 40, fresh=False), 160, 40)
                self.assertIn("! waiting on you: 1", frame)
                self.assertIn("! permission: Bash", frame)
                self.assertIn("! PERMISSION: Bash", frame)
                self.assertIn("◇ your turn", frame)
                self.assertIn("◈ 1 unread report", frame)
                tree = _render(_sidebar(s.dash, ns, 30), 160)
                self.assertIn("! permission: Bash", tree); self.assertIn("◇ your turn", tree)
                out = io.StringIO()
                Console(file=out, width=160, height=40, force_terminal=True, color_system="truecolor").print(
                    s.dash.render(160, 40, fresh=False), height=40)
                self.assertIn("\x1b[", out.getvalue())
                s.close()

    def test_the_permission_box_blinks(self):
        s = self.session()
        s.event(ev("Notification", 3, **PERM))
        ns = s.nodes()
        with unittest.mock.patch.object(d.time, "time", return_value=0.0):
            on = s.dash.panel(ns, ns["main"], 8).border_style
        with unittest.mock.patch.object(d.time, "time", return_value=d.BLINK):
            off = s.dash.panel(ns, ns["main"], 8).border_style
        self.assertTrue(d.Style.parse(str(on)).reverse); self.assertFalse(d.Style.parse(str(off)).reverse)
        self.assertTrue(s.dash.blinking())

    def test_a_reported_agents_unread_report_shows_in_the_finished_box(self):
        s = self.session()
        s.write(s.agent, msg("user", 1, "task"), msg("assistant", 2, [{"type": "tool_use", "id": "h", "name": "SubagentHandback",
                                                                       "input": {"message": "done"}}]))
        s.event(ev("SubagentStop", 3, agent_id=AID))
        ns = s.nodes()
        self.assertEqual(ns[AID].state, "reported")
        self.assertIn("◈ report unread", _render(s.dash.render(160, 40, fresh=False), 160, 40))

    def test_help_says_whether_hooks_are_installed(self):
        s = self.session()
        s.dash.help = True
        s.nodes()
        self.assertIn("hooks not installed", _render(s.dash.render(160, 60, fresh=False), 160, 60))
        s.event(ev("UserPromptSubmit", 1))
        self.assertIn("installed: permission prompts", _render(s.dash.render(160, 60, fresh=False), 160, 60))


class NoEventsFile(SessionCase):
    def test_everything_is_as_before(self):
        s = self.session()
        s.write(s.main, msg("user", 1, "go"), tool_use(2, "t1"), msg("assistant", 3, "done"))
        s.write(s.agent, msg("user", 1, "task"), tool_use(2, "t9"))
        ns = s.nodes()
        self.assertFalse(s.dash.hooks_installed())
        with unittest.mock.patch.object(d.Dashboard, "apply_attention", lambda self, ns: None):
            s.dash.main, s.dash.agents, s.dash.usage = d.Transcript(s.main), {}, {}
            s.dash.poll()
            before = s.dash.nodes()
        for k in ns:
            self.assertEqual(([l.plain for l in ns[k].lines], ns[k].perm, ns[k].unread, ns[k].idle, ns[k].state),
                             ([l.plain for l in before[k].lines], "", 0, False, before[k].state))
        self.assertEqual((s.dash.waiting_count(), s.dash.blinking(), s.bells), (0, False, 0))
        self.assertFalse(s.events.exists())


def _sidebar(dash, ns, height):
    """The sidebar's panel (the process tree) drawn 160 wide, `height` tall, from `ns`."""
    dash.tree_rows(ns)
    return dash.tree_panel(160, height)


def _render(renderable, width=100, height=None) -> str:
    con = Console(width=width, height=height or 40, record=True, file=io.StringIO(), color_system=None)
    con.print(renderable, height=height)
    return con.export_text()


if __name__ == "__main__":
    unittest.main()
