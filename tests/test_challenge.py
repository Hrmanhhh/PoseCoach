import unittest

import synth
from synth import Cam
from challenge import COMBO_MAX, COMBO_STEP, COUNTDOWN, REP_POINTS, TASK_BONUS, Challenge
from coach import Coach

READY = {"squat": lambda c: c.hold(synth.squat(thigh=3, knee=178, lean=3), 1),
         "pushup": lambda c: c.hold(synth.pushup(elbow=172), 1),
         "situp": lambda c: c.hold(synth.situp(0), 1),
         "lunge": lambda c: c.hold(synth.lunge(0), 1),
         "jumping_jack": lambda c: c.hold(synth.jumping_jack(arms=15, feet=1), 1)}
GOOD = {"squat": Cam.squat, "pushup": Cam.pushup, "situp": Cam.situp, "lunge": Cam.lunge, "jumping_jack": Cam.jumping_jack}
BAD = {"squat": lambda c: c.squat(knee=120), "pushup": lambda c: c.pushup(body=140), "situp": lambda c: c.situp(rise=48)}


class ChallengeTest(unittest.TestCase):
    def setUp(self):
        self.coach = Coach()
        self.cam = Cam(self.coach)
        self.game = Challenge(clock=lambda: self.cam.t, seed=1)
        self.coach.listeners.append(self.game.on_rep)

    def go(self, secs=60):
        self.game.start(secs)
        self.assertEqual(self.game.state()["phase"], "countdown")
        self.cam.hold(None, COUNTDOWN + 0.2)
        self.assertEqual(self.game.state()["phase"], "running")

    def task(self):
        return self.game.state()["task"]

    def test_valid_reps_of_the_task_score(self):
        self.go()
        key = self.task()["exercise"]
        READY[key](self.cam)
        GOOD[key](self.cam)
        GOOD[key](self.cam)
        s = self.game.state()
        self.assertEqual((s["valid"], s["score"], s["task"]["done"], s["streak"]), (2, 2 * REP_POINTS, 2, 2))

    def test_finishing_a_task_gives_a_bonus_and_a_different_exercise(self):
        self.go(180)
        first = self.task()
        READY[first["exercise"]](self.cam)
        for _ in range(first["reps"]):
            GOOD[first["exercise"]](self.cam)
        s = self.game.state()
        self.assertEqual(s["tasks_done"], 1)
        self.assertNotEqual(s["task"]["exercise"], first["exercise"])
        self.assertNotEqual(s["next"]["exercise"], s["task"]["exercise"])
        combo = sum(min(COMBO_MAX, 1 + n // COMBO_STEP) for n in range(1, first["reps"] + 1))
        self.assertEqual(s["score"], combo * REP_POINTS + TASK_BONUS)
        self.assertTrue(s["feed"][-1]["task_done"])

    def test_a_bad_rep_scores_nothing_and_breaks_the_combo(self):
        self.go()
        self.game.task = {"exercise": "squat", "reps": 10, "done": 0}
        READY["squat"](self.cam)
        self.cam.squat()
        BAD["squat"](self.cam)
        s = self.game.state()
        self.assertEqual((s["valid"], s["missed"], s["streak"], s["score"]), (1, 1, 0, REP_POINTS))
        self.assertEqual(s["feed"][-1]["why"], "Not deep enough")

    def test_other_exercises_do_not_count(self):
        self.go()
        self.game.task = {"exercise": "pushup", "reps": 5, "done": 0}
        READY["squat"](self.cam)
        self.cam.squat()
        s = self.game.state()
        self.assertEqual((s["valid"], s["off"], s["score"]), (0, 1, 0))

    def test_reps_before_the_start_and_after_the_end_do_not_count(self):
        self.game.task = None
        READY["squat"](self.cam)
        self.cam.squat()
        self.go(60)
        self.game.task = {"exercise": "squat", "reps": 99, "done": 0}
        self.cam.hold(None, 60)
        s = self.game.state()
        self.assertEqual(s["phase"], "done")
        READY["squat"](self.cam)
        self.cam.squat()
        s = self.game.state()
        self.assertEqual((s["valid"], s["score"], s["left"]), (0, 0, 0))
        self.assertEqual(len(s["best"]), 1)

    def test_best_scores_are_kept_and_sorted(self):
        for points in (30, 10, 50):
            self.go()
            self.game.score = points
            self.cam.hold(None, 61)
            self.game.state()
        s = self.game.state()
        self.assertEqual([b["score"] for b in s["best"]], [50, 30, 10])
        self.assertEqual(s["rank"], 1)

    def test_stop_and_unknown_duration(self):
        self.assertEqual(self.game.start(7)["secs"], 60)
        self.game.stop()
        s = self.game.state()
        self.assertEqual((s["phase"], s["task"], s["best"]), ("idle", None, []))


if __name__ == "__main__":
    unittest.main()
