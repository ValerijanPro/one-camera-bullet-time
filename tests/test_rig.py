"""Bones + rest mesh must give the vertices of the original body model. Downloads the body model on the first run."""
import numpy as np
import pytest

pytest.importorskip("onnx")


@pytest.fixture(scope="module")
def rig():
    from bullettime.rig import Rig
    try:
        return Rig()
    except (Exception, SystemExit) as e:                                                      # noqa: BLE001
        pytest.skip(f"body model not available: {e}")


def test_skinning_matches_the_original_graph(rig):
    rng = np.random.default_rng(0)
    mhr = np.zeros((4, 204), np.float32)
    mhr[:, 3:130] = rng.normal(0, 0.25, (4, 127))
    shape = rng.normal(0, 0.7, 45).astype(np.float32)
    out, rest = rig(mhr, shape, vertices=True), rig.rest(shape)
    for t in range(4):
        assert np.abs(rig.skin(out["bones"][t], rest) - out["vertices"][t]).max() < 2e-5           # 0.02 mm


def test_mesh_is_complete(rig):
    assert rig.faces.max() == len(rig.skin_joint) - 1 == 18438
    assert np.allclose(rig.skin_weight.sum(1), 1, atol=1e-3)
