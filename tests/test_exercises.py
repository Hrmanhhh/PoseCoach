"""Run from the project folder:  python tests/test_exercises.py

Each exercise on synthetic poses: the signal is ~0 at rest and reaches `full` at the bottom of a
rep, and each check passes a good rep and fails the fault it is meant to catch.
"""
import unittest

import synth
from exercises import EXERCISES, JUMPING_JACK, LUNGE, PUSHUP, SIT_UP, SQUAT, classify


def values(ex, body):
    s = ex.side(body)
    return {c.label: c.measure(body, s) for c in ex.checks}


def failures(ex, body):
    v = values(ex, body)
    return [c.fail for c in ex.checks if not c.passes(v[c.label])]


class ExercisesTest(unittest.TestCase):
    def assertSignal(self, ex, rest, bottom):
        self.assertLess(ex.signal(rest, ex.side(rest)), ex.end, "rest must be under `end`")
        self.assertGreater(ex.signal(bottom, ex.side(bottom)), ex.start, "a rep must pass `start`")

    def test_registry(self):
        self.assertEqual(set(EXERCISES), {"squat", "lunge", "pushup", "situp", "jumping_jack"})
        for ex in EXERCISES.values():
            self.assertLess(ex.end, ex.start)
            self.assertLessEqual(ex.start, ex.full)

    def test_squat(self):
        self.assertSignal(SQUAT, synth.squat(thigh=5, knee=178, lean=3), synth.squat(thigh=90))
        self.assertTrue(SQUAT.seen(synth.squat(), "left_"))
        self.assertEqual(failures(SQUAT, synth.squat(knee=85, lean=30)), [])
        self.assertEqual(failures(SQUAT, synth.squat(knee=120)), ["Not deep enough"])
        self.assertEqual(failures(SQUAT, synth.squat(lean=55)), ["Leaning too far"])
        self.assertEqual(SQUAT.side(synth.squat(side="right_")), "right_")

    def test_pushup(self):
        self.assertSignal(PUSHUP, synth.pushup(elbow=172), synth.pushup(elbow=85))
        self.assertEqual(failures(PUSHUP, synth.pushup(elbow=85, body=175)), [])
        self.assertEqual(failures(PUSHUP, synth.pushup(elbow=120)), ["Not low enough"])
        self.assertEqual(failures(PUSHUP, synth.pushup(elbow=85, body=145)), ["Hips sagging or piking"])

    def test_jumping_jack(self):
        self.assertSignal(JUMPING_JACK, synth.jumping_jack(arms=15, feet=1), synth.jumping_jack(arms=165, feet=2))
        self.assertTrue(JUMPING_JACK.seen(synth.jumping_jack(), "left_"))
        self.assertEqual(failures(JUMPING_JACK, synth.jumping_jack(arms=165, feet=2)), [])
        self.assertEqual(failures(JUMPING_JACK, synth.jumping_jack(arms=120, feet=2)), ["Arms not overhead"])
        self.assertEqual(failures(JUMPING_JACK, synth.jumping_jack(arms=165, feet=1.2)), ["Feet not wide enough"])

    def test_lunge(self):
        self.assertSignal(LUNGE, synth.lunge(0), synth.lunge(0.15))
        self.assertEqual(failures(LUNGE, synth.lunge(0.15)), [])
        self.assertEqual(failures(LUNGE, synth.lunge(0.07)), ["Not deep enough"])
        self.assertEqual(failures(LUNGE, synth.lunge(0.15, lean=35)), ["Keep your chest up"])

    def test_situp(self):
        self.assertSignal(SIT_UP, synth.situp(0), synth.situp(70))
        self.assertEqual(failures(SIT_UP, synth.situp(70)), [])
        self.assertEqual(failures(SIT_UP, synth.situp(45)), ["Come up higher"])
        self.assertEqual(failures(SIT_UP, synth.situp(70, knee=150)), ["Keep your knees bent"])

    def test_classify_by_posture(self):
        for body, key in [(synth.squat(thigh=3, knee=178, lean=3), "squat"), (synth.squat(thigh=90, lean=55), "squat"),
                          (synth.squat(side="right_"), "squat"), (synth.pushup(), "pushup"), (synth.pushup(elbow=80, body=140), "pushup"),
                          (synth.jumping_jack(), "jumping_jack"), (synth.jumping_jack(arms=165, feet=2), "jumping_jack"),
                          (synth.lunge(0), "lunge"), (synth.lunge(0.15), "lunge"), (synth.situp(0), "situp"), (synth.situp(70), "situp")]:
            self.assertEqual(getattr(classify(body), "key", None), key)
        self.assertIsNone(classify(None))
        self.assertIsNone(classify(synth.make({"hip": (0.5, 0.5)})))  # too little in view

    def test_side_exercise_needs_only_one_side(self):
        self.assertFalse(JUMPING_JACK.seen(synth.squat(), "left_"))  # one side only: not enough for a front view
        self.assertFalse(LUNGE.seen(synth.squat(), "left_"))         # needs both legs


if __name__ == "__main__":
    unittest.main()
