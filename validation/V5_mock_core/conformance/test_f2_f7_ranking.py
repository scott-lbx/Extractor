"""F2 rank_methods, F7 rank_methods_batch (12.2-3, 12.2-12)."""
import numpy as np
import pytest

import shapes
from conftest import METHODS, mk


@pytest.mark.spec("12.2-3")
@pytest.mark.parametrize("shape", sorted(shapes.CLOSED) + ["open_box"])
def test_ranking_fields(core, shape):
    VF = shapes.CLOSED[shape]() if shape in shapes.CLOSED else shapes.open_box()
    r = core.rank_methods(mk(core, VF, part_id="pid-" + shape))
    assert r.part_id == "pid-" + shape
    assert set(r.scores) == set(METHODS)
    assert all(np.isfinite(v) and v >= 0 for v in r.scores.values())
    assert abs(sum(r.scores.values()) - 1.0) < 1e-6
    assert sorted(r.order) == sorted(METHODS), "order must contain all four methods"
    assert r.recommended == r.order[0]
    assert r.baseline in METHODS and r.baseline == max(r.scores, key=r.scores.get)
    assert isinstance(r.ca_adjusted, bool)
    if not r.ca_adjusted:
        assert r.recommended == r.baseline
    f = np.asarray(r.features)
    assert f.dtype == np.float64 and f.ndim == 1 and len(f) == len(r.feature_names)
    assert list(r.feature_names) == list(core.get_api_info().feature_names)
    assert r.model_version == core.get_api_info().model_version


@pytest.mark.spec("3 reproducibility")
def test_ranking_deterministic(core, closed_meshes):
    m = closed_meshes["l_shape"]
    a, b = core.rank_methods(m), core.rank_methods(m)
    assert a.order == b.order and np.array_equal(a.features, b.features)


@pytest.mark.spec("12.2-12")
def test_batch_isolates_failures(core):
    good1 = mk(core, shapes.box(), part_id="g1")
    bad = mk(core, (np.zeros((2, 3)), np.zeros((0, 3), np.int32)), part_id="bad")
    good2 = mk(core, shapes.cylinder(), part_id="g2")
    out = core.rank_methods_batch([good1, bad, good2])
    assert len(out) == 3
    assert out[0].part_id == "g1" and out[2].part_id == "g2"
    assert isinstance(out[1], core.CoreError) and out[1].code == "INVALID_MESH" and out[1].part_id == "bad"
