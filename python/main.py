import os
import time

from arduino.app_utils import App, Bridge
from arduino.app_bricks.web_ui import WebUI

from formcoach import FormCoach
from reps import RepCounter, TARGET_DEG

counter = RepCounter()
coach = FormCoach(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "formcoach.json"))
shown = None  # last (reps, bar) sent to the LED matrix


def on_accel(x: float, y: float, z: float):
    """Called by the sketch ~50 times a second with the Modulino Movement reading (g)."""
    global shown
    t = time.monotonic()
    counter.update(x, y, z, t)
    if not counter.calibrating:
        coach.on_sample(t, counter.angle, counter.raw_angle)
    bar = min(13, int(counter.angle / TARGET_DEG * 13))  # depth bar on the matrix's bottom row
    if (counter.reps, bar) != shown:
        shown = (counter.reps, bar)
        Bridge.notify("show", *shown)


def reset():
    """Re-zero: stand still for half a second after this."""
    counter.reset()
    coach.seg.reset()
    return {"ok": True}


def pose(frame: dict):
    """One camera result from the phone: {"seen": bool, "knee": deg, "lean": deg}."""
    try:
        seen = frame.get("seen") is True
        knee, lean = (float(frame["knee"]), float(frame["lean"])) if seen else (None, None)
        if seen and not (0 <= knee <= 180 and 0 <= lean <= 180):
            seen, knee, lean = False, None, None
    except (KeyError, TypeError, ValueError):
        seen, knee, lean = False, None, None  # malformed frame counts as "not seen"
    coach.add_pose(seen, knee, lean)
    return {"ok": True}


Bridge.provide("accel", on_accel)

ui = WebUI(use_tls=True)  # HTTPS: phone browsers only allow the camera on secure pages (self-signed cert, made on first run)
ui.expose_api("GET", "/state", counter.state)
ui.expose_api("POST", "/reset", reset)
ui.expose_api("GET", "/coach", coach.state)
ui.expose_api("POST", "/pose", pose)
ui.expose_api("POST", "/train", coach.train)
ui.expose_api("POST", "/reject", coach.reject)       # ?i=<rep index>
ui.expose_api("POST", "/coach/reset", coach.reset)   # forget calibration and model

App.run()
