import numpy as np
from scipy.spatial.transform import Rotation

from bullettime.kinematics import angle
from eval.metrics import procrustes, reference_ground, score


def motion(T=100, seed=0):
    rng = np.random.default_rng(seed)
    X = np.repeat(rng.normal(0, 0.4, (1, 12, 3)), T, 0) + rng.normal(0, 0.01, (T, 12, 3))
    return X + np.linspace(0, 2, T)[:, None, None] * [1, 0, 0]


def test_identical_motion_scores_zero():
    s = score(motion(), motion(), 50)
    assert max(s[k] for k in ("pa_mpjpe_mm", "mpjpe_mm", "accel_ms2", "path_mm")) < 1e-6


def test_procrustes_removes_a_similarity():
    G = motion()
    A = 1.3 * G @ Rotation.from_euler("xyz", [0.4, -0.2, 1.0]).as_matrix().T + [1, 2, 3]
    assert np.abs(procrustes(A, G) - G).max() < 1e-9


def test_path_error_ignores_position_but_not_scale():
    G = motion()
    assert score(G + [3, 0, 5], G, 50)["path_mm"] < 1e-6
    assert score(G * 1.1, G, 50)["path_mm"] > 10


def test_a_mirrored_body_is_not_accepted():
    G = motion()
    assert np.linalg.norm(procrustes(G * [-1, 1, 1], G) - G, axis=-1).mean() > 0.05


def test_reference_ground_normal_points_up():
    rng = np.random.default_rng(0)
    P = np.stack([rng.uniform(-3, 3, 500), rng.normal(1.2, 0.005, 500), rng.uniform(10, 20, 500)], 1)
    assert reference_ground(P)[1] < -0.999


def test_angles():
    a, b = np.array([[0.0, 1, 0]]), np.zeros((1, 3))
    assert np.allclose(angle(a, b, np.array([[1.0, 0, 0]])), 90)
    assert np.allclose(angle(a, b, np.array([[0.0, -2, 0]])), 180)
