"""Run detector + InstantHMR once over every test video and cache the per-frame output (both camera assumptions).

    python -m eval.infer --out cache [--shard 0/3]
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

from bullettime.hmr import BodyEstimator, Camera
from bullettime.video import frames, prefetch, probe

from .aspset import clips


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--shard", default="0/1")
    a = ap.parse_args()
    i, n = map(int, a.shard.split("/"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    todo = [c for c in clips()[i::n] if not (out / f"{c.name}.uncalibrated.npz").exists()]
    est = BodyEstimator()
    for c in todo:
        t = time.time()
        w, h, fps = probe(c.video)
        cal, unc = est.run(prefetch(frames(c.video)), fps, [c.camera(), Camera.guess(w, h)], person=c.athlete())
        cal.save(out / f"{c.name}.calibrated.npz")
        unc.save(out / f"{c.name}.uncalibrated.npz")
        print(f"{c.name}: {len(cal.box)} frames, person found in {cal.found.mean():.0%}, {time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    main()
