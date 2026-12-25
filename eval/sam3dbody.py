"""SAM 3D Body on the same videos, boxes and cameras as the other models. What it needs: see bullettime/sam3dbody.py.

    python -m eval.sam3dbody --cache cache --out cache/sam [--subject 1e28] [--every 1]

Writes tracks that eval.run reads (--cache cache/sam) and, in OUT/models, the 13 joints that eval.physics and eval.distance read.
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np

from bullettime.hmr import Track
from bullettime.sam3dbody import Sam3dBody
from bullettime.video import frames, prefetch

from .aspset import clips
from .models import from_mhr


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True, help="output of eval.infer: gives the person boxes")
    ap.add_argument("--out", required=True)
    ap.add_argument("--subject", default="")
    ap.add_argument("--batch", type=int, default=16)
    a = ap.parse_args()
    out = Path(a.out)
    (out / "models").mkdir(parents=True, exist_ok=True)
    net = Sam3dBody()
    for c in (c for c in clips() if c.subject.startswith(a.subject)):
        path = out / f"{c.name}.calibrated.npz"
        if path.exists():
            continue
        t, known = time.time(), Track.load(Path(a.cache) / f"{c.name}.calibrated.npz")
        track = net.track(prefetch(frames(c.video)), known.box, c.camera(), known.fps, known.found, a.batch)
        np.savez_compressed(out / "models" / f"{c.name}.sam-3d-body.npz", joints=from_mhr(track.joints + track.trans[:, None]).astype(np.float32))
        track.save(path)
        print(f"{c.name}: {len(track.box)} frames, {time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    main()
