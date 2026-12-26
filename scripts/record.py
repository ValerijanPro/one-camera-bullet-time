"""Record the viewer's automatic sequence, frame-exact, for the README.

    python scripts/record.py docs/media/hero.webp --clip hiphop --size 1440x810 --scale 1080 --fps 40 --bare
    python scripts/record.py dance.mp4       --clip hiphop --size 1920x1080 --fps 60
"""
from __future__ import annotations

import argparse
import io
import subprocess
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shot import page  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--clip", required=True)
ap.add_argument("--size", default="960x540")
ap.add_argument("--fps", type=float, default=25)
ap.add_argument("--span", type=float, nargs=2, help="seconds of the sequence")
ap.add_argument("--quality", type=int, default=62)
ap.add_argument("--scale", help="shrink to this width after rendering, which also smooths edges")
ap.add_argument("--set", default="", help="e.g. ghosts=0,reference=1")
ap.add_argument("--bare", action="store_true", help="without the measurement panel")
a = ap.parse_args()
w, h = map(int, a.size.split("x"))
out = Path(a.out)
out.parent.mkdir(parents=True, exist_ok=True)
shrink = (int(a.scale), round(int(a.scale) * h / w / 2) * 2) if a.scale else (w, h)
stills, ff = [], None
if out.suffix == ".mp4":
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(a.fps), "-i", "-",
                           "-vf", f"scale={shrink[0]}:{shrink[1]}:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p",
                           "-movflags", "+faststart", "-map_metadata", "-1", a.out], stdin=subprocess.PIPE)
with page((w, h), f"record=1&clip={a.clip}", bare=a.bare) as pg:
    for kv in filter(None, a.set.split(",")):
        k, v = kv.split("=")
        pg.evaluate(f"bt.show.{k} = {'true' if v == '1' else 'false'}")
    t, end = a.span or (0, pg.evaluate("bt.total()"))
    n = 0
    while t < end:
        pg.evaluate(f"bt.frame({t})")
        shot = pg.screenshot(type="jpeg", quality=95)
        if ff:
            ff.stdin.write(shot)
        else:
            stills.append(Image.open(io.BytesIO(shot)).resize(shrink, Image.LANCZOS))
        t += 1 / a.fps
        n += 1
    print(a.out, n, "frames", pg.errors[:5])
if ff:
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg failed")
else:                                                                      # every frame whole: partial frames leave stale blocks behind
    stills[0].save(out, save_all=True, append_images=stills[1:], duration=round(1000 / a.fps), loop=0, quality=a.quality, method=4, kmin=0, kmax=1)
print(f"{Path(a.out).stat().st_size / 1e6:.1f} MB")
