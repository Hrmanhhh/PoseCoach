"""Rep counting from accelerometer samples (no Arduino imports, so it can be tested on a PC).

Idea: low-pass the accelerometer to get the gravity direction, compare it with the
direction captured while standing still at the start, and count a rep each time that
angle goes past DOWN_DEG and comes back under UP_DEG. Works for any limb the board is
strapped to (thigh for squats, forearm for curls) without knowing the board's orientation.
"""
import math

DOWN_DEG = 45     # angle that starts a rep
UP_DEG = 20       # angle that finishes it (gap = hysteresis against jitter)
TARGET_DEG = 70   # reps shallower than this are flagged "partial"
ALPHA = 0.1       # low-pass factor at 50 Hz (~0.2 s time constant)
CALIB_SAMPLES = 25  # ~0.5 s of standing still to learn the start position


class RepCounter:
    def __init__(self):
        self.reset()

    def reset(self):
        self.reps = 0
        self.history = []   # one dict per rep: depth (deg), secs, partial
        self.angle = 0.0
        self.raw_angle = 0.0  # unfiltered: keeps the shake that the low-pass removes (FormCoach's wobble)
        self._g = None      # filtered gravity vector
        self._rest = None   # gravity direction at the start position
        self._calib = []
        self._down_at = None
        self._peak = 0.0

    @property
    def calibrating(self):
        return self._rest is None

    def update(self, x, y, z, t):
        """Feed one sample (g units) at time t (seconds). Returns True when a rep completes."""
        if self._rest is None:
            self._calib.append((x, y, z))
            if len(self._calib) >= CALIB_SAMPLES:
                self._rest = self._g = [sum(c) / len(self._calib) for c in zip(*self._calib)]
            return False

        self._g = [g + ALPHA * (v - g) for g, v in zip(self._g, (x, y, z))]
        self.angle = _angle(self._g, self._rest)
        self.raw_angle = _angle((x, y, z), self._rest)

        if self._down_at is None:
            if self.angle > DOWN_DEG:
                self._down_at, self._peak = t, self.angle
            return False

        self._peak = max(self._peak, self.angle)
        if self.angle >= UP_DEG:
            return False
        self.reps += 1
        self.history.append({"depth": round(self._peak), "secs": round(t - self._down_at, 1),
                             "partial": self._peak < TARGET_DEG})
        self._down_at = None
        return True

    def state(self):
        return {"reps": self.reps, "angle": round(self.angle), "calibrating": self.calibrating,
                "target": TARGET_DEG, "history": self.history[-20:]}


def _angle(a, b):
    dot = sum(p * q for p, q in zip(a, b))
    norm = math.hypot(*a) * math.hypot(*b) or 1.0
    return math.degrees(math.acos(max(-1.0, min(1.0, dot / norm))))
