"""F6 progress and cancel (12.2-11)."""
import threading
import time

import numpy as np
import pytest

import shapes
from conftest import METHODS, mk


@pytest.mark.spec("12.2-11 cancel before start")
@pytest.mark.parametrize("method", METHODS)
def test_preset_cancel(core, method):
    m = mk(core, shapes.bent_tube()); ev = threading.Event(); ev.set()
    with pytest.raises(core.CoreError) as ei:
        core.extract(m, method, cancel=ev)
    assert ei.value.code == "CANCELLED"
    p = core.extract(m, method)
    with pytest.raises(core.CoreError) as ei:
        core.bind(m, p, cancel=ev)
    assert ei.value.code == "CANCELLED"


@pytest.mark.spec("12.2-11 progress")
@pytest.mark.parametrize("fn", ["extract", "bind"])
def test_progress_reports(core, fn):
    m = mk(core, shapes.dense_capsule())
    calls = []
    cb = lambda f, msg: calls.append((time.perf_counter(), f, msg))  # noqa: E731
    t0 = time.perf_counter()
    if fn == "extract":
        core.extract(m, "CA", progress=cb)
    else:
        p = core.extract(m, "CA"); t0 = time.perf_counter(); core.bind(m, p, progress=cb)
    t1 = time.perf_counter()
    assert len(calls) >= 1
    fr = [c[1] for c in calls]
    assert all(0.0 <= f <= 1.0 for f in fr) and all(b >= a for a, b in zip(fr, fr[1:])), fr
    assert all(isinstance(c[2], str) for c in calls)
    ts = [t0] + [c[0] for c in calls] + [t1]
    gap = max(b - a for a, b in zip(ts, ts[1:]))
    assert gap <= 0.25, "progress must be reported at least every 200 ms (largest gap %.3f s)" % gap


@pytest.mark.spec("12.2-11 cancel mid-run, no partial state")
def test_cancel_mid_run_then_rerun(core):
    m = mk(core, shapes.dense_capsule()); ev = threading.Event()

    def cb(f, msg):
        if f > 0:
            ev.set()
    with pytest.raises(core.CoreError) as ei:
        core.extract(m, "CA", options={"seed": 0}, progress=cb, cancel=ev)
    assert ei.value.code == "CANCELLED"
    a = core.extract(m, "CA", options={"seed": 0}); b = core.extract(m, "CA", options={"seed": 0})
    assert np.array_equal(a.points, b.points)
