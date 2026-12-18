"""Phase 3: system indicators in the header, CPU and memory on command boxes (fixtures, never the live /proc)."""
import io, json, math, os, re, sys, tempfile, unittest, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard as d
from rich.text import Text
from test_attention import REAL_SAMPLE, Session, SessionCase, _render

CLK = os.sysconf("SC_CLK_TCK")
STAT = "cpu  1000 0 500 8000 500 0 0 0 0 0\ncpu0 1 2 3 4 5 6 7 8\nintr 1\nbtime 1000\n"
MEMINFO = "MemTotal:       16000000 kB\nMemFree:  100 kB\nMemAvailable:    4000000 kB\n"


def stat_line(pid, ppid, ticks, start=0):
    return f"{pid} (x) y) S {ppid} 0 0 0 0 0 0 0 0 0 {ticks} 0 0 0 20 0 1 0 {start} 0 0\n"


def fake_proc(root: Path, procs: dict) -> Path:
    """procs: pid -> (ppid, ticks, start, rss kB or None)."""
    proc = root / "proc"
    proc.mkdir(exist_ok=True)
    (proc / "stat").write_text(STAT)
    (proc / "meminfo").write_text(MEMINFO)
    (proc / "loadavg").write_text("2.34 1.00 0.50 1/100 999\n")
    for old in [p for p in proc.iterdir() if p.name.isdigit()]:
        for f in old.iterdir():
            f.unlink()
        old.rmdir()
    for pid, (ppid, ticks, start, rss) in procs.items():
        p = proc / str(pid); p.mkdir()
        (p / "stat").write_text(stat_line(pid, ppid, ticks, start))
        (p / "status").write_text("Name: x\n" + (f"VmRSS:\t  {rss} kB\n" if rss is not None else ""))
    return proc


class Parsing(unittest.TestCase):
    def test_cpu_line_and_delta(self):
        self.assertEqual(d.parse_cpu(STAT), (1500, 10000))
        self.assertAlmostEqual(d.cpu_percent((1500, 10000), (1800, 10400)), 75.0)
        self.assertIsNone(d.cpu_percent(None, (1, 2)))
        self.assertIsNone(d.cpu_percent((1, 10), (1, 10)))                  # no time passed
        self.assertEqual(d.cpu_percent((0, 0), (5, 3)), 100.0)              # clamped
        self.assertIsNone(d.parse_cpu("intr 1\n")); self.assertIsNone(d.parse_cpu("cpu  a b c"))

    def test_meminfo_loadavg_disk(self):
        self.assertEqual(d.parse_meminfo(MEMINFO), (12_000_000 * 1024, 16_000_000 * 1024))
        self.assertIsNone(d.parse_meminfo("MemTotal: 5 kB\n"))
        self.assertEqual(d.parse_loadavg("2.34 1 0.5 1/2 3"), 2.34); self.assertIsNone(d.parse_loadavg(""))
        fake = unittest.mock.Mock(f_blocks=1000, f_bfree=300, f_bavail=200, f_frsize=4096)
        with unittest.mock.patch.object(d.os, "statvfs", return_value=fake):
            self.assertAlmostEqual(d.disk_percent("/x"), 700 / 900 * 100)
        self.assertIsNone(d.disk_percent("/no/such/path/here"))

    def test_pid_stat_and_status(self):
        self.assertEqual(d.parse_pid_stat(stat_line(7, 3, 42, 99)), (3, 42, 99))   # a ')' inside the name
        self.assertIsNone(d.parse_pid_stat("garbage"))
        self.assertEqual(d.parse_vmrss("Name: a\nVmRSS:\t 2048 kB\n"), 2048 * 1024)
        self.assertEqual(d.parse_vmrss("Name: kthread\n"), 0)

    def test_thresholds(self):
        self.assertEqual([d.sys_level("cpu", v) for v in (84.9, 85, 99)], ["fg", "warn", "warn"])
        self.assertEqual([d.sys_level("mem", v) for v in (84, 85, 94.9, 95)], ["fg", "warn", "warn", "fail"])
        self.assertEqual([d.sys_level("disk", v) for v in (10, 90, 97)], ["fg", "warn", "fail"])


class Sampling(unittest.TestCase):
    def stats(self, t, procs=None) -> d.SysStats:
        proc = fake_proc(Path(t), procs or {})
        return d.SysStats(proc=proc, home=t, windows_drive=str(Path(t) / "no-drive"))

    def test_header_forms_shorten_load_first_then_labels(self):
        with tempfile.TemporaryDirectory() as t:
            st = self.stats(t)
            st.sample()
            self.assertIsNone(st.cpu)                                          # one sample: no CPU yet
            (st.proc / "stat").write_text(STAT.replace("cpu  1000 0 500 8000 500", "cpu  1300 0 500 8600 600"))
            st.sample()
            self.assertAlmostEqual(st.cpu, 30.0)                               # 300 busy of 1000
            st.disk, st.win_disk = 78.4, 96.0
            th = d.THEMES["mono"]
            forms = [f.plain for f in st.forms(th)]
            self.assertEqual(forms, ["cpu 30% load 2.3 · mem 11.4/15.3G · disk 78% · C: drive 96%",
                                     "cpu 30% · mem 11.4/15.3G · disk 78% · C: drive 96%",
                                     "cpu 30% · mem 11.4/15.3G · disk 78%",
                                     "30% · 11.4/15.3G · 78%"])
            styles = {s.style for s in st.forms(th)[0].spans}
            self.assertIn(th["fail"], styles)                                  # C: at 96 %: fail
            self.assertIn(th["fg"], styles)
            self.assertFalse(st.win_ok)                                        # no drive mounted: skipped

    def test_system_style_numbers_percent_or_bars(self):
        """System style: memory used/total, a percent, or the tree's ctx meter before each percent;
        bars falls back to percents, then the shorter forms, when the header is narrow."""
        with tempfile.TemporaryDirectory() as t:
            st = self.stats(t)
            st.sample()
            (st.proc / "stat").write_text(STAT.replace("cpu  1000 0 500 8000 500", "cpu  1300 0 500 8600 600"))
            st.sample()
            st.disk, st.win_disk = 78.4, 96.0
            th = d.THEMES["mono"]
            pct = st.forms(th, style="percent")[0].plain
            self.assertRegex(pct, r"^cpu 30% load 2.3 · mem \d+% · disk 78% · C: drive 96%$")
            dash = d.Dashboard.__new__(d.Dashboard)
            dash.th, dash.a = th, None
            bars = [f.plain for f in st.forms(th, style="bars", meter=dash.sys_meter)]
            self.assertRegex(bars[0], r"^cpu ▓░░░ 30% load 2.3 · mem [▓░]{4} \d+% · disk ▓▓▓░ 78% · C: drive ▓▓▓▓ 96%$")
            self.assertIn(st.forms(th, style="percent")[2].plain, bars)       # the fallback: percents, no bars
            self.assertEqual(bars[-1], "30% · " + pct.split("mem ")[1].split(" ·")[0] + " · 78%")

    def test_process_figures_sum_descendants_and_vanished_pids_are_silent(self):
        with tempfile.TemporaryDirectory() as t:
            procs = {10: (1, 100, 0, 1000), 11: (10, 50, 0, 2000), 12: (11, 10, 0, None), 20: (1, 999, 0, 50000)}
            st = self.stats(t, procs)
            st.sample()
            first = st.proc_figures({"b1": [10], "gone": [77]}, now=5000.0)
            self.assertEqual(first, {"b1": (None, 3000 * 1024)})               # no CPU on the first sample; 20 is not in it
            # 2 s later: 10 used 1 s of CPU, 11 used 2 s, 12 vanished, 13 started meanwhile and used 0.5 s
            procs = {10: (1, 100 + CLK, 0, 1000), 11: (10, 50 + 2 * CLK, 0, 2000), 13: (10, CLK // 2, 4500 * CLK, 500),
                     20: (1, 999, 0, 50000)}
            fake_proc(Path(t), procs)
            cpu, rss = st.proc_figures({"b1": [10]}, now=5002.0)["b1"]
            self.assertAlmostEqual(cpu, 100 * (1 + 2 + (CLK // 2) / CLK) / 2, places=3)
            self.assertEqual(rss, 3500 * 1024)
            fake_proc(Path(t), {20: (1, 999, 0, 1)})
            self.assertEqual(st.proc_figures({"b1": [10, 11]}, now=5004.0), {})   # every process gone: nothing


class Rendering(SessionCase):
    def shell_node(self, proc=(140.0, int(1.2 * 2 ** 30))):
        return d.Node("b1", "shell", "Run the gate", "main", "running", 3, [Text("line")], pids=[10], proc=proc)

    def test_a_command_box_shows_cpu_and_memory_and_the_setting_hides_it(self):
        s = self.session()
        n = self.shell_node()
        ns = {"main": d.Node("main", "main", "main session", None, "active", 0, [Text("x")]), "b1": n}
        self.assertIn("cpu 140% · 1.2G", _render(s.dash.panel(ns, n, 5), 120).splitlines()[0])
        self.assertIn("140% 1.2G", _render(s.dash.panel(ns, n, 5), 36).splitlines()[0])   # shorter when narrow
        n.proc = (None, 300 * 2 ** 20)
        self.assertIn("300M", _render(s.dash.panel(ns, n, 5), 120).splitlines()[0])
        for level in ("header", "off"):
            s.dash.a.system = level
            self.assertNotIn("300M", _render(s.dash.panel(ns, n, 5), 120))

    def test_header_segment_in_every_theme_fits_and_shortens(self):
        for name in d.THEMES:
            with self.subTest(theme=name):
                with tempfile.TemporaryDirectory() as t:
                    s = Session(t, theme=name)
                    try:
                        st = d.SysStats(proc=fake_proc(Path(t), {}), home=t, windows_drive=str(Path(t) / "none"))
                        REAL_SAMPLE(st); st.cpu, st.disk = 91.0, 50.0
                        s.dash.sys = st
                        forms = [f.plain for f in st.forms(s.dash.th)]
                        seen = []
                        with unittest.mock.patch.object(d.SysStats, "sample", lambda self: None):
                            s.nodes()
                            for w in range(260, 60, -2):
                                row = _render(s.dash.render(w, 30, fresh=False), w, 30).splitlines()[-1]
                                shown = next((i for i, f in enumerate(forms) if row.rstrip(" ─-═━┘+╝┛╯").endswith(f)), None)
                                if shown is None:
                                    self.assertNotIn("11.4", row, (w, row))          # left out whole, never cut
                                if not seen or seen[-1] != shown:
                                    seen.append(shown)
                        self.assertEqual(seen, [0, 1, 2, None])                   # full, no load, no labels (no C: here), none
                        self.assertIn("cpu 91% load 2.3 · mem 11.4/15.3G · disk 50%", forms[0])
                        s.dash.a.system = "off"
                        self.assertNotIn("91%", _render(s.dash.render(220, 30, fresh=False), 220, 30))
                    finally:
                        s.close()

    def test_no_sampling_when_off_and_in_a_session_peek(self):
        s = self.session()
        with unittest.mock.patch.object(d.SysStats, "sample") as sample:
            s.dash.a.system = "off"; s.nodes(); sample.assert_not_called()
            s.dash.a.system = "all"; s.dash.gauges = False; s.nodes(); sample.assert_not_called()
            s.dash.gauges = True; s.nodes(); sample.assert_called()


class Setting(unittest.TestCase):
    def test_row_values_and_validation(self):
        from test_dashboard import _settings_dash
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            for good in d.SYSTEM:
                d.save_prefs({"system": good}, p); self.assertEqual(d.load_prefs(p), {"system": good})
            for bad in ("boxes", True, None, 1):
                p.write_text(json.dumps({"system": bad})); self.assertEqual(d.load_prefs(p), {})
            with unittest.mock.patch.object(d, "PREFS", p):
                dash = _settings_dash(remember=True, system="all"); dash.key("o")
                while d.SETTINGS[dash.settings["i"]][0] != "system":
                    dash.key("down")
                self.assertRegex(_render(dash.settings_panel(), 120), re.escape("‹ header + boxes") + " +›")
                dash.key("right"); self.assertRegex(_render(dash.settings_panel(), 120), re.escape("‹ header only") + " +›")
                self.assertEqual(d.load_prefs(p)["system"], "header")
                dash.key("right"); self.assertEqual(dash.a.system, "off")
                self.assertIn(f"of {len(d.SETTINGS)}", _render(dash.settings_panel(12), 120))    # rows scroll when the panel is short
                self.assertIn("System indicators", _render(dash.settings_panel(12), 120))


class SettingsColumns(unittest.TestCase):
    def test_the_columns_keep_their_place_on_every_page(self):
        """Wherever the selection scrolls the rows to, each label and each value starts in the same column."""
        from rich.cells import cell_len
        from test_dashboard import _settings_dash
        dash = _settings_dash(); dash.key("o")
        sw, _ = dash.settings_size()
        labels, values = set(), set()
        for n, (key, label, _short, _desc) in enumerate(d.SETTINGS):
            with self.subTest(key=key):
                dash.settings["i"] = n
                drawn = _render(dash.settings_panel(12), sw, 12)   # short: the rows scroll page by page
                value = dash.setting_value_text(n, key).plain.strip()
                rows = [l for l in drawn.splitlines() if (f" {label} " in l or l.rstrip().endswith(f" {label}"))
                        and value in l]                             # the row, not a section heading of that name
                self.assertTrue(rows, label)
                line = rows[0]
                at = line.index(label)
                labels.add(cell_len(line[:at]))
                values.add(cell_len(line[:line.index(value, at + len(label))]))
        self.assertEqual(len(labels), 1, labels)
        self.assertEqual(len(values), 1, values)


class SettingsSections(unittest.TestCase):
    """/ "Group settings?" → sections + / search."""
    def setUp(self):
        from test_dashboard import _settings_dash, _render
        self.dash, self.render = _settings_dash(), _render
        self.dash.key("o")

    def drawn(self, h=40):
        w, hh = self.dash.settings_size(h)
        return self.render(self.dash.settings_panel(hh), w, hh)

    def test_every_row_sits_in_one_section_in_screen_order_under_its_heading(self):
        keys = [k for _, ks in d.SETTING_SECTIONS for k in ks]
        self.assertEqual(sorted(keys), sorted(k for k, *_ in d.SETTINGS))         # every row, once
        self.assertEqual([k for k, *_ in d.SETTINGS], keys)                         # walked top to bottom
        text = self.drawn(80)
        at = [text.index(f"│  ▾ {name} ") for name, _ in d.SETTING_SECTIONS]
        self.assertEqual(at, sorted(at))                                            # headings in order
        self.assertLess(text.index("Display"), text.index("Theme"))
        self.assertLess(text.index("Motion "), text.index("Spinner style"))
        self.dash.key("down")
        self.assertEqual(d.SETTINGS[self.dash.settings["i"]][0], "tree_sidebar")           # ↓ never stops on a heading

    def test_slash_searches_label_description_section_and_value(self):
        for k in "/comet":
            self.dash.key(k)
        rows = self.dash.settings_rows()
        self.assertTrue(rows)
        self.assertIn("comet_speed", [d.SETTINGS[n][0] for n in rows])
        self.assertNotIn("theme", [d.SETTINGS[n][0] for n in rows])
        text = self.drawn()
        self.assertIn("/ comet_", text); self.assertIn(f"{len(rows)} of {len(d.SETTINGS)}", text)
        self.assertNotIn("Theme", text); self.assertIn("Motion", text)
        self.assertIn(self.dash.settings["i"], rows)                                # the selection is a match
        for k in "\x7f" * 5 + "phosphor":                                          # a value matches too
            self.dash.key(k)
        self.assertEqual([d.SETTINGS[n][0] for n in self.dash.settings_rows()], ["theme"])

    def test_typing_takes_q_and_question_mark_enter_keeps_esc_clears_then_closes(self):
        for k in "/q?":
            self.dash.key(k)
        self.assertIsNotNone(self.dash.settings); self.assertFalse(getattr(self.dash, "help", False))
        self.assertEqual(self.dash.settings["search"].q, "q?")
        self.assertIn("no setting matches", self.drawn())
        for k in ("\x7f", "\x7f", "b", "e", "l", "l", "enter"):
            self.dash.key(k)
        self.assertFalse(self.dash.settings["search"].typing)
        bell = [k for k, *_ in d.SETTINGS].index("bell")
        self.assertEqual(self.dash.settings["i"], bell)
        self.dash.key("right")                                                      # the keys act on the rows again
        self.assertFalse(self.dash.a.bell)
        self.dash.key("esc"); self.assertEqual(self.dash.settings["search"].q, "")         # Esc clears the search
        self.assertEqual(len(self.dash.settings_rows()), len(d.SETTINGS))
        self.dash.key("esc"); self.assertIsNone(self.dash.settings)                 # then closes


class HideFinishedRow(unittest.TestCase):
    def test_one_row_at_once_or_after_n_minutes_drives_f_and_the_delay(self):
        """One row: at once (f's toggle),
        or after 5 … 60 min; the saved prefs stay active_only and stale."""
        from test_dashboard import _settings_dash
        keys = [k for k, *_ in d.SETTINGS]
        self.assertIn("hide", keys); self.assertNotIn("active_only", keys); self.assertNotIn("stale", keys)
        dash = _settings_dash(); dash.key("o")
        self.assertEqual(dash.setting_text("hide", dash.setting_value("hide")), "after 20 min")
        dash.change_setting("hide", 1)
        self.assertEqual((dash.active_only, dash.a.stale), (False, 30.0))
        dash.change_setting("hide", 1); dash.change_setting("hide", 1)
        self.assertEqual((dash.active_only, dash.a.stale), (False, math.inf))
        self.assertEqual(dash.setting_text("hide", dash.setting_value("hide")), "never")
        dash.change_setting("hide", 1)
        self.assertEqual((dash.active_only, dash.a.stale, dash.setting_text("hide", 0)), (True, math.inf, "at once"))
        dash.settings = None
        dash.key("f")                                              # f toggles back to the delay it had
        self.assertEqual(dash.setting_value("hide"), math.inf)

    def test_never_is_saved_as_a_word_and_read_back(self):
        """JSON has no infinity: never is saved as "never", read back as inf, and given as --stale never."""
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "prefs.json"
            f.write_text(json.dumps({"stale": "never"}))
            self.assertEqual(d.load_prefs(f)["stale"], math.inf)
            from test_dashboard import _settings_dash
            dash = _settings_dash(); dash.a.remember = True; dash.a.stale = math.inf
            with unittest.mock.patch.object(d, "PREFS", f):
                dash.remember()
            self.assertEqual(json.loads(f.read_text())["stale"], "never")
        self.assertFalse(d.aged_out("done", 10 ** 9, math.inf * 60))      # never hides


class SettingsDescriptions(unittest.TestCase):
    def test_every_description_fits_and_is_never_cut(self):
        """Finish alerts' description wrapped to a second line the panel had no room for, so it
        ended on a dangling "all,". Every row's description must fit the reserved lines and show its last word."""
        from rich.console import Console
        from rich.text import Text
        from test_dashboard import _settings_dash
        dash = _settings_dash(); dash.key("o")
        sw, sh = dash.settings_size()
        inner = sw - 6   # border 1 + padding 2, each side
        con = Console(width=inner, file=io.StringIO())
        for n, (key, _label, _short, desc) in enumerate(d.SETTINGS):
            with self.subTest(key=key):
                self.assertLessEqual(len(Text(desc).wrap(con, inner)), d.SETTINGS_DESC_LINES, desc)
                dash.settings["i"] = n
                for h in (sh, 12):   # full height, and short enough that the rows scroll
                    drawn = _render(dash.settings_panel(h), sw, h)
                    self.assertIn(desc.split()[-1], drawn, f"{key} at height {h}")


class HelpSections(unittest.TestCase):
    def test_every_help_section_has_a_heading(self):
        """(? and q sat under no heading)."""
        self.assertTrue(all(name.strip() for name, _ in d.HELP), [name for name, _ in d.HELP])
        self.assertEqual(d.HELP[-1][0], "General")


class ThemeName(unittest.TestCase):
    def test_the_header_names_the_theme_when_it_fits_and_t_changes_it_there(self):
        with tempfile.TemporaryDirectory() as t:
            s = Session(t, theme="nord")
            try:
                with unittest.mock.patch.object(d.SysStats, "sample", lambda self: None):
                    s.nodes()
                    for w in (220, 150, 70):                              # always there while it fits ("like it
                        row = _render(s.dash.render(w, 30, fresh=False), w, 30).splitlines()[-1]  # used to be")
                        self.assertIn("nord · every", row, w)
                    tiny = _render(s.dash.render(50, 30, fresh=False), 50, 30).splitlines()[-1]
                    self.assertNotIn("nord", tiny)                        # only a header too short for it drops it
                    s.dash.key("t")                                       # no "theme: …" note;
                    self.assertIsNone(s.dash.flash_text())                # the header names the new theme
                    row = _render(s.dash.render(150, 30, fresh=False), 150, 30).splitlines()[-1]
                    self.assertIn(f"{s.dash.theme} · every", row)
                    s.dash.a.messages = "keys"                            # (Messages: keys, the note's place before
                    s.dash.flash("copied")                                # the setting) an e / y note: its highlight ends with it
                    from rich.console import Console
                    con = Console(width=150, height=30, record=True, file=io.StringIO(), color_system="truecolor")
                    con.print(s.dash.render(150, 30, fresh=False))
                    keys_line = con.export_text(styles=True).splitlines()[-2]
                    self.assertIn("copied", keys_line)
                    # the key hints after it are not reversed (the note turned the keys row orange)
                    import re
                    reversed_spans = [m for m in re.findall(r"\x1b\[([0-9;]*)m", keys_line) if "7" in m.split(";")]
                    self.assertEqual(len(reversed_spans), 1, keys_line)
            finally:
                s.close()


if __name__ == "__main__":
    unittest.main()
