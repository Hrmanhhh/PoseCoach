import os
import secrets
import time

import cv2
from arduino.app_utils import App, Bridge
from arduino.app_bricks.web_ui import WebUI
from arduino.app_peripherals.camera import WebSocketCamera

from formcoach import FormCoach
from posecam import BONES, PoseJudge

coach = FormCoach(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "formcoach.json"))
shown = None  # last (reps, bar) sent to the LED matrix


def show_on_matrix():
    """Rep count on the LED matrix; the bottom row fills as the thigh reaches the target depth."""
    global shown
    target = coach.model["min_depth"] if coach.model else 90
    now = (coach.count, max(0, min(13, int(coach.angle / target * 13))))
    if now != shown:
        shown = now
        Bridge.notify("show", *now)


# ---- web page
ui = WebUI()
ui.expose_api("GET", "/coach", coach.state)
ui.expose_api("POST", "/train", coach.train)
ui.expose_api("POST", "/reject", coach.reject)       # ?i=<rep index>
ui.expose_api("POST", "/coach/reset", coach.reset)   # forget calibration and model

# ---- phone camera (Arduino IoT Remote app: scan the QR code shown on the page)
secret = "".join(secrets.choice("0123456789") for _ in range(6))
camera = WebSocketCamera(secret=secret, encrypt=True, resolution=(480, 640))  # portrait phone
cam_status = {"status": "disconnected"}


def on_camera(status, info):
    cam_status["status"] = status
    ui.send_message("camera_status", {"status": status, "info": info})


def welcome(_sid):
    ui.send_message("welcome", {"client_name": camera.name, "secret": secret, "status": cam_status["status"],
                                "protocol": camera.protocol, "ip": camera.ip, "port": camera.port, "bones": BONES})


camera.on_status_changed(on_camera)
ui.on_connect(welcome)

# ---- pose: MoveNet Lightning (LiteRT) on the board, one frame at a time (the camera keeps only the newest)
judge = PoseJudge()
stats = {"n": 0, "t0": time.monotonic(), "fps": 0.0}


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
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGB if frame.ndim == 3 and frame.shape[2] == 4 else cv2.COLOR_BGR2RGB)
    r = judge.judge(rgb, t * 1000)
    coach.on_frame(t, r["seen"], r["thigh"], r["knee"], r["lean"])
    show_on_matrix()
    stats["n"] += 1
    if t - stats["t0"] >= 2:
        stats["fps"] = round(stats["n"] / (t - stats["t0"]), 1)
        stats["n"], stats["t0"] = 0, t
    ui.send_message("pose", {"seen": r["seen"], "pts": r["pts"], "fps": stats["fps"],
                             "knee": r["knee"] and round(r["knee"]), "lean": r["lean"] and round(r["lean"]),
                             "angle": round(coach.angle)})


camera.start()
App.run(user_loop=pose_step)
