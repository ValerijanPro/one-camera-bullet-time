"""Errors against reference joints. All inputs (T, 12, 3) in metres, camera axes; see PROTOCOL.md."""
from __future__ import annotations

import numpy as np

from bullettime.motion import low_pass

L_WRIST, R_WRIST = 4, 5
L_HIP, R_HIP, L_ANKLE, R_ANKLE = 6, 7, 10, 11


def procrustes(A: np.ndarray, B: np.ndarray, scale: bool = True) -> np.ndarray:
    """A (..., N, 3) moved onto B."""
    a, b = A - A.mean(-2, keepdims=True), B - B.mean(-2, keepdims=True)
    U, S, Vt = np.linalg.svd(np.swapaxes(a, -1, -2) @ b)
    d = np.sign(np.linalg.det(U @ Vt))
    D = np.ones(S.shape); D[..., -1] = d
    R = (U * D[..., None, :]) @ Vt
    s = (S * D).sum(-1, keepdims=True)[..., None] / (a ** 2).sum((-1, -2), keepdims=True) if scale else 1.0
    return s * a @ R + B.mean(-2, keepdims=True)


def hips(X):
    return (X[:, L_HIP] + X[:, R_HIP]) / 2


def peaks(X: np.ndarray, fps: float, joints) -> np.ndarray:
    """Highest speed of each joint in the clip, km/h; both motions get the same 10 Hz low-pass."""
    v = np.linalg.norm(np.gradient(low_pass(X[:, joints], fps, 10.0), axis=0), axis=-1) * fps * 3.6
    return v[3:-3].max(0)


def score(P: np.ndarray, G: np.ndarray, fps: float) -> dict[str, float]:
    n = min(len(P), len(G))
    P, G = P[:n].astype(np.float64), G[:n].astype(np.float64)
    pr, gr = P - hips(P)[:, None], G - hips(G)[:, None]
    acc = lambda X: np.diff(X, 2, axis=0) * fps ** 2                                   # noqa: E731
    ankles = [L_ANKLE, R_ANKLE]
    speed = lambda X: np.linalg.norm(np.diff(X[:, ankles], axis=0), axis=-1) * fps     # noqa: E731
    still = speed(G) < 0.10
    path = procrustes(hips(P), hips(G), scale=False)
    return {
        "pa_mpjpe_mm": float(np.linalg.norm(procrustes(P, G) - G, axis=-1).mean() * 1000),
        "mpjpe_mm": float(np.linalg.norm(pr - gr, axis=-1).mean() * 1000),
        "accel_ms2": float(np.linalg.norm(acc(pr) - acc(gr), axis=-1).mean()),
        "path_mm": float(np.linalg.norm(path - hips(G), axis=-1).mean() * 1000),
        "skate_cms": float(speed(P)[still].mean() * 100) if still.any() else float("nan"),
        "peak_hand_kmh": float(np.abs(peaks(P, fps, [L_WRIST, R_WRIST]) - peaks(G, fps, [L_WRIST, R_WRIST])).mean()),
        "peak_foot_kmh": float(np.abs(peaks(P, fps, ankles) - peaks(G, fps, ankles)).mean()),
        "frames": n,
    }


def reference_ground(ankles: np.ndarray) -> np.ndarray:
    """Normal (pointing up) of the plane through slow reference ankles (N, 3), robust to steps and heels."""
    w = np.ones(len(ankles))
    for _ in range(30):
        c = (ankles * w[:, None]).sum(0) / w.sum()
        n = np.linalg.svd((ankles - c) * np.sqrt(w)[:, None], full_matrices=False)[2][2]
        n = n * np.sign(-n[1])
        w = 1 / (1 + ((ankles - c) @ n / 0.03) ** 2)
    return n


def bootstrap(x, reps: int = 10000, seed: int = 0) -> tuple[float, float]:
    x = np.asarray([v for v in x if np.isfinite(v)])
    m = np.random.default_rng(seed).choice(x, (reps, len(x))).mean(1)
    return tuple(np.percentile(m, [2.5, 97.5]))
