"""The exercises PoseCoach knows. Adding one is adding an Exercise to EXERCISES below.

An exercise says:
- which joints must be in view (on the side facing the camera, or on both sides);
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
    joints: tuple                    # base names ("hip", "knee") that must be found
    both_sides: bool                 # True: both sides must be found (front view)
    signal: Callable                 # (body, s) -> value, ~0 at rest
    start: float
    end: float
    full: float
    checks: tuple

    def side(self, body):
        return "left_" if self.both_sides else body.near_side(self.joints)

    def seen(self, body, s):
        sides = ("left_", "right_") if self.both_sides else (s,)
        return all(body.found(p + j) for p in sides for j in self.joints)


SQUAT = Exercise(
    key="squat", name="Squat", setup="Side-on, about 2 m away: shoulders, hips, knees and ankles in view.",
    joints=("shoulder", "hip", "knee", "ankle"), both_sides=False,
    signal=lambda b, s: b.tilt(s + "hip", s + "knee"),  # thigh: 0 standing, 90 level
    start=45, end=20, full=90,
    checks=(
        Check("Knee", lambda b, s: b.angle(s + "hip", s + "knee", s + "ankle"), min, lambda v: v <= 100, "Not deep enough"),
        Check("Lean", lambda b, s: b.tilt(s + "shoulder", s + "hip"), max, lambda v: v < 45, "Leaning too far"),
    ))

PUSHUP = Exercise(
    key="pushup", name="Push-up", setup="Side-on, at floor level, about 2 m away: the whole body in view.",
    joints=("shoulder", "elbow", "wrist", "hip", "ankle"), both_sides=False,
    signal=lambda b, s: 180 - b.angle(s + "shoulder", s + "elbow", s + "wrist"),  # elbow bend: 0 arms straight
    start=40, end=20, full=90,
    checks=(
        Check("Elbow", lambda b, s: b.angle(s + "shoulder", s + "elbow", s + "wrist"), min, lambda v: v <= 100, "Not low enough"),
        Check("Body", lambda b, s: b.angle(s + "shoulder", s + "hip", s + "ankle"), min, lambda v: v >= 160, "Hips sagging or piking"),
    ))

JUMPING_JACK = Exercise(
    key="jumping_jack", name="Jumping jack", setup="Facing the camera, about 3 m away: arms up and feet apart in view.",
    joints=("shoulder", "wrist", "hip", "ankle"), both_sides=True,
    # arms: angle hip-shoulder-wrist, both sides averaged: ~15 by the sides, ~170 overhead
    signal=lambda b, s: (b.angle("left_hip", "left_shoulder", "left_wrist") + b.angle("right_hip", "right_shoulder", "right_wrist")) / 2,
    start=100, end=45, full=160,
    checks=(
        Check("Arms", lambda b, s: min(b.angle("left_hip", "left_shoulder", "left_wrist"),
                                       b.angle("right_hip", "right_shoulder", "right_wrist")), max, lambda v: v >= 150, "Arms not overhead"),
        Check("Feet", lambda b, s: b.dist("left_ankle", "right_ankle") / (b.dist("left_hip", "right_hip") or 1e-6), max,
              lambda v: v >= 1.6, "Feet not wide enough", unit="× hips"),
    ))

EXERCISES = {e.key: e for e in (SQUAT, PUSHUP, JUMPING_JACK)}
