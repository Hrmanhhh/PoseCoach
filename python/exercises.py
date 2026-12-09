from dataclasses import dataclass
from typing import Callable

LYING, STANDING = 65, 55
FRONTAL = .45
SPLIT = .45


@dataclass(frozen=True)
class Check:
    label: str
    measure: Callable
    worst: Callable
    passes: Callable
    fail: str
    unit: str = "°"


@dataclass(frozen=True)
class Exercise:
    key: str
    name: str
    setup: str
    joints: tuple
    both: tuple
    fits: Callable
    signal: Callable
    start: float
    end: float
    full: float
    checks: tuple

    def side(self, body):
        return body.near_side(self.joints + self.both)

    def seen(self, body, s):
        return (all(body.found(s + j) for j in self.joints)
                and all(body.found(p + j) for p in ("left_", "right_") for j in self.both))


def knee(b, s):
    return b.angle(s + "hip", s + "knee", s + "ankle")


def standing(b, s):
    return b.tilt(s + "shoulder", s + "ankle") < STANDING


def lying(b, s):
    return b.tilt(s + "shoulder", s + "ankle") > LYING


def arms(b, side):
    return b.angle(side + "hip", side + "shoulder", side + "wrist")


SIT_UP = Exercise(
    key="situp", name="Sit-up", setup="Side-on, at floor level, about 2 m away: head to feet in view.",
    joints=("shoulder", "hip", "knee", "ankle"), both=(),
    fits=lambda b, s: knee(b, s) < 130 and b.tilt(s + "hip", s + "ankle") > LYING,
    signal=lambda b, s: 90 - b.tilt(s + "shoulder", s + "hip"),
    start=40, end=20, full=70,
    checks=(
        Check("Up", lambda b, s: 90 - b.tilt(s + "shoulder", s + "hip"), max, lambda v: v >= 55, "Come up higher"),
        Check("Knee", knee, max, lambda v: v <= 120, "Keep your knees bent"),
    ))

PUSHUP = Exercise(
    key="pushup", name="Push-up", setup="Side-on, at floor level, about 2 m away: the whole body in view.",
    joints=("shoulder", "elbow", "wrist", "hip", "knee", "ankle"), both=(),
    fits=lambda b, s: lying(b, s) and knee(b, s) > 140,
    signal=lambda b, s: 180 - b.angle(s + "shoulder", s + "elbow", s + "wrist"),
    start=40, end=20, full=90,
    checks=(
        Check("Elbow", lambda b, s: b.angle(s + "shoulder", s + "elbow", s + "wrist"), min, lambda v: v <= 100, "Not low enough"),
        Check("Body", lambda b, s: b.angle(s + "shoulder", s + "hip", s + "ankle"), min, lambda v: v >= 160, "Hips sagging or piking"),
    ))

JUMPING_JACK = Exercise(
    key="jumping_jack", name="Jumping jack", setup="Facing the camera, about 3 m away: arms up and feet apart in view.",
    joints=(), both=("shoulder", "wrist", "hip", "ankle"),
    fits=lambda b, s: standing(b, s) and b.frontal() >= FRONTAL,
    signal=lambda b, s: (arms(b, "left_") + arms(b, "right_")) / 2,
    start=100, end=45, full=160,
    checks=(
        Check("Arms", lambda b, s: min(arms(b, "left_"), arms(b, "right_")), max, lambda v: v >= 150, "Arms not overhead"),
        Check("Feet", lambda b, s: b.dist("left_ankle", "right_ankle") / (b.dist("left_hip", "right_hip") or 1e-6), max,
              lambda v: v >= 1.6, "Feet not wide enough", unit="× hips"),
    ))

LUNGE = Exercise(
    key="lunge", name="Lunge", setup="Side-on, about 2.5 m away: both legs in view, one foot in front of the other.",
    joints=("shoulder",), both=("hip", "knee", "ankle"),
    fits=lambda b, s: b.split() >= SPLIT and b.tilt(s + "shoulder", s + "hip") < 45 and b.frontal() < FRONTAL,
    signal=lambda b, s: 180 - min(knee(b, "left_"), knee(b, "right_")),
    start=50, end=30, full=95,
    checks=(
        Check("Knee", lambda b, s: min(knee(b, "left_"), knee(b, "right_")), min, lambda v: v <= 100, "Not deep enough"),
        Check("Lean", lambda b, s: b.tilt(s + "shoulder", s + "hip"), max, lambda v: v < 25, "Keep your chest up"),
    ))

SQUAT = Exercise(
    key="squat", name="Squat", setup="Side-on, about 2 m away: shoulders, hips, knees and ankles in view.",
    joints=("shoulder", "hip", "knee", "ankle"), both=(),
    fits=lambda b, s: standing(b, s) and b.frontal() < FRONTAL and b.split() < SPLIT,
    signal=lambda b, s: b.tilt(s + "hip", s + "knee"),
    start=45, end=20, full=90,
    checks=(
        Check("Knee", knee, min, lambda v: v <= 100, "Not deep enough"),
        Check("Lean", lambda b, s: b.tilt(s + "shoulder", s + "hip"), max, lambda v: v < 45, "Leaning too far"),
    ))

EXERCISES = {e.key: e for e in (SQUAT, LUNGE, PUSHUP, SIT_UP, JUMPING_JACK)}
CLASSIFY_ORDER = (SIT_UP, PUSHUP, JUMPING_JACK, LUNGE, SQUAT)


def classify(body):
    if body is None:
        return None
    for ex in CLASSIFY_ORDER:
        s = ex.side(body)
        if ex.seen(body, s) and ex.fits(body, s):
            return ex
    return None
