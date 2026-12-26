"""15 backflips, each shown at full speed and then slowed down, so the true factor is known. Can gravity find it?
Rules: PROTOCOL_FLIPS.md, written first.

    python -m eval.flips --video flips.mp4 --cache FOLDER --infer instanthmr         # then sam-3d-body; needs a GPU
    python -m eval.flips --cache FOLDER --write

The video is the one named in flips.json, at 1080p.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from bullettime.gravity import clock
from bullettime.hmr import BodyEstimator, Camera, Track
from bullettime.motion import clean
from bullettime.rig import Rig
from bullettime.video import frames, prefetch, probe

HERE = Path(__file__).resolve().parent
MODELS = ("sam-3d-body", "instanthmr")


def infer(video: Path, flips: list[dict], cache: Path, model: str) -> None:
    w, h, fps = probe(video)
    if model == "sam-3d-body":
        from bullettime.sam3dbody import Sam3dBody
    net = BodyEstimator() if model == "instanthmr" else Sam3dBody()
    cache.mkdir(parents=True, exist_ok=True)
    for f in flips:
        out, first = cache / f"{f['n']:02d}.{model}.npz", cache / f"{f['n']:02d}.instanthmr.npz"
        if out.exists():
            continue
        a, b = round(f["from"] * fps) + 2, round(f["to"] * fps)
        if model == "instanthmr":
            net.run(prefetch(frames(video, a, b)), fps, [Camera.guess(w, h)])[0].save(out)
        else:                                                                   # the same boxes for both models
            t = Track.load(first)
            net.track(prefetch(frames(video, a, a + len(t.box))), t.box, t.camera, t.fps, t.found).save(out)
        print(out.name, flush=True)


def summary(rows: list[dict], key: str) -> str:
    err = [abs(r[key] / r["true"] - 1) * 100 for r in rows if r[key]]
    return f"{len(err)} of {len(rows)} answers, median error {np.median(err):.1f} %, largest {max(err):.1f} %"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--video")
    ap.add_argument("--infer", choices=MODELS)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    cache, flips = Path(a.cache), json.loads((HERE / "flips.json").read_text(encoding="utf-8"))["flips"]
    if a.infer:
        return infer(Path(a.video), flips, cache, a.infer)
    rig, rows = Rig(threads=4), []
    before = {r["n"]: r for r in json.loads((HERE / "results_flips.json").read_text(encoding="utf-8"))} if (HERE / "results_flips.json").exists() else {}
    for f in flips:
        row = {"n": f["n"], "name": f["name"], "true": f["true"]}
        for m in MODELS:
            t = Track.load(cache / f"{f['n']:02d}.{m}.npz")
            k, jump = clock(t, clean(t, rig).normal)
            row[m] = round(k, 2) if jump else None
        rows.append(row | {k: v for k, v in before.get(f["n"], {}).items() if k.endswith("first clock")})
        print(row, flush=True)
    for m in MODELS:
        print(f"{m}: {summary(rows, m)}; without flip 15: {summary(rows[:14], m)}")
    if a.write:
        (HERE / "results_flips.json").write_text("[\n" + ",\n".join(json.dumps(r) for r in rows) + "\n]\n", encoding="utf-8")


if __name__ == "__main__":
    main()
