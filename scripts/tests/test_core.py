"""Core fixes: the key decoder, Claude Code's own paths, the test-lock scan, per-refresh caching, and e / y."""
import base64, io, json, os, re, subprocess, sys, tempfile, threading, time, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
import spyrig_hook as hook
from spyrig import statusline
from test_attention import AID, SID, SessionCase, _render

ROOT = HERE.parent


class Decoder(unittest.TestCase):
    def feed(self, *chunks: bytes) -> list[str]:
        dec, out = d.KeyDecoder(), []
        for c in chunks:
            out += dec.feed(c)
        return out + dec.flush()

    def test_several_keys_in_one_read_all_count_in_order(self):
        self.assertEqual(self.feed(b"\x1b[A\x1b[A\x1b[A"), ["up", "up", "up"])        # a held arrow
        self.assertEqual(self.feed(b"jj"), ["down", "down"])                             # fast typing
        self.assertEqual(self.feed(b"j\x1b[Bk\tq"), ["down", "down", "up", "next", "q"])
        self.assertEqual(self.feed(b"\t\t"), ["next", "next"])                           # a fast double Tab: two steps
        self.assertEqual(self.feed(b"\x1b[5~\x1b[6~\x1b[Z\r"), ["pgup", "pgdn", "prev", "enter"])

    def test_an_escape_sequence_split_across_reads_is_held_until_it_ends(self):
        for cut in range(1, 4):
            with self.subTest(cut=cut):
                seq = b"\x1b[5~"
                self.assertEqual(self.feed(seq[:cut], seq[cut:]), ["pgup"])
        dec = d.KeyDecoder()
        self.assertEqual(dec.feed(b"j\x1b["), ["down"])
        self.assertTrue(dec.pending)                                   # waiting for the rest
        self.assertEqual(dec.feed(b"A"), ["up"])
        self.assertFalse(dec.pending)

    def test_a_lone_escape_is_esc_and_esc_before_a_key_is_both(self):
        dec = d.KeyDecoder()
        self.assertEqual(dec.feed(b"\x1b"), [])
        self.assertEqual(dec.flush(), ["esc"])
        self.assertEqual(self.feed(b"\x1bq"), ["alt_q"])                  # in one read: Alt+letter (the menu bar's)
        self.assertEqual(self.feed(b"\x1b1"), ["esc", "1"])
        self.assertEqual(self.feed(b"\x1b[21~"), ["f10"])
        self.assertEqual(self.feed(b"\x1b\x1b"), ["esc", "esc"])

    def test_unknown_or_unfinished_sequences_are_dropped(self):
        self.assertEqual(self.feed(b"\x1b[199~x"), ["x"])                  # unknown CSI: dropped, the key after kept
        self.assertEqual(self.feed(b"\x1b[1;"), [])                         # cut off for good: nothing, never "1"
        self.assertEqual(self.feed(b"\x1b[\x01j"), ["esc", "\x01", "down"])   # not a sequence after all

    def test_application_mode_arrows_home_end_and_utf8(self):
        self.assertEqual(self.feed(b"\x1bOA\x1bOB\x1bOH\x1bOF"), ["up", "down", "home", "end"])
        self.assertEqual(self.feed(b"\x1b[H\x1b[F\x1b[1~\x1b[4~"), ["home", "end", "home", "end"])
        e = "é".encode()
        self.assertEqual(self.feed(e[:1], e[1:] + b"j"), ["é", "down"])     # a character cut between reads
        self.assertEqual(self.feed(b"\x80\xc3j"), ["down"])                  # broken UTF-8 is dropped

    def test_g_stays_the_gauge_key_and_less_than_jumps_to_the_first(self):
        self.assertEqual(self.feed(b"g<G"), ["g", "home", "end"])



class Paste(unittest.TestCase):
    """A bracketed paste is never keys."""
    S, E = d.PASTE_START, d.PASTE_END

    def test_a_paste_is_not_keys(self):
        dec = d.KeyDecoder()
        self.assertEqual(dec.feed(self.S + b"cd /srv/x && q\r" + self.E + b"j"), ["down"])   # no search, no quit
        self.assertEqual(dec.flush(), [])

    def test_a_paste_types_into_an_open_search_as_one_line(self):
        dec = d.KeyDecoder()
        got = dec.feed(self.S + b"fix /tmp\r\nnext\tline\x07" + self.E, typing=True)
        self.assertEqual(got, ["fix /tmp next line"])
        self.assertIsInstance(got[0], d.Typed)
        self.assertEqual(dec.feed(self.S + b" \r\n " + self.E, typing=True), [])      # only blanks: nothing typed

    def test_a_paste_cut_anywhere_across_reads_is_still_one_paste(self):
        raw = self.S + "a/b é q".encode() + self.E + b"k"
        for cut in range(1, len(raw)):
            for typing in (False, True):
                with self.subTest(cut=cut, typing=typing):
                    dec = d.KeyDecoder()
                    out = dec.feed(raw[:cut], typing)
                    if cut >= len(self.S):      # a pause, once the paste began (inside the marker the bytes come at once)
                        out += dec.flush()
                    out += dec.feed(raw[cut:], typing) + dec.flush()
                    self.assertEqual(out, ["a/b é q", "k"] if typing else ["up"])   # k after it: typed, or a move

    def test_a_pause_inside_a_paste_does_not_end_it_but_a_paste_that_never_ends_gives_the_keys_back(self):
        dec = d.KeyDecoder()
        self.assertEqual(dec.feed(self.S + b"/abc"), [])
        self.assertEqual(dec.flush(), [])                      # a pause: still the paste
        self.assertEqual(dec.feed(b"/def" + self.E), [])
        self.assertEqual(dec.feed(self.S + b"/x"), [])
        dec.paste_at -= d.PASTE_STALE + 0.1                    # its end never came
        self.assertEqual(dec.feed(b"j"), ["down"])
        self.assertIsNone(dec.paste)

    def test_a_long_paste_is_cut_to_the_limit(self):
        dec = d.KeyDecoder()
        got = dec.feed(self.S + b"x" * (d.PASTE_MAX * 10) + self.E, typing=True)
        self.assertEqual(got, ["x" * d.PASTE_MAX])

    def test_the_screen_turns_bracketed_paste_on_and_off_with_focus_reporting(self):
        self.assertIn("\x1b[?2004h", d.Screen.FOCUS_ON)
        self.assertIn("\x1b[?2004l", d.Screen.FOCUS_OFF)

class Reader(unittest.TestCase):
    """The real key reader on a pseudo-terminal."""

    def setUp(self):
        master, slave = os.openpty()
        self.master = master
        self.stdin = os.fdopen(slave, "r")
        self.addCleanup(self.stdin.close)
        self.addCleanup(os.close, master)
        p = unittest.mock.patch.object(sys, "stdin", self.stdin)
        p.start(); self.addCleanup(p.stop)

    def keys(self, read, n):
        return [read(1.0) for _ in range(n)]

    def test_a_burst_in_one_read_comes_out_key_by_key(self):
        with d.keys() as read:
            os.write(self.master, b"\x1b[A\x1b[Bjj<")
            self.assertEqual(self.keys(read, 5), ["up", "down", "down", "down", "home"])
            self.assertIsNone(read(0.05))

    def test_a_sequence_cut_between_reads_and_a_lone_escape(self):
        with d.keys() as read:
            os.write(self.master, b"\x1b[")
            threading.Timer(0.01, os.write, (self.master, b"A")).start()
            self.assertEqual(read(1.0), "up")
            os.write(self.master, b"\x1b")
            t0 = time.monotonic()
            self.assertEqual(read(1.0), "esc")
            self.assertGreaterEqual(time.monotonic() - t0, d.ESC_WAIT * 0.9)   # it waited for a sequence first


class HelpMatchesBindings(unittest.TestCase):
    def test_help_gives_g_the_gauge_only_and_home_or_less_than_the_first_item(self):
        rows = [(k, what) for _, rs in d.HELP for k, what in rs]
        for k, what in rows:
            if "first" in what and "process" in what:
                self.assertNotRegex(k, r"(^|\s)g(\s|$)", "g is the gauge key, not first process")
                self.assertIn("<", k); self.assertIn("Home", k)
        self.assertTrue(any(k == "g" and "gauge" in what for k, what in rows))
        self.assertEqual(d.KEYS[b"<"], "home")
        self.assertNotIn(b"g", d.KEYS)

    def test_less_than_selects_the_first_process_and_g_cycles_the_gauge(self):
        dash = d.Dashboard.__new__(d.Dashboard)
        dash.help, dash.settings, dash.info, dash.picker, dash.gauge_at = False, None, None, None, "top"
        dash.remember = lambda: None
        dash.order, dash.sel = ["main", "a", "b"], "b"
        dash.key(d.KEYS[b"<"])
        self.assertEqual(dash.sel, "main")
        dash.key("g")
        self.assertEqual((dash.sel, dash.gauge_at), ("main", "bottom"))

    def test_e_and_y_are_in_the_help_keys_row_and_skill(self):
        keys = dict(r for _, rows in d.HELP for r in rows)
        self.assertIn("VS Code", keys["e"]); self.assertIn("copy", keys["y"])
        self.assertIn("e/y show/copy", d.keys_line("symbols"))
        skill = (ROOT / "skills" / "dashboard" / "SKILL.md").read_text()
        for want in ("`e`", "`y`", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_TMPDIR", "SPYRIG_TEST_LOCK", "SPYRIG_AGENT", "`<`"):
            self.assertIn(want, skill)
        readme = (ROOT / "README.md").read_text()
        for want in ("CLAUDE_CONFIG_DIR", "SPYRIG_TEST_LOCK", "SPYRIG_AGENT"):
            self.assertIn(want, readme)


class Paths(unittest.TestCase):
    def env(self, **kw):
        clean = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CONFIG_DIR", "CLAUDE_CODE_TMPDIR", "TMPDIR",
                                                                   "SPYRIG_EVENTS", "SPYRIG_RATE", "SPYRIG_CONTEXT",
                                                                   d.CLAUDE_SETTINGS_ENV)}
        clean.update(kw)
        return unittest.mock.patch.dict(os.environ, clean, clear=True)

    def test_config_dir_is_honoured_everywhere_the_dashboard_reads(self):
        with tempfile.TemporaryDirectory() as t, self.env(HOME=str(Path(t) / "home"), CLAUDE_CONFIG_DIR=str(Path(t) / "cfg")):
            cfg = Path(t) / "cfg"
            self.assertEqual(d.claude_dir(), cfg)
            self.assertEqual(d.dash_dir(), cfg / "agent-dashboard")
            self.assertEqual(d.events_dir(), cfg / "agent-dashboard/events")
            self.assertEqual(d.rate_file(), cfg / "agent-dashboard/rate-limits.json")
            self.assertEqual(d.context_file("s"), cfg / "agent-dashboard/context/s.json")
            self.assertEqual(d.claude_settings_files()[0], cfg / "settings.json")
            self.assertEqual(d.transcript_of(Path("/tmp/claude-1/proj/sid")), cfg / "projects/proj/sid.jsonl")
            self.assertEqual(Path(hook.events_dir()), cfg / "agent-dashboard/events")
            self.assertEqual(Path(statusline.base_dir()), cfg / "agent-dashboard")
        with tempfile.TemporaryDirectory() as t, self.env(HOME=t):
            self.assertEqual(d.claude_dir(), Path(t) / ".claude")             # unset: ~/.claude as before
            self.assertEqual(Path(hook.events_dir()), Path(t) / ".claude/agent-dashboard/events")

    def test_prefs_follow_the_config_dir(self):
        with tempfile.TemporaryDirectory() as t:
            env = {k: v for k, v in os.environ.items() if k != "SPYRIG_PREFS"}
            env.update(CLAUDE_CONFIG_DIR=t, PYTHONPATH=str(HERE))
            out = subprocess.run([sys.executable, "-c", "import dashboard; print(dashboard.PREFS)"], env=env,
                                 capture_output=True, text=True, timeout=30).stdout.strip()
            self.assertEqual(out, str(Path(t) / "agent-dashboard/prefs.json"))

    def test_the_hook_writes_under_the_config_dir(self):
        with tempfile.TemporaryDirectory() as t:
            env = {k: v for k, v in os.environ.items() if k != "SPYRIG_EVENTS"}
            env["CLAUDE_CONFIG_DIR"] = t
            subprocess.run([sys.executable, str(HERE / "spyrig_hook.py")], env=env, timeout=20,
                           input=json.dumps({"session_id": SID, "hook_event_name": "Stop"}).encode())
            self.assertTrue((Path(t) / "agent-dashboard/events" / f"{SID}.jsonl").is_file())

    def test_temp_roots(self):
        uid = os.getuid()
        with self.env():
            self.assertEqual(d.claude_tmp_roots(), [Path(f"/tmp/claude-{uid}")])
        with self.env(TMPDIR="/var/tmp/me"):
            self.assertEqual(d.claude_tmp_roots(), [Path(f"/tmp/claude-{uid}"), Path(f"/var/tmp/me/claude-{uid}")])
        with self.env(TMPDIR="/tmp/"):
            self.assertEqual(d.claude_tmp_roots(), [Path(f"/tmp/claude-{uid}")])
        with self.env(TMPDIR="/var/tmp/me", CLAUDE_CODE_TMPDIR="/scratch"):
            self.assertEqual(d.claude_tmp_roots(), [Path(f"/scratch/claude-{uid}")])

    def test_sessions_are_found_under_the_temp_and_config_overrides(self):
        uid = os.getuid()
        with tempfile.TemporaryDirectory() as t, \
                self.env(HOME=str(Path(t) / "home"), CLAUDE_CONFIG_DIR=str(Path(t) / "cfg"), CLAUDE_CODE_TMPDIR=str(Path(t) / "tmp")):
            live = Path(t) / f"tmp/claude-{uid}/proj/{SID}"
            (live / "tasks").mkdir(parents=True)
            ended = "22222222-3333-4444-5555-666666666666"
            tr = Path(t) / "cfg/projects/proj" / f"{ended}.jsonl"
            tr.parent.mkdir(parents=True); tr.write_text("")
            (Path(t) / f"cfg/projects/proj/{SID}.jsonl").write_text("")
            found = d.sessions()
            self.assertEqual(set(found), {live, Path(t) / f"tmp/claude-{uid}/proj/{ended}"})
            with unittest.mock.patch.object(d, "live_session_ids", return_value={SID}):
                self.assertEqual(d.find_session(), live / "tasks")

    def test_idle_sessions_neither_open_the_picker_nor_win_the_default(self):
        """two chat tabs idle for 15 h kept a process each, so spyrig opened the session picker
        although only one session was working. Only working, asking or waiting sessions count."""
        uid = os.getuid()
        busy_id, idle_ids = SID, ["22222222-3333-4444-5555-666666666666", "33333333-4444-5555-6666-777777777777"]
        with tempfile.TemporaryDirectory() as t, \
                self.env(HOME=str(Path(t) / "home"), CLAUDE_CONFIG_DIR=str(Path(t) / "cfg"), CLAUDE_CODE_TMPDIR=str(Path(t) / "tmp")):
            root = Path(t) / f"tmp/claude-{uid}/other-proj"
            for sid in (busy_id, *idle_ids):
                (root / sid / "tasks").mkdir(parents=True)
            states = {busy_id: "active", idle_ids[0]: "idle", idle_ids[1]: "idle"}
            live = set(states)
            with unittest.mock.patch.object(d, "live_session_ids", return_value=live), \
                    unittest.mock.patch.object(d, "session_state", side_effect=lambda s, *_: states[s.name]), \
                    unittest.mock.patch.object(d, "last_activity", side_effect=lambda s: 0 if s.name == busy_id else 9):
                alive = [s for s in d.sessions() if s.name in live]
                self.assertEqual([s.name for s in d.busy_sessions(alive, live)], [busy_id])
                self.assertEqual(d.find_session(), root / busy_id / "tasks")   # despite the idle ones sorting first
                states[idle_ids[0]] = "input"   # a second session waiting on you: now there is a choice to make
                self.assertEqual(len(d.busy_sessions(alive, live)), 2)

    def test_a_session_under_tmpdir_is_found_when_claude_code_tmpdir_is_unset(self):
        uid = os.getuid()
        with tempfile.TemporaryDirectory() as t, self.env(HOME=str(Path(t) / "home"), TMPDIR=str(Path(t) / "tmp")):
            live = Path(t) / f"tmp/claude-{uid}/proj/{SID}"
            (live / "tasks").mkdir(parents=True)
            tr = Path(t) / "home/.claude/projects/proj" / f"{SID}.jsonl"
            tr.parent.mkdir(parents=True); tr.write_text("")
            with unittest.mock.patch.object(d, "claude_tmp_roots", return_value=[Path(t) / "nowhere", Path(t) / f"tmp/claude-{uid}"]):
                self.assertEqual(d.sessions(), [live])                  # the transcript maps onto the live folder


class TestLockNames(unittest.TestCase):
    def test_the_lock_file_from_the_environment_else_the_default(self):
        with unittest.mock.patch.dict(os.environ, {"SPYRIG_TEST_LOCK": "/x/new.lock"}):
            self.assertEqual(d.test_lock_file(), Path("/x/new.lock"))
        with unittest.mock.patch.dict(os.environ, {}):
            os.environ.pop("SPYRIG_TEST_LOCK", None)
            self.assertEqual(d.test_lock_file(), Path("/tmp/spyrig-tests.lock"))

    def test_agent_name_from_the_environment(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            (p / "environ").write_bytes(b"A=1\0SPYRIG_AGENT=new\0")
            self.assertEqual(d.agent_env(p), "new")
            (p / "environ").write_bytes(b"A=1\0")
            self.assertEqual(d.agent_env(p), "")
            (p / "environ").write_bytes(b"SPYRIG_AGENT=w\xffb\0")
            self.assertEqual(d.agent_env(p), "w�b")
            (p / "environ").unlink()
            self.assertEqual(d.agent_env(p), "")


def fake_lock_proc(root: Path) -> Path:
    """A /proc with a holder, a waiter (its child is `flock`), an undecodable one, another program, and a pid that
    vanished (no cmdline)."""
    proc = root / "proc"
    (proc).mkdir()
    (proc / "stat").write_text("cpu 1 2 3 4\nbtime 1000\n")

    def pid(n, argv: bytes, env=b"", kids=(), comm="bash"):
        p = proc / str(n)
        (p / "task" / str(n)).mkdir(parents=True)
        (p / "cmdline").write_bytes(argv)
        (p / "environ").write_bytes(env)
        (p / "comm").write_text(comm + "\n")
        (p / "stat").write_text(f"{n} (bash) S " + " ".join(["0"] * 18) + " 100 0\n")   # field 22: start time
        (p / "task" / str(n) / "children").write_text(" ".join(map(str, kids)))
        (p / "cwd").symlink_to(root)
    pid(10, b"bash\0/h/test-lock.sh\0heavy\0pnpm\0run\0test:all\0", b"SPYRIG_AGENT=orch\0")
    pid(11, b"/h/test-lock.sh\0light\0vitest\0", b"SPYRIG_AGENT=api\0", kids=(12,))
    pid(12, b"flock\0-s\09\0", comm="flock")
    pid(13, b"bash\0/h/test-lock.sh\0l\xffght\0caf\xe9\0", b"SPYRIG_AGENT=x\xfe\0")
    pid(14, b"python3\0serve.py\0")
    (proc / "15").mkdir()
    return proc


class LockScan(unittest.TestCase):
    def test_holders_waiters_and_undecodable_bytes(self):
        with tempfile.TemporaryDirectory() as t:
            rows = {r[1]: r for r in d.scan_test_lock(fake_lock_proc(Path(t)))}
        self.assertEqual(set(rows), {"orch", "api", "x�"})
        self.assertEqual((rows["orch"][0], rows["orch"][2]), ("heavy", "pnpm run test:all"))
        self.assertFalse(rows["orch"][4])                       # no flock child: it holds the lock
        self.assertTrue(rows["api"][4])                         # blocked in flock: it waits
        self.assertEqual(rows["x�"][0], "l�ght")      # replaced, never a UnicodeDecodeError
        self.assertEqual(rows["x�"][2], "caf�")
        self.assertIsNotNone(rows["orch"][3])                   # age from the fake start time


class PerRefreshCache(SessionCase):
    def test_the_lock_scan_runs_once_per_refresh_not_per_redraw(self):
        s = self.session()
        with tempfile.TemporaryDirectory() as t:
            (lock := Path(t) / "tests.lock").write_text("")
            calls = []
            with unittest.mock.patch.dict(os.environ, {"SPYRIG_TEST_LOCK": str(lock)}), \
                    unittest.mock.patch.object(d, "scan_test_lock", lambda: calls.append(1) or [("light", "web", "tsc", 5.0, True)]):
                frame = _render(s.dash.render(140, 30, fresh=True), 140, 30)
                self.assertIn("waiting 1", frame)
                for k in ("down", "up", "t", "i", "esc", "v", "v"):   # key presses and blink frames redraw from the data
                    s.dash.key(k)
                    s.dash.render(140, 30, fresh=False)
                self.assertEqual(len(calls), 1)
                s.dash.render(140, 30, fresh=True)                 # the next data refresh scans again
                self.assertEqual(len(calls), 2)
                lock.unlink()                                       # the file goes: no row, without waiting for a scan
                s.dash.render(140, 30, fresh=True)
                self.assertIsNone(s.dash.lock_line())
                self.assertEqual(len(calls), 2)

    def test_the_lock_holders_command_fills_the_header_and_ends_in_an_ellipsis(self):
        # owner screenshot: `bash -c echo "HEAD $(git rev-parse --sho` was cut at 40 characters mid-word
        s = self.session()
        long = 'bash -c echo "HEAD $(git rev-parse --short HEAD)" && pnpm run test:all --workers 7 --reporter line'
        with tempfile.TemporaryDirectory() as t:
            (lock := Path(t) / "tests.lock").write_text("")
            with unittest.mock.patch.dict(os.environ, {"SPYRIG_TEST_LOCK": str(lock)}):
                with unittest.mock.patch.object(d, "scan_test_lock", lambda: [("heavy", "orch", long, 5.0, False)]):
                    self.assertIn(long, s.dash.lock_line().plain)          # one holder: the whole command
                    frame = _render(s.dash.render(80, 30, fresh=True), 80, 30)
                    row = next(l for l in frame.splitlines() if "test lock" in l)
                    self.assertIn("…", row)                              # the header's width cuts it, marked
                    self.assertIn("rev-parse --short", _render(s.dash.render(160, 30, fresh=True), 160, 30))
                two = [("shared", "web", long, 5.0, False), ("shared", "api", long, 5.0, False)]
                with unittest.mock.patch.object(d, "scan_test_lock", lambda: two):
                    s.dash.render(160, 30, fresh=True)
                    self.assertEqual(s.dash.lock_line().plain.count("…"), 2)  # several: a share each, marked

    def test_the_session_list_previews_live_keeps_on_enter_and_goes_back_on_esc(self):
        """(chose a live preview)."""
        s = self.session()
        s.nodes()
        here, other = s.tasks, Path("/tmp/other/tasks")
        loaded = []

        def load(dash, tasks):
            loaded.append(tasks)
            dash.tasks, dash.sel = tasks, "main"
        rows = [dict(tasks=here, id="here0000", project="p", state="active", ago="1m", agents=0),
                dict(tasks=other, id="other000", project="p", state="idle", ago="2m", agents=0)]
        with unittest.mock.patch.object(d.Dashboard, "load", load):
            s.dash.sidebar, s.dash.sel = True, "b2"
            s.dash.picker = dict(rows=rows, i=0, origin=here, back=(True, "b2"))
            s.dash.key("down")
            self.assertEqual((s.dash.tasks, loaded), (other, [other]))   # the dashboard behind shows it at once
            self.assertIsNotNone(s.dash.picker)
            s.dash.key("esc")
            self.assertIsNone(s.dash.picker)
            self.assertEqual((s.dash.tasks, s.dash.sidebar, s.dash.sel), (here, True, "b2"))   # back, as it was
            s.dash.picker = dict(rows=rows, i=0, origin=here, back=(True, "b2"))
            s.dash.key("down"); s.dash.key("enter")
            self.assertIsNone(s.dash.picker)
            self.assertEqual((s.dash.tasks, s.dash.last_session), (other, here))   # kept; ` goes back
            self.assertEqual(loaded, [other, here, other])


    def test_the_session_list_shows_every_row_it_has_room_for(self):
        """Found by track F: the list drew two rows fewer than its height held (three sessions showed as one)."""
        s = self.session()
        s.nodes()
        rows = [dict(tasks=s.tasks, id=f"sess{n}abc", project="proj", state="idle", ago="1m", agents=0) for n in range(3)]
        s.dash.picker = {"rows": rows, "i": 0}
        frame = _render(s.dash.picker_view(d.Text(""), 40, 120), 120, 40)
        for r in rows:
            self.assertIn(r["id"], frame)                            # every session is listed
        many = [dict(r, id=f"row{n:02d}xyz") for n, r in enumerate(rows * 10)]
        s.dash.picker = {"rows": many, "i": 0}
        list_h = min(len(many) + 3, max(5, 40 // 3))
        shown = [r["id"] for r in many if r["id"] in _render(s.dash.picker_view(d.Text(""), 40, 120), 120, 40)]
        self.assertEqual(len(shown), list_h - 3)                     # the borders and the header row, nothing else


class ActOnSelection(SessionCase):
    def setUp(self):
        self.s = self.session()
        self.s.nodes()
        self.out = io.StringIO()
        for p in (unittest.mock.patch.object(sys, "__stdout__", self.out),
                  unittest.mock.patch.object(d, "is_wsl", return_value=False)):
            p.start(); self.addCleanup(p.stop)

    def copied(self) -> str:
        m = re.findall(r"\x1b\]52;c;([A-Za-z0-9+/=]*)\x07", self.out.getvalue())
        return base64.b64decode(m[-1]).decode() if m else ""

    def test_y_copies_the_resume_command_and_flashes(self):
        s = self.s
        s.dash.sel = "main"
        s.dash.key("y")
        self.assertEqual(self.copied(), f"claude --resume {SID}")
        frame = _render(s.dash.render(160, 30, fresh=False), 160, 30)
        self.assertIn(f"copied: claude --resume {SID}", frame)
        self.assertIsNotNone(s.dash.flash_left())
        s.dash._flash = ("x", time.time() - 1)                      # expired: gone from the frame
        self.assertIsNone(s.dash.flash_left())
        self.assertNotIn("copied:", _render(s.dash.render(160, 30, fresh=False), 160, 30))

    def test_y_adds_the_folder_when_the_transcript_names_it(self):
        s = self.s
        s.write(s.main, {"type": "assistant", "cwd": "/w/my proj", "timestamp": "2026-11-26T20:00:00.000Z",
                         "message": {"role": "assistant", "model": "claude-opus-5-5", "content": [{"type": "text", "text": "hi"}],
                                     "usage": {"input_tokens": 1, "output_tokens": 1}}})
        s.nodes()
        s.dash.sel = "main"
        s.dash.key("y")
        self.assertEqual(self.copied(), f"cd '/w/my proj' && claude --resume {SID}")

    def test_e_shows_it_here_and_E_there_opens_vs_code_or_shows_the_path(self):

        s = self.s
        for view in ("grid", "tree", "zoom"):
            with self.subTest(view=view), \
                    unittest.mock.patch.object(d.shutil, "which", return_value="/usr/bin/code"), \
                    unittest.mock.patch.object(d.subprocess, "Popen") as popen:
                s.dash.sidebar, s.dash.sel = view == "tree", AID
                if view == "zoom":                                  # zoom: its process window (redesign phase 2)
                    s.dash._ns = s.dash._ns or s.dash.nodes()
                    self.assertIsNotNone(s.dash.open_proc(AID))
                self.assertTrue(s.dash.key("e"))
                self.assertFalse(popen.called)                      # e shows it here
                self.assertEqual(s.dash.overlay_name(), "viewer")
                self.assertEqual(s.dash.viewer["fv"].path, s.agent)
                self.assertEqual(s.dash.sidebar, view == "tree")
                self.assertEqual(bool(s.dash.proc_windows()), view == "zoom")   # it never closes the window
                s.dash.key("E")                                     # E there opens it in VS Code
                self.assertEqual(popen.call_args.args[0], ["/usr/bin/code", "-g", str(s.agent)])
                self.assertIn("opened in VS Code", s.dash.flash_text())
                s.dash.key("esc")
                self.assertIsNone(s.dash.overlay_name())
        with unittest.mock.patch.object(d.shutil, "which", return_value=None):
            s.dash.key("e"); s.dash.key("E")
        self.assertEqual(s.dash.flash_text(), f"no `code` on PATH: {s.agent}")

    def test_y_on_agents_commands_monitors_and_the_finished_box(self):
        s = self.s
        s.dash.sidebar, s.dash.sel = True, AID
        s.dash.key("y")
        self.assertEqual(self.copied(), str(s.agent))
        log = s.root / "gate.log"; log.write_text("x\n")
        out = s.tasks / "bgate01.output"; out.write_text("")
        s.dash.main.bg["bgate01"] = ("Bash", "gate", f"pnpm test > {log} 2>&1")
        s.dash.main.bg["bquiet01"] = ("Bash", "quiet", "sleep 9")
        s.dash.agents[AID].bg["mwatch01"] = ("Monitor", "watch", "tail -f x")
        for sel, want in (("bgate01", log), ("bquiet01", s.tasks / "bquiet01.output"), ("mwatch01", s.agent)):
            s.dash.sel = sel
            self.assertEqual(s.dash.selection_target()[0], want, sel)
        s.dash.sel = "bgate01"; s.dash.key("y")
        self.assertEqual(self.copied(), str(log))
        s.dash.sel, before = "finished", self.out.getvalue()
        s.dash.key("y"); s.dash.key("e")
        self.assertEqual(self.out.getvalue(), before)
        self.assertEqual(s.dash.flash_text(), "nothing to show here")

    def test_wsl_also_copies_through_clip_exe(self):
        with unittest.mock.patch.object(d, "is_wsl", return_value=True), \
                unittest.mock.patch.object(d.shutil, "which", return_value="/mnt/c/WINDOWS/system32/clip.exe"), \
                unittest.mock.patch.object(d.subprocess, "run") as run:
            d.copy_to_clipboard("claude --resume é")
        self.assertEqual(run.call_args.args[0], ["/mnt/c/WINDOWS/system32/clip.exe"])
        self.assertEqual(run.call_args.kwargs["input"].decode("utf-16-le"), "﻿claude --resume é")
        self.assertEqual(self.copied(), "claude --resume é")         # and OSC 52 for the terminal


if __name__ == "__main__":
    unittest.main()
