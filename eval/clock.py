"""Can gravity tell how much a video was slowed down? Every test video is real-time, so its frame rate is divided by 1, 4 and 8 and the
clock has to find that out from the picture alone. (The gravity clock was written after both athletes had been looked at: no held-out set.)

    python -m eval.clock --cache cache
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from bullettime.gravity import clock
from bullettime.hmr import Track

from .aspset import clips
from .run import subject_ground


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    out = {}
    ground = {s: subject_ground([c for c in clips() if c.subject == s]) for s in ("1e28", "8a59")}
    for slower in (1, 4, 8):
        found = {}
        for c in clips():
            track = Track.load(Path(a.cache) / f"{c.name}.calibrated.npz")
            track.fps /= slower
            up = c.calibration()[1][:3, :3] @ ground[c.subject]
            k, jump = clock(track, up / np.linalg.norm(up))
            if jump:
                found[c.name] = round(k, 2)
        v = np.array(list(found.values()))
        out[slower] = found
        print(f"slowed {slower}x: a jump to measure in {len(found)} of {len(clips())} videos" + (f"; measured median {np.median(v):.2f}x, from {v.min():.2f} to {v.max():.2f}" if len(v) else ""))
    if a.write:
        (Path(__file__).parent / "results_clock.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
