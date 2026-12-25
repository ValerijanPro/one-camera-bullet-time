"""Numbers people ask for: joint angles and limb speeds. Computed from the cleaned joints."""
from __future__ import annotations

import numpy as np

from .motion import Motion, low_pass

J = {n: i for i, n in enumerate(
    "nose left_eye right_eye left_ear right_ear left_shoulder right_shoulder left_elbow right_elbow left_hip right_hip left_knee "
    "right_knee left_ankle right_ankle left_big_toe left_small_toe left_heel right_big_toe right_small_toe right_heel".split())}
J.update(right_wrist=41, left_wrist=62, neck=69)


def angle(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Interior angle at b, degrees; a straight limb is 180."""
    u, v = a - b, c - b
    return np.degrees(np.arctan2(np.linalg.norm(np.cross(u, v), axis=-1), (u * v).sum(-1)))


def series(m: Motion) -> dict[str, np.ndarray]:
    P = {n: m.joints[:, i].astype(np.float64) for n, i in J.items()}
    speed = lambda x: np.linalg.norm(np.gradient(low_pass(x, m.fps, 10.0), axis=0), axis=-1) * m.fps * 3.6      # noqa: E731
    out = {}
    for side in ("left", "right"):
        out[f"{side}_knee"] = angle(P[f"{side}_hip"], P[f"{side}_knee"], P[f"{side}_ankle"])
        out[f"{side}_elbow"] = angle(P[f"{side}_shoulder"], P[f"{side}_elbow"], P[f"{side}_wrist"])
        out[f"{side}_hand_kmh"] = speed(P[f"{side}_wrist"])
        out[f"{side}_foot_kmh"] = speed(P[f"{side}_ankle"])
    return out
