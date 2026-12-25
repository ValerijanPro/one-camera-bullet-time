"""Reading frames and writing small web videos with ffmpeg."""
from __future__ import annotations

import queue
import subprocess
import threading
from pathlib import Path

import cv2
import numpy as np


def probe(path: str | Path) -> tuple[int, int, float]:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise SystemExit(f"cannot open {path}")
    out = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)), float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    cap.release()
    return out


def frames(path: str | Path, start: int = 0, stop: int | None = None):
    """RGB frames start..stop-1."""
    cap = cv2.VideoCapture(str(path))
    i = 0
    while stop is None or i < stop:
        if i < start:
            if not cap.grab():
                break
        else:
            ok, bgr = cap.read()
            if not ok:
                break
            yield cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        i += 1
    cap.release()


def sample_outside(path: str | Path, start: int, stop: int, n: int = 24):
    """Up to n RGB frames spread evenly over the parts of the video outside [start, stop)."""
    cap = cv2.VideoCapture(str(path))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    rest = [i for i in range(total) if not start <= i < stop]
    want = set(rest[::max(1, -(-len(rest) // n))])
    for i in range(max(want, default=-1) + 1):
        if not cap.grab():
            break
        if i in want:
            ok, bgr = cap.retrieve()
            if ok:
                yield cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    cap.release()


def prefetch(items, size: int = 6):
    """Produce items in a thread, so that decoding 4K video and running the network overlap."""
    q, end = queue.Queue(size), object()

    def work():
        try:
            for x in items:
                q.put(x)
            q.put(end)
        except BaseException as e:                                              # noqa: BLE001  (re-raised by the consumer)
            q.put(e)

    threading.Thread(target=work, daemon=True).start()
    while (x := q.get()) is not end:
        if isinstance(x, BaseException):
            raise x
        yield x


def write_h264(path: str | Path, images, fps: float, crf: int = 23, keyint: int = 10) -> None:
    """RGB frames -> an mp4 every browser plays. A short keyframe interval keeps scrubbing smooth."""
    proc = None
    for im in images:
        if proc is None:
            h, w = im.shape[:2]
            proc = subprocess.Popen(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps}", "-i", "-",
                 "-an", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-g", str(keyint), "-bf", "0", "-pix_fmt", "yuv420p",
                 "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",          # or browsers guess the colours
                 "-movflags", "+faststart", "-map_metadata", "-1", str(path)], stdin=subprocess.PIPE)
        proc.stdin.write(np.ascontiguousarray(im).tobytes())
    if proc is None:
        raise ValueError("no frames")
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("ffmpeg failed")
