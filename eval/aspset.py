"""ASPset-510 (CC0 1.0) test split: videos, cameras and reference joints. https://archive.org/details/aspset510"""
from __future__ import annotations

import json
import os
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from bullettime.hmr import Camera

warnings.filterwarnings("ignore", message="No analog data found in file.")
FPS = 50.0
NAMES = ["right_ankle", "right_knee", "right_hip", "right_wrist", "right_elbow", "right_shoulder", "left_ankle", "left_knee", "left_hip",
         "left_wrist", "left_elbow", "left_shoulder", "head_top", "head", "neck", "spine", "pelvis"]
LIMBS = ["left_shoulder", "right_shoulder", "left_elbow", "right_elbow", "left_wrist", "right_wrist",
         "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle"]
DEV, HELD_OUT = "1e28", "8a59"


def root() -> Path:
    d = Path(os.environ.get("ASPSET_DIR", Path(__file__).resolve().parent.parent / "data" / "ASPset-510"))
    if not (d / "test" / "videos").is_dir():
        raise SystemExit(f"ASPset-510 not found in {d}; set ASPSET_DIR (see eval/README.md)")
    return d


@dataclass
class Clip:
    subject: str
    number: str
    view: str

    @property
    def name(self) -> str:
        return f"{self.subject}-{self.number}-{self.view}"

    @property
    def video(self) -> Path:
        return root() / "test" / "videos" / self.subject / f"{self.name}.mkv"

    def calibration(self) -> tuple[np.ndarray, np.ndarray]:
        c = json.loads((root() / "test" / "cameras" / self.subject / f"{self.subject}-{self.view}.json").read_text())
        return np.array(c["intrinsic_matrix"]).reshape(3, 4)[:, :3], np.array(c["extrinsic_matrix"]).reshape(4, 4)

    def camera(self) -> Camera:
        K, _ = self.calibration()
        return Camera(K[0, 0], K[1, 1], K[0, 2], K[1, 2], 3840, 2160)

    def athlete(self) -> tuple[float, float]:
        """Centre of the dataset's person box in the first frame: says WHO is scored when a coach is in the picture too."""
        b = np.loadtxt(root() / "test" / "boxes" / self.subject / f"{self.name}.csv", delimiter=",", skiprows=1, max_rows=1)
        return float((b[0] + b[2]) / 2), float((b[1] + b[3]) / 2)

    def reference(self) -> np.ndarray:
        """(T, 17, 3) reference joints in this camera's axes, metres."""
        import c3d
        with open(root() / "test" / "joints_3d" / self.subject / f"{self.subject}-{self.number}.c3d", "rb") as f:
            X = np.array([p[:, :3] for _, p, _ in c3d.Reader(f).read_frames()], np.float64)
        _, E = self.calibration()
        return (X @ E[:3, :3].T + E[:3, 3]) / 1000.0


def clips() -> list[Clip]:
    return [Clip(*p.stem.split("-")) for p in sorted((root() / "test" / "videos").glob("*/*.mkv"))]
