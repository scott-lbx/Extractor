"""V3: preview-weight performance benchmark (V = V0 + W @ dC), CPU only. Outputs out/bench.json and a plot."""
import json, time, os, platform, pathlib
import numpy as np
from scipy import sparse
import trimesh

HERE = pathlib.Path(__file__).parent
OUT = HERE / "out"; OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(0)
REPS = 200

def make_W(n, k, nnz):
    nnz = min(nnz, k)
    cols = np.argsort(rng.random((n, k)), axis=1)[:, :nnz]
    vals = rng.random((n, nnz)); vals /= vals.sum(1, keepdims=True)
    W = sparse.csr_matrix((vals.ravel(), cols.ravel(), np.arange(0, n * nnz + 1, nnz)), shape=(n, k))
    W.sort_indices(); return W

def make_mesh(n):
    # icosphere-like mesh with roughly n vertices
    sub = max(0, int(round(np.log(max(n, 12) / 10) / np.log(4))))
    m = trimesh.creation.icosphere(subdivisions=sub)
    return m

def timeit(fn, reps=REPS):
    fn()
    ts = []
    for _ in range(reps):
        t = time.perf_counter(); fn(); ts.append(time.perf_counter() - t)
    ts = np.array(ts) * 1000
    return float(np.median(ts)), float(np.percentile(ts, 95))

def vertex_normals_numpy(V, F):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    vn = np.zeros_like(V)
    np.add.at(vn, F[:, 0], fn); np.add.at(vn, F[:, 1], fn); np.add.at(vn, F[:, 2], fn)
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12
    return vn

def vertex_normals_bincount(V, F):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    idx = F.ravel(); n = len(V)
    rep = np.repeat(fn, 3, axis=0)
    vn = np.stack([np.bincount(idx, rep[:, c], minlength=n) for c in range(3)], 1)
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12
    return vn

res = {"cpu": platform.processor() or platform.machine(), "cpus": os.cpu_count(),
       "python": platform.python_version(), "numpy": np.__version__, "reps": REPS, "rows": []}
for n in [800, 5000, 50000, 200000]:
    for k in [8, 12, 16]:
        for nnz in [8, 16]:
            if nnz > k: continue
            W = make_W(n, k, nnz); V0 = rng.normal(size=(n, 3)); dC = rng.normal(size=(k, 3)) * 0.01
            assert np.allclose(np.asarray(W.sum(1)).ravel(), 1)
            out = np.empty_like(V0)
            def step():
                np.add(V0, W @ dC, out=out)
            def step_flat():
                np.add(V0, W @ dC, out=out); return out.astype(np.float32).ravel()
            med, p95 = timeit(step); med2, p952 = timeit(step_flat)
            res["rows"].append({"n": n, "k": k, "nnz": nnz, "deform_med_ms": med, "deform_p95_ms": p95,
                                "deform_flat_med_ms": med2, "deform_flat_p95_ms": p952})
            print(n, k, nnz, round(med, 3), round(p95, 3), round(med2, 3))

# normals + python loop baseline on real meshes
res["normals"] = []
for n in [800, 5000, 50000, 200000]:
    m = make_mesh(n); V = np.asarray(m.vertices, float); F = np.asarray(m.faces)
    reps = 50 if len(V) > 20000 else REPS
    a = timeit(lambda: vertex_normals_numpy(V, F), reps); b = timeit(lambda: vertex_normals_bincount(V, F), reps)
    W = make_W(len(V), 16, 16); dC = rng.normal(size=(16, 3)) * 0.01; Vd = V + W @ dC
    def loop():
        acc = [None] * len(Vd)
        for i in range(len(Vd)):
            x, y, z = Vd[i]; acc[i] = (float(x), float(y), float(z))
        return acc
    c = timeit(loop, 10 if len(V) > 20000 else 50)
    VL = Vd.tolist()
    def loop_list():
        return [(x, y, z) for x, y, z in VL]
    d = timeit(loop_list, 10 if len(V) > 20000 else 50)
    res["normals"].append({"target_n": n, "actual_n": len(V), "faces": len(F),
                           "normals_addat_med_ms": a[0], "normals_bincount_med_ms": b[0], "normals_bincount_p95_ms": b[1],
                           "pyloop_numpy_index_med_ms": c[0], "pyloop_tolist_med_ms": d[0]})
    print("normals", len(V), [round(x, 2) for x in (a[0], b[0], c[0], d[0])])

# memory for 30 parts
def mem(n, nnz=16, k=16):
    W = make_W(n, k, nnz).astype(np.float32); W.indices = W.indices.astype(np.int32); W.indptr = W.indptr.astype(np.int32)
    return W.data.nbytes + W.indices.nbytes + W.indptr.nbytes + n * 3 * 8
res["memory"] = {str(n): {"per_part_MB": mem(n) / 1e6, "30_parts_MB": 30 * mem(n) / 1e6} for n in [800, 5000, 50000, 200000]}
print(res["memory"])
json.dump(res, open(OUT / "bench.json", "w"), indent=1)
