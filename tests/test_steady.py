"""The virtual tripod and the remembered colours, on pictures with a known answer."""
import cv2
import numpy as np
import pytest

from bullettime.paint import Paint
from bullettime.steady import camera_motion, stands_still, steady
from bullettime.video import frames, write_h264


def wall():
    rng = np.random.default_rng(1)
    im = np.full((900, 1600, 3), 128, np.uint8)
    for _ in range(500):
        x, y, r = rng.integers(0, 1600), rng.integers(0, 900), rng.integers(4, 30)
        cv2.circle(im, (int(x), int(y)), int(r), rng.integers(0, 255, 3).tolist(), -1)
    return im


def test_a_panning_camera_stands_still(tmp_path):
    W, T = wall(), 25
    shift = np.stack([100 + 4.0 * np.arange(T), 60 + 1.0 * np.arange(T)], 1)
    write_h264(tmp_path / "pan.mp4", [cv2.warpAffine(W, np.float32([[1, 0, -x], [0, 1, -y]]), (1280, 720)) for x, y in shift], 25, crf=12)
    p, matches = camera_motion(tmp_path / "pan.mp4", 0, T)
    assert matches > 100 and np.abs(p[:, 2:] - (shift - shift[0])).max() < 0.5
    s = steady(tmp_path / "pan.mp4", 0, T, tmp_path / "still.mp4")
    out = np.stack(list(frames(tmp_path / "still.mp4", 0, T))).astype(np.float32)
    middle = np.s_[:, 100:-100, 150:-150]
    assert s["travel"] == pytest.approx(96 / 1280, abs=0.01) and np.abs(out[middle] - out[middle][:1]).mean() < 4


def test_a_zoom_is_noticed(tmp_path):
    W, T = wall(), 25
    look = lambda k: cv2.warpAffine(W, np.float32([[k, 0, 640 - 800 * k], [0, k, 360 - 450 * k]]), (1280, 720))       # noqa: E731
    write_h264(tmp_path / "zoom.mp4", [look(1 + 0.1 * t / (T - 1)) for t in range(T)], 25, crf=12)
    s = stands_still(tmp_path / "zoom.mp4", 0, T)
    assert s["zoom"] == pytest.approx(0.10, abs=0.005)

    def person(t):                                                              # somebody walks through the picture of a camera on a tripod
        return cv2.rectangle(look(1), (200 + 20 * t, 200), (360 + 20 * t, 700), (30, 30, 30), -1)
    write_h264(tmp_path / "tripod.mp4", [person(t) for t in range(T)], 25, crf=12)
    s = stands_still(tmp_path / "tripod.mp4", 0, T)
    assert s["zoom"] < 0.002 and s["travel"] < 0.002


def test_nothing_to_hold_on_to(tmp_path):
    write_h264(tmp_path / "grey.mp4", [np.full((360, 640, 3), 128, np.uint8)] * 9, 25)
    with pytest.raises(SystemExit, match="too little"):
        camera_motion(tmp_path / "grey.mp4", 0, 9)
    assert stands_still(tmp_path / "grey.mp4", 0, 9) is None


def test_paint_forgets_the_wall():
    """A plate facing the camera is red; in half of the frames the mesh lies next to the athlete, on the white wall."""
    n = 12
    gx, gy = np.meshgrid(np.linspace(-0.5, 0.5, n), np.linspace(-0.5, 0.5, n))
    V = np.stack([gx.ravel(), gy.ravel(), np.full(n * n, 5.0)], 1)
    i = (np.arange(n - 1)[:, None] * n + np.arange(n - 1)).ravel()
    faces = np.concatenate([np.stack([i, i + 1, i + n], 1), np.stack([i + 1, i + n + 1, i + n], 1)])
    uv = V[:, :2] * 150 + 100
    white, red, solid = np.full((200, 200, 3), 240, np.uint8), np.zeros((200, 200, 3), np.uint8), np.full((200, 200), 2, np.uint8)
    red[..., 0] = 200
    p = Paint(faces)
    for t in range(10):
        p.add(red if t < 4 else white, V, uv, solid)
    c = p.result(plate=white)
    assert np.abs(c[:, :3].astype(int) - [200, 0, 0]).max() < 5 and c[:, 3].min() == 255


def test_a_number_on_the_back_stays_readable():
    """A striped shirt, seen in four frames and far too fine for one colour per vertex; in the other frames the mesh lies on the wall."""
    n = 12
    gx, gy = np.meshgrid(np.linspace(-0.5, 0.5, n), np.linspace(-0.5, 0.5, n))
    V = np.stack([gx.ravel(), gy.ravel(), np.full(n * n, 5.0)], 1)
    i = (np.arange(n - 1)[:, None] * n + np.arange(n - 1)).ravel()
    faces = np.concatenate([np.stack([i, i + 1, i + n], 1), np.stack([i + 1, i + n + 1, i + n], 1)])
    uv = V[:, :2] * 150 + 100
    wall, solid, shirt = np.full((200, 200, 3), 240, np.uint8), np.full((200, 200), 2, np.uint8), np.zeros((200, 200, 3), np.uint8)
    shirt[:, (np.arange(200) // 4) % 2 == 0] = [0, 0, 120]
    p = Paint(faces)
    for t in range(10):
        p.add(shirt if t < 4 else wall, V, uv, solid)
    sheet, where, weight = p.views(plate=wall)
    assert weight.sum(1).min() > 200                                             # every vertex has a picture
    best = where.reshape(len(V), -1, 2)[np.arange(len(V)), weight.argmax(1)] / 65535 * sheet.shape[1::-1]
    left, right = best[0], best[n - 1]                                           # along the top edge of the shirt, between the vertices too
    x = np.linspace(left[0] + 2, right[0] - 2, 100).astype(int)
    row = sheet[int(left[1]) + 5, x].astype(int)
    assert row[:, 0].max() < 10 and np.ptp(row[:, 2]) > 100                      # no wall, and the stripes are still there
