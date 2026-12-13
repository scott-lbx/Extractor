"""Mock core: simplified algorithms that follow the interface of spec v0.2 (sections 3-8).

This is NOT the research algorithm. It exists so the plugin layer can be developed and the
conformance tests can be validated before the real core package is delivered.
"""
import hashlib
import io
import json
import os
import threading
import uuid
from typing import Any, Dict, List, Optional

import numpy as np
from scipy import sparse
from scipy.spatial import ConvexHull

from ._types import (METHODS, ApiInfo, Binding, CoreError, DeformResult, MeshInput, MethodInfo,
                     PreviewWeights, Proxy, Ranking)

API_VERSION = "1.0.0"
PACKAGE_VERSION = "0.1.0-mock"
MODEL_VERSION = "mock-heuristic-1"
FEATURE_NAMES = ["linearity", "planarity", "scattering", "thickness_norm", "rectangularity",
                 "log_vertex_count", "watertight"]
MAX_VERTICES = 1000000
SERIAL_MAGIC = b"MPDB"
SERIAL_VERSION = 1
DEFAULT_N = {"M": 6, "OB": 8, "SL": 10, "CA": 8}

_model_lock = threading.Lock()
_model_state = {"loaded": False, "error": None, "params": None}


# ----------------------------------------------------------------------------- model
def initialize(model_path: Optional[str] = None) -> None:
    """Load the (mock) model. model_path=None uses the packaged default."""
    with _model_lock:
        if model_path is not None and not os.path.exists(model_path):
            _model_state.update(loaded=False, error="model file not found: %s" % model_path, params=None)
            return
        _model_state.update(loaded=True, error=None, params={"ca_threshold": 0.30, "ca_margin": -0.10})


def _model() -> Dict[str, float]:
    if not _model_state["loaded"] and _model_state["error"] is None:
        initialize()
    if not _model_state["loaded"]:
        raise CoreError("MODEL_NOT_LOADED", _model_state["error"] or "model not loaded")
    return _model_state["params"]


# ----------------------------------------------------------------------------- helpers
def _check_mesh(mesh: MeshInput):
    pid = getattr(mesh, "part_id", None)
    try:
        V = np.array(mesh.vertices, dtype=np.float64, copy=True)
        F = np.array(mesh.faces, copy=True)
    except Exception as e:  # noqa: BLE001
        raise CoreError("INVALID_MESH", "cannot read arrays: %s" % e, pid)
    if V.ndim != 2 or V.shape[1] != 3 or len(V) < 3:
        raise CoreError("INVALID_MESH", "vertices must be (N>=3, 3)", pid, {"shape": list(V.shape)})
    if not np.isfinite(V).all():
        raise CoreError("INVALID_MESH", "vertices contain NaN/Inf", pid)
    if F.ndim != 2 or F.shape[1] != 3 or len(F) < 1:
        raise CoreError("INVALID_MESH", "faces must be (M>=1, 3) triangles", pid, {"shape": list(F.shape)})
    if not np.issubdtype(F.dtype, np.integer):
        raise CoreError("INVALID_MESH", "faces must be integer indices", pid)
    if F.min() < 0 or F.max() >= len(V):
        raise CoreError("INVALID_MESH", "face index out of range", pid)
    if len(V) > MAX_VERTICES:
        raise CoreError("TOO_LARGE", "more than %d vertices" % MAX_VERTICES, pid, {"vertices": len(V)})
    return V, F.astype(np.int32)


def _digest(V: np.ndarray, F: np.ndarray) -> str:
    h = hashlib.sha1()
    h.update(np.ascontiguousarray(V, dtype=np.float64).tobytes())
    h.update(np.ascontiguousarray(F, dtype=np.int32).tobytes())
    return h.hexdigest()


def _frame(V: np.ndarray):
    c = V.mean(0)
    X = V - c
    w, E = np.linalg.eigh(X.T @ X / len(V))
    order = np.argsort(w)[::-1]
    w, E = np.clip(w[order], 0, None), E[:, order]
    # Tie-break: axes with (nearly) equal variance are not defined by PCA (cylinder, cube).
    # Snap such a subspace to the world axes so the result is deterministic and translation-invariant.
    rel = 1e-3 * max(w[0], 1e-300)
    groups, g = [], [0]
    for j in (1, 2):
        if abs(w[j] - w[g[-1]]) <= rel:
            g.append(j)
        else:
            groups.append(g); g = [j]
    groups.append(g)
    for g in groups:
        if len(g) < 2:
            continue
        B = E[:, g]
        proj = [B @ (B.T @ ax) for ax in np.eye(3)]
        basis = []
        for v in sorted(proj, key=lambda v: -np.linalg.norm(v)):
            for q in basis:
                v = v - (v @ q) * q
            if np.linalg.norm(v) > 1e-6 and len(basis) < len(g):
                basis.append(v / np.linalg.norm(v))
        E[:, g] = np.stack(basis, 1)
    for j in range(3):  # deterministic sign: largest |component| positive
        if E[np.argmax(np.abs(E[:, j])), j] < 0:
            E[:, j] = -E[:, j]
    if np.linalg.det(E) < 0:
        E[:, 2] = -E[:, 2]
    return c, E, np.sqrt(w)


def _diag(V):
    return float(np.linalg.norm(V.max(0) - V.min(0)))


def _is_watertight(V, F, tol):
    tol = max(float(tol), 1e-12)
    q = np.round((V - V.min(0)) / tol).astype(np.int64)
    _, vid = np.unique(q.view([("", q.dtype)] * 3).ravel(), return_inverse=True)
    vid = vid.reshape(-1).astype(np.int64)
    f = vid[F]
    d = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    d = d[d[:, 0] != d[:, 1]]
    if len(d) == 0:
        return False
    n = int(vid.max()) + 1
    und = np.minimum(d[:, 0], d[:, 1]) * n + np.maximum(d[:, 0], d[:, 1])
    _, cnt = np.unique(und, return_counts=True)
    if not (cnt == 2).all():
        return False
    _, dcnt = np.unique(d[:, 0] * n + d[:, 1], return_counts=True)
    return bool((dcnt == 1).all())   # consistent winding


def _progress(progress, cancel, frac, msg, pid):
    if cancel is not None and cancel.is_set():
        raise CoreError("CANCELLED", "cancelled", pid)
    if progress is not None:
        progress(float(min(max(frac, 0.0), 1.0)), msg)


def _norm_method(method, pid):
    m = {"A": "M"}.get(method, method)
    if m not in METHODS:
        raise CoreError("UNSUPPORTED_METHOD", "unknown method %r" % (method,), pid)
    return m


def _features(V, F, tol):
    c, E, s = _frame(V)
    s1 = max(s[0], 1e-12)
    lin, pla, sca = (s[0] - s[1]) / s1, (s[1] - s[2]) / s1, s[2] / s1
    wt = _is_watertight(V, F, tol)
    X = (V - c) @ E
    box = float(np.prod(np.maximum(X.max(0) - X.min(0), 1e-12)))
    rect = 0.5
    if wt:
        tri = V[F]
        vol = abs(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum()) / 6.0
        rect = float(min(vol / box, 1.0))
    return np.array([lin, pla, sca, s[2] / s1, rect, np.log10(len(V)), float(wt)], dtype=np.float64), wt


# ----------------------------------------------------------------------------- F1, F2, F7, F8
def get_api_info() -> ApiInfo:
    return ApiInfo(api_version=API_VERSION, package_version=PACKAGE_VERSION, model_version=MODEL_VERSION,
                   feature_names=list(FEATURE_NAMES), methods=list(METHODS),
                   functions={"F1": "get_api_info", "F2": "rank_methods", "F3": "extract", "F4": "bind",
                              "F5": "deform", "F6": "progress/cancel keyword arguments of extract and bind",
                              "F7": "rank_methods_batch", "F8": "describe_methods",
                              "F9": "serialize_binding/deserialize_binding"})


def rank_methods(mesh: MeshInput, options: Optional[dict] = None) -> Ranking:
    params = _model()
    V, F = _check_mesh(mesh)
    f, wt = _features(V, F, mesh.tolerance)
    lin, pla, _, _, rect, _, _ = f
    raw = {"M": lin ** 2 + 0.05, "OB": rect * (1 - lin) + 0.05, "SL": pla * (1 - rect) + 0.05,
           "CA": (0.6 * (1 - rect) if wt else 0.0) + 0.02}
    tot = sum(raw.values())
    scores = {k: float(v / tot) for k, v in raw.items()}
    order = sorted(METHODS, key=lambda k: (-scores[k], METHODS.index(k)))
    baseline = order[0]
    adjusted = False
    if scores["CA"] >= params["ca_threshold"] and scores["CA"] >= scores["SL"] + params["ca_margin"] and order[0] != "CA":
        order.remove("CA"); order.insert(0, "CA"); adjusted = True
    return Ranking(part_id=mesh.part_id, scores=scores, order=order, recommended=order[0], baseline=baseline,
                   ca_adjusted=adjusted, features=f, feature_names=list(FEATURE_NAMES), model_version=MODEL_VERSION)


def rank_methods_batch(meshes: List[MeshInput], options: Optional[dict] = None) -> list:
    out = []
    for m in meshes:
        try:
            out.append(rank_methods(m, options))
        except CoreError as e:
            out.append(e)
        except Exception as e:  # noqa: BLE001
            out.append(CoreError("INTERNAL", repr(e), getattr(m, "part_id", None)))
    return out


def describe_methods() -> List[MethodInfo]:
    return [
        MethodInfo("M", "中心線", "沿 part 的主軸放一串節點；拖曳節點讓 part 彎曲、伸長或縮短。", False, True, DEFAULT_N["M"]),
        MethodInfo("OB", "外框盒", "用 8 個角點的外框包住 part；拖曳角點做拉伸、斜切、錐形。", False, True, DEFAULT_N["OB"]),
        MethodInfo("SL", "輪廓", "在 part 的主平面上取一圈輪廓點；拖曳輪廓點改變外形，厚度不變。"
                   "輪廓平面外的位移會讓整片沿該方向線性移動。", False, True, DEFAULT_N["SL"]),
        MethodInfo("CA", "中軸球", "在 part 內部放幾個中軸球；移動球心帶動附近的 mesh。需要封閉 mesh。", True, True, DEFAULT_N["CA"]),
    ]


# ----------------------------------------------------------------------------- F3 extract
def extract(mesh: MeshInput, method: str, options: Optional[dict] = None, progress=None, cancel=None) -> Proxy:
    options = dict(options or {})
    pid = getattr(mesh, "part_id", None)
    m = _norm_method(method, pid)
    V, F = _check_mesh(mesh)
    _progress(progress, cancel, 0.0, "start", pid)
    n = int(options.get("n_controls") or DEFAULT_N[m])
    digest = _digest(V, F)
    if m == "M":
        P, roles, edges, radii, closed, impl, meta = _extract_m(V, max(2, min(n, 16)), pid)
    elif m == "OB":
        P, roles, edges, radii, closed, impl, meta = _extract_ob(V, pid)
    elif m == "SL":
        P, roles, edges, radii, closed, impl, meta = _extract_sl(V, max(3, min(n, 16)), pid)
    else:
        if not _is_watertight(V, F, mesh.tolerance):
            raise CoreError("NOT_WATERTIGHT", "CA needs a closed, consistently oriented mesh", pid)
        P, roles, edges, radii, closed, impl, meta = _extract_ca(V, max(1, min(n, 64)), int(options.get("seed", 0)),
                                                                  options.get("quality", "full"), progress, cancel, pid)
    _progress(progress, cancel, 1.0, "done", pid)
    meta.update(mesh_digest=digest, vertex_count=int(len(V)))
    return Proxy(part_id=mesh.part_id, method=m, points=np.asarray(P, np.float64), edges=np.asarray(edges, np.int32).reshape(-1, 2),
                 roles=list(roles), radii=None if radii is None else np.asarray(radii, np.float64),
                 control_indices=np.arange(len(P), dtype=np.int32), closed=closed, implementation=impl, meta=meta)


def _extract_m(V, n, pid):
    c, E, s = _frame(V)
    t = (V - c) @ E[:, 0]
    lo, hi = float(t.min()), float(t.max())
    if hi - lo <= 1e-9 * max(_diag(V), 1e-300):
        raise CoreError("DEGENERATE_GEOMETRY", "no principal axis", pid)
    ts = np.linspace(lo, hi, n)
    half = (hi - lo) / (n - 1) / 2.0
    nodes = []
    for ti in ts:
        sel = np.abs(t - ti) <= half
        base = V[sel].mean(0) if sel.any() else c
        nodes.append(base + (ti - (base - c) @ E[:, 0]) * E[:, 0])
    roles = ["centerline_end"] + ["centerline_node"] * (n - 2) + ["centerline_end"]
    edges = [(i, i + 1) for i in range(n - 1)]
    return np.array(nodes), roles, edges, None, False, "mock_m_pca_slices_v1", {}


def _ob_frame(V, c, E):
    """up = principal axis closest to world Z (pointing up); a, b = minimum-area rectangle directions."""
    z = np.array([0.0, 0.0, 1.0])
    k = int(np.argmax(np.abs(E.T @ z)))
    up = E[:, k] * (1.0 if E[2, k] >= 0 else -1.0)
    rest = [j for j in range(3) if j != k]
    e1, e2 = E[:, rest[0]], np.cross(up, E[:, rest[0]])
    p2 = np.stack([(V - c) @ e1, (V - c) @ e2], 1)
    try:
        H = p2[ConvexHull(p2).vertices]
    except Exception:  # noqa: BLE001  (collinear in this plane)
        return e1, e2, up
    cands = []
    for i in range(len(H)):
        d = H[(i + 1) % len(H)] - H[i]
        if np.linalg.norm(d) == 0:
            continue
        th = np.arctan2(d[1], d[0]) % (np.pi / 2)
        if th > np.pi / 2 - 1e-9:
            th = 0.0
        R = np.array([[np.cos(th), np.sin(th)], [-np.sin(th), np.cos(th)]])
        cands.append((float(np.prod(np.ptp(H @ R.T, 0))), th))
    amin = min(c[0] for c in cands)
    # Near-ties (rotationally symmetric parts) are resolved by the smallest angle to the e1/world axis,
    # compared with a tolerance so that translating the part cannot flip the choice.
    near = [c for c in cands if c[0] <= amin * (1 + 1e-6)]
    th = min(near, key=lambda c: (round(min(c[1], np.pi / 2 - c[1]), 7), c[1] > np.pi / 4))[1]
    if np.pi / 2 - th < th:
        th = th - np.pi / 2
    best = (None, np.cos(th) * e1 + np.sin(th) * e2)
    a = best[1] / np.linalg.norm(best[1])
    return a, np.cross(up, a), up


def _extract_ob(V, pid):
    c, E, s = _frame(V)
    if s[1] <= 1e-9 * max(s[0], 1e-300):
        raise CoreError("DEGENERATE_GEOMETRY", "collinear points: OB needs at least a planar spread", pid)
    a, b, up = _ob_frame(V, c, E)
    L = np.stack([(V - c) @ a, (V - c) @ b, (V - c) @ up], 1)
    lo, hi = L.min(0), L.max(0)
    eps = 1e-6 * _diag(V)
    pad = np.maximum(eps - (hi - lo), 0) / 2.0
    lo, hi = lo - pad, hi + pad
    ring = [(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])]
    P = [c + u * a + v * b + hi[2] * up for u, v in ring] + [c + u * a + v * b + lo[2] * up for u, v in ring]
    roles = ["upper_anchor"] * 4 + ["lower_anchor"] * 4
    edges = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]
    return np.array(P), roles, edges, None, False, "mock_ob_pca_box_v1", {"padded": bool((pad > 0).any())}


def _resample_closed(poly, n):
    seg = np.roll(poly, -1, 0) - poly
    ln = np.linalg.norm(seg, axis=1)
    cum = np.concatenate([[0], np.cumsum(ln)])
    tgt = np.linspace(0, cum[-1], n, endpoint=False)
    j = np.clip(np.searchsorted(cum, tgt, side="right") - 1, 0, len(poly) - 1)
    a = (tgt - cum[j]) / np.where(ln[j] > 0, ln[j], 1)
    return poly[j] + a[:, None] * seg[j]


def _resample_keep_corners(H, n, min_turn_deg=30.0):
    """Resample a convex CCW polygon to n points; sharp corners (turn > min_turn_deg) are kept exactly."""
    prev, nxt = np.roll(H, 1, 0), np.roll(H, -1, 0)
    a1 = np.arctan2(*(H - prev).T[::-1]); a2 = np.arctan2(*(nxt - H).T[::-1])
    turn = np.degrees(np.abs((a2 - a1 + np.pi) % (2 * np.pi) - np.pi))
    corners = [i for i in np.argsort(-turn, kind="stable") if turn[i] > min_turn_deg][:n]
    if len(corners) < 2:
        return _resample_closed(H, n)
    corners = sorted(corners)
    seg = np.linalg.norm(nxt - H, axis=1)
    arcs = []
    for j, ci in enumerate(corners):
        cj = corners[(j + 1) % len(corners)]
        idx = np.arange(ci, cj if cj > ci else cj + len(H)) % len(H)
        arcs.append(float(seg[idx].sum()))
    extra = n - len(corners)
    share = np.array(arcs) / max(sum(arcs), 1e-300) * extra
    cnt = np.floor(share).astype(int)
    for i in np.argsort(-(share - cnt), kind="stable")[: extra - cnt.sum()]:
        cnt[i] += 1
    out = []
    for j, ci in enumerate(corners):
        cj = corners[(j + 1) % len(corners)]
        idx = np.arange(ci, (cj if cj > ci else cj + len(H)) + 1) % len(H)
        P = H[idx]
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        out.append(H[ci])
        for t in np.linspace(0, L[-1], cnt[j] + 2)[1:-1]:
            k = min(int(np.searchsorted(L, t, side="right") - 1), len(P) - 2)
            a = (t - L[k]) / max(L[k + 1] - L[k], 1e-300)
            out.append(P[k] + a * (P[k + 1] - P[k]))
    return np.array(out)


def _inside_convex(Q, P, margin=0.0):
    e = np.roll(Q, -1, 0) - Q
    rel = P[:, None, :] - Q[None, :, :]
    cr = e[None, :, 0] * rel[:, :, 1] - e[None, :, 1] * rel[:, :, 0]
    return (cr > margin).all(1)


def _extract_sl(V, n, pid):
    c, E, s = _frame(V)
    if s[1] <= 1e-9 * max(s[0], 1e-300):
        raise CoreError("DEGENERATE_GEOMETRY", "collinear points: no silhouette plane", pid)
    p2 = np.stack([(V - c) @ E[:, 0], (V - c) @ E[:, 1]], 1)
    try:
        hull = ConvexHull(p2)
    except Exception as e:  # noqa: BLE001
        raise CoreError("DEGENERATE_GEOMETRY", "convex hull failed: %s" % e, pid)
    H = p2[hull.vertices]  # CCW
    start = int(np.lexsort((H[:, 1], -H[:, 0]))[0])
    H = np.roll(H, -start, 0)
    Q = _resample_keep_corners(H, n)
    ctr = H.mean(0)
    scale, margin = 1.0, 1e-9 * _diag(V) ** 2
    for _ in range(400):
        Qs = ctr + (Q - ctr) * scale
        if _inside_convex(Qs, H, margin).all():
            break
        scale *= 1.01
    Qs = ctr + (Q - ctr) * scale * 1.01
    wmid = 0.5 * (((V - c) @ E[:, 2]).min() + ((V - c) @ E[:, 2]).max())
    P = c + Qs[:, :1] * E[:, 0] + Qs[:, 1:] * E[:, 1] + wmid * E[:, 2]
    edges = [(i, (i + 1) % n) for i in range(n)]
    return P, ["silhouette_vertex"] * n, edges, None, True, "mock_sl_hull_cage_v1", {"cage_scale": float(scale * 1.01)}


def _extract_ca(V, k, seed, quality, progress, cancel, pid):
    rng = np.random.default_rng(seed)
    k = min(k, len(V))
    c0 = V.mean(0); q = 1e-9 * max(_diag(V), 1e-300)
    V = np.round((V - c0) / q) * q          # work in centered, quantized coordinates
    C = V[rng.choice(len(V), k, replace=False)].copy()
    iters = 8 if quality == "preview" else 25
    for it in range(iters):
        _progress(progress, cancel, 0.05 + 0.9 * it / iters, "medial sites %d/%d" % (it + 1, iters), pid)
        d = ((V[:, None, :] - C[None]) ** 2).sum(-1)
        lab = d.argmin(1)
        for j in range(k):
            sel = lab == j
            if sel.any():
                C[j] = V[sel].mean(0)
    r = np.sqrt(((V[:, None, :] - C[None]) ** 2).sum(-1).min(0))
    return C + c0, ["medial_site"] * k, np.zeros((0, 2), np.int32), r, False, "mock_ca_kmeans_v1", {"seed": seed, "quality": quality}


# ----------------------------------------------------------------------------- F4 bind
def _weights(m, V, proxy):
    C = proxy.points[proxy.control_indices]
    N, K = len(V), len(C)
    c, E, s = _frame(V)
    if m == "M":
        t = (V - c) @ E[:, 0]
        tn = (C - c) @ E[:, 0]
        j = np.clip(np.searchsorted(tn, t, side="right") - 1, 0, K - 2)
        a = np.clip((t - tn[j]) / np.maximum(tn[j + 1] - tn[j], 1e-300), 0, 1)
        rows = np.repeat(np.arange(N), 2); cols = np.stack([j, j + 1], 1).ravel(); vals = np.stack([1 - a, a], 1).ravel()
    elif m == "OB":
        a, b, up = _ob_frame(V, c, E)
        o = C[4]  # lower (lo, lo) corner
        da, db, dw = (C[1] - C[0]) @ a, (C[3] - C[0]) @ b, (C[0] - C[4]) @ up
        u = ((V - o) @ a) / da; v = ((V - o) @ b) / db; w = ((V - o) @ up) / dw
        bil = np.stack([(1 - u) * (1 - v), u * (1 - v), u * v, (1 - u) * v], 1)
        vals = np.concatenate([bil * w[:, None], bil * (1 - w)[:, None]], 1).ravel()
        rows = np.repeat(np.arange(N), 8); cols = np.tile(np.arange(8), N)
    elif m == "SL":
        Q = np.stack([(C - c) @ E[:, 0], (C - c) @ E[:, 1]], 1)
        P = np.stack([(V - c) @ E[:, 0], (V - c) @ E[:, 1]], 1)
        D = Q[None] - P[:, None]                       # (N, K, 2)
        r = np.linalg.norm(D, axis=2)
        D1 = np.roll(D, -1, 1); r1 = np.roll(r, -1, 1)
        cross = D[..., 0] * D1[..., 1] - D[..., 1] * D1[..., 0]
        dot = (D * D1).sum(2)
        tanh = (r * r1 - dot) / cross                   # tan(alpha_i / 2)
        W = (np.roll(tanh, 1, 1) + tanh) / r
        vals = (W / W.sum(1, keepdims=True)).ravel()
        rows = np.repeat(np.arange(N), K); cols = np.tile(np.arange(K), N)
    else:
        kk = min(4, K)
        d = np.sqrt(((V[:, None, :] - C[None]) ** 2).sum(-1))
        idx = np.argsort(d, 1)[:, :kk]
        dd = np.take_along_axis(d, idx, 1) + 1e-9 * _diag(V)
        w = 1.0 / dd ** 2
        vals = (w / w.sum(1, keepdims=True)).ravel(); rows = np.repeat(np.arange(N), kk); cols = idx.ravel()
    W = sparse.csr_matrix((vals, (rows, cols)), shape=(N, K))
    W.sum_duplicates(); W.sort_indices()
    return W


def bind(mesh: MeshInput, proxy: Proxy, options: Optional[dict] = None, progress=None, cancel=None) -> Binding:
    pid = getattr(mesh, "part_id", None)
    V, F = _check_mesh(mesh)
    _progress(progress, cancel, 0.0, "bind start", pid)
    if proxy.part_id != mesh.part_id or proxy.meta.get("mesh_digest") != _digest(V, F):
        raise CoreError("BINDING_MISMATCH", "mesh is not the one this proxy was extracted from", pid)
    m = _norm_method(proxy.method, pid)
    W = _weights(m, V, proxy)
    _progress(progress, cancel, 1.0, "bind done", pid)
    rest = proxy.points[proxy.control_indices].astype(np.float64).copy()
    pw = PreviewWeights(format="csr", shape=(int(W.shape[0]), int(W.shape[1])), indptr=W.indptr.astype(np.int32),
                        indices=W.indices.astype(np.int32), data=W.data.astype(np.float64), exact=True, max_error_hint=0.0)
    return Binding(binding_id=uuid.uuid4().hex, part_id=mesh.part_id, method=m, vertex_count=int(len(V)),
                   control_rest=rest, preview=pw, state={"V0": V, "faces": F})


# ----------------------------------------------------------------------------- F5 deform
def deform(binding: Binding, control_points) -> DeformResult:
    C = np.asarray(control_points, dtype=np.float64)
    if C.shape != binding.control_rest.shape or not np.isfinite(C).all():
        raise CoreError("BINDING_MISMATCH", "control_points must be finite with shape %s" % (binding.control_rest.shape,),
                        binding.part_id)
    pw = binding.preview
    W = sparse.csr_matrix((pw.data, pw.indices, pw.indptr), shape=pw.shape)
    V = binding.state["V0"] + W @ (C - binding.control_rest)
    return DeformResult(part_id=binding.part_id, vertices=V, faces=None, topology_changed=False, warnings=[])


# ----------------------------------------------------------------------------- F9
def serialize_binding(binding: Binding) -> bytes:
    buf = io.BytesIO()
    pw = binding.preview
    head = {"binding_id": binding.binding_id, "part_id": binding.part_id, "method": binding.method,
            "vertex_count": binding.vertex_count, "shape": list(pw.shape), "exact": pw.exact,
            "max_error_hint": pw.max_error_hint, "format": pw.format}
    np.savez_compressed(buf, head=np.frombuffer(json.dumps(head).encode("utf-8"), np.uint8), rest=binding.control_rest,
                        indptr=pw.indptr, indices=pw.indices, data=pw.data, V0=binding.state["V0"], faces=binding.state["faces"])
    return SERIAL_MAGIC + SERIAL_VERSION.to_bytes(2, "little") + buf.getvalue()


def deserialize_binding(data: bytes) -> Binding:
    if not isinstance(data, (bytes, bytearray)) or len(data) < 6 or data[:4] != SERIAL_MAGIC:
        raise CoreError("BINDING_MISMATCH", "not a serialized binding")
    ver = int.from_bytes(data[4:6], "little")
    if ver != SERIAL_VERSION:
        raise CoreError("BINDING_MISMATCH", "unsupported serialization version %d" % ver, None, {"version": ver})
    try:
        z = np.load(io.BytesIO(bytes(data[6:])), allow_pickle=False)
        h = json.loads(bytes(z["head"]).decode("utf-8"))
        pw = PreviewWeights(format=h["format"], shape=tuple(h["shape"]), indptr=z["indptr"], indices=z["indices"],
                            data=z["data"], exact=h["exact"], max_error_hint=h["max_error_hint"])
        return Binding(binding_id=h["binding_id"], part_id=h["part_id"], method=h["method"], vertex_count=h["vertex_count"],
                       control_rest=z["rest"], preview=pw, state={"V0": z["V0"], "faces": z["faces"]})
    except CoreError:
        raise
    except Exception as e:  # noqa: BLE001
        raise CoreError("BINDING_MISMATCH", "corrupted binding data: %s" % e)
