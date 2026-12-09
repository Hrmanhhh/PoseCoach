"""Run from the project folder:  python tests/test_posecam.py   (LiteRT not needed)"""
import math
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as P

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
from posecam import ang, judge_keypoints, vert  # noqa: E402


def body(knee_bend=90, lean=30, score=0.8, side=0):
    """17 COCO keypoints: a side-on squat with the given knee angle and back lean (square frame, y down)."""
    kp = [P(x=0.5, y=0.5, score=0.1) for _ in range(17)]
    a, l = math.radians(knee_bend), math.radians(lean)
    hip = P(x=0.5, y=0.5, score=score)
    knee = P(x=0.6, y=0.5, score=score)  # thigh horizontal: knee -> hip points along -x
    ankle = P(x=0.6 - 0.1 * math.cos(a), y=0.5 + 0.1 * math.sin(a), score=score)  # knee_bend from knee -> hip
    sh = P(x=0.5 + 0.2 * math.sin(l), y=0.5 - 0.2 * math.cos(l), score=score)
    for k, p in zip((5, 11, 13, 15), (sh, hip, knee, ankle)):
        kp[k + side] = p
    return kp


class PoseCamTest(unittest.TestCase):
    def test_angles(self):
        self.assertAlmostEqual(ang(P(x=0, y=1), P(x=0, y=0), P(x=1, y=0)), 90, places=5)
        self.assertAlmostEqual(ang(P(x=0, y=1), P(x=0, y=0), P(x=0, y=-1)), 180, places=5)
        self.assertAlmostEqual(vert(P(x=0, y=0), P(x=0, y=1)), 0, places=5)
        self.assertAlmostEqual(vert(P(x=0, y=0), P(x=1, y=1)), 45, places=5)

    def test_squat_measured(self):
        r = judge_keypoints(body(knee_bend=85, lean=30))
        self.assertTrue(r["seen"])
        self.assertAlmostEqual(r["knee"], 85, delta=1)
        self.assertAlmostEqual(r["lean"], 30, delta=1)
        self.assertAlmostEqual(r["thigh"], 90, delta=1)  # thigh level in body()

    def test_aspect(self):
        """A portrait frame: x is a share of a narrower width, so the same 0..1 points mean a smaller lean."""
        kp = body(lean=45)
        self.assertAlmostEqual(judge_keypoints(kp, aspect=0.75)["lean"], math.degrees(math.atan(0.75)), delta=0.5)

    def test_right_side(self):
        self.assertTrue(judge_keypoints(body(side=1))["seen"])

    def test_low_score_not_seen(self):
        self.assertEqual(judge_keypoints(body(score=0.2)), {"seen": False, "thigh": None, "knee": None, "lean": None})

    def test_off_screen_not_seen(self):
        kp = body()
        kp[15].y = 1.2  # ankle below the picture
        self.assertFalse(judge_keypoints(kp)["seen"])


if __name__ == "__main__":
    unittest.main()
