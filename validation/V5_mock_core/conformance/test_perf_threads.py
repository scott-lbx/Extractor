"""Section 9 performance (revised reference size from V3: ~15,000 vertices per part) and section 10 thread safety."""
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

import shapes
from conftest import METHODS, mk

LIMITS = {"rank": 0.100, "extract": 0.200, "bind": 0.500, "deform": 0.200}


def _median(fn, n=3):
    fn(); ts = []
    for _ in range(n):
        t = time.perf_counter(); fn(); ts.append(time.perf_counter() - t)
    return float(np.median(ts))


@pytest.mark.perf
@pytest.mark.spec("12.2-10 / 9")
@pytest.mark.parametrize("method", METHODS)
def test_performance_reference_size(core, method, record_property):
    m = mk(core, shapes.dense_capsule(15000))
    t_rank = _median(lambda: core.rank_methods(m))
    t_ext = _median(lambda: core.extract(m, method, options={"seed": 0}), 1 if method == "CA" else 3)
    p = core.extract(m, method, options={"seed": 0})
    t_bind = _median(lambda: core.bind(m, p))
    b = core.bind(m, p)
    t_def = _median(lambda: core.deform(b, b.control_rest + 1.0))
    for k, v in [("rank_s", t_rank), ("extract_s", t_ext), ("bind_s", t_bind), ("deform_s", t_def)]:
        record_property(k, round(v, 4))
    assert t_rank < LIMITS["rank"], t_rank
    if method != "CA":
        assert t_ext < LIMITS["extract"], t_ext
    assert t_bind < LIMITS["bind"], t_bind
    assert t_def < LIMITS["deform"], t_def


@pytest.mark.spec("10 threads")
def test_parallel_calls_match_sequential(core):
    meshes = [mk(core, f(), part_id=k) for k, f in shapes.CLOSED.items()]
    jobs = [(m, meth) for m in meshes for meth in METHODS]
    seq = [np.asarray(core.extract(m, meth, options={"seed": 0}).points) for m, meth in jobs]
    with ThreadPoolExecutor(max_workers=4) as ex:
        par = list(ex.map(lambda j: np.asarray(core.extract(j[0], j[1], options={"seed": 0}).points), jobs))
        ranks = list(ex.map(core.rank_methods, meshes))
    assert all(np.array_equal(a, b) for a, b in zip(seq, par))
    assert [r.order for r in ranks] == [core.rank_methods(m).order for m in meshes]
