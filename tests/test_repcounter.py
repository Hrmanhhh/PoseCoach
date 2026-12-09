"""Run from the project folder:  python tests/test_repcounter.py"""
import math
import unittest

import synth
from repcounter import RepCounter, catalog

FPS = 9  # about what the board's pose model gives


class Cam:
    """Feeds RepCounter frames the way main.py does."""

    def __init__(self, counter):
        self.counter, self.t = counter, 0.0

    def frame(self, body):
        out = self.counter.on_frame(self.t, body)
        self.t += 1 / FPS
        return out

    def rep(self, pose, secs=2.2, drop=(), **bottom):
        """One rep: each keyword goes from its rest value to its bottom value and back (rest, bottom)."""
        n = int(secs * FPS)
        for i in range(n):
            p = math.sin(math.pi * i / n) ** 2
            self.frame(None if i in drop else pose(**{k: a + (b - a) * p for k, (a, b) in bottom.items()}))
        for _ in range(int(0.8 * FPS)):
            self.frame(pose(**{k: a for k, (a, _) in bottom.items()}))

    def squat(self, knee=85, lean=30, **kw):
        self.rep(synth.squat, thigh=(3, 90), knee=(178, knee), lean=(3, lean), **kw)


class RepCounterTest(unittest.TestCase):
    def setUp(self):
        self.counter = RepCounter("squat")
        self.cam = Cam(self.counter)

    def test_counts_and_judges_squats(self):
        self.cam.squat()
        self.cam.squat(knee=118)
        self.cam.squat(lean=55)
        s = self.counter.state()
        self.assertEqual((s["exercise"], s["count"], s["good"]), ("squat", 3, 1))
        self.assertEqual([r["why"] for r in s["reps"]], ["Good", "Not deep enough", "Leaning too far"])
        self.assertTrue(0.85 < s["reps"][0]["depth"] <= 1.0)
        self.assertAlmostEqual(s["reps"][0]["secs"], 2.0, delta=0.6)
        self.assertEqual(s["reps"][1]["values"][0][0], "Knee")
        self.assertAlmostEqual(s["reps"][1]["values"][0][1], 118, delta=1)

    def test_shallow_dip_is_not_a_rep(self):
        self.cam.rep(synth.squat, thigh=(3, 40))
        self.assertEqual(self.counter.state()["count"], 0)

    def test_a_few_dropped_frames_are_fine(self):
        self.cam.squat(drop=(5, 9))
        self.assertEqual(self.counter.state()["reps"][0]["why"], "Good")

    def test_rep_mostly_out_of_view(self):
        self.cam.squat(drop=range(8, 15))  # 7 frames in a row mid-rep, under LOST_SECS
        self.assertEqual(self.counter.state()["reps"][0]["why"], "Camera lost you")

    def test_gone_for_a_second_drops_the_rep(self):
        for d in (10, 30, 50, 70):
            self.cam.frame(synth.squat(thigh=d, knee=120))
        for _ in range(FPS + 2):
            self.cam.frame(None)
        for _ in range(FPS):
            self.cam.frame(synth.squat(thigh=3, knee=178, lean=3))
        self.assertEqual(self.counter.state()["count"], 0)

    def test_other_exercises(self):
        self.counter.set_exercise("pushup")
        self.cam.rep(synth.pushup, elbow=(172, 85))
        self.cam.rep(synth.pushup, elbow=(172, 85), body=(178, 140))
        self.counter.set_exercise("jumping_jack")
        self.assertEqual(self.counter.state()["count"], 0)  # switching starts over
        for _ in range(3):
            self.cam.rep(synth.jumping_jack, secs=1.2, arms=(15, 165), feet=(1, 2))
        s = self.counter.state()
        self.assertEqual((s["exercise"], s["count"], s["good"]), ("jumping_jack", 3, 3))
        self.assertEqual(s["reps"][0]["values"][1][2], "× hips")

    def test_pushup_judged(self):
        self.counter.set_exercise("pushup")
        self.cam.rep(synth.pushup, elbow=(172, 85))
        self.cam.rep(synth.pushup, elbow=(172, 85), body=(178, 140))
        self.assertEqual([r["why"] for r in self.counter.state()["reps"]], ["Good", "Hips sagging or piking"])

    def test_unknown_exercise(self):
        self.assertFalse(self.counter.set_exercise("burpee")["ok"])
        self.assertEqual(self.counter.exercise.key, "squat")

    def test_start_over(self):
        self.cam.squat()
        self.counter.reset()
        s = self.counter.state()
        self.assertEqual((s["count"], s["good"], s["reps"], s["progress"]), (0, 0, [], 0.0))

    def test_catalog(self):
        self.assertEqual([e["key"] for e in catalog()], ["squat", "pushup", "jumping_jack"])


if __name__ == "__main__":
    unittest.main()
