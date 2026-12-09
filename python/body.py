"""One person's pose in one frame, with the geometry exercises are written in.

Keypoints are the 17 COCO points MoveNet gives, by name ("left_knee", ...). Coordinates are kept
in pixel proportions (x scaled by the frame's width / height), so angles are not stretched by a
portrait or landscape frame. No Arduino or model imports: tested on a PC (tests/test_body.py).
"""
import math

NAMES = ("nose", "left_eye", "right_eye", "left_ear", "right_ear",
         "left_shoulder", "right_shoulder", "left_elbow", "right_elbow", "left_wrist", "right_wrist",
         "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle")
INDEX = {n: i for i, n in enumerate(NAMES)}
MIN_SCORE = 0.3  # MoveNet's usual "keypoint found" threshold
# Skeleton lines for the page
BONES = [(INDEX[a], INDEX[b]) for a, b in (
    ("left_shoulder", "right_shoulder"), ("left_shoulder", "left_elbow"), ("left_elbow", "left_wrist"),
    ("right_shoulder", "right_elbow"), ("right_elbow", "right_wrist"), ("left_shoulder", "left_hip"),
    ("right_shoulder", "right_hip"), ("left_hip", "right_hip"), ("left_hip", "left_knee"),
    ("left_knee", "left_ankle"), ("right_hip", "right_knee"), ("right_knee", "right_ankle"))]


class Body:
    def __init__(self, keypoints, aspect=1.0):
        """keypoints: 17 (x, y, score), x and y in 0..1 of the frame. aspect: frame width / height."""
        self.kp = list(keypoints)
        self.aspect = aspect

    # ---- which keypoints can be trusted
    def found(self, name):
        x, y, s = self.kp[INDEX[name]]
        return s > MIN_SCORE and 0 < x < 1 and 0 < y < 1

    def near_side(self, joints):
        """"left_" or "right_": the side facing the camera (higher scores over these joints)."""
        score = lambda side: sum(self.kp[INDEX[side + j]][2] for j in joints)  # noqa: E731
        return "left_" if score("left_") >= score("right_") else "right_"

    # ---- geometry (degrees; distances in frame heights)
    def _xy(self, name):
        x, y, _ = self.kp[INDEX[name]]
        return x * self.aspect, y

    def angle(self, a, b, c):
        """Angle at b between b->a and b->c: 180 = straight."""
        (ax, ay), (bx, by), (cx, cy) = self._xy(a), self._xy(b), self._xy(c)
        v1, v2 = (ax - bx, ay - by), (cx - bx, cy - by)
        norm = math.hypot(*v1) * math.hypot(*v2) or 1.0
        return math.degrees(math.acos(max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / norm))))

    def tilt(self, a, b):
        """Tilt of the segment a->b from vertical: 0 = upright, 90 = level."""
        (ax, ay), (bx, by) = self._xy(a), self._xy(b)
        return math.degrees(math.atan2(abs(bx - ax), abs(by - ay)))

    def dist(self, a, b):
        (ax, ay), (bx, by) = self._xy(a), self._xy(b)
        return math.hypot(bx - ax, by - ay)

    # ---- posture, for telling exercises apart
    def frontal(self):
        """Shoulder width / torso length: ~0.7+ facing the camera, ~0.2 or less side-on (0 if a side is hidden)."""
        if not all(self.found(p + j) for p in ("left_", "right_") for j in ("shoulder", "hip")):
            return 0.0
        torso = (self.dist("left_shoulder", "left_hip") + self.dist("right_shoulder", "right_hip")) / 2
        return self.dist("left_shoulder", "right_shoulder") / (torso or 1e-6)

    def split(self):
        """Front-to-back distance between the feet / leg length: ~0 feet together side-on, ~0.6+ in a lunge
        (0 if a leg is hidden)."""
        if not all(self.found(p + j) for p in ("left_", "right_") for j in ("hip", "ankle")):
            return 0.0
        leg = (self.dist("left_hip", "left_ankle") + self.dist("right_hip", "right_ankle")) / 2
        (lx, _), (rx, _) = self._xy("left_ankle"), self._xy("right_ankle")
        return abs(lx - rx) / (leg or 1e-6)
