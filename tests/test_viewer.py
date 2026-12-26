"""The page itself, in headless Chrome: loads, plays, and from the original viewpoint shows the video. Skipped without Playwright."""
import sys
from pathlib import Path

import pytest

pytest.importorskip("playwright")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture(scope="module")
def chrome():
    from shot import page
    try:
        with page((960, 540), "record=1") as pg:
            yield pg
    except Exception as e:                                                      # noqa: BLE001
        if "Executable" in str(e) or "channel" in str(e) or "distribution" in str(e):
            pytest.skip("Chrome is not installed")
        raise


def picture(pg):
    import cv2
    import numpy as np
    return cv2.imdecode(np.frombuffer(pg.screenshot(), np.uint8), cv2.IMREAD_COLOR).astype(np.float32)


def test_original_viewpoint_is_the_video(chrome):
    """Frozen, unrotated, body switched on: the reconstruction must not show."""
    import base64

    import cv2
    import numpy as np
    m = chrome.evaluate("bt.clip().moment")
    chrome.evaluate(f"bt.free({m}, 0, 0)")
    seen = picture(chrome)
    url = chrome.evaluate("""() => { const c = document.createElement('canvas'), v = document.getElementById('video'); c.width = 960; c.height = 540;
        c.getContext('2d').drawImage(v, 0, 0, 960, 540); return c.toDataURL('image/png'); }""")                # as this browser decodes it
    want = cv2.imdecode(np.frombuffer(base64.b64decode(url.split(",")[1]), np.uint8), cv2.IMREAD_COLOR).astype(np.float32)
    left = np.s_[:, :600]                                                       # the panel covers the right side
    assert np.abs(cv2.GaussianBlur(seen, (0, 0), 3)[left] - cv2.GaussianBlur(want, (0, 0), 3)[left]).mean() < 3


def test_video_and_background_have_the_same_colours(chrome):
    """The plate is a JPEG, the video H.264; where nobody stands they must agree, or the picture would jump when time freezes."""
    import base64

    import cv2
    import numpy as np
    name = chrome.evaluate("bt.state.clip")
    url = chrome.evaluate("""() => { const c = document.createElement('canvas'), v = document.getElementById('video'); c.width = 960; c.height = 540;
        c.getContext('2d').drawImage(v, 0, 0, 960, 540); return c.toDataURL('image/png'); }""")
    video = cv2.imdecode(np.frombuffer(base64.b64decode(url.split(",")[1]), np.uint8), cv2.IMREAD_COLOR).astype(np.float32)
    plate = cv2.resize(cv2.imread(str(ROOT / "docs" / "data" / name / "plate.jpg")), (960, 540), interpolation=cv2.INTER_AREA).astype(np.float32)
    assert np.abs(np.median((video - plate).reshape(-1, 3), axis=0)).max() < 2.5


def test_the_athlete_is_there_from_behind(chrome):
    import numpy as np
    m = chrome.evaluate("bt.clip().moment")
    chrome.evaluate("bt.show.ghosts = bt.show.trails = false")
    chrome.evaluate(f"bt.free({m}, 3.14, 0.1)")
    with_body = picture(chrome)
    chrome.evaluate("bt.show.body = false")
    chrome.evaluate(f"bt.free({m}, 3.14, 0.1)")
    share = (np.abs(with_body - picture(chrome)).max(2) > 12).mean()
    chrome.evaluate("bt.show.body = bt.show.ghosts = bt.show.trails = true")
    assert 0.02 < share < 0.4


def test_every_clip_opens(chrome):
    """And has what its buttons promise."""
    import json
    for name in [c["name"] for c in json.loads((ROOT / "docs" / "data" / "index.json").read_text())["clips"]]:
        chrome.evaluate(f"bt.open('{name}')")
        info = json.loads((ROOT / "docs" / "data" / name / "clip.json").read_text())
        assert chrome.evaluate("bt.state.clip") == name
        chrome.evaluate("bt.show.rivals = true")
        chrome.evaluate(f"bt.free({info['moment']}, 1.2, 0.1)")
        labels = chrome.evaluate("[...document.querySelectorAll('#models li')].map(e => e.textContent)")
        if info.get("plain"):                                                    # two people: both bodies and both names, nothing to compare
            assert labels == [] and len(info["people"]) == 2
            key = chrome.evaluate("[...document.querySelectorAll('#panel .key span')].map(e => e.textContent)")
            assert key == info["people"]
            hidden = chrome.evaluate("['t-paint', 't-memory', 't-rivals'].map(i => document.getElementById(i).hidden)")
            assert hidden == [True] * 3
        else:
            assert labels[:len(info["rivals"])] == info["rivals"] and len(info["rivals"]) >= 2


def test_no_errors(chrome):
    chrome.evaluate("bt.frame(5)")
    assert chrome.errors == []
