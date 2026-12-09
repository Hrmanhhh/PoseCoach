import os

import numpy as np
from ai_edge_litert.interpreter import Interpreter

from body import Body

MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "movenet_lightning_f16.tflite")
SIZE = 192


class PoseModel:
    def __init__(self, model=MODEL, threads=4):
        self._it = Interpreter(model_path=model, num_threads=threads)
        self._it.allocate_tensors()
        self._in = self._it.get_input_details()[0]["index"]
        self._out = self._it.get_output_details()[0]["index"]

    def detect(self, rgb):
        h, w = rgb.shape[:2]
        side = max(h, w)
        sq = np.zeros((side, side, 3), np.uint8)
        top, left = (side - h) // 2, (side - w) // 2
        sq[top:top + h, left:left + w] = rgb
        idx = (np.arange(SIZE) * side / SIZE).astype(int)
        self._it.set_tensor(self._in, sq[idx][:, idx][None])
        self._it.invoke()
        raw = self._it.get_tensor(self._out)[0, 0].tolist()
        return Body([((x * side - left) / w, (y * side - top) / h, s) for y, x, s in raw], aspect=w / h)
