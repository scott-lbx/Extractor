"""F3 extract: Proxy fields, control point semantics (section 6), OB corner order, no rotation (12.2-4..6)."""
import numpy as np
import pytest

import shapes
from conftest import METHODS, ROLES, diag, mk

CASES = [(s, m) for s in sorted(shapes.CLOSED) for m in METHODS]


def _extract(core, shape, method, **kw):
    return core.extract(mk(core, shapes.CLOSED[shape](), part_id="pid-" + shape), method, **kw)


@pytest.mark.spec("12.2-5")
@pytest.mark.parametrize("shape,method", CASES)
def test_proxy_fields(core, shape, method):
    p = _extract(core, shape, method)
    assert p.part_id == "pid-" + shape
    assert p.method == method, "must not silently switch methods"
    P = np.asarray(p.points); E = np.asarray(p.edges); K = np.asarray(p.control_indices)
    assert P.dtype == np.float64 and P.ndim == 2 and P.shape[1] == 3 and len(P) > 0 and np.isfinite(P).all()
    assert E.dtype == np.int32 and E.ndim == 2 and E.shape[1] == 2
    assert K.dtype == np.int32 and K.ndim == 1 and len(K) > 0 and len(set(K.tolist())) == len(K)
    assert ((E >= 0) & (E < len(P))).all() and ((K >= 0) & (K < len(P))).all()
    assert len(p.roles) == len(P) and set(p.roles) <= ROLES[method], set(p.roles)
    if method == "CA":
        assert p.radii is not None and np.asarray(p.radii).shape == (len(P),) and (np.asarray(p.radii) >= 0).all()
        assert len(E) == 0
    else:
        assert p.radii is None
    assert isinstance(p.closed, bool) and p.closed == (method == "SL")
    assert isinstance(p.implementation, str) and p.implementation
    assert isinstance(p.meta, dict)


@pytest.mark.spec("6")
@pytest.mark.parametrize("shape", sorted(shapes.CLOSED))
def test_control_counts_and_edge_order(core, shape):
    m = _extract(core, shape, "M"); k = len(m.control_indices)
    assert 4 <= k <= 8, "M: 4-8 controls by default, got %d" % k
    assert [tuple(e) for e in np.asarray(m.edges).tolist()] == [(i, i + 1) for i in range(len(m.points) - 1)], \
        "M edges must connect consecutive nodes"
    assert m.roles[0] == m.roles[-1] == "centerline_end"
    s = _extract(core, shape, "SL"); k = len(s.control_indices)
    assert 8 <= k <= 12, "SL: 8-12 controls by default, got %d" % k
    n = len(s.points)
    assert sorted(tuple(sorted(e)) for e in np.asarray(s.edges).tolist()) == sorted(tuple(sorted((i, (i + 1) % n))) for i in range(n)), \
        "SL edges must form one closed ring in order"


@pytest.mark.spec("12.2-4")
@pytest.mark.parametrize("rot", [0.0, 25.0, 90.0, 137.0])
def test_ob_corner_order(core, rot):
    VF = shapes.box((400.0, 250.0, 450.0), center=(100.0, -50.0, 225.0), rot_z_deg=rot)
    p = core.extract(mk(core, VF), "OB")
    P = np.asarray(p.points)
    assert len(P) == 8 and list(p.control_indices) == list(range(8))
    assert p.roles[:4] == ["upper_anchor"] * 4 and p.roles[4:] == ["lower_anchor"] * 4
    tol = 1e-6 * np.linalg.norm(np.ptp(VF[0], 0))
    for i in range(4):
        assert np.linalg.norm(P[i, :2] - P[i + 4, :2]) < tol, "point %d must be directly above point %d" % (i, i + 4)
        assert P[i, 2] > P[i + 4, 2]

    def signed_area(R):
        x, y = R[:, 0], R[:, 1]
        return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)
    up, lo = signed_area(P[:4]), signed_area(P[4:])
    assert up != 0 and np.sign(up) == np.sign(lo), "rings must run in the same rotation direction"
    corners = VF[0]  # box mesh vertices are the 8 corners
    for q in P:
        assert np.min(np.linalg.norm(corners - q, axis=1)) < tol, "OB corner not on the box corners"


@pytest.mark.spec("12.2-6")
@pytest.mark.parametrize("shape,method", CASES)
def test_translation_equivariance_no_rotation(core, shape, method):
    V, F = shapes.CLOSED[shape]()
    d = np.array([1234.5, -678.0, 91.25])
    a = core.extract(mk(core, (V, F)), method, options={"seed": 0})
    b = core.extract(mk(core, (V + d, F)), method, options={"seed": 0})
    assert np.allclose(np.asarray(b.points), np.asarray(a.points) + d, atol=1e-6 * diag(V)), \
        "moving the mesh by d must move every point by d (no rotation, no re-centering)"


@pytest.mark.spec("3 units")
@pytest.mark.parametrize("method", METHODS)
def test_unit_scale_equivariance(core, method):
    V, F = shapes.l_shape()
    a = core.extract(mk(core, (V / 1000.0, F), units="m", tolerance=1e-5), method, options={"seed": 0})
    b = core.extract(mk(core, (V, F), units="mm", tolerance=1e-2), method, options={"seed": 0})
    assert np.allclose(np.asarray(b.points), np.asarray(a.points) * 1000.0, atol=1e-6 * diag(V)), \
        "same physical part in m and mm must give proportional results (no hard-coded size constants)"


@pytest.mark.spec("12.2-6")
@pytest.mark.parametrize("shape,method", CASES)
def test_points_near_mesh_bbox(core, shape, method):
    V, F = shapes.CLOSED[shape]()
    p = core.extract(mk(core, (V, F)), method)
    lo, hi = V.min(0), V.max(0); m = 0.15 * diag(V)
    P = np.asarray(p.points)
    assert ((P >= lo - m) & (P <= hi + m)).all(), "points far outside the part: coordinate system changed?"


@pytest.mark.spec("F3 alias")
def test_alias_A_means_M(core):
    p = core.extract(mk(core, shapes.cylinder()), "A")
    assert p.method == "M"


@pytest.mark.spec("3 reproducibility")
@pytest.mark.parametrize("method", METHODS)
def test_extract_reproducible(core, method):
    m = mk(core, shapes.bent_tube())
    a = core.extract(m, method, options={"seed": 7}); b = core.extract(m, method, options={"seed": 7})
    assert np.array_equal(np.asarray(a.points), np.asarray(b.points))
    assert np.array_equal(np.asarray(a.control_indices), np.asarray(b.control_indices))
