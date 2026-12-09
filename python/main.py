import secrets
import time

import cv2
from arduino.app_utils import App, Bridge
from arduino.app_bricks.web_ui import WebUI
from arduino.app_peripherals.camera import WebSocketCamera

from body import BONES
from posecam import PoseModel
from coach import Coach, catalog
from video import Preview

coach = Coach()
model = PoseModel()
preview = Preview()
shown = None

ui = WebUI()
ui.expose_api("GET", "/coach", coach.state)
ui.expose_api("POST", "/coach/reset", coach.reset)
ui.expose_api("GET", "/stream", preview.response)

secret = "".join(secrets.choice("0123456789") for _ in range(6))
camera = WebSocketCamera(secret=secret, encrypt=True, resolution=(480, 640))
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


fps = {"n": 0, "t0": time.monotonic(), "value": 0.0}


def show_on_matrix():
    global shown
    now = (coach.count, max(0, min(13, int(coach.progress * 13))))
    if now != shown:
        shown = now
        Bridge.notify("show", *now)


def pose_step():
    try:
        frame = camera.capture()
    except Exception as e:
        print(f"camera: {e}")
        time.sleep(0.5)
        return
    if frame is None:
        return
    t = time.monotonic()
    preview.publish(frame, t)
    body = model.detect(cv2.cvtColor(frame, cv2.COLOR_BGRA2RGB if frame.ndim == 3 and frame.shape[2] == 4 else cv2.COLOR_BGR2RGB))
    now = coach.on_frame(t, body)
    show_on_matrix()
    fps["n"] += 1
    if t - fps["t0"] >= 2:
        fps["value"] = round(fps["n"] / (t - fps["t0"]), 1)
        fps["n"], fps["t0"] = 0, t
    ui.send_message("pose", {"pts": [[round(x, 3), round(y, 3), round(s, 2)] for x, y, s in body.kp], "fps": fps["value"],
                             "seen": now["seen"], "active": now["active"],
                             "values": {k: round(v, 1) for k, v in now.items() if k not in ("seen", "active")}})


camera.start()
App.run(user_loop=pose_step)
