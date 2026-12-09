"""Run from the project folder:  python tests/test_body.py"""
import unittest

from synth import make, squat
from body import Body


class BodyTest(unittest.TestCase):
    def test_angles(self):
        b = make({"left_hip": (0, 1), "left_knee": (0, 0), "left_ankle": (1, 0), "left_shoulder": (0, -1)}, side="")
        self.assertAlmostEqual(b.angle("left_hip", "left_knee", "left_ankle"), 90, places=5)
        self.assertAlmostEqual(b.angle("left_hip", "left_knee", "left_shoulder"), 180, places=5)
        self.assertAlmostEqual(b.tilt("left_knee", "left_hip"), 0, places=5)
        self.assertAlmostEqual(b.tilt("left_hip", "left_ankle"), 45, places=5)
        self.assertAlmostEqual(b.dist("left_hip", "left_ankle"), 2 ** .5, places=5)

    def test_aspect(self):
        """Portrait frame: x is a share of a narrower width, so the same 0..1 points tilt less."""
        kp = [(0.5, 0.5, 0.9)] * 17
        kp[11], kp[13] = (0.4, 0.4, 0.9), (0.6, 0.6, 0.9)  # left hip, left knee
        self.assertAlmostEqual(Body(kp, aspect=0.75).tilt("left_hip", "left_knee"), 36.87, delta=0.1)

    def test_found(self):
        b = squat()
        self.assertTrue(b.found("left_knee"))
        self.assertFalse(b.found("right_knee"))  # score too low
        off = make({"ankle": (0.5, 1.2)})
        self.assertFalse(off.found("left_ankle"))  # below the picture

    def test_near_side(self):
        self.assertEqual(squat(side="right_").near_side(("hip", "knee")), "right_")
        self.assertEqual(squat(side="left_").near_side(("hip", "knee")), "left_")


if __name__ == "__main__":
    unittest.main()
