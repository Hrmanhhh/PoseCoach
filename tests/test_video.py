import sys
import threading
import unittest
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
from video import Preview


def jpeg_of(part):
    head, _, rest = part.partition(b"\r\n\r\n")
    assert head.startswith(b"--frame\r\nContent-Type: image/jpeg"), head
    return cv2.imdecode(np.frombuffer(rest[:-2], np.uint8), cv2.IMREAD_COLOR)


class PreviewTest(unittest.TestCase):
    def test_streams_shrunk_jpegs(self):
        p = Preview(fps=6)
        frame = np.zeros((640, 480, 4), np.uint8)
        frame[:, :, 2] = 255
        p.publish(frame, 0.0)
        img = jpeg_of(next(p.frames()))
        self.assertEqual(img.shape[:2], (480, 360))
        self.assertGreater(img[240, 180, 2], 200)

    def test_rate_limited(self):
        p = Preview(fps=5)
        frame = np.zeros((64, 48, 3), np.uint8)
        for i in range(30):
            p.publish(frame, i / 10)
        self.assertEqual(p._n, 15)

    def test_viewer_waits_for_new_frames_and_ends_without_camera(self):
        p = Preview()
        frame = np.zeros((64, 48, 3), np.uint8)
        p.publish(frame, 0.0)
        parts = []
        reader = threading.Thread(target=lambda: parts.extend(p.frames(timeout=0.3)))
        reader.start()
        threading.Timer(0.1, p.publish, (frame, 1.0)).start()
        reader.join(2)
        self.assertFalse(reader.is_alive())
        self.assertEqual(len(parts), 2)


if __name__ == "__main__":
    unittest.main()
