import math

NAMES = ("nose", "left_eye", "right_eye", "left_ear", "right_ear",
         "left_shoulder", "right_shoulder", "left_elbow", "right_elbow", "left_wrist", "right_wrist",
         "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle")
INDEX = {n: i for i, n in enumerate(NAMES)}
MIN_SCORE = 0.3
BONES = [(INDEX[a], INDEX[b]) for a, b in (
    ("left_shoulder", "right_shoulder"), ("left_shoulder", "left_elbow"), ("left_elbow", "left_wrist"),
    ("right_shoulder", "right_elbow"), ("right_elbow", "right_wrist"), ("left_shoulder", "left_hip"),
    ("right_shoulder", "right_hip"), ("left_hip", "right_hip"), ("left_hip", "left_knee"),
    ("left_knee", "left_ankle"), ("right_hip", "right_knee"), ("right_knee", "right_ankle"))]


class Body:
    def __init__(self, keypoints, aspect=1.0):
        self.kp = list(keypoints)
        self.aspect = aspect

    def found(self, name):
        x, y, s = self.kp[INDEX[name]]
        return s > MIN_SCORE and 0 < x < 1 and 0 < y < 1

    def near_side(self, joints):
        score = lambda side: sum(self.kp[INDEX[side + j]][2] for j in joints)
        return "left_" if score("left_") >= score("right_") else "right_"

    def _xy(self, name):
        x, y, _ = self.kp[INDEX[name]]
        return x * self.aspect, y

    def angle(self, a, b, c):
        (ax, ay), (bx, by), (cx, cy) = self._xy(a), self._xy(b), self._xy(c)
        v1, v2 = (ax - bx, ay - by), (cx - bx, cy - by)
        norm = math.hypot(*v1) * math.hypot(*v2) or 1.0
        return math.degrees(math.acos(max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / norm))))

    def tilt(self, a, b):
        (ax, ay), (bx, by) = self._xy(a), self._xy(b)
        return math.degrees(math.atan2(abs(bx - ax), abs(by - ay)))

    def dist(self, a, b):
        (ax, ay), (bx, by) = self._xy(a), self._xy(b)
        return math.hypot(bx - ax, by - ay)

    def frontal(self):
        if not all(self.found(p + j) for p in ("left_", "right_") for j in ("shoulder", "hip")):
            return 0.0
        torso = (self.dist("left_shoulder", "left_hip") + self.dist("right_shoulder", "right_hip")) / 2
        return self.dist("left_shoulder", "right_shoulder") / (torso or 1e-6)

    def split(self):
        if not all(self.found(p + j) for p in ("left_", "right_") for j in ("hip", "ankle")):
            return 0.0
        leg = (self.dist("left_hip", "left_ankle") + self.dist("right_hip", "right_ankle")) / 2
        (lx, _), (rx, _) = self._xy("left_ankle"), self._xy("right_ankle")
        return abs(lx - rx) / (leg or 1e-6)
