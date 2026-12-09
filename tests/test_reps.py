"""Run from the rep-counter folder:  python tests/test_reps.py"""
import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
from reps import RepCounter  # noqa: E402

RATE = 50


def session(counter, reps, depth_deg, rep_secs=2.0, noise=0.05):
    """Stand still 1 s, then do `reps` reps tilting the sensor `depth_deg` and back."""
    random.seed(1)
    t, done = 0.0, 0
    samples = [0.0] * RATE + [depth_deg * (1 - math.cos(2 * math.pi * i / (rep_secs * RATE))) / 2
                              for _ in range(reps) for i in range(int(rep_secs * RATE))] + [0.0] * RATE
    for deg in samples:
        a = math.radians(deg)
        jitter = lambda: random.uniform(-noise, noise)  # noqa: E731
        done += counter.update(math.sin(a) + jitter(), jitter(), math.cos(a) + jitter(), t)
        t += 1 / RATE
    return done


class RepCounterTest(unittest.TestCase):
    def test_full_squats_count_and_are_not_partial(self):
        c = RepCounter()
        self.assertEqual(session(c, 5, 90), 5)
        self.assertEqual(c.reps, 5)
        self.assertFalse(any(r["partial"] for r in c.history))

    def test_shallow_reps_count_but_are_flagged_partial(self):
        c = RepCounter()
        self.assertEqual(session(c, 3, 55), 3)
        self.assertTrue(all(r["partial"] for r in c.history))

    def test_small_wobbles_are_not_reps(self):
        self.assertEqual(session(RepCounter(), 5, 15), 0)

    def test_reset_recalibrates(self):
        c = RepCounter()
        session(c, 2, 90)
        c.reset()
        self.assertTrue(c.calibrating)
        self.assertEqual(c.state()["reps"], 0)


if __name__ == "__main__":
    unittest.main()
