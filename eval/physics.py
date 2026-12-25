"""Does physics pick the same winner as a three-camera reference? See PROTOCOL_PHYSICS.md.

    python -m eval.physics --models cache/models --subject 1e28            # development
    python -m eval.physics --models cache/models --subject 8a59 --write    # held out: once, with everything frozen
"""
from __future__ import annotations

import argparse
import json
from itertools import combinations
from pathlib import Path

import numpy as np

from bullettime.physics import ANKLES, BONES, G, fall, flights, slide, steady_depth, still_in_picture, stretch

from .aspset import FPS, LIMBS, NAMES, clips
from .metrics import procrustes
from .run import subject_ground

LAWS = ("stretch", "slide", "fall")


def judge(P: dict[str, np.ndarray], camera, up: np.ndarray, fps: float) -> tuple[dict, list]:
    """Scores without a reference. P: model -> (T, 13, 3)."""
    consensus = np.median(np.stack(list(P.values())), 0)
    uv = camera.project(consensus[:, ANKLES])
    head = camera.project(consensus[:, 12])
    tall = np.median(np.linalg.norm(uv.mean(1) - head, axis=-1)) * 1.1
    still = np.stack([still_in_picture(uv[:, i], tall, fps) for i in range(2)], 1)
    air = flights(steady_depth(consensus, fps), up, fps)
    out = {}
    for m, X in P.items():
        g = [fall(steady_depth(X, fps), up, fps, s) for s in air]
        out[m] = {"stretch": stretch(X), "slide": slide(X, still, fps),
                  "fall": float(abs(np.median([a for a, _ in g]) / G - 1) * 100) if g else float("nan"), "g": [a for a, _ in g]}
    return out, air


def verdict(scores: dict, laws=LAWS) -> dict[str, float]:
    """Mean rank over the laws that this video can show; lower is better."""
    names, ranks = list(scores), []
    for law in laws:
        v = np.array([scores[m][law] for m in names])
        if np.isfinite(v).all():
            ranks.append((v[:, None] > v[None]).sum(1) + 0.5 * ((v[:, None] == v[None]).sum(1) - 1))
    return dict(zip(names, np.mean(ranks, 0).tolist()))


def errors(X: np.ndarray, R: np.ndarray) -> dict[str, float]:
    n = min(len(X), len(R))
    d = X[:n, :12].astype(np.float64) - R[:n]
    return {"motion_mm": float(np.linalg.norm(d - np.median(d, (0, 1)), axis=-1).mean() * 1000),
            "pose_mm": float(np.linalg.norm(procrustes(X[:n, :12].astype(np.float64), R[:n]) - R[:n], axis=-1).mean() * 1000)}


def agreement(rows: dict, by, error: str) -> np.ndarray:
    """Per video: the share of model pairs in which the lower `by` belongs to the lower error."""
    out = []
    for r in rows.values():
        s, e = by(r), {m: v[error] for m, v in r["errors"].items()}
        hit = [0.5 if s[a] == s[b] else float((s[a] < s[b]) == (e[a] < e[b])) for a, b in combinations(e, 2) if np.isfinite(s[a]) and np.isfinite(s[b])]
        out.append(np.mean(hit) if hit else np.nan)
    return np.array(out)


def size(X: np.ndarray, R: np.ndarray) -> float:
    """How big the model thinks the person is, relative to the reference: ratio of the summed limb lengths."""
    n = min(len(X), len(R))
    total = lambda P: sum(np.median(np.linalg.norm(P[:n, a] - P[:n, b], axis=-1)) for a, b in BONES)           # noqa: E731
    return float(total(X) / total(R))


def interval(x: np.ndarray, reps: int = 10000) -> list[float]:
    x = x[np.isfinite(x)]
    return np.percentile(np.random.default_rng(0).choice(x, (reps, len(x))).mean(1), [2.5, 97.5]).tolist() if len(x) else [float("nan")] * 2


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True, help="output of eval.models")
    ap.add_argument("--subject", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    folder = Path(a.models)
    cs = [c for c in clips() if c.subject == a.subject]
    names = sorted({p.name.split(".")[1] for p in folder.glob(f"{a.subject}-*.npz")})
    cs = [c for c in cs if all((folder / f"{c.name}.{m}.npz").exists() for m in names)]
    ground, rows = subject_ground(cs), {}
    for c in cs:
        P = {m: np.load(folder / f"{c.name}.{m}.npz")["joints"].astype(np.float64) for m in names}
        up = c.calibration()[1][:3, :3] @ ground
        up /= np.linalg.norm(up)
        R13 = c.reference()[:, [NAMES.index(n) for n in LIMBS + ["head"]]]
        R = R13[:, :12]
        scores, air = judge(P, c.camera(), up, FPS)
        rows[c.name] = {"scores": scores, "flights": air, "errors": {m: errors(X, R) | {"size": size(X, R)} for m, X in P.items()},
                        "reference_g": [fall(R13, up, FPS, s)[0] for s in air]}
    print(f"{a.subject}: {len(cs)} videos, {sum(len(r['flights']) for r in rows.values())} flights in {sum(bool(r['flights']) for r in rows.values())} videos")
    table = {m: {k: float(np.nanmean([r[g][m][k] for r in rows.values()])) for g, k in
                 (("scores", "stretch"), ("scores", "slide"), ("scores", "fall"), ("errors", "motion_mm"), ("errors", "pose_mm"))} for m in names}
    for m, t in table.items():
        print(f"  {m:22s}" + "  ".join(f"{k} {v:6.1f}" for k, v in t.items()))
    ref = np.concatenate([r["reference_g"] for r in rows.values()])
    gravity = {"reference": {"median_g": float(np.median(ref)), "iqr": np.percentile(ref, [25, 75]).tolist()}}
    for m in names:
        g = np.concatenate([r["scores"][m]["g"] for r in rows.values()])
        gravity[m] = {"median_g": float(np.median(g)), "iqr": np.percentile(g, [25, 75]).tolist(), "off_reference": float(np.median(np.abs(g - ref))),
                      "size": float(np.median([r["errors"][m]["size"] for r in rows.values()]))}
    for m, t in gravity.items():
        print(f"  {m:22s} g = {t['median_g']:5.2f}  IQR [{t['iqr'][0]:.1f}, {t['iqr'][1]:.1f}]" + (f"  off the reference by {t['off_reference']:.1f}  body size x{t['size']:.3f}" if "size" in t else ""))
    tests = {}
    for label, by in [("verdict", lambda r: verdict(r["scores"]))] + [(law, lambda r, law=law: {m: s[law] for m, s in r["scores"].items()}) for law in LAWS]:
        for e in ("motion_mm", "pose_mm"):
            x = agreement(rows, by, e)
            tests[f"{label} vs {e}"] = {"agreement": float(np.nanmean(x)), "ci95": interval(x), "videos": int(np.isfinite(x).sum())}
            print(f"  {label:8s} vs {e:10s} agrees {np.nanmean(x):.0%}  [{interval(x)[0]:.0%}, {interval(x)[1]:.0%}]  ({np.isfinite(x).sum()} videos)")
    if a.write:
        rnd = lambda o: {k: rnd(v) for k, v in o.items()} if isinstance(o, dict) else [rnd(v) for v in o] if isinstance(o, (list, tuple)) else round(float(o), 3) if isinstance(o, (float, np.floating)) else int(o) if isinstance(o, np.integer) else o  # noqa: E731,E501
        path = Path(__file__).parent / f"results_physics_{a.subject}.json"
        path.write_text(json.dumps(rnd({"models": table, "gravity": gravity, "tests": tests, "videos": rows}), indent=1))
        print("wrote", path)


if __name__ == "__main__":
    main()
