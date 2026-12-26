"""Pack one clip for the browser viewer: a cropped video, the empty background, and the motion of 127 bones.

    <out>/rig.bin           faces, skinning weights          (once)
    <out>/<clip>/clip.json  camera, ground, layout of the binary, measurements
    <out>/<clip>/clip.bin   rest mesh, bones per frame, joints, reference joints
    <out>/<clip>/video.mp4, plate.jpg, views.jpg, poster.jpg
"""
from __future__ import annotations

import json
import warnings
from pathlib import Path

import cv2
import numpy as np

from .kinematics import series
from .motion import Motion
from .paint import Paint
from .rig import CM_TO_CAM, Rig
from .video import frames, sample_outside, write_h264

ASPECT = 16 / 9
SKELETON = [(69, 5), (69, 6), (5, 7), (7, 62), (6, 8), (8, 41), (5, 9), (6, 10), (9, 10), (9, 11), (11, 13), (13, 15), (13, 17), (17, 15),
            (10, 12), (12, 14), (14, 18), (14, 20), (20, 18), (0, 69)]


class Pack:
    """Named int16 / uint arrays in one file; the JSON says where each one starts."""

    def __init__(self):
        self.layout, self.blobs, self.size = {}, [], 0

    def add(self, name: str, a: np.ndarray, scale: float | None = None):
        if scale is None and a.dtype.kind == "f":
            scale = float(np.abs(a).max() / 32000) or 1.0
        if scale is not None:
            a = np.round(a / scale).astype("<i2")
        pad = -self.size % 4
        self.blobs.append(b"\0" * pad + a.tobytes())
        self.layout[name] = {"offset": self.size + pad, "shape": list(a.shape), "type": a.dtype.name} | ({"scale": scale} if scale else {})
        self.size += pad + a.nbytes

    def write(self, path: Path):
        path.write_bytes(b"".join(self.blobs))


def write_rig(rig: Rig, out: Path) -> None:
    p = Pack()
    p.add("faces", rig.faces.astype("<u2"))
    p.add("joint", rig.skin_joint)
    w = np.round(rig.skin_weight * 255).astype(np.int32)
    w[np.arange(len(w)), w.argmax(1)] += 255 - w.sum(1)
    p.add("weight", w.astype(np.uint8))
    p.write(out / "rig.bin")
    (out / "rig.json").write_text(json.dumps(p.layout))


def crop_window(m: Motion, verts_2d_min: np.ndarray, verts_2d_max: np.ndarray, margin: float = 0.22) -> tuple[int, int, int, int]:
    """A fixed 16:9 window around the whole action, inside the frame."""
    c = m.camera
    lo, hi = verts_2d_min.min(0), verts_2d_max.max(0)
    body = np.median(verts_2d_max[:, 1] - verts_2d_min[:, 1])
    lo, hi = lo - margin * body, hi + margin * body
    w, h = hi - lo
    w = max(w, h * ASPECT); h = w / ASPECT
    w, h = min(w, c.width), min(h, c.height)
    x = np.clip((lo[0] + hi[0] - w) / 2, 0, c.width - w)
    y = np.clip((lo[1] + hi[1] - h) / 2, 0, c.height - h)
    return int(x) // 2 * 2, int(y) // 2 * 2, int(w) // 2 * 2, int(h) // 2 * 2


def silhouette(points: np.ndarray, triangles: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """The body's outline, filled. One triangle at a time: drawn together, front and back cancel out (even-odd rule)."""
    mask = np.zeros(size, np.uint8)
    for t in np.round(points).astype(np.int32)[triangles]:
        cv2.fillConvexPoly(mask, t, 1)
    return mask


def background(images: list[np.ndarray], masks: list[np.ndarray], others: list[np.ndarray] = (), away: list[np.ndarray] | None = None) -> np.ndarray:
    """The scene without the athlete: per-pixel median over the frames in which the pixel is not covered. `others`: frames from the
    rest of the video; they help when the athlete hardly moves, and are skipped if the camera moved. `away`: who covers what in those."""
    stack, covered = list(images), list(masks)
    first = np.median(np.stack(stack)[::2], axis=0)
    for im, cover in zip(others, away or [np.zeros(im.shape[:2], bool) for im in others]):
        a, b = im[::4, ::4].astype(np.float32), first[::4, ::4]
        gain = np.median(b, (0, 1)) / np.maximum(np.median(a, (0, 1)), 1)        # clouds, exposure
        if np.median(np.abs(a * gain - b)) < 4:
            stack.append(np.clip(im * gain, 0, 255).astype(np.uint8))
            covered.append(cover)
    stack, covered = np.stack(stack), np.stack(covered)

    def median(covered):
        plate, spread = np.empty(stack.shape[1:], np.float32), np.empty(stack.shape[1:3], np.float32)
        with np.errstate(all="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            for y in range(0, stack.shape[1], 64):
                part = stack[:, y:y + 64].astype(np.float32)
                part[covered[:, y:y + 64]] = np.nan
                plate[y:y + 64] = np.nanmedian(part, axis=0)
                spread[y:y + 64] = np.nanmedian(np.abs(part - plate[y:y + 64]).max(-1), axis=0)
        return plate, spread

    # second round: hair, clothes and shadows that the body mask missed. Leaves in the wind differ all the time, so they stay.
    plate, spread = median(covered)
    limit = np.maximum(28, 4 * np.nan_to_num(spread))
    odd = np.stack([cv2.dilate((np.abs(im - np.nan_to_num(plate)).max(-1) > limit).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0 for im in stack])
    again, _ = median(covered | odd)
    plate = np.where(np.isnan(again), plate, again)
    hole = np.isnan(plate[..., 0]).astype(np.uint8)
    plate = np.nan_to_num(plate).astype(np.uint8)
    if hole.any():
        plate = cv2.inpaint(plate, cv2.dilate(hole, np.ones((5, 5), np.uint8)), 7, cv2.INPAINT_TELEA)
    return plate


def export_clip(video: str | Path, m: Motion, rig: Rig, out: Path, name: str, title: str, *, moment: int | None = None, start: int = 0,
                stop: int | None = None, first_frame: int = 0, video_width: int = 1920, crf: int = 21, reference: np.ndarray | None = None, gravity: dict | None = None,
                rivals: dict[str, np.ndarray] | None = None, slower: float = 1.0, clock: str = "known", extra: dict | None = None, people=None,
                partner: tuple[Motion, float] | None = None) -> dict:
    """start, stop: part of the motion to export; first_frame: where the motion itself starts in the video. slower: how many times
    slower than life the video runs (m.fps is the real rate). gravity: from gravity.analyse(). clock: known,
    gravity, assumed or unknown (then no speeds are shown). rivals: other models' (T, 13, 3) joints. people: hmr.BodyEstimator.outline,
    to find the athlete in the frames before and after the clip as well; without it they only help where the athlete was elsewhere.
    partner: a second person and how much larger the model's body has to be, from pair.same_floor()."""
    play = m.fps / slower
    stop = stop or len(m.mhr)
    T = stop - start
    d = out / name
    d.mkdir(parents=True, exist_ok=True)
    shape = m.shape if m.shape.ndim == 1 else np.median(m.shape, 0)
    posed = rig(m.mhr[start:stop], shape, vertices=True)
    V = posed["vertices"] + m.trans[start:stop, None]
    bodies = [(m, V, m.camera.project(V))]
    if partner:
        m2, size = partner
        shape2 = m2.shape if m2.shape.ndim == 1 else np.median(m2.shape, 0)
        posed2 = rig(m2.mhr[start:stop], shape2, vertices=True)
        V2 = posed2["vertices"] * size + m2.trans[start:stop, None]
        bodies.append((m2, V2, m2.camera.project(V2)))
    uv = np.concatenate([b[2] for b in bodies], 1)
    x, y, w, h = crop_window(m, uv.min(1), uv.max(1))
    video_width = min(video_width, max(w, 1280)) // 2 * 2                 # no point in inventing pixels
    vw, vh = video_width, round(video_width / w * h / 2) * 2

    # the solver's plane runs through joint markers on the feet; the ground that one sees is where the soles touch it
    ground = float(m.height) if np.isfinite(m.height) else 0.0
    stands = m.planted[start:stop].max((1, 2)) > 0.5
    if stands.any():
        ground += float(np.median((-(V[stands] @ m.normal) - ground).max(1)))

    speeds = series(m)
    if moment is None:                                                    # the fastest instant of any hand or foot
        fast = np.max([speeds[k][start:stop] for k in speeds if k.endswith("kmh")], axis=0)
        moment = start + int(np.argmax(fast))
    kept, masks, paint = {}, {}, Paint(rig.faces)
    keys = set(np.linspace(0, T - 1, min(T, 72)).astype(int).tolist())
    crop = lambda im: cv2.resize(im[y:y + h, x:x + w], (vw, vh), interpolation=cv2.INTER_AREA if vw < w else cv2.INTER_CUBIC)   # noqa: E731
    scale = np.array([vw / w, vh / h])
    grow = max(3, int(0.05 * np.median(np.ptp(uv[..., 1], axis=1)) * scale[1]))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1, 2 * grow + 1))
    shrink = np.ones((2 * (grow // 6) + 1,) * 2, np.uint8)
    save = lambda n, im, q: cv2.imwrite(str(d / n), cv2.cvtColor(im, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, q])   # noqa: E731

    def look():
        """The clip frame by frame, on its way to the encoder: a long 4K clip does not fit in memory."""
        for t, im in enumerate(frames(video, first_frame + start, first_frame + stop)):
            im = crop(im)
            if t in keys:
                pts = (bodies[0][2][t] - [x, y]) * scale
                mask = silhouette(pts, rig.faces, (vh, vw))
                masks[t] = cv2.dilate(mask, kernel) > 0
                if not partner:
                    solid = (mask > 0).astype(np.uint8)
                    paint.add(im, V[t], pts, solid + cv2.erode(solid, shrink))
                else:                                                     # two people in each other's way: plain bodies, no colours
                    masks[t] |= cv2.dilate(silhouette((bodies[1][2][t] - [x, y]) * scale, rig.faces, (vh, vw)), kernel) > 0
                kept[t] = im
            if t == moment - start:
                save("poster.jpg", cv2.resize(im, (480, round(480 * vh / vw))), 80)
            yield im
    write_h264(d / "video.mp4", look(), play, crf=crf)
    half = lambda im: cv2.resize(im, (vw // 2, vh // 2), interpolation=cv2.INTER_AREA)                       # noqa: E731
    others, away = [], []
    for im in sample_outside(video, first_frame + start, first_frame + stop):
        others.append(half(crop(im)))
        if people:
            away.append(half(cv2.dilate(crop(people(im, m.camera)), kernel)) > 0)
    plate = background([half(kept[i]) for i in masks], [half(k.astype(np.uint8)) > 0 for k in masks.values()], others, away or None)
    plate = cv2.resize(plate, (vw, vh), interpolation=cv2.INTER_CUBIC)
    save("plate.jpg", plate, 82)

    p = Pack()
    bones = posed["bones"]                                               # t in cm, y up; the clip translation goes in as well
    t_cam = bones[..., :3] * CM_TO_CAM + m.trans[start:stop, None]
    p.add("rest", rig.rest(shape) * 0.01)
    p.add("bone_t", t_cam - t_cam.mean((0, 1)))
    p.add("bone_q", bones[..., 3:7], 1 / 32000)
    p.add("bone_s", bones[..., 7])
    p.add("joints", m.joints[start:stop])
    if not partner:
        p.add("paint", paint.result(plate))
        sheet, where, weight = paint.views(plate)
        save("views.jpg", sheet, 86)
        p.add("view_uv", where)
        p.add("view_w", weight)
    if reference is not None:
        p.add("reference", reference[start:stop].astype(np.float32))
    if gravity:
        p.add("com", gravity["com"][start:stop])
    if partner:
        bones = posed2["bones"]
        p.add("b_rest", rig.rest(shape2) * 0.01 * size)
        p.add("b_bone_t", bones[..., :3] * CM_TO_CAM * size + m2.trans[start:stop, None] - t_cam.mean((0, 1)))
        p.add("b_bone_q", bones[..., 3:7], 1 / 32000)
        p.add("b_bone_s", bones[..., 7])
        p.add("b_joints", m2.joints[start:stop])
    if rivals:
        p.add("rivals", np.stack([r[start:stop] for r in rivals.values()], 1).astype(np.float32))      # (T, models, 13, 3)
    p.write(d / "clip.bin")

    c = m.camera
    info = {
        "name": name, "title": title, "fps": play, "slower": round(slower, 2), "clock": clock, "frames": T, "moment": moment - start,
        "camera": {"fx": c.fx, "fy": c.fy, "cx": c.cx - x, "cy": c.cy - y, "width": w, "height": h},
        "video": {"width": vw, "height": vh},
        "bone_centre": t_cam.mean((0, 1)).tolist(),
        "ground": {"normal": m.normal.tolist(), "height": ground},
        "planted": [[round(float(v), 2) for v in f] for f in m.planted[start:stop].max(-1)],
        "series": {k: [round(float(v), 1) for v in s[start:stop]] for k, s in speeds.items()},
        "skeleton": SKELETON, "layout": p.layout, "rivals": list(rivals or {}),
        "flights": [f | {"from": f["from"] - start, "to": f["to"] - start} for f in (gravity or {}).get("flights", []) if f["from"] >= start and f["to"] <= stop],
    } | (extra or {})
    (d / "clip.json").write_text(json.dumps(info, separators=(",", ":")))
    return info
