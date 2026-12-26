"""python -m bullettime run my_video.mp4      reconstruct, then open the viewer
   python -m bullettime view                  open the viewer again"""
from __future__ import annotations

import argparse
import json
import shutil
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def pixel(text: str) -> tuple[float, float]:
    x, y = text.split(",")
    return float(x), float(y)


def viewer_folder(out: Path) -> Path:
    """A copy of the page next to the user's own data; docs/ stays the public demo."""
    out.mkdir(parents=True, exist_ok=True)
    for name in ("index.html", "app.js", "style.css"):
        shutil.copy2(ROOT / "docs" / name, out / name)
    shutil.copytree(ROOT / "docs" / "fonts", out / "fonts", dirs_exist_ok=True)
    return out


def run(a) -> None:
    from .export import export_clip, write_rig
    from .gravity import analyse, clock
    from .hmr import BodyEstimator, Camera
    from .kinematics import series
    from .motion import Settings, clean
    from .rig import Rig
    from .video import frames, prefetch, probe

    src = Path(a.video)
    name = "".join(c if c.isalnum() or c in "-_" else "-" for c in src.stem)
    title = a.title or src.stem.replace("_", " ").replace("-", " ").capitalize()
    w, h, fps = probe(src)
    camera = Camera.guess(w, h)
    if a.focal:
        camera = Camera(a.focal, a.focal, w / 2, h / 2, w, h)
    start, stop = (round(s * fps) for s in a.span) if a.span else (0, round(a.max_seconds * fps))
    if a.steady:
        from .steady import steady
        viewer_folder(Path(a.out))
        still = Path(a.out) / f"{name}.steady.mp4"
        s = steady(src, start, stop, still)
        print(f"  camera moved by {s['travel']:.0%} of the picture and is held still now; {s['kept']:.0%} of the width is left")
        src, start, stop = still, 0, stop - start
        if a.moment is not None:
            a.moment -= a.span[0] if a.span else 0
        w, h, fps = probe(src)
        camera = Camera(a.focal, a.focal, w / 2, h / 2, w, h) if a.focal else Camera.guess(w, h)
    else:
        from .steady import stands_still
        s = stands_still(src, start, stop)
        if s and s["zoom"] > 0.02:
            print(f"  WARNING: the camera zooms by {s['zoom']:.0%}. One camera cannot tell that from a person who comes closer, so the feet will slide. "
                  "Choose a --span without zoom")
        elif s and s["travel"] > 0.02:
            print(f"  WARNING: the camera moves by {s['travel']:.0%} of the picture; try --steady")
    print(f"{src.name}: {w}x{h}, {fps:.2f} fps, focal {camera.f:.0f} px ({'given' if a.focal else 'assumed'})")
    t = time.time()
    if a.model == "sam-3d-body":
        from .sam3dbody import Sam3dBodyEstimator
        estimator = Sam3dBodyEstimator()
    else:
        estimator = BodyEstimator(a.model, a.fit, a.device)
    track = estimator.run(prefetch(frames(src, start, stop)), fps, [camera], a.person)[0]
    if a.horizon:
        track = track.with_horizon(a.horizon)
    print(f"  {len(track.box)} frames, person found in {track.found.mean():.0%}, {time.time() - t:.0f} s")
    rig = Rig()
    settings = Settings(**({"cutoff_hz": a.cutoff} if a.cutoff else {}), **({"sigma_level_deg": 0.02} if a.level or a.horizon else {}))
    motion = clean(track, rig, settings)
    slower, jump = clock(track, motion.normal) if a.slower is None else (a.slower, None)
    if slower != 1:                                                       # solve again with the real time between two frames
        track.fps *= slower
        motion = clean(track, rig, settings)
        print(f"  slow motion: {slower:.1f} times slower than life" + (f", from the jump at {(start + jump[0]) / fps:.1f} s" if jump else " (given)"))
    out = viewer_folder(Path(a.out))
    data = out / "data"
    data.mkdir(exist_ok=True)
    write_rig(rig, data)
    moment = None if a.moment is None else min(max(round(a.moment * fps) - start, 0), len(track.box) - 1)
    # export reads the same frames again, counted from the start of the span
    info = export_clip(src, motion, rig, data, name, title, moment=moment, first_frame=start, gravity=analyse(track, motion, jump), slower=slower,
                       clock="gravity" if jump else "assumed" if a.slower is None else "known", people=getattr(estimator, "outline", None))
    for f in info["flights"]:
        print(f"  jump at {f['from'] / fps:.1f} s: {f['seconds']:.2f} s in the air" + ("" if jump else f", falling at {f['g']:.1f} m/s²"))
    index = data / "index.json"
    known = json.loads(index.read_text())["clips"] if index.exists() else []
    index.write_text(json.dumps({"clips": [{"name": name, "title": info["title"]}] + [c for c in known if c["name"] != name]}, indent=1))
    s = series(motion)
    print("  peak hand speed {:.0f} km/h, peak foot speed {:.0f} km/h, camera {:.2f} m above the ground".format(
        max(s["left_hand_kmh"].max(), s["right_hand_kmh"].max()), max(s["left_foot_kmh"].max(), s["right_foot_kmh"].max()), motion.height))
    if not a.no_view:
        view(a)


def view(a) -> None:
    from .serve import serve
    out = Path(a.out)
    if not (out / "index.html").exists():
        raise SystemExit(f"nothing in {out} yet; run `python -m bullettime run VIDEO` first")
    with serve(out, a.port) as url:
        print(f"viewer: {url}   (Ctrl+C to stop)")
        webbrowser.open(url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass


def main() -> None:
    ap = argparse.ArgumentParser(prog="bullettime", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run", help="video -> 3D -> viewer")
    r.add_argument("video")
    r.add_argument("--out", default="out")
    r.add_argument("--title")
    r.add_argument("--span", type=float, nargs=2, metavar=("FROM", "TO"), help="seconds of the video to use")
    r.add_argument("--max-seconds", type=float, default=10.0, help="without --span: how much to use")
    r.add_argument("--moment", type=float, help="second at which time freezes (default: the fastest hand or foot)")
    r.add_argument("--person", type=pixel, metavar="X,Y", help="a pixel on the athlete in the first frame, if several people are visible")
    r.add_argument("--focal", type=float, help="focal length in pixels, if you know it")
    r.add_argument("--steady", action="store_true", help="the camera pans or is hand-held: hold the picture still first")
    r.add_argument("--level", action="store_true", help="the camera is level: do not estimate how the ground is tilted (for a person who stays on one spot)")
    r.add_argument("--horizon", type=float, metavar="ROW", help="the camera is level and the horizon is at this row of pixels, not at half height (a cropped video)")
    r.add_argument("--slower", type=float, help="how many times slower than life the video runs (default: measured from a jump, if there is one)")
    r.add_argument("--cutoff", type=float, default=None, help="low-pass on joint rotations, Hz")
    r.add_argument("--model", default="medium", help="InstantHMR size: nano, tiny, small, medium, medium-commercial; or sam-3d-body (see bullettime/sam3dbody.py)")
    r.add_argument("--fit", type=int, default=2, choices=(0, 1, 2))
    r.add_argument("--device", default="cuda", choices=("cuda", "cpu", "coreml", "tensorrt"))
    r.add_argument("--no-view", action="store_true")
    v = sub.add_parser("view", help="open the last result")
    v.add_argument("--out", default="out")
    for p in (r, v):
        p.add_argument("--port", type=int, default=0)
    a = ap.parse_args()
    {"run": run, "view": view}[a.command](a)


if __name__ == "__main__":
    main()
