"""FormCoach: squat coaching from the phone camera alone.

No Arduino imports, so it can be tested on a PC (tests/test_formcoach.py).

Every camera frame gives the thigh angle (0 standing, ~90 thigh level), the knee bend and the back
lean (python/posecam.py). Reps are found in the thigh angle (down past DOWN_DEG, back under UP_DEG).

- Calibration rep (no model yet): the camera's rule (knee bends to KNEE_MAX or less, back leans under
  LEAN_MAX) decides good or bad.
- Training: the depth, time and wobble of the good calibration reps give personal limits:
  median +/- 3 robust spreads (MAD), never looser than the fixed GUARD limits.
- Workout rep (model trained): scored against the personal limits. A set ends after SET_GAP seconds
  standing. "Start over" forgets the model and goes back to calibrating.
"""
import json
import math
import os
import threading
import time
from statistics import median

DOWN_DEG, UP_DEG = 45, 20          # thigh angle that starts / ends a rep
KNEE_MAX, LEAN_MAX = 100, 45       # the camera's rule for a good squat (degrees)
MIN_GOOD, WINDOW, WINDOW_OK = 8, 10, 8  # train on >= 8 good reps, and 8 of the last 10 must be good
GUARD = {"min_depth": 60, "min_secs": 1.0, "max_secs": 6.0, "max_wobble": 12.0}  # fixed safety limits (wobble: camera at ~9 fps, to tune on real data)
FLOOR = {"depth": .06, "secs": .1, "wobble": .2}  # min spread as a share of the median: near-identical reps would make limits too tight
SET_GAP = 5.0                      # standing still this long after a rep ends the set
SEEN_SHARE = .6                    # share of camera frames during a rep that must show the legs
SMOOTH = .5                        # low-pass on the camera thigh angle for counting (raw kept for wobble)
LOST_SECS = 1.0                    # legs out of view this long drops a half-seen rep


class Segmenter:
    """Finds reps in the thigh angle stream (degrees) and measures depth, time and wobble."""

    def __init__(self):
        self.t_low = 0.0
        self.reset()

    def reset(self):
        self.down, self.buf = False, []

    def feed(self, t, deg, raw):
        if not self.down and deg <= UP_DEG:
            self.t_low = t  # rep time runs from leaving UP_DEG until back under it
        if not self.down and deg > DOWN_DEG:
            self.down, self.t0, self.buf = True, self.t_low, []
        if self.down:
            self.buf.append((deg, raw))
        if not (self.down and deg < UP_DEG):
            return None
        self.down = False
        r = [b[1] for b in self.buf]
        dd = [r[i + 2] - 2 * r[i + 1] + r[i] for i in range(len(r) - 2)]  # 2nd difference: shake, not the smooth dip
        return {"t0": self.t0, "t1": t, "depth": max(b[0] for b in self.buf), "secs": t - self.t0,
                "wobble": math.sqrt(sum(v * v for v in dd) / max(1, len(dd)))}


def train(reps):
    """Personal limits from good reps."""
    def spread(a, floor):
        m = median(a)
        return max(1.4826 * median(abs(v - m) for v in a), floor * abs(m) + .01)
    d, s, w = ([r[k] for r in reps] for k in ("depth", "secs", "wobble"))
    return {"n": len(reps), "typ_depth": median(d),
            "min_depth": max(GUARD["min_depth"], median(d) - 3 * spread(d, FLOOR["depth"])),
            "min_secs": max(GUARD["min_secs"], median(s) - 3 * spread(s, FLOOR["secs"])),
            "max_wobble": min(GUARD["max_wobble"], median(w) + 3 * spread(w, FLOOR["wobble"]))}


def score(rep, m):
    """List of problems with a rep; empty means good."""
    issues = []
    if rep["depth"] < m["min_depth"]:
        issues.append("Too shallow")
    if rep["secs"] < m["min_secs"]:
        issues.append("Too fast")
    if rep["secs"] > GUARD["max_secs"]:
        issues.append("Paused too long")
    if rep["wobble"] > m["max_wobble"]:
        issues.append("Wobbly")
    return issues


class FormCoach:
    def __init__(self, path=None):
        self.path = path
        self.lock = threading.Lock()
        self.seg = Segmenter()
        self.angle = 0.0
        self.count = 0    # reps seen since the app started (LED matrix)
        self.seen_at = None
        self.poses = []   # (t, seen, knee, lean) from the phone, last 30 s
        self.cal = []     # calibration reps
        self.model = None
        self.cur = None   # set in progress: {"start", "last", "reps"}
        self.last = []    # reps of the set in progress, or of the last set
        self.sets, self.feed = [], []
        self._load()

    # ---- inputs
    def on_frame(self, t, seen, thigh=None, knee=None, lean=None):
        """One camera result (board clock): legs seen or not, thigh / knee / lean angles in degrees."""
        self.add_pose(seen, knee, lean, t)
        if not seen:
            if self.seen_at is not None and t - self.seen_at > LOST_SECS:
                with self.lock:
                    self.seg.reset()
                self.seen_at = None
            return
        deg = thigh if self.seen_at is None else self.angle + SMOOTH * (thigh - self.angle)
        self.seen_at = t
        self.on_sample(t, deg, thigh)

    def on_sample(self, t, deg, raw):
        """Thigh angle (filtered for counting, raw for wobble)."""
        with self.lock:
            self.angle = deg
            rep = self.seg.feed(t, deg, raw)
            if rep:
                self._on_rep(rep)
            elif self.cur and deg < UP_DEG and t - self.cur["last"] > SET_GAP:
                self._end_set()

    def add_pose(self, seen, knee=None, lean=None, t=None):
        """One camera frame result from the phone. Stamped with the board's clock on arrival."""
        t = time.monotonic() if t is None else t
        with self.lock:
            self.poses = [p for p in self.poses if t - p[0] < 30] + [(t, bool(seen), knee, lean)]

    # ---- reps
    def _on_rep(self, rep):
        self.count += 1
        win = [p for p in self.poses if rep["t0"] <= p[0] <= rep["t1"]]
        seen = [p for p in win if p[1]]
        lost = len(seen) < max(2, SEEN_SHARE * len(win))
        knee = None if lost else min(p[2] for p in seen)
        lean = None if lost else max(p[3] for p in seen)
        rep.update(knee=knee, lean=lean)
        if self.model is None:  # calibrating: the camera's rule judges the rep
            rep["rejected"] = False
            if lost:
                rep.update(ok=False, why="Camera lost you")
            else:
                rep.update(ok=knee <= KNEE_MAX and lean < LEAN_MAX,
                           why="Not deep enough" if knee > KNEE_MAX else "Leaning too far" if lean >= LEAN_MAX else "Good")
            self.cal.append(rep)
            return
        rep["issues"] = score(rep, self.model)
        if not self.cur:
            self.cur = {"start": time.time(), "reps": []}
            self.last = self.cur["reps"]
        self.cur["reps"].append(rep)
        self.cur["last"] = rep["t1"]

    def _end_set(self):
        reps, self.cur = self.cur["reps"], None
        scored = [r for r in reps if r["issues"] is not None]
        good = sum(1 for r in scored if not r["issues"])
        counts = {}
        for r in scored:
            for k in r["issues"]:
                counts[k] = counts.get(k, 0) + 1
        top = max(counts.items(), key=lambda kv: kv[1]) if counts else None
        self.sets.insert(0, {"time": time.time(), "reps": len(reps), "good": good if scored else None,
                             "top": f"{top[0]} ({top[1]})" if top else "None"})
        if not scored:
            self._notify(f"Set done: {len(reps)} reps. Calibrate to get form feedback.", False)
        else:
            tip = f" Watch out: {top[0].lower()}." if top else " Clean set!"
            self._notify(f"Set done: {good} of {len(reps)} good.{tip}", bool(top) and good < .8 * len(reps))
        self._save()

    def _notify(self, text, bad):
        self.feed = ([{"time": time.time(), "text": text, "bad": bad}] + self.feed)[:50]

    # ---- actions from the page
    def _good(self):
        return [r for r in self.cal if r["ok"] and not r["rejected"]]

    def _ready(self):
        last = self.cal[-WINDOW:]
        ok = sum(1 for r in last if r["ok"] and not r["rejected"])
        return len(self._good()) >= MIN_GOOD and (len(last) < WINDOW or ok >= WINDOW_OK)

    def train(self):
        with self.lock:
            if not self._ready():
                return {"ok": False, "error": f"Need {MIN_GOOD} good reps, and {WINDOW_OK} of the last {WINDOW} good"}
            self.model = train(self._good())
            self._notify(f"Model trained on {self.model['n']} good reps. You can put the phone away.", False)
            self._save()
            return {"ok": True}

    def reject(self, i: int):
        """You can reject a rep the camera approved, never approve one it failed."""
        with self.lock:
            if 0 <= i < len(self.cal) and self.cal[i]["ok"]:
                self.cal[i]["rejected"] = True
                return {"ok": True}
            return {"ok": False}

    def reset(self):
        with self.lock:
            self.cal, self.model = [], None
            self._save()
            return {"ok": True}

    def state(self):
        with self.lock:
            now = time.monotonic()
            r1 = lambda v: None if v is None else round(v, 1)
            return {
                "angle": round(self.angle, 1),
                "count": self.count,
                "camera": any(now - p[0] < 2 for p in self.poses),
                "cal": [{"depth": r1(r["depth"]), "secs": r1(r["secs"]), "knee": r1(r["knee"]), "lean": r1(r["lean"]),
                         "wobble": r1(r["wobble"]), "ok": r["ok"], "why": r["why"], "rejected": r["rejected"]} for r in self.cal],
                "ready": self._ready(),
                "model": self.model,
                "in_set": self.cur is not None,
                "set_reps": [{"depth": r1(r["depth"]), "secs": r1(r["secs"]), "wobble": r1(r["wobble"]), "knee": r1(r["knee"]),
                              "lean": r1(r["lean"]), "issues": r["issues"]} for r in self.last],
                "sets": self.sets[:20],
                "feed": self.feed[:20],
            }

    # ---- saved between runs (model, sets, notifications)
    def _save(self):
        if not self.path:
            return
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"model": self.model, "sets": self.sets, "feed": self.feed}, f)
        os.replace(tmp, self.path)  # atomic: a crash mid-write can't corrupt the saved model

    def _load(self):
        if not self.path or not os.path.exists(self.path):
            return
        try:
            with open(self.path) as f:
                d = json.load(f)
            self.model, self.sets, self.feed = d.get("model"), d.get("sets", []), d.get("feed", [])
        except (OSError, ValueError):
            pass  # unreadable file: start fresh rather than crash the app
