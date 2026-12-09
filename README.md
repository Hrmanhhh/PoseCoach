# 💪 Rep Counter

Counts exercise reps with the Modulino Movement and flags shallow ones, for home physio and rehab.
The LED matrix shows the count, and a web dashboard shows each rep's depth, time and form.

## Setup

1. Plug the Modulino Movement into the UNO Q's Qwiic connector.
2. Strap the board to the moving limb: the **thigh** for squats, the **forearm** for curls or arm raises.
3. Run the app. **Stand still in your start position for 1 second** while it calibrates.
4. Open the dashboard from App Lab (the web UI link), or browse to `https://<board-ip>:7000` (accept the self-signed certificate warning once). The FormCoach demo is at `https://<board-ip>:7000/demo.html`.

A blinking **X** on the matrix means the Modulino wasn't found. Check the Qwiic cable.

## How it works

- **Sketch:** reads the accelerometer at 50 Hz, sends it to Python over the Bridge, and draws the count. The bottom row is a depth bar that fills at the target depth.
- **Python (`reps.py`):** tracks the angle between gravity now and gravity at the start position. A rep counts when that angle passes 45° and comes back under 20°. Reps that peak below 70° are marked **Go deeper**.
- **Dashboard:** `/state` (JSON) and `/reset` (POST) through the web UI brick. The page has no external libraries, so it works offline.

Tune `DOWN_DEG`, `UP_DEG` and `TARGET_DEG` at the top of `python/reps.py` for each exercise.

## Tests

On a PC, run `python tests/test_reps.py`.
