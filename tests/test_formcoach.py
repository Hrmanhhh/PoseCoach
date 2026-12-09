"""Run from the rep-counter folder:  python tests/test_formcoach.py"""
import math
import os
import random
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
from formcoach import FormCoach  # noqa: E402

DT = 0.02  # 50 Hz, like the sketch


def rep(depth=88, secs=2.2, wobble=1.0):
    """Thigh angle samples for one rep plus 0.7 s standing."""
    n = int(secs / DT)
    dip = [depth * math.sin(math.pi * i / n) ** 2 + wobble * math.sin(i * DT * 40) * math.sin(math.pi * i / n) for i in range(n)]
    return dip + [2.0] * int(0.7 / DT)


class Rig:
    def __init__(self, coach):
        self.coach, self.t = coach, 0.0

    def run(self, degs, knee=None, lean=28, seen=True):
        """Feed sensor samples; with knee set, the phone also sends a pose every 0.1 s."""
        depth = max(degs)
        for i, d in enumerate(degs):
            if knee is not None and i % 5 == 0:
                k = 180 - (180 - knee) * min(1, d / depth)
                self.coach.add_pose(seen, k, lean * min(1, d / depth), t=self.t)
            self.coach.on_sample(self.t, d, d + random.uniform(-.75, .75))
            self.t += DT

    def calibrate(self, n=10, bad_at=None):
        for i in range(n):
            j = lambda v, s: v + random.uniform(-s, s)  # noqa: E731
            shallow = i == bad_at
            self.run(rep(58 if shallow else j(88, 5), j(2.2, .3)), knee=118 if shallow else j(85, 6), lean=j(28, 6))

    def stand(self, secs):
        self.run([2.0] * int(secs / DT))


class FormCoachTest(unittest.TestCase):
    def setUp(self):
        random.seed(3)
        self.coach = FormCoach()
        self.rig = Rig(self.coach)

    def test_camera_judges_calibration_reps(self):
        self.rig.calibrate(10, bad_at=6)
        s = self.coach.state()
        self.assertEqual(len(s["cal"]), 10)
        self.assertEqual([r["ok"] for r in s["cal"]].count(True), 9)
        self.assertEqual(s["cal"][6]["why"], "Not deep enough")
        self.assertTrue(s["ready"])

    def test_cannot_train_before_enough_good_reps(self):
        self.rig.calibrate(7)
        self.assertFalse(self.coach.train()["ok"])
        self.assertIsNone(self.coach.model)

    def test_can_reject_good_reps_but_not_approve_bad(self):
        self.rig.calibrate(10, bad_at=6)
        self.assertFalse(self.coach.reject(6)["ok"])
        self.assertTrue(self.coach.reject(0)["ok"])
        self.assertTrue(self.coach.state()["cal"][0]["rejected"])
        self.assertTrue(self.coach.state()["ready"])   # 8 good left: still enough
        self.coach.reject(1)
        self.assertFalse(self.coach.state()["ready"])  # 7 good: not enough

    def test_rep_out_of_camera_view_is_not_used(self):
        self.rig.run(rep(), knee=85, seen=False)
        self.assertEqual(self.coach.state()["cal"][0]["why"], "Camera lost you")

    def test_trained_model_flags_bad_workout_reps(self):
        self.rig.calibrate(10, bad_at=6)
        self.assertTrue(self.coach.train()["ok"])
        m = self.coach.model
        self.assertTrue(60 <= m["min_depth"] < m["typ_depth"])
        for r in (rep(secs=.9), rep(wobble=9), rep(depth=55), rep()):  # no camera now
            self.rig.run(r)
        self.assertTrue(self.coach.state()["in_set"])
        self.rig.stand(6)  # 5 s still ends the set
        s = self.coach.state()
        self.assertFalse(s["in_set"])
        self.assertEqual([r["issues"] for r in s["set_reps"]], [["Too fast"], ["Wobbly"], ["Too shallow"], []])
        self.assertEqual((s["sets"][0]["reps"], s["sets"][0]["good"]), (4, 1))
        self.assertTrue(s["feed"][0]["text"].startswith("Set done: 1 of 4 good"))

    def test_start_over_goes_back_to_calibrating(self):
        self.rig.calibrate(10)
        self.coach.train()
        self.coach.reset()
        self.rig.run(rep(), knee=85)
        s = self.coach.state()
        self.assertEqual((len(s["cal"]), s["cal"][0]["ok"], s["set_reps"]), (1, True, []))

    def test_camera_only_frames(self):
        """~9 fps camera results: thigh angle drives the reps, a few dropped frames don't break them."""
        t = 0.0
        for n in range(3):
            for i in range(int(2.2 * 9)):
                p = math.sin(math.pi * i / (2.2 * 9)) ** 2
                seen = i != 5  # one frame without the legs
                self.coach.on_frame(t, seen, thigh=90 * p, knee=180 - 95 * p, lean=30 * p)
                t += 1 / 9
            for _ in range(7):
                self.coach.on_frame(t, True, thigh=2, knee=178, lean=3)
                t += 1 / 9
        s = self.coach.state()
        self.assertEqual((s["count"], len(s["cal"])), (3, 3))
        self.assertTrue(all(r["ok"] for r in s["cal"]))
        self.assertTrue(80 < s["cal"][0]["depth"] <= 90)

    def test_legs_out_of_view_drops_half_seen_rep(self):
        t = 0.0
        for d in (10, 30, 50, 70):
            self.coach.on_frame(t, True, thigh=d, knee=120, lean=20)
            t += 1 / 9
        for _ in range(12):  # >1 s lost
            self.coach.on_frame(t, False)
            t += 1 / 9
        for d in (10, 5, 2):
            self.coach.on_frame(t, True, thigh=d, knee=178, lean=3)
            t += 1 / 9
        self.assertEqual(self.coach.state()["count"], 0)

    def test_model_and_sets_survive_restart(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "data", "formcoach.json")
            coach = FormCoach(path)
            rig = Rig(coach)
            rig.calibrate(10)
            coach.train()
            rig.run(rep())
            rig.stand(6)
            again = FormCoach(path)
            self.assertEqual(again.model, coach.model)
            self.assertEqual(again.state()["sets"][0]["reps"], 1)


if __name__ == "__main__":
    unittest.main()
