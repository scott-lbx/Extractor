"""F4 bind / F5 deform: preview weights (7.2), deform semantics (12.2-7, 12.2-8)."""
import numpy as np
import pytest

import shapes
from conftest import METHODS, csr, diag, mk

CASES = [(s, m) for s in sorted(shapes.CLOSED) for m in METHODS]


def _bound(core, shape, method):
    mesh = mk(core, shapes.CLOSED[shape](), part_id="pid-" + shape)
    p = core.extract(mesh, method, options={"seed": 0})
    return mesh, p, core.bind(mesh, p)


@pytest.mark.spec("12.2-7 / 7.1")
@pytest.mark.parametrize("shape,method", CASES)
def test_preview_weight_format(core, shape, method):
    mesh, p, b = _bound(core, shape, method)
    pw = b.preview
    N, K = len(mesh.vertices), len(p.control_indices)
    assert pw.format == "csr" and tuple(pw.shape) == (N, K)
    assert b.vertex_count == N and b.part_id == mesh.part_id and b.method == method
    assert isinstance(b.binding_id, str) and b.binding_id
    assert np.asarray(pw.indptr).dtype == np.int32 and len(pw.indptr) == N + 1
    assert np.asarray(pw.indices).dtype == np.int32 and np.asarray(pw.data).dtype in (np.float32, np.float64)
    assert ((np.asarray(pw.indices) >= 0) & (np.asarray(pw.indices) < K)).all()
    assert isinstance(pw.exact, bool)
    assert pw.max_error_hint is None or pw.max_error_hint >= 0


@pytest.mark.spec("7.2-1 translation")
@pytest.mark.parametrize("shape,method", CASES)
def test_rows_sum_to_one(core, shape, method):
    _, _, b = _bound(core, shape, method)
    s = np.asarray(csr(b).sum(1)).ravel()
    assert np.abs(s - 1).max() < 1e-6


@pytest.mark.spec("7.2-3 sparse (recommended)")
@pytest.mark.parametrize("shape,method", CASES)
def test_rows_at_most_16_nonzeros(core, shape, method):
    _, _, b = _bound(core, shape, method)
    assert np.diff(np.asarray(b.preview.indptr)).max() <= 16


@pytest.mark.spec("7.2-5 correspondence")
@pytest.mark.parametrize("shape,method", CASES)
def test_control_rest_matches_proxy(core, shape, method):
    _, p, b = _bound(core, shape, method)
    assert np.allclose(b.control_rest, np.asarray(p.points)[np.asarray(p.control_indices)])
    assert b.control_rest.dtype == np.float64


@pytest.mark.spec("7.2-2 / 3 vertex order")
@pytest.mark.parametrize("shape,method", CASES)
def test_zero_displacement_identity(core, shape, method):
    mesh, _, b = _bound(core, shape, method)
    r = core.deform(b, b.control_rest.copy())
    assert r.part_id == mesh.part_id
    assert np.asarray(r.vertices).shape == mesh.vertices.shape and np.asarray(r.vertices).dtype == np.float64
    assert np.allclose(r.vertices, mesh.vertices, atol=1e-9 * diag(mesh.vertices))
    assert r.faces is None and r.topology_changed is False and isinstance(r.warnings, list)


@pytest.mark.spec("7.2-1 translation (deform)")
@pytest.mark.parametrize("shape,method", CASES)
def test_rigid_translation(core, shape, method):
    mesh, _, b = _bound(core, shape, method)
    d = np.array([10.0, -20.0, 30.0])
    r = core.deform(b, b.control_rest + d)
    assert np.allclose(r.vertices, mesh.vertices + d, atol=1e-6 * diag(mesh.vertices))


@pytest.mark.spec("12.2-8 / 7.2-4")
@pytest.mark.parametrize("shape,method", CASES)
def test_deform_pure_and_matches_preview(core, shape, method):
    mesh, _, b = _bound(core, shape, method)
    rng = np.random.default_rng(1)
    s = 0.05 * diag(mesh.vertices)
    C1 = b.control_rest + rng.normal(size=b.control_rest.shape) * s
    C2 = b.control_rest + rng.normal(size=b.control_rest.shape) * s
    r1 = core.deform(b, C1); core.deform(b, C2); r1b = core.deform(b, C1)
    assert np.array_equal(r1.vertices, r1b.vertices), "deform must not accumulate previous calls"
    prev = mesh.vertices + csr(b) @ (C1 - b.control_rest)
    err = np.abs(np.asarray(r1.vertices) - prev).max()
    if b.preview.exact:
        assert err < 1e-6 * diag(mesh.vertices)
    elif b.preview.max_error_hint is not None:
        assert err <= b.preview.max_error_hint * (1 + 1e-6) + 1e-9


@pytest.mark.spec("1 inputs not modified")
@pytest.mark.parametrize("method", METHODS)
def test_inputs_not_modified(core, method):
    mesh = mk(core, shapes.l_shape())
    V0, F0 = mesh.vertices.copy(), mesh.faces.copy()
    p = core.extract(mesh, method); P0 = np.asarray(p.points).copy()
    b = core.bind(mesh, p); C = b.control_rest + 1.0; Cc = C.copy(); R0 = b.control_rest.copy()
    core.deform(b, C)
    assert np.array_equal(mesh.vertices, V0) and np.array_equal(mesh.faces, F0)
    assert np.array_equal(np.asarray(p.points), P0) and np.array_equal(C, Cc) and np.array_equal(b.control_rest, R0)


@pytest.mark.spec("3 reproducibility")
@pytest.mark.parametrize("method", METHODS)
def test_bind_reproducible(core, method):
    mesh = mk(core, shapes.bent_tube())
    p = core.extract(mesh, method, options={"seed": 3})
    a, b = core.bind(mesh, p), core.bind(mesh, p)
    assert (csr(a) != csr(b)).nnz == 0 and np.array_equal(a.control_rest, b.control_rest)


@pytest.mark.spec("F8 vs 7.1")
@pytest.mark.parametrize("method", METHODS)
def test_preview_exact_matches_describe(core, method):
    info = {i.code: i for i in core.describe_methods()}[method]
    _, _, b = _bound(core, "box", method)
    assert b.preview.exact == info.preview_exact
