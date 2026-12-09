"""Pose from the phone camera, judged on the board.

The phone (Arduino IoT Remote app) streams frames to the board; MoveNet SinglePose Lightning, run with
LiteRT, finds the body here and turns each frame into what FormCoach needs: is the leg fully seen, the
thigh angle (0 standing, ~90 thigh level: reps are counted on it), the knee bend and the back lean.

Why not MediaPipe: its PyPI builds for Python 3.13 need an ARMv8.2 CPU, and the UNO Q's Cortex-A53 is
ARMv8.0 (the app dies with "compiled with lse enabled"). LiteRT has no such requirement.

No Arduino imports, so it can be tested on a PC (tests/test_posecam.py). LiteRT and numpy are imported
only when a PoseJudge is created, so the geometry below can be tested without them.
"""
import math
import os
from types import SimpleNamespace

MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "movenet_lightning_f16.tflite")
SIZE = 192  # MoveNet Lightning input: 192x192 RGB uint8
# COCO keypoints, left side; the right side is +1
SHOULDER, HIP, KNEE, ANKLE = 5, 11, 13, 15
MIN_SCORE = 0.3  # MoveNet's usual "keypoint found" threshold
# Skeleton lines for the page (COCO keypoint indices)
BONES = [(5, 6), (5, 7), (7, 9), (6, 8), (8, 10), (5, 11), (6, 12), (11, 12),
         (11, 13), (13, 15), (12, 14), (14, 16)]


def ang(a, b, c):
    """Angle at b (degrees) between b->a and b->c."""
    v1, v2 = (a.x - b.x, a.y - b.y), (c.x - b.x, c.y - b.y)
    norm = math.hypot(*v1) * math.hypot(*v2) or 1.0
    return math.degrees(math.acos(max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / norm))))


def vert(top, bot):
    """Tilt of the segment top->bot from vertical (degrees): 0 = upright."""
    return math.degrees(math.atan2(abs(bot.x - top.x), abs(bot.y - top.y)))


def judge_keypoints(kp, aspect=1.0):
    """17 keypoints (x, y in 0..1 of the frame, score) -> {"seen", "thigh", "knee", "lean"}.

    aspect = frame width / height: angles are measured in pixels, not in stretched 0..1 units.
    Only trust frames where the shoulder, hip, knee and ankle of the side facing the camera are
    inside the picture and confidently found.
    """
    side = 0 if kp[KNEE].score >= kp[KNEE + 1].score else 1
    pts = [kp[k + side] for k in (SHOULDER, HIP, KNEE, ANKLE)]
    if not all(p.score > MIN_SCORE and 0 < p.x < 1 and 0 < p.y < 1 for p in pts):
        return {"seen": False, "thigh": None, "knee": None, "lean": None}
    sh, hip, kn, an = (SimpleNamespace(x=p.x * aspect, y=p.y) for p in pts)
    return {"seen": True, "thigh": vert(hip, kn), "knee": ang(hip, kn, an), "lean": vert(sh, hip)}


class PoseJudge:
    """MoveNet SinglePose Lightning on the CPU (LiteRT + XNNPACK)."""

    def __init__(self, model=MODEL, threads=4):
        import numpy as np
        from ai_edge_litert.interpreter import Interpreter
        self._np = np
        self._it = Interpreter(model_path=model, num_threads=threads)
        self._it.allocate_tensors()
        self._in = self._it.get_input_details()[0]["index"]
        self._out = self._it.get_output_details()[0]["index"]

    def judge(self, rgb, t_ms=None):
        """rgb: HxWx3 uint8 array (RGB). Returns {"seen", "thigh", "knee", "lean", "pts"};
        pts is [[x, y, score], ...] (x, y in 0..1 of the frame) of the 17 keypoints."""
        np = self._np
        h, w = rgb.shape[:2]
        side = max(h, w)  # pad to a square (centred) so the body isn't squashed
        sq = np.zeros((side, side, 3), np.uint8)
        top, left = (side - h) // 2, (side - w) // 2
        sq[top:top + h, left:left + w] = rgb
        idx = (np.arange(SIZE) * side / SIZE).astype(int)  # nearest-neighbour resize, no OpenCV needed
        self._it.set_tensor(self._in, sq[idx][:, idx][None])
        self._it.invoke()
        raw = self._it.get_tensor(self._out)[0, 0]  # 17 x (y, x, score), 0..1 of the padded square
        kp = [SimpleNamespace(x=float(x * side - left) / w, y=float(y * side - top) / h, score=float(s)) for y, x, s in raw.tolist()]
        out = judge_keypoints(kp, w / h)
        out["pts"] = [[round(p.x, 3), round(p.y, 3), round(p.score, 2)] for p in kp]
        return out

    def close(self):
        pass
