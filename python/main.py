import secrets
import threading
import time

from arduino.app_utils import App, Bridge
from arduino.app_bricks.web_ui import WebUI
from arduino.app_peripherals.camera import WebSocketCamera

from body import BONES
from posecam import PoseModel
from coach import Coach, catalog
from challenge import Challenge
from video import Preview

CAMERA_FPS = 30
PREVIEW_FPS = 15

coach = Coach()
challenge = Challenge()
coach.listeners.append(challenge.on_rep)
model = PoseModel()
preview = Preview(fps=PREVIEW_FPS)
shown = None

ui = WebUI()
ui.expose_api("GET", "/coach", coach.state)
ui.expose_api("POST", "/coach/reset", coach.reset)
ui.expose_api("GET", "/stream", preview.response)
ui.expose_api("GET", "/challenge", challenge.state)
ui.expose_api("POST", "/challenge/start", challenge.start)
ui.expose_api("POST", "/challenge/stop", challenge.stop)

secret = "".join(secrets.choice("0123456789") for _ in range(6))
camera = WebSocketCamera(secret=secret, encrypt=True, resolution=(480, 640), fps=CAMERA_FPS)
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


latest = {"frame": None, "t": 0.0, "n": 0}
arrived = threading.Condition()


def capture_step():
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
    with arrived:
        latest.update(frame=frame, t=t, n=latest["n"] + 1)
        arrived.notify()


def pose_step(frame, t):
    body = model.detect(frame)
    now = coach.on_frame(t, body)
    show_on_matrix()
    fps["n"] += 1
    if t - fps["t0"] >= 2:
        fps["value"] = round(fps["n"] / (t - fps["t0"]), 1)
        fps["n"], fps["t0"] = 0, t
    ui.send_message("pose", {"pts": [[round(x, 3), round(y, 3), round(s, 2)] for x, y, s in body.kp], "fps": fps["value"],
                             "ms": [round(m) for m in model.ms],
                             "seen": now["seen"], "active": now["active"],
                             "values": {k: round(v, 1) for k, v in now.items() if k not in ("seen", "active")}})


def pose_worker():
    seen = 0
    while True:
        with arrived:
            arrived.wait_for(lambda: latest["n"] != seen)
            seen, frame, t = latest["n"], latest["frame"], latest["t"]
        try:
            pose_step(frame, t)
        except Exception as e:
            print(f"pose: {e}")


camera.start()
threading.Thread(target=pose_worker, daemon=True).start()
App.run(user_loop=capture_step)
