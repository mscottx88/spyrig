"""Phase 4: grid rows with no empty cells (and arrows that follow them); agents no longer stuck "waiting"."""
import io, os, sys, time, unittest, unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard as d
from rich.console import Console
from rich.text import Text
from test_attention import SessionCase, AID, msg
from test_dashboard import _settings_dash

CORNERS = "┌╔╭┏+"


def boxes(n: int, lines: int = 1) -> dict:
    ns = {"main": d.Node("main", "main", "main session", None, "active", 0, [Text(f"m{i}") for i in range(lines)])}
    for i in range(1, n):
        ns[f"a{i}"] = d.Node(f"a{i}", "agent", f"agent {i}", "main", "running", i, [Text(f"x{j}") for j in range(lines)])
    return ns


def grid_text(dash, ns, width, avail=40) -> tuple[list[str], int]:
    body, pages = dash.grid(ns, width, avail)
    con = Console(width=width, height=avail, record=True, file=io.StringIO(), color_system=None)
    con.print(body, height=avail)
    return con.export_text().splitlines(), pages


class RowCounts(unittest.TestCase):
    def test_extra_boxes_go_to_later_rows_and_no_row_is_short(self):
        self.assertEqual(d.row_counts(5, 3), [2, 3])     # the owner's example
        self.assertEqual(d.row_counts(5, 2), [1, 2, 2])
        self.assertEqual(d.row_counts(7, 3), [2, 2, 3])
        self.assertEqual(d.row_counts(0, 3), [])
        for cols in (1, 2, 3):
            for n in range(1, 10):
                with self.subTest(n=n, cols=cols):
                    counts = d.row_counts(n, cols)
                    self.assertEqual(sum(counts), n)
                    self.assertEqual(len(counts), -(-n // cols))      # the row count the old grid used
                    self.assertLessEqual(max(counts), cols)
                    self.assertEqual(counts, sorted(counts))          # earlier rows: fewer, wider boxes
                    self.assertLessEqual(max(counts) - min(counts), 1)


class Grid(unittest.TestCase):
    def test_one_to_nine_boxes_fill_every_row_at_several_widths(self):
        for width in (80, 150, 220):
            for n in range(1, 10):
                with self.subTest(width=width, n=n):
                    dash = _settings_dash("mono")
                    ns = boxes(n)
                    lines, pages = grid_text(dash, ns, width)
                    self.assertEqual(pages, 1)
                    cols = max(1, min(3, width // 70, n))
                    counts = d.row_counts(n, cols)
                    # the line under the window's title line, and each line between two rows of boxes, carries the
                    # names of the boxes under it, each after its corner or junction (shared borders)
                    tops = [l for l in lines[1:] if "main session" in l or "agent " in l]
                    if n == 1:   # a box alone has the window's title line for its top (one title line per window)
                        self.assertEqual(tops, [])              # its name is a label there
                        self.assertIn("main session", lines[0])
                    else:
                        self.assertEqual([l.count("+-  ") for l in tops], counts)
                    rows: dict = {}
                    for b, (x, y, w, h) in dash._rects.items():
                        if b != dash.DOC:
                            rows.setdefault(y, []).append((x, w, b))
                    self.assertEqual(sorted(rows[min(rows)])[0][2], "main")          # the main session is first
                    self.assertEqual(min(rows), 0 if n == 1 else 1)                   # under the title line
                    for l in lines:
                        self.assertEqual(len(l), width)                              # the widths sum to the full width
                        self.assertNotEqual(l[-1], " ", l)                           # no blank cell at a row's end
                        self.assertNotEqual(l[0], " ", l)
                    for row in rows.values():                                        # each row is full
                        row.sort()
                        self.assertEqual((row[0][0], sum(row[-1][:2])), (0, width))
                        # one line between two boxes: each starts on the last column of the one before
                        self.assertTrue(all(a[0] + a[1] - 1 == b[0] for a, b in zip(row, row[1:])))

    def test_every_theme_fills_the_rows(self):
        for name in d.THEMES:
            with self.subTest(theme=name):
                dash = _settings_dash(name)
                lines, _ = grid_text(dash, boxes(5), 220)
                self.assertTrue(all(len(l) == 220 and l[-1] != " " for l in lines[:6]))

    def test_arrows_follow_the_layout_and_tab_keeps_its_order(self):
        dash = _settings_dash()
        grid_text(dash, boxes(5), 220)                       # rows: [main, a1] then [a2, a3, a4]
        moves = [("down", "main", "a2"), ("down", "a1", "a4"), ("up", "a3", "main"), ("up", "a4", "a1"),
                 ("right", "a4", "a4"), ("left", "a2", "a2"), ("right", "a2", "a3"), ("left", "a1", "main"),
                 ("up", "main", "main"), ("down", "a3", "a3")]
        for k, start, want in moves:
            with self.subTest(k=k, start=start):
                dash.sel = start
                dash.key(k)
                self.assertEqual(dash.sel, want)
        self.assertEqual(dash.order, ["main", "a1", "a2", "a3", "a4"])
        dash.sel = "a1"; dash.key("next"); self.assertEqual(dash.sel, "a2")    # Tab: the same order as before
        dash.sel = "a4"; dash.key("next"); self.assertEqual(dash.sel, "main")

    def test_paging_still_works(self):
        dash = _settings_dash()
        ns = boxes(9, lines=30)
        _, pages = grid_text(dash, ns, 220, avail=8)
        self.assertGreater(pages, 1)
        first = list(dash.per_page[0])
        dash.sel = first[0]; dash.key("pgdn")
        self.assertEqual(dash.sel, dash.per_page[1][0])
        dash.sel = "main"
        for _ in range(8):
            dash.key("down")
            grid_text(dash, ns, 220, avail=8)
        self.assertEqual(dash.page, len(dash.per_page) - 1)                      # ↓ crosses onto later pages
        for _ in range(8):
            dash.key("up")
            grid_text(dash, ns, 220, avail=8)
        self.assertEqual(dash.page, 0)                                           # and ↑ back


class StaleWaiting(SessionCase):
    def agent_with_background(self, s, tid="bq1", tool="Bash", result=None, age=60.0):
        out = s.tasks / f"{tid}.output"
        out.write_text("working\n")
        s.write(s.agent,
                msg("user", 1, "task"),
                msg("assistant", 2, [{"type": "tool_use", "id": "u1", "name": tool,
                                      "input": {"run_in_background": True, "description": "watch", "command": "sleep 99"}}]),
                msg("user", 3, [{"type": "tool_result", "tool_use_id": "u1", "content": result or
                                 f"Command running in background with ID: {tid}. Output is being written to: {out}. ok"}]),
                msg("assistant", 4, "Waiting for it."))
        then = time.time() - age
        os.utime(s.agent, (then, then))
        return out

    def state(self, s, held):
        with unittest.mock.patch.object(d, "open_files", return_value=held):
            ns = s.nodes()
        return ns[AID].state if AID in ns else None

    def test_waiting_while_its_command_runs(self):
        s = self.session()
        out = self.agent_with_background(s)
        self.assertEqual(self.state(s, {str(out.resolve()): [4242]}), "waiting")

    def test_finished_once_nothing_it_launched_is_alive(self):
        s = self.session()
        self.agent_with_background(s)
        self.assertEqual(self.state(s, {}), "reported")          # nothing holds the output: it folds as finished

    def test_finished_when_the_notification_says_so_even_if_something_holds_the_file(self):
        s = self.session()
        out = self.agent_with_background(s)
        s.write(s.agent, msg("user", 5, "<task-notification><task-id>bq1</task-id><status>completed</status></task-notification>"))
        os.utime(s.agent, (time.time() - 60,) * 2)
        self.assertEqual(self.state(s, {str(out.resolve()): [4242]}), "reported")

    def test_parked_past_the_stale_window_stays_waiting_while_its_command_lives(self):
        # an agent parked on its own background work is never hidden while that work
        # lives, however long it is quiet (its command was missing from the tree under a 5-minute stale setting)
        s = self.session()
        out = self.agent_with_background(s, age=s.dash.a.stale * 60 + 30)
        self.assertEqual(self.state(s, {str(out.resolve()): [4242]}), "waiting")
        s2 = self.session()
        self.agent_with_background(s2, age=s2.dash.a.stale * 60 + 30)
        self.assertIsNone(self.state(s2, {}))                                # nothing alive, past stale: hidden

    def test_a_monitor_counts_until_it_expires(self):
        s = self.session()
        self.agent_with_background(s, tid="m7", tool="Monitor", result="Monitor started (task m7, expires in 30m unless …)")
        # the launch was logged days before: long expired by now
        self.assertEqual(self.state(s, {}), "reported")
        s2 = self.session()
        self.agent_with_background(s2, tid="m8", tool="Monitor", result="Monitor started (task m8, expires in 30m unless …)")
        with unittest.mock.patch.object(d.time, "time", return_value=d.epoch("2026-11-26T20:10:00Z")):
            os.utime(s2.agent, (d.epoch("2026-11-26T20:09:00Z"),) * 2)
            self.assertEqual(self.state(s2, {}), "waiting")


if __name__ == "__main__":
    unittest.main()
