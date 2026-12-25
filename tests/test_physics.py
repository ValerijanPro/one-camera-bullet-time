"""Gravity, on motion with a known answer. No model weights needed."""
from types import SimpleNamespace

import numpy as np
import pytest

from bullettime.gravity import MHR13, arc, clock
from bullettime.physics import G, centre_of_mass, fall, flights, slow_motion, stretch

UP = np.array([0.0, -1.0, 0.0])
BODY = np.array([[-.2, -1.4, 0], [.2, -1.4, 0], [-.3, -1.1, 0], [.3, -1.1, 0], [-.3, -.85, 0], [.3, -.85, 0],
                 [-.12, -.9, 0], [.12, -.9, 0], [-.12, -.5, 0], [.12, -.5, 0], [-.12, -.08, 0], [.12, -.08, 0], [0, -1.65, 0]])


def jump(fps, air=0.6, before=0.7, after=0.7, slower=1.0):
    """A stiff figure 10 m away jumps straight up and is in the air for `air` seconds; the video is `slower` times slower than life."""
    t = np.arange(0, (before + air + after) * slower, 1 / fps) / slower - before
    h = np.where((t > 0) & (t < air), G / 2 * t * (air - t), 0)
    return BODY + h[:, None, None] * UP + [0, 1.2, 10]


def as_track(P, fps):
    joints = np.zeros((len(P), 70, 3))
    joints[:, MHR13] = P[:, :12]
    joints[:, 3] = joints[:, 4] = P[:, 12]
    return SimpleNamespace(joints=joints, trans=np.zeros((len(P), 3)), fps=fps)


def test_a_jump_falls_at_g():
    P = jump(50)
    found = flights(P, UP, 50)
    assert len(found) == 1 and fall(P, UP, 50, found[0])[0] == pytest.approx(G, rel=0.01)
    assert stretch(P) < 1e-9


def test_the_body_is_as_large_as_gravity_says():
    """A model that makes everything 10 % larger sees everything fall 10 % faster."""
    P = jump(50) * 1.1
    assert fall(P, UP, 50, flights(P, UP, 50)[0])[0] == pytest.approx(1.1 * G, rel=0.01)


@pytest.mark.parametrize("slower", [4.0, 9.0])
def test_the_clock_finds_slow_motion(slower):
    k, span = clock(as_track(jump(25, slower=slower), 25), UP)
    assert k == pytest.approx(slower, rel=0.03) and span


def test_the_clock_leaves_real_time_alone():
    assert clock(as_track(jump(50), 50), UP) == (1.0, None)
    standing = np.repeat((BODY + [0, 1.2, 10])[None], 100, 0)
    assert clock(as_track(standing, 50), UP) == (1.0, None)


def test_the_arc_is_a_parabola_through_the_flight():
    P = jump(50)
    a, b = flights(P, UP, 50)[0]
    C = centre_of_mass(P)
    A = arc(C, UP, 50, a, b)
    assert abs((A @ UP).max() - (C[a:b] @ UP).max()) < 0.01
    assert slow_motion(G / 81) == pytest.approx(9)
