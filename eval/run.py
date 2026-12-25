"""Score every variant on the cached per-frame estimates. See PROTOCOL.md.

    python -m eval.run --cache cache --subject 1e28            # development
    python -m eval.run --cache cache --subject 8a59 --write    # held out: once, with frozen settings
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np

from bullettime.hmr import Track
from bullettime.motion import Settings, clean
from bullettime.rig import Rig

from .aspset import LIMBS, NAMES, clips
from .metrics import bootstrap, reference_ground, score

MHR_LIMBS = [5, 6, 7, 8, 62, 41, 9, 10, 11, 12, 13, 14]             # the same 12 joints in MHR70 order
VARIANTS = {
    "raw": dict(body=False, smooth=False, path=False),
    "body": dict(body=True, smooth=False, path=False),
    "smooth": dict(body=True, smooth=True, path=False),
    "full": dict(body=True, smooth=True, path=True),
}
_rig = None


def one(clip, cache: str, camera: str, settings: Settings, variants, normal) -> dict:
    global _rig
    _rig = _rig or Rig(threads=2)
    track = Track.load(Path(cache) / f"{clip.name}.{camera}.npz")
    G = clip.reference()[:, [NAMES.index(n) for n in LIMBS]]
    out = {}
    for v in variants:
        m = clean(track, _rig, settings, **VARIANTS[v])
        out[v] = score(m.joints[:, MHR_LIMBS], G, track.fps)
        if v == "full":
            n = clip.calibration()[1][:3, :3] @ normal
            out[v]["tilt_deg"] = float(np.degrees(np.arccos(np.clip(m.normal @ n / np.linalg.norm(n), -1, 1))))
    return out


def subject_ground(cs) -> np.ndarray:
    """Reference ground normal in the dataset's world axes, from all slow reference ankles of a subject."""
    slow = []
    for c in cs:
        _, E = c.calibration()
        X = (c.reference()[:, [0, 6]] - E[:3, 3] / 1000) @ E[:3, :3]
        v = np.linalg.norm(np.gradient(X, axis=0), axis=-1) * 50
        slow.append(X[v < 0.4])
    return reference_ground(np.concatenate(slow))


def evaluate(cache: str, subject: str, camera: str, settings: Settings | None = None, variants=tuple(VARIANTS), pool=None) -> dict:
    cs = [c for c in clips() if c.subject == subject and (Path(cache) / f"{c.name}.{camera}.npz").exists()]
    f = partial(one, cache=cache, camera=camera, settings=settings or Settings(), variants=variants, normal=subject_ground(cs))
    rows = list((pool.map if pool else map)(f, cs))
    return {c.name: r for c, r in zip(cs, rows)}


def summary(rows: dict) -> dict:
    out = {}
    for v in next(iter(rows.values())):
        keys = [k for k in next(iter(rows.values()))[v] if k != "frames"]
        out[v] = {k: {"mean": float(np.nanmean([r[v][k] for r in rows.values()])), "ci95": bootstrap([r[v][k] for r in rows.values()])} for k in keys}
    return out


def show(name: str, rows: dict) -> None:
    print(f"\n{name}: {len(rows)} videos, {sum(r['raw']['frames'] if 'raw' in r else 0 for r in rows.values())} frames")
    for v, s in summary(rows).items():
        print(f"  {v:7s}" + "  ".join(f"{k} {e['mean']:.1f} [{e['ci95'][0]:.1f}, {e['ci95'][1]:.1f}]" for k, e in s.items()))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--subject", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    with ProcessPoolExecutor(6) as pool:
        res = {cam: evaluate(a.cache, a.subject, cam, pool=pool) for cam in ("calibrated", "uncalibrated")}
    for cam, rows in res.items():
        show(f"{a.subject} {cam}", rows)
    if a.write:
        path = Path(__file__).parent / f"results_{a.subject}.json"
        rnd = lambda o: {k: rnd(v) for k, v in o.items()} if isinstance(o, dict) else ([round(x, 3) for x in o] if isinstance(o, (list, tuple)) else round(o, 3) if isinstance(o, float) else o)  # noqa: E731,E501
        path.write_text(json.dumps(rnd({cam: {"summary": summary(rows), "videos": rows} for cam, rows in res.items()}), indent=1))
        print("wrote", path)


if __name__ == "__main__":
    main()
