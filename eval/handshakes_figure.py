"""docs/media/handshakes-light.svg and -dark.svg from results_handshakes.json: one row per greeting.

    python -m eval.handshakes_figure
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
THEMES = {"light": dict(ink="#1f2328", soft="#59636e", line="#d1d9e0", face="#ffffff", a="#c2570c", b="#1f6fd1", band="#1f6fd1"),
          "dark": dict(ink="#f0f6fc", soft="#9198a1", line="#3d444d", face="#0d1117", a="#e8873a", b="#5aa2f5", band="#5aa2f5")}
ROW, TOP, LEFT, W1, GAP, W2 = 19, 74, 330, 340, 40, 180


def figure(rows: list[dict], c: dict, durations: bool) -> str:
    m = "sam-3d-body"
    rows = sorted((r for r in rows if r.get(m)), key=lambda r: -r[m]["alone_gap"])
    far = np.ceil(max(max(r[m]["alone_gap"], r[m]["floor_gap"]) for r in rows) / 20) * 20
    x = lambda v: LEFT + W1 * v / far                                                               # noqa: E731
    width, bottom = LEFT + W1 + (GAP + W2 if durations else 0) + 34, TOP + ROW * len(rows)
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {bottom + 34}" width="{width}" height="{bottom + 34}" '
         'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="12">',
         f'<rect width="100%" height="100%" fill="{c["face"]}"/>']
    text = lambda px, py, t, fill="soft", anchor="start", more="": s.append(f'<text x="{px:.1f}" y="{py:.1f}" fill="{c[fill]}" text-anchor="{anchor}" {more}>{t}</text>')   # noqa: E731
    text(LEFT, 20, "Gap between the two palms in 3D, cm", "ink", more='font-weight="600"')
    for px, k, label in ((LEFT, "b", "both on one floor"), (LEFT + 140, "a", "each body alone")):
        s.append(f'<circle cx="{px + 5}" cy="38" r="5" fill="{c[k]}"/>')
        text(px + 15, 42, label)
    s.append(f'<rect x="{x(3):.1f}" y="{TOP - 6}" width="{x(5) - x(3):.1f}" height="{bottom - TOP + 8}" fill="{c["band"]}" opacity=".22"/>')
    text(x(5) + 4, TOP - 12, "3 to 5 in reality")
    for v in np.arange(0, far + 1, 20):
        s.append(f'<line x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{TOP - 6}" y2="{bottom + 2}" stroke="{c["line"]}"/>')
        text(x(v), bottom + 18, f"{v:.0f}", anchor="middle")
    x2, most = LEFT + W1 + GAP, max((r.get("seconds", 0) for r in rows), default=1) or 1
    if durations:
        text(x2, 20, "Length of the grip, seconds", "ink", more='font-weight="600"')
    for i, r in enumerate(rows):
        y, a, b = TOP + ROW * (i + 0.5), r[m]["alone_gap"], r[m]["floor_gap"]
        text(LEFT - 12, y + 4, f'{r["name"]} <tspan fill="{c["soft"]}">{r["for"]}</tspan>', "ink", "end")
        s.append(f'<g><title>{r["name"]}: {a:.0f} cm alone, {b:.0f} cm on one floor</title><line x1="{x(a):.1f}" x2="{x(b):.1f}" y1="{y}" y2="{y}" stroke="{c["line"]}" stroke-width="2"/>'
                 f'<circle cx="{x(a):.1f}" cy="{y}" r="5" fill="{c["a"]}" stroke="{c["face"]}" stroke-width="1.5"/><circle cx="{x(b):.1f}" cy="{y}" r="5" fill="{c["b"]}" stroke="{c["face"]}" stroke-width="1.5"/></g>')
        if durations:
            w = (W2 - 34) * r["seconds"] / most
            s.append(f'<rect x="{x2}" y="{y - 5}" width="{w:.1f}" height="10" rx="3" fill="{c["soft"]}" opacity=".75"/>')
            text(x2 + w + 6, y + 4, f'{r["seconds"]:.0f}')
    return "\n".join(s) + "\n</svg>\n"


def main() -> None:
    data = json.loads((HERE / "results_handshakes.json").read_text(encoding="utf-8"))
    for theme, c in THEMES.items():
        (HERE.parent / "docs" / "media" / f"handshakes-{theme}.svg").write_text(figure(data["greetings"], c, data["durations_published"]), encoding="utf-8")


if __name__ == "__main__":
    main()
