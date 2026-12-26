"""The published demo: every clip is complete and consistent."""
import json
from pathlib import Path

import numpy as np
import pytest

DATA = Path(__file__).resolve().parent.parent / "docs" / "data"
CLIPS = [c["name"] for c in json.loads((DATA / "index.json").read_text())["clips"]] if (DATA / "index.json").exists() else []


@pytest.mark.parametrize("name", CLIPS)
def test_clip(name):
    d = DATA / name
    info, blob = json.loads((d / "clip.json").read_text()), (d / "clip.bin").read_bytes()
    T = info["frames"]
    for a in info["layout"].values():
        assert a["offset"] % 4 == 0
        assert a["offset"] + int(np.prod(a["shape"])) * np.dtype(a["type"]).itemsize <= len(blob)
    q = info["layout"]["bone_q"]
    quat = np.frombuffer(blob, "<i2", int(np.prod(q["shape"])), q["offset"]).reshape(q["shape"]) * q["scale"]
    assert q["shape"] == [T, 127, 4] and np.allclose(np.linalg.norm(quat, axis=-1), 1, atol=1e-3)
    assert 0 <= info["moment"] < T and all(len(s) == T for s in info["series"].values())
    assert all((d / f).stat().st_size > 1000 for f in ("video.mp4", "plate.jpg", "poster.jpg"))
    assert (d / "views.jpg").exists() != info.get("plain", False)               # no pictures of people who are shown as plain bodies


@pytest.mark.parametrize("name", CLIPS)
def test_images_carry_no_metadata(name):
    for f in (DATA / name).glob("*.jpg"):
        assert b"Exif" not in f.read_bytes()[:4096]


@pytest.mark.parametrize("name", CLIPS)
def test_clip_says_where_it_comes_from(name):
    info = json.loads((DATA / name / "clip.json").read_text())
    assert info["source"]["page"].startswith("https://") and info["source"]["licence"]
    assert info["clock"] in ("known", "gravity", "assumed", "unknown") and (info["slower"] == 1 or info["clock"] == "gravity")
    assert ({"b_rest", "b_bone_q", "b_joints"} if info.get("plain") else {"paint", "view_uv", "view_w", "com", "rivals"}) <= set(info["layout"])
    assert not (info.get("plain") and "paint" in info["layout"])
