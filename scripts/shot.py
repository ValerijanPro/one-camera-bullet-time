"""Screenshots of the viewer in headless Chrome, frame-exact (the page's ?record mode).

    python scripts/shot.py OUT.png --clip NAME --t 3.2          # second 3.2 of the automatic sequence
    python scripts/shot.py OUT.png --clip NAME --free 60,0.8,0.2  # frame, azimuth, elevation (radians)
"""
from __future__ import annotations

import argparse
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bullettime.serve import serve  # noqa: E402

DOCS = Path(__file__).resolve().parent.parent / "docs"


@contextmanager
def page(size=(1280, 720), url_query="record=1", bare=False):
    from playwright.sync_api import sync_playwright
    with serve(DOCS) as base, sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", args=["--use-angle=d3d11", "--ignore-gpu-blocklist", "--enable-gpu",
                                                          "--disable-accelerated-video-decode"])          # on a full GPU it returns black blocks
        pg = b.new_page(viewport={"width": size[0], "height": size[1]})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append(m.text) if m.type in ("error", "warning") else None)
        pg.goto(f"{base}/index.html?{url_query}")
        try:
            pg.wait_for_function("window.ready === true", timeout=30000)
        except Exception:
            print("\n".join(errors[:12]))
            raise
        if bare:
            pg.evaluate("document.body.classList.add('bare')")
        pg.errors = errors
        yield pg
        b.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--clip", required=True)
    ap.add_argument("--t", type=float, nargs="*", default=[])
    ap.add_argument("--free", nargs="*", default=[])
    ap.add_argument("--size", default="1280x720")
    ap.add_argument("--set", default="", help="e.g. ghosts=0,reference=1")
    a = ap.parse_args()
    w, h = map(int, a.size.split("x"))
    with page((w, h), f"record=1&clip={a.clip}") as pg:
        for kv in filter(None, a.set.split(",")):
            k, v = kv.split("=")
            pg.evaluate(f"bt.show.{k} = {'true' if v == '1' else 'false'}")
        stem = Path(a.out)
        for i, t in enumerate(a.t):
            pg.evaluate(f"bt.frame({t})")
            pg.screenshot(path=str(stem.with_stem(f"{stem.stem}_t{i}")))
        for i, f in enumerate(a.free):
            pg.evaluate(f"bt.free({f})")
            pg.screenshot(path=str(stem.with_stem(f"{stem.stem}_f{i}")))
        print("total", pg.evaluate("bt.total()"), "| messages:", pg.errors[:8])
