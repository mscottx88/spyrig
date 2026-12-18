"""Transcript and Usage parsing stays exact while it gets faster. Each shortcut is checked against the plain way on the same bytes: request blobs
skipped vs parsed, Usage's line filters vs parsing every line, reading in blocks vs at once, a file read as it grows
vs in one go, the cached timestamp helpers vs datetime, json_line vs json.loads."""
import io, json, os, sys, tempfile, time, unittest, unittest.mock
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
import bench

T0 = 1796135400.0


def iso(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)) + f".{int(t * 1000) % 1000:03d}Z"


def note(tid, status=None, summary="", event=None):
    parts = [f"<task-id>{tid}</task-id>"]
    if status:
        parts.append(f"<status>{status}</status>")
    parts.append(f"<summary>{summary}</summary>")
    if event is not None:
        parts.append(f"<event>{event}</event>")
    return "<task-notification>\n" + "\n".join(parts) + "\n</task-notification>"


def edge_lines() -> list[bytes]:
    """Every kind of line the parsers treat specially, in one session, as Claude Code writes them (compact JSON,
    a leading "type" for the bookkeeping entries, parentUuid first for messages)."""
    rows, n = [], [0]

    def at(k=None):
        n[0] += 1
        return iso(T0 + (k if k is not None else n[0]))

    def msg(role, content, k=None, **extra):
        e = {"parentUuid": None, "isSidechain": False, "cwd": "/w/orders-api", "gitBranch": "feat/rate-limits",
             "type": role, "message": {"role": role, "content": content}, "timestamp": at(k), **extra}
        return e

    def asst(content, usage=None, k=None, mid=None, **extra):
        e = msg("assistant", content, k, **extra)
        e["message"]["model"] = "claude-opus-5-5"
        e["message"]["id"] = mid or f"msg_{n[0]}"
        e["message"]["usage"] = usage if usage is not None else {"input_tokens": 10, "cache_read_input_tokens": 1000 + n[0],
                                                                  "cache_creation_input_tokens": 50, "output_tokens": 20}
        return e

    def call(tid, name, **inp):
        return {"type": "tool_use", "id": tid, "name": name, "input": inp}

    def result(tid, text, err=False):
        return {"type": "tool_result", "tool_use_id": tid, "content": text, "is_error": err}

    add = lambda e: rows.append(e if isinstance(e, bytes) else json.dumps(e, separators=(",", ":")).encode())
    add({"type": "session-owner", "pid": 1})
    add({"type": "queue-operation", "operation": "enqueue", "timestamp": at(), "content": "also check **limits**"})
    add(msg("user", "Add rate limiting to `/orders`"))
    add({"type": "ai-title", "aiTitle": "  Rate   limiting\nfor orders "})
    add({"type": "custom-title", "customTitle": "Orders limiter"})
    add({"type": "summary", "summary": "Rate limiting work"})
    add(asst([{"type": "thinking", "thinking": "Plan the limiter"}, {"type": "text", "text": "I'll add a **token bucket**.\n```ts\nx\n```"}]))
    add(asst([call("u1", "Bash", command="npm run e2e > e2e.log 2>&1", description="Run e2e gate", run_in_background=True)]))
    add(msg("user", [result("u1", "Command running in background with ID: b1aaaaaaa. Output is being written to: /t/b1aaaaaaa.output. ok")]))
    add(asst([call("u2", "Bash", command="tsc", description="Typecheck")]))
    add(msg("user", [result("u2", "src/a.ts(1,1): error\nCommand did not complete within its 120s timeout and was moved to the background (ID: b2bbbbbbb). Output is being written to: /t/b2bbbbbbb.output.")]))
    add(asst([call("u3", "Bash", command="cat fixture.py", description="Read fixture")]))
    add(msg("user", [result("u3", '  "content": "Command running in background with ID: bx1. Output is being written to: /nowhere"')]))
    add(asst([call("u4", "Monitor", command="tail -f deploy.log", description="Watch deploy")]))
    add(msg("user", [result("u4", "Monitor started (task m1ccccccc, expires in 30m unless the source ends first).")]))
    add(asst([call("u5", "Edit", file_path="/w/orders-api/src/limiter.ts", old_string="a", new_string="b")], effort="high"))
    add(msg("user", [result("u5", "boom", err=True)]))
    add({"type": "api-request-blob", "message": {"role": "user", "content": "x" * 5000}})          # skipped (no task-id)
    add({"type": "api-request-blob", "message": {"role": "user", "content": note("m1ccccccc", event="deploy 40%")}})
    add({"type": "api-request-blob", "message": {"role": "user", "content": "<task-id>b9zzzzzzz</task-id><status>failed</status>"}})
    add({"type": "api-request", "timestamp": at(), "requestId": "r1"})
    add({"type": "attachment", "parentUuid": None, "timestamp": at(), "cwd": "/w/orders-api", "attachment": {"type": "file", "content": "usage is_error api_error"}})
    add(msg("user", note("b1aaaaaaa", "completed", "Run e2e gate finished")))
    add(msg("user", [{"type": "text", "text": note("a77", "completed", "agent " + d.PARKED)}]))
    add(msg("user", "<task-notification><task-id>m1ccccccc</task-id><event>[Monitor expired after 30m]</event></task-notification>"))
    add({"parentUuid": None, "type": "system", "subtype": "compact_boundary", "timestamp": at(),
         "compactMetadata": {"trigger": "auto", "preTokens": 180000, "postTokens": 30000}})
    add({"parentUuid": None, "type": "system", "subtype": "api_error", "timestamp": at(),
         "error": {"message": "Overloaded"}, "retryAttempt": 2, "maxRetries": 10})
    add(asst([{"type": "text", "text": "API Error: 529 overloaded"}], usage={"input_tokens": 0, "output_tokens": 0}, isApiErrorMessage=True))
    add(asst([call("u6", "TaskStop", task_id="b2bbbbbbb")]))
    add(msg("user", [result("u6", "Successfully stopped task: b2bbbbbbb (tsc)")]))
    add(asst([call("q1", d.ASK_TOOL, questions=[{"question": "Ship it?", "options": [{"label": "yes"}]}])]))
    add(asst([call("q2", d.ASK_TOOL, questions=[{"question": "Deploy?", "options": [{"label": "no"}]}])], mid="same-id"))
    add(asst([call("q2", d.ASK_TOOL, questions=[{"question": "Deploy?", "options": [{"label": "no"}]}])], mid="same-id"))   # logged twice
    add(msg("user", [result("q1", "yes")]))
    add(b'{"type":"user","message":{"role":"user","content":"broken')                              # bad JSON
    add(b"[1, 2]")                                                                                    # not an object
    add(b"")
    add(msg("user", [{"type": "text", "text": "Thé limiter — ✓ ünïcode"}]))
    add({"type": "file-history-delta", "timestamp": at()})
    add(asst([{"type": "text", "text": "Done: limiter ✓"}], usage={"input_tokens": 5, "cache_creation_input_tokens": 0,
             "cache_read_input_tokens": 2000, "output_tokens": 9, "cache_creation": {"ephemeral_1h_input_tokens": 0}}))
    return rows


def write(path: Path, rows: list[bytes], partial_tail: bytes = b"") -> None:
    path.write_bytes(b"\n".join(rows) + b"\n" + partial_tail)


def tfields(t: d.Transcript) -> dict:
    out = {k: v for k, v in vars(t).items() if k not in ("path", "buf", "by_tool_id", "offset", "skip_partial")}
    out["steps"] = [[str(x) for x in s] for s in t.steps]
    return out


def ufields(u: d.Usage) -> dict:
    return {k: v for k, v in vars(u).items() if k not in ("path", "buf", "offset", "behind")}


class EveryLine(d.Usage):
    """The oracle: Usage with no line filter, every complete line parsed."""
    def feed(self, chunk: bytes) -> None:
        lines = (self.buf + chunk).split(b"\n")
        self.buf = lines.pop()
        for raw in lines:
            i = raw.rfind(b'"timestamp"')
            if i >= 0 and (mt := d.TS_FIELD.match(raw, i)) and (t := d.epoch(mt.group(1).decode("ascii", "ignore"))):
                self.first_ts = t if self.first_ts is None else min(self.first_ts, t)
                self.last_ts = t if self.last_ts is None else max(self.last_ts, t)
            try:
                e = json.loads(raw)
            except ValueError:
                continue
            if isinstance(e, dict):
                self.entry(e)


def usage(cls, p: Path) -> d.Usage:
    u = cls(p)
    u.poll()
    while not u.caught_up:
        u.poll()
    return u


class Parsing(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = Path(self.tmp.name) / "s.jsonl"
        self.rows = edge_lines()
        write(self.p, self.rows)
        d._EPOCHS.clear()

    def read(self, **kw) -> d.Transcript:
        t = d.Transcript(self.p, **kw)
        t.poll()
        return t

    def test_the_edge_session_reads_as_expected(self):
        t = self.read()
        self.assertEqual(set(t.bg), {"b1aaaaaaa", "b2bbbbbbb", "m1ccccccc"})       # not the printed fixture's bx1
        self.assertEqual(t.bg["b2bbbbbbb"][1], "Typecheck")                         # moved to the background
        self.assertEqual(t.status.get("b1aaaaaaa"), "completed")
        self.assertEqual(t.status.get("b2bbbbbbb"), "killed")                       # TaskStop
        self.assertEqual(t.status.get("b9zzzzzzz"), "failed")                       # a blob's bare <task-id> notice
        self.assertEqual(t.status.get("a77"), "waiting")                            # parked
        self.assertEqual(t.status.get("m1ccccccc"), "completed")                    # monitor expired
        self.assertEqual([ev for _, ev in t.events["m1ccccccc"]], ["deploy 40%"])   # from a request blob
        self.assertEqual(t.title(), "Orders limiter")                               # custom title wins
        self.assertEqual(t.titles["ai-title"], "Rate limiting for orders")
        self.assertEqual(t.first_at, d.epoch(iso(T0 + 1)))
        self.assertEqual((t.cwd, t.branch), ("/w/orders-api", "feat/rate-limits"))
        self.assertEqual(t.asking["id"], "q2")                                      # q1 answered, q2 pending
        kinds = [s[1] for s in t.steps]
        for k in ("you", "say", "tool", "tool_error", "event", "error"):
            self.assertIn(k, kinds)
        self.assertEqual(sum(1 for s in t.steps if "Deploy?" in s[3]), 1)          # the call logged twice shows once
        self.assertEqual(t.first_prompt, "also check **limits**")

    def test_skipping_request_blobs_changes_nothing(self):
        for rows in (self.rows, [r for r in self.rows] * 3):
            write(self.p, rows)
            with unittest.mock.patch.object(d.Transcript, "skip_blobs", False):
                every = tfields(self.read())
            self.assertEqual(tfields(self.read()), every)

    def test_blocks_growth_and_partial_lines_read_the_same_as_one_poll(self):
        whole = tfields(self.read())
        data = self.p.read_bytes()
        for block in (7, 64, 1000, 10 ** 9):                  # READ_BLOCK boundaries anywhere, mid-line included
            with self.subTest(block=block), unittest.mock.patch.object(d, "READ_BLOCK", block):
                self.assertEqual(tfields(self.read()), whole)
                t = d.Transcript(self.p)                       # the file grows between polls, cut mid-line
                self.p.write_bytes(b"")
                for cut in range(0, len(data) + 1, 333):
                    self.p.write_bytes(data[:cut])
                    t.poll()
                self.p.write_bytes(data)
                t.poll()
                self.assertEqual(tfields(t), whole)

    def test_an_ended_sessions_tail_reads_the_same_in_blocks(self):
        for tail in (600, 4000, len(self.p.read_bytes()) - 1):
            with self.subTest(tail=tail):
                ref = tfields(self.read(tail_bytes=tail))
                with unittest.mock.patch.object(d, "READ_BLOCK", 50):
                    self.assertEqual(tfields(self.read(tail_bytes=tail)), ref)

    def test_steps_beyond_keep_are_trimmed_the_same_in_blocks(self):
        p = Path(self.tmp.name) / "big.jsonl"
        bench.synthetic_transcript(p, 0.6)
        ref = d.Transcript(p); ref.poll()
        self.assertGreater(ref.dropped, 0)
        with unittest.mock.patch.object(d, "READ_BLOCK", 4096):
            t = d.Transcript(p); t.poll()
        self.assertEqual(tfields(t), tfields(ref))

    def test_usage_filters_and_blocks_count_the_same_as_parsing_every_line(self):
        p2 = Path(self.tmp.name) / "syn.jsonl"
        bench.synthetic_transcript(p2, 0.3)
        for p in (self.p, p2):
            for block, chunk in ((10 ** 9, d.Usage.CHUNK), (97, 1000), (4096, 10 ** 9)):
                with self.subTest(file=p.name, block=block, chunk=chunk), \
                        unittest.mock.patch.object(d, "READ_BLOCK", block), unittest.mock.patch.object(d.Usage, "CHUNK", chunk):
                    self.assertEqual(ufields(usage(d.Usage, p)), ufields(usage(EveryLine, p)))
        u = usage(d.Usage, self.p)
        self.assertEqual([e[1] for e in u.errors], ["tool", "api", "api"])          # is_error true, api_error, API Error
        self.assertEqual(len(u.compactions), 1)
        self.assertIn("/w/orders-api/src/limiter.ts", u.files)
        self.assertEqual(u.effort, "high")

    def test_a_tool_error_is_counted_wherever_is_error_true_is_written(self):
        for spacing in ('"is_error":true', '"is_error": true', '"is_error" :  true'):
            line = ('{"parentUuid":null,"type":"user","timestamp":"2026-12-01T10:00:00.000Z","message":{"role":"user",'
                    '"content":[{"type":"tool_result","tool_use_id":"x","content":"boom",' + spacing + '}]}}')
            self.p.write_text(line + "\n")
            with self.subTest(spacing=spacing):
                self.assertEqual([e[1] for e in usage(d.Usage, self.p).errors], ["tool"])
        quoted = ('{"parentUuid":null,"type":"user","timestamp":"2026-12-01T10:00:00.000Z","message":{"role":"user",'
                  '"content":[{"type":"tool_result","tool_use_id":"x","content":"said \\"is_error\\":true","is_error":false}]}}')
        self.p.write_text(quoted + "\n")
        self.assertEqual(usage(d.Usage, self.p).errors, [])                         # a mention in text is not an error

    def test_time_helpers_match_datetime_in_every_time_zone(self):
        stamps = [iso(T0 + k * 3607.5) for k in range(30)] + ["2026-12-01T10:00:00Z", "2026-12-01T10:00:00+05:30",
                                                                "2026-12-01T10:00:00", "not a time", "2026-13-01T00:00:00Z", ""]
        old_tz = os.environ.get("TZ")
        try:
            for tz in ("UTC", "America/New_York", "Asia/Kolkata", "Australia/Lord_Howe"):
                os.environ["TZ"] = tz
                time.tzset()
                for s in stamps:
                    with self.subTest(tz=tz, stamp=s):
                        try:
                            want = datetime.fromisoformat(s.replace("Z", "+00:00"))
                        except ValueError:
                            want = None
                        self.assertEqual(d.epoch(s), want.timestamp() if want else None)
                        self.assertEqual(d.epoch(s), want.timestamp() if want else None)          # cached: the same
                        self.assertEqual(d.local_hms(s), want.astimezone().strftime("%H:%M:%S") if want else "")
        finally:
            if old_tz is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = old_tz
            time.tzset()
        self.assertIsNone(d.epoch(None)); self.assertIsNone(d.epoch(12))
        with self.assertRaises(AttributeError):                                     # as before: fails the entry
            d.local_hms(12)

    def test_json_line_reads_exactly_what_json_loads_reads(self):
        for raw in (b'{"a":1}', b'[1,2]', b'{"t":"\xc3\xa9\xe2\x9c\x93"}', b'\xef\xbb\xbf{"a":1}', b'{"a":"\xff"}',
                    b'"str"', b'  {"a":1}', b'{', b'', '{"a":1}'.encode("utf-16"), b'{\x00"', b'{"s":"\\ud83d"}'):
            with self.subTest(raw=raw):
                try:
                    want = ("ok", json.loads(raw))
                except ValueError as e:
                    want = ("err", type(e))
                try:
                    got = ("ok", d.json_line(raw))
                except ValueError as e:
                    got = ("err", type(e))
                self.assertEqual(got[0], want[0])
                if got[0] == "ok":
                    self.assertEqual(got[1], want[1])


class OnceSnapshot(unittest.TestCase):
    def test_reading_the_transcripts_is_the_gap_between_the_two_cpu_samples(self):
        """--once took its first CPU sample just before drawing and slept 0.2 s for the second; main() now takes it
        before the transcripts are read, so a snapshot sleeps only when that took no measurable time."""
        with tempfile.TemporaryDirectory() as t:
            proc = Path(t)
            (proc / "loadavg").write_text("0.5 0.4 0.3 1/100 42\n")
            (proc / "meminfo").write_text("MemTotal: 1000 kB\nMemAvailable: 500 kB\n")
            (proc / "stat").write_text("cpu  100 0 100 800 0 0 0 0\nbtime 1\n")
            st = d.SysStats(proc=proc)
            st.sample()                                                             # main(): before the first draw
            (proc / "stat").write_text("cpu  150 0 150 900 0 0 0 0\nbtime 1\n")      # the read took a while
            from test_dashboard import _settings_dash
            dash = _settings_dash(once=True, system="header")
            dash.sys = st
            with unittest.mock.patch.object(d.time, "sleep", side_effect=AssertionError("slept")):
                dash.sample_system({})
            self.assertAlmostEqual(dash.sys.cpu, 50.0)

    def test_main_takes_the_first_sample_before_the_first_draw(self):
        src = (Path(d.__file__).parent / "spyrig" / "main.py").read_text()   # main() is the app's (split plan §3.5)
        at = src.index("    d = Dashboard(a)\n", src.index("def main("))
        self.assertIn("d.sys.sample()", src[at:at + 600])


if __name__ == "__main__":
    unittest.main()
