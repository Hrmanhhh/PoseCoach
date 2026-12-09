# 💪 Rep Counter

Counts exercise reps with the Modulino Movement and flags shallow ones, for home physio and rehab.
The LED matrix shows the count, and a web dashboard shows each rep's depth, time and form.

## Setup

1. Plug the Modulino Movement into the UNO Q's Qwiic connector.
2. Strap the board to the moving limb: the **thigh** for squats, the **forearm** for curls or arm raises.
3. Run the app. **Stand still in your start position for 1 second** while it calibrates.
4. Open the dashboard from App Lab (the web UI link), or browse to `http://<board-ip>:7000`. FormCoach is at `http://<board-ip>:7000/demo.html`.
5. For FormCoach, install **Arduino IoT Remote** on your phone, scan the QR code on the Calibrate tab and choose "Stream phone camera to UNO Q". Put the phone side-on, about 2 m away.

A blinking **X** on the matrix means the Modulino wasn't found. Check the Qwiic cable.

## How it works

Everything runs on the UNO Q. The phone is only a camera, and the web page only shows what the board decided.

- **Sketch:** reads the accelerometer at 50 Hz, sends it to Python over the Bridge, and draws the count. The bottom row is a depth bar that fills at the target depth.
- **Python (`reps.py`):** tracks the angle between gravity now and gravity at the start position. A rep counts when that angle passes 45° and comes back under 20°. Reps that peak below 70° are marked **Go deeper**.
- **Python (`posecam.py`):** the phone streams its camera to the board (`WebSocketCamera`, port 8080). MoveNet SinglePose Lightning (`python/models/movenet_lightning_f16.tflite`, run with LiteRT) finds the body in each frame and measures the knee bend and back lean. (MediaPipe can't run here: its builds need a newer ARM CPU than the UNO Q's.)
- **Python (`formcoach.py`):** while the camera watches, each sensor rep is judged by the camera (knee ≤ 100°, lean < 45°). After 8 good reps, **Train** learns your personal limits for depth, speed and wobble from the thigh sensor. Then the phone can go away: workout sets are scored by the sensor alone. Model, sets and notifications are saved in `data/formcoach.json`.
- **Dashboard:** `/state`, `/reset`, `/coach`, `/train`, `/reject?i=`, `/coach/reset` through the web UI brick, plus `pose` and `camera_status` messages over its socket. The page has no external libraries, so it works offline.

Tune `DOWN_DEG`, `UP_DEG` and `TARGET_DEG` at the top of `python/reps.py` for each exercise.

## Tests

On a PC, run `python tests/test_reps.py`, `python tests/test_formcoach.py` and `python tests/test_posecam.py` (LiteRT not needed).
