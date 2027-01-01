"""Every visual promise of the help is checked on the finished screen, in every theme (visuals.py says how)."""
import unittest

import capabilities as cap
import visuals


class Visuals(unittest.TestCase):
    def test_every_effect_the_help_names_has_a_check(self):
        self.assertTrue(visuals.promises(), "the help's list of effects was not found")
        self.assertEqual(visuals.unclaimed(), [], "an effect or a Motion setting with no check in visuals.CHECKS")

    def test_every_effect_is_seen_whole_and_leaves_no_trace(self):
        got = visuals.run_all(visuals.cases())
        broken = [f"{cap.name(case)}: {why}" for case, verdict, why in got if verdict == "fail"]
        self.assertEqual(broken, [], f"{len(broken)} of {len(got)} cases")
        shown = {case[0] for case, verdict, _ in got if verdict == "pass"}
        self.assertEqual([k for k, (*_, check) in visuals.CHECKS.items() if check and k not in shown], [],
                         "a check that never applied proves nothing")


if __name__ == "__main__":
    unittest.main()
