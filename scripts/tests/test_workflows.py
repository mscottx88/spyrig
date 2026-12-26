"""Workflow runs (Claude Code's Workflow tool): the reader (spyrig.workflows) and how the dashboard shows a run and its
agents. Every fixture is built in a temp folder; nothing is read from this machine's sessions."""
import io, json, os, sys, tempfile, time, unittest, unittest.mock
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
from spyrig import workflows as wf
from test_attention import AID, SessionCase, _render

RUN, TASK = "wf_0a1b2c3d-4e5", "wq1w2e3r4t"
A1, A2 = "a0000000000000001", "a0000000000000002"


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + f"{int(t * 1000) % 1000:03d}Z"


def jl(path: Path, *rows, mode="a") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open(mode) as f:
        for r in rows:
            f.write((r if isinstance(r, str) else json.dumps(r)) + "\n")


def started(aid, label, phase):
    return {"type": "started", "key": "v2:" + aid, "agentId": aid, "label": label, "phase": phase}


def result(aid, text):
    return {"type": "result", "key": "v2:" + aid, "agentId": aid, "result": text, "toolsUsed": ["Bash"], "sessionId": "x"}


def step(t, text, tid):
    return {"type": "assistant", "timestamp": iso(t), "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": tid, "name": "Bash", "input": {"command": "ls", "description": text}}]}}


SCRIPT = """export const meta = {
  name: 'perf-pass',
  description: 'Find the slow frames, fix them, verify',
  phases: [
    { title: 'Find', detail: 'profile' },
    { title: 'Implement', detail: 'apply' },
    { title: 'Verify', detail: "skeptic" },
  ],
}
const x = { title: 'not a phase' }
"""


class Fixture:
    """A run on disk for a Session: its script, journal, agents (meta and transcript), end file and w*.output."""

    def __init__(self, sess_dir: Path, tasks: Path, run=RUN, task=TASK):
        self.sess, self.tasks, self.run, self.task = sess_dir, tasks, run, task
        self.dir = sess_dir / "subagents" / "workflows" / run
        self.journal = self.dir / "journal.jsonl"

    def launch(self, script=SCRIPT, output=True, journal=True):
        p = self.sess / "workflows" / "scripts" / f"perf-pass-{self.run}.js"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(script)
        if output:
            (self.tasks / f"{self.task}.output").write_text("")
        if journal:
            jl(self.journal, {"type": "launched"})
        return self

    def agent(self, aid, label, phase, steps=("Profile the grid",), model="claude-opus-5-5"):
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / f"agent-{aid}.meta.json").write_text(json.dumps(
            {"agentType": "workflow-subagent", "description": label, "workflowPhase": phase, "model": model, "inWorkflowRun": True}))
        now = time.time()
        jl(self.dir / f"agent-{aid}.jsonl", *[step(now - 5 + k, s, f"t{aid}{k}") for k, s in enumerate(steps)])
        jl(self.journal, started(aid, label, phase))
        return self

    def result(self, aid, text):
        jl(self.journal, result(aid, text))
        return self

    def end(self, status="completed", res=None, agents=(), write_output=True):
        rec = {"runId": self.run, "taskId": self.task, "workflowName": "perf-pass", "status": status,
               "summary": "Find the slow frames, fix them, verify", "result": res, "logs": ["one note"],
               "phases": [{"title": "Find"}, {"title": "Implement"}, {"title": "Verify"}],
               "workflowProgress": [{"type": "workflow_agent", "agentId": a, "label": l, "phaseTitle": p, "state": "done",
                                     "tokens": 1000, "model": "claude-opus-5-5"} for a, l, p in agents],
               "totalTokens": 123456, "totalToolCalls": 9}
        p = self.sess / "workflows" / f"{self.run}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(rec))
        if write_output:
            out = {k: rec[k] for k in ("summary", "result", "logs", "workflowProgress", "totalTokens", "totalToolCalls")}
            (self.tasks / f"{self.task}.output").write_text(json.dumps({**out, "agentCount": len(agents)}))
        return self


class JournalReader(unittest.TestCase):
    def test_a_partial_last_line_waits_for_the_rest(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "journal.jsonl"
            line = json.dumps(started(A1, "find:views", "Find"))
            p.write_text('{"type":"launched"}\n' + line[:20])
            j = wf.Journal(p)
            self.assertTrue(j.poll())
            self.assertTrue(j.launched)
            self.assertEqual(j.agents, {})                     # half a line: nothing yet
            with p.open("a") as f:
                f.write(line[20:] + "\nnot json\n")
            j.poll()
            self.assertEqual(j.agents[A1]["label"], "find:views")
            self.assertEqual(j.agents[A1]["phase"], "Find")
            self.assertFalse(j.poll())                         # nothing appended: nothing read
            jl(p, result(A1, {"refuted": False}), {"type": "checkpoint", "n": 1})
            j.poll()
            self.assertEqual(j.agents[A1]["result"], "refuted: false")   # a structured result, key by key
            self.assertEqual(j.kinds, {"launched": 1, "started": 1, "result": 1, "checkpoint": 1})
            p.write_text('{"type":"launched"}\n')               # rewritten (shorter): read again from the start
            j.poll()
            self.assertEqual((j.agents, j.kinds), ({}, {"launched": 1}))

    def test_an_error_line_marks_its_agent_failed(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "journal.jsonl"
            jl(p, started(A1, "x", "P"), {"type": "error", "agentId": A1, "error": "boom"})
            j = wf.Journal(p)
            j.poll()
            self.assertTrue(j.agents[A1]["failed"])
            self.assertEqual(j.agents[A1]["result"], "boom")

    def test_no_journal_yet_reads_nothing(self):
        j = wf.Journal(Path("/nonexistent/journal.jsonl"))
        self.assertFalse(j.poll())
        self.assertEqual(j.agents, {})


class Reading(unittest.TestCase):
    def test_the_script_meta_gives_name_description_and_phases(self):
        m = wf.script_meta(SCRIPT)
        self.assertEqual(m, {"name": "perf-pass", "description": "Find the slow frames, fix them, verify",
                             "phases": ["Find", "Implement", "Verify"]})

    def test_a_launch_is_read_from_the_tool_result_record_or_its_text(self):
        rec = {"status": "async_launched", "taskId": "w1", "taskType": "local_workflow", "workflowName": "n",
               "runId": "wf_1", "summary": "s"}
        self.assertEqual(wf.launch_of(rec, ""), {"task": "w1", "run": "wf_1", "name": "n", "summary": "s"})
        text = ("Workflow launched in background. Task ID: wabc\nSummary: does things\n"
                "Transcript dir: ~/.claude/projects/p/s/subagents/workflows/wf_9-8\nScript file: x")
        self.assertEqual(wf.launch_of(None, text), {"task": "wabc", "run": "wf_9-8", "name": "", "summary": "does things"})
        self.assertIsNone(wf.launch_of({"stdout": "x"}, "Command running in background with ID: b1"))

    def test_end_statuses_map_to_states(self):
        for st, want in (("completed", "done"), ("failed", "failed"), ("killed", "stopped"), ("cancelled", "stopped"),
                         ("timed_out_error", "failed"), ("finished", "done"), ("", None), (None, None)):
            self.assertEqual(wf.state_of(st), want, st)

    def test_missing_folders_are_no_runs(self):
        w = wf.Workflows(Path("/nonexistent/sess"), Path("/nonexistent/tasks"))
        w.poll({})
        self.assertEqual((w.runs, w.orphans()), ({}, []))


class Mapping(unittest.TestCase):
    """The task id <-> run rule, each step on its own."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sess, self.tasks = Path(tmp.name) / "sess", Path(tmp.name) / "tasks"
        self.tasks.mkdir(parents=True)

    def test_rule_1_the_end_file_names_both(self):
        f = Fixture(self.sess, self.tasks).launch(output=False).agent(A1, "a", "Find").result(A1, "ok").end()
        w = wf.Workflows(self.sess, self.tasks)
        w.poll({})
        self.assertEqual(w.runs[RUN].task_id, TASK)
        self.assertEqual(w.runs[RUN].outcome(None), "done")
        self.assertEqual(w.orphans(), [])

    def test_rule_2_the_launch_read_in_a_transcript(self):
        Fixture(self.sess, self.tasks).launch(output=False).agent(A1, "a", "Find")
        w = wf.Workflows(self.sess, self.tasks)
        w.poll({TASK: {"task": TASK, "run": RUN, "name": "from-launch", "summary": ""}})
        self.assertEqual(w.runs[RUN].task_id, TASK)
        self.assertEqual(w.runs[RUN].name(), "from-launch")

    def test_rule_3_a_finished_output_names_the_agents_its_run_started(self):
        f = Fixture(self.sess, self.tasks).launch(output=False).agent(A1, "a", "Find").result(A1, "ok")
        other = Fixture(self.sess, self.tasks, run="wf_ffff0000-111", task="wother").launch(output=False).agent(A2, "b", "Find")
        (self.tasks / TASK).with_suffix(".output").write_text(json.dumps(
            {"summary": "s", "result": "r", "workflowProgress": [{"type": "workflow_agent", "agentId": A1, "state": "done"}]}))
        for p in (self.sess / "workflows" / "scripts").iterdir():
            os.utime(p, (1, 1))   # the scripts' times tell nothing (rule 4 must not answer)
        w = wf.Workflows(self.sess, self.tasks)
        w.poll({})
        self.assertEqual(w.runs[RUN].task_id, TASK)
        self.assertIsNone(w.runs["wf_ffff0000-111"].task_id)
        self.assertEqual(w.runs[RUN].outcome(None), "done")   # no end file: the finished output says it ended

    def test_rule_4_an_empty_output_written_at_the_launch(self):
        Fixture(self.sess, self.tasks).launch().agent(A1, "a", "Find")
        script = next((self.sess / "workflows" / "scripts").iterdir())
        os.utime(script, (1000, 1000))
        os.utime(self.tasks / f"{TASK}.output", (1002, 1002))
        w = wf.Workflows(self.sess, self.tasks)
        w.poll({})
        self.assertEqual(w.runs[RUN].task_id, TASK)
        self.assertEqual(w.runs[RUN].name(), "perf-pass")            # the script's meta, before the run ends
        self.assertEqual(w.runs[RUN].phases(), ["Find", "Implement", "Verify"])

    def test_rule_4_never_guesses_between_two_runs(self):
        Fixture(self.sess, self.tasks).launch().agent(A1, "a", "Find")
        Fixture(self.sess, self.tasks, run="wf_ffff0000-111", task="wother").launch(output=False)
        for p in (self.sess / "workflows" / "scripts").iterdir():
            os.utime(p, (1000, 1000))
        os.utime(self.tasks / f"{TASK}.output", (1001, 1001))
        w = wf.Workflows(self.sess, self.tasks)
        w.poll({})
        self.assertEqual([r.task_id for r in w.runs.values()], [None, None])
        self.assertEqual(w.orphans(), [TASK])   # shown on its own, not given to a run at random

    def test_an_output_with_no_run_folder_is_an_orphan(self):
        (self.tasks / "wlonely.output").write_text("")
        w = wf.Workflows(self.sess, self.tasks)
        w.poll({})
        self.assertEqual(w.orphans(), ["wlonely"])

    def test_a_run_folder_with_no_journal_yet_is_a_run_with_no_agents(self):
        (self.sess / "subagents" / "workflows" / RUN).mkdir(parents=True)
        w = wf.Workflows(self.sess, self.tasks)
        w.poll({})
        self.assertEqual(list(w.runs), [RUN])
        self.assertEqual(w.runs[RUN].journal.agents, {})
        self.assertIsNone(w.runs[RUN].outcome(None))


class Shown(SessionCase):
    """How the dashboard shows a run: a node under the main session, its agents under it."""

    def fixture(self, s, **kw) -> Fixture:
        return Fixture(s.main.with_suffix(""), s.tasks, **kw)

    def order(self, s) -> list:
        """The selectable ids, less the session fixture's own (empty) subagent."""
        return [x for x in s.dash.order if x != AID]

    def test_a_running_run_is_a_box_with_its_phases_agents_and_counts(self):
        s = self.session()
        f = self.fixture(s).launch().agent(A1, "find:views", "Find", steps=("Profile the views",)) \
            .agent(A2, "find:bytes", "Find", steps=("Count the bytes", "Write the bench"))
        ns = s.nodes()
        run = ns[RUN]
        self.assertEqual((run.kind, run.owner, run.state, run.title), ("workflow", "main", "running", "perf-pass"))
        self.assertEqual((ns[A1].kind, ns[A1].owner, ns[A1].title, ns[A1].state), ("agent", RUN, "find:views", "running"))
        self.assertEqual(ns[A2].model, "claude-opus-5-5")
        self.assertIn("Write the bench", ns[A2].lines[-1].plain)          # its last steps, as an agent's box shows them
        self.assertEqual(run.prog, (0, 2, 0))
        self.assertIn("Find 0/2", run.note)
        self.assertIn("2 running", run.note)
        text = "\n".join(l.plain for l in run.lines)
        self.assertIn("Find the slow frames", text)                        # its summary (the script's description)
        self.assertIn("Find 0/2 · Implement · Verify", text)              # phases not reached yet: their names
        self.assertIn("find:bytes · Find · running", text)
        self.assertIn("Write the bench", text)                             # an agent's last step
        self.assertTrue(run.live and not run.finished)
        # the tree: the run under the main session, its agents under it; the grid: a box for it and each running agent
        s.dash.tree_rows(ns)
        order = [x for x in s.dash.tree_order if x != AID]
        self.assertEqual(order[:1] + sorted(order[1:]), ["main", *sorted([RUN, A1, A2])])
        self.assertEqual(order.index(RUN) + 1, min(order.index(A1), order.index(A2)))
        s.dash.grid_boxes(ns)
        self.assertEqual(self.order(s), ["main", RUN, A1, A2])
        self.assertEqual(s.dash.live_count({k: n for k, n in ns.items() if k != AID}), 4)                        # the header's "N processes" counts them
        # an agent reports: 1 of 2 done, it folds into finished agents
        f.result(A1, "Found three slow paths")
        ns = s.nodes()
        self.assertEqual((ns[A1].state, ns[RUN].prog), ("reported", (1, 2, 0)))
        self.assertIn("Find 1/2", ns[RUN].note)
        self.assertIn("1 running", ns[RUN].note)
        s.dash.grid_boxes(ns)
        self.assertEqual(self.order(s), ["main", RUN, A2, "finished"])

    def test_an_agent_transcript_is_read_once_then_only_what_is_appended(self):
        s = self.session()
        f = self.fixture(s).launch().agent(A1, "find:views", "Find")
        s.nodes()
        t = s.dash.wf_tr[A1]
        off = t.offset
        s.nodes()
        self.assertIs(s.dash.wf_tr[A1], t)
        self.assertEqual(t.offset, off)
        jl(f.dir / f"agent-{A1}.jsonl", step(time.time(), "One more", "tz"))
        ns = s.nodes()
        self.assertGreater(t.offset, off)
        self.assertIn("One more", ns[A1].lines[-1].plain)

    def test_a_finished_run_shows_its_result_and_its_agents_end_like_reported_agents(self):
        s = self.session()
        f = self.fixture(s).launch().agent(A1, "find", "Find").result(A1, "found").agent(A2, "fix", "Implement") \
            .result(A2, "fixed").end(res={"verdict": "all good"}, agents=[(A1, "find", "Find"), (A2, "fix", "Implement")])
        ns = s.nodes()
        run = ns[RUN]
        self.assertEqual((run.state, run.prog), ("done", (2, 2, 0)))
        self.assertIn("123k tokens", run.note)                             # the end record's total
        text = "\n".join(l.plain for l in run.lines)
        self.assertIn("── result ──", text)
        self.assertIn("verdict: all good", text)
        self.assertIn("log: one note", text)
        self.assertIn(f"task {TASK} · run {RUN}", text)
        self.assertEqual((ns[A1].state, ns[A2].state), ("reported", "reported"))
        self.assertTrue(run.finished and not run.live)
        s.dash.grid_boxes(ns)
        self.assertEqual(self.order(s), ["main", RUN, "finished"])
        self.assertIn("finished agents (2)", s.dash._boxes["finished"].title)
        # hide finished: the run and its agents go
        s.dash.active_only = True
        self.assertFalse({RUN, A1, A2} & set(s.nodes()))
        s.dash.active_only = False
        # after the stale window, as a finished command does; its transcripts are let go
        future = time.time() + 3600
        with unittest.mock.patch.object(d.time, "time", return_value=future):
            ns = s.dash.nodes()
        self.assertFalse({RUN, A1, A2} & set(ns))
        self.assertEqual(s.dash.wf_tr, {})

    def test_a_stopped_run_and_its_unfinished_agent_read_stopped(self):
        s = self.session()
        self.fixture(s).launch().agent(A1, "find", "Find").result(A1, "found").agent(A2, "fix", "Implement") \
            .end(status="killed", agents=[(A1, "find", "Find")])
        ns = s.nodes()
        self.assertEqual((ns[RUN].state, ns[A2].state, ns[A1].state), ("stopped", "stopped", "reported"))
        self.assertTrue(ns[RUN].finished)
        self.assertIn("stopped", ns[RUN].sub("symbols"))
        self.assertIn(d.icon("cancelled", "symbols"), ns[RUN].sub("symbols"))
        self.assertEqual(d.state_icon("stopped", "emoji", "workflow"), d.icon("cancelled", "emoji"))
        self.assertTrue(d.aged_out("stopped", 61, 60))

    def test_the_session_notice_ends_a_run_with_no_end_file(self):
        s = self.session()
        self.fixture(s).launch().agent(A1, "find", "Find")
        now = time.time()
        s.write(s.main, {"type": "user", "timestamp": iso(now), "message": {"role": "user", "content":
                f"<task-notification><task-id>{TASK}</task-id><status>failed</status></task-notification>"}})
        ns = s.nodes()
        self.assertEqual(ns[RUN].state, "failed")
        self.assertEqual(ns[A1].state, "failed")

    def test_the_launch_in_the_main_transcript_maps_the_task(self):
        s = self.session()
        self.fixture(s).launch(output=False).agent(A1, "find", "Find")
        now = time.time()
        s.write(s.main,
                {"type": "assistant", "timestamp": iso(now), "message": {"role": "assistant", "content": [
                    {"type": "tool_use", "id": "tw1", "name": "Workflow", "input": {"script": "export const meta = {}"}}]}},
                {"type": "user", "timestamp": iso(now), "toolUseResult": {"status": "async_launched", "taskId": TASK,
                 "taskType": "local_workflow", "workflowName": "named-at-launch", "runId": RUN, "summary": "s"},
                 "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "tw1",
                                                          "content": f"Workflow launched in background. Task ID: {TASK}"}]}})
        ns = s.nodes()
        self.assertEqual(s.dash.main.workflows[TASK]["run"], RUN)
        self.assertEqual(s.dash.workflows.runs[RUN].task_id, TASK)
        self.assertEqual(ns[RUN].title, "named-at-launch")

    def test_a_dead_session_leaves_its_running_run_dead(self):
        s = self.session()
        self.fixture(s).launch().agent(A1, "find", "Find")
        with unittest.mock.patch.object(d, "live_session_ids", return_value=set()):
            ns = s.nodes()
        self.assertEqual((ns[RUN].state, ns[A1].state), ("dead", "dead"))

    def test_a_task_with_no_run_folder_still_shows(self):
        s = self.session()
        (s.tasks / "wlonely.output").write_text("")
        ns = s.nodes()
        self.assertEqual((ns["wlonely"].kind, ns["wlonely"].state), ("workflow", "running"))
        self.assertIn("(no agent started yet)", ns["wlonely"].lines[-1].plain)
        (s.tasks / "wlonely.output").write_text(json.dumps({"summary": "orphan run", "result": "done it", "workflowProgress": [
            {"type": "workflow_agent", "agentId": A1, "label": "solo", "phaseTitle": "Only", "state": "done"}]}))
        ns = s.nodes()
        text = "\n".join(l.plain for l in ns["wlonely"].lines)
        self.assertEqual(ns["wlonely"].state, "done")
        self.assertIn("solo · Only · done", text)
        self.assertIn("done it", text)

    def test_the_info_panel_lists_runs_with_their_details(self):
        s = self.session()
        self.fixture(s).launch().agent(A1, "find", "Find").result(A1, "found it").end(res="line one\nline two")
        s.dash._ns = s.nodes()
        rows = [r for r in s.dash.bg_rows(time.time()) if r[3] == "Workflow"]
        self.assertEqual([(r[2], r[5]) for r in rows], [(RUN, "done")])
        self.assertIn("perf-pass · Find the slow frames", rows[0][4])
        task = s.dash.info_task(RUN)
        path, lines = s.dash.info_output(task)
        self.assertTrue(path.endswith(f"perf-pass-{RUN}.js"))
        self.assertIn("line two", lines)
        self.assertIn("log: one note", lines)
        self.assertEqual(s.dash.task_target(RUN)[0].name, f"perf-pass-{RUN}.js")
        s.dash.sel = A1
        self.assertEqual(s.dash.selection_target()[0].name, f"agent-{A1}.jsonl")
        s.dash.info = {"i": 0, "top": 0}
        out = _render(s.dash.info_panel(140, 30), width=140, height=30)
        self.assertIn("perf-pass", out)
        out = _render(s.dash.details_panel(140, 20), width=140, height=20)   # (info's details: a window of their own)
        self.assertIn("Workflow", out)

    def test_history_has_runs_starting_and_ending(self):
        s = self.session()
        self.fixture(s).launch().agent(A1, "find", "Find").result(A1, "ok").end()
        s.dash._ns = s.nodes()
        kinds = {(e.kind, e.text) for e in s.dash.timeline_events(time.time())}
        self.assertIn(("wf_start", "perf-pass"), kinds)
        self.assertIn(("wf_done", "perf-pass"), kinds)

    def test_a_workflow_agent_finishing_raises_no_alert_of_its_own(self):
        s = self.session()
        f = self.fixture(s).launch().agent(A1, "find", "Find")
        s.nodes()
        f.result(A1, "ok")
        s.nodes()
        self.assertFalse(any("find" in t for _at, t, _bad in s.dash.__dict__.get("toasts", [])))

    def test_the_box_draws_in_every_theme(self):
        s = self.session()
        self.fixture(s).launch().agent(A1, "find:views", "Find").agent(A2, "fix", "Implement").result(A2, "ok")
        for theme in ("mono", "terminal", "phosphor"):
            s.dash.set_theme(theme)
            ns = s.nodes()
            out = _render(s.dash.panel(ns, ns[RUN], 12), width=100, height=12)
            self.assertIn("perf-pass", out)
            self.assertIn("Find 0/1", out)
            # a stopped one: its mark is not the running one, in themes without color too
            self.assertNotEqual(d.state_icon("stopped", "symbols", "workflow"), d.state_icon("running", "symbols", "workflow"))


def bg_launch(tid, out, t, desc="Run the full suite"):
    """A background Bash call and its result, as an agent's transcript logs them."""
    return [{"type": "assistant", "timestamp": iso(t), "message": {"role": "assistant", "content": [
                {"type": "tool_use", "id": "u" + tid, "name": "Bash",
                 "input": {"run_in_background": True, "description": desc, "command": "python3 -m unittest"}}]}},
            {"type": "user", "timestamp": iso(t), "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "u" + tid,
                 "content": f"Command running in background with ID: {tid}. Output is being written to: {out}. ok"}]}}]


def hook_ev(event, **kw):
    from test_attention import SID
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    return {"ts": ts, "event": event, "session_id": SID, **kw}


class MappingFixes(unittest.TestCase):
    """The mapping's guesses (rules 3 and 4) are one-to-one and give way to the sure rules (1 and 2)."""
    setUp = Mapping.setUp

    def test_rule_4_takes_the_nearest_output_not_any_within_the_slack(self):
        (self.tasks / "waaaa.output").write_text("")   # launched 3 s before, its run folder not there (yet)
        os.utime(self.tasks / "waaaa.output", (1000, 1000))
        Fixture(self.sess, self.tasks).launch().agent(A1, "a", "Find")
        os.utime(next((self.sess / "workflows" / "scripts").iterdir()), (1003, 1003))
        os.utime(self.tasks / f"{TASK}.output", (1003, 1003))
        w = wf.Workflows(self.sess, self.tasks)
        w.poll({})
        self.assertEqual((w.runs[RUN].task_id, w.orphans()), (TASK, ["waaaa"]))

    def test_the_end_file_and_the_launch_replace_a_guess(self):
        (self.tasks / "waaaa.output").write_text("")   # nearer the script than the run's own output: guessed
        os.utime(self.tasks / "waaaa.output", (1001, 1001))
        f = Fixture(self.sess, self.tasks).launch().agent(A1, "a", "Find")
        os.utime(next((self.sess / "workflows" / "scripts").iterdir()), (1000, 1000))
        os.utime(self.tasks / f"{TASK}.output", (1004, 1004))
        w = wf.Workflows(self.sess, self.tasks)
        w.poll({})
        self.assertEqual((w.runs[RUN].task_id, w.runs[RUN].task_how), ("waaaa", "time"))
        w.poll({TASK: {"task": TASK, "run": RUN, "name": "", "summary": ""}})   # the launch is read
        self.assertEqual((w.runs[RUN].task_id, w.runs[RUN].task_how, w.orphans()), (TASK, "launch", ["waaaa"]))
        w2 = wf.Workflows(self.sess, self.tasks)
        w2.poll({})
        self.assertEqual(w2.runs[RUN].task_id, "waaaa")
        f.result(A1, "ok").end(write_output=False)   # the end file names it
        w2.poll({})
        self.assertEqual((w2.runs[RUN].task_id, w2.runs[RUN].task_how, w2.orphans()), (TASK, "end", ["waaaa"]))

    def test_an_end_file_over_the_cap_still_ends_the_run(self):
        f = Fixture(self.sess, self.tasks).launch(output=False).agent(A1, "a", "Find").result(A1, "ok")
        f.end(status="killed", res="x" * (wf.OUTPUT_CAP + 1024))
        self.assertGreater((self.tasks / f"{TASK}.output").stat().st_size, wf.OUTPUT_CAP)
        w = wf.Workflows(self.sess, self.tasks)
        w.poll({})
        r = w.runs[RUN]
        self.assertEqual((r.task_id, r.outcome(None)), (TASK, "stopped"))   # its task id and status, found unparsed
        self.assertIn("not read", r.result_text())

    def test_a_result_object_reads_key_by_key(self):
        text = wf.readable({"impl": "## Result\n\nFrames cost less.\n- one", "ok": True, "n": [1, 2]})
        self.assertEqual(text.splitlines(), ["impl:", "## Result", "", "Frames cost less.", "- one", "", "ok: true",
                                             "n: [1, 2]"])
        self.assertNotIn("\\n", text)
        self.assertEqual(wf.readable({"v": [{"lens": "units", "ok": False}, {"lens": "edges", "ok": True}]}).splitlines(),
                         ["v:", "lens: units", "ok: false", "", "lens: edges", "ok: true"])


class Fixes(Shown):
    """What the review and the live check found."""

    def test_a_workflow_agents_background_command_shows_under_it(self):
        s = self.session()
        f = self.fixture(s).launch().agent(A1, "build", "Implement")
        out = s.tasks / "bsuite1.output"
        out.write_text("running 971 tests\n")
        jl(f.dir / f"agent-{A1}.jsonl", *bg_launch("bsuite1", out, time.time()))
        ns = s.nodes()
        self.assertEqual((ns["bsuite1"].kind, ns["bsuite1"].owner), ("shell", A1))
        rows = {r[2]: r for r in s.dash.bg_rows(time.time())}
        self.assertEqual(rows["bsuite1"][1], "build")               # its owner: the agent's label
        self.assertEqual(s.dash.info_task("bsuite1")["who"], "build")
        self.assertEqual(s.dash.task_target("bsuite1")[0], out)

    def test_a_finished_workflow_agent_stays_while_its_command_runs(self):
        s = self.session()
        f = self.fixture(s).launch().agent(A1, "build", "Implement")
        out = s.tasks / "bsuite1.output"
        out.write_text("running\n")
        jl(f.dir / f"agent-{A1}.jsonl", *bg_launch("bsuite1", out, time.time()))
        s.nodes()
        f.result(A1, "launched the suite")
        old = time.time() - 3600
        os.utime(f.dir / f"agent-{A1}.jsonl", (old, old))
        with unittest.mock.patch.object(d, "open_files", return_value={str(out.resolve()): [4242]}), \
                unittest.mock.patch.object(d, "comm", return_value="python3"):
            ns = s.nodes()
        self.assertEqual(ns[A1].state, "reported")
        self.assertIn("bsuite1", ns)                                 # its command still runs: shown, so is its agent
        self.assertTrue(ns["bsuite1"].live)

    def test_a_workflow_agents_hook_events_land_on_its_box(self):
        s = self.session()
        self.fixture(s).launch().agent(A1, "find", "Find")
        s.event(hook_ev("SubagentStart", agent_id=A1, agent_type="workflow-subagent"),
                hook_ev("PreCompact", agent_id=A1, agent_type="workflow-subagent", trigger="auto"),
                hook_ev("StopFailure", agent_id=A1, agent_type="workflow-subagent", error="rate_limit"),
                hook_ev("PermissionRequest", agent_id=A1, agent_type="workflow-subagent", tool_name="Bash"))
        ns = s.nodes()
        self.assertEqual((ns["main"].compacting, ns["main"].turn_failed, ns["main"].perm), ("", "", ""))
        self.assertEqual((ns[A1].compacting, ns[A1].turn_failed, ns[A1].perm), ("auto", "rate_limit", "Bash"))
        self.assertFalse([k for k in ns if "(starting)" in ns[k].title])

    def test_a_workflow_agent_finishing_is_no_unread_report(self):
        s = self.session()
        f = self.fixture(s).launch().agent(A1, "find", "Find")
        s.event(hook_ev("SubagentStart", agent_id=A1, agent_type="workflow-subagent"))
        s.nodes()
        f.result(A1, "ok")
        s.event(hook_ev("SubagentStop", agent_id=A1, agent_type="workflow-subagent",
                        agent_transcript_path=str(f.dir / f"agent-{A1}.jsonl")))
        ns = s.nodes()
        self.assertEqual((ns["main"].unread, ns[A1].unread), (0, 0))
        self.assertEqual(s.dash.attn.unread, {})
        # a plain subagent's report still is one
        s.event(hook_ev("SubagentStop", agent_id=AID, agent_type="general-purpose"))
        s.nodes()
        self.assertIn(AID, s.dash.attn.unread)

    def test_a_dead_session_reads_its_agents_from_their_tail(self):
        s = self.session()
        f = self.fixture(s).launch().agent(A1, "find", "Find")
        jl(f.dir / f"agent-{A1}.jsonl", *[step(time.time(), "pad " + "z" * 2000, f"p{k}") for k in range(700)])
        size = (f.dir / f"agent-{A1}.jsonl").stat().st_size
        self.assertGreater(size, d.Dashboard.WF_TAIL)
        with unittest.mock.patch.object(d, "live_session_ids", return_value=set()):
            s.dash.load(s.tasks)   # opened as an ended session
            ns = s.nodes()
        self.assertEqual(ns[A1].state, "dead")
        self.assertGreaterEqual(s.dash.wf_tr[A1].offset, size - d.Dashboard.WF_TAIL)   # never read whole
        self.assertGreater(s.dash.wf_tr[A1].offset, 0)

    def test_a_repeated_launch_keeps_the_name_the_first_gave(self):
        s = self.session()
        self.fixture(s).launch(output=False).agent(A1, "find", "Find")
        next((s.main.with_suffix("") / "workflows" / "scripts").iterdir()).unlink()
        now = time.time()
        text = f"Workflow launched in background. Task ID: {TASK}\nSummary: s\nTranscript dir: x/{RUN}\n"
        res = lambda tur: {"type": "user", "timestamp": iso(now), "toolUseResult": tur, "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "tw1", "content": text}]}}
        s.write(s.main, {"type": "assistant", "timestamp": iso(now), "message": {"role": "assistant", "content": [
                    {"type": "tool_use", "id": "tw1", "name": "Workflow", "input": {}}]}},
                res({"status": "async_launched", "taskId": TASK, "taskType": "local_workflow",
                     "workflowName": "named-at-launch", "runId": RUN, "summary": "s"}), res(None))
        self.assertEqual(s.nodes()[RUN].title, "named-at-launch")

    def test_a_finished_runs_box_ends_with_its_results_first_lines(self):
        s = self.session()
        res = {"impl": "\n".join(f"line {k}" for k in range(1, 21)), "verdict": "ok"}
        self.fixture(s).launch().agent(A1, "find", "Find").result(A1, "found").end(res=res, agents=[(A1, "find", "Find")])
        run = s.nodes()[RUN]
        plain = [l.plain for l in run.lines]
        at = next(k for k, l in enumerate(plain) if l.startswith("── result"))
        self.assertIn("23 lines, the details show them all", plain[at])
        self.assertLess(plain.index("log: one note"), at)                 # the log before the result
        self.assertEqual(plain[at + 1:], ["impl:", "line 1", "line 2"])   # its first lines end the box
        self.assertFalse(any("\\n" in l for l in plain))
        task = s.dash.info_task(RUN)                                       # the details have all of it, once
        self.assertIn("line 20", task["lines"])
        self.assertIn("verdict: ok", task["lines"])
        self.assertEqual(sum(l.startswith("log: ") for l in task["lines"]), 1)

    def test_a_quiet_agent_counts_as_inactive_not_running(self):
        s = self.session()
        f = self.fixture(s).launch().agent(A1, "find:bytes", "Find").agent(A2, "find:views", "Find")
        old = time.time() - 600
        os.utime(f.dir / f"agent-{A1}.jsonl", (old, old))
        ns = s.nodes()
        self.assertEqual((ns[A1].state, ns[A2].state), ("idle", "running"))
        self.assertIn("1 running", ns[RUN].note)
        self.assertIn("1 inactive", ns[RUN].note)

    def test_a_narrow_box_drops_footer_parts_not_letters(self):
        n = d.Node("x", "workflow", "t", "main", "done", 3240.0, prog=(2, 2, 0),
                   note="Critique 1/1 · 1 running · 385k tokens")
        full = n.sub("symbols")
        self.assertTrue(full.endswith("done 54m ago"))
        for room in (60, 45, 30, 20):
            out = n.sub("symbols", room=room)
            self.assertLessEqual(d.cell_len(out), room)
            self.assertTrue(out.endswith("done 54m ago"), out)            # the state and its age whole
        self.assertIn("385k tokens", n.sub("symbols", room=200))
        self.assertNotIn("385k tokens", n.sub("symbols", room=45))
        s = self.session()
        self.fixture(s).launch().agent(A1, "find", "Find").result(A1, "ok").end(agents=[(A1, "find", "Find")])
        ns = s.nodes()
        for theme in ("mono", "terminal", "phosphor"):
            s.dash.set_theme(theme)
            bottom = _render(s.dash.panel(ns, ns[RUN], 6), width=44, height=6).splitlines()[-1]
            self.assertRegex(bottom, r"done \d+s ago\s+\S+$")           # whole, then the corner

    def test_an_info_row_of_a_hidden_run_keeps_its_counts(self):
        s = self.session()
        self.fixture(s).launch().agent(A1, "find", "Find").result(A1, "ok").end(agents=[(A1, "find", "Find")])
        s.dash.active_only = True
        s.dash._ns = ns = s.nodes()
        self.assertNotIn(RUN, ns)
        row = next(r for r in s.dash.bg_rows(time.time()) if r[2] == RUN)
        self.assertIn("123k tokens", row[6])
        self.assertIn("Find 1/1", row[6])

    def test_a_short_details_pane_still_shows_an_output_line(self):
        s = self.session()
        self.fixture(s).launch().agent(A1, "find", "Find").result(A1, "ok").end(res="the newest line",
                                                                                agents=[(A1, "find", "Find")])
        s.dash._ns = s.nodes()
        s.dash.info = {"i": 0, "top": 0}
        out = _render(s.dash.info_details(RUN, 80, 8), width=80, height=8)
        self.assertIn("the newest line", out)

    def test_the_finished_agents_box_has_the_newest_reports_age(self):
        s = self.session()
        f = self.fixture(s).launch().agent(A1, "find", "Find").result(A1, "ok")
        old = time.time() - 300
        os.utime(f.dir / f"agent-{A1}.jsonl", (old, old))
        ns = s.nodes()
        s.dash.grid_boxes(ns)
        self.assertGreaterEqual(s.dash._boxes["finished"].age, 290)

    def test_plain_text_gives_a_runs_counts_not_its_results_last_line(self):
        from spyrig import export as x
        s = self.session()
        self.fixture(s).launch().agent(A1, "find", "Find").result(A1, "ok").end(res={"a": "b"}, agents=[(A1, "find", "Find")])
        s.dash._ns = ns = s.nodes()
        snap = x.snapshot(s.dash, ns) if hasattr(x, "snapshot") else None
        self.assertIsNotNone(snap)
        box = next(b for b in snap["boxes"] if b["id"] == RUN)
        self.assertIn("123k tokens", box["note"])
        line = x._box_text(box)
        self.assertNotIn("last:", line)
        self.assertIn("Find 1/1", line)


if __name__ == "__main__":
    unittest.main()
