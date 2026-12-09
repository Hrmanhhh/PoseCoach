"""Run from the project folder:  python tests/test_exercises.py

Each exercise on synthetic poses: the signal is ~0 at rest and reaches `full` at the bottom of a
rep, and each check passes a good rep and fails the fault it is meant to catch.
"""
import unittest

import synth
from exercises import EXERCISES, JUMPING_JACK, PUSHUP, SQUAT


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
        self.assertEqual(set(EXERCISES), {"squat", "pushup", "jumping_jack"})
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

    def test_side_exercise_needs_only_one_side(self):
        self.assertFalse(JUMPING_JACK.seen(synth.squat(), "left_"))  # one side only: not enough for a front view


if __name__ == "__main__":
    unittest.main()
