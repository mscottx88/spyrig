"""Every live process of a session in the tree (session 91bb2b03): an agent parked on its own background
work, commands Claude Code moved to the background, an agent's own commands and monitors, the session's monitors,
quiet-but-alive commands, and a header count equal to the live rows shown. Fixtures copy the real transcript shapes."""
import io, json, os, sys, time, unittest, unittest.mock
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard as d
from rich.console import Console
from test_attention import SessionCase, AID
from test_icons import Alignment

NOTE_HEAD = ("[SYSTEM NOTIFICATION - NOT USER INPUT]\nThis is an automated background-task event, NOT a message from the "
             "user.\n\n")


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def m(role, t, content):
    if role == "assistant" and isinstance(content, str):
        content = [{"type": "text", "text": content}]
    return {"type": role, "timestamp": iso(t), "message": {"role": role, "content": content}}


def call(t, uid, name, **inp):
    return m("assistant", t, [{"type": "tool_use", "id": uid, "name": name, "input": inp}])


def result(t, uid, text):
    return m("user", t, [{"type": "tool_result", "tool_use_id": uid, "content": text}])


def bg_result(tid, out):
    return (f"Command running in background with ID: {tid}. Output is being written to: {out}. You will be notified "
            "when it completes — do not poll that file or sleep while waiting.")


def moved_result(tid, out):   # a foreground call Claude Code moved to the background (its partial output first)
    return (f"56\nCommand was moved to the background (ID: {tid}) after running for 180s. Output is being written to: "
            f"{out}. You will be notified when it completes.")


def mon_result(tid):
    return (f"Monitor started (task {tid}, expires in 30m unless the source ends first; you get one notice at expiry — "
            "re-arm if you still need the watch). You will be notified on each event.")


def notice(tid, status=None, summary="", event=None, tool_use="toolu_x"):
    parts = [f"<task-id>{tid}</task-id>"]
    if status:
        parts += [f"<tool-use-id>{tool_use}</tool-use-id>", f"<output-file>/tmp/x/tasks/{tid}.output</output-file>",
                  f"<status>{status}</status>"]
    parts.append(f"<summary>{summary}</summary>")
    if event is not None:
        parts.append(f"<event>{event}</event>")
    return "<task-notification>\n" + "\n".join(parts) + "\n</task-notification>"


def blob(content):   # a subagent's notices are often logged only in a request blob (no timestamp)
    return {"type": "api-request-blob", "message": {"role": "user", "content": content}}


class TranscriptShapes(unittest.TestCase):
    def read(self, *rows) -> d.Transcript:
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "x.jsonl"
            p.write_text("".join(json.dumps(r) + "\n" for r in rows))
            tr = d.Transcript(p); tr.poll()
        return tr

    def test_a_call_moved_to_the_background_is_a_background_command(self):
        now = time.time()
        tr = self.read(call(now, "u1", "Bash", command="node scripts/check.mjs", description="Re-check narration and geometry drift"),
                       result(now, "u1", moved_result("bvqp2x7h9", "/tmp/x/tasks/bvqp2x7h9.output")),
                       call(now, "u2", "Bash", command="tsc", description="Typecheck", timeout=120000),
                       result(now, "u2", "Command did not complete within its 120s timeout and was moved to the background "
                                         "(ID: bf3s35ekf). Output is being written to: /tmp/x/tasks/bf3s35ekf.output."))
        self.assertEqual(tr.bg["bvqp2x7h9"][:2], ("Bash", "Re-check narration and geometry drift"))
        self.assertEqual(tr.bg["bf3s35ekf"][1], "Typecheck")
        self.assertEqual(tr.bg_meta["bvqp2x7h9"]["out"], "/tmp/x/tasks/bvqp2x7h9.output")

    def test_output_that_only_shows_the_harness_sentence_is_not_a_task(self):
        """screenshot: an agent printed a test fixture holding "Command running in background with
        ID: bx1. ..."; info listed bx1 as a running task forever. The harness's sentence starts a line of its own."""
        now = time.time()
        fixture = ('    msg("user", 3, [{"type": "tool_result", "content": "Command running in background with ID: bx1. '
                   'Output is being written to: /nowhere/bx1.output"}]),\n'
                   '  # ("Command was moved to the background (ID: x) after running for 180s", ...)\n'
                   '    "Monitor started (task m1, expires in 30m)"\n')
        tr = self.read(call(now, "u1", "Bash", command="sed -n 1,80p tests/test_views.py", description="Read fixtures"),
                       result(now, "u1", fixture),
                       call(now, "u2", "Monitor", command="tail -f x", description="Watch"),
                       result(now, "u2", "see: Monitor started (task m2, expires in 30m)"))
        self.assertEqual(tr.bg, {})

    def test_a_foreground_commands_own_output_is_not_a_task(self):
        now = time.time()
        tr = self.read(call(now, "u1", "Bash", command="cat x.json", description="Read"),
                       result(now, "u1", '{"task_id": "abc123", "status": "running"}'))
        self.assertEqual(tr.bg, {})
        self.assertEqual(tr.pending_bg, {})                     # nothing left over once its result came

    def test_notices_one_block_at_a_time_and_the_ones_in_request_blobs(self):
        now = time.time()
        # a monitor event (no <status>) then a command's notice in one message: the monitor keeps no status
        two = NOTE_HEAD + notice("mon1", event="FAIL src/x.test.tsx &gt; y") + "\n\n" + NOTE_HEAD + \
            notice("b1", "completed", 'Background command "x" completed (exit code 0)')
        tr = self.read(m("user", now, two),
                       blob(NOTE_HEAD + notice("b2", "completed", 'Background command "y" completed (exit code 0)')),
                       blob(NOTE_HEAD + notice("mon2", event="[Monitor expired after 30m with 1 event delivered. Re-arm it "
                                                             "if you still need the watch.]")),
                       m("user", now, notice("a77", "completed", 'Agent "API 54-36" is waiting on its own background work')),
                       call(now, "u9", "TaskStop", task_id="byuepwekm"),
                       result(now, "u9", '{"message":"Successfully stopped task: byuepwekm (cd x && vite)","task_id":"byuepwekm"}'))
        self.assertNotIn("mon1", tr.status)
        self.assertEqual(tr.events["mon1"][-1][1], "FAIL src/x.test.tsx > y")       # entities decoded
        self.assertEqual((tr.status["b1"], tr.status["b2"]), ("completed", "completed"))
        self.assertEqual(tr.status["mon2"], "completed")                           # expiry ends a monitor
        self.assertIn("mon2", tr.ended)
        self.assertEqual(tr.status["a77"], "waiting")                              # parked, not finished
        self.assertEqual(tr.status["byuepwekm"], "killed")

    def test_command_pids_matches_the_eval_quoted_command(self):
        cmd = "L=~/g.log; until [ -f \"$L\" ]; do sleep 2; done; tail -F \"$L\" | grep -E 'FAIL|EXIT='"
        quoted = cmd.replace("'", "'\\''")
        lines = {41: f"/bin/bash\0-c\0source snap.sh && eval '{quoted}' < /dev/null\0".encode(),
                 42: b"/bin/bash\0-c\0eval 'something else'\0"}
        self.assertEqual(d.command_pids(cmd, lines), [41])
        self.assertEqual(d.command_pids("", lines), [])


class EveryLiveProcess(SessionCase):
    """The tree of a session shaped like the screenshot, on a fake session on disk."""

    def setUp(self):
        self.s = self.session()
        self.s.dash.a.stale = 5          # the owner's "hide finished after"
        self.now = time.time()

    def out(self, tid, text="", age=0.0):
        p = self.s.tasks / f"{tid}.output"
        p.write_text(text)
        os.utime(p, (self.now - age,) * 2)
        return str(p.resolve())

    def age(self, path, seconds):
        os.utime(path, (self.now - seconds,) * 2)

    def nodes(self, held):
        with unittest.mock.patch.object(d, "open_files", return_value=held), \
                unittest.mock.patch.object(d, "queued_on_lock", side_effect=lambda pids: 7 in pids), \
                unittest.mock.patch.object(d, "proc_cmdlines", return_value={}):
            return self.s.nodes()

    def session_with_everything(self):
        s, now = self.s, self.now
        launched = now - 15 * 60
        gate = self.out("bsl45qw5q", "", age=15 * 60)          # writes its own log: its output file stays empty
        uat = self.out("b15wk4r7t", "", age=13 * 60)
        lint = self.out("bjoo701ff", "", age=14 * 60)
        drift = self.out("bvqp2x7h9", "56\n", age=60)
        s.write(s.main,
                call(launched, "g1", "Bash", run_in_background=True, command="bash gate.sh web 6716a9b9",
                     description="Relaunch the web gate on 6716a9b9"),
                result(launched, "g1", bg_result("bsl45qw5q", gate)),
                call(launched, "w1", "Monitor", command="tail -F gate.log | grep FAIL", description="Web gate 6716a9b9 failures",
                     timeout_ms=3600000),
                result(launched, "w1", mon_result("bk39xdfbx")),         # no tasks/bk39xdfbx.output is ever written
                call(launched, "u1", "Bash", run_in_background=True, command="gh run watch", description="Wait for both UAT deploy runs"),
                result(launched, "u1", bg_result("b15wk4r7t", uat)),
                m("user", launched + 60, notice(AID, "completed", 'Agent "API 54-36" is waiting on its own background work')))
        # the agent: launches a lint run in the background, ends its turn ("parked"), quiet for 14 minutes
        s.write(s.agent,
                m("user", launched - 60, "Implement 54-36"),
                call(launched, "l1", "Bash", run_in_background=True, command="test-lock.sh light pnpm lint > /tmp/u.log 2>&1",
                     description="Run prettier, eslint and unit tests with coverage"),
                result(launched, "l1", bg_result("bjoo701ff", lint)),
                m("assistant", launched + 5, "Waiting for the unit run to finish."))
        self.age(s.agent, 14 * 60)
        return {gate: [101], uat: [102], lint: [7], drift: [103]}

    def test_the_screenshot_session_shows_every_live_process_under_its_parent(self):
        held = self.session_with_everything()
        ns = self.nodes(held)
        want = {"bsl45qw5q": ("shell", "main", "running"), "b15wk4r7t": ("shell", "main", "running"),
                "bk39xdfbx": ("monitor", "main", "running"), AID: ("agent", "main", "waiting"),
                "bjoo701ff": ("shell", AID, "queued")}
        for nid, (kind, owner, state) in want.items():
            with self.subTest(node=nid):
                self.assertIn(nid, ns)
                self.assertEqual((ns[nid].kind, ns[nid].owner, ns[nid].state), (kind, owner, state))
        # quiet but alive: running, with the quiet time as secondary info (not "inactive")
        self.assertEqual(ns["bsl45qw5q"].sub("emoji"), "🏃 running · quiet 15m")
        self.assertEqual(ns["bk39xdfbx"].sub("emoji"), "👀 watching · quiet 15m")
        self.assertEqual(ns[AID].sub("emoji"), "⏳ waiting on its background work · 14m")
        self.assertEqual(self.s.dash.live_count(ns), 6)                       # main + the five above

    def test_hide_finished_keeps_the_parked_agent_and_its_command(self):
        held = self.session_with_everything()
        self.s.dash.active_only = True
        ns = self.nodes(held)
        self.assertEqual(set(self.s.dash.tree_ids(ns)), {"main", "bsl45qw5q", "b15wk4r7t", "bk39xdfbx", AID, "bjoo701ff"})

    def test_an_agents_moved_command_and_monitor_sit_under_it(self):
        s, now = self.s, self.now
        drift = self.out("bvqp2x7h9", "56\n", age=30)
        serve = self.out("byuepwekm", "VITE ready\n", age=600)
        s.write(s.agent,
                m("user", now - 900, "Implement web 28-11"),
                call(now - 800, "v1", "Bash", run_in_background=True, command="exec vite --port 5197", description="Serve the tour deck on port 5197"),
                result(now - 800, "v1", bg_result("byuepwekm", serve)),
                call(now - 700, "c1", "Bash", command="node scripts/drift.mjs", description="Re-check narration and geometry drift"),
                result(now - 520, "c1", moved_result("bvqp2x7h9", drift)),
                call(now - 500, "w1", "Monitor", command="tail -F smoke.log", description="full tour smoke: failures"),
                result(now - 500, "w1", mon_result("b81l75cpc")),
                blob(NOTE_HEAD + notice("b81l75cpc", event="PASS  Narration: every beat is long enough")),
                m("assistant", now - 60, "Waiting for the drift check."))
        self.age(s.agent, 60)
        ns = self.nodes({drift: [103], serve: [104]})
        for nid, kind in (("bvqp2x7h9", "shell"), ("byuepwekm", "shell"), ("b81l75cpc", "monitor")):
            with self.subTest(node=nid):
                self.assertEqual((ns[nid].kind, ns[nid].owner, ns[nid].state), (kind, AID, "running"))
        self.assertEqual(ns["bvqp2x7h9"].title, "Re-check narration and geometry drift")
        self.assertIn("PASS  Narration", str(ns["b81l75cpc"].lines[-1]))
        self.assertEqual(ns[AID].state, "waiting")
        self.assertEqual([k.id for k in self.s.dash.kids(ns, AID)][:2], ["byuepwekm", "bvqp2x7h9"])   # by launch

    def test_a_killed_command_is_still_dead_and_an_ended_monitor_done(self):
        s, now = self.s, self.now
        gone = self.out("bdead0001", "half\n", age=60)
        s.write(s.main,
                call(now - 120, "k1", "Bash", run_in_background=True, command="sleep 999", description="Killed one"),
                result(now - 120, "k1", bg_result("bdead0001", gone)),
                call(now - 120, "w1", "Monitor", command="tail -F a.log", description="Ended watch"),
                result(now - 120, "w1", mon_result("bmon00001")),
                m("user", now - 90, notice("bmon00001", "completed", 'Monitor "Ended watch" stream ended', "EXIT=0")),
                call(now - 3 * 3600, "w2", "Monitor", command="tail -F b.log", description="Old watch"),
                result(now - 3 * 3600, "w2", mon_result("bmon00002")))     # expired long ago, no notice read
        ns = self.nodes({})                                                  # nothing holds its output, no end marker
        self.assertEqual(ns["bdead0001"].state, "dead")
        self.assertEqual(ns["bmon00001"].state, "done")
        self.assertNotIn("bmon00002", ns)                                    # finished past stale: aged out
        live = {k for k in self.s.dash.tree_ids(ns) if ns[k].live}
        self.assertEqual(live, {"main", AID})                               # the fixture's fresh agent; no command
        self.assertEqual(self.s.dash.live_count(ns), len(live))

    def test_a_reported_agent_with_a_command_still_running_stays_past_stale(self):
        s, now = self.s, self.now
        serve = self.out("bserve001", "ready\n", age=30)
        s.write(s.agent,
                m("user", now - 900, "x"),
                call(now - 800, "v1", "Bash", run_in_background=True, command="vite", description="Serve"),
                result(now - 800, "v1", bg_result("bserve001", serve)),
                call(now - 700, "h1", "SubagentHandback", message="done"),
                result(now - 700, "h1", "Report delivered to your caller."))
        self.age(s.agent, 700)
        ns = self.nodes({serve: [104]})
        self.assertEqual((ns[AID].state, ns["bserve001"].state), ("reported", "running"))
        ns = self.nodes({})                                                  # its command went with it
        self.assertNotIn(AID, ns)
        self.assertNotIn("bserve001", ns)

    def test_sidebar_borders_stay_aligned_and_the_count_matches_the_rows(self):
        held = self.session_with_everything()
        checker = Alignment()
        for icons in d.ICON_SETS:
            for width in (100, 151, 211):
                with self.subTest(icons=icons, width=width), \
                        unittest.mock.patch.object(d.Dashboard, "lock_line", return_value=None):
                    self.s.dash.a.icons, self.s.dash.sidebar = icons, True
                    ns = self.nodes(held)
                    con = Console(width=width, height=40, record=True, file=io.StringIO(), color_system=None)
                    con.print(self.s.dash.render(width, 40, fresh=False), height=40)
                    text = con.export_text()
                    checker.assert_aligned(text, width, f"{icons} {width}")
                    live = self.s.dash.live_count(ns)
                    self.assertIn(f"{live} process{'' if live == 1 else 'es'} ", text)
                    self.assertIn("Web gate 6716a9b9 failures", text)
                    self.assertIn("Run prettier, eslint", text)
                    if icons == "emoji":
                        self.assertIn("👀", text)
                        self.assertIn("⏳", text)


if __name__ == "__main__":
    unittest.main()
