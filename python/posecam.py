"""The pose model: MoveNet SinglePose Lightning, run on the board with LiteRT.

Why not MediaPipe: its PyPI builds for Python 3.13 need an ARMv8.2 CPU, and the UNO Q's Cortex-A53 is
ARMv8.0 (the app dies with "compiled with lse enabled"). LiteRT has no such requirement.
"""
import os

import numpy as np
from ai_edge_litert.interpreter import Interpreter

from body import Body

MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "movenet_lightning_f16.tflite")
SIZE = 192  # MoveNet Lightning input: 192x192 RGB uint8


class PoseModel:
    def __init__(self, model=MODEL, threads=4):
        self._it = Interpreter(model_path=model, num_threads=threads)
        self._it.allocate_tensors()
        self._in = self._it.get_input_details()[0]["index"]
        self._out = self._it.get_output_details()[0]["index"]

    def detect(self, rgb):
        """rgb: HxWx3 uint8 array (RGB) -> Body of the one person MoveNet tracks (check body.found())."""
        h, w = rgb.shape[:2]
        side = max(h, w)  # pad to a square (centred) so the body isn't squashed
        sq = np.zeros((side, side, 3), np.uint8)
        top, left = (side - h) // 2, (side - w) // 2
        sq[top:top + h, left:left + w] = rgb
        idx = (np.arange(SIZE) * side / SIZE).astype(int)  # nearest-neighbour resize, no OpenCV needed
        self._it.set_tensor(self._in, sq[idx][:, idx][None])
        self._it.invoke()
        raw = self._it.get_tensor(self._out)[0, 0].tolist()  # 17 x (y, x, score), 0..1 of the padded square
        return Body([((x * side - left) / w, (y * side - top) / h, s) for y, x, s in raw], aspect=w / h)
