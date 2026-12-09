import random
import threading
import time

from exercises import EXERCISES

DURATIONS = (60, 120, 180)
COUNTDOWN = 3
# How many reps a task asks for, per exercise: (fewest, most).
TASK_REPS = {"squat": (5, 10), "lunge": (4, 8), "pushup": (4, 8), "situp": (4, 8), "jumping_jack": (8, 14)}
REP_POINTS = 10
TASK_BONUS = 25
COMBO_STEP = 5      # every 5 valid reps in a row raise the multiplier by one...
COMBO_MAX = 2       # ...up to x2, so the score stays close to the number of valid reps
KEEP_FEED = 30
KEEP_BEST = 5


class Challenge:
    """A timed game on top of the coach: do random tasks ("6 squats", then "5 push-ups"...) before time runs out.

    Only valid (Good) reps of the current task's exercise score. A bad rep of it breaks the combo;
    reps of other exercises (often a stray one while changing position) are ignored.
    """

    def __init__(self, clock=time.monotonic, seed=None):
        self.clock = clock
        self.rand = random.Random(seed)
        self.lock = threading.Lock()
        self.best = []
        self._idle()

    def _idle(self):
        self.phase, self.secs, self.t0 = "idle", 0, None
        self.score = self.valid = self.missed = self.off = self.tasks_done = 0
        self.streak = self.best_streak = 0
        self.task = self.next = None
        self.feed = []
        self._recorded = False
        self.rank = None

    def _new_task(self, avoid=None):
        key = self.rand.choice([k for k in TASK_REPS if k in EXERCISES and k != avoid])
        return {"exercise": key, "reps": self.rand.randint(*TASK_REPS[key]), "done": 0}

    def start(self, secs: int = 60):
        secs = secs if secs in DURATIONS else DURATIONS[0]
        with self.lock:
            self._idle()
            self.phase, self.secs, self.t0 = "countdown", secs, self.clock() + COUNTDOWN
            self.task = self._new_task()
            self.next = self._new_task(self.task["exercise"])
        return {"ok": True, "secs": secs}

    def stop(self):
        with self.lock:
            self._idle()
        return {"ok": True}

    @property
    def multiplier(self):
        return min(COMBO_MAX, 1 + self.streak // COMBO_STEP)

    def _update(self, now):
        if self.phase == "countdown" and now >= self.t0:
            self.phase = "running"
        if self.phase == "running" and now >= self.t0 + self.secs:
            self.phase = "done"
        if self.phase == "done" and not self._recorded:
            self._recorded = True
            game = {"score": self.score, "secs": self.secs, "valid": self.valid, "tasks": self.tasks_done, "at": time.time()}
            self.best = sorted(self.best + [game], key=lambda b: -b["score"])[:KEEP_BEST]
            self.rank = next((i + 1 for i, b in enumerate(self.best) if b is game), None)

    def on_rep(self, t, rep):
        """Called by the coach for every finished rep; t is the frame time on the same clock."""
        with self.lock:
            self._update(t)
            if self.phase != "running" or t < self.t0:
                return
            item = {"t": round(t - self.t0, 1), "exercise": rep["exercise"], "ok": rep["ok"], "why": rep["why"], "points": 0}
            if rep["exercise"] != self.task["exercise"]:
                self.off += 1
                item["why"] = "Wrong exercise"
            elif not rep["ok"]:
                self.missed += 1
                self.streak = 0
            else:
                self.valid += 1
                self.streak += 1
                self.best_streak = max(self.best_streak, self.streak)
                item["points"] = REP_POINTS * self.multiplier
                self.task["done"] += 1
                if self.task["done"] >= self.task["reps"]:
                    item["points"] += TASK_BONUS
                    item["task_done"] = True
                    self.tasks_done += 1
                    self.task, self.next = self.next, self._new_task(self.next["exercise"])
                self.score += item["points"]
            self.feed = (self.feed + [item])[-KEEP_FEED:]

    def state(self):
        with self.lock:
            now = self.clock()
            self._update(now)
            if self.phase == "countdown":
                left = self.t0 - now
            elif self.phase == "running":
                left = self.t0 + self.secs - now
            else:
                left = 0
            return {"phase": self.phase, "secs": self.secs, "left": round(max(0.0, left), 1),
                    "score": self.score, "valid": self.valid, "missed": self.missed, "off": self.off,
                    "tasks_done": self.tasks_done, "streak": self.streak, "best_streak": self.best_streak,
                    "multiplier": self.multiplier, "task": self.task, "next": self.next,
                    "feed": self.feed, "best": self.best, "rank": self.rank, "durations": DURATIONS,
                    "rules": {"rep": REP_POINTS, "bonus": TASK_BONUS, "combo_step": COMBO_STEP, "combo_max": COMBO_MAX}}
