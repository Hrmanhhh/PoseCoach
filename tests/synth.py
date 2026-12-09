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
    return make({"shoulder": sh, "elbow": el, "wrist": wr, "hip": hip, "ankle": an}, side=side)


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
