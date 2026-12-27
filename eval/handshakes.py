"""38 handshakes, one stage, one camera. The palms of two people who shake hands touch; how far apart are they in 3D?
Rules: PROTOCOL_HANDSHAKES.md, written first.

    python -m eval.handshakes --clips CLIPS --cache FOLDER --infer boxes             # who is where; fine without a GPU
    python -m eval.handshakes --clips CLIPS --cache FOLDER --infer sam-3d-body       # and instanthmr; needs a GPU
    python -m eval.handshakes --cache FOLDER --write

CLIPS holds 00.mp4 to 37.mp4, cut from the video named in greetings.json at 1080p, 30 fps, from 1 s before "from" to 1 s after "to":
ffmpeg -ss FROM-1 -t TO-FROM+2 -i g20.mp4 -an -crf 12 00.mp4
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from bullettime.hmr import BodyEstimator, Camera, Track, _iou, add_instanthmr_to_path
from bullettime.motion import Settings, clean
from bullettime.pair import HIPS, apart, palm, same_floor
from bullettime.rig import Rig
from bullettime.video import frames, prefetch, probe

HERE = Path(__file__).resolve().parent
STEP, NEAR, CLOSE_GAP = 2, 0.15, 0.5                                            # every 2nd frame; metres in the picture; seconds
SHOULDERS, LEVEL = [5, 6], Settings(sigma_level_deg=0.02)


# ---------------------------------------------------------------- inference
def edges(im: np.ndarray) -> np.ndarray:
    g = cv2.GaussianBlur(cv2.cvtColor(cv2.resize(im, (240, 135), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY).astype(np.float32), (3, 3), 0)
    e = np.sqrt(np.hypot(cv2.Sobel(g, 5, 1, 0), cv2.Sobel(g, 5, 0, 1)))[:80]
    return ((e - e.mean()) / (e.std() + 1e-6)).ravel()


def two_people(images, detector) -> tuple[np.ndarray, np.ndarray]:
    """boxes (T, 2, 4) of host and guest, nan where not seen, and the number of the shot. The host stands on the right when a shot begins."""
    boxes, shots, before, last, shot = [], [], None, None, 0
    for im in images:
        e = edges(im)
        if last is not None and float(e @ last) / len(e) < 0.45:
            shot, before = shot + 1, None
        last = e
        b = np.asarray(detector(im)[0], np.float32).reshape(-1, 4)
        b = b[(b[:, 3] - b[:, 1]) > 0.35 * im.shape[0]]
        x, now = (b[:, 0] + b[:, 2]) / 2, np.full((2, 4), np.nan, np.float32)
        if len(b) and before is None:
            order = np.argsort(-x)[:2]
            now[:len(order)] = b[order]
        elif len(b):
            free = list(range(len(b)))
            for who in (0, 1):
                if free and np.isfinite(before[who, 0]):
                    overlap = [_iou(b[j], before[who]) for j in free]
                    if max(overlap) > 0.2:
                        now[who] = b[free.pop(int(np.argmax(overlap)))]
            for who in (1, 0):                                                 # somebody walks into the picture
                if free and np.isnan(before[who, 0]) and np.isnan(now[who, 0]):
                    now[who] = b[free.pop(int(np.argmin([abs(x[j] - np.nanmean(now[1 - who, [0, 2]])) if np.isfinite(now[1 - who, 0]) else 0 for j in free])))]
        before = now if before is None else np.where(np.isfinite(now), now, before)
        boxes.append(now)
        shots.append(shot)
    return np.array(boxes), np.array(shots)


def infer(clips: Path, greetings: list[dict], cache: Path, model: str, only: list[int] | None) -> None:
    w, h, fps = probe(clips / "00.mp4")
    cam, estimator, net = Camera.guess(w, h), None, None
    todo = [k for k in only or range(len(greetings)) if not (cache / model / f"{k:02d}.npz").exists()]
    (cache / model).mkdir(parents=True, exist_ok=True)
    some = lambda k: (im for i, im in enumerate(prefetch(frames(clips / f"{k:02d}.mp4"))) if i % STEP == 0)      # noqa: E731
    if model == "boxes":
        add_instanthmr_to_path()
        from instanthmr.detector import PersonDetector
        detector = PersonDetector("medium", 0.4, 8)
        for k in todo:
            boxes, shot = two_people(some(k), detector)
            np.savez_compressed(cache / "boxes" / f"{k:02d}.npz", box=boxes, shot=shot)
            print("boxes", k, greetings[k]["name"], len(boxes), "frames", flush=True)
        return
    for k in todo:
        z = np.load(cache / "boxes" / f"{k:02d}.npz")
        boxes, shot, index, parts, held = z["box"], z["shot"], [], [], []
        if model == "sam-3d-body" and net is None:
            from bullettime.sam3dbody import Sam3dBody
            net = Sam3dBody()
        elif model == "instanthmr":
            estimator = estimator or BodyEstimator()

        def flush():
            if held and net:
                parts.append(net.many([x[0] for x in held], np.stack([x[1] for x in held]), cam))
            elif held:
                r = [estimator.hmr.predict(im, [box], focal=cam.f)[0] for im, box in held]
                parts.append({n: np.stack([getattr(x, f) for x in r]) for n, f in
                              dict(mhr="mhr_params", shape="shape_params", trans="cam_trans", joints="joints_3d_local", joints_2d="joints_2d").items()})
            held.clear()
        for t, im in enumerate(some(k)):
            for who in np.flatnonzero(np.isfinite(boxes[t, :, 0])):
                index.append((t, who))
                held.append((im, boxes[t, who]))
            if len(held) >= 16:
                flush()
        flush()
        np.savez_compressed(cache / model / f"{k:02d}.npz", idx=np.array(index), box=boxes, shot=shot, fps=fps / STEP, cam=[cam.fx, cam.fy, cam.cx, cam.cy, w, h],
                            **{n: np.concatenate([p[n] for p in parts]).astype(np.float32) for n in parts[0]})
        print(model, k, greetings[k]["name"], len(boxes), "frames", flush=True)


# ---------------------------------------------------------------- measuring
class Greeting:
    def __init__(self, path: Path):
        z = np.load(path)
        self.fps, self.box, self.shot, c = float(z["fps"]), z["box"], z["shot"], z["cam"]
        self.cam, self.z = Camera(*c[:4], int(c[4]), int(c[5])), {k: z[k] for k in ("mhr", "shape", "trans", "joints", "joints_2d")}
        self.at = np.full((len(self.shot), 2), -1)
        self.at[tuple(z["idx"].T)] = np.arange(len(z["idx"]))
        self.both = (self.at >= 0).all(1)
        self.wide = self.both & ((self.box[..., 3] - self.box[..., 1]) < 0.62 * self.cam.height).all(1)

    def get(self, key: str, t, who: int) -> np.ndarray:
        return self.z[key][self.at[t, who]]

    def grip(self) -> tuple[int, int] | None:
        """First and last+1 frame of the longest stretch in which the two right hands are together in the picture."""
        T, d = len(self.shot), np.full(len(self.shot), np.inf)
        t = np.flatnonzero(self.both)
        host, uv = self.get("joints", t, 0), self.get("joints_2d", t, 0)
        length = lambda P: sum(np.linalg.norm(P[:, a, :2] - P[:, b, :2], axis=-1) for a, b in ((5, 6), (5, 9), (6, 10)))              # noqa: E731
        d[t] = np.linalg.norm(palm(uv) - palm(self.get("joints_2d", t, 1)), axis=-1) * length(host) / length(uv)
        d = np.array([np.median(d[max(0, i - 2):i + 3]) for i in range(T)])
        near = np.r_[False, d < NEAR, False]
        on, off = np.flatnonzero(np.diff(near.astype(int)) == 1), np.flatnonzero(np.diff(near.astype(int)) == -1)
        if not len(on):
            return None
        joined = [[on[0], off[0]]]
        for a, b in zip(on[1:], off[1:]):
            if a - joined[-1][1] < CLOSE_GAP * self.fps:
                joined[-1][1] = b
            else:
                joined.append([a, b])
        return tuple(int(x) for x in max(joined, key=lambda s: s[1] - s[0]))

    def settle(self, grip: tuple[int, int]) -> int:
        """The host stands on the right while the hands are together. In a hug the two boxes can change owner; put that right. Returns how often."""
        x, n = self.box[..., [0, 2]].mean(-1), 0
        edge = np.flatnonzero(np.diff(np.r_[-1, np.where(self.both, self.shot, -1), -1]))
        for s, e in zip(edge[:-1], edge[1:]):
            t = np.arange(max(s, grip[0]), min(e, grip[1]))
            if self.both[s] and len(t) and np.mean(x[t, 0] < x[t, 1]) > 0.5:
                self.box[s:e], self.at[s:e], n = self.box[s:e, ::-1].copy(), self.at[s:e, ::-1].copy(), n + 1
        return n

    def track(self, t: np.ndarray, who: int) -> Track:
        return Track(self.fps, self.cam, self.box[t, who], *(self.get(k, t, who) for k in ("mhr", "shape", "trans", "joints", "joints_2d")), np.ones(len(t), bool))

    def wide_shots(self, a: int, b: int):
        """Runs of frames of the wide shot, at least a second long, that overlap the grip [a, b)."""
        edge = np.flatnonzero(np.diff(np.r_[-1, np.where(self.wide, self.shot, -1), -1]))
        for s, e in zip(edge[:-1], edge[1:]):
            if self.wide[s] and e - s >= max(16, self.fps) and min(e, b) - max(s, a) >= 3:
                yield np.arange(s, e)


def stature(rig: Rig, motion) -> float:
    """Height of the body in its rest pose with this person's shape and bone lengths, metres."""
    p = np.zeros((1, 204), np.float32)
    p[0, 130:] = np.median(motion.mhr[:, 130:], 0)
    y = rig(p, motion.shape, vertices=True)["vertices"][0, :, 1]
    return float(np.ptp(y))


def measure(g: Greeting, rig: Rig, grip: tuple[int, int]) -> dict:
    alone, floor, hips, host, scale = [], [], [], [], []
    for t in g.wide_shots(*grip):
        use = (t >= grip[0]) & (t < grip[1])
        gap = palm(g.get("joints", t, 1) + g.get("trans", t, 1)[:, None]) - palm(g.get("joints", t, 0) + g.get("trans", t, 0)[:, None])
        alone.append(gap[use])
        a, b = (clean(g.track(t, who), rig, LEVEL) for who in (0, 1))
        host.append(stature(rig, a))
        b, k = same_floor(a, b)
        floor.append((palm(b.joints) - palm(a.joints))[use])
        hips.append(apart(a, b)["hips"][use])
        scale.append(k)
    if not alone:
        return {}
    split = lambda x: {"gap": np.linalg.norm(x, axis=1), "across": np.linalg.norm(x[:, :2], axis=1), "depth": np.abs(x[:, 2])}       # noqa: E731
    out = {f"{name}_{k}": round(float(np.median(v)) * 100, 1) for name, x in (("alone", alone), ("floor", floor)) for k, v in split(np.concatenate(x)).items()}
    return out | {"frames": int(sum(map(len, alone))), "hips_m": round(float(np.median(np.concatenate(hips))), 3), "host_m": [round(x, 3) for x in host],
                  "guest_scale": [round(x, 3) for x in scale]}


def answers(rows: list[dict], eye: dict) -> dict:
    """The three questions of the protocol."""
    out, good = {}, lambda v: round(float(np.median(v)), 1)                     # noqa: E731
    for m in ("sam-3d-body", "instanthmr"):
        have = [r[m] for r in rows if r.get(m)]
        if have:
            out[m] = {"greetings": len(have)} | {k: good([h[k] for h in have]) for k in have[0] if k.startswith(("alone", "floor"))}
            out[m] |= {"smaller_in": sum(h["floor_gap"] < h["alone_gap"] for h in have), "half": bool(out[m]["floor_gap"] <= out[m]["alone_gap"] / 2)}
            host = np.array([np.median(h["host_m"]) for h in have])
            out[m] |= {"host_m": [round(float(x), 3) for x in (np.median(host), *np.percentile(host, [5, 95]))]}
    off = [abs(r[k] - eye[str(r["n"])][i]) for r in rows if str(r["n"]) in eye and "start" in r for i, k in enumerate(("start", "end")) if isinstance(eye[str(r["n"])][i], (int, float))]
    if off:
        out["grip"] = {"compared": len(off), "median_error_s": round(float(np.median(off)), 2), "within_0.2_s": int(sum(o <= 0.2 for o in off)),
                       "largest_error_s": round(float(max(off)), 2), "met": bool(np.median(off) <= 0.2)}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--clips")
    ap.add_argument("--infer", choices=("boxes", "sam-3d-body", "instanthmr"))
    ap.add_argument("--only", type=int, nargs="*")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    cache, plan = Path(a.cache), json.loads((HERE / "greetings.json").read_text(encoding="utf-8"))
    if a.infer:
        return infer(Path(a.clips), plan["greetings"], cache, a.infer, a.only)
    rig, out = Rig(threads=4), []
    for k, g in enumerate(plan["greetings"]):
        if a.only is not None and k not in a.only or not (cache / "sam-3d-body" / f"{k:02d}.npz").exists():
            continue
        row, grip = {"n": k, "name": g["name"], "for": g["for"]}, None
        for model in ("sam-3d-body", "instanthmr"):
            path = cache / model / f"{k:02d}.npz"
            if not path.exists():
                continue
            G = Greeting(path)
            if model == "sam-3d-body":
                grip = G.grip()
                if grip and G.settle(grip):
                    grip = G.grip()
                if grip:
                    row |= {"start": round(grip[0] / G.fps, 2), "end": round(grip[1] / G.fps, 2), "seconds": round((grip[1] - grip[0]) / G.fps, 1)}
            if grip:
                G.settle(grip)
                row[model] = measure(G, rig, grip)
        out.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    found = answers(out, plan["read_by_eye"]["values"])
    print(json.dumps(found, indent=1))
    if a.write:
        ok = found.get("grip", {}).get("met", False)
        if not ok:                                                              # the rule: no durations if they do not agree with the eye
            print("the grip's length is not published")
        text = json.dumps({"answers": found, "durations_published": ok}, ensure_ascii=False)[:-1] + ', "greetings": [\n' + ",\n".join(json.dumps(r, ensure_ascii=False) for r in out) + "\n]}\n"
        (HERE / "results_handshakes.json").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
