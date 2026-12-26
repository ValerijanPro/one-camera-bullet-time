"""A virtual tripod: the method needs a camera that stands still, so a panning or hand-held one is held still first.

Background features are matched between key frames; the motion between two frames is a shift, a turn and a zoom. That is right for a
camera that turns on the spot or films a flat background; a camera that travels past objects at different depths cannot be undone
this way.
"""
from __future__ import annotations

import warnings
from pathlib import Path

import cv2
import numpy as np
from scipy.interpolate import CubicSpline

from .video import frames, prefetch, probe, write_h264

WIDTH = 1280
ENOUGH = 25                                                                  # matches that must agree on one camera motion


def _features(image: np.ndarray, sift, clahe):
    h, w = image.shape[:2]
    g = cv2.cvtColor(cv2.resize(image, (WIDTH, round(WIDTH * h / w)), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
    return sift.detectAndCompute(cv2.GaussianBlur(clahe.apply(g), (0, 0), 1.6), None)


def camera_motion(video: str | Path, start: int, stop: int, step: int = 4) -> tuple[np.ndarray, int]:
    """(T, 4): scale * cos, scale * sin, x, y of the similarity that takes frame t to the first one, in pixels of WIDTH; and the
    smallest number of agreeing matches."""
    sift, clahe, matcher = cv2.SIFT_create(4000, contrastThreshold=0.004, edgeThreshold=20), cv2.createCLAHE(6, (12, 12)), cv2.BFMatcher()
    keys, X, previous, worst = [], [np.eye(3)], None, 10 ** 9
    for i, image in enumerate(prefetch(frames(video, start, stop))):
        if i % step and i != stop - start - 1:
            continue
        points, descriptors = _features(image, sift, clahe)
        if previous is not None:
            good = [a for a, b in matcher.knnMatch(descriptors, previous[1], k=2) if a.distance < 0.75 * b.distance]
            M, inlier = None, np.zeros(1)
            if len(good) > 6:
                M, inlier = cv2.estimateAffinePartial2D(np.float32([points[a.queryIdx].pt for a in good]), np.float32([previous[0][a.trainIdx].pt for a in good]),
                                                        ransacReprojThreshold=1.5, maxIters=5000)
            worst = min(worst, int(inlier.sum()) if M is not None else 0)
            if M is None or inlier.sum() < ENOUGH:
                raise SystemExit(f"the background has too little to hold on to near frame {start + i} ({int(inlier.sum())} matches): cannot steady this video")
            X.append(X[-1] @ np.vstack([M, [0, 0, 1]]))
        keys.append(i)
        previous = points, descriptors
    p = np.array([[M[0, 0], M[1, 0], M[0, 2], M[1, 2]] for M in X])
    return CubicSpline(keys, p)(np.arange(keys[-1] + 1)), worst


def stands_still(video: str | Path, start: int, stop: int) -> dict | None:
    """How much the camera zooms (0.02 = 2 %) and moves (share of the width) over the span; None if the background is too plain to tell."""
    w, h, fps = probe(video)
    try:
        p, _ = camera_motion(video, start, stop, step=max(2, round(fps / 3)))
    except SystemExit:
        return None
    size, high = np.hypot(p[:, 0], p[:, 1]), WIDTH * h / w
    centre = np.stack([p[:, 0] * WIDTH / 2 - p[:, 1] * high / 2 + p[:, 2], p[:, 1] * WIDTH / 2 + p[:, 0] * high / 2 + p[:, 3]], 1)
    return {"zoom": float(size.max() / size.min() - 1), "travel": float(np.ptp(centre, axis=0).max() / WIDTH)}


def steady(video: str | Path, start: int, stop: int, out: str | Path, seen: float = 0.6, max_width: int = 2560) -> dict:
    """Write frames start..stop-1 as if filmed from a tripod. The picture is cropped to what at least `seen` of the frames show; where a
    frame does not reach, the background of the others is filled in."""
    w, h, fps = probe(video)
    p, worst = camera_motion(video, start, stop)
    k = w / WIDTH
    M = np.array([[[a, -b, x * k], [b, a, y * k], [0, 0, 1]] for a, b, x, y in p])
    M = np.linalg.inv(M[len(M) // 2]) @ M                                    # hold it where the middle frame stood
    corners = np.array([[0, 0, 1], [w, 0, 1], [w, h, 1], [0, h, 1]], float) @ M[:, :2].transpose(0, 2, 1)
    x0, x1 = np.quantile(corners[:, [0, 3], 0].max(1), seen), np.quantile(corners[:, [1, 2], 0].min(1), 1 - seen)
    y0, y1 = np.quantile(corners[:, [0, 1], 1].max(1), seen), np.quantile(corners[:, [2, 3], 1].min(1), 1 - seen)
    width, height = min(x1 - x0, (y1 - y0) * w / h), min(y1 - y0, (x1 - x0) * h / w)
    if width < 0.5 * w:
        raise SystemExit("the camera moves too far: less than half of the picture is visible throughout; choose a shorter --span")
    x0, y0 = (x0 + x1 - width) / 2, y1 - height                              # keep the ground, lose the sky
    zoom = min(1.0, max_width / width)
    size = int(width * zoom) // 2 * 2, int(height * zoom) // 2 * 2
    M = np.diag([zoom, zoom, 1]) @ np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]]) @ M

    def warped(items):
        for t, im in items:
            yield (cv2.warpAffine(im, M[t, :2], size, flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE),
                   cv2.warpAffine(np.full((h, w), 255, np.uint8), M[t, :2], size, flags=cv2.INTER_LINEAR))

    # the background, from a few frames at a quarter of the size: it only fills the edges
    few = [(im, a) for im, a in warped((t, im) for t, im in enumerate(prefetch(frames(video, start, stop))) if t % max(1, len(M) // 24) == 0)]
    small = np.stack([cv2.resize(im, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA) for im, _ in few]).astype(np.float32)
    small[np.stack([cv2.resize(a, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA) for _, a in few]) < 255] = np.nan
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        fill = cv2.resize(np.nan_to_num(np.nanmedian(small, axis=0)), size, interpolation=cv2.INTER_CUBIC)
    border = np.ones((13, 13), np.uint8)
    thumb = fill[::16, ::16]

    def images():
        for im, a in warped(enumerate(prefetch(frames(video, start, stop)))):
            if a.min() < 255:
                m = cv2.blur(cv2.erode(a, border), (9, 9))[..., None] / np.float32(255)
                here = a[::16, ::16] == 255                                  # clouds and exposure: match the filling to this frame
                gain = np.median(im[::16, ::16][here] / np.maximum(thumb[here], 1), axis=0).astype(np.float32)
                im = np.clip(im * m + fill * gain * (1 - m), 0, 255).astype(np.uint8)
            yield im

    write_h264(out, images(), fps, crf=12, keyint=round(fps / 2))
    c = np.array([w / 2, h / 2, 1]) @ M[:, :2].transpose(0, 2, 1) / zoom
    return {"travel": float(np.ptp(c, axis=0).max() / w), "kept": float(width / w), "matches": worst, "size": size}
