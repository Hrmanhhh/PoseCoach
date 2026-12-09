"""Pose from the phone camera, judged on the board.

The phone (Arduino IoT Remote app) streams frames to the board; MediaPipe Pose Full finds the body
here and turns each frame into what FormCoach needs: is the leg fully seen, how far does the knee
bend, how far does the back lean.

No Arduino imports, so it can be tested on a PC (tests/test_posecam.py). MediaPipe is imported only
when a PoseJudge is created, so the geometry below can be tested without it.
"""
import math
import os

MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "pose_landmarker_full.task")
SHOULDER, HIP, KNEE, ANKLE = 11, 23, 25, 27  # left side; the right side is +1
MIN_VIS = 0.6
# Skeleton lines for the page: shoulders, arms, torso, legs (MediaPipe landmark indices)
BONES = [(11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (11, 23), (12, 24), (23, 24),
         (23, 25), (25, 27), (24, 26), (26, 28), (27, 31), (28, 32)]


def ang(a, b, c):
    """Angle at b (degrees) between b->a and b->c, in the image plane."""
    v1, v2 = (a.x - b.x, a.y - b.y), (c.x - b.x, c.y - b.y)
    norm = math.hypot(*v1) * math.hypot(*v2) or 1.0
    return math.degrees(math.acos(max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / norm))))


def vert(top, bot):
    """Tilt of the segment top->bot from vertical (degrees): 0 = upright."""
    return math.degrees(math.atan2(abs(bot.x - top.x), abs(bot.y - top.y)))


def judge_landmarks(norm, world):
    """One person's landmarks (normalized image, world) -> {"seen", "knee", "lean"}.

    MediaPipe always returns all 33 points, guessing ones off screen: only trust frames where the
    shoulder, hip, knee and ankle of the side facing the camera are inside the picture and
    confidently seen.
    """
    side = 0 if (norm[KNEE].visibility or 0) >= (norm[KNEE + 1].visibility or 0) else 1
    seen = all((norm[k + side].visibility or 0) > MIN_VIS and 0 < norm[k + side].x < 1 and 0 < norm[k + side].y < 1
               for k in (SHOULDER, HIP, KNEE, ANKLE))
    if not seen:
        return {"seen": False, "knee": None, "lean": None}
    sh, hip, kn, an = (world[k + side] for k in (SHOULDER, HIP, KNEE, ANKLE))
    return {"seen": True, "knee": ang(hip, kn, an), "lean": vert(sh, hip)}


class PoseJudge:
    """MediaPipe Pose Landmarker (full model, CPU, video mode) for one person."""

    def __init__(self, model=MODEL):
        from mediapipe import Image, ImageFormat  # noqa: F401 (heavy import, kept out of tests)
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python.vision import PoseLandmarker, PoseLandmarkerOptions, RunningMode
        self._Image, self._ImageFormat = Image, ImageFormat
        self._pose = PoseLandmarker.create_from_options(PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=model), running_mode=RunningMode.VIDEO, num_poses=1))
        self._last_ms = -1

    def judge(self, rgb, t_ms):
        """rgb: HxWx3 uint8 array (RGB). t_ms: increasing timestamp in ms.
        Returns {"seen", "knee", "lean", "pts"}; pts is [[x, y], ...] (0..1) of the 33 points, or None."""
        t_ms = max(int(t_ms), self._last_ms + 1)  # video mode needs strictly increasing timestamps
        self._last_ms = t_ms
        r = self._pose.detect_for_video(self._Image(image_format=self._ImageFormat.SRGB, data=rgb), t_ms)
        if not r.pose_landmarks:
            return {"seen": False, "knee": None, "lean": None, "pts": None}
        norm = r.pose_landmarks[0]
        out = judge_landmarks(norm, r.pose_world_landmarks[0])
        out["pts"] = [[round(p.x, 3), round(p.y, 3)] for p in norm]
        return out

    def close(self):
        self._pose.close()
