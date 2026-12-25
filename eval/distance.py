"""How far from the true place does each model put the athlete? Descriptive: added after both studies, no criterion.

    python -m eval.distance --models cache/models
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from .aspset import LIMBS, NAMES, clips


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True, help="output of eval.models")
    ap.add_argument("--compare", nargs="+", default=["instanthmr-medium-fit", "nlf-l"])
    a = ap.parse_args()
    for subject in ("1e28", "8a59"):
        off, away = {m: [] for m in a.compare}, []
        for c in (c for c in clips() if c.subject == subject):
            G = c.reference()[:, [NAMES.index(n) for n in LIMBS]].mean(1)
            away.append(np.median(G[:, 2]))
            for m in a.compare:
                P = np.load(Path(a.models) / f"{c.name}.{m}.npz")["joints"][:, :12].mean(1)
                n = min(len(P), len(G))
                off[m].append(np.linalg.norm(np.median(P[:n] - G[:n], axis=0)))
        first, second = (np.array(off[m]) for m in a.compare[:2])
        print(f"{subject}: {len(away)} videos, athlete {np.median(away):.1f} m away; " + ", ".join(f"{m} {np.median(v):.2f} m off [{min(v):.2f}, {max(v):.2f}]" for m, v in off.items())
              + f"; {a.compare[0]} closer in {(first < second).sum()} of {len(first)}")


if __name__ == "__main__":
    main()
