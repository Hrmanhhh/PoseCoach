"""Run from the project folder:  python tests/test_repcounter.py"""
import unittest

import synth
from synth import FPS, Cam
from repcounter import RepCounter


class RepCounterTest(unittest.TestCase):
    def setUp(self):
        self.counter = RepCounter("squat")
        self.cam = Cam(self.counter)

    def test_counts_and_judges_squats(self):
        self.cam.squat()
        self.cam.squat(knee=118)
        self.cam.squat(lean=55)
        self.assertEqual((self.counter.count, self.counter.good), (3, 1))
        reps = self.cam.reps
        self.assertEqual([r["why"] for r in reps], ["Good", "Not deep enough", "Leaning too far"])
        self.assertTrue(0.85 < reps[0]["depth"] <= 1.0)
        self.assertAlmostEqual(reps[0]["secs"], 2.0, delta=0.6)
        self.assertAlmostEqual(reps[1]["values"]["Knee"], 118, delta=1)

    def test_shallow_dip_is_not_a_rep(self):
        self.cam.rep(synth.squat, thigh=(3, 40))
        self.assertEqual(self.counter.count, 0)

    def test_a_few_dropped_frames_are_fine(self):
        self.cam.squat(drop=(5, 9))
        self.assertEqual(self.cam.reps[0]["why"], "Good")

    def test_rep_mostly_out_of_view(self):
        self.cam.squat(drop=range(8, 15))  # 7 frames in a row mid-rep, under LOST_SECS
        self.assertEqual(self.cam.reps[0]["why"], "Camera lost you")

    def test_gone_for_a_second_drops_the_rep(self):
        for d in (10, 30, 50, 70):
            self.cam.frame(synth.squat(thigh=d, knee=120))
        self.cam.hold(None, 1.3)
        self.cam.hold(synth.squat(thigh=3, knee=178, lean=3), 1)
        self.assertEqual(self.counter.count, 0)

    def test_pushups(self):
        self.counter = RepCounter("pushup")
        self.cam = Cam(self.counter)
        self.cam.pushup()
        self.cam.pushup(body=140)
        self.cam.pushup(elbow=120)
        self.assertEqual([r["why"] for r in self.cam.reps], ["Good", "Hips sagging or piking", "Not low enough"])

    def test_jumping_jacks(self):
        self.counter = RepCounter("jumping_jack")
        self.cam = Cam(self.counter)
        for _ in range(3):
            self.cam.jumping_jack()
        self.cam.jumping_jack(arms=125)
        self.assertEqual((self.counter.count, self.counter.good), (4, 3))
        self.assertEqual(self.cam.reps[-1]["why"], "Arms not overhead")

    def test_lunges(self):
        self.counter = RepCounter("lunge")
        self.cam = Cam(self.counter)
        self.cam.lunge()
        self.cam.lunge(depth=0.07)
        self.assertEqual([r["why"] for r in self.cam.reps], ["Good", "Not deep enough"])

    def test_situps(self):
        self.counter = RepCounter("situp")
        self.cam = Cam(self.counter)
        self.cam.situp()
        self.cam.situp(rise=48)
        self.cam.situp(rise=30)  # not up far enough to be a rep
        self.assertEqual([r["why"] for r in self.cam.reps], ["Good", "Come up higher"])

    def test_start_over(self):
        self.cam.squat()
        self.counter.reset()
        self.assertEqual((self.counter.count, self.counter.good, self.counter.progress), (0, 0, 0.0))


if __name__ == "__main__":
    unittest.main()
