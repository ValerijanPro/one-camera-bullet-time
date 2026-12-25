"""Three laws no body can break, used to judge a 3D reconstruction without any ground truth. See eval/PROTOCOL_PHYSICS.md.

Input everywhere: joints (T, 13, 3) in metres in the order of JOINTS, camera axes, fixed camera.
"""
from __future__ import annotations

import numpy as np

from .motion import low_pass

JOINTS = ["left_shoulder", "right_shoulder", "left_elbow", "right_elbow", "left_wrist", "right_wrist",
          "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle", "head"]
BONES = [(0, 2), (1, 3), (2, 4), (3, 5), (6, 8), (7, 9), (8, 10), (9, 11)]
ANKLES = [10, 11]
G = 9.81
# de Leva 1996, men: share of body mass and where the segment's centre lies between its two joints. Hands and feet ride on the
# forearms and shanks, because not every model has them.
SEGMENTS = [(0.0271, 0, 2, 0.577), (0.0271, 1, 3, 0.577), (0.0223, 2, 4, 0.60), (0.0223, 3, 5, 0.60),
            (0.1416, 6, 8, 0.410), (0.1416, 7, 9, 0.410), (0.0570, 8, 10, 0.52), (0.0570, 9, 11, 0.52)]
HEAD, TRUNK, TRUNK_AT = 0.0694, 0.4346, 0.449


def centre_of_mass(P: np.ndarray) -> np.ndarray:
    shoulders, hips = (P[:, 0] + P[:, 1]) / 2, (P[:, 6] + P[:, 7]) / 2
    c = HEAD * P[:, 12] + TRUNK * (shoulders + TRUNK_AT * (hips - shoulders))
    return (c + sum(m * (P[:, a] + k * (P[:, b] - P[:, a])) for m, a, b, k in SEGMENTS)) / (HEAD + TRUNK + sum(s[0] for s in SEGMENTS))


def stretch(P: np.ndarray) -> float:
    """How much the limb bones change length over the clip, % (0 for a real body)."""
    L = np.stack([np.linalg.norm(P[:, a] - P[:, b], axis=-1) for a, b in BONES], 1)
    return float((L.std(0) / L.mean(0)).mean() * 100)


def still_in_picture(uv: np.ndarray, body_height: float, fps: float, limit: float = 0.10) -> np.ndarray:
    """(T, 2) pixels of one ankle -> (T-1,) True where it moves slower than `limit` body heights per second (over 0.1 s)."""
    k = max(1, round(0.05 * fps))
    t = np.arange(len(uv) - 1)
    a, b = np.maximum(t - k + 1, 0), np.minimum(t + k, len(uv) - 1)
    return np.linalg.norm(uv[b] - uv[a], axis=-1) / (b - a) * fps < limit * body_height


def slide(P: np.ndarray, still: np.ndarray, fps: float) -> float:
    """3D speed of the ankles, cm/s, in the frames (T-1, 2) where the picture shows them standing still."""
    v = np.linalg.norm(np.diff(P[:, ANKLES], axis=0), axis=-1) * fps * 100
    return float(v[still].mean()) if still.any() else float("nan")


def steady_depth(P: np.ndarray, fps: float, cutoff: float = 3.0) -> np.ndarray:
    """Slide each frame's body along its viewing ray to a slowly changing depth. The picture says well how high a body is and badly
    how far away: without this, jitter in depth would drown the fall."""
    z = P[..., 2].mean(1)
    return P * (low_pass(z[:, None], fps, cutoff)[:, 0] / z)[:, None, None]


def fall(P: np.ndarray, up: np.ndarray, fps: float, span: tuple[int, int]) -> tuple[float, float]:
    """(downward acceleration in m/s², distance from the parabola in mm) of the centre of mass during one flight. P: steady_depth()."""
    a, b = span
    h = centre_of_mass(P[a:b]) @ up
    t = np.arange(b - a) / fps
    k = np.polyfit(t, h, 2)
    return float(-2 * k[0]), float(np.std(h - np.polyval(k, t)) * 1000)


def flights(P: np.ndarray, up: np.ndarray, fps: float, clear: float = 0.07, shortest: float = 0.2, longest: float = 1.0) -> list[tuple[int, int]]:
    """[start, stop) of the jumps: both ankles well above their standing height, and the body really on a parabola (5 to 15 m/s²).
    P: steady_depth() of the consensus."""
    h = low_pass(P[:, ANKLES] @ up, fps, 10.0).min(1)
    air = np.r_[False, h > np.percentile(h, 20) + clear, False]
    edge = np.flatnonzero(np.diff(air.astype(int)))
    out = []
    for a, b in zip(edge[::2], edge[1::2]):
        if shortest <= (b - a) / fps <= longest:
            g, off = fall(P, up, fps, (a, b))
            if 5 < g < 15 and off < 15:
                out.append((int(a), int(b)))
    return out


def slow_motion(measured: float) -> float:
    """How many times slower than life a clip runs, if its flights seem to fall at `measured` m/s²: time enters gravity squared."""
    return float(np.sqrt(G / measured)) if measured > 0 else float("nan")
