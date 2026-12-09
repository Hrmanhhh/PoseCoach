"""Counts and judges the reps of one exercise from camera frames, whatever the exercise.

No Arduino or model imports: tested on a PC (tests/test_repcounter.py).

Each frame gives a Body (or None when nobody was found). The exercise's signal, low-passed, finds
the reps: one starts when it passes `start` and ends when it comes back under `end`. Each check is
measured on every frame of the rep, and its worst value decides good or bad.
"""
import threading

from exercises import EXERCISES

SEEN_SHARE = .6   # share of a rep's frames that must show the exercise's joints
SMOOTH = .5       # low-pass on the signal, against keypoint jitter
LOST_SECS = 1.0   # out of view this long drops a half-seen rep
KEEP = 50         # reps kept for the page


class RepCounter:
    def __init__(self, exercise="squat"):
        self.lock = threading.Lock()  # frames come from the camera loop, state() from the web server
        self.exercise = EXERCISES[exercise]
        self._clear()

    def _clear(self):
        self.reps, self.count, self.signal = [], 0, 0.0
        self._down, self._frames, self._t_low, self._t0, self._peak = False, [], 0.0, 0.0, 0.0
        self._seen_at = None

    def reset(self):
        with self.lock:
            self._clear()
        return {"ok": True}

    def set_exercise(self, key: str):
        if key not in EXERCISES:
            return {"ok": False, "error": f"Unknown exercise {key!r}"}
        with self.lock:
            self.exercise = EXERCISES[key]
            self._clear()
        return {"ok": True}

    def on_frame(self, t, body):
        """One camera result (seconds, board clock). Returns this frame's values for the page:
        {"seen", "signal", <check label>: value, ...}."""
        ex = self.exercise
        s = ex.side(body) if body else None
        seen = body is not None and ex.seen(body, s)
        values = {c.label: c.measure(body, s) for c in ex.checks} if seen else {}
        with self.lock:
            if not seen:
                if self._seen_at is not None and t - self._seen_at > LOST_SECS:
                    self._down, self._seen_at = False, None  # gone too long: forget the rep in progress
                elif self._down:
                    self._frames.append(None)
                return {"seen": False}
            raw = ex.signal(body, s)
            self.signal = raw if self._seen_at is None else self.signal + SMOOTH * (raw - self.signal)
            self._seen_at = t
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
                    self._judge(t)
            return {"seen": True, "signal": self.signal, **values}

    def _judge(self, t):
        ex = self.exercise
        seen = [f for f in self._frames if f is not None]
        rep = {"depth": self._peak / ex.full, "secs": t - self._t0, "values": {}}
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
        self.reps = (self.reps + [rep])[-KEEP:]

    def state(self):
        with self.lock:
            ex = self.exercise
            units = {c.label: c.unit for c in ex.checks}
            return {
                "exercise": ex.key,
                "progress": round(min(1.5, max(0.0, self.signal / ex.full)), 2),  # 1 = a full rep
                "count": self.count,
                "good": sum(r["ok"] for r in self.reps),
                "reps": [{"depth": round(r["depth"], 2), "secs": round(r["secs"], 1), "ok": r["ok"], "why": r["why"],
                          "values": [[k, round(v, 1), units[k]] for k, v in r["values"].items()]} for r in self.reps],
            }


def catalog():
    """The exercises, for the page's picker."""
    return [{"key": e.key, "name": e.name, "setup": e.setup, "units": {c.label: c.unit for c in e.checks}}
            for e in EXERCISES.values()]
