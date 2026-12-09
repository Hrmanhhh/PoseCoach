"""The camera picture for the page, as an MJPEG stream (<img src="/stream">).

It reuses the frames the pose loop already has, so it never takes frames from the pose model, and
encodes at most FPS of them (JPEG encoding costs board CPU). No Arduino imports: tested on a PC.
"""
import threading

import cv2
import numpy as np

FPS = 6          # pictures per second sent to the page
QUALITY = 60     # JPEG quality: small frames over Wi-Fi
WIDTH = 360      # frames are shrunk to this width before encoding
BOUNDARY = b"frame"


class Preview:
    def __init__(self, fps=FPS):
        self._cond = threading.Condition()
        self._jpeg, self._n, self._t = None, 0, -1.0
        self._gap = 1 / fps

    def publish(self, frame, t):
        """A camera frame (BGR or BGRA numpy array) at time t (seconds). Cheap when not due."""
        if t - self._t < self._gap * 0.9:  # some slack: camera frames come with jitter
            return
        if frame.ndim == 3 and frame.shape[2] == 4:
            frame = frame[:, :, :3]
        h, w = frame.shape[:2]
        if w > WIDTH:
            frame = cv2.resize(frame, (WIDTH, round(h * WIDTH / w)), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", np.ascontiguousarray(frame), [cv2.IMWRITE_JPEG_QUALITY, QUALITY])
        if ok:
            with self._cond:
                self._jpeg, self._n, self._t = buf.tobytes(), self._n + 1, t
                self._cond.notify_all()

    def frames(self, timeout=5.0):
        """For one viewer: each new JPEG as a multipart part, as soon as it is published. Ends when no
        frame came for `timeout` seconds (camera gone); the page then reconnects."""
        seen = -1
        while True:
            with self._cond:
                if not self._cond.wait_for(lambda: self._n != seen, timeout=timeout):
                    return
                seen, jpeg = self._n, self._jpeg
            yield b"--" + BOUNDARY + b"\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n"

    def response(self):
        """FastAPI route for WebUI.expose_api: the stream for one viewer."""
        from fastapi.responses import StreamingResponse  # only on the board (the web UI brick has it)
        return StreamingResponse(self.frames(), media_type="multipart/x-mixed-replace; boundary=" + BOUNDARY.decode(),
                                 headers={"Cache-Control": "no-store"})
