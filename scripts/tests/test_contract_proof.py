"""The window contract proof (contract_proof) in the suite: every cell at 160x45 in phosphor (SPYRIG_CONTRACT=all: every
size and theme), the report printed with each skip's reason and each failure's gap, the suite failing on a regression,
on a gap that fails another way or skips, or on a gap closed but still listed. And the window state report it reads:
written only when SPYRIG_STATE names a file, and the frames the same either way."""
import json, os, sys, tempfile, unittest, unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
import contract_proof as cp
from test_icons import _frame_dash, _render


@unittest.skipUnless(sys.platform.startswith("linux"), "needs a pseudo-terminal and /proc")
class ContractProof(unittest.TestCase):
    def test_every_window_kind_against_the_contract(self):
        looks = cp.LOOKS if os.environ.get("SPYRIG_CONTRACT") == "all" else cp.LOOKS[:1]
        got = cp.run_all(looks)
        print("\n" + cp.report(got) + "\n" + "\n".join(cp.details(got)), file=sys.stderr)
        self.assertEqual(len(got), len(cp.cells()) * len(looks), "a cell did not run")
        self.assertEqual({(c[0], c[1]) for c, _ in got}, {(k.label, cap) for k in cp.KINDS for cap in cp.CAPS},
                         "a kind or a capability has no cell")
        for (cell, look), (r, text) in got.items():
            if r == "fail":
                with self.subTest(cell="/".join(cell), look=look):
                    self.assertIn("--- before ---", text, "a failure without its screens")
                    self.assertIn("--- after ---", text, "a failure without its screens")
        for v in cp.verdicts(got):
            with self.subTest(v.split(":", 1)[0]):
                self.fail(v)

    def test_the_keys_of_the_other_built_in_keysets_do_the_same(self):
        for keyset in ("Vim", "Arrows"):
            got = cp.run_all(cp.LOOKS[:1], keyset=keyset, way="keys")
            print(f"\n{keyset}: " + cp.report(got).splitlines()[-2].strip(), file=sys.stderr)
            for v in cp.verdicts(got):
                with self.subTest(keyset=keyset, cell=v.split(":", 1)[0]):
                    self.fail(v)


class Verdicts(unittest.TestCase):
    """What fails the suite, on made-up results."""
    LOOK = cp.LOOKS[0]

    def setUp(self):
        """A gap to judge by: EXPECTED holds none while every cell passes."""
        gap = unittest.mock.patch.dict(cp.EXPECTED, {("help", "C15", "mouse"): ("C15", "no saved layouts in the Window menu")})
        gap.start()
        self.addCleanup(gap.stop)

    def failure(self, cell):
        """A failure text for an expected cell, as its check would raise it."""
        return f"AssertionError: {cp.EXPECTED[cell][1]}: (0, 1)\n--- before ---\n\n--- after ---\n"

    def test_an_expected_gap_that_fails_for_its_reason_keeps_the_suite_green(self):
        cell = next(iter(cp.EXPECTED))
        self.assertEqual(cp.verdicts({(cell, self.LOOK): ("fail", self.failure(cell))}), [])

    def test_an_expected_gap_that_fails_another_way_fails_the_suite(self):
        cell = next(iter(cp.EXPECTED))
        got = cp.verdicts({(cell, self.LOOK): ("fail", "AssertionError: the waiting list did not open")})
        self.assertEqual(len(got), 1)
        self.assertIn("fails another way than its gap", got[0])
        self.assertIn("the waiting list did not open", got[0])

    def test_an_expected_gap_that_skips_fails_the_suite(self):
        cell = next(iter(cp.EXPECTED))
        got = cp.verdicts({(cell, self.LOOK): ("skip", "no room")})
        self.assertEqual(len(got), 1)
        self.assertIn("skips (no room) though EXPECTED lists it", got[0])

    def test_a_reason_is_the_first_line_up_to_the_state_with_numbers_as_hashes(self):
        self.assertEqual(cp.reason("AssertionError: dragged by (8, 4): (1, 2), not (3, 4)\nmore"), "dragged by (#, #)")
        self.assertEqual(cp.reason("RuntimeError: the check broke at line 12"), "RuntimeError")

    def test_a_cell_not_expected_to_fail_fails_the_suite_naming_it(self):
        cell = next(c for c in cp.cells() if c not in cp.EXPECTED)
        got = cp.verdicts({(cell, self.LOOK): ("fail", "boom")})
        self.assertEqual(len(got), 1)
        self.assertIn("/".join(cell), got[0])
        self.assertIn("boom", got[0])

    def test_an_expected_gap_that_passes_fails_the_suite(self):
        cell = next(iter(cp.EXPECTED))
        got = cp.verdicts({(cell, self.LOOK): ("pass", "")})
        self.assertEqual(len(got), 1)
        self.assertIn("remove it from EXPECTED", got[0])

    def test_a_skip_never_fails_the_suite(self):
        self.assertEqual(cp.verdicts({(("session window", "C6", "mouse"), self.LOOK): ("skip", "D1")}), [])

    def test_every_expected_cell_is_a_cell_and_names_its_gap(self):
        cells = set(cp.cells())
        for size in (None, *cp.SMALL):
            look = self.LOOK if size is None else (size, 24, "phosphor", "symbols")
            for cell, (gap, why) in cp.expected(look).items():
                self.assertIn(cell, cells)
                self.assertRegex(gap, r"^(C\d+b?|D\d|G\d+)$")
                self.assertTrue(why and why == why.strip(), f"{cell}: no reason")
        for size, cells_there in cp.SMALL.items():   # SMALL: only what differs from EXPECTED at that size
            for cell, (gap, why) in cells_there.items():
                self.assertNotEqual(cp.EXPECTED.get(cell, (None, None))[1], why, f"{cell} at {size}: as EXPECTED has it")

    def test_the_report_has_a_line_per_kind_and_the_totals(self):
        results = {(c, self.LOOK): ("pass", "") for c in cp.cells()}
        text = cp.report(results)
        for k in cp.KINDS:
            self.assertIn(k.label, text)
        self.assertIn(f"{len(results)} pass, 0 fail, 0 skipped", text)


@unittest.skipUnless(sys.platform.startswith("linux"), "needs a pseudo-terminal and /proc")
class OneCell(unittest.TestCase):
    """A cell on its own app: a check that crashes fails the cell, with its screens; the tree's cells skip where the tree
    has no room."""

    def test_a_crash_fails_the_cell_with_the_screens_before_and_after(self):
        def boom(c, way):
            raise RuntimeError("the check broke")
        disk = cp.Disk()
        try:
            with unittest.mock.patch.dict(cp.CHECKS, {"C15": boom}):
                got, text = cp.run_cell(disk, ("box", "C15", "mouse"), cp.LOOKS[0])
        finally:
            disk.close()
        self.assertEqual(got, "fail")
        self.assertIn("RuntimeError: the check broke", text)
        self.assertIn("--- before ---", text)
        self.assertIn("--- after ---", text)

    def test_the_tree_skips_under_47_columns(self):
        got, why = cp.run_cell(None, ("process tree", "C4", "keys"), (46, 24, "phosphor", "symbols"))
        self.assertEqual((got, why), ("skip", "the process tree is hidden under 47 columns"))


class StateReport(unittest.TestCase):
    """The window state the proof reads (SPYRIG_STATE): unset, a frame writes nothing."""

    def test_unset_a_frame_writes_no_state(self):
        dash = _frame_dash("emoji")
        with unittest.mock.patch.object(d, "STATE_FILE", None), \
                unittest.mock.patch.object(d.Dashboard, "write_state", side_effect=AssertionError("written")):
            dash.render(160, 45, fresh=False)

    def test_set_a_frame_writes_the_windows_once_until_they_change(self):
        dash = _frame_dash("emoji")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "state.json")
            with unittest.mock.patch.object(d, "STATE_FILE", path):
                dash.render(160, 45, fresh=False)
                got = json.loads(Path(path).read_text())
                self.assertEqual(set(got), {"keys", "front", "ws", "windows", "panes", "parts"})
                self.assertEqual([w["on"] for w in got["windows"]], ["session"])
                self.assertEqual(got["windows"][0]["rect"][2], 160)
                os.remove(path)
                dash.render(160, 45, fresh=False)
                self.assertFalse(os.path.exists(path), "the same windows written again")

    def test_the_frames_are_the_same_with_the_report_or_without(self):
        frames = []
        with tempfile.TemporaryDirectory() as tmp:
            for path in (None, os.path.join(tmp, "state.json")):
                dash = _frame_dash("emoji")
                with unittest.mock.patch.object(d, "STATE_FILE", path):
                    frames.append([_render(dash.render(160, 45, fresh=False), 160, 45) for _ in range(2)])
        self.assertEqual(frames[0], frames[1])

    def test_a_file_that_cannot_be_written_never_stops_a_frame(self):
        dash = _frame_dash("emoji")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "missing", "state.json")
            with unittest.mock.patch.object(d, "STATE_FILE", path):
                dash.render(160, 45, fresh=False)
                os.mkdir(os.path.join(tmp, "missing"))
                dash.render(160, 45, fresh=False)   # (the next frame tries again)
            self.assertTrue(os.path.exists(path))


if __name__ == "__main__":
    unittest.main()
