"""F1 get_api_info, F8 describe_methods (12.2-2, 12.2-13)."""
import re
import time

import numpy as np
import pytest

from conftest import METHODS


@pytest.mark.spec("12.2-2")
def test_api_info_fields(core):
    info = core.get_api_info()
    assert re.match(r"^\d+\.\d+\.\d+$", info.api_version), info.api_version
    assert info.api_version.split(".")[0] == "1", "plugin layer requires major version 1"
    for f in ("package_version", "model_version"):
        assert isinstance(getattr(info, f), str) and getattr(info, f)
    assert set(METHODS) <= set(info.methods)
    assert isinstance(info.feature_names, list) and all(isinstance(s, str) for s in info.feature_names)


@pytest.mark.spec("F1")
def test_api_info_fast(core):
    core.get_api_info()
    ts = []
    for _ in range(5):
        t = time.perf_counter(); core.get_api_info(); ts.append(time.perf_counter() - t)
    assert np.median(ts) < 0.010


@pytest.mark.spec("12.2-13")
def test_describe_methods(core):
    infos = core.describe_methods()
    assert sorted(i.code for i in infos) == sorted(METHODS)
    for i in infos:
        assert isinstance(i.name, str) and i.name and isinstance(i.description, str) and i.description
        assert isinstance(i.requires_watertight, bool) and isinstance(i.preview_exact, bool)
        assert isinstance(i.default_n_controls, int) and i.default_n_controls > 0


@pytest.mark.spec("F8/6")
def test_default_n_controls_in_recommended_range(core):
    rng = {"M": (4, 8), "OB": (1, 8), "SL": (8, 12)}
    for i in core.describe_methods():
        if i.code in rng:
            lo, hi = rng[i.code]
            assert lo <= i.default_n_controls <= hi, (i.code, i.default_n_controls)
