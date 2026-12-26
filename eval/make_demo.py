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

import cv2
import numpy as np

from bullettime.export import export_clip, write_rig
from bullettime.gravity import analyse, body13, clock
from bullettime.hmr import BodyEstimator, Camera, Track
from bullettime.kinematics import series
from bullettime.motion import Settings, clean
from bullettime.pair import apart, same_floor
from bullettime.rig import Rig
from bullettime.steady import steady
from bullettime.video import frames, prefetch, probe, write_h264

HERE = Path(__file__).resolve().parent
LABELS = {"instanthmr": "InstantHMR", "sam-3d-body": "SAM 3D Body", "nlf-l": "NLF"}


def sam(video, start: int, known: Track) -> Track:
    from bullettime.sam3dbody import Sam3dBody
    return Sam3dBody().track(prefetch(frames(video, start, start + len(known.box))), known.box, known.camera, known.fps, known.found)


def nlf(video, start: int, known: Track) -> np.ndarray:
    from .models import NLF
    net = NLF()
    return np.stack([net(im, box, known.camera) for im, box in zip(prefetch(frames(video, start, start + len(known.box))), known.box)]).astype(np.float32)


def tidy(c: dict, video, start: int, stop: int, out: Path) -> None:
    """The span without the channel's caption, then a few frames from elsewhere in the video that help to find the empty background.
    c["patch"]: {"box": [x0, y0, x1, y1]} is filled either from the same frame, "right" pixels further on, or with what was there at
    second "at"."""
    fps, p, still = probe(video)[2], c.get("patch"), None
    if p and "at" in p:
        still = next(frames(video, round(p["at"] * fps), round(p["at"] * fps) + 1))

    def clean_frame(im):
        if not p:
            return im
        x0, y0, x1, y1 = p["box"]
        new = (still[y0:y1, x0:x1] if still is not None else im[y0:y1, x0 + p["right"]:x1 + p["right"]]).astype(np.float32)
        soft = np.zeros((y1 - y0, x1 - x0), np.float32)
        e = 6
        soft[e if y0 else 0:-e if y1 < im.shape[0] else None, e if x0 else 0:-e if x1 < im.shape[1] else None] = 1
        soft = cv2.GaussianBlur(soft, (0, 0), e / 3, borderType=cv2.BORDER_REPLICATE)[..., None]
        im = im.copy()
        im[y0:y1, x0:x1] = im[y0:y1, x0:x1] * (1 - soft) + new * soft
        return im

    def everything():
        for im in prefetch(frames(video, start, stop)):
            yield clean_frame(im)
        a, b = (round(s * fps) for s in c.get("plate", (0, 0)))
        want = [i for i in np.linspace(a, b, 30).astype(int).tolist() if not start <= i < stop] if b > a else []
        for i, im in zip(range(a, b + 1), prefetch(frames(video, a, b + 1))):
            if i in want:
                yield clean_frame(im)
    write_h264(out, everything(), fps, crf=12)


def two(c: dict, folder: Path, cache: Path, body: str, rig: Rig, out: Path) -> dict:
    """Two people, each reconstructed alone and put on one floor (bullettime/pair.py). c["people"]: their names, and a pixel on each in the
    first frame. Shown as plain bodies: nobody asked them, so no views that the camera did not have are made of them."""
    video, (a, b), name = folder / c["file"], c["span"], c["name"]
    w, h, fps = probe(video)
    start, stop = round(a * fps), round(b * fps)
    motions, estimator = [], None
    for i, who in enumerate(c["people"]):
        files = {"instanthmr": cache / f"{name}.{i}.track.npz", "sam-3d-body": cache / f"{name}.{i}.sam.npz"}
        if not files["instanthmr"].exists():
            estimator = estimator or BodyEstimator()
            estimator.run(prefetch(frames(video, start, stop)), fps, [Camera.guess(w, h)], tuple(who["at"]))[0].save(files["instanthmr"])
        if not files["sam-3d-body"].exists() and "SAM3D_WEIGHTS" in os.environ:
            sam(video, start, Track.load(files["instanthmr"])).save(files["sam-3d-body"])
        motions.append(clean(Track.load(files[body]), rig, Settings(sigma_level_deg=0.02)))
    m, (guest, size) = motions[0], same_floor(*motions)
    if "plate" in c:                                                       # when both have left the place where they stand now
        still = cache / f"{name}.tidy.mp4"
        if not still.exists():
            tidy(c, video, start, stop, still)
        video, start, stop = still, 0, stop - start
    d, elbows = apart(m, guest), [series(x) for x in (m, guest)]
    line = lambda v, k=1: [round(float(x) * k, 2) for x in v]                                              # noqa: E731
    return export_clip(video, m, rig, out, name, c["title"], moment=round((c["moment"] - a) * fps), first_frame=start, clock=c["clock"],
                       video_width=c.get("width", 1920), crf=c.get("crf", 21), partner=(guest, size),
                       extra={"body": LABELS[body], "plain": True, "show": {"paint": False, "memory": False} | c.get("show", {}), "people": [p["name"].split()[-1] for p in c["people"]],
                              "note": "Plain bodies, each reconstructed alone, then put on one floor",
                              "charts": [{"key": "apart", "label": "Hips to hips", "unit": "m", "digits": 2, "min": 0, "one": True, "max": 2.5},
                                         {"key": "hands", "label": "Hand to hand", "unit": "cm", "digits": 0, "min": 0, "one": True, "max": 100},
                                         {"key": "hand_kmh", "label": "Hand speed", "unit": "km/h", "digits": 0}, {"key": "elbow", "label": "Right elbow", "unit": "°", "digits": 0, "min": 40, "max": 180}],
                              "planted": [[float(x < 0.15), 0] for x in d["hands"]],
                              "series": {"apart": line(d["hips"]), "hands": line(d["hands"], 100)}
                              | {f"{side}_{k}": line(e[f"right_{k}"]) for side, e in zip(("left", "right"), elbows) for k in ("hand_kmh", "elbow")},
                              "source": {k: c[k] for k in ("page", "licence", "credit")}})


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
    if "patch" in c or "plate" in c:
        still = cache / f"{name}.tidy.mp4"
        if not still.exists():
            tidy(c, video, start, stop, still)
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
    if "horizon" in c:
        x = (c["horizon"] - tracks[body].camera.cy) / tracks[body].camera.fy
        tracks = {k: t.with_horizon(c["horizon"]) for k, t in tracks.items()}
        rivals = {k: r - [0, x, 0] * r[:, 6:8, 2].mean(1)[:, None, None] for k, r in rivals.items()}
    track, estimator = tracks[body], None
    if "plate" in c:
        estimator = BodyEstimator()
    settings = Settings(sigma_level_deg=0.02) if c.get("level") else None
    motion, slower, jump = clean(track, rig, settings), 1.0, None
    if c["clock"] == "gravity":
        slower, jump = clock(track, motion.normal)
        track.fps *= slower
        motion = clean(track, rig, settings)
    return export_clip(video, motion, rig, out, name, c["title"], moment=moment, first_frame=start, slower=slower, clock=c["clock"], rivals=rivals,
                       gravity=analyse(track, motion, jump), video_width=c.get("width", 1920), crf=c.get("crf", 21),
                       extra={"body": LABELS[body], "show": c.get("show", {}), "source": {k: c[k] for k in ("page", "licence", "credit")}}, people=estimator and estimator.outline)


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
        info = (two if "people" in c else web)(c, Path(a.footage), Path(a.cache), a.body, rig, out)
        size = sum(f.stat().st_size for f in (out / c["name"]).iterdir()) / 1e6
        print(f"{c['name']}: {info['frames']} frames, moment {info['moment']}, {info['slower']}x slower, {len(info['flights'])} jumps, {size:.1f} MB", flush=True)
    (out / "index.json").write_text(json.dumps({"clips": [{"name": c["name"], "title": c["title"]} for c in clips if (out / c["name"] / "clip.json").exists()]}, indent=1))


if __name__ == "__main__":
    main()
