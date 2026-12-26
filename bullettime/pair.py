"""Two people in one picture. Each is reconstructed alone, so each comes with a distance of its own guess; one floor under both puts them
into the same room. How well that works can be read off their hands: in a handshake the palms touch (see eval/PROTOCOL_HANDSHAKES.md)."""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from .motion import Motion

PALMS = [[62, 49, 53, 57, 61], [41, 28, 32, 36, 40]]                            # wrist and the four knuckles: left, right (MHR70)
HIPS = [9, 10]


def palm(joints: np.ndarray, right: bool = True) -> np.ndarray:
    """(..., 70, D) -> (..., D), the middle of the hand."""
    return joints[..., PALMS[int(right)], :].mean(-2)


def same_floor(a: Motion, b: Motion) -> tuple[Motion, float]:
    """b, moved onto a's floor, and the scale that took. A body that is k times larger and k times further away gives the same picture, so
    scaling b about the camera changes nothing in the image; only one scale puts the feet of both on the same ground. Needs both
    solved with a level camera (Settings.sigma_level_deg), so that the two floors are parallel."""
    k = float(a.height / b.height)
    return replace(b, trans=b.trans * k, joints=b.joints * k, normal=a.normal, height=a.height), k


def apart(a: Motion, b: Motion) -> dict[str, np.ndarray]:
    """Metres, frame by frame: hips to hips along the floor, and between the two right palms."""
    up = a.normal / np.linalg.norm(a.normal)
    d = b.joints[:, HIPS].mean(1) - a.joints[:, HIPS].mean(1)
    return {"hips": np.linalg.norm(d - (d @ up)[:, None] * up, axis=1), "hands": np.linalg.norm(palm(b.joints) - palm(a.joints), axis=1)}
