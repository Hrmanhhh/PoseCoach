import time

from arduino.app_utils import App, Bridge
from arduino.app_bricks.web_ui import WebUI

from reps import RepCounter, TARGET_DEG

counter = RepCounter()
shown = None  # last (reps, bar) sent to the LED matrix


def on_accel(x: float, y: float, z: float):
    """Called by the sketch ~50 times a second with the Modulino Movement reading (g)."""
    global shown
    counter.update(x, y, z, time.monotonic())
    bar = min(13, int(counter.angle / TARGET_DEG * 13))  # depth bar on the matrix's bottom row
    if (counter.reps, bar) != shown:
        shown = (counter.reps, bar)
        Bridge.notify("show", *shown)


def reset():
    counter.reset()
    return {"ok": True}


Bridge.provide("accel", on_accel)

ui = WebUI(use_tls=True)  # HTTPS: phone browsers only allow the camera on secure pages (self-signed cert, made on first run)
ui.expose_api("GET", "/state", counter.state)
ui.expose_api("POST", "/reset", reset)

App.run()
