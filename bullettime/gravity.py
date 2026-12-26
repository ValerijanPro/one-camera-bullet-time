"""What gravity says about a clip: the jumps, how fast the body falls in them, and how much the video was slowed down."""
from __future__ import annotations

import numpy as np

from .hmr import Track
from .motion import Motion
from .physics import ANKLES, G, centre_of_mass, fall, flights, slow_motion, steady_depth

MHR13 = [5, 6, 7, 8, 62, 41, 9, 10, 11, 12, 13, 14]


def body13(joints: np.ndarray) -> np.ndarray:
    """MHR's 70 keypoints -> the 13 joints of physics.JOINTS; the head is the midpoint of the ears."""
    return np.concatenate([joints[:, MHR13], (joints[:, 3:4] + joints[:, 4:5]) / 2], 1).astype(np.float64)


def clock(track: Track, up: np.ndarray) -> tuple[float, tuple[int, int] | None]:
    """How many times slower than life the video runs, from its longest jump, and that jump. (1.0, None) if nobody jumps or the body
    already falls about right. In a jump nothing touches the ground (hands count too) and the centre of mass draws a clean parabola.
    Heights are read along the vertical of the picture: distance is what one camera sees worst, and mixed into the height through a
    tilted ground it hides the parabola. A camera that looks up or down by 15 degrees costs 2 % of the clock."""
    up = np.array([up[0], up[1], 0.0]) / np.hypot(up[0], up[1])
    P = steady_depth(body13(track.joints + track.trans[:, None]), track.fps, min(3.0, track.fps / 8))
    lowest = (P @ up).min(1)
    air = np.r_[False, lowest > np.percentile(lowest, 15) + 0.10, False]
    edge = np.flatnonzero(np.diff(air.astype(int)))
    best = (1.0, None)
    for a, b in sorted(zip(edge[::2].tolist(), edge[1::2].tolist()), key=lambda s: s[0] - s[1]):
        trim = (b - a) // 12
        if b - a < 0.4 * track.fps:                                          # real jumps rarely last longer than that; slowed ones do
            break
        g, off = fall(P, up, track.fps, (a + trim, b - trim))
        rise = g * ((b - a) / track.fps) ** 2 / 8                            # metres, whatever the clock says
        k = slow_motion(g)
        if np.isfinite(k) and k > 1.3 and 0.10 < rise < 1.5 and off < 80 * rise:
            best = k, (a, b)
            break
    return best


def arc(C: np.ndarray, up: np.ndarray, fps: float, a: int, b: int, more: float = 0.12, n: int = 48) -> np.ndarray:
    """The path that a free body must take between frames a and b: straight ahead, and down with exactly g. Best start and speed."""
    t = np.arange(b - a) / fps
    free = C[a:b] + 0.5 * G * np.outer(t ** 2, up)                             # with gravity taken out, the path is a straight line
    k = np.polyfit(t, free, 1)
    s = np.linspace(-more * t[-1], (1 + more) * t[-1], n)
    return np.outer(s, k[0]) + k[1] - 0.5 * G * np.outer(s ** 2, up)


def analyse(track: Track, m: Motion, jump: tuple[int, int] | None = None) -> dict:
    """For the viewer. The path of the centre of mass comes from the cleaned motion, the measured g from the raw one.
    jump: the one that set the clock; its g is 9.81 by construction. A hop of less than 0.3 s (11 cm) is not shown: too few frames to
    measure a fall, and quick dance steps look like one."""
    up, C = m.normal / np.linalg.norm(m.normal), centre_of_mass(body13(m.joints))
    P = steady_depth(body13(track.joints + track.trans[:, None]), track.fps)
    out = []
    for a, b in [jump] if jump else flights(P, up, track.fps, shortest=0.3):
        g, _ = fall(P, up, track.fps, (a, b))
        out.append({"from": a, "to": b, "g": round(g, 2), "seconds": round((b - a) / track.fps, 2), "arc": arc(C, up, track.fps, a, b).round(4).tolist()})
    return {"com": C.astype(np.float32), "flights": out}
