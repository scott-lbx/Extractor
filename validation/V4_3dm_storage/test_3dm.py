"""V4: .3dm data-model check with rhino3dm (layer tree, groups, attributes, user strings) + Binding serialization size."""
import json, os, pathlib, zlib, base64, io, time
import numpy as np
from scipy import sparse
import rhino3dm as r3

HERE = pathlib.Path(__file__).parent; OUT = HERE / "out"; OUT.mkdir(exist_ok=True)
TMP = pathlib.Path(os.environ.get("V4_TMP", "/tmp/claude-0/s/815569819078/scratchpad/v4")); TMP.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(0)
report = {"rhino3dm": r3.__version__, "checks": [], "sizes": []}
def check(name, ok, detail=""):
    report["checks"].append({"name": name, "ok": bool(ok), "detail": detail}); print(("PASS" if ok else "FAIL"), name, detail)

def add_layer(model, name, parent=None, color=(0, 0, 0, 255)):
    L = r3.Layer(); L.Name = name; L.Color = color
    if parent is not None: L.ParentLayerId = parent.Id
    model.Layers.Add(L); return model.Layers[len(model.Layers) - 1]  # Add() returns None in rhino3dm 9.x

def box_mesh(sx, sy, sz, ox=0.0):
    m = r3.Mesh()
    for x in (0, sx):
        for y in (0, sy):
            for z in (0, sz): m.Vertices.Add(x + ox, y, z)
    for f in [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]: m.Faces.AddFace(*f)
    m.Normals.ComputeNormals(); return m

# ---------- 1. Bake structure ----------
model = r3.File3dm()
src = add_layer(model, "Chair")                    # original parts layer
edited = add_layer(model, "Edited", src)           # Chair::Edited
skel = add_layer(model, "skeleton", edited, (200, 60, 60, 255))  # Chair::Edited::skeleton
gidx = model.AllGroups.AddGroup(); model.AllGroups.FindIndex(gidx).Name = "MPD_Chair_bake_001"  # rhino3dm 9.x API
src_ids = []
for i in range(4):  # originals (kept, hidden)
    a = r3.ObjectAttributes(); a.LayerIndex = src.Index; a.Name = f"leg_{i}"; a.Visible = False
    src_ids.append(model.Objects.AddMesh(box_mesh(1, 1, 10, ox=3 * i), a))
baked = []
for i in range(4):
    a = r3.ObjectAttributes(); a.LayerIndex = edited.Index; a.Name = f"leg_{i}_mpd"; a.AddToGroup(gidx)
    a.SetUserString("mpd.source_id", str(src_ids[i])); a.SetUserString("mpd.method", "OB"); a.SetUserString("mpd.bake_id", "001")
    baked.append(model.Objects.AddMesh(box_mesh(1, 1, 12, ox=3 * i), a))
    ca = r3.ObjectAttributes(); ca.LayerIndex = skel.Index; ca.Name = f"leg_{i}_skeleton"; ca.AddToGroup(gidx); ca.SetUserString("mpd.role", "edge")
    model.Objects.AddCurve(r3.LineCurve(r3.Point3d(3 * i, 0, 0), r3.Point3d(3 * i, 0, 12)), ca)
model.Strings.SetString("mpd", "state_version", "1")
model.Strings.SetString("mpd", "last_bake_settings", json.dumps({"layer_mode": "sublayer", "group": "all", "keep_original": "hide"}))
p = TMP / "bake.3dm"; ok = model.Write(str(p), 8); check("write .3dm (v8)", ok, f"{p.stat().st_size} bytes")

m2 = r3.File3dm.Read(str(p))
names = {L.Index: L.FullPath for L in m2.Layers}
check("layer tree Chair::Edited::skeleton", "Chair::Edited::skeleton" in names.values(), str(sorted(names.values())))
objs = list(m2.Objects)
grp = [o for o in objs if o.Attributes.GroupCount > 0]
check("group membership (8 objects in 1 group)", len(grp) == 8 and all(o.Attributes.GetGroupList()[0] == gidx for o in grp), f"{len(grp)} grouped")
check("group name round-trip", m2.AllGroups.Count == 1 and m2.AllGroups.FindIndex(0).Name == "MPD_Chair_bake_001", f"name={m2.AllGroups.FindIndex(0).Name!r}")
b0 = [o for o in objs if o.Attributes.Name == "leg_0_mpd"][0]
check("object UserString round-trip", b0.Attributes.GetUserString("mpd.source_id") == str(src_ids[0]) and b0.Attributes.GetUserString("mpd.method") == "OB")
check("hidden originals keep Visible=False", all(not o.Attributes.Visible for o in objs if o.Attributes.Name.startswith("leg_") and not o.Attributes.Name.endswith(("_mpd", "_skeleton"))))
check("DocumentUserText round-trip", json.loads(m2.Strings.GetValue("mpd", "last_bake_settings"))["layer_mode"] == "sublayer")
# replace-previous-bake: find objects by bake_id and delete
for o in [o for o in objs if o.Attributes.GetUserString("mpd.bake_id") == "001"]: m2.Objects.Delete(o.Attributes.ObjectId)
check("find & delete previous bake by UserString", sum(1 for o in m2.Objects if o.Attributes.GetUserString("mpd.bake_id") == "001") == 0,
      f"{len(list(m2.Objects))} objects left")

# ---------- 2. Binding serialization size ----------
def make_W(n, k=16, nnz=16):
    cols = np.argsort(rng.random((n, k)), 1)[:, :nnz]; vals = rng.random((n, nnz)).astype(np.float32); vals /= vals.sum(1, keepdims=True)
    return sparse.csr_matrix((vals.ravel(), cols.ravel().astype(np.int32), np.arange(0, n * nnz + 1, nnz, dtype=np.int32)), shape=(n, k))

def serialize(W, C):
    buf = io.BytesIO(); np.savez(buf, data=W.data.astype(np.float32), indices=W.indices.astype(np.int16 if W.shape[1] < 32768 else np.int32),
                                 indptr=W.indptr.astype(np.int32), shape=np.array(W.shape), C=C.astype(np.float64))
    raw = buf.getvalue(); z = zlib.compress(raw, 6); return raw, z, base64.b64encode(z).decode("ascii")

def deserialize(b64):
    d = np.load(io.BytesIO(zlib.decompress(base64.b64decode(b64))))
    return sparse.csr_matrix((d["data"], d["indices"].astype(np.int32), d["indptr"]), shape=tuple(d["shape"])), d["C"]

for n in [800, 5000, 15000, 50000, 90000]:
    W = make_W(n); C = rng.normal(size=(16, 3)); dC = rng.normal(size=(16, 3)) * 0.01
    t = time.perf_counter(); raw, z, b64 = serialize(W, C); ts = (time.perf_counter() - t) * 1000
    t = time.perf_counter(); W2, C2 = deserialize(b64); td = (time.perf_counter() - t) * 1000
    same = np.array_equal((W2 @ dC), (W @ dC)) and np.array_equal(C2, C)
    mm = r3.File3dm(); a = r3.ObjectAttributes(); a.SetUserString("mpd.binding", b64)
    mm.Objects.AddMesh(box_mesh(1, 1, 1), a); pp = TMP / f"bind_{n}.3dm"; mm.Write(str(pp), 8)
    back = r3.File3dm.Read(str(pp)); got = list(back.Objects)[0].Attributes.GetUserString("mpd.binding")
    W3, _ = deserialize(got); rt = np.array_equal(W3 @ dC, W @ dC)
    # strategy (b): only control points + displacement
    small = base64.b64encode(zlib.compress(np.concatenate([C, dC]).astype(np.float64).tobytes())).decode()
    report["sizes"].append({"n": n, "raw_KB": len(raw) / 1024, "zlib_KB": len(z) / 1024, "b64_KB": len(b64) / 1024,
                            "file_KB": pp.stat().st_size / 1024, "ser_ms": ts, "deser_ms": td, "roundtrip_exact": bool(same and rt),
                            "strategy_b_KB": len(small) / 1024})
    print(report["sizes"][-1])
check("binding UserString round-trip exact (all sizes)", all(s["roundtrip_exact"] for s in report["sizes"]))
json.dump(report, open(OUT / "result.json", "w"), indent=1, ensure_ascii=False)
