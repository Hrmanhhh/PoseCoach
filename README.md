# 💪 PoseCoach

A squat coach for the Arduino UNO Q that needs only your phone's camera. The board finds your pose,
counts reps, learns what your good squats look like and judges every rep after that.
The LED matrix shows the count, and a web page shows each rep and set.

## Setup

1. Run the app from App Lab.
2. Open the page from App Lab (the web UI link), or browse to `http://<board-ip>:7000`.
3. Install **Arduino IoT Remote** on your phone, scan the QR code on the Calibrate tab and choose "Stream phone camera to UNO Q".
4. Stand the phone side-on to you, about 2 m away, so your shoulders, hips, knees and ankles are in view.
5. **Calibrate:** do slow, full squats. Each rep is judged by the camera. After 8 good ones, press **Train my model**.
6. **Workout:** keep squatting. Every rep is scored against your personal limits; a set ends after 5 s standing. **Start over** forgets the model.

## How it works

Everything runs on the UNO Q. The phone is only a camera, and the web page only shows what the board decided.

- **Python (`posecam.py`):** the phone streams its camera to the board (`WebSocketCamera`, port 8080). MoveNet SinglePose Lightning (`python/models/movenet_lightning_f16.tflite`, run with LiteRT) finds the body in each frame (about 9 fps on the board) and measures the thigh angle (0° standing, 90° thigh level), the knee bend and the back lean. (MediaPipe can't run here: its builds need a newer ARM CPU than the UNO Q's.)
- **Python (`formcoach.py`):** a rep counts when the thigh angle passes 45° and comes back under 20°. Before training, each rep is judged by the camera's rule (knee ≤ 100°, lean < 45°). **Train** learns your personal limits for depth, speed and wobble from the good reps; after that each rep is scored against them. Model, sets and notifications are saved in `data/formcoach.json`.
- **Sketch:** draws the rep count on the LED matrix. The bottom row is a depth bar that fills at the target depth.
- **Web page:** `/coach`, `/train`, `/reject?i=`, `/coach/reset` through the web UI brick, plus `pose`, `welcome` and `camera_status` messages over its socket. The page has no external libraries, so it works offline.

Tune `DOWN_DEG`, `UP_DEG`, `KNEE_MAX`, `LEAN_MAX` and `GUARD` at the top of `python/formcoach.py`.

## Tests

On a PC, run `python tests/test_formcoach.py` and `python tests/test_posecam.py` (LiteRT not needed).

## Deploy to the board

`scripts/deploy-board.sh [branch]` sends a committed branch to the board over SSH and checks it out there.
