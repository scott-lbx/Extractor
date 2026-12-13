"""Section 8 error handling (12.2-9) and the 'no silent fallback' rule."""
import numpy as np
import pytest

import shapes
from conftest import METHODS, code_of, mk

BAD = {
    "two_vertices": (np.zeros((2, 3)), np.array([[0, 1, 1]], np.int32)),
    "nan": (np.array([[0, 0, 0], [1, 0, 0], [np.nan, 1, 0]], float), np.array([[0, 1, 2]], np.int32)),
    "inf": (np.array([[0, 0, 0], [1, 0, 0], [np.inf, 1, 0]], float), np.array([[0, 1, 2]], np.int32)),
    "no_faces": (np.eye(3), np.zeros((0, 3), np.int32)),
    "index_out_of_range": (np.eye(3), np.array([[0, 1, 5]], np.int32)),
    "quads": (np.eye(4), np.array([[0, 1, 2, 3]], np.int32)),
}


def _err(core, fn, *a, **k):
    with pytest.raises(core.CoreError) as ei:
        fn(*a, **k)
    e = ei.value
    assert isinstance(e.message, str) and isinstance(e.details, dict) and hasattr(e, "part_id")
    return e


@pytest.mark.spec("12.2-9 INVALID_MESH")
@pytest.mark.parametrize("case", sorted(BAD))
def test_invalid_mesh(core, case):
    m = mk(core, BAD[case], part_id="bad-" + case)
    e = _err(core, core.rank_methods, m)
    assert e.code == "INVALID_MESH" and e.part_id == "bad-" + case
    for method in METHODS:
        assert _err(core, core.extract, m, method).code == "INVALID_MESH"


@pytest.mark.spec("12.2-9 UNSUPPORTED_METHOD")
def test_unsupported_method(core):
    assert _err(core, core.extract, mk(core, shapes.box()), "XYZ").code == "UNSUPPORTED_METHOD"


@pytest.mark.spec("12.2-9 NOT_WATERTIGHT")
def test_watertight_requirement_matches_describe(core):
    m = mk(core, shapes.open_box())
    for info in core.describe_methods():
        if info.requires_watertight:
            assert _err(core, core.extract, m, info.code).code == "NOT_WATERTIGHT"
        else:
            p = core.extract(m, info.code)
            assert p.method == info.code and len(p.control_indices) > 0


@pytest.mark.spec("12.2-9 DEGENERATE / no empty proxy")
@pytest.mark.parametrize("method", METHODS)
def test_degenerate_input_never_returns_empty_proxy(core, method):
    m = mk(core, shapes.collinear())
    try:
        p = core.extract(m, method)
    except core.CoreError as e:
        assert e.code in ("DEGENERATE_GEOMETRY", "NOT_WATERTIGHT", "INVALID_MESH"), e.code
        return
    assert p.method == method and len(p.control_indices) > 0 and len(p.points) > 0


@pytest.mark.spec("12.2-9 BINDING_MISMATCH")
def test_binding_mismatch(core):
    a = mk(core, shapes.box(), part_id="A"); b = mk(core, shapes.cylinder(), part_id="A")
    p = core.extract(a, "OB")
    assert _err(core, core.bind, b, p).code == "BINDING_MISMATCH"
    bind = core.bind(a, p)
    assert _err(core, core.deform, bind, bind.control_rest[:-1]).code == "BINDING_MISMATCH"


@pytest.mark.spec("12.2-9 MODEL_NOT_LOADED")
def test_model_not_loaded(core):
    if not hasattr(core, "initialize"):
        pytest.skip("package has no initialize(model_path); spec section 10 suggests one")
    try:
        core.initialize("/nonexistent/path/model.joblib")
        assert _err(core, core.rank_methods, mk(core, shapes.box())).code == "MODEL_NOT_LOADED"
        p = core.extract(mk(core, shapes.box()), "OB")   # manual methods still work without the model
        assert p.method == "OB"
    finally:
        core.initialize()


@pytest.mark.spec("8")
def test_error_codes_are_known(core):
    known = {"INVALID_MESH", "NOT_WATERTIGHT", "DEGENERATE_GEOMETRY", "TOO_LARGE", "UNSUPPORTED_METHOD",
             "MODEL_NOT_LOADED", "MODEL_SCHEMA_MISMATCH", "BINDING_MISMATCH", "CANCELLED", "INTERNAL"}
    with pytest.raises(core.CoreError) as ei:
        core.extract(mk(core, shapes.box()), "nope")
    assert code_of(ei) in known
