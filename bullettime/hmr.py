"""Per-frame body estimation: RF-DETR finds people, InstantHMR turns the main one into MHR body parameters.

InstantHMR is not a pip package, so it is used from a clone: set INSTANTHMR_DIR, or let scripts/setup.py clone it into
third_party/. Everything runs on this machine; no frame leaves it.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")


def add_instanthmr_to_path() -> Path:
    d = Path(os.environ.get("INSTANTHMR_DIR", ROOT / "third_party" / "InstantHMR"))
    if not (d / "instanthmr").is_dir():
        raise SystemExit(f"InstantHMR not found in {d}. Run `python scripts/setup.py` or set INSTANTHMR_DIR.")
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))
    return d


@dataclass
class Camera:
    """Pinhole camera in pixels."""
    fx: float
    fy: float
    cx: float
    cy: float
    width: int
    height: int

    @classmethod
    def guess(cls, width: int, height: int) -> "Camera":
        """InstantHMR's fallback for an unknown camera: 1.05 x the image diagonal (about 50 degrees across on 16:9)."""
        f = 1.05 * float(np.hypot(width, height))
        return cls(f, f, width / 2, height / 2, width, height)

    @property
    def f(self) -> float:
        return (self.fx + self.fy) / 2

    def rays(self, uv: np.ndarray) -> np.ndarray:
        """Pixels -> directions with z = 1."""
        return np.stack([(uv[..., 0] - self.cx) / self.fx, (uv[..., 1] - self.cy) / self.fy, np.ones(uv.shape[:-1])], -1)

    def project(self, X: np.ndarray) -> np.ndarray:
        return np.stack([X[..., 0] / X[..., 2] * self.fx + self.cx, X[..., 1] / X[..., 2] * self.fy + self.cy], -1)


@dataclass
class Track:
    """One person over a clip, frame by frame. Camera axes: x right, y down, z forward; metres and pixels."""
    fps: float
    camera: Camera
    box: np.ndarray            # (T, 4)
    mhr: np.ndarray            # (T, 204) MHR model parameters: 136 pose + 68 bone scales
    shape: np.ndarray          # (T, 45) MHR identity coefficients
    trans: np.ndarray          # (T, 3) body-to-camera translation
    joints: np.ndarray         # (T, 70, 3) body-centred keypoints
    joints_2d: np.ndarray      # (T, 70, 2) keypoints the network sees in the image
    found: np.ndarray          # (T,) bool
    extra: dict = field(default_factory=dict)

    def save(self, path: str | Path) -> None:
        c = self.camera
        np.savez_compressed(path, fps=self.fps, camera=[c.fx, c.fy, c.cx, c.cy, c.width, c.height], box=self.box, mhr=self.mhr,
                            shape=self.shape, trans=self.trans, joints=self.joints, joints_2d=self.joints_2d, found=self.found)

    def with_horizon(self, row: float) -> "Track":
        """The same track for a level camera whose horizon is at this row of the picture. In a video that was cropped, or filmed with the
        camera tilted a little, it is not at half height. The body stays on the same pixels; where it stands in 3D is corrected."""
        c, trans = self.camera, self.trans.copy()
        trans[:, 1] -= (row - c.cy) / c.fy * trans[:, 2]
        return replace(self, camera=replace(c, cy=float(row)), trans=trans)

    @classmethod
    def load(cls, path: str | Path) -> "Track":
        z = np.load(path)
        c = z["camera"]
        return cls(float(z["fps"]), Camera(*c[:4], int(c[4]), int(c[5])), z["box"], z["mhr"], z["shape"], z["trans"], z["joints"],
                   z["joints_2d"], z["found"])


def _iou(a, b) -> float:
    w = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    i = w * h
    return i / max((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i, 1e-9)


def pick_person(boxes: np.ndarray, previous: np.ndarray | None, point: tuple[float, float] | None = None) -> int | None:
    """The person we already follow (best overlap); at the start, the one nearest to `point`, else the tallest."""
    if len(boxes) == 0:
        return None
    if previous is None and point is not None:
        centre = (boxes[:, :2] + boxes[:, 2:]) / 2
        return int(np.argmin(np.linalg.norm(centre - np.asarray(point), axis=1)))
    if previous is not None:
        overlap = [_iou(b, previous) for b in boxes]
        if max(overlap) > 0.2:
            return int(np.argmax(overlap))
    return int(np.argmax(boxes[:, 3] - boxes[:, 1]))


class BodyEstimator:
    """Detector + InstantHMR. `cameras` may hold several camera hypotheses for the same video; each gives its own Track."""

    def __init__(self, model: str = "medium", fit: int = 2, device: str = "cuda", detector: str = "medium"):
        add_instanthmr_to_path()
        from instanthmr.detector import PersonDetector
        from instanthmr.inference import InstantHMR
        from instanthmr.models import resolve_model
        self.hmr = InstantHMR(resolve_model(model, fit), device=device, max_batch=1)
        self.detector = PersonDetector(detector, 0.4, 8)
        self.hmr.warmup(1)

    def run(self, frames, fps: float, cameras: list[Camera], person: tuple[float, float] | None = None) -> list[Track]:
        """`person`: a pixel on the athlete in the first frame, needed when several people are in the picture."""
        rows = [[] for _ in cameras]
        boxes_out, found, previous = [], [], None
        for image in frames:                                   # RGB uint8
            boxes, _ = self.detector(image)
            boxes = np.asarray(boxes, np.float32).reshape(-1, 4)
            k = pick_person(boxes, previous, person)
            found.append(k is not None)
            box = boxes[k] if k is not None else previous
            if box is None:
                raise SystemExit("no person in the first frame; start later in the video with --span FROM TO")
            previous = box
            boxes_out.append(box)
            for cam, out in zip(cameras, rows):
                # InstantHMR assumes the principal point is the image centre: shift the picture so that it is
                dx, dy = int(round(cam.width / 2 - cam.cx)), int(round(cam.height / 2 - cam.cy))
                shifted = shift(image, dx, dy) if dx or dy else image
                p = self.hmr.predict(shifted, [box + np.array([dx, dy, dx, dy], np.float32)], focal=cam.f)[0]
                out.append((p.mhr_params, p.shape_params, p.cam_trans, p.joints_3d_local, p.joints_2d - np.array([dx, dy])))
        tracks = []
        for cam, out in zip(cameras, rows):
            m, s, t, j, j2 = (np.stack(a).astype(np.float32) for a in zip(*out))
            tracks.append(Track(fps, cam, np.stack(boxes_out), m, s, t, j, j2, np.array(found)))
        return tracks

    def outline(self, image: np.ndarray, camera: Camera) -> np.ndarray:
        """uint8 mask of everybody in one frame, from their bodies."""
        centred = replace(camera, cx=image.shape[1] / 2, cy=image.shape[0] / 2)          # what the network assumes, whatever the horizon is
        from .export import silhouette
        from .rig import Rig
        self.rig = getattr(self, "rig", None) or Rig()
        mask = np.zeros(image.shape[:2], np.uint8)
        for box in np.asarray(self.detector(image)[0], np.float32).reshape(-1, 4):
            p = self.hmr.predict(image, [box], focal=centred.f)[0]
            V = self.rig(p.mhr_params[None], p.shape_params, vertices=True)["vertices"][0] + p.cam_trans
            mask |= silhouette(centred.project(V), self.rig.faces, mask.shape)
        return mask


def shift(image: np.ndarray, dx: int, dy: int) -> np.ndarray:
    out = np.zeros_like(image)
    h, w = image.shape[:2]
    out[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = image[max(-dy, 0):h + min(-dy, 0), max(-dx, 0):w + min(-dx, 0)]
    return out
