"""F9 serialize_binding / deserialize_binding (12.2-14)."""
import numpy as np
import pytest

import shapes
from conftest import METHODS, mk


@pytest.mark.spec("12.2-14")
@pytest.mark.parametrize("method", METHODS)
def test_roundtrip(core, method):
    m = mk(core, shapes.l_shape())
    b = core.bind(m, core.extract(m, method))
    data = core.serialize_binding(b)
    assert isinstance(data, (bytes, bytearray))
    b2 = core.deserialize_binding(data)
    C = b.control_rest + np.random.default_rng(0).normal(size=b.control_rest.shape) * 5
    assert np.array_equal(core.deform(b, C).vertices, core.deform(b2, C).vertices)


@pytest.mark.spec("F9 version / corruption")
@pytest.mark.parametrize("data", [b"", b"garbage", b"\x00" * 64])
def test_corrupted(core, data):
    with pytest.raises(core.CoreError) as ei:
        core.deserialize_binding(data)
    assert ei.value.code == "BINDING_MISMATCH"


def test_truncated(core):
    m = mk(core, shapes.box())
    data = core.serialize_binding(core.bind(m, core.extract(m, "OB")))
    with pytest.raises(core.CoreError) as ei:
        core.deserialize_binding(data[: len(data) // 2])
    assert ei.value.code == "BINDING_MISMATCH"
