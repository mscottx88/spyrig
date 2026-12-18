"""Accessibility and readability: theme contrast (WCAG), the text output modes (--plain, --announce, --json),
the header (project and session title) and the per-screen keys row."""
import argparse, io, json, os, re, subprocess, sys, tempfile, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(Path(__file__).resolve().parent))   # the shared fixtures below
import dashboard as d
from spyrig import export as x
from rich.cells import cell_len
from rich.style import Style
from test_attention import Session, msg, tool_use, ev, PERM, SID, AID
from test_icons import _frame_dash, _render

os.environ[d.CLAUDE_SETTINGS_ENV] = ""
os.environ[d.CONTEXT_DIR_ENV] = os.path.join(tempfile.gettempdir(), "spyrig-tests-no-context")


# ---------- contrast ----------
def luminance(rgb) -> float:
    ch = [v / 255 for v in rgb]
    ch = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in ch]
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]


def ratio(a, b) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def pair(style: str, bg: str):
    """(text colour, background) of a theme role as drawn: `X on Y` draws on its own background; reverse video
    swaps the two, which leaves the ratio as it is."""
    st = Style.parse(style)
    fg = st.color.get_truecolor() if st.color is not None else None
    back = st.bgcolor.get_truecolor() if st.bgcolor is not None else Style.parse(bg).color.get_truecolor()
    return fg, back


TEXT_ROLES = ("fg", "dim", "done", "warn", "fail", "title", "code")   # text (badges use fg, dim, warn, fail, done)
STATE_ROLES = ("main", "agent", "cmd", "wait")   # borders, and the state words on borders and in the tree
TERMINAL_PALETTE = {"mono", "terminal"}           # drawn with the terminal's own colours: not computable here


class Contrast(unittest.TestCase):
    def test_the_ratio_itself(self):
        self.assertAlmostEqual(ratio((0, 0, 0), (255, 255, 255)), 21.0, places=2)
        self.assertAlmostEqual(ratio((0x77, 0x77, 0x77), (255, 255, 255)), 4.48, places=2)
        self.assertEqual(ratio((10, 20, 30), (10, 20, 30)), 1.0)

    def test_every_fixed_colour_theme_reaches_4_5_for_text_and_3_for_marks(self):
        for name, th in d.THEMES.items():
            if name in TERMINAL_PALETTE:
                continue
            for role in TEXT_ROLES + STATE_ROLES:
                with self.subTest(theme=name, role=role):
                    fg, back = pair(th[role], th["bg"])
                    self.assertIsNotNone(fg, f"{name}.{role} has no fixed colour")
                    r = ratio(fg, back)
                    self.assertGreaterEqual(r, 3.0, f"{name}.{role} {r:.2f}:1 (non-text minimum)")
                    # the state colours also write the state words, so they are held to the text minimum too
                    self.assertGreaterEqual(r, 4.5, f"{name}.{role} {r:.2f}:1 against {th['bg']}")

    def test_only_mono_and_terminal_use_the_terminal_palette(self):
        self.assertEqual({n for n, th in d.THEMES.items() if th["bg"] == "default"}, TERMINAL_PALETTE)

    def test_phosphor_warnings_differ_from_titles(self):
        self.assertNotEqual(d.THEMES["phosphor"]["warn"], d.THEMES["phosphor"]["title"])


# ---------- keys row ----------
class KeysRow(unittest.TestCase):
    def hints(self, screen, icons, width=None):
        return d.screen_keys(screen, icons, width).split(" · ")

    def test_first_and_last_always_show_and_the_rest_is_a_priority_prefix(self):
        for icons in d.ICON_SETS:
            for screen in d.KEY_SCREENS:
                full = self.hints(screen, icons)
                self.assertEqual(len(full), len(d.KEY_SCREENS[screen]))
                for width in range(10, 260, 9):
                    with self.subTest(icons=icons, screen=screen, width=width):
                        got = self.hints(screen, icons, width)
                        self.assertEqual(got[0], full[0]); self.assertEqual(got[-1], full[-1])
                        self.assertEqual(got[:-1], full[:len(got) - 1])          # dropped from the end of the list
                        if len(got) > 2:
                            self.assertLessEqual(cell_len(" · ".join(got)), width)

    def test_each_screen_names_its_own_keys(self):
        row = lambda s: d.screen_keys(s, "symbols")
        self.assertTrue(row("grid").startswith("? help · ⏎ zoom · Tab next · s sessions · i info · o settings"))
        self.assertTrue(row("grid").endswith("q quit"))
        self.assertIn("v tree", row("grid")); self.assertIn("v hide", row("tree"))
        self.assertTrue(row("process").startswith("? help · Esc back · ↑↓ move"))
        for overlay in ("settings", "info", "sessions", "overview", "timeline", "waits", "viewer"):   # q closes these (it does not quit), so Esc is the way out
            self.assertTrue(row(overlay).endswith("Esc back" if overlay == "sessions" else "Esc close"), overlay)
            self.assertNotIn("quit", row(overlay))   # the session list: Esc goes back to the session it opened on
        self.assertEqual(row("help"), "↑↓ move · Tab group · ←→ fold · space fold · -/= all · / search · PgUp/PgDn page · any other key closes")
        self.assertIn("←→ change", row("settings"))
        self.assertEqual(d.screen_keys("settings", "ascii"), "? help · up/down move · Tab group · left/right change · space fold · -/= all · / search · Esc close")

    def test_the_grid_row_fits_a_100_column_terminal_with_the_seven_most_useful(self):
        got = d.screen_keys("grid", "emoji", 96)
        self.assertEqual(got, "? help · 🔍 ⏎ zoom · 🔀 Tab next · s sessions · ℹ i info · ⚙ o settings · 👋 q quit")
        self.assertNotIn("\ufe0f", "".join(d.screen_keys(s, "emoji") for s in d.KEY_SCREENS))

    def test_screen_name_follows_what_is_open(self):
        dash = _frame_dash("symbols")
        self.assertEqual(dash.screen_name(), "grid")
        wid = dash.open_proc(next(iter(dash._ns)))                         # zoom: a process window (redesign phase 2)
        self.assertIsNotNone(wid)
        self.assertEqual(dash.screen_name(), "process")
        dash._procs[wid]["z"]["focus"] = "detail"; self.assertEqual(dash.screen_name(), "process:detail")
        dash.close_proc(wid); self.assertEqual(dash.screen_name(), "grid")
        dash.info = {"top": 0}; self.assertEqual(dash.screen_name(), "info")
        dash.settings = {"i": 0}; self.assertEqual(dash.screen_name(), "settings")
        dash.picker = {"rows": [], "i": 0}; self.assertEqual(dash.screen_name(), "sessions")
        dash.help = True; self.assertEqual(dash.screen_name(), "help")


# ---------- header ----------
class Header(unittest.TestCase):
    def frame(self, dash, width=151):
        with unittest.mock.patch.object(d.Dashboard, "lock_line", return_value=None):
            return _render(dash.render(width, 44, fresh=False), width, 44).splitlines()

    def test_project_and_title_lead_the_header_and_the_theme_and_id_are_gone(self):
        dash = _frame_dash("symbols")
        dash.main.cwd = "/work/my-web-app"
        dash.main.titles["ai-title"] = "S3 editor feature build"
        dash.main.branch = "feature/s3-editor"
        rows = self.frame(dash)
        top, head = rows[0], rows[-1]
        # the project name and branch on the top bar's top border ("fullscreen
        # within the MDI"): the session title beside them on the frame's title bar, the state on its bottom border
        self.assertRegex(top, r"^┌─ my-web-app · feature/s3-editor ─+")
        self.assertRegex(top, r"feature/s3-editor ─")                      # a space before the line, never "editor─"
        self.assertRegex(top, r"─ S3 editor feature build ─┐$")
        self.assertRegex(head, r"^└─ \? QUESTION FOR YOU")
        self.assertNotIn("abcdefgh", head)

    def test_a_long_title_is_cut_and_without_a_cwd_the_folder_slug_names_the_project(self):
        dash = _frame_dash("symbols")
        dash.main.first_prompt = "please " * 30
        dash.tasks = Path("/tmp") / (d.project_slug(str(Path.home())) + "-my-proj") / "abcdefgh-x" / "tasks"
        self.assertEqual(dash.project_name(), "my-proj")
        self.assertLessEqual(len(dash.session_title()), 49)
        rows = self.frame(dash, 211)
        self.assertRegex(rows[0], r"^┌─ my-proj ─+")                     # no branch recorded: the name alone
        self.assertIn(" please please", rows[0]); self.assertIn("… ─┐", rows[0])

    def test_a_long_branch_is_cut_to_fit_beside_the_close_mark(self):
        dash = _frame_dash("symbols")
        dash.a.mouse, dash.a.mouse_tty, dash.a.animate = True, True, True
        dash.main.cwd = "/work/proj"
        dash.main.branch = "feature/" + "x" * 300
        for width in (60, 100, 160):
            with self.subTest(width=width):
                top = self.frame(dash, width)[0]
                self.assertEqual(len(top), width)
                self.assertIn("┌─ proj · feature/", top); self.assertIn("…", top)
                self.assertTrue(top.endswith("✕ ─┐"), top[-10:])                # the windows' column

    def test_the_active_mark_in_the_header_spins_like_a_running_box(self):
        dash = _frame_dash("symbols")
        dash.state = "active"
        dash.a.animate, dash.a.motion = True, "full"
        rows = set()
        for k in range(len(d.motion_fx.SPINNERS["symbols"])):
            with unittest.mock.patch.object(d.time, "time", return_value=1000.0 + k / d.motion_fx.SPIN_RATE + 0.01):
                rows.add(self.frame(dash)[-1].split(" active")[0][-1])
        self.assertEqual(rows, set(d.motion_fx.SPINNERS["symbols"]))       # every frame, in turn
        self.assertIn("spinner", dash.animator().drawn)                    # it keeps the tick going
        dash.a.motion = "reduced"
        self.assertIn(d.icon("active", "symbols") + " active", self.frame(dash)[-1])   # still, without motion

    def test_the_branch_comes_from_the_transcript(self):
        tr = d.Transcript(Path("/nonexistent"))
        tr._entry({"type": "user", "cwd": "/w/proj", "gitBranch": "main", "message": {"role": "user", "content": "a"}})
        tr._entry({"type": "user", "gitBranch": "feature/x", "message": {"role": "user", "content": "b"}})
        tr._entry({"type": "user", "gitBranch": "", "message": {"role": "user", "content": "c"}})
        self.assertEqual(tr.branch, "feature/x")

    def test_the_keys_row_changes_with_the_screen(self):
        dash = _frame_dash("symbols")
        self.assertIn("Tab next", self.frame(dash)[-2])
        dash.settings = {"i": 0}
        row = self.frame(dash)[-2]
        self.assertIn("←→ change · space fold · -/= all · / search · Esc close", row); self.assertNotIn("quit", row)

    def test_title_sources_in_order(self):
        tr = d.Transcript(Path("/nonexistent"))
        self.assertEqual(tr.title(), "")
        tr._entry({"type": "user", "cwd": "/w/proj", "timestamp": "2026-11-26T20:00:00Z",
                   "message": {"role": "user", "content": "fix the\nlogin bug"}})
        tr._entry({"type": "user", "message": {"role": "user", "content": "second prompt"}})
        self.assertEqual((tr.cwd, tr.title()), ("/w/proj", "fix the login bug"))
        tr._entry({"type": "summary", "summary": "Login bug summary"})
        self.assertEqual(tr.title(), "Login bug summary")
        tr._entry({"type": "ai-title", "aiTitle": "Login  bug fix"})
        self.assertEqual(tr.title(), "Login bug fix")
        tr._entry({"type": "custom-title", "customTitle": "my name"})
        tr._entry({"type": "ai-title", "aiTitle": "Later AI title"})
        self.assertEqual(tr.title(), "my name")                          # /rename wins over a newer AI title
        tr._entry({"type": "ai-title", "aiTitle": "   "})
        self.assertEqual(tr.titles["ai-title"], "Later AI title")       # blank titles are ignored


# ---------- text output ----------
QUESTION = {"type": "tool_use", "id": "q1", "name": "AskUserQuestion", "input": {"questions": [
    {"header": "Ship", "question": "Ship it now?", "options": [{"label": "yes"}, {"label": "no"}]}]}}


def reply(sec, inp=1000, out=50, model="claude-opus-5-5"):
    return {"type": "assistant", "timestamp": f"2026-11-26T20:00:{sec:02d}.000Z",
            "message": {"id": f"m{sec}", "role": "assistant", "model": model, "content": [{"type": "text", "text": "ok"}],
                        "usage": {"input_tokens": inp, "output_tokens": out, "cache_creation_input_tokens": 0,
                                  "cache_read_input_tokens": 0}}}


class TextOutput(unittest.TestCase):
    def session(self) -> Session:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        s = Session(tmp.name, bell=False)
        self.addCleanup(s.close)
        s.dash.a.system = "off"
        s.dash.lock_line = lambda: None
        s.write(s.main, {"type": "ai-title", "aiTitle": "Ship the release"},
                {**msg("user", 1, "ship the release please"), "cwd": "/work/release-app"}, reply(2))
        s.agent.with_suffix(".meta.json").write_text(json.dumps({"description": "Implement 54-17", "model": "opus"}))
        s.write(s.agent, msg("user", 1, "go"), reply(3), tool_use(4, "t1"))
        return s

    def snap(self, s):
        s.nodes()
        return x.snapshot(s.dash)

    def test_snapshot_keys_are_the_documented_schema(self):
        s = self.session()
        snap = self.snap(s)
        self.assertEqual(set(snap), {"schema_version", "generated_at", "session", "waiting", "boxes", "test_lock", "deploys"})
        self.assertEqual(snap["schema_version"], 1)
        self.assertEqual(set(snap["session"]), {"id", "short_id", "project", "cwd", "title", "state", "state_text",
                                                "processes", "waiting_on_you", "cost_usd", "interval_s",
                                                "usage_windows", "system"})
        box_keys = {"id", "kind", "title", "parent", "depth", "state", "state_text", "finished", "live", "age_s",
                    "progress", "permission", "asking", "your_turn", "unread", "gauge", "badges", "last_lines", "note"}
        for b in snap["boxes"]:
            self.assertEqual(set(b), box_keys)
            self.assertEqual(set(b["badges"]), {"model", "effort", "cost_usd", "errors", "same_file", "cache_left_s",
                                                "cpu_percent", "rss_bytes"})
        g = snap["boxes"][0]["gauge"]
        self.assertEqual(set(g), {"ctx_percent", "ctx_level", "tokens", "compact_at", "window", "tokens_out", "tokens_in",
                                  "cache_hit_percent", "replies_to_compact", "counting"})
        sess = snap["session"]
        self.assertEqual((sess["id"], sess["short_id"], sess["project"], sess["title"]),
                         (SID, SID[:8], "release-app", "Ship the release"))
        self.assertEqual(json.loads(x.to_json(snap)), snap)               # JSON-safe as it is
        out = io.StringIO()
        x.run(s.dash, "json", once=True, out=out)
        for line in json.loads(out.getvalue())["boxes"][1]["last_lines"]:
            self.assertRegex(line, r"^[\x20-\x7e]*$")                      # plain ASCII marks (run() picks that set)

    def test_boxes_in_tree_order_and_the_agent_title_has_no_model(self):
        s = self.session()
        snap = self.snap(s)
        self.assertEqual([(b["id"], b["depth"], b["parent"]) for b in snap["boxes"]], [("main", 0, None), (AID, 1, "main")])
        agent = snap["boxes"][1]
        self.assertEqual(agent["title"], "Implement 54-17")               # the model is the badge's, not the title's
        self.assertEqual(agent["badges"]["model"], "Opus")
        self.assertEqual(agent["kind"], "agent"); self.assertIn(agent["state"], x.STATE_WORDS)

    def test_waits_question_permission_and_their_order(self):
        s = self.session()
        s.write(s.main, msg("assistant", 5, [QUESTION]))
        s.event(ev("Notification", 5, agent_id=AID, **PERM))
        snap = self.snap(s)
        kinds = [w["kind"] for w in snap["waiting"]]
        self.assertEqual(kinds[:2], ["question", "permission"])
        q = snap["waiting"][0]
        self.assertEqual(q["questions"], [{"header": "Ship", "question": "Ship it now?", "options": ["yes", "no"]}])
        self.assertEqual(snap["waiting"][1]["box"], AID)
        self.assertEqual(snap["session"]["waiting_on_you"], 2)
        self.assertTrue(snap["boxes"][0]["asking"]); self.assertEqual(snap["boxes"][1]["permission"], "Bash")

    def test_plain_is_linear_colourless_and_state_first(self):
        s = self.session()
        s.write(s.main, msg("assistant", 5, [QUESTION]))
        text = x.plain_text(self.snap(s))
        self.assertNotIn("\x1b", text)
        self.assertIsNone(re.search("[\u2500-\u259f]", text), "no box drawing or block characters")
        lines = text.splitlines()
        self.assertEqual(lines[0].split(" · ")[1:], ["release-app", "Ship the release"])
        self.assertIn("question for you (answer it in Claude Code): [Ship] Ship it now? Options: 1 yes, 2 no.", text)
        main_line = next(l for l in lines if l.startswith("question for you: main session"))
        agent_line = next(l for l in lines if "agent Implement 54-17" in l)
        self.assertLess(lines.index(main_line), lines.index(agent_line))
        self.assertRegex(agent_line, r"^  (running|inactive|finished): agent Implement 54-17 · ")
        self.assertIn("last: ", agent_line)

    def test_announce_says_what_changed_only(self):
        s = self.session()
        out = io.StringIO()
        steps = iter([
            lambda: (s.write(s.main, msg("assistant", 5, [QUESTION])), s.event(ev("Notification", 6, agent_id=AID, **PERM))),
            lambda: s.write(s.main, msg("user", 7, [{"type": "tool_result", "tool_use_id": "q1", "content": "yes"}])),
            lambda: None,
        ])
        x.run(s.dash, "announce", out=out, sleep=lambda _: next(steps)(), frames=4)
        lines = [l.split(" ", 1)[1] for l in out.getvalue().splitlines()]   # without the time
        self.assertTrue(lines[0].startswith("watching release-app · Ship the release: session"), lines)
        self.assertIn("question for you (answer it in Claude Code): [Ship] Ship it now? Options: 1 yes, 2 no.", lines)
        self.assertIn("permission needed by agent Implement 54-17: Bash (approve or deny it in Claude Code)", lines)
        self.assertIn("question answered", lines)
        self.assertEqual(len(lines), len(set(lines)), "each change once")
        self.assertRegex(out.getvalue().splitlines()[0], r"^\d\d:\d\d:\d\d ")

    def test_announce_transitions(self):
        def box(state, errors=0, level="ok", kind="agent", bid="a1"):
            return {"id": bid, "kind": kind, "title": "gate web" if kind == "shell" else "Implement 54-17",
                    "state": state, "state_text": x.STATE_WORDS[state], "finished": state in ("reported", "done", "dead"),
                    "gauge": {"ctx_level": level, "ctx_percent": 95 if level == "near_compact" else 40},
                    "badges": {"errors": errors}}
        def snap(*boxes, state="active"):
            return {"generated_at": "2026-11-26T20:00:00+00:00", "waiting": [], "boxes": list(boxes),
                    "session": {"project": "p", "title": None, "state": state, "state_text": state, "processes": 1}}
        a = snap(box("running"))
        b = snap(box("reported", errors=2, level="near_compact"), box("running", kind="shell", bid="b1"), state="input")
        c = snap(box("reported", errors=2, level="near_compact"), box("failed", kind="shell", bid="b1"), state="input")
        said = [l.split(" ", 1)[1] for l in x.announce_lines(a, b)]
        self.assertEqual(said, ["session now input", "finished: agent Implement 54-17", "2 new errors: agent Implement 54-17",
                                "context near auto-compact (95%): agent Implement 54-17", "started: command gate web"])
        self.assertEqual([l.split(" ", 1)[1] for l in x.announce_lines(b, c)], ["FAILED: command gate web"])
        self.assertEqual(x.announce_lines(c, c), [])                        # nothing changed: nothing printed

    def test_json_once_is_one_line_and_streams_one_per_refresh(self):
        s = self.session()
        out = io.StringIO()
        x.run(s.dash, "json", once=True, out=out)
        self.assertEqual(len(out.getvalue().splitlines()), 1)
        self.assertEqual(json.loads(out.getvalue())["session"]["project"], "release-app")
        out = io.StringIO()
        x.run(s.dash, "json", out=out, sleep=lambda _: None, frames=3)
        self.assertEqual([json.loads(l)["schema_version"] for l in out.getvalue().splitlines()], [1, 1, 1])

    def test_plain_reprints_every_refresh(self):
        s = self.session()
        out = io.StringIO()
        x.run(s.dash, "plain", out=out, sleep=lambda _: None, frames=2)
        self.assertEqual(out.getvalue().count("spyrig "), 2)
        self.assertIn("\n\nspyrig ", out.getvalue())                      # a blank line between refreshes

    def test_the_command_line_runs_each_mode_without_a_screen(self):
        s = self.session()
        env = dict(os.environ, HOME=str(s.home), SPYRIG_PREFS=str(s.root / "prefs.json"))
        run = lambda *args: subprocess.run([sys.executable, str(HERE / "dashboard.py"), str(s.tasks.parent), "--fresh",
                                            *args], capture_output=True, text=True, env=env, timeout=60)
        r = run("--json", "--once")
        self.assertEqual(r.returncode, 0, r.stderr)
        snap = json.loads(r.stdout)
        self.assertEqual((snap["session"]["id"], snap["boxes"][1]["title"]), (SID, "Implement 54-17"))
        r = run("--plain", "--once")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith("spyrig ")); self.assertNotIn("\x1b", r.stdout)
        r = run("--announce", "--once")
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("watching release-app", r.stdout)
        self.assertEqual(run("--plain", "--json").returncode, 2)            # one mode at a time
        self.assertFalse((s.root / "prefs.json").exists())                  # never writes settings


class Docs(unittest.TestCase):
    def test_skill_and_help_document_the_modes_and_the_schema(self):
        skill = (HERE.parent / "skills" / "dashboard" / "SKILL.md").read_text()
        for flag in ("--plain", "--announce", "--json"):
            self.assertIn(f"spyrig {flag}", skill); self.assertIn(flag, d.__doc__)
        for key in ("schema_version", "waiting", "boxes", "gauge", "badges", "usage_windows", "test_lock", "deploys",
                    "ctx_level", "last_lines"):
            self.assertIn(f"`{key}`" if key not in ("gauge", "badges", "ctx_level") else key, skill)
            self.assertIn(key, x.__doc__)
        self.assertIn("4.5:1", skill)


if __name__ == "__main__":
    unittest.main()
