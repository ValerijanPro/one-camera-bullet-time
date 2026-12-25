"""Every compared model behind one interface: the same frames, the same person boxes, the same camera -> 13 joints in metres.

    python -m eval.models --cache cache --out cache/models [--shard 0/3] [--subject 1e28] [--models nlf-l,...]

NLF (Sárándi and Pons-Moll, NeurIPS 2024) is one TorchScript file for non-commercial research: set NLF_MODEL to its path
(release v0.3.2 of github.com/isarandi/nlf, nlf_l_multi). Its joints are those of its own SMPL output.
"""
from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

import numpy as np

from bullettime.hmr import Track, add_instanthmr_to_path, shift
from bullettime.video import frames, prefetch

from .aspset import LIMBS, clips

JOINTS = LIMBS + ["head"]
MHR = [5, 6, 7, 8, 62, 41, 9, 10, 11, 12, 13, 14]                    # LIMBS in MHR70 order; head = midpoint of the ears (3, 4)
SMPL = [16, 17, 18, 19, 20, 21, 1, 2, 4, 5, 7, 8, 15]                # JOINTS in SMPL order


def from_mhr(P: np.ndarray) -> np.ndarray:
    return np.concatenate([P[..., MHR, :], (P[..., 3:4, :] + P[..., 4:5, :]) / 2], -2)


class InstantHMR:
    def __init__(self, size: str, fit: int):
        add_instanthmr_to_path()
        from instanthmr.inference import InstantHMR as Net
        from instanthmr.models import resolve_model
        self.net = Net(resolve_model(size, fit), device="cuda", max_batch=1)
        self.net.warmup(1)

    def __call__(self, image, box, cam):
        dx, dy = int(round(cam.width / 2 - cam.cx)), int(round(cam.height / 2 - cam.cy))
        p = self.net.predict(shift(image, dx, dy) if dx or dy else image, [box + np.array([dx, dy, dx, dy], np.float32)], focal=cam.f)[0]
        return from_mhr(p.joints_3d_local + p.cam_trans)


class NLF:
    def __init__(self):
        import torch
        import torchvision  # noqa: F401  (the TorchScript file needs its operators)
        self.torch = torch
        self.net = torch.jit.load(os.environ["NLF_MODEL"]).cuda().eval()

    def __call__(self, image, box, cam):
        torch = self.torch
        # only the surroundings of the person go to the GPU; moving the principal point keeps the geometry exact
        w, h = box[2] - box[0], box[3] - box[1]
        m = 0.35 * max(w, h)
        x0, y0 = max(int(box[0] - m), 0), max(int(box[1] - m), 0)
        x1, y1 = min(int(box[2] + m), cam.width), min(int(box[3] + m), cam.height)
        K = torch.tensor([[[cam.fx, 0, cam.cx - x0], [0, cam.fy, cam.cy - y0], [0, 0, 1]]], dtype=torch.float32, device="cuda")
        crop = torch.from_numpy(np.ascontiguousarray(image[y0:y1, x0:x1])).cuda().permute(2, 0, 1)[None]
        with torch.inference_mode(), torch.device("cuda"):
            b = torch.tensor([[box[0] - x0, box[1] - y0, w, h]], dtype=torch.float32)
            p = self.net.estimate_smpl_batched(crop, [b], intrinsic_matrix=K)
        return p["joints3d"][0][0].cpu().numpy()[SMPL] / 1000


MODELS = {
    "instanthmr-medium-fit": lambda: InstantHMR("medium", 2),
    "instanthmr-medium": lambda: InstantHMR("medium", 0),
    "instanthmr-small": lambda: InstantHMR("small", 0),
    "instanthmr-nano": lambda: InstantHMR("nano", 0),
    "nlf-l": NLF,
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True, help="output of eval.infer: gives the person boxes")
    ap.add_argument("--out", required=True)
    ap.add_argument("--subject", default="")
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--models", default=",".join(MODELS))
    a = ap.parse_args()
    i, n = map(int, a.shard.split("/"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    nets = {m: MODELS[m]() for m in a.models.split(",")}
    for c in [c for c in clips() if c.subject.startswith(a.subject)][i::n]:
        todo = [m for m in nets if not (out / f"{c.name}.{m}.npz").exists()]
        if not todo:
            continue
        t, cam = time.time(), c.camera()
        boxes = Track.load(Path(a.cache) / f"{c.name}.calibrated.npz").box
        P = {m: [] for m in todo}
        for image, box in zip(prefetch(frames(c.video)), boxes):
            for m in todo:
                P[m].append(nets[m](image, box, cam))
        for m in todo:
            np.savez_compressed(out / f"{c.name}.{m}.npz", joints=np.stack(P[m]).astype(np.float32))
        print(f"{c.name}: {len(boxes)} frames, {time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    main()
