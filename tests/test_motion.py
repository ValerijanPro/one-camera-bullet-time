"""The solver on motion with a known answer. No model weights needed."""
import numpy as np
import pytest

from bullettime.hmr import Camera
from bullettime.motion import FEET, BlockBanded, Settings, fit_ground, low_pass, solve_path

FPS, H = 50.0, 1.25


def walker(T=200, seed=0):
    """A stiff figure that steps along a flat floor 1.25 m below a level camera, 12 m away."""
    rng = np.random.default_rng(seed)
    body = np.zeros((70, 3))
    body[:, 0] = rng.uniform(-0.25, 0.25, 70)
    body[:, 1] = rng.uniform(-1.6, -0.3, 70)                       # relative to the floor, y down
    body[:, 2] = rng.uniform(-0.2, 0.2, 70)
    t = np.arange(T) / FPS
    root = np.stack([-2 + 1.2 * t, np.full(T, H), 12 + 0.3 * t], 1)
    world = np.repeat(body[None], T, 0) + root[:, None]
    phase = (t * 1.0) % 1.0
    for side in range(2):
        p = (phase + 0.5 * side) % 1.0
        stride = np.floor(t + 0.5 * side)
        swing = np.clip((p - 0.6) / 0.4, 0, 1)
        s = swing * swing * (3 - 2 * swing)
        for k, dx in enumerate((0.18, 0.15, 0.0)):
            f = np.stack([-2 + 1.2 * (stride + s) + dx, H - 0.12 * np.sin(np.pi * swing), 12 + 0.3 * (stride + s) + 0.1 * (2 * side - 1)], 1)
            world[:, FEET[side, k]] = f
    return world, root


def noisy(world, root, cam, seed=0):
    rng = np.random.default_rng(seed)
    local = world - root[:, None]
    uv = cam.project(world) + rng.normal(0, 1.0, (*world.shape[:2], 2))
    start = root + rng.normal(0, 1, root.shape) * [0.01, 0.01, 0.35]            # one camera is bad at depth
    return local, uv, start


def test_banded_solver_equals_dense():
    rng, T = np.random.default_rng(1), 40
    H_ = BlockBanded(T)
    rows, rhs = [], []
    for coeffs in ([1.0], [-1, 1], [1, -2, 1]):
        n = T - len(coeffs) + 1
        w, y = rng.uniform(0.5, 2, n), rng.normal(size=(n, 3))
        H_.difference(coeffs, w, y)
        A = np.zeros((n, T))
        for i, c in enumerate(coeffs):
            A[np.arange(n), np.arange(n) + i] = c * w
        rows.append(A); rhs.append(y * w[:, None])
    dense = np.linalg.lstsq(np.concatenate(rows), np.concatenate(rhs), rcond=None)[0]
    assert np.abs(H_.solve() - dense).max() < 1e-9


def test_path_recovers_known_motion():
    cam = Camera(4000, 4000, 1920, 1080, 3840, 2160)
    world, root = walker()
    local, uv, start = noisy(world, root, cam)
    trans, planted, normal, h = solve_path(local, uv, cam, FPS, start, Settings())
    before, after = np.linalg.norm(start - root, axis=1).mean(), np.linalg.norm(trans - root, axis=1).mean()
    assert before > 0.2 and after < 0.06, (before, after)
    assert abs(h - H) < 0.03
    assert np.degrees(np.arccos(-normal[1])) < 0.5


def test_planted_feet_stand_still():
    cam = Camera(4000, 4000, 1920, 1080, 3840, 2160)
    world, root = walker()
    local, uv, start = noisy(world, root, cam)
    trans, *_ = solve_path(local, uv, cam, FPS, start, Settings())
    heel = FEET[0, 2]
    still = np.linalg.norm(np.diff(world[:, heel], axis=0), axis=1) * FPS < 0.05
    speed = lambda tr: (np.linalg.norm(np.diff((local + tr[:, None])[:, heel], axis=0), axis=1) * FPS)[still].mean()     # noqa: E731
    assert speed(trans) < 0.1 < speed(start)


def test_ground_ignores_unplanted_points():
    rng = np.random.default_rng(2)
    P = np.stack([rng.uniform(-3, 3, 600), np.zeros(600), rng.uniform(9, 15, 600)], 1)
    P[:, 1] = 1.3 + 0.01 * P[:, 0]
    w = np.ones(600)
    P[300:, 1] -= rng.uniform(0.2, 0.8, 300); w[300:] = 0
    n, _ = fit_ground(P, w, Settings())
    assert np.degrees(np.arccos(n @ np.array([0.01, -1, 0]) / np.hypot(0.01, 1))) < 0.2


@pytest.mark.parametrize("hz,kept", [(2, True), (20, False)])
def test_low_pass_has_no_lag(hz, kept):
    t = np.arange(300) / FPS
    x = np.sin(2 * np.pi * hz * t)[:, None]
    y = low_pass(x, FPS, 8.0)[50:-50, 0]
    if kept:
        assert np.abs(y - x[50:-50, 0]).max() < 0.03
    else:
        assert np.abs(y).max() < 0.05
