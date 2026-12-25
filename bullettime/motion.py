"""From independent per-frame guesses to one body moving on one ground.

A per-frame model has no memory: the athlete's bones change length, joints shake, and the distance to the camera (which
one camera can only tell from apparent size) jumps by decimetres. Four steps, each switchable for the ablation:

  body    one shape and one set of bone lengths for the clip (medians)
  smooth  zero-lag low-pass on joint rotations
  path    where the body is, solved for the whole clip at once: linear least squares on
            - reprojection: the 3D joints must land on the 2D keypoints
            - inertia:      the body does not accelerate without reason
            - planted feet: a foot that is still in the image does not move in 3D and rests on one flat ground
  ground  the plane itself, estimated together with the path (the camera is assumed static and roughly level)

The ingredients are textbook (Winter's low-pass for joint motion, single-view ground constraints, zero-velocity feet);
related published systems are listed in docs/landscape.md.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.linalg import solveh_banded
from scipy.signal import butter, sosfiltfilt
from scipy.spatial.transform import Rotation

from .hmr import Camera, Track
from .rig import Rig

BODY_JOINTS = np.array(list(range(21)) + [41, 62] + list(range(63, 70)))       # MHR70 without the fingers
FEET = np.array([[15, 16, 17], [18, 19, 20]])                                   # big toe, small toe, heel: left, right
HIPS = [9, 10]
BONES = slice(130, 204)                                                         # MHR parameters that set lengths, not angles


@dataclass
class Settings:
    """Tuned on the development subject of ASPset-510 only; see eval/PROTOCOL.md."""
    cutoff_hz: float = 6.0            # joint rotations
    sigma_reproj: float = 0.008       # 2D noise that is shared by the whole body, as a share of the body's height in pixels
    sigma_accel: float = 6.0          # m/s^2
    sigma_plant: float = 0.15         # m/s, how still a planted foot is
    sigma_ground: float = 0.010       # m, how flat the ground is
    sigma_level_deg: float = 2.0      # how level the camera is assumed to be
    plant_speed: float = 0.35         # m/s in the image, below which a foot counts as planted
    plant_height: float = 0.10        # m above the lowest foot point
    plant_doubt: float = 0.50         # m/s in 3D, above which the solver stops believing that a foot is planted
    iterations: int = 20


@dataclass
class Motion:
    """A cleaned clip. Camera axes: x right, y down, z forward, metres."""
    fps: float
    camera: Camera
    mhr: np.ndarray            # (T, 204)
    shape: np.ndarray          # (45,) or (T, 45)
    trans: np.ndarray          # (T, 3)
    joints: np.ndarray         # (T, 70, 3) in camera space
    planted: np.ndarray        # (T, 2, 3) weight 0..1 per foot point
    normal: np.ndarray         # ground normal, pointing up
    height: float              # camera height above the ground


def low_pass(x: np.ndarray, fps: float, cutoff: float, order: int = 4) -> np.ndarray:
    """Zero-lag Butterworth along time (forward and backward)."""
    if cutoff >= fps / 2 or len(x) < 16:
        return x
    sos = butter(order // 2, cutoff / (fps / 2), output="sos")                  # the backward pass doubles the order
    return sosfiltfilt(sos, x, axis=0, padlen=min(len(x) - 1, int(fps / cutoff) * 3)).astype(x.dtype)


def smooth_pose(mhr: np.ndarray, fps: float, cutoff: float) -> np.ndarray:
    out = mhr.astype(np.float64).copy()
    q = Rotation.from_euler("xyz", out[:, 3:6]).as_quat()                       # root: filter as a rotation, it can turn freely
    for t in range(1, len(q)):
        if q[t] @ q[t - 1] < 0:
            q[t] = -q[t]
    q = low_pass(q, fps, cutoff)
    out[:, 3:6] = Rotation.from_quat(q).as_euler("xyz")
    out[:, 6:130] = low_pass(np.unwrap(out[:, 6:130], axis=0), fps, cutoff)     # limbs: joint angles
    return out.astype(np.float32)


def planted_feet(feet: np.ndarray, fps: float, s: Settings) -> np.ndarray:
    """Foot points (T, 2, 3, 3) -> weights (T, 2, 3). Uses image-plane speed only: depth is too noisy to tell whether a
    foot moves."""
    v = np.linalg.norm(np.gradient(low_pass(feet[..., :2], fps, 10.0), axis=0), axis=-1) * fps
    y = feet[..., 1]
    above = y.max(axis=(1, 2), keepdims=True) - y
    return np.exp(-(v / s.plant_speed) ** 2 * 2) * np.exp(-(above / s.plant_height) ** 2 * 2)


class BlockBanded:
    """Normal equations of a least-squares problem over T unknown 3-vectors that only couples frames t, t+1, t+2."""

    def __init__(self, T: int):
        self.T, self.blocks, self.g = T, [np.zeros((T, 3, 3)) for _ in range(3)], np.zeros((T, 3))

    def difference(self, coeffs, weight: np.ndarray, target: np.ndarray):
        """weight[t] * (sum_i coeffs[i] * x[t + i] - target[t]) = 0, the same for x, y and z."""
        w2, n = weight ** 2, len(weight)
        for i, a in enumerate(coeffs):
            self.g[i:i + n] += a * w2[:, None] * target
            for j in range(i, len(coeffs)):
                self.blocks[j - i][i:i + n] += (a * coeffs[j] * w2)[:, None, None] * np.eye(3)

    def solve(self) -> np.ndarray:
        n, band = 3 * self.T, 8
        ab = np.zeros((band + 1, n))                                            # upper form: ab[band + i - j, j] = H[i, j]
        for lag, B in enumerate(self.blocks):
            for r in range(3):
                for c in range(3):
                    if lag == 0 and c < r:
                        continue
                    i = 3 * np.arange(self.T - lag) + r
                    j = i - r + 3 * lag + c
                    ab[band + i - j, j] = B[:self.T - lag, r, c]
        return solveh_banded(ab, self.g.ravel()).reshape(self.T, 3)


def solve_path(local: np.ndarray, uv: np.ndarray, cam: Camera, fps: float, start: np.ndarray, s: Settings, feet: bool = True):
    """Translation of the body in every frame, and the ground plane. local (T, 70, 3), uv (T, 70, 2)."""
    T = len(local)
    X, obs = local[:, BODY_JOINTS].astype(np.float64), uv[:, BODY_JOINTS].astype(np.float64)
    P = local[:, FEET].astype(np.float64)
    trans = start.astype(np.float64).copy()
    ray = cam.rays(obs)[..., :2]
    height_px = np.ptp(obs[..., 1], axis=1).clip(20)[:, None, None]
    normal, h, planted = np.array([0.0, -1.0, 0.0]), None, np.zeros((T, 2, 3))
    hip_accel = np.diff(X[:, HIPS].mean(1), 2, axis=0)                          # the hips' own motion inside the local frame
    for _ in range(s.iterations):
        H = BlockBanded(T)

        # reprojection: ray * (Xz + Tz) - (Xxy + Txy) = 0, weighted to pixels, Huber on the current residual
        z = (X[..., 2] + trans[:, None, 2])[..., None]
        res = cam.f * (ray - (X[..., :2] + trans[:, None, :2]) / z)
        sigma = s.sigma_reproj * height_px * np.sqrt(X.shape[1])                # the noise is shared, it does not average out
        w2 = (cam.f / z / sigma) ** 2 * np.minimum(1, 0.03 * height_px / np.maximum(np.abs(res), 1e-6))
        b = X[..., :2] - ray * X[..., 2:3]
        D, g = H.blocks[0], H.g
        for i in range(2):
            D[:, i, i] += w2[..., i].sum(1)
            D[:, i, 2] -= (w2[..., i] * ray[..., i]).sum(1)
            D[:, 2, i] -= (w2[..., i] * ray[..., i]).sum(1)
            g[:, i] -= (w2[..., i] * b[..., i]).sum(1)
        D[:, 2, 2] += (w2 * ray ** 2).sum((1, 2))
        g[:, 2] += (w2 * ray * b).sum((1, 2))

        H.difference([1, -2, 1], np.full(T - 2, fps ** 2 / s.sigma_accel), -hip_accel)

        if feet:
            planted = planted_feet(P + trans[:, None, None], fps, s)
            if h is None:
                h = float(np.average((P + trans[:, None, None])[..., 1], weights=planted + 1e-9))
            still = np.minimum(planted[1:], planted[:-1]) * fps / s.sigma_plant / np.sqrt(3)
            step = np.linalg.norm(np.diff(P + trans[:, None, None], axis=0), axis=-1) * fps
            still = still / (1 + (step / s.plant_doubt) ** 2)                   # Geman-McClure: wrong contacts let go
            for side in range(2):
                for k in range(3):
                    H.difference([-1, 1], still[:, side, k], P[:-1, side, k] - P[1:, side, k])
            w2 = (planted / s.sigma_ground) ** 2 / 3                            # normal . (P + T) = -h
            D += w2.sum((1, 2))[:, None, None] * np.outer(normal, normal)
            g += (w2 * (-h - P @ normal)).sum((1, 2))[:, None] * normal

        new = H.solve()
        if feet:
            normal, h = fit_ground((P + new[:, None, None]).reshape(-1, 3), planted.reshape(-1), s)
        moved = np.abs(new - trans).max()
        trans = new
        if moved < 1e-4:
            break
    return trans.astype(np.float32), planted, normal, (h if h is not None else float("nan"))


def fit_ground(P: np.ndarray, w: np.ndarray, s: Settings) -> tuple[np.ndarray, float]:
    """Plane y = h + a x + b z through the planted points, with a level-camera prior on a and b."""
    w = w * (len(w) / 6) ** -0.5                                                # neighbouring frames repeat the same information
    A = np.stack([np.ones(len(P)), P[:, 0], P[:, 2]], 1)
    prior = np.diag([0.0, 1.0, 1.0]) / np.tan(np.radians(s.sigma_level_deg)) ** 2
    W = (w / s.sigma_ground) ** 2
    x = np.linalg.solve(A.T @ (A * W[:, None]) + prior, A.T @ (W * P[:, 1]))
    n = np.array([x[1], -1.0, x[2]])
    return n / np.linalg.norm(n), float(x[0] / np.linalg.norm(n))


def clean(track: Track, rig: Rig, settings: Settings | None = None, *, body=True, smooth=True, path=True) -> Motion:
    s = settings or Settings()
    mhr, shape = track.mhr.copy(), track.shape
    if body:
        ok = track.found
        shape = np.median(track.shape[ok], axis=0)
        mhr[:, BONES] = np.median(track.mhr[ok][:, BONES], axis=0)
    if smooth:
        mhr = smooth_pose(mhr, track.fps, s.cutoff_hz)
    local = rig(mhr, shape)["joints"] if (body or smooth) else track.joints
    trans, planted, normal, h = track.trans, np.zeros((len(mhr), 2, 3)), np.array([0.0, -1.0, 0.0]), float("nan")
    if body or smooth:                                       # the body changed: put it back on its 2D keypoints
        weak = replace(s, sigma_accel=1e6 if not smooth else s.sigma_accel)
        trans, _, _, _ = solve_path(local, track.joints_2d, track.camera, track.fps, trans, weak, feet=False)
    if path:
        trans, planted, normal, h = solve_path(local, track.joints_2d, track.camera, track.fps, trans, s, feet=True)
    return Motion(track.fps, track.camera, mhr, shape, trans, local + trans[:, None], planted, normal, h)
