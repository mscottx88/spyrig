"""/ search on the session list, the overview, history, the waiting list, the e viewer and zoom: lists filter their rows (every word, any case), text panes find the phrase (lit,
Enter or ] next, [ previous). Same keys everywhere: / opens it (letters stay letters: TEXT_ENTRY), Enter keeps it,
Esc clears it, Esc again closes the screen; q and ? are typed while typing."""
import sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "scripts"), str(HERE.parents[1] / "demo")]

import dashboard as d   # noqa: E402
import stage            # noqa: E402
from proc_help import proc_z, shown

W, H = 160, 45


def typed(sc, text: str, plain: bool = False) -> None:
    """Type text as the key decoder sends it while TEXT_ENTRY is set (Typed), or as plain one-character keys."""
    for ch in text:
        sc.key(ch if plain else d.Typed(ch))


def screen(sc, theme: str | None = None) -> str:
    if theme:
        sc.dash.set_theme(theme)
    lines, _ = sc.draw(None, W, H, fresh=False)
    return stage.plain(lines)


class SearchHelper(unittest.TestCase):
    def tearDown(self):
        d.TEXT_ENTRY.clear()

    def test_keys_words_and_phrases(self):
        s = d.Search()
        s.open()
        self.assertTrue(d.TEXT_ENTRY.is_set())
        self.assertEqual([s.key(k) for k in (d.Typed("esc"), "q", "?", "\x7f", "up", "f1")], ["edit", "edit", "edit", "edit", "move", "ignore"])
        self.assertEqual(s.q, "escq")                       # a typed "esc" is text, not Esc
        s.q = "rate  LIMIT"
        self.assertTrue(s.matches("the limiter's rate"))
        self.assertFalse(s.matches("rate only"))
        self.assertEqual(s.spans("Rate limit, rate LIMIT"), [])        # find: the phrase as typed ("rate  limit": two spaces)
        s.q = "rate limit"
        self.assertEqual(s.spans("Rate limit, rate LIMIT"), [(0, 10), (12, 22)])
        self.assertEqual(s.key("enter"), "done")
        self.assertFalse(d.TEXT_ENTRY.is_set())
        self.assertTrue(s.kept and not s.typing)
        s.open()
        self.assertEqual(s.key("esc"), "clear")
        self.assertEqual((s.q, s.typing, d.TEXT_ENTRY.is_set()), ("", False, False))


class SessionList(unittest.TestCase):
    def test_slash_filters_typed_and_plain_letters_jump_and_the_preview_follows(self):
        with stage.open_scenario("many-sessions") as sc:
            sc.refresh()
            opened_on = sc.dash.tasks
            sc.key("s")
            sc.key("/")
            self.assertTrue(d.TEXT_ENTRY.is_set())
            typed(sc, "q?")                                  # q and ? are typed, not quit / help
            self.assertIsNotNone(sc.dash.picker); self.assertFalse(getattr(sc.dash, "help", False))
            self.assertIn("no session matches", screen(sc))
            sc.key("\x7f"); sc.key("\x7f")
            typed(sc, "dea")
            typed(sc, "d", plain=True)                       # a plain key (no TEXT_ENTRY) is typed too
            text = screen(sc)
            self.assertIn("/ dead_  1 of 6", text)
            rows = sc.dash.picker["rows"]
            self.assertEqual(rows[sc.dash.picker["i"]]["state"], "dead")       # the selection is a listed row
            self.assertIn("legacy-batch", text)
            self.assertNotIn("orders-api ", text.split("/ dead")[1].split("preview ·")[0])
            sc.key("enter")                                  # keeps it: the keys work the list again
            self.assertFalse(d.TEXT_ENTRY.is_set())
            self.assertEqual(sc.dash.tasks.parent.name[:8], "2c9de4b5")   # the session behind follows the selection
            self.assertIn("legacy-batch", screen(sc).splitlines()[0])     # its project on the top border
            sc.key("esc")
            self.assertEqual(sc.dash.picker["search"].q, "")                  # Esc clears
            self.assertIsNotNone(sc.dash.picker)
            sc.key("/"); typed(sc, "active"); sc.key("enter")
            sc.key("2")                                      # 1–9: the rows as listed
            self.assertIsNone(sc.dash.picker)
            self.assertEqual(sc.dash.tasks.parent.name[:8], "03a217af")
            self.assertEqual(sc.dash.last_session, opened_on)   # ` goes back where the list opened, not to a preview
            sc.key("s"); sc.key("down"); sc.key("down")
            self.assertNotEqual(sc.dash.tasks.parent.name[:8], "03a217af")       # previewing another session
            sc.key("esc")
            self.assertIsNone(sc.dash.picker)                # no search: Esc closes...
            self.assertEqual(sc.dash.tasks.parent.name[:8], "03a217af")          # ...and goes back to where it opened

    def test_mono_shows_the_search_line(self):
        with stage.open_scenario("many-sessions", theme="mono") as sc:
            sc.refresh(); sc.key("s"); sc.key("/"); typed(sc, "idle")
            self.assertIn("/ idle_  1 of 6", screen(sc))
            sc.key("esc")
            d.TEXT_ENTRY.clear()


class Overview(unittest.TestCase):
    def test_filters_live_sessions_by_title_state_and_waits(self):
        with stage.open_scenario("many-sessions") as sc:
            sc.refresh(); sc.key("m"); sc.draw(None, W, H, fresh=True)
            sc.key("/"); typed(sc, "ask")                     # the state's name, not only its label
            text = screen(sc)
            self.assertIn("/ ask_  1 of 5", text)
            self.assertIn("Apple Pay", text); self.assertNotIn("Nightly stock", text)
            sc.key("\x7f"); sc.key("\x7f"); sc.key("\x7f"); typed(sc, "your turn")
            self.assertIn("2 of 5", screen(sc))
            sc.key("enter"); sc.key("down"); sc.key("enter")  # the second listed: docs-site
            self.assertIsNone(sc.dash.overview)
            self.assertIn("docs-site", str(sc.dash.tasks))


class History(unittest.TestCase):
    def test_filters_events_and_says_when_none_match(self):
        with stage.open_scenario("busy-deep") as sc:
            sc.refresh(); sc.key("H"); sc.key("/"); typed(sc, "overloaded retry")
            text = screen(sc)
            self.assertRegex(text, r"/ overloaded retry_  \d+ of \d+")
            body = [l for l in text.splitlines() if " ago" in l and "error" in l]
            self.assertTrue(body)
            self.assertNotIn("agent started", text)
            typed(sc, "zzz")
            self.assertIn("no event matches", screen(sc))
            sc.key("esc"); self.assertIsNotNone(sc.dash.timeline)
            sc.key("esc"); self.assertIsNone(sc.dash.timeline)


class Waits(unittest.TestCase):
    def test_filters_and_enter_jumps_to_the_row_listed(self):
        with stage.open_scenario("busy-deep") as sc:
            sc.refresh(); sc.key("w"); sc.key("/"); typed(sc, "load-test")
            text = screen(sc)
            self.assertIn("/ load-test_  1 of", text)
            self.assertIn("permission: Bash", text); self.assertNotIn("question: Store", text)
            sc.key("enter"); sc.key("enter")                 # keep, then jump
            self.assertIsNone(sc.dash.waits)
            self.assertIn("Load-test", sc.dash._ns[sc.dash.sel].title)


class Viewer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def open_log(self, sc, lines):
        p = Path(self.tmp.name) / "run.log"
        p.write_text("".join(l + "\n" for l in lines))
        fv = d.FileView(p); fv.poll()
        sc.dash.viewer = {"fv": fv, "what": "output · run", "top": 0, "follow": True, "wrap": False, "room": 10, "total": 0}
        return p

    def test_find_lights_steps_through_matches_and_pauses_following(self):
        with stage.open_scenario("busy-deep") as sc:
            sc.refresh()
            p = self.open_log(sc, [f"line {i}" + (" FAIL limiter" if i % 25 == 0 else "") for i in range(200)])
            screen(sc)
            self.assertTrue(sc.dash.viewer["follow"])
            sc.key("/"); typed(sc, "fail")
            self.assertFalse(sc.dash.viewer["follow"])                       # paused while finding
            text = screen(sc)
            self.assertIn("/ fail_  match 8 of 8", text)                     # nearest at or after the view (the end)
            self.assertIn("line 175 FAIL", text)
            sc.key("enter"); sc.key("]")
            self.assertIn("line 0 FAIL", screen(sc))                         # ] wraps to the first match
            sc.key("]"); sc.key("]")
            text = screen(sc)
            self.assertIn("match 3 of 8", text); self.assertIn("line 50 FAIL", text)
            sc.key("["); sc.key("["); sc.key("[")
            self.assertIn("match 8 of 8", screen(sc))                        # wraps
            with p.open("a") as f:
                f.write("line 200 FAIL\n")
            sc.dash.viewer["fv"].poll()
            self.assertIn("of 9", screen(sc))
            self.assertFalse(sc.dash.viewer["follow"])
            sc.key("esc")                                                    # clears: following again
            self.assertTrue(sc.dash.viewer["follow"]); self.assertIsNotNone(sc.dash.viewer)
            sc.key("esc"); self.assertIsNone(sc.dash.viewer)

    def test_matches_are_lit_reverse_and_bold_in_mono(self):
        with stage.open_scenario("busy-deep", theme="mono") as sc:
            sc.refresh()
            self.open_log(sc, ["alpha", "beta needle gamma", "delta"])
            sc.key("/"); typed(sc, "needle"); sc.key("enter")
            lines, _ = sc.draw(None, W, H, fresh=False)
            row = next(r for r in lines if any("beta" in s.text for s in r))  # the log line, not the search line
            lit = [s for s in row if s.text == "needle"]
            self.assertTrue(lit)
            self.assertTrue(all(s.style.reverse and s.style.bold for s in lit))

    def test_a_transcript_is_searched_as_shown(self):
        with stage.open_scenario("busy-deep") as sc:
            sc.refresh()
            sc.dash.sel = "main"; sc.key("e")
            sc.key("/"); typed(sc, "token-bucket"); sc.key("enter")
            text = screen(sc)
            self.assertRegex(text, r"match 1 of \d+")
            self.assertNotIn('"type"', text)


class Zoom(unittest.TestCase):
    def test_lines_filter_the_cursor_moves_among_them_and_a_click_picks_the_right_one(self):
        with stage.open_scenario("busy-deep") as sc:
            sc.refresh(); sc.dash.sel = "main"; sc.key("enter")
            self.assertEqual(shown(sc.dash), "zoom")
            total = len(sc.dash._ns["main"].lines)
            sc.key("/"); typed(sc, "edit")
            text = screen(sc)
            idx = proc_z(sc.dash)["idx"]
            self.assertTrue(idx); self.assertLess(len(idx), total)
            self.assertIn(f"/ edit_  {len(idx)} of {total} lines", text)
            sc.key("enter")
            self.assertEqual(proc_z(sc.dash)["cursor"], idx[-1])                    # following: the last listed line
            sc.key("up")
            screen(sc)
            if len(idx) > 1:
                self.assertEqual(proc_z(sc.dash)["cursor"], idx[-2])
            lines, _ = sc.draw(None, W, H, fresh=False)
            at = stage.find(lines, lambda m: m.get("region", ("",))[0] == "zlist")
            hit = d.hit_at(lines, *at)
            first_row = hit["_top"] + 1 + proc_z(sc.dash)["lead"]                  # past the border and the search line
            ev = d.Mouse("press", 10, first_row); ev.hit = d.hit_at(lines, 10, first_row)
            sc.dash.key(ev)
            self.assertEqual(proc_z(sc.dash)["cursor"], idx[proc_z(sc.dash)["top"]])
            sc.key("esc"); screen(sc); self.assertIsNone(proc_z(sc.dash)["idx"])   # cleared, still in zoom
            self.assertEqual(shown(sc.dash), "zoom")

    def test_slash_in_the_full_text_finds_and_q_is_typed(self):
        with stage.open_scenario("busy-deep") as sc:
            sc.refresh(); sc.dash.sel = "main"; sc.key("enter")
            sc.key("next")                                                    # Tab: the full-text pane
            sc.key("/"); typed(sc, "q")
            self.assertEqual(shown(sc.dash), "zoom")                            # q typed, not quit
            sc.key("\x7f"); typed(sc, "the"); sc.key("enter")
            text = screen(sc)
            n = proc_z(sc.dash)["dcount"]
            if n:
                self.assertIn(f"match 1 of {n}", text)
                sc.key("]")
                self.assertEqual(proc_z(sc.dash)["dm"], 1 % n)
            else:
                self.assertIn("no match", text)
            before = sc.dash.tasks
            sc.key("[")                                                       # a find kept: [ is its, not the sessions'
            self.assertEqual(sc.dash.tasks, before)
            sc.key("esc"); self.assertEqual(shown(sc.dash), "zoom")             # clears the find
            sc.key("esc"); self.assertEqual((shown(sc.dash), proc_z(sc.dash)["focus"]), ("zoom", "list"))   # then back to the lines
            sc.key("esc"); self.assertNotEqual(shown(sc.dash), "zoom")          # then leaves zoom


def marked_runs(lines) -> list[tuple[int, str, bool]]:
    """(row, text, on a reversed row) of each run of underlined cells on the screen, the menus' letters apart: the letters
    a search marked."""
    out = []
    for y, row in enumerate(lines):
        cur, rev = "", False
        for s in [*row, None]:
            if s is not None and s.style is not None and s.style.underline and s.style.meta.get("hit", ("",))[0] != "menu":
                cur += s.text
                rev = rev or bool(s.style.reverse)
            elif cur:
                out.append((y, cur, rev))
                cur, rev = "", False
    return out


def covered(run: str, word: str) -> bool:
    """Every cell of a marked run lies in some occurrence of the word (any case; touching or overlapping occurrences
    make one run); a run cut by the ellipsis ends in the word's first letters, the … taking the mark."""
    run, word = run.lower(), word.lower()
    if run.endswith("…"):
        run = run[:-1]
        cut = next((m for m in range(min(len(word) - 1, len(run)), 0, -1) if run.endswith(word[:m])), 0)
        run = run[:len(run) - cut]
        if not run:   # the match sits under the … itself, or its first letters end the run
            return True
    hit = [False] * len(run)
    for i in range(len(run)):
        if run.startswith(word, i):
            hit[i:i + len(word)] = [True] * len(word)
    return all(hit)


class Marks(unittest.TestCase):
    """Every place a search word
    appears in a listed row is marked (underline and bold: never color alone), exactly those letters, as you type,
    the selected (reversed) row included; in a color theme and in mono."""
    def tearDown(self):
        d.TEXT_ENTRY.clear()

    def test_helper_marks_each_word_any_case_and_merges_overlaps(self):
        src = d.Text("xABcx abd")
        out = d.mark_matches(src, ["ab", "bc"], "underline")
        self.assertEqual([r[1] for r in marked_runs([list(out.render(d.WRAP_CONSOLE))])], ["ABc", "ab"])
        self.assertEqual(src.spans, [])                                          # the caller's Text is left alone

    def check(self, scenario, keys, word, selected=True, theme=None, within=None):
        for th in (theme, "mono"):
            with self.subTest(theme=th or "default"), stage.open_scenario(scenario, **({"theme": th} if th else {})) as sc:
                sc.refresh()
                for k in keys:
                    sc.key(k)
                inside = lambda lines, runs: runs if within is None else within(lines, runs)
                self.assertEqual(inside(*(lambda ls: (ls, marked_runs(ls)))(sc.draw(None, W, H, fresh=False)[0])), [])   # nothing marked before /
                sc.key("/")
                for n in range(1, len(word) + 1):                                # per keystroke
                    typed(sc, word[n - 1])
                    lines = sc.draw(None, W, H, fresh=False)[0]
                    runs = inside(lines, marked_runs(lines))
                    self.assertTrue(runs, word[:n])
                    for _, text, _ in runs:                                       # exactly the matched letters
                        self.assertTrue(covered(text, word[:n]), (text, word[:n]))
                if selected:   # on the selected row's line: only its name is lit, the marks anywhere in it
                    lit_rows = {y for y, row in enumerate(lines) if any(s.style is not None and s.style.reverse for s in row)}
                    self.assertTrue(any(y in lit_rows for y, *_ in runs), "the selected row keeps its marks")

    def test_session_list(self):
        self.check("many-sessions", ["s"], "docs", within=self.dialog(" sessions ", "preview ·"))

    def dialog(self, title, foot):
        """Only a dialog's own rows count: the windows behind it show round it."""
        def rows(lines, runs):
            text = ["".join(s.text for s in row) for row in lines]
            top = next(y for y, t in enumerate(text) if title in t)
            bottom = next(y for y, t in enumerate(text) if y > top and foot in t)
            return [r for r in runs if top < r[0] < bottom]
        return rows

    def test_overview(self):
        self.check("many-sessions", ["m"], "your", within=self.dialog(" live sessions", "Esc "))

    def test_history(self):
        self.check("busy-deep", ["H"], "retry", selected=False)                  # no selected row

    def test_waiting_list(self):
        self.check("busy-deep", ["w"], "bash")

    def test_zoom_lines(self):
        self.check("busy-deep", ["enter"], "edit")

    def test_settings(self):
        self.check("busy-deep", ["o"], "theme")

    def test_help(self):
        self.check("busy-deep", ["?"], "zoom", selected=False)                   # its cursor is on a group heading

    def test_info(self):
        self.check("busy-deep", ["i"], "load")                                # in the rows' own text (not only details)


class InfoDetails(unittest.TestCase):
    """The details pane finds in what it shows (the header and every
    output line), and the list's search also looks in each task's command and output."""
    GATE = "b3d20ad24"   # busy-deep's Playwright gate: 70 output lines, "spec.ts:12" twice (tests 9 and 49)

    def tearDown(self):
        d.TEXT_ENTRY.clear()

    def focus_gate(self, sc):
        sc.key("i")
        screen(sc)
        sc.dash.info["i"] = [tid for _, tid in sc.dash._info_rows].index(self.GATE)
        sc.dash.info["focus"] = "details"   # as ⏎ on a task with no box, a click or Tab would

    def test_find_lights_the_letters_steps_and_scrolls(self):
        for theme in (None, "mono"):
            with self.subTest(theme=theme or "default"), \
                    stage.open_scenario("busy-deep", **({"theme": theme} if theme else {})) as sc:
                sc.refresh()
                self.focus_gate(sc)
                sc.key("/"); typed(sc, "q?")
                self.assertIsNotNone(sc.dash.info); self.assertFalse(sc.dash.help)   # q and ? typed
                self.assertFalse(getattr(sc.dash.info_search(), "typing", False))   # the details' find, not the list's
                for _ in "q?":
                    sc.key("\x7f")
                typed(sc, "spec.ts:12"); sc.key("enter")
                lines, _ = sc.draw(None, W, H, fresh=False)
                text = stage.plain(lines)
                self.assertIn("match 1 of 2", text)
                lit = [s for row in lines if any("[chromium]" in s.text for s in row)    # the output, not the title
                       for s in row if s.text.lower() == "spec.ts:12"]
                self.assertTrue(lit)
                self.assertTrue(all(s.style.reverse and s.style.bold for s in lit))  # never color alone
                self.assertTrue(any(s.style.underline for s in lit))                 # the current one
                back = sc.dash.info["dback"]
                sc.key("]")
                lines, _ = sc.draw(None, W, H, fresh=False)
                text = stage.plain(lines)
                self.assertIn("match 2 of 2", text)
                self.assertNotEqual(sc.dash.info["dback"], back)                     # the view moved to it
                self.assertIn("49 [chromium] › rate-limit.spec.ts:12:5", text)
                self.assertTrue(any("spec.ts:12:5" in l for l in sc.dash.info["shown_out"]))   # what y copies
                sc.key("[")
                self.assertIn("match 1 of 2", screen(sc))
                sc.key("esc")                                                        # clears the find
                self.assertEqual(sc.dash.info["focus"], "details")
                self.assertNotIn("match 1 of 2", screen(sc))
                sc.key("esc"); self.assertEqual(sc.dash.info["focus"], "list")       # then back to the list

    def test_the_list_search_looks_in_the_details_and_opens_on_the_match(self):
        with stage.open_scenario("busy-deep") as sc:
            sc.refresh()
            sc.key("i")
            sc.key("/"); typed(sc, "playwright"); sc.key("enter")
            text = screen(sc)
            self.assertIn("Run e2e on webkit (queued on the test lock) · queued · in command", text)   # its command only
            self.assertNotIn("Playwright e2e gate · running · in", text)                 # its title matched
            sc.key("/")
            for _ in "playwright":
                sc.key("\x7f")
            typed(sc, "retry-after"); sc.key("enter")
            text = screen(sc)
            self.assertIn("Run the Playwright e2e gate · running · in output", text)
            sc.dash.info["focus"] = "details"
            lines, _ = sc.draw(None, W, H, fresh=False)
            text = stage.plain(lines)
            self.assertRegex(text, r"details / retry-after\s+match 1 of \d+")            # found there at once
            self.assertTrue([s for row in lines for s in row if s.text == "Retry-After" and s.style.reverse])
            sc.key("esc"); screen(sc)                                                   # cleared: it stays cleared
            self.assertNotIn("match 1 of", screen(sc))


class Docs(unittest.TestCase):
    def test_every_copy_mentions_the_search(self):
        skill = (HERE.parents[1] / "skills" / "dashboard" / "SKILL.md").read_text()
        readme = (HERE.parents[1] / "README.md").read_text()
        helps = " ".join(desc for _, rows in d.HELP for _, desc in rows)
        for where, text in (("HELP", helps), ("docstring", d.__doc__), ("SKILL.md", skill), ("README.md", readme)):
            with self.subTest(where=where):
                self.assertRegex(text, r"/`? \**(searches|finds|search|find)")   # Markdown: `/` searches, `/` **search**
                if where in ("SKILL.md", "README.md"):   # the new screens are named too, not only help, settings and info
                    self.assertRegex(text, r"/`? \**finds")
        for screen_ in ("sessions", "waits", "viewer", "process"):
            self.assertIn("/", [k for _, k, _ in d.KEY_SCREENS[screen_]], screen_)


if __name__ == "__main__":
    unittest.main()
