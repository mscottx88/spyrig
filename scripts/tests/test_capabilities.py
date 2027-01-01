"""Every capability the app states, tried wherever it states it (capabilities.py): the window contract's on every window in
every arrangement, each command on every screen it is listed for with every built-in keyset, each menu item against the key
it shows, each setting through every value. Nothing may fail, and nothing the app states may be without an expectation."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capabilities as cap


@unittest.skipUnless(hasattr(cap.os, "fork"), "tries each claim in a fork")
class Capabilities(unittest.TestCase):
    maxDiff = None

    def test_nothing_stated_is_without_an_expectation(self):
        self.assertEqual(cap.unclaimed(), [])

    def test_every_case_holds(self):
        got = cap.run_all([c for kind in cap.CASES for c in cap.CASES[kind]()])
        passed = {kind: sum(c[0] == kind and v == "pass" for c, v, _s in got) for kind in cap.CASES}
        self.assertTrue(all(passed.values()), passed)
        claims = {c[3] for c, v, _s in got if c[0] == "windows" and v == "pass"}
        self.assertEqual(set(cap.CLAIMS) - claims, set(), "claims that applied to no window")
        failed = [f"{cap.name(c)}: {seen}" for c, v, seen in got if v == "fail"]
        self.assertEqual(failed, [], f"{len(failed)} of {len(got)}")


if __name__ == "__main__":
    unittest.main()
