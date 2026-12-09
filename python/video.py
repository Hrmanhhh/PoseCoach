import threading

import cv2
import numpy as np

FPS = 15
QUALITY = 60
WIDTH = 360
BOUNDARY = b"frame"


class Preview:
    def __init__(self, fps=FPS):
        self._cond = threading.Condition()
        self._jpeg, self._n, self._t = None, 0, -1.0
        self._gap = 1 / fps

    def publish(self, frame, t):
        if t - self._t < self._gap * 0.9:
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
        seen = -1
        while True:
            with self._cond:
                if not self._cond.wait_for(lambda: self._n != seen, timeout=timeout):
                    return
                seen, jpeg = self._n, self._jpeg
            yield b"--" + BOUNDARY + b"\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n"

    def response(self):
        from fastapi.responses import StreamingResponse
        return StreamingResponse(self.frames(), media_type="multipart/x-mixed-replace; boundary=" + BOUNDARY.decode(),
                                 headers={"Cache-Control": "no-store"})
