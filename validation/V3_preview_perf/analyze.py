"""V3: real vertex-count distribution + plot from out/bench.json."""
import json, pathlib
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = pathlib.Path(__file__).parent; ROOT = HERE.parents[1]
d = pd.read_csv(ROOT / "prediction results/exp0_oof_predictions.csv")
q = lambda s: {k: int(np.percentile(s, p)) for k, p in [("p50", 50), ("p90", 90), ("p95", 95), ("p99", 99), ("max", 100)]}
dist = {"all": q(d.num_vertices)}
for c in ["M", "OB", "SL", "CA"]: dist[c] = q(d.num_vertices[d.ground_truth == c])
g = d.groupby("group").num_vertices.agg(["sum", "count", "max"])
dist["per_furniture_total"] = q(g["sum"]); dist["parts_per_furniture"] = q(g["count"]); dist["per_furniture_max_part"] = q(g["max"])
json.dump(dist, open(HERE / "out/vertex_distribution.json", "w"), indent=1); print(json.dumps(dist, indent=1))
b = json.load(open(HERE / "out/bench.json"))
r = pd.DataFrame(b["rows"]); r16 = r[(r.k == 16) & (r.nnz == 16)]; nm = pd.DataFrame(b["normals"])
fig, ax = plt.subplots(figsize=(8, 4.6), dpi=150)
ax.plot(r16.n, r16.deform_med_ms, "o-", label="V0 + W·ΔC (K=16, 16 nnz/row), median", color="#2b6cb0")
ax.plot(r16.n, r16.deform_p95_ms, "o--", label="same, p95", color="#90cdf4")
ax.plot(nm.actual_n, nm.normals_bincount_med_ms, "s-", label="vertex normals recompute (numpy)", color="#dd6b20")
ax.plot(nm.actual_n, nm.pyloop_numpy_index_med_ms, "^-", label="Python per-vertex loop (baseline)", color="#c53030")
ax.axhline(16.7, color="#555", lw=1, ls=":"); ax.text(700, 18.5, "16.7 ms = one frame at 60 fps", fontsize=8, color="#555")
for x, lab in [(dist["all"]["p95"], "p95 of real parts"), (dist["all"]["max"], "largest real part")]:
    ax.axvline(x, color="#38a169", lw=1, ls="--"); ax.text(x * 0.93, 0.05, lab, rotation=90, fontsize=8, color="#38a169", va="bottom", ha="right")
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("vertices per part"); ax.set_ylabel("time per frame (ms)")
ax.set_title("Preview cost per dragged part (cloud CPU)"); ax.grid(alpha=.3, which="both"); ax.legend(fontsize=8, loc="upper left")
fig.tight_layout(); fig.savefig(ROOT / "docs/validation/results/img/V3_preview_perf.png")
