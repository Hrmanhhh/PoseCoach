"""The coach: tells which exercise you are doing, counts its reps and keeps the stats.

No Arduino or model imports: tested on a PC (tests/test_coach.py).

Every frame is classified by posture (exercises.classify). The exercise most frames of the last
second agree on becomes the active one. Only its counter gets the frames, all of them, since the
posture changes within a rep (the top of a sit-up looks like standing); the others see nobody, so a
rep half-done when you switch is dropped. Each exercise keeps its own count and stats.
"""
import collections
import threading

from exercises import EXERCISES, classify
from repcounter import RepCounter

VOTE_FRAMES = 9   # about one second at the board's ~9 fps
VOTE_MIN = 5      # frames out of VOTE_FRAMES an exercise needs to become active
KEEP = 50         # reps kept for the page's log


class Coach:
    def __init__(self):
        self.lock = threading.Lock()  # frames come from the camera loop, state() from the web server
        self._clear()

    def _clear(self):
        self.counters = {k: RepCounter(ex) for k, ex in EXERCISES.items()}
        self.active = None
        self.log = []
        self._votes = collections.deque(maxlen=VOTE_FRAMES)
        self._secs = collections.Counter()   # total rep time per exercise
        self._issues = {k: collections.Counter() for k in EXERCISES}

    def reset(self):
        with self.lock:
            self._clear()
        return {"ok": True}

    @property
    def count(self):
        return sum(c.count for c in self.counters.values())

    @property
    def progress(self):
        return self.counters[self.active].progress if self.active else 0.0

    def on_frame(self, t, body):
        """One camera result (seconds, board clock). Returns {"seen", "active", <check label>: value}."""
        with self.lock:
            now = classify(body)
            self._votes.append(now.key if now else None)
            top = collections.Counter(v for v in self._votes if v).most_common(1)
            if top and top[0][1] >= VOTE_MIN:
                self.active = top[0][0]
            out = {"seen": False}
            for key, counter in self.counters.items():
                r = counter.on_frame(t, body if key == self.active else None)
                if key == self.active:
                    out = r
                if "rep" in r:
                    self._add(r.pop("rep"))
            out["active"] = self.active
            return out

    def _add(self, rep):
        self.log = (self.log + [rep])[-KEEP:]
        self._secs[rep["exercise"]] += rep["secs"]
        if not rep["ok"]:
            for why in rep["why"].split(", "):
                self._issues[rep["exercise"]][why] += 1

    def state(self):
        with self.lock:
            stats = []
            for key, ex in EXERCISES.items():
                c = self.counters[key]
                top = self._issues[key].most_common(1)
                stats.append({"key": key, "name": ex.name, "count": c.count, "good": c.good,
                              "avg_secs": round(self._secs[key] / c.count, 1) if c.count else None,
                              "top_issue": top[0][0] if top else None})
            units = {k: {c.label: c.unit for c in ex.checks} for k, ex in EXERCISES.items()}
            return {
                "active": self.active,
                "progress": round(self.progress, 2),
                "count": self.count,
                "good": sum(s["good"] for s in stats),
                "stats": stats,
                "reps": [{"exercise": r["exercise"], "depth": round(r["depth"], 2), "secs": round(r["secs"], 1),
                          "ok": r["ok"], "why": r["why"],
                          "values": [[k, round(v, 1), units[r["exercise"]][k]] for k, v in r["values"].items()]}
                         for r in self.log],
            }


def catalog():
    """The exercises the coach knows, for the page."""
    return [{"key": e.key, "name": e.name, "setup": e.setup, "units": {c.label: c.unit for c in e.checks}}
            for e in EXERCISES.values()]
