"""The icons setting (emoji / symbols / ascii): one table, widths that VS Code's terminal agrees with, and
frames whose borders stay aligned in every set."""
import argparse, glob, io, json, os, re, shutil, subprocess, sys, tempfile, time, unicodedata, unittest, unittest.mock
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from rich.cells import cell_len
from rich.console import Console
from rich.text import Text
from test_dashboard import _lines, _reply, _settings_dash

ALL_GLYPHS = sorted({ch for row in d.ICONS.values() for g in row for ch in g})
# The owner-approved emoji, by the meaning each one was mapped to in spyrig/theme.py.
APPROVED = {"key_cycle": "🔀", "key_zoom": "🔍", "key_settings": "⚙", "key_info": "ℹ", "key_gauge": "📊",
            "key_theme": "🎨", "key_quit": "👋", "asking": "❓", "running": "🏃", "active": "🏃", "done": "✅",
            "reported": "✅", "failed": "❌", "dead": "💀", "queued": "🔒", "cmd_running": "🏃",
            "compaction_soon": "🗜", "cache": "⏲", "model": "🧠", "cost": "💲", "cpu": "cpu", "mem": "mem",
            "disk": "disk", "bell_on": "🔔", "bell_off": "🔕", "lock_held": "🧪",
            "monitor": "👀", "idle": "💤", "waiting": "⏳"}
# The keys row and status texts as they were before the setting: the symbols set must reproduce them (refresh: { / }
# since moved it off + / -).
OLD_KEYS = ("? help · o settings · i info · s sessions · [ ] switch · {/} refresh · space pause · ↑↓←→ select · ⏎ zoom · "
            "v tree · n/p page · f active · g gauge · t theme · q quit · m overview · H history · / filter"
            " · e/y show/copy"   # added after the icons setting: show (e's viewer) / copy the selected box
            " · R record")       # and R, which records the screen
OLD_SUB = {"running": "● 5s ago", "waiting": "◌ waiting on its background work · 5s", "reported": "✓ reported 5s ago",
           "done": "✓ done 5s ago", "failed": "✗ failed 5s ago", "idle": "○ inactive · quiet 5s",
           "queued": "◆ queued on the test lock · 5s", "active": "● active · 5s ago", "input": "◆ waiting for input · 5s",
           "asking": "? QUESTION FOR YOU · answer in Claude Code · 5s", "dead": "✕ dead · last output 5s ago"}
OLD_LEGEND = ["» you:", "●", "○", "?", "!", "◇", "◈", "✗3", "⇆", "Opus·high ≈$", "cache 3m", "⟲", "◆", "◌", "◷", "✕", "✓", "✗",
              "⊘",   # a workflow run stopped (added with workflow runs)
              "■"]
VERTICAL_LEFT, VERTICAL_RIGHT = set("│┌└├┃"), set("│┐┘┤┃")


def xterm_width(s: str) -> int:
    """Columns VS Code's xterm.js (Unicode 11) gives a line: the hardcoded table for our glyphs, else East
    Asian Width (W/F: 2, combining or VS16: 0, the rest 1) — independent of rich's own table."""
    w = 0
    for ch in s:
        if ch in d.XTERM_WIDTH:
            w += d.XTERM_WIDTH[ch]
        elif ch == "\ufe0f" or unicodedata.combining(ch):
            pass
        else:
            w += 2 if unicodedata.east_asian_width(ch) in "WF" else 1
    return w


def cells(line: str) -> list[str]:
    """The line as terminal cells: a 2-wide glyph takes its cell and a blank continuation cell ("")."""
    out = []
    for ch in line:
        w = xterm_width(ch)
        out.extend([ch] + [""] * (w - 1) if w else [])
    return out


class Table(unittest.TestCase):
    def test_every_meaning_has_three_glyphs_and_the_approved_emoji(self):
        self.assertEqual(d.ICON_SETS, ("emoji", "symbols", "ascii"))
        self.assertEqual(d.ICON_DEFAULT, "emoji")
        for meaning, row in d.ICONS.items():
            self.assertEqual(len(row), 3, meaning)
        for meaning, g in APPROVED.items():
            self.assertEqual(d.icon(meaning, "emoji"), g, meaning)

    def test_no_glyph_carries_vs16_and_the_ascii_set_is_plain_ascii(self):
        app = Path(d.__file__).parent   # the launcher and every module of the app (split plan §3.5)
        src = "".join(p.read_text(encoding="utf-8") for p in [Path(d.__file__), *sorted((app / "spyrig").glob("*.py"))])
        self.assertNotIn("\ufe0f", src)                                    # never emitted anywhere
        for meaning, (emoji, symbols, ascii_) in d.ICONS.items():
            self.assertTrue(ascii_.isascii(), meaning)
            if not emoji:   # an emoji entry is empty only where the symbols had no mark either
                self.assertEqual(symbols, "", meaning)

    def test_rich_counts_every_glyph_as_wide_as_vs_code_draws_it(self):
        for ch in ALL_GLYPHS:
            with self.subTest(glyph=ch, cp=hex(ord(ch))):
                if ch.isascii():
                    self.assertEqual(cell_len(ch), 1)
                    continue
                self.assertIn(ch, d.XTERM_WIDTH, "every non-ASCII glyph has a hardcoded xterm.js width")
                self.assertEqual(cell_len(ch), d.XTERM_WIDTH[ch])
        for meaning, row in d.ICONS.items():
            for g in row:
                self.assertEqual(cell_len(g), xterm_width(g), (meaning, g))

    def test_the_hardcoded_widths_follow_the_unicode_data(self):
        # 2 exactly for the Emoji_Presentation=Yes glyphs, which are all East Asian Width W; the text-default
        # emoji (Emoji_Presentation=No) are N and drawn 1 wide
        for ch, w in d.XTERM_WIDTH.items():
            with self.subTest(glyph=ch):
                self.assertEqual(w, 2 if unicodedata.east_asian_width(ch) in "WF" else 1)
        for ch in "⚙ℹ🗜⏲🖥🗄":
            self.assertEqual(d.XTERM_WIDTH[ch], 1, ch)

    @unittest.skipUnless(shutil.which("node") and glob.glob(os.path.expanduser(
        "~/.vscode-server/**/node_modules/@xterm/addon-unicode11/lib/addon-unicode11.js"), recursive=True),
        "VS Code server's xterm.js Unicode 11 addon or node not found")
    def test_vs_codes_own_xterm_unicode11_addon_agrees(self):
        addon = sorted(glob.glob(os.path.expanduser(
            "~/.vscode-server/**/node_modules/@xterm/addon-unicode11/lib/addon-unicode11.js"), recursive=True))[-1]
        js = ("const A=require(process.argv[1]);let p;new A.Unicode11Addon().activate({unicode:{register(x){p=x}}});"
              "const out={};for(const c of JSON.parse(process.argv[2]))out[c]=p.wcwidth(c.codePointAt(0));"
              "out['\\ufe0f']=p.wcwidth(0xfe0f);console.log(JSON.stringify(out))")
        res = subprocess.run(["node", "-e", js, addon, json.dumps(ALL_GLYPHS)], capture_output=True, text=True, timeout=30)
        self.assertEqual(res.returncode, 0, res.stderr)
        got = json.loads(res.stdout)
        self.assertEqual(got.pop("\ufe0f"), 0)                             # VS16 is ignored
        for ch, w in got.items():
            self.assertEqual(w, d.XTERM_WIDTH.get(ch, 1), (ch, hex(ord(ch))))


class SymbolsAreTheOldLook(unittest.TestCase):
    def test_keys_row_status_and_legend(self):
        self.assertEqual(d.keys_line("symbols"), OLD_KEYS + " · W windows · L layouts · K keysets")
        for state, want in OLD_SUB.items():
            self.assertEqual(d.Node("x", "agent", "t", None, state, 5).sub("symbols"), want)
            self.assertEqual(d.Node("x", "shell", "t", None, state, 5).sub("symbols"), want)
        self.assertEqual([g for g, _ in d.legend("symbols")], OLD_LEGEND)
        self.assertEqual(d.money(12.3, "symbols"), "≈$12.30")
        self.assertEqual(d.money(1234, "symbols"), "≈$1,234")

    def test_emoji_and_ascii_rows(self):
        keys = d.keys_line("emoji")
        for part in ("⚙ o settings", "ℹ i info", "🔀 Tab cycle", "🔍 ⏎ zoom", "📊 g gauge", "🎨 t theme", "👋 q quit"):
            self.assertIn(part, keys)
        self.assertEqual(d.keys_line("ascii"), (OLD_KEYS + " · W windows · L layouts · K keysets").replace("↑↓←→", "arrows").replace("⏎", "Enter"))
        self.assertEqual(d.Node("b", "shell", "t", None, "running", 5).sub("emoji"), "🏃 5s ago")
        self.assertEqual(d.Node("a", "agent", "t", None, "running", 5).sub("emoji"), "🏃 5s ago")
        self.assertEqual(d.Node("b", "shell", "t", None, "queued", 5, prog=(3, 10, 1)).sub("ascii"),
                         "##...... 30% · 3/10 · 1 failed · = queued on the test lock · 5s")
        self.assertEqual(d.money(12.3, "emoji"), "💲12.30")
        self.assertEqual(d.money(12.3, "ascii"), "~$12.30")
        self.assertIn(("🔒", "a command queued on the test lock"), d.legend("emoji"))
        self.assertEqual(d.state_icon("completed", "emoji", "shell"), "✅")        # a raw notice status
        self.assertEqual(d.state_icon("completed", "symbols", "shell"), "●")      # as it was


class Setting(unittest.TestCase):
    def test_saved_flag_run_only_and_default(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            d.save_prefs({"icons": "ascii"}, p)
            self.assertEqual(d.load_prefs(p), {"icons": "ascii"})
            for bad in ("Emoji", "", 1, None):
                p.write_text(json.dumps({"icons": bad}))
                self.assertEqual(d.load_prefs(p), {})
        a = argparse.Namespace(theme=None, view=None, interval=None, active_only=None, gauge_at=None,
                               bell=None, stale=None, context_window=None, icons=None)
        d.resolve_prefs(a, {})
        self.assertEqual((a.icons, a.run_only), ("emoji", {}))               # the default
        a = argparse.Namespace(theme=None, view=None, interval=None, active_only=None, gauge_at=None,
                               bell=None, stale=None, context_window=None, icons="ascii")   # --icons ascii
        d.resolve_prefs(a, {"icons": "symbols"})
        self.assertEqual((a.icons, a.run_only), ("ascii", {"icons": "symbols"}))
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "prefs.json"
            with unittest.mock.patch.object(d, "PREFS", p):
                dash = _settings_dash(remember=True, icons="ascii", run_only=dict(a.run_only))
                self.assertIn("--icons · this run only", _render(dash.settings_panel(), 120))
                self.assertEqual(dash.icon_set(), "ascii")
                dash.key("t")                                                # another change saves...
                self.assertEqual(d.load_prefs(p)["icons"], "symbols")      # ...the saved set, not the flag's
                dash.key("o")
                while d.SETTINGS[dash.settings["i"]][0] != "icons":
                    dash.key("down")
                dash._ns = "stale"
                dash.key("right")                                            # ascii -> emoji, chosen here
                self.assertIsNone(dash._ns)                                  # box text is rebuilt in the new set
                self.assertEqual(d.load_prefs(p)["icons"], "emoji")
                self.assertNotIn("this run only", _render(dash.settings_panel(), 120))
                self.assertRegex(_render(dash.settings_panel(), 120), re.escape("‹ emoji") + " +›")

    def test_cli_flag_and_one_frame_per_set(self):
        script = str(Path(d.__file__).resolve())
        out = subprocess.run([sys.executable, script, "--help"], capture_output=True, text=True, timeout=60).stdout
        self.assertIn("--icons {emoji,symbols,ascii}", out)
        bad = subprocess.run([sys.executable, script, "--icons", "nope", "--once"], capture_output=True, text=True, timeout=60)
        self.assertNotEqual(bad.returncode, 0)


# ---------- the frame: every line as wide as the screen, every border in its column ----------
def _usage(steady: bool = True, error: bool = False) -> d.Usage:
    u = d.Usage()
    now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() - 100))
    rows = [{**_reply(f"m{i}", 5, 1000, 100_000 + i * 3000 if steady else 50_000, 900), "timestamp": now} for i in range(12)]
    if error:
        rows.append({"type": "user", "timestamp": now, "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "t", "is_error": True, "content": "boom"}]}})
    u.feed(_lines(*rows))
    return u


def _frame_dash(icons: str, gauge_at: str = "top") -> d.Dashboard:
    dash = _settings_dash("phosphor", icons=icons, context_window=None, system="all", attention="all")
    dash.gauge_at, dash.state, dash.paused = gauge_at, "asking", False
    dash.tasks, dash.page, dash.per_page = Path("/tmp/abcdefgh-x/tasks"), 0, []
    dash.deploys = {"o/r": [("done", "10:00 ci · main · ok"), ("failed", "10:01 ci · main · boom"), ("cancelled", "10:02 ci · x · y")]}
    st = d.SysStats(); st.cpu, st.load, st.mem, st.disk, st.win_disk = 37.0, 2.3, (12 * 2 ** 30, 31 * 2 ** 30), 78.0, None
    dash.sys = st
    u_main, u_a1, u_a2 = _usage(), _usage(error=True), _usage(steady=False)
    dash.usage = {Path("/m"): u_main, Path("/a1"): u_a1, Path("/a2"): u_a2}
    q_lines, q_detail = dash.question_lines([{"header": "Ship", "question": "Ship it now? " + "and more words " * 12,
                                              "options": [{"label": "yes", "description": "go"}, {"label": "no"}]}])
    main = d.Node("main", "main", "main session", None, "asking", 3, [Text("10:00:00 "), *q_lines], usage=u_main, unread=2)
    ns = {"main": main,
          "a1": d.Node("a1", "agent", "Implement web 28-25 · opus", "main", "running", 3, [Text("x " * 200)], usage=u_a1,
                       same=[("/x/y.py", ["Review web 28-24"])], unread=1),
          "a2": d.Node("a2", "agent", "Review web 28-24 (Sonnet)", "main", "waiting", 30, [Text("y")], usage=u_a2),
          "a3": d.Node("a3", "agent", "Stuck agent", "main", "dead", 300, [Text("z")]),
          "a4": d.Node("a4", "agent", "Quiet agent", "main", "idle", 300, [Text("q")]),
          "m1": d.Node("m1", "monitor", "watch", "main", "running", 200, [Text("FAIL x")], boxed=False),
          "b1": d.Node("b1", "shell", "gate web", "main", "queued", 5, [Text("waiting")], prog=(3, 10, 1)),
          "b2": d.Node("b2", "shell", "test:all", "main", "running", 5, [Text("✓ 1 a")], proc=(140.0, 1300 * 2 ** 20)),
          "b3": d.Node("b3", "shell", "build", "main", "failed", 5, [Text("FAIL")]),
          "r1": d.Node("r1", "agent", "Implement API 54-34 · opus " + "long " * 30, "main", "reported", 60, [], unread=1),
          "r2": d.Node("r2", "agent", "Implement 54-35", "main", "reported", 90, [])}
    ns["a2"].perm = "Bash"
    dash._ns, dash.sel = ns, "a1"
    dash.main = d.Transcript(Path("/nonexistent"))
    dash.main.bg = {"b1": ("Bash", "gate web", "x"), "b2": ("Bash", "test:all", "x"), "m1": ("Monitor", "watch", "x")}
    dash.agents = {}
    dash.lock_info = {"holders": [("heavy", "web", "pnpm run test:all", 60.0)], "waiters": [("light", "api", "vitest", 30.0)]}
    return dash


def _render(renderable, width=100, height=None) -> str:
    con = Console(width=width, height=height or 40, record=True, file=io.StringIO(), color_system=None)
    con.print(renderable, height=height)
    return con.export_text()


def overlay_rect(lines: list[str], title: str) -> tuple[int, int, int, int] | None:
    """(top line, bottom line, left column, right column) of the overlay panel titled `title`."""
    for y0, line in enumerate(lines):
        m = re.search(rf"┌─\s+{title}(?:\s+·[^─]*)?\s+─", line)   # a note may follow the title ("· not saved (--fresh)")
        if m:
            x0 = xterm_width(line[:m.start()])
            cs = cells(line)
            x1 = next(c for c in range(x0 + 1, len(cs)) if cs[c] == "┐")
            y1 = next(k for k in range(y0 + 1, len(lines)) if cells(lines[k])[x0] == "└")
            return y0, y1, x0, x1
    return None


class Alignment(unittest.TestCase):
    def assert_aligned(self, text: str, width: int, where: str, overlay: str | None = None):
        lines = text.splitlines()
        self.assertTrue(lines, where)
        for k, line in enumerate(lines):
            self.assertEqual(xterm_width(line), width, f"{where} line {k} (xterm.js): {line!r}")
            self.assertEqual(cell_len(line), width, f"{where} line {k} (rich): {line!r}")
        rect = overlay_rect(lines, overlay) if overlay else None
        if overlay:
            self.assertIsNotNone(rect, f"{where}: no {overlay} overlay")
            y0, y1, x0, x1 = rect
            for k in range(y0, y1 + 1):   # the overlay's own borders, every row
                cs = cells(lines[k])
                self.assertIn(cs[x0], VERTICAL_LEFT, f"{where} overlay line {k}: {lines[k]!r}")
                self.assertIn(cs[x1], VERTICAL_RIGHT, f"{where} overlay line {k}: {lines[k]!r}")
        covered = lambda k, c: rect is not None and rect[0] <= k <= rect[1] and rect[2] <= c <= rect[3]
        # a box's right border stays in the column its top border put it in, down to its bottom border
        # (where the overlay covers a box behind it, that box's border is hidden, not moved)
        open_cols: dict[int, int] = {}   # column of a box's right corner -> line it opened on
        for k, line in enumerate(lines):
            cs = cells(line)
            for c, ch in enumerate(cs):
                if ch == "┐" and c not in open_cols and not covered(k, c):
                    open_cols[c] = k
            for c in list(open_cols):
                if covered(k, c):   # hidden under the overlay from here: its rows above were checked
                    del open_cols[c]
                    continue
                if open_cols[c] == k:
                    continue
                self.assertIn(cs[c] if c < len(cs) else "", VERTICAL_RIGHT | {"┐"},
                              f"{where} line {k}: right border left column {c}: {line!r}")
                if cs[c] == "┘":
                    del open_cols[c]
        self.assertEqual(open_cols, {}, f"{where}: a box never closed in its column")

    def test_every_set_keeps_every_border_aligned(self):
        """The real render path (header, keys row, question row, grid of boxes with badges and gauges, footer)
        and the overlays, at several widths, both gauge positions, in every icon set."""
        drawn = {s: "" for s in d.ICON_SETS}   # every frame's text, per set
        for icons in d.ICON_SETS:
            for gauge_at in ("top", "bottom"):
                for width in (100, 151, 211):
                    where = f"{icons} gauge {gauge_at} width {width}"
                    with self.subTest(where=where), unittest.mock.patch.object(d.Dashboard, "lock_line", return_value=None):
                        dash = _frame_dash(icons, gauge_at)
                        text = _render(dash.render(width, 44, fresh=False), width, 44)
                        self.assert_aligned(text, width, where)
                        drawn[icons] += text
                        for overlay in ("settings", "info", "help"):
                            dash = _frame_dash(icons, gauge_at)
                            if overlay == "settings":
                                dash.settings = {"i": [k for k, *_ in d.SETTINGS].index("bell")}   # the bell row
                            elif overlay == "info":
                                dash.info = {"top": 0}
                            else:
                                dash.help = True
                            text = _render(dash.render(width, 44, fresh=False), width, 44)
                            self.assert_aligned(text, width, f"{where} {overlay}",
                                                overlay)
                            drawn[icons] += text
        # the emoji really are drawn in those frames, in the box borders, gauges and bodies too (no spot
        # fell back to the symbols); the other sets draw none of them
        for g in ("❓", "🏃", "🏃", "🔒", "❌", "💀", "✅", "🧠", "💲", "🗜", "⏲", "🔔", "🧪",
                  "⚙", "ℹ", "🔀", "🔍", "📊", "🎨", "👋", "👀", "💤"):
            self.assertIn(g, drawn["emoji"], g)
        for s in ("symbols", "ascii"):
            self.assertNotRegex(drawn[s], "[🏃🏃🔒❌💀✅🧠💲🗜⏲🖥💾🗄⚙ℹ🔀🔍📊🎨👋❓🔔🔕🧪👀💤⏳]", s)
        self.assertIn("🔔 on", drawn["emoji"])                              # the settings screen's bell row

    def test_gradient_borders_and_lit_letters_keep_every_border_aligned(self):
        """Track G: gradient borders (static and rotating) and the comet lighting every letter on a border restyle
        characters only; every frame keeps its widths in every icon set."""
        from spyrig import motion as m
        lit_all = lambda P, head, pal, bright: {i: (pal.comet, 1.0, True) if pal else bright for i in range(P)}
        for icons in d.ICON_SETS:
            for gradient in ("static", "rotating"):
                for width in (100, 151):
                    where = f"{icons} {gradient} width {width}"
                    with self.subTest(where=where), unittest.mock.patch.object(d.Dashboard, "lock_line", return_value=None), \
                            unittest.mock.patch.object(m, "comet_letters", lit_all):
                        for overlay in (None, "settings", "info"):
                            dash = _frame_dash(icons)
                            dash.a.animate, dash.a.truecolor, dash.a.motion, dash.a.gradient = True, True, "full", gradient
                            if overlay == "settings":
                                dash.settings = {"i": 7}
                            elif overlay == "info":
                                dash.info = {"top": 0}
                            text = _render(dash.render(width, 44, fresh=False), width, 44)
                            self.assert_aligned(text, width, f"{where} {overlay}", overlay)

    def test_help_key_column_follows_the_set(self):
        for icons, want, gone in (("symbols", "↑ ↓ ← →  or  h j k l", None), ("ascii", "Up Down Left Right  or  h j k l", "↑"),
                                  ("emoji", "↑ ↓ ← →  or  h j k l", None)):
            with self.subTest(icons=icons):
                dash = _frame_dash(icons)
                text = _render(dash.help_panel(), 140, 80)
                self.assertIn(want, text)
                if gone:
                    self.assertNotIn(gone, text.split("Legend")[0])
                    self.assertIn("up/down move, Tab group, left/right", text)   # hints inside a description
                    self.assertIn("Enter or 1–9 keeps it", text)
                self.assertIn("→ unfolds it", text)                            # other arrows in the prose stay

    def test_tree_view_and_the_header_bell(self):
        for icons in d.ICON_SETS:
            with self.subTest(icons=icons), unittest.mock.patch.object(d.Dashboard, "lock_line", return_value=None):
                dash = _frame_dash(icons)
                dash.sidebar = True
                text = _render(dash.render(120, 40, fresh=False), 120, 40)
                self.assert_aligned(text, 120, f"{icons} tree")
                head = text.splitlines()[-1]
                if icons == "emoji":
                    self.assertIn("! waiting on you: 1 🔔", head)
                    dash.a.bell = False
                    self.assertIn("waiting on you: 1 🔕", _render(dash.render(120, 40, fresh=False), 120, 40))
                else:
                    self.assertRegex(head, r"waiting on you: 1 · ")


if __name__ == "__main__":
    unittest.main()


class AsciiLines(unittest.TestCase):
    """With the ascii icons the process tree's branches and
    the scroll bars (a process window's listing, a box, the tree) are plain ASCII, in any theme; the symbols set keeps
    its box drawing."""

    BOX = re.compile("[─-╿▀-▟]")   # box drawing and block elements (the thumb █)

    def drilled(self, theme, icons, width=160, height=45):
        """The tree on, a process (b2, 80 lines: its listing scrolls) shown beside it; the frame's rows and the rects."""
        from test_frame import side_dash
        from test_mouse import draw, plain
        dash = side_dash(theme=theme, icons=icons)
        draw(dash, width, height)
        dash.focus_pane("tree")
        dash.key("enter")
        lines = draw(dash, width, height)
        self.assertIsNotNone(dash.proc_standing(), "the process is shown beside the tree")
        rows = [plain(lines, y) for y in range(height)]
        return dash, rows

    def inside(self, dash, rows, part):
        """The cells inside a member's rect (its borders left out), as strings, one per row."""
        x, y, w, h = dash.desk().member_rects[part]
        y0 = dash._ws[0]
        return [r[x + 1:x + w - 1] for r in rows[y0 + y + 1:y0 + y + h - 1]]

    def listing(self, dash, rows):
        """The rows of the process's listing: its window's inside down to the line the details' name sits on (the
        theme's line, box drawing in any theme but mono)."""
        out = []
        for r in self.inside(dash, rows, dash.proc_standing()):
            if re.match("[─━═-]", r):
                break
            out.append(r)
        return out

    def test_the_tree_and_the_listing_are_plain_ascii_in_the_ascii_set(self):
        for theme in ("phosphor", "mono", "terminal"):
            for size in ((160, 45), (78, 24)):
                with self.subTest(theme=theme, size=size):
                    dash, rows = self.drilled(theme, "ascii", *size)
                    tree = self.inside(dash, rows, "tree")
                    self.assertTrue(any(r.lstrip().startswith(("|-", "`-")) for r in tree), f"no ASCII branch: {tree[:4]}")
                    listing = self.listing(dash, rows)
                    bad = [r for r in tree + listing if self.BOX.search(r)]
                    self.assertEqual(bad, [], "box drawing inside the tree or the listing")
                    self.assertTrue(any(r.rstrip().endswith(("|", "#")) for r in listing), "the listing has its scroll bar")
                    if theme == "mono":   # an ASCII box too: nothing on the whole screen is box drawing
                        self.assertEqual([r for r in rows if self.BOX.search(r)], [])

    def test_the_symbols_set_keeps_its_box_drawing(self):
        dash, rows = self.drilled("phosphor", "symbols")
        tree = self.inside(dash, rows, "tree")
        self.assertTrue(any(r.lstrip().startswith(("├─", "└─")) for r in tree))
        self.assertTrue(any(r.rstrip().endswith(("│", "█")) for r in self.listing(dash, rows)))

    def test_the_sideways_bar_and_a_boxs_bar_in_ascii(self):
        self.assertEqual(d.scrollbar(4, 8, 0, d.icon("bar_track", "ascii"), d.icon("bar_thumb", "ascii")), ["#", "#", "|", "|"])
        self.assertEqual(d.hscrollbar(4, 8, 4, d.icon("hbar_track", "ascii"), d.icon("bar_thumb", "ascii")), "--##")
        self.assertEqual(d.scrollbar(4, 8, 0), ["█", "█", "│", "│"])
