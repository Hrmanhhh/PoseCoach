"""Run from the project folder:  python tests/test_coach.py

The coach gets frames with no exercise chosen: it must tell squats, push-ups and jumping jacks apart
by posture, count each and keep their stats.
"""
import unittest

import synth
from synth import Cam
from coach import Coach, catalog


class CoachTest(unittest.TestCase):
    def setUp(self):
        self.coach = Coach()
        self.cam = Cam(self.coach)

    def stats(self):
        return {s["key"]: s for s in self.coach.state()["stats"]}

    def test_finds_the_exercise_and_counts_it(self):
        self.cam.hold(synth.squat(thigh=3, knee=178, lean=3), 1)  # stand side-on: getting ready
        self.assertEqual(self.coach.active, "squat")
        for _ in range(3):
            self.cam.squat()
        s = self.coach.state()
        self.assertEqual((s["active"], s["count"], s["good"]), ("squat", 3, 3))

    def test_a_whole_workout(self):
        """Squats, push-ups, sit-ups, lunges, then jumping jacks facing the camera, with no pick."""
        self.cam.hold(synth.squat(thigh=3, knee=178, lean=3), 1)
        self.cam.squat()
        self.cam.squat(knee=120)
        self.cam.hold(synth.pushup(elbow=172), 1)
        self.assertEqual(self.coach.active, "pushup")
        self.cam.pushup()
        self.cam.pushup()
        self.cam.pushup(body=140)
        self.cam.hold(synth.situp(0), 1)
        self.assertEqual(self.coach.active, "situp")
        self.cam.situp()
        self.cam.situp(rise=48)
        self.cam.hold(synth.lunge(0), 1)
        self.assertEqual(self.coach.active, "lunge")
        for _ in range(3):
            self.cam.lunge()
        self.cam.hold(synth.jumping_jack(arms=15, feet=1), 1)
        self.assertEqual(self.coach.active, "jumping_jack")
        for _ in range(4):
            self.cam.jumping_jack()
        st = self.stats()
        self.assertEqual({k: (v["count"], v["good"]) for k, v in st.items()},
                         {"squat": (2, 1), "pushup": (3, 2), "situp": (2, 1), "lunge": (3, 3), "jumping_jack": (4, 4)})
        self.assertEqual(st["situp"]["top_issue"], "Come up higher")
        self.assertEqual(st["squat"]["top_issue"], "Not deep enough")
        self.assertEqual(st["pushup"]["top_issue"], "Hips sagging or piking")
        self.assertIsNone(st["jumping_jack"]["top_issue"])
        self.assertAlmostEqual(st["squat"]["avg_secs"], 2.0, delta=0.6)
        s = self.coach.state()
        self.assertEqual(s["count"], 14)
        self.assertEqual([r["exercise"] for r in s["reps"]],
                         ["squat"] * 2 + ["pushup"] * 3 + ["situp"] * 2 + ["lunge"] * 3 + ["jumping_jack"] * 4)

    def test_one_odd_frame_does_not_switch(self):
        self.cam.hold(synth.squat(thigh=3, knee=178, lean=3), 1)
        self.cam.frame(synth.pushup())
        self.cam.frame(synth.jumping_jack())
        self.assertEqual(self.coach.active, "squat")

    def test_nobody_counts_nothing(self):
        self.cam.hold(None, 2)
        s = self.coach.state()
        self.assertEqual((s["active"], s["count"]), (None, 0))

    def test_start_over(self):
        self.cam.hold(synth.squat(thigh=3, knee=178, lean=3), 1)
        self.cam.squat()
        self.coach.reset()
        s = self.coach.state()
        self.assertEqual((s["active"], s["count"], s["reps"]), (None, 0, []))

    def test_catalog(self):
        self.assertEqual([e["key"] for e in catalog()], ["squat", "lunge", "pushup", "situp", "jumping_jack"])


if __name__ == "__main__":
    unittest.main()
