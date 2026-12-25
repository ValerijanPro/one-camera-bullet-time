"""Score a model that was added after the held-out athlete had been scored, without touching those results. See README.md.

    python -m eval.added --cache cache --added cache/sam --name sam-3d-body --subject 8a59 [--write]

The frozen five models still decide which foot stands still and when somebody is in the air, exactly as in eval.physics. The new model is
then measured on the same feet and the same jumps, so its row can stand next to theirs. It has no part in any criterion.
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np

from bullettime.hmr import Track
from bullettime.motion import clean
from bullettime.physics import ANKLES, fall, flights, slide, steady_depth, still_in_picture, stretch
from bullettime.rig import Rig

from .aspset import FPS, LIMBS, NAMES, clips
from .metrics import score
from .physics import errors, interval, judge, size
from .run import MHR_LIMBS, subject_ground

FROZEN = ("instanthmr-medium-fit", "instanthmr-medium", "instanthmr-nano", "instanthmr-small", "nlf-l")
SHOWN = ("instanthmr-medium-fit", "nlf-l")
_rig = None


def one(c, cache: str, added: str, name: str, ground) -> tuple[str, dict]:
    global _rig
    _rig = _rig or Rig(threads=2)
    load = lambda folder, m: np.load(Path(folder) / f"{c.name}.{m}.npz")["joints"].astype(np.float64)                     # noqa: E731
    P, X = {m: load(Path(cache) / "models", m) for m in FROZEN}, load(Path(added) / "models", name)
    up = c.calibration()[1][:3, :3] @ ground
    up /= np.linalg.norm(up)
    R13 = c.reference()[:, [NAMES.index(n) for n in LIMBS + ["head"]]]
    R = R13[:, :12]
    scores, air = judge(P, c.camera(), up, FPS)
    consensus = np.median(np.stack(list(P.values())), 0)                                   # the same lines as in judge()
    uv, head = c.camera().project(consensus[:, ANKLES]), c.camera().project(consensus[:, 12])
    tall = np.median(np.linalg.norm(uv.mean(1) - head, axis=-1)) * 1.1
    still = np.stack([still_in_picture(uv[:, i], tall, FPS) for i in range(2)], 1)
    assert air == flights(steady_depth(consensus, FPS), up, FPS)
    P, out = {**{m: P[m] for m in SHOWN}, name: X}, {}
    n = min(len(X), len(R))
    for m, Y in P.items():
        out[m] = {"stretch": stretch(Y), "slide": slide(Y, still, FPS), "g": [fall(steady_depth(Y, FPS), up, FPS, s)[0] for s in air],
                  "size": size(Y, R), "off_m": float(np.linalg.norm(np.median(Y[:n, :12].mean(1) - R[:n].mean(1), axis=0)))} | errors(Y, R)
    for m in SHOWN:
        assert abs(out[m]["slide"] - scores[m]["slide"]) < 1e-9 or np.isnan(out[m]["slide"])
    G = c.reference()[:, [NAMES.index(n) for n in LIMBS]]
    for label, folder in (("instanthmr-medium-fit", cache), (name, added)):                # and with this project on top of each
        track = Track.load(Path(folder) / f"{c.name}.calibrated.npz")
        out[label + " + this project"] = score(clean(track, _rig).joints[:, MHR_LIMBS], G, track.fps)
        out[label]["raw"] = score(clean(track, _rig, body=False, smooth=False, path=False).joints[:, MHR_LIMBS], G, track.fps)
    return c.name, out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--added", required=True)
    ap.add_argument("--name", default="sam-3d-body")
    ap.add_argument("--subject", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    cs = [c for c in clips() if c.subject == a.subject]
    ground = subject_ground(cs)
    cs = [c for c in cs if (Path(a.added) / f"{c.name}.calibrated.npz").exists()]
    with ProcessPoolExecutor(5) as pool:
        rows = dict(pool.map(partial(one, cache=a.cache, added=a.added, name=a.name, ground=ground), cs))
    print(f"{a.subject}: {len(rows)} videos")
    col = lambda m, k: np.array([r[m][k] for r in rows.values()], float)                                                   # noqa: E731
    table = {}
    for m in (*SHOWN, a.name):
        g = np.concatenate([r[m]["g"] for r in rows.values()])
        table[m] = {k: float(np.nanmean(col(m, k))) for k in ("pose_mm", "slide", "stretch", "motion_mm")} | {
            "size": float(np.median(col(m, "size"))), "off_m": float(np.median(col(m, "off_m"))), "median_g": float(np.median(g)) if len(g) else None, "jumps": len(g)}
        print(f"  {m:24s}", {k: round(v, 3) if v is not None else None for k, v in table[m].items()})
    pairs = {}
    for m in SHOWN:
        for k in ("pose_mm", "slide", "stretch", "motion_mm", "off_m"):
            d = col(a.name, k) - col(m, k)
            pairs[f"{a.name} - {m}: {k}"] = {"mean": float(np.nanmean(d)), "ci95": interval(d), "lower_in": int((d < 0).sum()), "of": int(np.isfinite(d).sum())}
            print(f"  {a.name} - {m}: {k:10s} {np.nanmean(d):8.2f} [{interval(d)[0]:.2f}, {interval(d)[1]:.2f}]  lower in {(d < 0).sum()} of {np.isfinite(d).sum()}")
    ours = {}
    for m in ("instanthmr-medium-fit", a.name):
        for label, get in ((m, lambda r, m=m: r[m]["raw"]), (m + " + this project", lambda r, m=m: r[m + " + this project"])):
            s = [get(r) for r in rows.values()]
            ours[label] = {k: float(np.nanmean([x[k] for x in s])) for k in s[0] if k != "frames"}
            print(f"  {label:40s}", {k: round(v, 1) for k, v in ours[label].items()})
    if a.write:
        rnd = lambda o: {k: rnd(v) for k, v in o.items()} if isinstance(o, dict) else [rnd(v) for v in o] if isinstance(o, (list, tuple)) else round(float(o), 3) if isinstance(o, (float, np.floating)) else o  # noqa: E731,E501
        path = Path(__file__).parent / f"results_added_{a.subject}.json"
        path.write_text(json.dumps(rnd({"models": table, "pairs": pairs, "with_this_project": ours, "videos": rows}), indent=1))
        print("wrote", path)


if __name__ == "__main__":
    main()
