"""Checks for the fault hunter. Run: python -m unittest discover tests"""
import os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from twinloop.hunter import Scenario, evaluate, hunt
from twinloop.st import STPLC


def plc(name):
    src = open(os.path.join(ROOT, "examples", name + ".st")).read()
    return lambda: STPLC(src)


class TestHunter(unittest.TestCase):
    def test_estop_during_push_is_caught_in_v2(self):
        sc = Scenario(seed=0, n_boxes=1, spawn_every=2.5, rejects=(True,), jam=False,
                      flicker=False, estop_at=8.0, estop_len=1.0)
        self.assertIn("E-stop ignored", evaluate(plc("SortCell_v2"), sc))
        self.assertNotIn("E-stop ignored", evaluate(plc("SortCell_robust"), sc))

    def test_hunt_is_reproducible_and_finds_v2_bug(self):
        a = hunt(plc("SortCell_v2"), runs=150, seed=1)[0]
        b = hunt(plc("SortCell_v2"), runs=150, seed=1)[0]
        self.assertEqual(a, b)
        self.assertTrue(any("E-stop ignored" in r["broken"] for r in a))

    def test_robust_survives(self):
        runs, minimal = hunt(plc("SortCell_robust"), runs=150, seed=3)
        self.assertEqual(minimal, {})


if __name__ == "__main__":
    unittest.main()
