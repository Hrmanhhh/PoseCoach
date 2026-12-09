"""Counts and judges the reps of one exercise from camera frames, whatever the exercise.

No Arduino or model imports: tested on a PC (tests/test_repcounter.py).

Each frame gives a Body (or None when nobody was found, or when the coach says the frame is not
this exercise). The exercise's signal, low-passed, finds the reps: one starts when it passes `start`
and ends when it comes back under `end`. Each check is measured on every frame of the rep, and its
worst value decides good or bad. Not thread-safe: the Coach holds the lock.
"""
from exercises import EXERCISES

SEEN_SHARE = .6   # share of a rep's frames that must show the exercise's joints
SMOOTH = .5       # low-pass on the signal, against keypoint jitter
LOST_SECS = 1.0   # out of view this long drops a half-seen rep


class RepCounter:
    def __init__(self, exercise="squat"):
        self.exercise = EXERCISES[exercise] if isinstance(exercise, str) else exercise
        self.reset()

    def reset(self):
        self.count, self.good, self.signal = 0, 0, 0.0
        self._down, self._frames, self._t_low, self._t0, self._peak = False, [], 0.0, 0.0, 0.0
        self._seen_at = None

    @property
    def progress(self):
        """How far into a rep, 1 = a full rep."""
        return min(1.5, max(0.0, self.signal / self.exercise.full))

    def on_frame(self, t, body):
        """One camera result (seconds, board clock). Returns this frame's values
        {"seen", <check label>: value, ...} and "rep" when a rep just ended."""
        ex = self.exercise
        s = ex.side(body) if body else None
        if body is None or not ex.seen(body, s):
            if self._seen_at is not None and t - self._seen_at > LOST_SECS:
                self._down, self._seen_at = False, None  # gone too long: forget the rep in progress
                self.signal = 0.0
            elif self._down:
                self._frames.append(None)
            return {"seen": False}
        values = {c.label: c.measure(body, s) for c in ex.checks}
        raw = ex.signal(body, s)
        self.signal = raw if self._seen_at is None else self.signal + SMOOTH * (raw - self.signal)
        self._seen_at = t
        out = {"seen": True, **values}
        if not self._down:
            if self.signal <= ex.end:
                self._t_low = t  # rep time runs from leaving `end` until back under it
            if self.signal > ex.start:
                self._down, self._t0, self._frames, self._peak = True, self._t_low, [], 0.0
        if self._down:
            self._frames.append(values)
            self._peak = max(self._peak, self.signal)
            if self.signal < ex.end:
                self._down = False
                out["rep"] = self._judge(t)
        return out

    def _judge(self, t):
        ex = self.exercise
        seen = [f for f in self._frames if f is not None]
        rep = {"exercise": ex.key, "depth": self._peak / ex.full, "secs": t - self._t0, "values": {}}
        if len(seen) < max(2, SEEN_SHARE * len(self._frames)):
            rep.update(ok=False, why="Camera lost you")
        else:
            fails = []
            for c in ex.checks:
                v = c.worst(f[c.label] for f in seen)
                rep["values"][c.label] = v
                if not c.passes(v):
                    fails.append(c.fail)
            rep.update(ok=not fails, why=", ".join(fails) or "Good")
        self.count += 1
        self.good += rep["ok"]
        return rep
