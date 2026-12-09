"""Run from the project folder:  python tests/test_posecam.py   (MediaPipe not needed)"""
import math
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as P

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
from posecam import ang, judge_landmarks, vert  # noqa: E402


def body(knee_bend=90, lean=30, vis=0.9, side=0):
    """33 landmarks: a side-on squat with the given knee angle and back lean (image coords, y down)."""
    pts = [P(x=0.5, y=0.5, visibility=0.1) for _ in range(33)]
    a, l = math.radians(knee_bend), math.radians(lean)
    hip = P(x=0.5, y=0.5, visibility=vis)
    knee = P(x=0.6, y=0.5, visibility=vis)  # thigh horizontal: knee -> hip points along -x
    ankle = P(x=0.6 - 0.1 * math.cos(a), y=0.5 + 0.1 * math.sin(a), visibility=vis)  # knee_bend from knee -> hip
    sh = P(x=0.5 + 0.2 * math.sin(l), y=0.5 - 0.2 * math.cos(l), visibility=vis)
    for k, p in zip((11, 23, 25, 27), (sh, hip, knee, ankle)):
        pts[k + side] = p
    return pts


class PoseCamTest(unittest.TestCase):
    def test_angles(self):
        self.assertAlmostEqual(ang(P(x=0, y=1), P(x=0, y=0), P(x=1, y=0)), 90, places=5)
        self.assertAlmostEqual(ang(P(x=0, y=1), P(x=0, y=0), P(x=0, y=-1)), 180, places=5)
        self.assertAlmostEqual(vert(P(x=0, y=0), P(x=0, y=1)), 0, places=5)
        self.assertAlmostEqual(vert(P(x=0, y=0), P(x=1, y=1)), 45, places=5)

    def test_squat_measured(self):
        b = body(knee_bend=85, lean=30)
        r = judge_landmarks(b, b)
        self.assertTrue(r["seen"])
        self.assertAlmostEqual(r["knee"], 85, delta=1)
        self.assertAlmostEqual(r["lean"], 30, delta=1)

    def test_right_side(self):
        b = body(side=1)
        r = judge_landmarks(b, b)
        self.assertTrue(r["seen"])

    def test_low_visibility_not_seen(self):
        b = body(vis=0.3)
        self.assertEqual(judge_landmarks(b, b), {"seen": False, "knee": None, "lean": None})

    def test_off_screen_not_seen(self):
        b = body()
        b[27].y = 1.2  # ankle guessed below the picture
        self.assertFalse(judge_landmarks(b, b)["seen"])


if __name__ == "__main__":
    unittest.main()
