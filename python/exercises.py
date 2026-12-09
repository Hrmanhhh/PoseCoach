"""The exercises PoseCoach knows. Adding one is adding an Exercise to EXERCISES below.

An exercise says:
- which joints must be in view: `joints` on the side facing the camera, `both` on both sides;
- `fits`: whether a frame's posture looks like this exercise (lying face down, standing side-on,
  facing the camera...). The coach tells which exercise you are doing from it, so the exercises'
  `fits` must not overlap: classify() takes the first one that fits, in EXERCISES order;
- its `signal`: one number per frame that is near 0 at rest and grows through the rep (the thigh
  angle for a squat, the elbow bend for a push-up...). A rep starts when the signal passes `start`
  and ends when it comes back under `end` (the gap stops jitter from counting twice). `full` is
  the signal of a complete rep, for the depth bars;
- its checks: a value measured on every frame, the worst value of the rep (its min or max) and the
  rule it must pass, with the message shown when it fails.

Functions get the Body and `s`, the side prefix ("left_" / "right_") of the side facing the camera.
Thresholds are first guesses from the camera at ~9 fps: tune them on real reps.
"""
from dataclasses import dataclass
from typing import Callable

LYING, STANDING = 65, 55   # tilt from vertical of a body line: lying above, standing below
FRONTAL = .45              # Body.frontal() at or above this: facing the camera
SPLIT = .45                # Body.split() at or above this: one foot in front of the other


@dataclass(frozen=True)
class Check:
    label: str                       # shown with the value on the page, e.g. "Knee"
    measure: Callable                # (body, s) -> value for one frame
    worst: Callable                  # min or max: which extreme of the rep is judged
    passes: Callable                 # value -> bool
    fail: str                        # shown when it doesn't pass
    unit: str = "°"


@dataclass(frozen=True)
class Exercise:
    key: str
    name: str
    setup: str                       # where to put the phone
    joints: tuple                    # base names ("hip", "knee") that must be found on the near side
    both: tuple                      # base names that must be found on both sides
    fits: Callable                   # (body, s) -> bool: this frame's posture looks like this exercise
    signal: Callable                 # (body, s) -> value, ~0 at rest
    start: float
    end: float
    full: float
    checks: tuple

    def side(self, body):
        return body.near_side(self.joints + self.both)

    def seen(self, body, s):
        return (all(body.found(s + j) for j in self.joints)
                and all(body.found(p + j) for p in ("left_", "right_") for j in self.both))


# ---- shared measures
def knee(b, s):
    return b.angle(s + "hip", s + "knee", s + "ankle")


def standing(b, s):
    return b.tilt(s + "shoulder", s + "ankle") < STANDING


def lying(b, s):
    return b.tilt(s + "shoulder", s + "ankle") > LYING


def arms(b, side):
    return b.angle(side + "hip", side + "shoulder", side + "wrist")  # ~15 by the sides, ~170 overhead


# ---- the exercises, most specific posture first
SIT_UP = Exercise(
    key="situp", name="Sit-up", setup="Side-on, at floor level, about 2 m away: head to feet in view.",
    joints=("shoulder", "hip", "knee", "ankle"), both=(),
    fits=lambda b, s: knee(b, s) < 130 and b.tilt(s + "hip", s + "ankle") > LYING,  # knees up, seat and feet on the floor
    signal=lambda b, s: 90 - b.tilt(s + "shoulder", s + "hip"),  # torso up from the floor: 0 lying, ~70 up
    start=40, end=20, full=70,
    checks=(
        Check("Up", lambda b, s: 90 - b.tilt(s + "shoulder", s + "hip"), max, lambda v: v >= 55, "Come up higher"),
        Check("Knee", knee, max, lambda v: v <= 120, "Keep your knees bent"),
    ))

PUSHUP = Exercise(
    key="pushup", name="Push-up", setup="Side-on, at floor level, about 2 m away: the whole body in view.",
    joints=("shoulder", "elbow", "wrist", "hip", "knee", "ankle"), both=(),
    fits=lambda b, s: lying(b, s) and knee(b, s) > 140,  # straight legs, face down or up
    signal=lambda b, s: 180 - b.angle(s + "shoulder", s + "elbow", s + "wrist"),  # elbow bend: 0 arms straight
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
    signal=lambda b, s: 180 - min(knee(b, "left_"), knee(b, "right_")),  # the more bent knee: ~20 split stance, ~90 down
    start=50, end=30, full=95,
    checks=(
        Check("Knee", lambda b, s: min(knee(b, "left_"), knee(b, "right_")), min, lambda v: v <= 100, "Not deep enough"),
        Check("Lean", lambda b, s: b.tilt(s + "shoulder", s + "hip"), max, lambda v: v < 25, "Keep your chest up"),
    ))

SQUAT = Exercise(
    key="squat", name="Squat", setup="Side-on, about 2 m away: shoulders, hips, knees and ankles in view.",
    joints=("shoulder", "hip", "knee", "ankle"), both=(),
    fits=lambda b, s: standing(b, s) and b.frontal() < FRONTAL and b.split() < SPLIT,
    signal=lambda b, s: b.tilt(s + "hip", s + "knee"),  # thigh: 0 standing, 90 level
    start=45, end=20, full=90,
    checks=(
        Check("Knee", knee, min, lambda v: v <= 100, "Not deep enough"),
        Check("Lean", lambda b, s: b.tilt(s + "shoulder", s + "hip"), max, lambda v: v < 45, "Leaning too far"),
    ))

EXERCISES = {e.key: e for e in (SQUAT, LUNGE, PUSHUP, SIT_UP, JUMPING_JACK)}  # the order the page lists them
CLASSIFY_ORDER = (SIT_UP, PUSHUP, JUMPING_JACK, LUNGE, SQUAT)                 # most specific posture first


def classify(body):
    """The exercise this frame's posture looks like, or None (nobody, or no exercise fits)."""
    if body is None:
        return None
    for ex in CLASSIFY_ORDER:
        s = ex.side(body)
        if ex.seen(body, s) and ex.fits(body, s):
            return ex
    return None
