"""Build docs/data for the public demo: three free clips from the web, each with the raw output of three models next to it.

    python -m eval.make_demo --footage FOLDER --cache cache [--body sam-3d-body] [--only NAME]

FOLDER holds the files named in footage.json; that file says where each one comes from and under which licence. Set the variables of
bullettime/sam3dbody.py to add SAM 3D Body, and NLF_MODEL to add NLF.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np

from bullettime.export import export_clip, write_rig
from bullettime.gravity import analyse, body13, clock
from bullettime.hmr import BodyEstimator, Camera, Track
from bullettime.motion import clean
from bullettime.rig import Rig
from bullettime.steady import steady
from bullettime.video import frames, prefetch, probe

HERE = Path(__file__).resolve().parent
LABELS = {"instanthmr": "InstantHMR", "sam-3d-body": "SAM 3D Body", "nlf-l": "NLF"}


def sam(video, start: int, known: Track) -> Track:
    from bullettime.sam3dbody import Sam3dBody
    return Sam3dBody().track(prefetch(frames(video, start, start + len(known.box))), known.box, known.camera, known.fps, known.found)


def nlf(video, start: int, known: Track) -> np.ndarray:
    from .models import NLF
    net = NLF()
    return np.stack([net(im, box, known.camera) for im, box in zip(prefetch(frames(video, start, start + len(known.box))), known.box)]).astype(np.float32)


def web(c: dict, folder: Path, cache: Path, body: str, rig: Rig, out: Path) -> dict:
    video, (a, b), name = folder / c["file"], c["span"], c["name"]
    fps = probe(video)[2]
    start, stop = round(a * fps), round(b * fps)
    moment = round((c["moment"] - a) * fps) if "moment" in c else None
    if c.get("steady"):
        still = cache / f"{name}.steady.mp4"
        if not still.exists():
            print("  ", steady(video, start, stop, still))
        video, start, stop = still, 0, stop - start
    w, h, fps = probe(video)
    files = {"instanthmr": cache / f"{name}.track.npz", "sam-3d-body": cache / f"{name}.sam.npz", "nlf-l": cache / f"{name}.nlf.npy"}
    if not files["instanthmr"].exists():
        BodyEstimator().run(prefetch(frames(video, start, stop)), fps, [Camera.guess(w, h)])[0].save(files["instanthmr"])
    tracks = {"instanthmr": Track.load(files["instanthmr"])}
    if not files["sam-3d-body"].exists() and "SAM3D_WEIGHTS" in os.environ:
        sam(video, start, tracks["instanthmr"]).save(files["sam-3d-body"])
    if files["sam-3d-body"].exists():
        tracks["sam-3d-body"] = Track.load(files["sam-3d-body"])
    if not files["nlf-l"].exists() and "NLF_MODEL" in os.environ:
        np.save(files["nlf-l"], nlf(video, start, tracks["instanthmr"]))
    rivals = {LABELS[k]: body13(t.joints + t.trans[:, None]) for k, t in tracks.items()}
    if files["nlf-l"].exists():
        rivals[LABELS["nlf-l"]] = np.load(files["nlf-l"])
    track = tracks[body]
    motion, slower, jump = clean(track, rig), 1.0, None
    if c["clock"] == "gravity":
        slower, jump = clock(track, motion.normal)
        track.fps *= slower
        motion = clean(track, rig)
    return export_clip(video, motion, rig, out, name, c["title"], moment=moment, first_frame=start, slower=slower, clock=c["clock"], rivals=rivals,
                       gravity=analyse(track, motion, jump), video_width=c.get("width", 1920), crf=c.get("crf", 21),
                       extra={"body": LABELS[body], "source": {k: c[k] for k in ("page", "licence", "credit")}})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--footage", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--body", default="sam-3d-body", choices=("instanthmr", "sam-3d-body"), help="the model whose body the demo shows")
    ap.add_argument("--out", default=str(HERE.parent / "docs" / "data"))
    ap.add_argument("--only")
    a = ap.parse_args()
    out, rig = Path(a.out), Rig()
    out.mkdir(parents=True, exist_ok=True)
    write_rig(rig, out)
    clips = json.loads((HERE / "footage.json").read_text(encoding="utf-8"))
    for c in clips:
        if a.only and c["name"] != a.only:
            continue
        info = web(c, Path(a.footage), Path(a.cache), a.body, rig, out)
        size = sum(f.stat().st_size for f in (out / c["name"]).iterdir()) / 1e6
        print(f"{c['name']}: {info['frames']} frames, moment {info['moment']}, {info['slower']}x slower, {len(info['flights'])} jumps, {size:.1f} MB", flush=True)
    (out / "index.json").write_text(json.dumps({"clips": [{"name": c["name"], "title": c["title"]} for c in clips if (out / c["name"] / "clip.json").exists()]}, indent=1))


if __name__ == "__main__":
    main()
