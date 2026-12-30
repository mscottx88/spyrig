"""One standard for the plain lists (waits w, the session list s, the overview m), history H, zoom, the e viewer, the
grid / tree filter and the screensaver frame: their
own keys row, one key handler, the same "no … matches" note, a scroll bar and "12–42 of 101" when they overflow, PgDn a
page everywhere, one find-in-pane rule, footers fitted with the Esc hint last, and the same words for the same keys.
"""
import re, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_check as rc                     # noqa: E402
from render_check import d                    # noqa: E402
from rich.style import Style                  # noqa: E402
from rich.text import Text                    # noqa: E402
from proc_help import proc_z

W, H = 160, 45
RANGE = re.compile(r"\d+–\d+ of \d+")


def opened(screen: str, w: int = W, h: int = H) -> d.Dashboard:
    dash = rc.frame_dash()
    rc.SCREENS[screen][0](dash, "emoji", "phosphor")
    rc.draw(dash, w, h)
    return dash


def frame(dash: d.Dashboard, w: int = W, h: int = H) -> rc.Frame:
    return rc.Frame("x", dash.theme, dash.icon_set(), w, h, dash, rc.draw(dash, w, h))


def panel(fr: rc.Frame, title: str) -> tuple[list[str], str]:
    """(the panel's inner rows, its bottom border) for the panel whose top border carries `title`."""
    got = rc.overlay_rect(fr, title)
    assert got is not None, f"no panel titled {title!r}:\n" + "\n".join(fr.text)
    y0, y1, x0, x1 = got
    rows = ["".join(fr.xcells(y)[x0 + 1:x1]) for y in range(y0 + 1, y1)]
    return rows, "".join(fr.xcells(y1)[x0:x1 + 1])


LINE = "─━═-+└┘╰╯┗┛╚╝├┤┬┴┼┣┫┳┻╋╠╣╦╩╬ "


def foot_text(foot: str) -> str:
    """A bottom border's text: the border's own characters and the padding stripped. On a line shared with the pane
    under it (shared borders), the footer is its tail, right in the upper pane's span after the lower pane's label."""
    return re.split(r"[─━═-]{2,}", foot.strip(LINE))[-1].strip(LINE)


def type_in(dash: d.Dashboard, text: str) -> None:
    for ch in text:
        dash.key(d.Typed(ch))


def many_waits(dash: d.Dashboard, n: int = 30) -> None:
    dash.wait_items = lambda now=None: [
        dict(tasks=dash.tasks, node="main", kind="permission", mark="!", what=f"Bash: step {i}", where="main session",
             since=rc.Clock.now - 30, dim=False) for i in range(n)]


class Base(unittest.TestCase):
    def setUp(self):
        fz = rc.frozen()
        fz.__enter__()
        self.addCleanup(fz.__exit__, None, None, None)


class KeysRow(Base):
    def test_overview_history_and_the_full_text_show_their_own_keys(self):
        """The overview and history showed the grid's keys row, zoom's full text zoom's line keys: screen_name() had no
        case for them and KEY_SCREENS no rows."""
        for screen, name, want in (("overview", "overview", "? help · ↑↓ move · ⏎ switch"),
                                   ("history", "timeline", "? help · ↑↓ move · ⏎ open · PgUp/PgDn page"),
                                   ("zoom-detail", "process:detail", "? help · ↑↓ scroll · / find")):
            with self.subTest(screen=screen):
                dash = opened(screen)
                self.assertEqual(dash.screen_name(), name)
                self.assertIn(name, d.KEY_SCREENS)
                self.assertIn(want, frame(dash).text[-2])

    def test_the_session_lists_keys_row_and_footer_agree(self):
        """"d dead" vs "d hide dead", "1-9" vs "1–9", "⏎ open" vs keep: one wording in both places."""
        dash = opened("picker")
        _, foot = panel(frame(dash), " sessions ")
        row = d.screen_keys("sessions", "emoji")
        for hint in ("↑↓ preview", "⏎ keep", "1–9 jump", "d dead", "/ search", "Esc back"):
            self.assertIn(hint, row)
            self.assertIn(hint, foot)
        self.assertNotIn("open", foot)


class NarrowColumns(Base):
    """At 46 columns the columns needed least are left out, so which session a row is shows."""

    def test_the_session_lists_say_which_session_each_row_is(self):
        for screen, title in (("picker", " sessions "), ("overview", " live sessions")):
            with self.subTest(screen=screen):
                dash = opened(screen)
                ids = [r["id"][:8] if screen == "picker" else r.title[:8] for r in getattr(dash, screen)["rows"]]
                rows, _ = panel(frame(dash, 46, 24), title)
                self.assertTrue(ids)
                shown = [line for line in rows if any(d.SESSION_LABEL[s] in line for s in d.SESSION_LABEL)]
                self.assertTrue(shown)
                self.assertEqual([line for line in shown if not any(i in line for i in ids)], [])
                self.assertIn("session", "\n".join(rows))


class PlainLists(Base):
    LISTS = (("picker", " sessions ", "session"), ("overview", " live sessions", "session"),
             ("waits", " waiting on you", "item"), ("layouts", " saved layouts ", "layout"), ("keysets", " keysets ", "keyset"))

    def test_q_and_Q_close_every_plain_list(self):
        """The session list closed on q but not on Q (the overview and the waiting list closed on both)."""
        for screen, _, _ in self.LISTS:
            for k in ("q", "Q"):
                with self.subTest(screen=screen, key=k):
                    dash = opened(screen)
                    self.assertTrue(dash.key(k))
                    self.assertIsNone(dash.overlay_name())

    def test_no_match_note_is_worded_and_placed_alike(self):
        """The waiting list said "nothing waiting matches" inside its table (in the what column); the session list and
        the overview said "no session matches" under it. Now all three: "no … matches", under the table, in the
        search line's column."""
        for screen, title, noun in self.LISTS:
            with self.subTest(screen=screen):
                dash = opened(screen)
                dash.key("/"); type_in(dash, "zzzz"); dash.key("enter")
                rows, _ = panel(frame(dash), title)
                note = next((r for r in rows if f"no {noun} matches" in r), None)
                self.assertIsNotNone(note, rows)
                search = next(r for r in rows if r.lstrip().startswith("/ zzzz"))
                self.assertEqual(note.index("no "), search.index("/ zzzz"), f"{screen}: the note is not under the table")
                self.assertNotIn("nothing waiting matches", "\n".join(rows))

    def test_a_list_that_overflows_shows_where_it_is_and_a_scroll_bar(self):
        """The session list and the waiting list showed neither a count nor a scroll bar when they overflowed; the
        overview had a count but no bar."""
        setups = {"picker": lambda dash: None, "waits": lambda dash: (many_waits(dash), dash.key("w")),
                  "overview": lambda dash: dash.overview.update(rows=dash.overview["rows"] * 10),
                  "layouts": lambda dash: (setattr(dash, "layouts_saved", lambda: {f"layout {i}": {} for i in range(40)}),
                                           dash.layouts_again()),
                  "keysets": lambda dash: dash.keysets.update(names=[f"keyset {i}" for i in range(40)])}
        for screen, title, _ in self.LISTS:
            with self.subTest(screen=screen):
                dash = rc.frame_dash()
                if screen != "waits":
                    rc.SCREENS[screen][0](dash, "emoji", "phosphor")
                setups[screen](dash)
                if screen == "overview":
                    dash.render = (lambda r: lambda w, h, fresh=True: r(w, h, fresh=False))(dash.render)   # keep the rows
                rows, foot = panel(frame(dash, 80, 24), title)
                self.assertRegex(foot, RANGE, f"{screen}: no range note")
                ends = [r.rstrip()[-1:] for r in rows if r.strip()]
                self.assertIn("█", ends, f"{screen}: no scroll bar thumb\n" + "\n".join(rows))


class Scrolling(Base):
    def test_history_pages_by_its_height_and_home_end_are_top_and_bottom(self):
        """History's PgDn moved 10 lines whatever its height. Home is the top (the newest event) and End the bottom
        (the oldest): Home / End are positional."""
        dash = opened("history")
        tl = dash.timeline
        self.assertNotEqual(tl["room"], 11)
        dash.key("pgdn"); rc.draw(dash, W, H)
        self.assertEqual(tl["i"], tl["room"] - 1)       # (its selection moves a page, as on every list)
        dash.key("end"); rc.draw(dash, W, H)
        self.assertEqual(tl["top"], tl["total"] - tl["room"])
        dash.key("home"); rc.draw(dash, W, H)
        self.assertEqual(tl["top"], 0)

    def test_zoom_pages_by_its_height_in_both_panes(self):
        """Zoom's PgUp / PgDn moved 15 lines whatever the panes' height."""
        dash = rc.frame_dash()
        n = dash._ns["a1"]
        n.lines = [Text(f"line {i}") for i in range(300)]
        n.details = ["\n".join(f"full {i} {j}" for j in range(200)) for i in range(300)]
        rc.SCREENS["zoom"][0](dash, "emoji", "phosphor")
        rc.draw(dash, W, H)
        z = proc_z(dash)
        dash.key("home"); dash.key("pgdn"); rc.draw(dash, W, H)
        self.assertNotEqual(z["room"], 15)
        self.assertEqual(z["cursor"], z["room"] - 1)
        dash.key("next"); rc.draw(dash, W, H)          # Tab: the full text
        dash.key("pgdn"); rc.draw(dash, W, H)
        self.assertEqual(z["dscroll"], z["droom"] - 1)

    def test_the_unused_help_scroll_table_is_gone(self):
        self.assertFalse(hasattr(d, "HELP_SCROLL"))


class Find(Base):
    """Zoom's full text and the viewer found the phrase; info's details found each word anywhere. Now one rule: a line
    holding every word matches, and each word in it is a match ("rate limit" in "limit then rate": 2 matches; a line
    with "rate" alone: none)."""
    LINES = ["limit then rate", "rate only", "nothing here"]

    def find(self, dash, words):
        dash.key("/"); type_in(dash, words); dash.key("enter")

    def test_zoom_full_text(self):
        dash = rc.frame_dash()
        dash._ns["a1"].details = ["\n".join(self.LINES)] * len(dash._ns["a1"].lines)
        rc.SCREENS["zoom-detail"][0](dash, "emoji", "phosphor")
        rc.draw(dash, W, H)
        self.find(dash, "rate limit")
        text = "\n".join(frame(dash).text)
        self.assertEqual(proc_z(dash)["dcount"], 2)
        self.assertIn("match 1 of 2", text)

    def test_the_viewer(self):
        from test_viewer import viewer_dash
        with tempfile.TemporaryDirectory() as t:
            dash, out = viewer_dash(Path(t))
            out.write_text("".join(l + "\n" for l in self.LINES))
            dash.key("e"); rc.draw(dash, 120, 40)
            self.find(dash, "rate limit")
            text = "\n".join(frame(dash, 120, 40).text)
            self.assertEqual(dash.viewer["count"], 2)
            self.assertIn("match 1 of 2", text)
            dash.key("]"); self.assertEqual(dash.viewer["m"], 1)

    def test_info_details(self):
        dash = opened("info")
        dash.info_output = lambda task, n=400: ("", list(self.LINES))
        dash.info_keys_to("details")
        rc.draw(dash, W, H)
        self.find(dash, "rate limit")
        text = "\n".join(frame(dash).text)
        self.assertEqual(dash.info["dcount"], 2)
        self.assertIn("match 1 of 2", text)


class Zoom(Base):
    def zoomed(self, focus="list"):
        dash = rc.frame_dash()
        n = dash._ns["a1"]
        n.lines = [Text(f"line {i}", style=dash.th["dim"]) for i in range(200)]
        n.details = [f"line {i} in full" for i in range(200)]
        rc.SCREENS["zoom"][0](dash, "emoji", "phosphor")
        proc_z(dash)["focus"] = focus
        return dash

    def test_the_line_list_follows_the_cursor_with_a_line_to_spare(self):
        """Zoom's lines scrolled with their own clamp: a cursor on the top row stayed there, with no line above it."""
        dash = self.zoomed()
        proc_z(dash).update(follow=False, cursor=100, top=100)
        rc.draw(dash, W, H)
        self.assertEqual(proc_z(dash)["top"], 99)

    def test_the_cursor_is_lit_in_one_color(self):
        """The cursor line was reversed in its own role color (a dim line: dim reversed), not lit as every list's
        selected row is."""
        dash = self.zoomed()
        proc_z(dash).update(follow=False, cursor=100, top=95)
        fr = frame(dash)
        y = next(y for y, row in enumerate(fr.text) if "line 100 " in row and "full" not in row)
        x = fr.text[y].index("line 100")
        st = fr.cells(y)[x][1]
        self.assertEqual(st.color, Style.parse(dash.th["fg"]).color)
        self.assertTrue(rc.is_reverse(st))

    def test_the_full_text_footer_has_no_stray_separator(self):
        """With no range note the full text's footer began with " · "."""
        dash = self.zoomed("detail")
        proc_z(dash).update(follow=False, cursor=3)
        _, foot = panel(frame(dash), " details")
        self.assertFalse(foot_text(foot).startswith("·"), foot)
        self.assertTrue(foot_text(foot).endswith("Esc back"), foot)


class Filter(Base):
    def test_the_move_keys_move_while_the_filter_is_typed(self):
        """Typing the grid / tree filter, ↑↓ and Tab did nothing; every other search moves the selection."""
        dash = opened("grid")
        dash.key("/")
        before = dash.sel
        dash.key("next")
        self.assertIsNotNone(dash.filter_edit)          # still typing
        self.assertNotEqual(dash.sel, before)
        line = str(dash.filter_line())
        self.assertIn("⏎ done", line)
        self.assertNotIn("keep", line)


class Saver(Base):
    def test_the_frame_uses_the_themes_box(self):
        """The screensaver's frame was rounded Unicode in every theme; mono's every other frame is ASCII."""
        for theme, corner in (("mono", "+"), ("dos", "╔"), ("neon", "╭")):
            with self.subTest(theme=theme):
                self.assertEqual(rc.frame("saver", theme, "emoji", (80, 24)).text[0][0], corner)


class Footers(Base):
    """At 80 columns every footer in these screens keeps its Esc hint last, uncut, right-aligned: the waiting list
    showed "Esc close · h-" (the hooks note after Esc), the session list dropped "Esc cancel", zoom's lines "Esc back"."""
    CASES = (("waits", " waiting on you", "Esc close"), ("picker", " sessions ", "Esc back"),
             ("overview", " live sessions", "Esc close"), ("history", " history ", "Esc close"),
             ("layouts", " saved layouts ", "Esc close"), ("keysets", " keysets ", "Esc close"),
             ("zoom", " Implement web", "Esc back"))

    def test_the_esc_hint_is_last_and_nothing_is_cut(self):
        for screen, title, esc in self.CASES:
            with self.subTest(screen=screen):
                dash = rc.frame_dash()
                dash.hooks_installed = lambda: False
                rc.SCREENS[screen][0](dash, "emoji", "phosphor")
                _, foot = panel(frame(dash, 80, 24), title)
                text = foot_text(foot.replace(" -  ✕ ─", "─" * 6))   # (the details' own - and X after it, on the line they share)
                self.assertTrue(text.endswith(esc), foot)
                self.assertNotIn("…", text)
                self.assertNotIn("Esc / ", text)
                self.assertLessEqual(len(foot) - len(foot.rstrip(LINE)), 4, f"{screen}: not right-aligned: {foot}")

    def test_the_viewer_names_its_page_keys(self):
        """The viewer's footer showed bare "PgUp/PgDn · Home/End"."""
        from test_viewer import viewer_dash
        with tempfile.TemporaryDirectory() as t:
            dash, _ = viewer_dash(Path(t), lines=300)
            dash.key("e")
            _, foot = panel(frame(dash, 160, 40), " b2.output")
            self.assertIn("PgUp/PgDn page", foot)
            self.assertIn("Home/End oldest/newest", foot)
            self.assertTrue(foot_text(foot).endswith("Esc close"), foot)

    def test_the_current_session_is_not_marked_with_the_cursor_glyph(self):
        """▶ is the cursor only: the session list and the overview used it for "current session"."""
        for screen, title, _ in PlainLists.LISTS[:2]:
            with self.subTest(screen=screen):
                rows, foot = panel(frame(opened(screen)), title)
                self.assertNotIn(d.icon("pointer", "emoji"), foot + "\n".join(rows))
                self.assertIn(f"{d.icon('current', 'emoji')} " + ("where you were" if screen == "picker" else "current"), foot)


if __name__ == "__main__":
    unittest.main()
