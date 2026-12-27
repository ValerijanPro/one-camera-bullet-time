"""Two people who shake hands, seen by a camera with a known answer. No model weights needed."""
import numpy as np

from bullettime.hmr import Camera, Track
from bullettime.motion import Motion
from bullettime.pair import HIPS, PALMS, apart, palm, same_floor

UP, H, T = np.array([0.0, -1.0, 0.0]), 1.3, 5


def person(x: float, hand_x: float, scale: float = 1.0) -> Motion:
    """On the floor 1.3 m below the camera, 6 m away. scale: the body model makes everything too large, and so too far away."""
    J = np.zeros((T, 70, 3)) + [x, H - 1.0, 6.0]
    J[:, HIPS] = [[x - 0.1, H - 0.9, 6.0], [x + 0.1, H - 0.9, 6.0]]
    J[:, PALMS[1]] = [hand_x, H - 1.0, 6.0]
    cam = Camera(2000, 2000, 960, 540, 1920, 1080)
    fields = {f: None for f in Motion.__dataclass_fields__}
    return Motion(**fields | dict(fps=30.0, camera=cam, joints=J * scale, trans=J[:, 0] * scale, normal=UP, height=H * scale))


def test_one_floor_brings_the_hands_together():
    host, guest = person(0.45, 0.0), person(-0.45, 0.0, scale=1.12)
    assert np.allclose(apart(host, guest)["hands"], 0.12 * np.linalg.norm([0, H - 1.0, 6.0]))      # 72 cm apart, though they touch
    moved, k = same_floor(host, guest)
    assert np.isclose(k, 1 / 1.12)
    d = apart(host, moved)
    assert np.allclose(d["hands"], 0, atol=1e-9) and np.allclose(d["hips"], 0.9)
    assert np.allclose(host.camera.project(moved.joints), host.camera.project(guest.joints))       # and nothing moves in the picture


def test_distance_is_measured_along_the_floor():
    host, guest = person(0.45, 0.0), person(-0.45, 0.0)
    guest.joints[:, HIPS, 1] -= 0.5                                                                # a taller person, or a jump
    assert np.allclose(apart(host, guest)["hips"], 0.9)


def test_palms_are_left_and_right():
    J = np.arange(70 * 3, dtype=float).reshape(70, 3)
    assert not np.allclose(palm(J), palm(J, right=False)) and set(PALMS[0]).isdisjoint(PALMS[1])


def test_a_horizon_moves_the_person_but_not_the_picture():
    cam = Camera(2300, 2300, 960, 540, 1920, 1080)
    joints, trans = np.random.default_rng(0).normal(0, 0.4, (T, 70, 3)) * [1, 1, 0], np.tile([0.3, 0.2, 7.0], (T, 1))      # flat, as seen from far away
    none = np.zeros((T, 1))
    t = Track(25.0, cam, none, none, none, trans, joints, none, np.ones(T, bool))
    new = t.with_horizon(915)
    assert np.allclose(cam.project(joints + trans[:, None]), new.camera.project(joints + new.trans[:, None]))
    assert np.allclose(new.trans[:, 1], 0.2 - 375 / 2300 * 7) and np.allclose(t.trans[:, 1], 0.2)


def test_a_horizon_does_not_move_the_outlines():
    """Everybody in a frame is found with the camera's axis in the middle of the picture, whatever horizon the clip was given."""
    from types import SimpleNamespace

    from bullettime.hmr import BodyEstimator
    square = np.array([[-1.0, -1, 10], [1, -1, 10], [1, 1, 10], [-1, 1, 10]])
    e = object.__new__(BodyEstimator)
    e.detector = lambda image: (np.array([[0, 0, 10, 10]]), None)
    e.hmr = SimpleNamespace(predict=lambda image, boxes, focal: [SimpleNamespace(mhr_params=np.zeros(1), shape_params=np.zeros(1), cam_trans=np.zeros(3))])

    class Square:
        faces = np.array([[0, 1, 2], [0, 2, 3]])

        def __call__(self, *a, **k):
            return {"vertices": square[None]}
    e.rig = Square()
    image, cam = np.zeros((1080, 1920, 3), np.uint8), Camera(1000, 1000, 960, 540, 1920, 1080)
    a, b = e.outline(image, cam), e.outline(image, Camera(1000, 1000, 960, 915, 1920, 1080))
    assert a.sum() > 30000 and (a == b).all() and np.isclose(np.nonzero(a)[0].mean(), 540, atol=1)


def test_two_people_who_swapped_boxes_in_a_hug_are_put_right():
    """The host stands on the right while the hands are together (eval/handshakes.py)."""
    from eval.handshakes import Greeting
    g, n = object.__new__(Greeting), 30
    left, right = [100, 0, 200, 900], [300, 0, 400, 900]
    g.shot, g.both, g.at = np.repeat([0, 1], n // 2), np.ones(n, bool), np.arange(2 * n).reshape(n, 2)
    g.box = np.tile(np.array([right, left], np.float32), (n, 1, 1))
    g.box[15:] = g.box[15:, ::-1].copy()                                                           # the second shot: host and guest exchanged
    before = g.at.copy()
    assert g.settle((5, 25)) == 1 and g.settle((5, 25)) == 0
    assert (g.box[:, 0, 0] == 300).all() and (g.at[:15] == before[:15]).all() and (g.at[15:] == before[15:, ::-1]).all()
