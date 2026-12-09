from exercises import EXERCISES

SEEN_SHARE = .6
SMOOTH_SECS = 1 / 9
LOST_SECS = 1.0


class RepCounter:
    def __init__(self, exercise="squat"):
        self.exercise = EXERCISES[exercise] if isinstance(exercise, str) else exercise
        self.reset()

    def reset(self):
        self.count, self.good, self.signal = 0, 0, 0.0
        self._down, self._frames, self._t_low, self._t0, self._peak = False, [], None, 0.0, 0.0
        self._seen_at = None

    @property
    def progress(self):
        return min(1.5, max(0.0, self.signal / self.exercise.full))

    def on_frame(self, t, body):
        ex = self.exercise
        s = ex.side(body) if body else None
        if body is None or not ex.seen(body, s):
            if self._seen_at is not None and t - self._seen_at > LOST_SECS:
                self._down, self._seen_at, self._t_low = False, None, None
                self.signal = 0.0
            elif self._down:
                self._frames.append(None)
            return {"seen": False}
        values = {c.label: c.measure(body, s) for c in ex.checks}
        raw = ex.signal(body, s)
        before = None if self._seen_at is None else self.signal
        if self._seen_at is None:
            self.signal = raw
        else:
            self.signal += (1 - 0.5 ** ((t - self._seen_at) / SMOOTH_SECS)) * (raw - self.signal)
        self._seen_at = t
        out = {"seen": True, **values}
        if not self._down:
            # The rep starts where the signal last stopped falling: the start of the descent.
            if before is None or self.signal <= before or self.signal <= ex.end:
                self._t_low = t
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
