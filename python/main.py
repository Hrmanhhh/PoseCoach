"""PoseCoach on the UNO Q: phone camera in, pose and rep counting on the board, page and LED matrix out.

The pieces: posecam.py (pose model) -> body.py (keypoints and geometry) -> repcounter.py (reps of the
exercise picked on the page, as defined in exercises.py).
"""
import secrets
import time

import cv2
from arduino.app_utils import App, Bridge
from arduino.app_bricks.web_ui import WebUI
from arduino.app_peripherals.camera import WebSocketCamera

from body import BONES
from posecam import PoseModel
from repcounter import RepCounter, catalog

counter = RepCounter("squat")
model = PoseModel()
shown = None  # last (reps, bar) sent to the LED matrix

# ---- web page
ui = WebUI()
ui.expose_api("GET", "/coach", counter.state)
ui.expose_api("POST", "/coach/reset", counter.reset)
ui.expose_api("POST", "/exercise", counter.set_exercise)  # ?key=<exercise key>

# ---- phone camera (Arduino IoT Remote app: scan the QR code shown on the page)
secret = "".join(secrets.choice("0123456789") for _ in range(6))
camera = WebSocketCamera(secret=secret, encrypt=True, resolution=(480, 640))  # portrait phone
cam_status = "disconnected"


def on_camera(status, info):
    global cam_status
    cam_status = status
    ui.send_message("camera_status", {"status": status})


def welcome(_sid):
    ui.send_message("welcome", {"secret": secret, "status": cam_status, "protocol": camera.protocol,
                                "ip": camera.ip, "port": camera.port, "bones": BONES, "exercises": catalog()})


camera.on_status_changed(on_camera)
ui.on_connect(welcome)


# ---- one frame at a time: pose -> reps -> LED matrix and page (the camera keeps only the newest)
fps = {"n": 0, "t0": time.monotonic(), "value": 0.0}


def show_on_matrix():
    """Rep count on the LED matrix; the bottom row fills as the rep goes deeper."""
    global shown
    now = (counter.count, max(0, min(13, int(counter.signal / counter.exercise.full * 13))))
    if now != shown:
        shown = now
        Bridge.notify("show", *now)


def pose_step():
    try:
        frame = camera.capture()
    except Exception as e:  # camera restarting: try again shortly
        print(f"camera: {e}")
        time.sleep(0.5)
        return
    if frame is None:
        return
    t = time.monotonic()  # board clock: rep timing comes from these stamps
    body = model.detect(cv2.cvtColor(frame, cv2.COLOR_BGRA2RGB if frame.ndim == 3 and frame.shape[2] == 4 else cv2.COLOR_BGR2RGB))
    now = counter.on_frame(t, body)
    show_on_matrix()
    fps["n"] += 1
    if t - fps["t0"] >= 2:
        fps["value"] = round(fps["n"] / (t - fps["t0"]), 1)
        fps["n"], fps["t0"] = 0, t
    ui.send_message("pose", {"pts": [[round(x, 3), round(y, 3), round(s, 2)] for x, y, s in body.kp], "fps": fps["value"],
                             "seen": now["seen"], "values": {k: round(v, 1) for k, v in now.items() if k not in ("seen", "signal")}})


camera.start()
App.run(user_loop=pose_step)
