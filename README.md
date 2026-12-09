# 💪 PoseCoach

An exercise coach for the Arduino UNO Q that needs only your phone's camera. Just start moving: the board
finds your pose, works out which exercise you are doing (squat, lunge, push-up, sit-up or jumping jack),
counts the reps, says what to fix in each one and keeps stats per exercise.
The LED matrix shows the total count, and a web page shows the camera picture with the pose on it, the stats and every rep.

## Setup

1. Run the app from App Lab.
2. Open the page from App Lab (the web UI link), or browse to `http://<board-ip>:7000`.
3. Install **Arduino IoT Remote** on your phone, scan the QR code on the page and choose "Stream phone camera to UNO Q".
4. Put the phone 2 to 3 m away: side-on for squats, lunges, push-ups and sit-ups, facing you for jumping jacks.
   Get into position; after about a second the page shows which exercise it sees, then counts. Switch exercises
   whenever you like. **Start over** clears the counts and stats.

## Challenge

Open **⚡ Challenge** from the page (or `http://<board-ip>:7000/challenge.html`) for a game against the clock.
Pick 1, 2 or 3 minutes and press Start: after a 3 s countdown you get a random task ("6 squats"), then the next
one ("5 push-ups"), always a different exercise, until time runs out. Only Good reps of the current task's exercise score:
10 points each, x2 after 5 good reps in a row, +25 for every finished task. A bad rep breaks the combo; reps of
other exercises (often a stray one while you change position) don't count. The board keeps the 5 best scores until it restarts.

## How it works

Everything runs on the UNO Q. The phone is only a camera, and the web page only shows what the board decided.

### Architecture

```mermaid
flowchart LR
  subgraph phone["Phone"]
    remote["Arduino IoT Remote<br/>camera"]
  end

  subgraph board["Arduino UNO Q"]
    subgraph mpu["Linux side: App Lab Python app (python/)"]
      cam["WebSocketCamera<br/>port 8080"]
      loop["main.py<br/>camera loop 15 fps + pose thread ~9 fps"]
      model["posecam.py<br/>MoveNet Lightning on LiteRT"]
      coach["coach.py<br/>exercise, reps, stats"]
      video["video.py<br/>MJPEG, 15 fps"]
      web["Web UI brick<br/>port 7000"]
    end
    subgraph mcu["Microcontroller side (sketch/)"]
      led["sketch.ino<br/>LED matrix"]
    end
  end

  subgraph browser["Browser"]
    page["assets/index.html"]
  end

  remote -- "camera frames,<br/>encrypted WebSocket" --> cam
  cam --> loop
  loop <--> model
  loop --> coach
  loop --> video
  loop -- "Bridge: show(count, bar)" --> led
  coach -- "GET /coach" --> web
  video -- "GET /stream" --> web
  loop -- "socket: welcome, pose,<br/>camera_status" --> web
  web <--> page
  page -. "QR code to pair the phone" .-> remote
```

### What happens to each frame

```mermaid
flowchart TD
  frame["Camera frame"] --> detect["posecam.py: PoseModel.detect()<br/>17 keypoints with scores"]
  detect --> body["body.py: Body<br/>angles, tilts, frontal(), split()"]
  body --> classify["exercises.py: classify()<br/>first exercise whose posture fits"]
  classify --> vote{"coach.py: same exercise in<br/>5 of the last 9 frames?"}
  vote -- "yes" --> active["it becomes the active exercise"]
  vote -- "no" --> keep["keep the active exercise"]
  active --> count
  keep --> count
  count["repcounter.py: the active exercise's counter<br/>signal passes start, then back under end = 1 rep"]
  count --> judge["each check judged on its worst value in the rep<br/>Good, or what to fix"]
  judge --> stats["coach.py: per-exercise stats and rep log"]
  stats --> out["page and LED matrix"]
```

### The pieces

- **`posecam.py`:** MoveNet SinglePose Lightning (`python/models/movenet_lightning_int8.tflite`, int8 because the UNO Q's Cortex-A53 has no fp16 maths, run with LiteRT) finds the body in each frame. (MediaPipe can't run here: its builds need a newer ARM CPU than the UNO Q's.)
- **`body.py`:** the 17 keypoints by name, which of them can be trusted, which side faces the camera, angles and distances, and posture measures: how much you face the camera (`frontal`) and how far apart your feet are front to back (`split`).
- **`exercises.py`:** one entry per exercise: the joints it needs in view, the posture it is done in (`fits`: lying with straight legs, lying with knees up, standing side-on, split stance, facing the camera), its *signal* (a number that is ~0 at rest and grows through a rep, such as the thigh angle for squats), where a rep starts and ends, and the checks each rep must pass. `classify()` gives a frame's exercise.
- **`coach.py`:** classifies every frame; the exercise most frames of the last second agree on becomes the active one, and only its counter gets the frames. Keeps per-exercise reps, good reps, average time and main issue, and a log of the last 50 reps.
- **`repcounter.py`:** the same rep logic for every exercise: low-pass the signal, find reps, measure each check across the rep and judge its worst value. A rep the camera mostly missed is marked "Camera lost you".
- **`video.py`:** the camera picture for the page as an MJPEG stream, made from every camera frame on its own thread, so the picture runs at the camera rate (15 fps, 360 px wide) instead of waiting for the model, and the model always works on the newest frame.
- **`challenge.py`:** the Challenge game: random tasks, timer, score, combo and best scores. The coach calls it with every finished rep.
- **`main.py`:** wires the camera, model, coach, video, LED matrix and page together. API: `GET /coach`, `GET /stream` (MJPEG), `POST /coach/reset`, `GET /challenge`, `POST /challenge/start?secs=60|120|180`, `POST /challenge/stop`, plus `welcome`, `pose` and `camera_status` messages over the web UI socket.

### Adding an exercise

Add an `Exercise` to `python/exercises.py`, put it in `EXERCISES` and in `CLASSIFY_ORDER` (more specific postures first).
Its `fits` must not match the other exercises' postures. Add a synthetic pose for it in `tests/synth.py`, and tests
in `tests/test_exercises.py` (including `test_classify_by_posture`) and `tests/test_coach.py`.
The page and the stats pick it up on their own. The thresholds are first guesses: tune them on real reps.

## Tests

On a PC (no board, LiteRT not needed; `test_video.py` needs OpenCV):

```
python tests/test_body.py
python tests/test_exercises.py
python tests/test_repcounter.py
python tests/test_coach.py
python tests/test_challenge.py
python tests/test_video.py
```

## Deploy to the board

`scripts/deploy-board.sh [-b board-ip] [-y] [branch]` sends a committed branch to the board over SSH and checks it out there.

Without `-b` it lists the boards App Lab is connected to and the ones you deployed to before, and you pick one.
It then shows the board's hostname and asks before sending anything (`-y` skips that question).
