"""V2 smoke test: run under Python 3.9 with the pinned versions (see requirements_core_py39.txt)."""
import sys, time, json, platform
out = {"python": sys.version.split()[0], "platform": platform.platform()}
import numpy as np, scipy, sklearn, trimesh, joblib, networkx, shapely, pandas
from scipy import sparse
from scipy.spatial import ConvexHull
from sklearn.ensemble import RandomForestClassifier
out["versions"] = {m.__name__: m.__version__ for m in (np, scipy, sklearn, trimesh, joblib, networkx, shapely, pandas)}
try:
    import rtree; out["versions"]["rtree"] = rtree.__version__
except Exception as e:
    out["versions"]["rtree"] = "FAIL " + repr(e)
t = time.perf_counter()
rng = np.random.default_rng(0)
X = rng.normal(size=(100, 15)); y = rng.integers(0, 4, 100)
clf = RandomForestClassifier(n_estimators=50, max_features=0.5, class_weight={0: 1, 1: 1, 2: 3, 3: 8}, random_state=0).fit(X, y)
p = clf.predict_proba(X[:5]); assert np.allclose(p.sum(1), 1)
m = trimesh.creation.box(extents=(1, 2, 3)); hull = ConvexHull(m.vertices)
assert abs(hull.volume - 6) < 1e-9 and m.is_watertight
obb = m.bounding_box_oriented; assert len(obb.vertices) == 8
W = sparse.random(800, 8, density=1.0, format="csr", random_state=0)
V = W @ rng.normal(size=(8, 3)); assert V.shape == (800, 3)
dump = "/tmp/claude-0/s/815569819078/scratchpad/v2_rf.joblib"; joblib.dump(clf, dump); assert (joblib.load(dump).predict(X) == clf.predict(X)).all()
out["smoke_seconds"] = round(time.perf_counter() - t, 3); out["result"] = "PASS"
print(json.dumps(out, indent=1))
