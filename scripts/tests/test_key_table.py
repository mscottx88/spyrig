"""With the Default keyset every key does what it did before there were keysets, on every screen (key_table.py; its table
was recorded on the app without them). Only K, which had no use, now opens the keysets."""
import json, sys, unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import key_table as kt

OPENS_KEYSETS = {"grid", "tree", "zoom", "zoom-detail", "zoom-detail+find", "help docked"}


class DefaultKeys(unittest.TestCase):
    def test_every_key_does_what_it_did(self):
        was = json.loads(kt.TABLE.read_text())
        self.assertEqual(set(was), set(kt.STATES))
        with ProcessPoolExecutor(6) as pool:
            now = {s: t for got in pool.map(kt.table, [[s] for s in kt.STATES]) for s, t in got.items()}
        changed = {(s, k) for s in was for k in {*was[s], *now[s]} if was[s].get(k) != now[s].get(k)}
        self.assertEqual(changed, {(s, "K") for s in OPENS_KEYSETS})
        self.assertEqual({now[s]["K"].split()[0] for s in OPENS_KEYSETS}, {"keysets"})


if __name__ == "__main__":
    unittest.main()
