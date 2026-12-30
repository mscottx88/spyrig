import io, json, math, os, re, sys, tempfile, unittest, unittest.mock
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
# Hermetic ctx gauges: no Claude Code settings (autoCompactWindow) and no status-line files from this machine.
os.environ[d.CLAUDE_SETTINGS_ENV] = ""
os.environ[d.CONTEXT_DIR_ENV] = os.path.join(tempfile.gettempdir(), "spyrig-tests-no-context")
from rich.text import Text
from proc_help import proc_z, shown


class Helpers(unittest.TestCase):
    def test_log_target_expands_assignments(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "gate.log").write_text("")
            cmd = f"D={t}; gate.sh web abc $D/gate.log --api-sha x > $D/gate.log.outer 2>&1"
            self.assertEqual(d.log_target(cmd), Path(t) / "gate.log")
            self.assertIsNone(d.log_target("echo hi > /nope/missing.log"))

    def test_logtail_counts_playwright_and_exit(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "x.log"
            p.write_text("Running 3 tests using 1 worker\n  ✓  1 a\n  ✘  2 b\n\x1b[32m  ✓  3 c\x1b[0m\nEXIT=1\n")
            lt = d.LogTail(p); lt.poll()
            self.assertEqual((lt.total, lt.done, lt.failed, lt.exit), (3, 3, 1, "1"))

    def test_transcript_maps_background_ids_and_states(self):
        rows = [
            {"timestamp": "2026-11-25T16:00:00Z", "message": {"role": "assistant", "content": [
                {"type": "tool_use", "id": "u1", "name": "Bash", "input": {"run_in_background": True, "description": "gate", "command": "x"}}]}},
            {"message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "u1",
                "content": "Command running in background with ID: b123. Output is being written to: /tmp/b123.output"}]}},
            {"message": {"role": "user", "content": "<task-notification><task-id>b123</task-id><status>completed</status></task-notification>"}},
            {"message": {"role": "assistant", "content": [{"type": "text", "text": "done waiting"}]}},
        ]
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a.jsonl"
            p.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
            tr = d.Transcript(p); tr.poll()
            self.assertEqual(tr.bg["b123"][1], "gate")
            self.assertEqual(tr.status["b123"], "completed")
            self.assertTrue(tr.finished()); self.assertFalse(tr.reported())

    def test_paginate_packs_rows_and_shares_spare_lines(self):
        pages = d.paginate([3, 40, 3], 30)
        self.assertEqual(len(pages), 1)
        h = dict(pages[0])
        self.assertEqual((h[0], h[2]), (3, 3))          # quiet rows stay small
        self.assertEqual(sum(h.values()), 30)           # the busy row takes the rest
        self.assertEqual(len(d.paginate([40] * 10, 30)), 2)  # floors of 5: six rows a page

    def test_repeated_entries_show_once(self):
        tr = d.Transcript(Path("/nonexistent"))
        tr.add("10:00:00", "tool", "Bash: x"); tr.add("", "tool", "Bash: x")
        self.assertEqual(len(tr.steps), 1)

    def test_a_step_is_one_line_even_for_a_document_input(self):
        step = d.describe("mcp__claude_ai_Linear__save_issue", {"id": "ENG-1", "description": "### Scope\n- a\n- b"})
        self.assertEqual(step, "Linear__save_issue: ENG-1")
        self.assertNotIn("\n", d.describe("Write", {"file_path": "/x/y.md", "content": "a\nb"}))
        self.assertLessEqual(len(d.one_line("word " * 100)), 160)

    def test_the_home_folder_shows_as_a_tilde_in_titles_and_steps(self):
        # owner screenshot: tree rows read `cd <home>/...`
        with unittest.mock.patch.dict(os.environ, {"HOME": "/u/pat"}):
            self.assertEqual(d.tilde("cd /u/pat/api && ls /u/pat"), "cd ~/api && ls ~")
            self.assertEqual(d.tilde('"/u/pat/x" /u/patricia /srv/u/pat/y'), '"~/x" /u/patricia /srv/u/pat/y')
            self.assertEqual(d.describe("Bash", {"command": "cd /u/pat/api-56-4 && git log"}), "Bash: cd ~/api-56-4 && git log")

    def test_refresh_keys_step_through_the_presets_and_pause(self):
        dash = d.Dashboard.__new__(d.Dashboard)
        dash.help, dash.interval, dash.paused, dash.force = False, 5, False, False
        dash.key("}"); self.assertEqual(dash.interval, 2)            # } faster, { slower (off + / -)
        dash.key("}"); dash.key("}"); self.assertEqual(dash.interval, 1)
        dash.key("{"); dash.key("{"); dash.key("{"); dash.key("{"); dash.key("{"); self.assertEqual(dash.interval, 30)
        dash.key(" "); self.assertTrue(dash.paused)
        dash.key("r"); self.assertTrue(dash.force)

    def test_a_theme_change_restyles_the_box_text_without_waiting_for_data(self):
        import argparse
        a = argparse.Namespace(session=None, gh=[], stale=20, theme="phosphor", view="grid", once=True, interval=5, log=[])
        try:
            dash = d.Dashboard(a)
        except SystemExit:
            self.skipTest("no Claude Code session on this machine")
        dash.lock_line = lambda: None   # not this machine's test lock, whose holder adds a header row
        dash.render(120, 30)
        before = {str(l.style) for n in dash._ns.values() for l in n.lines}
        dash.key("t")                       # amber
        dash.render(120, 30, fresh=False)   # a key redraw, no new data
        after = {str(l.style) for n in dash._ns.values() for l in n.lines}
        self.assertTrue(after.isdisjoint(before - {""}), (before, after))

    def test_a_killed_command_hides_after_the_stale_window_like_a_finished_one(self):
        for state in ("done", "failed", "dead"):
            self.assertFalse(d.aged_out(state, 60, 1200), state)
            self.assertTrue(d.aged_out(state, 1201, 1200), state)
        for state in ("running", "idle", "queued"):
            self.assertFalse(d.aged_out(state, 99999, 1200), state)

    def test_a_box_shows_its_own_output_not_a_tree_of_its_commands(self):
        from rich.text import Text
        dash = d.Dashboard.__new__(d.Dashboard)
        main = d.Node("main", "main", "main session", None, "running", 0, [Text("hello")])
        gate = d.Node("b1", "shell", "Run the API gate", "main", "done", 60, [Text("(no output yet)")])
        kids, body = dash.box_lines({"main": main, "b1": gate}, main)
        self.assertEqual(kids, [])
        self.assertEqual([str(l) for l in body], ["hello"])

    def test_scrollbar_thumb_size_and_position(self):
        self.assertEqual(d.scrollbar(10, 5, 0), [])                 # everything fits: no bar
        top = d.scrollbar(10, 100, 0)
        self.assertEqual((len(top), top.count("█"), top[0]), (10, 1, "█"))
        bottom = d.scrollbar(10, 100, 90)
        self.assertEqual(bottom[-1], "█")                            # following the tail
        self.assertEqual(d.scrollbar(10, 20, 5).count("█"), 5)       # half visible: half the track

    def test_info_panel_has_a_scroll_bar_and_never_wraps(self):
        import io
        from rich.console import Console
        from rich.text import Text
        for name in d.THEMES:
            dash = d.Dashboard.__new__(d.Dashboard)
            dash.th = d.THEMES[name]
            dash.base = "" if dash.th["bg"] == "default" else f"{dash.th['fg']} on {dash.th['bg']}"
            dash.info = {"top": 0}
            long = [Text("x" * 300 + str(i), style=dash.th["fg"]) for i in range(60)]
            dash.info_lines = lambda now, long=long: long
            con = Console(width=80, record=True, color_system=None, file=io.StringIO())
            con.print(dash.info_panel(80, 20))
            rows = con.export_text().splitlines()
            self.assertEqual(len(rows), 20, name)                         # 18 body rows: long lines did not wrap
            self.assertEqual(sum(r.rstrip()[-3] == "█" for r in rows[1:-1]), d.scrollbar(18, 60, 0).count("█"), name)
            self.assertIn("1–18 of 60", rows[-1], name)
            dash.info["top"] = 10 ** 6                                    # End: the thumb sits at the bottom
            con = Console(width=80, record=True, color_system=None, file=io.StringIO())
            con.print(dash.info_panel(80, 20))
            rows = con.export_text().splitlines()
            self.assertEqual(rows[-2].rstrip()[-3], "█", name)
        dash.info_lines = lambda now: [Text("short")]                  # everything fits: no bar
        con = Console(width=80, record=True, color_system=None, file=io.StringIO())
        con.print(dash.info_panel(80, 20))
        self.assertNotIn("█", con.export_text())

    def _info_dash(self, spin="", theme="phosphor"):
        """An info panel over a real transcript's four tasks, newest first: b1 running (a box, a progress bar, a long
        command, 60 lines of output), b2 done (a box), old (done, exit 2, aged out: no box), m1 a monitor with events
        (no box)."""
        import time
        from types import SimpleNamespace as NS
        from test_allprocs import m, call, result, bg_result, mon_result, notice
        dash = _settings_dash(theme); dash.agents, dash.lock_info = {}, None   # (set_theme clears _ns: theme first)
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        dash.tasks = root / "tasks"
        self.log = root / "unit.log"; self.log.write_text("ok\n")   # log_target needs the file to exist
        outs = {t: root / f"{t}.output" for t in ("b1", "b2", "old", "m1")}
        outs["b1"].write_text("".join(f"test {i} passed\n" for i in range(60)))
        outs["b2"].write_text("lint clean\n[exited with code 0]\n")
        outs["old"].write_text("compiling\nlinked\n[exited with code 2]\n")
        self.cmd = (f"cd /srv/project && CI=1 npm test -- --reporter=dot --grep 'a pattern long enough to wrap twice "
                    f"over' --retries=2 > {self.log} 2>&1")
        t0 = time.time() - 600
        entries = [
            call(t0 + 50, "u4", "Monitor", command="tail -f build.log", description="watch the build"),
            result(t0 + 50, "u4", mon_result("m1")),
            m("user", t0 + 60, notice("m1", event="build finished")),
            call(t0 + 100, "u3", "Bash", command="make", description="build", run_in_background=True),
            result(t0 + 100, "u3", bg_result("old", outs["old"])),
            m("user", t0 + 160, notice("old", "completed", summary="build exited 2")),
            call(t0 + 200, "u2", "Bash", command="eslint .", description="lint", run_in_background=True),
            result(t0 + 200, "u2", bg_result("b2", outs["b2"])),
            m("user", t0 + 230, notice("b2", "completed", summary="lint ok")),
            call(t0 + 300, "u1", "Bash", command=self.cmd, description="unit tests", run_in_background=True),
            result(t0 + 300, "u1", bg_result("b1", outs["b1"]))]
        tr_path = root / "main.jsonl"
        tr_path.write_text("".join(json.dumps(e) + "\n" for e in entries))
        dash.main = d.Transcript(tr_path); dash.main.poll()
        dash._ns = {"b1": NS(state="running", prog=(40, 60, 1), eta="ETA ~1m"), "b2": NS(state="done", prog=None, eta="")}
        dash.spin_mark = lambda n: spin if n.state == "running" else ""
        dash.key("i")
        return dash

    def _info_text(self, dash, w=100, h=34):
        from rich.console import Console
        con = Console(width=w, height=h, file=io.StringIO(), color_system="truecolor")
        drawn = con.render_lines(dash.info_panel(w, h), con.options.update(width=w, height=h))
        return drawn, ["".join(s.text for s in line) for line in drawn]

    def _details(self, dash, w=100, h=26) -> str:
        """The details pane's text alone (info:details, a window of its own docked under the list; the list's rows show
        each task's last output line too)."""
        from rich.console import Console
        self._info_text(dash, w)                   # (the list drawn first: the rows the details read)
        con = Console(width=w, height=h, file=io.StringIO(), color_system="truecolor")
        drawn = con.render_lines(dash.details_panel(w, h), con.options.update(width=w, height=h))
        return "\n".join("".join(s.text for s in line) for line in drawn)

    def test_info_details_show_the_selected_task_in_place(self):
        """Selecting
        a row shows its details below at once, without leaving the overlay."""
        dash = self._info_dash()
        self.assertEqual([tid for _, tid in dash.info_targets()], ["b1", "b2", "old", "m1"])
        text = self._details(dash)
        self.assertIn("unit tests", text)
        self.assertIn("b1 · Bash · main · running", text)
        self.assertIn("running 5m", text)                            # launched 5 minutes ago, still running
        self.assertIn("40/60 · 1 failed · ETA ~1m", text)            # the node's progress
        self.assertIn("$ cd /srv/project", text)
        self.assertIn("2>&1", text)                                  # the command wraps, never cut
        self.assertIn(f"output: {Path(dash.main.bg_meta['b1']['out'])}", text)
        self.assertIn("test 59 passed", text)                        # the newest output lines
        self.assertNotIn("test 0 passed", text)
        dash.key("down")                                             # the next task: its details at once
        self.assertIsNotNone(dash.info)
        text = self._details(dash)
        self.assertIn("b2 · Bash · main · done", text)
        self.assertIn("exit code 0", text); self.assertIn("notified: completed", text)
        self.assertIn("lint clean", text)
        self.assertNotIn("test 59 passed", text)

    def test_an_aged_out_task_shows_its_transcript_details_and_enter_scrolls_them(self):
        dash = self._info_dash()
        dash.key("down"); dash.key("down")                           # old: no box left
        text = self._details(dash)
        self.assertIn("old · Bash · main", text)
        self.assertIn("took 1m", text); self.assertIn("exit code 2", text); self.assertIn("linked", text)
        dash.key("enter")                                            # no box: the details take the focus
        self.assertIsNotNone(dash.info)
        self.assertEqual(dash.info["focus"], "details")
        self.assertEqual(dash.active_window(), "info:details")
        dash.key("up"); dash.key("up")
        self.assertEqual(dash.info["dback"], 2)                      # up goes back in its output
        dash.key("end"); self.assertEqual(dash.info["dback"], 0)
        self.assertEqual(dash.info["i"], 2)                          # the selection stays
        dash.key("esc")                                              # Esc: back to the list (Tab: the next window)
        self.assertEqual((dash.info["focus"], dash.info["i"]), ("list", 2))
        dash.key("down")                                             # the monitor: its expiry and events
        text = self._details(dash)
        self.assertIn("expires in", text); self.assertIn("build finished", text)
        dash.key("enter"); dash.key("esc")                           # Esc in the details: back to the list
        self.assertEqual(dash.info["focus"], "list")
        dash.key("esc"); self.assertIsNone(dash.info)                # Esc in the list closes

    def test_the_details_output_scrolls_with_the_keys_when_focused(self):
        dash = self._info_dash()
        dash.info_keys_to("details")
        for _ in range(30):
            dash.key("up")
        text = self._details(dash)
        self.assertNotIn("test 59 passed", text)                     # scrolled back, off the newest
        self.assertIn("test 29 passed", text)
        dash.key("home")
        self.assertIn("test 0 passed", self._details(dash))

    def test_info_keys_scroll_when_no_task_is_listed(self):
        dash = self._info_dash()
        dash.bg_rows = lambda now: []
        dash.info_lines = lambda now: [Text(f"row {i}") for i in range(50)]   # the keys scroll, as before
        dash.key("i"); dash.key("i")                                 # reopened: its rows are read again
        dash._info_heads = {}                                        # (the stand-in lists no section heading)
        dash.key("down"); dash.key("down")
        self.assertEqual(dash.info["top"], 2)

    def test_info_highlight_lights_the_name_and_a_running_task_spins(self):
        from rich.console import Console
        for icons in d.ICON_SETS:
            with self.subTest(icons=icons):
                dash = self._info_dash(spin="⣾")
                dash.a.icons = icons
                con = Console(width=100, height=12, file=io.StringIO(), color_system="truecolor")
                drawn = con.render_lines(dash.info_panel(100, 12), con.options.update(width=100, height=12))
                texts = ["".join(s.text for s in line) for line in drawn]
                b1 = next(n for n, t in enumerate(texts) if " b1 " in t)
                b2 = next(n for n, t in enumerate(texts) if " b2 " in t)
                self.assertIn("⣾", texts[b1])                                   # running: the spinner's frame
                self.assertNotIn("⣾", texts[b2])
                at = lambda t, tid: d.cell_len(t[:t.index(f" {tid} ")])
                self.assertEqual(at(texts[b1], "b1"), at(texts[b2], "b2"))   # the columns stay put
                lit = "".join(s.text for s in drawn[b1] if s.style and s.style.reverse)
                self.assertIn("b1", lit)                                    # the name lit: mark, id and description
                self.assertNotIn("running", lit)                            # not its state, owner or the row's end
                self.assertFalse(any(s.style and s.style.reverse for s in drawn[b2]))
                self.assertTrue(any("zoom" in t and "y/Y copy" in t for t in texts))   # the list's subtitle
                self.assertFalse(any(" e open" in t for t in texts))

    def test_nothing_in_the_info_panel_opens_an_editor(self):
        """No key in the info overlay calls it."""
        with unittest.mock.patch.object(d, "open_in_editor", return_value=True) as op, \
                unittest.mock.patch.object(d, "copy_to_clipboard"):
            for start in range(4):
                dash = self._info_dash()
                dash.info["i"] = start
                for k in ("e", "E", "enter", "e", "up", "e", "next", "z", "e", "y", "esc", "e"):
                    if dash.info is None:
                        break
                    dash.key(k)
                    self.assertEqual(shown(dash) if dash.info is None else "info", "zoom" if dash.info is None else "info")
        op.assert_not_called()

    def test_the_info_details_render_in_mono_and_terminal(self):
        for theme in ("mono", "terminal", "phosphor"):
            with self.subTest(theme=theme):
                dash = self._info_dash(spin="⣾", theme=theme)
                drawn, texts = self._info_text(dash)
                self.assertIn("40/60", self._details(dash)); self.assertIn("test 59 passed", self._details(dash))
                row = next(n for n, t in enumerate(texts) if " b1 " in t)
                self.assertTrue(any(s.style and s.style.reverse for s in drawn[row]))   # the selection shows
                tops = [t for t in texts if t.startswith(getattr(d.box, d.THEMES[theme]["box"]).top_left)]
                self.assertTrue(any(" info " in t for t in tops), texts)    # (the details: a window of their own)
                self.assertIn(" details ", self._details(dash).splitlines()[0])
                for line in drawn:                                       # solid themes: no truecolor anywhere
                    for s in line:
                        if theme in ("mono", "terminal") and s.style and s.style.color:
                            self.assertFalse(s.style.color.triplet, (theme, s.text))

    def test_tab_and_shift_tab_move_the_selection(self):
        self.assertEqual((d.KEYS[b"\t"], d.KEYS[b"\x1b[Z"]), ("next", "prev"))
        dash = d.Dashboard.__new__(d.Dashboard)
        dash.help, dash.order, dash.sel, dash.cols, dash.per_page = False, ["a", "b", "c"], "a", 2, []
        dash.key("next"); self.assertEqual(dash.sel, "b")      # one step, not a row (cols=2)
        dash.key("next"); self.assertEqual(dash.sel, "c")
        dash.key("next"); self.assertEqual(dash.sel, "a")      # wraps past the end
        dash.key("prev"); self.assertEqual(dash.sel, "c")      # and back past the start
        dash.key("down"); self.assertEqual(dash.sel, "c")      # arrows still stop at the edge

    def test_resize_redraws_without_closing_overlays(self):
        dash = d.Dashboard.__new__(d.Dashboard)
        dash.picker, dash.help = None, True
        self.assertTrue(dash.key("resize")); self.assertTrue(dash.help)       # help stays open
        dash.picker = {"rows": [{"tasks": 1}], "i": 0}
        self.assertTrue(dash.key("resize")); self.assertIsNotNone(dash.picker)

    def test_help_opens_on_every_screen_and_closes_back_to_it(self):
        dash = d.Dashboard.__new__(d.Dashboard)
        dash.help, dash.picker = False, {"rows": [{"tasks": 1}, {"tasks": 2}], "i": 1}
        self.assertTrue(dash.key("?")); self.assertTrue(dash.help)            # opens over the session list
        self.assertEqual(dash.picker["i"], 1)                                  # the list is untouched
        self.assertTrue(dash.key("down")); self.assertTrue(dash.help)          # ↓ ↑ PgUp PgDn scroll it (track F)
        self.assertTrue(dash.key("left")); self.assertTrue(dash.help)          # ← → fold its groups
        self.assertTrue(dash.key("x")); self.assertTrue(dash.help)             # a key it does not use: nothing (D2)
        self.assertTrue(dash.key("esc")); self.assertFalse(dash.help)          # Esc closes help only
        self.assertIsNotNone(dash.picker); self.assertEqual(dash.picker["i"], 1)
        dash.key("?"); self.assertTrue(dash.key("q")); self.assertFalse(dash.help)   # q closes help (the navigation model)
        dash = _settings_dash(); _proc_window(dash)                         # and over zoom (a process window)
        dash.key("?"); self.assertTrue(dash.help)
        dash.key("esc"); self.assertFalse(dash.help); self.assertEqual(shown(dash), "zoom")

    def test_tab_steps_the_session_picker_and_hands_on_at_its_ends(self):
        dash = d.Dashboard.__new__(d.Dashboard)
        dash.picker = {"rows": [{"tasks": 1}, {"tasks": 2}, {"tasks": 3}], "i": 0}
        dash.preview_session = lambda tasks: None   # rows without a session behind them: nothing to preview
        dash.key("next"); self.assertEqual(dash.picker["i"], 1)
        dash.key("next"); self.assertEqual(dash.picker["i"], 2)
        dash.key("down"); self.assertEqual(dash.picker["i"], 2)
        self.assertTrue(dash.tab_passes("picker", "next"))           # past the last row: on to the next window
        self.assertFalse(dash.tab_passes("picker", "prev"))
        dash.key("prev"); dash.key("prev"); self.assertEqual(dash.picker["i"], 0)
        self.assertTrue(dash.tab_passes("picker", "prev"))

    def test_the_picker_highlight_lights_the_session_as_one_run(self):
        """screenshot: the chosen session was lit cell by cell, with gaps between the columns; then
        "lists should also only highlight the label": the session's id, one run, nothing else on the row."""
        from rich.console import Console
        dash = _settings_dash(); dash.tasks = None
        rows = [dict(tasks=n, state=st, id=f"5e8e697{n}", ago="9h11m", agents=n, project="~-web")
                for n, st in enumerate(("active", "dead", "idle"))]
        dash.picker = {"rows": rows, "i": 1}
        con = Console(width=100, height=10, file=io.StringIO(), color_system="truecolor")
        for line in con.render_lines(dash.picker_panel(10), con.options.update(width=100, height=10)):
            text = "".join(seg.text for seg in line)
            if "5e8e6971" not in text:
                continue
            lit = "".join(seg.text for seg in line if seg.style and seg.style.reverse)
            self.assertEqual(lit.strip(), "5e8e6971", text)
            break
        else:
            self.fail("the chosen row is not drawn")

    def test_the_tree_selection_leaves_the_tree_lines_unlit(self):
        """screenshot (contrast theme): the selected row's "└─ " was reversed too, a second block in
        the dim color beside the lit label. Only the label past the tree's lines is reversed."""
        from test_mouse import grid_dash, draw, plain
        dash = grid_dash(); dash.sidebar = True
        lines = draw(dash, 160, 45)
        dash.sel = dash.tree_order[-1]                 # a nested row: it has tree lines in front
        lines = draw(dash, 160, 45)
        for y in range(len(lines)):
            text = plain(lines, y)
            if "└─ " not in text:
                continue
            lit = [s for s in lines[y] if s.style and s.style.reverse and s.text.strip()]
            if not lit:
                continue
            self.assertFalse(any(c in s.text for s in lit for c in "└├─│"), [s.text for s in lit])
            break
        else:
            self.fail("no selected nested row drawn")

    def test_processes_keep_their_order_as_they_write_unless_sorted_by_activity(self):
        """Started (default): where each first appeared, ids breaking
        ties; activity: the latest first."""
        from test_icons import _frame_dash
        dash = _frame_dash("emoji")
        ns = dash._ns
        for k, n in ns.items():
            n.started = 1000.0                        # equal starts: the id decides, the same way every time
        ns["a4"].started, ns["b3"].started = 900.0, 900.0
        dash.grid(ns, 220, 40); first, tree = list(dash.order), [n.id for n in dash.kids(ns, "main")]
        self.assertLess(first.index("a4"), first.index("a1"))           # started earlier: first among the agents
        for age in ((1, 50, 9, 300), (400, 2, 70, 1)):                 # they write in turn: the order never moves
            for k, a in zip(("a1", "a2", "a3", "a4"), age):
                ns[k].age = a
            dash.grid(ns, 220, 40)
            self.assertEqual(dash.order, first)
            self.assertEqual([n.id for n in dash.kids(ns, "main")], tree)
        dash.a.sort = "activity"
        dash.grid(ns, 220, 40)
        agents = [i for i in dash.order if i in ("a1", "a2", "a3", "a4")]
        self.assertEqual(agents, ["a4", "a2", "a3", "a1"])               # ages 1, 2, 70, 400: latest activity first

    def test_an_agent_starts_at_its_first_entry_not_its_files_ctime(self):
        import tempfile, json as j
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a.jsonl"
            p.write_text(j.dumps({"type": "user", "timestamp": "2026-12-01T10:00:00Z", "message": {"role": "user", "content": "go"}}) + "\n"
                         + j.dumps({"type": "assistant", "timestamp": "2026-12-01T10:05:00Z", "message": {"role": "assistant", "content": []}}) + "\n")
            tr = d.Transcript(p); tr.poll()
        self.assertEqual(tr.first_at, d.epoch("2026-12-01T10:00:00Z"))

    def test_the_header_is_framed_in_every_theme(self):
        # It once used box.SIMPLE (no top or bottom edge) unless the theme was ASCII,
        # so only mono showed a frame around the header.
        import argparse
        a = argparse.Namespace(session=None, gh=[], stale=20, theme="phosphor", view="grid", once=True, interval=5, log=[])
        try:
            dash = d.Dashboard(a)
        except SystemExit:
            self.skipTest("no Claude Code session on this machine")
        dash.lock_line = lambda: None   # not this machine's test lock, whose holder adds a header row
        for name in d.THEMES:
            with self.subTest(theme=name):
                dash.set_theme(name)
                top = _render(dash.render(100, 30), 100, 30).splitlines()[0]
                corner = getattr(d.box, d.THEMES[name]["box"]).top_left
                self.assertTrue(top.startswith(corner), f"{name}: {top[:10]!r}")

    def test_session_picker_opens_moves_and_switches(self):
        import argparse
        a = argparse.Namespace(session=None, gh=[], stale=20, theme="phosphor", view="grid", once=True, interval=5, log=[])
        try:
            dash = d.Dashboard(a)
        except SystemExit:
            self.skipTest("no Claude Code session on this machine")
        dash.lock_line = lambda: None   # not this machine's test lock, whose holder adds a header row
        dash.force = False
        start = dash.tasks
        dash.key("s"); self.assertIsNotNone(dash.picker)
        rows = dash.picker["rows"]
        self.assertEqual(rows[dash.picker["i"]]["tasks"], start)   # opens on the current session
        dash.render(120, 30, fresh=False)                          # the overlay renders
        dash.key("esc"); self.assertIsNone(dash.picker); self.assertEqual(dash.tasks, start)
        if len(rows) > 1:
            dash.key("s"); rows = dash.picker["rows"]              # read again: live sessions reorder as they work
            other = 1 if rows[0]["tasks"] == start else 0
            dash.key(str(other + 1))
            self.assertEqual(dash.tasks, rows[other]["tasks"]); self.assertTrue(dash.force)
            self.assertEqual(dash.agents, {})

    def test_quick_switch_cycles_and_jumps_back(self):
        import tempfile, os, time as t
        with tempfile.TemporaryDirectory() as root:
            paths = []
            for n in range(3):
                tasks = Path(root) / "proj" / f"sess{n}" / "tasks"; tasks.mkdir(parents=True)
                (tasks / "a1.output").write_text(""); os.utime(tasks / "a1.output", (t.time() - n, t.time() - n))
                paths.append(tasks)
            orig = d.sessions
            d.sessions = lambda: [p.parent for p in paths]
            try:
                dash = d.Dashboard.__new__(d.Dashboard)
                dash.force = False
                dash.load(paths[0])
                dash.quick_switch("]"); self.assertEqual(dash.tasks, paths[1])
                dash.quick_switch("]"); dash.quick_switch("]"); self.assertEqual(dash.tasks, paths[0])  # wraps
                dash.quick_switch("["); self.assertEqual(dash.tasks, paths[2])
                dash.quick_switch("`"); self.assertEqual(dash.tasks, paths[0])                         # back
                dash.quick_switch("`"); self.assertEqual(dash.tasks, paths[2])
            finally:
                d.sessions = orig

    def test_session_states(self):
        import tempfile, os, time as t
        with tempfile.TemporaryDirectory() as home:
            orig_home = os.environ.get("HOME"); os.environ["HOME"] = home
            try:
                sid = "11111111-2222-3333-4444-555555555555"
                sess = Path(home) / "proj" / sid; (sess / "tasks").mkdir(parents=True)
                tr = Path(home) / ".claude/projects/proj" / f"{sid}.jsonl"; tr.parent.mkdir(parents=True)
                ended = json.dumps({"message": {"role": "assistant", "content": [{"type": "text", "text": "done"}]}})
                working = json.dumps({"message": {"role": "assistant", "content": [{"type": "tool_use", "name": "Bash"}]}})
                now = t.time()
                self.assertEqual(d.session_state(sess, set(), now), "dead")
                tr.write_text(working + "\n"); os.utime(tr, (now - 3600, now - 3600))
                self.assertEqual(d.session_state(sess, {sid}, now), "active")       # mid-turn, however quiet
                tr.write_text(ended + "\n"); os.utime(tr, (now - 300, now - 300))
                self.assertEqual(d.session_state(sess, {sid}, now), "input")
                os.utime(tr, (now - 3600, now - 3600))
                self.assertEqual(d.session_state(sess, {sid}, now), "idle")
                (sess / "tasks" / "b1.output").write_text("x")                     # fresh output: active
                self.assertEqual(d.session_state(sess, {sid}, now), "active")
            finally:
                os.environ["HOME"] = orig_home

    def test_zoom_cursor_starts_at_the_live_end_and_detail_holds_the_full_step(self):
        rows = [
            {"timestamp": "2026-11-25T16:00:00Z", "message": {"role": "assistant", "content": [
                {"type": "tool_use", "id": "u1", "name": "Bash", "input": {"description": "list", "command": "ls -la\necho done"}}]}},
            {"message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "u1", "content": "a.txt\nb.txt"}]}},
            {"timestamp": "2026-11-25T16:00:01Z", "message": {"role": "assistant", "content": [{"type": "text", "text": "line one\nline two"}]}},
        ]
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a.jsonl"
            p.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
            tr = d.Transcript(p); tr.poll()
            self.assertIn("ls -la\necho done", tr.steps[0][3])          # full input kept
            self.assertIn("── result ──\na.txt\nb.txt", tr.steps[0][3])  # and the tool's result
            self.assertEqual(tr.steps[1][3], "line one\nline two")      # a message keeps its line breaks
        import test_frame as tf
        dash = tf.zoom_dash()                                          # b2's process window (redesign phase 2)
        dash._ns["b2"].lines = [Text(f"line {i}") for i in range(10)]
        tf.draw(dash)
        dash.key("up"); self.assertEqual((proc_z(dash)["cursor"], proc_z(dash)["follow"]), (8, False))
        dash.key("down"); self.assertEqual((proc_z(dash)["cursor"], proc_z(dash)["follow"]), (9, True))    # last line: follow again
        dash.key("up")
        dash.key("next"); dash.key("down"); self.assertEqual((proc_z(dash)["focus"], proc_z(dash)["dscroll"]), ("detail", 1))
        dash.key("esc"); dash.key("end"); self.assertTrue(proc_z(dash)["follow"])   # (Esc: back; Tab: the next window)

    def test_zoom_parked_cursor_stays_on_its_line_as_old_lines_are_trimmed(self):
        dash = d.Dashboard.__new__(d.Dashboard)
        dash.set_theme("phosphor")
        z = dict(cursor=None, top=0, follow=True, focus="list", dscroll=0)   # a process window's

        def node(first: int, n: int = 300) -> d.Node:
            lines = [Text(f"step {i}") for i in range(first, first + n)]
            return d.Node("a1", "agent", "a", "main", "running", 0, lines, [l.plain for l in lines], base=first)

        dash.proc_list(node(0), 120, 22, z, "proc:x:a1")
        self.assertEqual(z["cursor"], 299)                       # following: the live end
        z.update(follow=False, cursor=150)                       # parked mid-text
        dash.proc_list(node(0), 120, 22, z, "proc:x:a1")
        top = z["top"]
        dash.proc_list(node(5), 120, 22, z, "proc:x:a1")                             # 5 new lines, 5 old ones trimmed
        self.assertEqual(z["cursor"], 145)                       # same line: "step 150"
        self.assertEqual(node(5).lines[z["cursor"]].plain, "step 150")
        self.assertEqual(z["top"], top - 5)                      # and the view does not slide
        self.assertFalse(z["follow"])
        dash.proc_list(node(400), 120, 22, z, "proc:x:a1")                           # its line is gone: first line
        self.assertEqual(z["cursor"], 0)
        z.update(follow=True)
        dash.proc_list(node(410), 120, 22, z, "proc:x:a1")                           # following still tracks the end
        self.assertEqual(z["cursor"], 299)

    def test_trimmed_lines_are_counted(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "b.output"
            p.write_text("".join(f"line {i}\n" for i in range(305)))
            tail = d.LogTail(p); tail.poll()
            self.assertEqual((len(tail.lines), tail.dropped, tail.lines[0]), (300, 5, "line 5"))

    def test_user_messages_and_summary_only_replies_are_shown(self):
        rows = [
            {"timestamp": "2026-11-25T16:00:00Z", "message": {"role": "user", "content": [{"type": "text", "text": "update the demo"}]}},
            {"timestamp": "2026-11-25T16:00:01Z", "message": {"role": "user", "content": "<task-notification>x</task-notification>"}},
            {"timestamp": "2026-11-25T16:00:02Z", "message": {"role": "assistant", "content": [{"type": "thinking", "thinking": "Both changes are in."}]}},
            {"timestamp": "2026-11-25T16:00:03Z", "message": {"role": "assistant", "content": [{"type": "thinking", "thinking": ""}]}},
            {"type": "queue-operation", "operation": "enqueue", "timestamp": "2026-11-25T16:00:04Z", "content": "some messages get missed"},
            {"type": "queue-operation", "operation": "remove", "timestamp": "2026-11-25T16:00:05Z", "content": "some messages get missed"},
        ]
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a.jsonl"
            p.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
            tr = d.Transcript(p); tr.poll()
            self.assertEqual([(s[1], s[2]) for s in tr.steps],
                             [("you", "update the demo"), ("say", "Both changes are in."), ("you", "some messages get missed")])

    def test_markdown_in_what_was_said_is_styled_and_tool_text_is_not(self):
        th = d.THEMES["phosphor"]
        t = d.md_inline("The **gate** passed on `b34d8b8`; see [log](a/b.log). Globs a*b and **/x stay.", th["fg"], th)
        self.assertEqual(t.plain, "The gate passed on b34d8b8; see log. Globs a*b and **/x stay.")
        self.assertEqual([(s.start, s.end, str(s.style)) for s in t.spans],
                         [(4, 8, "bold"), (19, 26, th["code"]), (32, 35, "underline")])
        blk = d.md_block("## Next\n- run **it**\n```\nx = `y`\n```", th["fg"], th)
        self.assertEqual(blk.plain, "Next\n• run it\nx = `y`")     # inside a fence, text is verbatim
        rows = [{"timestamp": "2026-11-25T16:00:00Z", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": "u1", "name": "Bash", "input": {"description": "find", "command": "ls **/x"}},
            {"type": "text", "text": "Done: **ok**"}]}}]
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "a.jsonl"
            p.write_text(json.dumps(rows[0]) + "\n")
            tr = d.Transcript(p); tr.poll()
        dash = d.Dashboard.__new__(d.Dashboard); dash.set_theme("phosphor")
        tool, said = (dash.detail_lines(s[3], 60) for s in tr.steps)
        self.assertIn("ls **/x", "\n".join(l.plain for l in tool))          # a tool call is shown verbatim
        self.assertEqual([l.plain for l in said], ["Done: ok"])
        self.assertEqual(dash.steps_text(tr)[1].plain.split(" ", 1)[1], "• Done: ok")

    def test_a_pending_question_marks_the_session_and_blinks_until_answered(self):
        import os, time as t
        ask = {"timestamp": "2026-11-26T21:00:00Z", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": "q1", "name": "AskUserQuestion", "input": {"questions": [
                {"question": "Ship **it**?", "header": "Ship", "multiSelect": False,
                 "options": [{"label": "Yes", "description": "go"}, {"label": "No"}]}]}}]}}
        answer = {"message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "q1", "content": "Yes"}]}}
        with tempfile.TemporaryDirectory() as home:
            orig_home = os.environ.get("HOME"); os.environ["HOME"] = home
            try:
                sid = "11111111-2222-3333-4444-555555555555"
                sess = Path(home) / "proj" / sid; (sess / "tasks").mkdir(parents=True)
                tr = Path(home) / ".claude/projects/proj" / f"{sid}.jsonl"; tr.parent.mkdir(parents=True)
                tr.write_text(json.dumps(ask) + "\n")
                now = t.time(); os.utime(tr, (now - 3600, now - 3600))     # quiet for an hour: still asking
                self.assertTrue(d.pending_question(tr))
                self.assertEqual(d.session_state(sess, {sid}, now), "asking")
                trans = d.Transcript(tr); trans.poll()
                self.assertEqual(trans.asking["questions"][0]["header"], "Ship")
                dash = d.Dashboard.__new__(d.Dashboard); dash.set_theme("phosphor")
                lines, detail = dash.question_lines(trans.asking["questions"])
                self.assertEqual([l.plain for l in lines],
                                 ["? QUESTION FOR YOU · answer it in the Claude Code panel", "? [Ship] Ship it?",
                                  "   1. Yes — go", "   2. No"])
                self.assertIn("1. Yes — go", detail)
                dash.state, dash.sel = "asking", "other"
                n = d.Node("main", "main", "main session", None, "asking", 5, lines, [detail] * len(lines))
                with unittest.mock.patch.object(d.time, "time", return_value=0.0):
                    on = dash.panel({"main": n}, n, 8).border_style
                with unittest.mock.patch.object(d.time, "time", return_value=d.BLINK):
                    off = dash.panel({"main": n}, n, 8).border_style
                self.assertNotEqual(on, off)                                   # the box flips each half-cycle
                self.assertTrue(d.Style.parse(str(on)).reverse)                 # on: reverse video
                self.assertFalse(d.Style.parse(str(off)).reverse)
                with tr.open("a") as f:
                    f.write(json.dumps(answer) + "\n")
                trans.poll()
                self.assertIsNone(trans.asking)
                self.assertFalse(d.pending_question(tr))
                self.assertNotEqual(d.session_state(sess, {sid}, now), "asking")
            finally:
                os.environ["HOME"] = orig_home

    def test_every_theme_has_every_role(self):
        roles = set(d.THEMES["phosphor"])
        for name, th in d.THEMES.items():
            self.assertEqual(set(th), roles, name)



    def test_an_untimestamped_message_copy_is_not_a_step_and_a_repeated_call_still_shows(self):
        edit = lambda tid: {"type": "tool_use", "id": tid, "name": "Edit", "input": {"file_path": "/x/dashboard.py"}}
        rows = [
            {"type": "assistant", "timestamp": "2026-11-26T23:01:51Z", "message": {"role": "assistant", "content": [edit("e1")]}},
            {"type": "assistant", "timestamp": "2026-11-26T23:02:32Z", "message": {"role": "assistant", "content": [edit("e2")]}},
            {"type": "api-request-blob", "message": {"role": "assistant", "content": [{"type": "text", "text": "Fixing that"}, edit("e2")]}},
            {"type": "assistant", "timestamp": "2026-11-26T23:02:32Z", "message": {"role": "assistant", "content": [edit("e2")]}},
        ]
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.jsonl"
            p.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
            tr = d.Transcript(p); tr.poll()
        tools = [s for s in tr.steps if s[1] == "tool"]
        self.assertEqual(len(tools), 2)                          # e1 and e2, the copy and the repeat dropped
        self.assertTrue(all(s[0] for s in tools))                # every step has its time
        self.assertFalse(any(s[1] == "say" for s in tr.steps))   # the blob's text is not a step


class Prefs(unittest.TestCase):
    def test_settings_round_trip_and_bad_values_are_ignored(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "sub" / "prefs.json"
            self.assertEqual(d.load_prefs(p), {})                       # no file yet
            d.save_prefs({"theme": "amber", "tree_sidebar": True, "interval": 10, "active_only": True}, p)
            self.assertEqual(d.load_prefs(p), {"theme": "amber", "tree_sidebar": True, "interval": 10.0, "active_only": True})
            p.write_text(json.dumps({"theme": "nope", "view": "zoom", "interval": 3, "active_only": "yes"}))
            self.assertEqual(d.load_prefs(p), {})
            p.write_text("not json")
            self.assertEqual(d.load_prefs(p), {})
            p.write_text("[1, 2]")
            self.assertEqual(d.load_prefs(p), {})

    def test_a_flag_wins_over_the_saved_value_and_defaults_fill_the_rest(self):
        import argparse
        a = argparse.Namespace(theme="dos", view=None, interval=None, active_only=None)
        d.resolve_prefs(a, {"theme": "amber", "tree_sidebar": True})
        self.assertEqual((a.theme, a.tree_sidebar, a.interval, a.active_only), ("dos", True, 5.0, False))

    def test_key_changes_are_saved_only_when_main_asked(self):
        import argparse
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            with unittest.mock.patch.object(d, "PREFS", p):
                dash = d.Dashboard.__new__(d.Dashboard); dash.set_theme("phosphor")
                dash.sidebar, dash.interval, dash.active_only = False, 5.0, False
                dash.a = argparse.Namespace(remember=False, once=False)
                dash.remember()
                self.assertFalse(p.exists())                            # tests and --fresh never write
                dash.a = argparse.Namespace(remember=True, once=False)
                dash.set_theme("neon"); dash.sidebar = True   # (a process window open or not: the session window behind it)
                dash.remember()
                self.assertEqual(d.load_prefs(p), {"theme": "neon", "tree_sidebar": True, "interval": 5.0, "active_only": False,
                                                 "gauge_at": "top", "bell": True, "stale": 20.0, "context_window": None,
                                                 "attention": "all", **{k: True for k in d.BOOL_PREFS}, "system": "all",
                                                 "icons": "emoji",                  # the default icon set
                                                 "finish_alerts": "all", "motion": "full", "fps": 20, "screensaver": 10,
                                                 **{k: True for k in d.ANIM_PREFS}, "gradient": "static", "comet_speed": "slow", "comet_on": "output",
                                                 "spinner_style": "default", "sort": "started", "limits": "capped", "ended": "show", "mouse": True,
                                                 "system_style": "numbers", "mouse_focus": False, "wrap_details": True, "windows": {},
                                                 "messages": "rise", "title_every": "often", "keyset": "Default"})



def _hex_rgb(style: str, part: str = "fg"):
    """The colour of a style's foreground (or background) as an sRGB triple, or None if not hex."""
    from rich.style import Style
    st = Style.parse(style)
    c = st.color if part == "fg" else st.bgcolor
    return c.get_truecolor() if c is not None and c.triplet is not None else None


def _contrast(a, b) -> float:
    """WCAG contrast ratio of two sRGB triples."""
    def lum(c):
        ch = [v / 255 for v in c]
        ch = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in ch]
        return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


NEW_THEMES = ["solarized", "nord", "dracula", "gruvbox", "catppuccin", "paper", "contrast", "terminal"]
ROLES = {"bg", "fg", "dim", "main", "agent", "cmd", "wait", "done", "fail", "title", "warn", "code", "box"}
STATES = ("main", "agent", "cmd", "wait", "done", "fail")


class Themes(unittest.TestCase):
    def test_every_theme_has_every_role_and_parses(self):
        from rich.style import Style
        from rich import box
        self.assertEqual(d.PREF_DEFAULTS["theme"], "phosphor")
        self.assertEqual(list(d.THEMES)[0], "phosphor")
        for name in NEW_THEMES:
            self.assertIn(name, d.THEMES)
        for name, th in d.THEMES.items():
            with self.subTest(theme=name):
                self.assertEqual(set(th), ROLES)
                for role, v in th.items():
                    if role == "box":
                        self.assertTrue(hasattr(box, v), v)
                    elif v != "default":
                        Style.parse(v)              # raises on a bad colour or attribute
                base = "" if th["bg"] == "default" else f"{th['fg']} on {th['bg']}"
                Style.parse(base) if base else None

    def test_new_themes_keep_states_apart_and_text_readable(self):
        for name in NEW_THEMES:
            th = d.THEMES[name]
            with self.subTest(theme=name):
                states = [th[r] for r in STATES]
                self.assertEqual(len(set(states)), len(states))            # every state its own style
                self.assertNotIn(th["fail"], (th["fg"], th["dim"], th["warn"], th["title"]))
                bg = _hex_rgb(th["bg"]) if th["bg"] != "default" else None
                if bg is None:                                             # terminal: ANSI names only
                    continue
                self.assertGreaterEqual(_contrast(_hex_rgb(th["fg"]), bg), 4.5)
                for role in ("dim", "main", "agent", "cmd", "wait", "fail", "title", "warn"):
                    self.assertGreaterEqual(_contrast(_hex_rgb(th[role]), bg), 3.0, role)
                self.assertGreaterEqual(_contrast(_hex_rgb(th["done"]), bg), 2.5)   # done fades, still legible
                code_bg = _hex_rgb(th["code"], "bg") or bg
                self.assertGreaterEqual(_contrast(_hex_rgb(th["code"]), code_bg), 4.5)

    def test_terminal_theme_uses_the_terminal_palette(self):
        from rich.style import Style
        th = d.THEMES["terminal"]
        self.assertEqual(th["bg"], "default")
        for role in ("dim", "main", "agent", "cmd", "wait", "done", "fail", "warn"):
            c = Style.parse(th[role]).color
            self.assertTrue(c is not None and c.number is not None and c.number < 16, role)

    def test_t_cycles_through_every_theme_and_help_lists_them(self):
        dash = d.Dashboard.__new__(d.Dashboard); dash.set_theme("phosphor")
        dash.help, dash.picker, dash.order = False, None, []
        seen = [dash.theme]
        for _ in range(len(d.THEMES)):
            dash.key("t"); seen.append(dash.theme)
        self.assertEqual(seen[:-1], list(d.THEMES)); self.assertEqual(seen[-1], "phosphor")
        help_t = dict(r for _, rows in d.HELP for r in rows)["t"]
        for name in d.THEMES:
            self.assertIn(name, help_t); self.assertIn(name, d.__doc__)


def _reply(mid, inp, cw, cr, out, think=0, model="claude-opus-5-5", block="text"):
    return {"type": "assistant", "requestId": "r" + mid, "message": {
        "id": mid, "role": "assistant", "model": model, "content": [{"type": block}],
        "usage": {"input_tokens": inp, "cache_creation_input_tokens": cw, "cache_read_input_tokens": cr,
                  "output_tokens": out, "output_tokens_details": {"thinking_tokens": think}}}}


def _lines(*entries) -> bytes:
    return b"".join(json.dumps(e).encode() + b"\n" for e in entries)


class Gauges(unittest.TestCase):
    def test_context_window_selection(self):
        ci = d.context_info
        self.assertEqual((ci("claude-opus-5-5", 150_000).window, ci("claude-opus-5-5").window_src), (1_000_000, "model table"))
        self.assertEqual(ci("claude-opus-4-5", 10).window, 200_000)                  # the table, not the peak, decides
        self.assertEqual(ci("claude-sonnet-4-5-20250929").window, 200_000)           # a dated id
        self.assertEqual(ci("claude-sonnet-4-6[1m]").window, 1_000_000)              # [1m]: 1M
        self.assertEqual((ci("opus[1m]", 10).window, ci("opus[1m]").window_src), (1_000_000, "estimate"))
        self.assertEqual((ci("", 0).window, ci("", 0).window_src), (200_000, "estimate"))   # unknown: the small window
        self.assertEqual(ci("claude-new-9", 200_001).window, 1_000_000)              # unknown, already past 200k
        self.assertEqual(ci("opus[1m]", 900_000, override=400_000).window, 400_000)  # the setting wins

    def test_fill_thresholds(self):
        self.assertEqual(d.ctx_level(0.0), "fg")
        self.assertEqual(d.ctx_level(0.699), "fg")
        self.assertEqual(d.ctx_level(0.70), "warn")
        self.assertEqual(d.ctx_level(0.90), "warn")
        self.assertEqual(d.ctx_level(0.901), "fail")
        self.assertEqual(d.ctx_level(1.3), "fail")

    def test_compact_numbers(self):
        self.assertEqual([d.compact(n) for n in (0, 999, 1000, 4210, 48_213, 3_100_000, 12_400_000, 1_500_000_000)],
                         ["0", "999", "1k", "4.2k", "48k", "3.1M", "12M", "1.5B"])

    def test_usage_sums_appended_chunks_with_partial_line_and_noise(self):
        a = _reply("m1", 10, 1000, 0, 50, think=5)
        a2 = _reply("m1", 10, 1000, 0, 50, think=5, block="tool_use")   # same reply, next content block
        b = _reply("m2", 2, 100, 1010, 30)
        synth = _reply("s1", 0, 0, 0, 0, model="<synthetic>")
        user = {"type": "user", "message": {"role": "user", "content": "the word \"usage\" in text"}}
        blob = {"type": "api-request-blob", "message": {"role": "assistant", "usage": {"input_tokens": 999}}}
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "t.jsonl"
            first = _lines(a, a2, user) + b"not json \"usage\"\n" + _lines(blob)
            whole_b = _lines(b)
            p.write_bytes(first + whole_b[:25])            # b cut off mid-line
            u = d.Usage(p); u.poll()
            self.assertEqual((u.messages, u.out, u.thinking, u.tokens_in, u.last), (1, 50, 5, 1010, 1010))
            self.assertEqual(u.offset, len(first) + 25)
            with p.open("ab") as f:
                f.write(whole_b[25:] + _lines(synth))      # the rest of b, then a reply that used nothing
            u.poll()
            self.assertEqual((u.messages, u.out, u.thinking), (2, 80, 5))
            self.assertEqual((u.fresh_in, u.cache_write, u.cache_read), (12, 1100, 1010))
            self.assertEqual(u.last, 1112)                 # the last real reply, not the synthetic one
            self.assertAlmostEqual(u.hit_rate, 1010 / 2122)
            self.assertEqual(u.model, "claude-opus-5-5")
            self.assertEqual(u.buf, b"")
            # nothing new: nothing read; then a compaction: the next reply's context drops
            off = u.offset; u.poll(); self.assertEqual(u.offset, off)
            with p.open("ab") as f:
                f.write(_lines(_reply("m3", 5, 3000, 0, 10)))
            u.poll()
            self.assertEqual((u.last, u.peak, u.messages), (3005, 3005, 3))
            # truncated (a new file in its place): counted again from the start
            p.write_bytes(_lines(b))
            u.poll()
            self.assertEqual((u.messages, u.out, u.last), (1, 30, 1112))

    def test_usage_catches_up_over_several_polls(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "t.jsonl"
            p.write_bytes(_lines(*[_reply(f"m{i}", 1, 0, 100, 1) for i in range(50)]))
            u = d.Usage(p); u.CHUNK = 1000
            u.poll()
            self.assertFalse(u.caught_up); self.assertLess(u.messages, 50)
            for _ in range(100):
                u.poll()
            self.assertTrue(u.caught_up)
            self.assertEqual((u.messages, u.out, u.cache_read), (50, 50, 5000))

    def test_gauge_line_and_window_override(self):
        import argparse
        dash = d.Dashboard.__new__(d.Dashboard); dash.set_theme("solarized")
        dash.a = argparse.Namespace(context_window=None)
        u = d.Usage()
        u.feed(_lines(*[_reply(f"m{i}", 5, 150_000, 0, 2_000) for i in range(20)]))   # 3M in, 40k out
        u.feed(_lines(_reply("last", 0, 0, 124_000, 8_213)))                             # 124k
        n = d.Node("a1", "agent", "x", "main", "running", 0, usage=u)
        # Opus 5.5, no autoCompactWindow: 1M window, auto-compact at 1M - 20k - 13k = 967k; 124k is 13 %
        self.assertEqual(dash.gauge_line(n).plain, "ctx ▓░░░░░░░ 13% · out 48k · in 3.1M · cache 4%")
        self.assertEqual(dash.ctx_text(n).spans[-1].style, dash.th["fg"])
        dash.a.context_window = 200_000                              # the setting: 200k, compacts at 167k; 74 %, warn
        self.assertIn(" 74%", dash.gauge_line(n).plain)
        self.assertEqual(dash.ctx_text(n).spans[-1].style, dash.th["warn"])
        dash.a.context_window = 150_000                              # compacts at 117k: past it, fail-style, 100 %
        self.assertIn(" 100%", dash.gauge_line(n).plain)
        self.assertEqual(dash.ctx_text(n).spans[-1].style, dash.th["fail"])
        dash.a.context_window = None
        n.model = "opus[1m]"                                         # the agent's meta says 1M
        self.assertIn(" 13%", dash.gauge_line(n).plain)
        full = dash.gauge_full(n)
        self.assertEqual(len(full), 3)
        self.assertIn("124,000 of 967,000 tokens to auto-compact", full[0].plain)
        self.assertIn("window 1,000,000", full[0].plain)
        self.assertIn("ctx source: window from estimate", full[2].plain)
        # not a Claude transcript, or no replies yet: no gauge
        self.assertIsNone(dash.gauge_line(d.Node("b1", "shell", "gate", "main", "running", 0)))
        self.assertIsNone(dash.gauge_line(d.Node("a2", "agent", "y", "main", "running", 0, usage=d.Usage())))
        self.assertEqual(dash.box_lines({}, d.Node("b1", "shell", "gate", "main", "running", 0))[0], [])

    def test_the_gauge_sits_right_aligned_in_the_top_border_and_shortens_to_fit(self):
        import argparse
        from rich.console import Console
        dash = d.Dashboard.__new__(d.Dashboard); dash.set_theme("mono")
        dash.a = argparse.Namespace(context_window=None)
        dash.sel = "x"
        u = d.Usage()
        u.feed(_lines(*[_reply(f"m{i}", 5, 150_000, 0, 2_000) for i in range(20)]))
        u.feed(_lines(_reply("last", 0, 0, 124_000, 8_213)))
        n = d.Node("a1", "agent", "Review", "main", "running", 0, [Text("hello")], usage=u)

        def top(width: int) -> str:
            con = Console(width=width, record=True, color_system=None, file=io.StringIO())
            con.print(dash.panel({"a1": n}, n, 5))
            return con.export_text().splitlines()[0]

        wide = top(100)
        self.assertEqual(len(wide), 100)
        self.assertTrue(wide.endswith("ctx ▓░░░░░░░ 13% · out 48k · in 3.1M · cache 4%  -+"), wide)
        self.assertIn("Review", wide)
        self.assertNotIn("ctx", dash.box_lines({}, n)[1][0].plain)       # no longer a body line
        narrow = top(36)
        self.assertEqual(len(narrow), 36)
        self.assertIn("Review", narrow)
        self.assertRegex(narrow, r"ctx (▓|░)*\s?\d+%  -\+$")                 # a shorter form that fits
        self.assertNotIn("ctx", top(16))                                 # no room: the title alone

        def bottom(width: int) -> str:
            con = Console(width=width, record=True, color_system=None, file=io.StringIO())
            con.print(dash.panel({"a1": n}, n, 5))
            return con.export_text().splitlines()[-1]

        dash.gauge_at = "bottom"                                         # g: bottom border, left
        self.assertNotIn("ctx", top(100))
        low = bottom(100)
        self.assertEqual(len(low), 100)
        self.assertTrue(low.startswith("+-  ctx ▓░░░░░░░ 13% · out 48k · in 3.1M · cache 4% -"), low)
        self.assertIn(n.sub(), low)                                      # the status stays, right-aligned
        dash.gauge_at = "off"
        self.assertNotIn("ctx", top(100) + bottom(100))

    def test_g_cycles_the_gauge_position_and_it_is_saved(self):
        dash = d.Dashboard.__new__(d.Dashboard)
        dash.help, dash.gauge_at = False, "top"
        dash.remember = lambda: None
        seen = []
        for _ in range(3):
            dash.key("g"); seen.append(dash.gauge_at)
        self.assertEqual(seen, ["bottom", "off", "top"])
        # The real key path: the decoder must hand g through as "g", not as a
        # navigation key (it once mapped g to "home", so g never reached the gauge).
        self.assertEqual(d.KEYS.get(b"g", b"g".decode()), "g")
        self.assertEqual(d.KEYS.get(b"G"), "end")
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            p.write_text(json.dumps({"gauge_at": "bottom"}))
            self.assertEqual(d.load_prefs(p)["gauge_at"], "bottom")
            p.write_text(json.dumps({"gauge_at": "sideways"}))
            self.assertNotIn("gauge_at", d.load_prefs(p))

    def test_every_theme_renders_a_frame_with_gauges(self):
        import argparse
        from rich.console import Console
        with tempfile.TemporaryDirectory() as t:
            tp = Path(t) / "s.jsonl"
            tp.write_bytes(_lines({"timestamp": "2026-11-25T16:00:00Z", "message": {"role": "assistant", "content": [
                {"type": "text", "text": "hello `code` **bold**"}]}}, _reply("m1", 1, 10, 150_000, 99)))
            for name in d.THEMES:
                with self.subTest(theme=name):
                    dash = d.Dashboard.__new__(d.Dashboard); dash.set_theme(name)
                    dash.a = argparse.Namespace(context_window=None)
                    dash.sel = "a1"
                    u = d.Usage(tp); u.poll()
                    # (a subagent's box: the main session's box in the grid leaves its figures to its window's
                    # title line, phase 1 of the workspace redesign)
                    n = d.Node("a1", "agent", "an agent", "main", "running", 0, [Text("x")], usage=u)
                    out = io.StringIO()
                    Console(file=out, width=100, height=12, force_terminal=True, color_system="truecolor").print(
                        dash.panel({"a1": n}, n, 6))
                    self.assertIn("ctx", out.getvalue()); self.assertIn("16%", out.getvalue())   # 150,011 of 967k


def _settings_dash(theme="phosphor", **a_kw):
    """A Dashboard with no session behind it, set up for the settings screen."""
    import argparse
    dash = d.Dashboard.__new__(d.Dashboard); dash.set_theme(theme)
    dash.help, dash.picker, dash.settings, dash.order, dash.sel = False, None, None, [], "main"
    dash.interval, dash.active_only, dash.gauge_at, dash.paused, dash.force = 5.0, False, "top", False, False
    a = dict(remember=False, once=False, bell=True, stale=20.0, context_window=None, run_only={}, attention="all")
    a.update(a_kw)
    dash.a = argparse.Namespace(**a)
    return dash


def _proc_window(dash, nid="a1"):
    """A process window (zoom since redesign phase 2) on a made-up process of the dashboard's, maximized, in front."""
    dash._ns = {**(dash.__dict__.get("_ns") or {}), nid: d.Node(nid, "agent", "a", "main", "running", 0, [Text("x")], ["x"])}
    wid = dash.open_proc(nid)
    assert wid is not None
    return wid

class Settings(unittest.TestCase):
    def test_o_and_comma_open_it_from_grid_tree_and_zoom_and_q_closes_it_without_quitting(self):
        for view in ("grid", "tree", "zoom"):
            for opener in ("o", ","):
                with self.subTest(view=view, opener=opener):
                    dash = _settings_dash(); dash.sidebar = dash.side_focus = view == "tree"
                    wid = _proc_window(dash) if view == "zoom" else None   # zoom: a process window (redesign phase 2)
                    self.assertTrue(dash.key(opener)); self.assertEqual(dash.settings, {"i": 0})
                    self.assertEqual((dash.sidebar, dash.proc_windows()), (view == "tree", [wid] if wid else []))
        for closer in ("esc", "o", ",", "q", "Q"):
            with self.subTest(closer=closer):
                dash = _settings_dash(); dash.key("o")
                self.assertTrue(dash.key(closer))                        # never quits while it is open
                self.assertIsNone(dash.settings)
        dash = _settings_dash()
        self.assertFalse(dash.key("q"))                                  # closed: q quits as before

    def test_it_does_not_open_over_the_session_list_or_help_and_help_opens_over_it(self):
        dash = _settings_dash(); dash.picker = {"rows": [{"tasks": 1}], "i": 0}
        dash.preview_session = lambda tasks: None
        dash.key("o"); self.assertIsNone(dash.settings); self.assertIsNotNone(dash.picker)
        dash = _settings_dash(); dash.help = True
        dash.key("o"); self.assertTrue(dash.help); self.assertIsNone(dash.settings)    # floating help ignores o (D2)
        dash.key("esc"); self.assertFalse(dash.help)
        dash.key("o"); dash.key("down")
        dash.key("?"); self.assertTrue(dash.help)
        dash.key("x"); self.assertTrue(dash.help)
        dash.key("esc"); self.assertFalse(dash.help)
        self.assertEqual((dash.settings["i"], dash.settings.get("head"), dash.settings_searching()), (1, None, False))   # back to it

    def test_up_down_select_a_row_and_stop_at_the_ends_tab_wraps(self):
        dash = _settings_dash(); dash.key("o")
        dash.key("up"); self.assertEqual(dash.settings["i"], 0)
        dash.key("down"); dash.key("j"); self.assertEqual(dash.settings["i"], 2)
        dash.key("k"); self.assertEqual(dash.settings["i"], 1)
        for _ in range(len(d.SETTINGS) + 2):
            dash.key("down")
        self.assertEqual(dash.settings["i"], len(d.SETTINGS) - 1)
        self.assertTrue(dash.settings_wraps("next"))   # Tab past the last section: on to the next window (tab_ring)
        dash.key("prev"); self.assertEqual(dash.settings.get("head"), d.SETTING_SECTIONS[-1][0])   # Shift+Tab: its heading
        dash.key("prev"); self.assertEqual(dash.settings.get("head"), d.SETTING_SECTIONS[-2][0])   # section to section
        dash.key("next"); self.assertEqual(dash.settings.get("head"), d.SETTING_SECTIONS[-1][0])

    def test_right_and_left_cycle_every_row_with_wrap_and_apply_it_at_once(self):
        expect = {   # the values a right press steps through from the default, back to the start
            "theme": list(d.THEMES)[1:] + ["phosphor"],
            "tree_sidebar": [True, False],
            "sort": ["activity", "started"],
            "ended": ["hide", "show"],
            "limits": ["uncapped", "capped"],
            "icons": ["ascii", "emoji", "symbols"],                        # a test's Dashboard draws the symbols
            "gauge_at": ["bottom", "off", "top"],
            "interval": [10, 30, 1, 2, 5],
            "hide": [30.0, 60.0, math.inf, 0, 5.0, 10.0],               # after 20 min (default) … never, at once … back
            "attention": ["questions", "off", "all"],
            "bell": [False, True],
            "context_window": [200_000, 1_000_000, None],
            **{k: [False, True] for k in d.BOOL_PREFS},
            "system": ["header", "off", "all"],
            "system_style": ["percent", "bars", "numbers"],
            "finish_alerts": ["failures", "off", "all"],
            "motion": ["reduced", "off", "full"],
            "fps": [30, 60, 120, 10, 20],
            "anim_spinner": [False, True],
            "spinner_style": [*list(d.motion_fx.SPINNER_STYLES)[1:], "default"],   # under the Spinners row
            "comet": ["off", "focus", "output"],                         # one row: off | focus | output (default output)
            "comet_speed": ["medium", "fast", "slow"],
            **{k: [False, True] for k in d.ANIM_PREFS if k not in ("anim_spinner", "anim_comet", "anim_title")},
            "title": ["sometimes", "rarely", "off", "often"],            # one row: off | often | sometimes | rarely (default often)
            "screensaver": [20, 0, 5, 10],
            "gradient": ["rotating", "off", "static"],
            "mouse": [False, True],
            "mouse_focus": [True, False],
            "wrap_details": [False, True],
            "messages": ["toast", "marquee", "keys", "rise"],
        }
        state = {"theme": lambda x: x.theme, "tree_sidebar": lambda x: x.sidebar, "icons": lambda x: x.a.icons, "gauge_at": lambda x: x.gauge_at,
                 "interval": lambda x: x.interval, "hide": lambda x: x.setting_value("hide"),
                 "attention": lambda x: x.a.attention,
                 "bell": lambda x: x.a.bell, "context_window": lambda x: x.a.context_window,
                 **{k: (lambda x, k=k: getattr(x.a, k)) for k in d.BOOL_PREFS}, "system": lambda x: x.a.system,
                 "finish_alerts": lambda x: x.a.finish_alerts, "motion": lambda x: x.a.motion,
                 "fps": lambda x: x.a.fps, **{k: (lambda x, k=k: getattr(x.a, k)) for k in d.ANIM_PREFS},
                 "screensaver": lambda x: x.a.screensaver, "gradient": lambda x: x.a.gradient,
                 "comet_speed": lambda x: x.a.comet_speed, "comet": lambda x: x.setting_value("comet"), "mouse": lambda x: x.a.mouse,
                 "spinner_style": lambda x: x.a.spinner_style, "sort": lambda x: x.a.sort, "limits": lambda x: x.a.limits,
                 "ended": lambda x: x.a.ended, "system_style": lambda x: x.a.system_style,
                 "mouse_focus": lambda x: x.a.mouse_focus, "wrap_details": lambda x: x.a.wrap_details,
                 "messages": lambda x: x.a.messages, "title": lambda x: x.setting_value("title")}
        self.assertEqual(sorted(k for k, *_ in d.SETTINGS), sorted(expect))      # every row
        self.assertEqual([k for k, *_ in d.SETTINGS], [k for _, keys in d.SETTING_SECTIONS for k in keys])   # in section order
        for row, (key, *_) in enumerate(d.SETTINGS):
            with self.subTest(key=key):
                dash = _settings_dash(); dash.key("o")
                for _ in range(row):
                    dash.key("down")
                seen = []
                for k in ["right", "l", "enter"] * len(expect[key]):
                    if len(seen) == len(expect[key]):
                        break
                    dash._ns = "stale"
                    dash.key(k); seen.append(state[key](dash))
                    self.assertIsNone(dash._ns)                          # the boxes are rebuilt for the preview
                self.assertEqual(seen, expect[key])
                dash.key("left"); self.assertEqual(state[key](dash), expect[key][-2])   # left wraps back
                dash.key("h"); self.assertEqual(state[key](dash), expect[key][-3 % len(expect[key])])

    def test_the_theme_row_goes_through_set_theme(self):
        dash = _settings_dash(); dash.key("o")
        with unittest.mock.patch.object(dash, "set_theme", wraps=dash.set_theme) as st:
            dash.key("right")
        st.assert_called_once_with("amber")
        self.assertEqual(dash.th, d.THEMES["amber"]); self.assertEqual(dash.theme, "amber")
        dash.key("left"); self.assertEqual(dash.theme, "phosphor")

    def test_the_process_tree_row_with_a_process_window_in_front_changes_the_sidebar_behind_it(self):
        # (zoom was a view until redesign phase 2: the row changed where its Esc went back to)
        dash = _settings_dash()
        wid = _proc_window(dash)
        dash.key("o"); dash.key("down"); dash.key("right")
        self.assertEqual((dash.sidebar, dash.proc_windows()), (True, [wid]))
        self.assertRegex(_render(dash.settings_panel()), re.escape("‹ on") + " +›")

    def test_a_flag_value_off_the_list_is_shown_and_moves_to_the_nearest_listed_one(self):
        cases = [("stale", 7.0, 10.0, 5.0, "after 7 min"), ("stale", 90.0, math.inf, 60.0, "after 90 min"),   # the Hide finished row (→ never)
                 ("context_window", 500_000, 1_000_000, 200_000, "500k"), ("interval", 3.0, 5, 2, "3 s")]
        for key, flag, right, left, shown in cases:
            for k, want in (("right", right), ("left", left)):
                with self.subTest(key=key, flag=flag, k=k):
                    dash = _settings_dash()
                    if key == "interval":
                        dash.interval = flag
                    else:
                        setattr(dash.a, key, flag); dash.a.run_only = {key: d.PREF_DEFAULTS[key]}
                    dash.key("o")
                    self.assertRegex(_render(dash.settings_panel()), re.escape(f"‹ {shown}") + " +›")
                    row = "hide" if key == "stale" else key                    # --stale is Hide finished's delay
                    while d.SETTINGS[dash.settings["i"]][0] != row:
                        dash.key("down")
                    dash.key(k)
                    self.assertEqual(dash.setting_value(row), want)

    def test_load_prefs_keeps_valid_new_settings_and_drops_bad_ones(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            d.save_prefs({"bell": False, "stale": 60, "context_window": 1_000_000}, p)
            self.assertEqual(d.load_prefs(p), {"bell": False, "stale": 60.0, "context_window": 1_000_000})
            d.save_prefs({"context_window": None}, p)
            self.assertEqual(d.load_prefs(p), {"context_window": None})       # null = auto, kept
            for bad in ({"bell": "no"}, {"bell": 0}, {"stale": 7}, {"stale": True}, {"stale": "20"},
                        {"context_window": 500_000}, {"context_window": "1M"}, {"context_window": True}):
                with self.subTest(bad=bad):
                    p.write_text(json.dumps(bad))
                    self.assertEqual(d.load_prefs(p), {})

    def test_every_change_is_saved_and_loads_back(self):
        import argparse
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            with unittest.mock.patch.object(d, "PREFS", p):
                dash = _settings_dash(remember=True); dash.key("o")
                for _ in range(len(d.SETTINGS)):
                    dash.key("right"); dash.key("down")
                self.assertEqual(d.load_prefs(p), {"theme": "amber", "tree_sidebar": True, "gauge_at": "bottom", "interval": 10.0,
                                                   "active_only": False, "attention": "questions", "bell": False,   # hide: 20 → after 30 min
                                                   "stale": 30.0, "context_window": 200_000,
                                                   **{k: False for k in d.BOOL_PREFS}, "system": "header", "icons": "ascii",
                                                   "finish_alerts": "failures", "motion": "reduced", "fps": 30,
                                                   **{k: False for k in d.ANIM_PREFS}, "screensaver": 20, "gradient": "rotating",
                                                   "comet_speed": "medium", "comet_on": "output", "spinner_style": "arc",   # Comet output → off: where stays
                                                   "sort": "activity", "limits": "uncapped", "ended": "hide", "mouse": False,
                                                   "system_style": "percent", "mouse_focus": True, "wrap_details": False, "windows": {},
                                                   "messages": "toast", "anim_title": True, "title_every": "sometimes",
                                                   "keyset": "Default"})   # Title name often → sometimes
                a = argparse.Namespace(theme=None, view=None, interval=None, active_only=None, gauge_at=None,
                                       bell=None, stale=None, context_window=None)
                d.resolve_prefs(a, d.load_prefs(p))                          # the next start picks them up
                self.assertEqual((a.bell, a.stale, a.context_window, a.run_only), (False, 30.0, 200_000, {}))

    def test_fresh_and_once_never_write(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            with unittest.mock.patch.object(d, "PREFS", p):
                for kw in (dict(remember=False), dict(remember=True, once=True)):   # --fresh, --once
                    dash = _settings_dash(**kw); dash.key("o")
                    for _ in range(len(d.SETTINGS)):
                        dash.key("right"); dash.key("down")
                    self.assertFalse(p.exists(), kw)
        dash = _settings_dash(remember=False); dash.key("o")
        self.assertIn("not saved (--fresh)", _render(dash.settings_panel()))
        dash = _settings_dash(remember=True); dash.key("o")
        self.assertIn("saved automatically", _render(dash.settings_panel()))

    def test_a_run_only_flag_is_not_saved_until_changed_on_the_settings_screen(self):
        import argparse
        a = argparse.Namespace(theme=None, view=None, interval=None, active_only=None, gauge_at=None,
                               bell=False, stale=None, context_window=None)   # --no-bell
        d.resolve_prefs(a, {"bell": True, "stale": 30.0})
        self.assertEqual((a.bell, a.stale, a.run_only), (False, 30.0, {"bell": True}))   # the flag wins this run
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            with unittest.mock.patch.object(d, "PREFS", p):
                dash = _settings_dash(remember=True, bell=False, stale=30.0, run_only=dict(a.run_only))
                self.assertIn("--no-bell · this run only", _render(dash.settings_panel()))
                dash.key("t")                                            # another change saves...
                self.assertTrue(d.load_prefs(p)["bell"])                 # ...the saved bell, not the flag's
                dash.key("o")
                while d.SETTINGS[dash.settings["i"]][0] != "bell":
                    dash.key("down")
                dash.key("right"); dash.key("right")                     # off → on → off, chosen here
                self.assertFalse(d.load_prefs(p)["bell"])
                self.assertNotIn("this run only", _render(dash.settings_panel()))

    def test_the_old_one_key_shortcuts_still_work(self):
        dash = _settings_dash(); dash.remember = lambda: None
        dash.key("t"); dash.key("v"); dash.key("g"); dash.key("f"); dash.key("}")
        self.assertEqual((dash.theme, dash.sidebar, dash.gauge_at, dash.active_only, dash.interval),
                         ("amber", True, "bottom", True, 2))
        self.assertIsNone(dash.settings)

    def test_the_overlay_renders_centred_over_the_boxes_in_every_theme(self):
        from rich.console import Console
        for name in d.THEMES:
            with self.subTest(theme=name):
                dash = _settings_dash(name, context_window=None); dash.key("o"); dash.key("down")
                n = d.Node("main", "main", "main session", None, "active", 0, [Text(f"row {i}") for i in range(30)])
                con = Console(width=100, height=24, record=True, file=io.StringIO(), force_terminal=True,
                              color_system="truecolor")
                w, h = dash.settings_size(20, 84)   # the rows scroll to fit; narrower than the 100 columns, so the box shows
                con.print(d.Overlay(dash.panel({"main": n}, n, 24), dash.settings_panel(h, w), w, h), height=24)
                text = con.export_text()
                lines = text.splitlines()
                self.assertEqual(len(lines), 24)
                self.assertIn("main session", lines[0])                  # the box behind shows around it
                self.assertIn("row 29", text)
                for want in ("settings", f"‹ {name} ›", "▶ Process tree", "‹ off ›", "‹ top ›", "‹ 5 s ›", "‹ after 20 min ›",
                             "‹ on ›", "‹ auto ›", d.SETTINGS[1][3], "Display", "Boxes",
                             "settings · not saved (--fresh)", "↑↓ move · Tab group · ←→ change · / search", "Esc close"):
                    self.assertIn(want, re.sub(r" +›", " ›", text))             # values are padded to one width
                x, y = (100 - w) // 2, (24 - h) // 2
                self.assertIn("settings", lines[y][x:x + w])             # centred: its top border
                self.assertNotEqual(lines[y + 2][x], " ")                # its left border, then the first row
                self.assertIn("Display", lines[y + 2][x:x + w])         # the first section's heading, then its rows
                self.assertIn("Theme", lines[y + 3][x:x + w])
                self.assertIn("row", lines[y + 2][:x])                   # box text still left of it

    def test_the_keys_line_help_docstring_and_skill_mention_it(self):
        keys = dict(r for _, rows in d.HELP for r in rows)
        self.assertIn("o  or  ,", keys); self.assertIn("settings", keys["o  or  ,"])
        self.assertIn("o (or ,) settings", d.__doc__)
        skill = (Path(d.__file__).resolve().parents[1] / "skills" / "dashboard" / "SKILL.md").read_text()
        self.assertIn("`o`", skill)
        dash = _settings_dash()
        dash.tasks, dash.deploys, dash.page, dash.per_page = Path("/tmp/abcdefgh-x/tasks"), {}, 0, []
        dash._ns = {"main": d.Node("main", "main", "main session", None, "active", 0, [Text("x")])}
        with unittest.mock.patch.object(d.Dashboard, "lock_line", return_value=None):
            self.assertIn("o settings", _render(dash.render(120, 30, fresh=False), 120, 30))   # the grid's keys row
            dash.settings = {"i": 0}
            text = _render(dash.render(120, 30, fresh=False), 120, 30)
        self.assertRegex(text, re.escape("‹ phosphor") + " +›")                               # through the real render path


def _render(renderable, width=100, height=None) -> str:
    from rich.console import Console
    con = Console(width=width, height=height or 40, record=True, file=io.StringIO(), color_system=None)
    con.print(renderable, height=height)
    return con.export_text()


if __name__ == "__main__":
    unittest.main()
