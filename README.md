# 💪 PoseCoach

An exercise coach for the Arduino UNO Q that needs only your phone's camera. Pick an exercise
(squat, push-up, jumping jack); the board finds your pose, counts the reps and says what to fix in each one.
The LED matrix shows the count, and a web page shows the camera's view and every rep.

## Setup

1. Run the app from App Lab.
2. Open the page from App Lab (the web UI link), or browse to `http://<board-ip>:7000`.
3. Install **Arduino IoT Remote** on your phone, scan the QR code on the page and choose "Stream phone camera to UNO Q".
4. Pick the exercise, put the phone where the page says (side-on for squats and push-ups, facing you for jumping jacks) and go.
   **Start over** clears the count.

## How it works

Everything runs on the UNO Q. The phone is only a camera, and the web page only shows what the board decided.

```
phone camera ─► posecam.py ─► body.py ─► repcounter.py ─► LED matrix (sketch) + web page
                 MoveNet        keypoints   counts and judges
                 (LiteRT)       + geometry  reps of the exercise
                                            defined in exercises.py
```

- **`posecam.py`:** MoveNet SinglePose Lightning (`python/models/movenet_lightning_f16.tflite`, run with LiteRT) finds the body in each frame, about 9 fps on the board. (MediaPipe can't run here: its builds need a newer ARM CPU than the UNO Q's.)
- **`body.py`:** the 17 keypoints by name, which of them can be trusted, which side faces the camera, and angles and distances between them.
- **`exercises.py`:** one entry per exercise: the joints it needs in view, its *signal* (a number that is ~0 at rest and grows through a rep, such as the thigh angle for squats), where a rep starts and ends, and the checks each rep must pass.
- **`repcounter.py`:** the same rep logic for every exercise: low-pass the signal, find reps, measure each check across the rep and judge its worst value. A rep the camera mostly missed is marked "Camera lost you".
- **`main.py`:** wires the camera, model, counter, LED matrix and page together. API: `GET /coach`, `POST /exercise?key=`, `POST /coach/reset`, plus `welcome`, `pose` and `camera_status` messages over the web UI socket.

### Adding an exercise

Add an `Exercise` to `python/exercises.py` and put it in `EXERCISES`: the page's picker shows it at once.
Add a synthetic pose for it in `tests/synth.py` and a test in `tests/test_exercises.py`.
The thresholds are first guesses: tune them on real reps.

## Tests

On a PC (no board, LiteRT not needed):

```
python tests/test_body.py
python tests/test_exercises.py
python tests/test_repcounter.py
```

## Deploy to the board

`scripts/deploy-board.sh [branch]` sends a committed branch to the board over SSH and checks it out there.
