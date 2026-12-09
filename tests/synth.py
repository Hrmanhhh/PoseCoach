"""Synthetic poses for the tests: Body objects built from a few joint angles (square frame, y down)."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
from body import INDEX, NAMES, Body  # noqa: E402


def make(points, score=0.9, side="left_"):
    """points: {"hip": (x, y), ...} for one side (or full names); the rest at the centre, unseen."""
    kp = [(0.5, 0.5, 0.05)] * len(NAMES)
    for name, (x, y) in points.items():
        full = name if name in INDEX else side + name
        kp[INDEX[full]] = (x, y, score)
    return Body(kp)


def _rot(v, deg):
    a = math.radians(deg)
    return v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a)


def squat(thigh=90, knee=85, lean=30, side="left_", score=0.9):
    """Side view. thigh: tilt from vertical; knee: angle hip-knee-ankle; lean: back tilt."""
    hip = (0.5, 0.45)
    t = math.radians(thigh)
    kn = (hip[0] + 0.2 * math.sin(t), hip[1] + 0.2 * math.cos(t))
    u = ((hip[0] - kn[0]) / 0.2, (hip[1] - kn[1]) / 0.2)  # knee -> hip
    for sign in (1, -1):  # the shin goes down from the knee
        d = _rot(u, sign * knee)
        if d[1] > 0 or knee >= 179:
            break
    an = (kn[0] + 0.2 * d[0], kn[1] + 0.2 * d[1])
    sh = (hip[0] - 0.25 * math.sin(math.radians(lean)), hip[1] - 0.25 * math.cos(math.radians(lean)))
    return make({"shoulder": sh, "hip": hip, "knee": kn, "ankle": an}, score, side)


def pushup(elbow=170, body=178, side="left_"):
    """Side view, face down. elbow: angle shoulder-elbow-wrist; body: angle shoulder-hip-ankle."""
    sh, an = (0.3, 0.5), (0.8, 0.5)
    sag = 0.25 * math.tan(math.radians((180 - body) / 2))
    hip = (0.55, 0.5 + sag)
    reach = 2 * 0.12 * math.sin(math.radians(elbow / 2))
    wr = (sh[0], sh[1] + reach)
    el = (sh[0] - 0.12 * math.cos(math.radians(elbow / 2)), sh[1] + reach / 2)
    kn = ((hip[0] + an[0]) / 2, (hip[1] + an[1]) / 2)
    return make({"shoulder": sh, "elbow": el, "wrist": wr, "hip": hip, "knee": kn, "ankle": an}, side=side)


def _knee(hip, ankle, leg, forward):
    """Knee of a two-link leg (thigh = shin = leg) from hip to ankle, bending towards +x if forward."""
    dx, dy = ankle[0] - hip[0], ankle[1] - hip[1]
    d = math.hypot(dx, dy)
    h = math.sqrt(max(0.0, leg * leg - d * d / 4))
    nx, ny = -dy / d, dx / d  # unit normal to hip->ankle
    if (nx > 0) != forward:
        nx, ny = -nx, -ny
    return hip[0] + dx / 2 + h * nx, hip[1] + dy / 2 + h * ny


def lunge(depth=0.0, lean=5):
    """Side view, left foot in front. depth: how far the hip has come down (0 standing, ~0.15 bottom)."""
    hip = (0.47, 0.45 + depth)
    pts = {"left_hip": hip, "right_hip": (hip[0] - 0.01, hip[1]), "left_ankle": (0.57, 0.85), "right_ankle": (0.33, 0.85)}
    pts["left_knee"] = _knee(hip, pts["left_ankle"], 0.21, True)
    pts["right_knee"] = _knee(pts["right_hip"], pts["right_ankle"], 0.21, True)
    pts["left_shoulder"] = (hip[0] + 0.25 * math.sin(math.radians(lean)), hip[1] - 0.25 * math.cos(math.radians(lean)))
    pts["right_shoulder"] = (pts["left_shoulder"][0] - 0.01, pts["left_shoulder"][1])
    return make(pts)


def situp(rise=0, knee=80, side="left_"):
    """Side view, lying on the back, knees up. rise: torso angle up from the floor."""
    hip, an = (0.45, 0.75), (0.72, 0.75)
    kn = _knee(hip, an, (0.27 / 2) / math.sin(math.radians(knee / 2)), True)
    kn = (kn[0], 2 * hip[1] - kn[1]) if kn[1] > hip[1] else kn  # knees up, not through the floor
    sh = (hip[0] - 0.25 * math.cos(math.radians(rise)), hip[1] - 0.25 * math.sin(math.radians(rise)))
    return make({"shoulder": sh, "hip": hip, "knee": kn, "ankle": an}, side=side)


def jumping_jack(arms=15, feet=1.0):
    """Front view. arms: angle hip-shoulder-wrist (both sides); feet: ankle spread / hip width."""
    pts = {}
    for side, sx in (("left_", 0.6), ("right_", 0.4)):
        out = 1 if sx > 0.5 else -1
        a = math.radians(arms)
        pts[side + "shoulder"] = (sx, 0.3)
        pts[side + "hip"] = (sx, 0.55)
        pts[side + "wrist"] = (sx + out * 0.25 * math.sin(a), 0.3 + 0.25 * math.cos(a))
        pts[side + "ankle"] = (0.5 + out * 0.1 * feet, 0.9)
    return make(pts)


FPS = 9  # about what the board's pose model gives


class Cam:
    """Feeds frames at FPS to anything with on_frame(t, body), the way main.py does; keeps the reps it returns."""

    def __init__(self, target):
        self.target, self.t, self.reps = target, 0.0, []

    def frame(self, body):
        out = self.target.on_frame(self.t, body)
        if "rep" in out:
            self.reps.append(out["rep"])
        self.t += 1 / FPS
        return out

    def hold(self, body, secs):
        for _ in range(int(secs * FPS)):
            self.frame(body)

    def rep(self, pose, secs=2.2, drop=(), **bottom):
        """One rep: each keyword goes (rest, bottom) and back to rest; frames in `drop` miss the body."""
        n = int(secs * FPS)
        for i in range(n):
            p = math.sin(math.pi * i / n) ** 2
            self.frame(None if i in drop else pose(**{k: a + (b - a) * p for k, (a, b) in bottom.items()}))
        self.hold(pose(**{k: a for k, (a, _) in bottom.items()}), 0.8)

    def squat(self, knee=85, lean=30, **kw):
        self.rep(squat, thigh=(3, 90), knee=(178, knee), lean=(3, lean), **kw)

    def pushup(self, elbow=85, body=178, **kw):
        self.rep(pushup, elbow=(172, elbow), body=(178, body), **kw)

    def lunge(self, depth=0.15, lean=10, **kw):
        self.rep(lunge, depth=(0, depth), lean=(5, lean), **kw)

    def situp(self, rise=70, knee=80, **kw):
        self.rep(situp, rise=(0, rise), knee=(knee, knee), **kw)

    def jumping_jack(self, arms=165, feet=2, **kw):
        self.rep(jumping_jack, secs=1.2, arms=(15, arms), feet=(1, feet), **kw)
