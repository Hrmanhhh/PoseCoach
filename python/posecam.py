import os
import time

import cv2
import numpy as np
from ai_edge_litert.interpreter import Interpreter

from body import Body

MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "movenet_lightning_int8.tflite")
SIZE = 192


class PoseModel:
    def __init__(self, model=MODEL, threads=4):
        self._it = Interpreter(model_path=model, num_threads=threads)
        self._it.allocate_tensors()
        self._in = self._it.get_input_details()[0]["index"]
        self._out = self._it.get_output_details()[0]["index"]
        self._sq = np.zeros((1, SIZE, SIZE, 3), np.uint8)
        self.ms = (0.0, 0.0)

    def detect(self, frame):
        t0 = time.perf_counter()
        h, w = frame.shape[:2]
        scale = SIZE / max(h, w)
        nw, nh = round(w * scale), round(h * scale)
        small = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_AREA)
        small = cv2.cvtColor(small, cv2.COLOR_BGRA2RGB if small.ndim == 3 and small.shape[2] == 4 else cv2.COLOR_BGR2RGB)
        top, left = (SIZE - nh) // 2, (SIZE - nw) // 2
        self._sq[:] = 0
        self._sq[0, top:top + nh, left:left + nw] = small
        self._it.set_tensor(self._in, self._sq)
        t1 = time.perf_counter()
        self._it.invoke()
        raw = self._it.get_tensor(self._out)[0, 0].tolist()
        self.ms = ((t1 - t0) * 1000, (time.perf_counter() - t1) * 1000)
        return Body([((x * SIZE - left) / nw, (y * SIZE - top) / nh, s) for y, x, s in raw], aspect=w / h)
