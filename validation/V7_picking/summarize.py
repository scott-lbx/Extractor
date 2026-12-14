"""V7: aggregate out/results.json into tables and a plot."""
import json, pathlib
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = pathlib.Path(__file__).parent; ROOT = HERE.parents[1]
rows = json.load(open(HERE / "out/results.json"))
scenes = list(dict.fromkeys(r["scene"] for r in rows)); tols = sorted(set(r["tol_p"] for r in rows))


def agg(scene, tol, kind, key):
    rs = [r for r in rows if r["scene"] == scene and r["tol_p"] == tol]
    w = np.array([r[kind]["clicks"] for r in rs], float)
    v = np.array([r[kind][key] if r[kind][key] is not None else np.nan for r in rs], float)
    m = np.isfinite(v) & (w > 0)
    return float((v[m] * w[m]).sum() / w[m].sum()) if m.any() else float("nan")


out = {}
for s in scenes:
    for t in tols:
        out[f"{s}|{t}"] = {k: {"global": agg(s, t, k, "acc"), "focus_first": agg(s, t, k, "acc_focus_first")} for k in ("point", "segment", "face")}
        out[f"{s}|{t}"]["focus_switch"] = agg(s, t, "segment", "focus_switch_acc")
        out[f"{s}|{t}"]["ambiguous_point"] = agg(s, t, "point", "ambiguous")
times = [r["pick_ms_median"] for r in rows]; p95 = [r["pick_ms_p95"] for r in rows]
out["pick_ms_median_max"] = max(times); out["pick_ms_p95_max"] = max(p95)
json.dump(out, open(HERE / "out/summary.json", "w"), indent=1)
for s in scenes:
    print(s)
    for t in tols:
        o = out[f"{s}|{t}"]
        print(f"  tol {t:>2}px  point {o['point']['global']:.2f}->{o['point']['focus_first']:.2f}  segment {o['segment']['global']:.2f}->{o['segment']['focus_first']:.2f}"
              f"  face {o['face']['global']:.2f}->{o['face']['focus_first']:.2f}  switch {o['focus_switch']:.2f}  amb {o['ambiguous_point']:.2f}")
print("pick time median max %.3f ms, p95 max %.3f ms" % (out["pick_ms_median_max"], out["pick_ms_p95_max"]))

fig, axes = plt.subplots(1, 3, figsize=(12, 3.8), dpi=150, sharey=True)
col = {"chair (9 parts)": "#2b6cb0", "cabinet (20 parts)": "#dd6b20", "bookshelf (34 parts)": "#38a169"}
for ax, kind in zip(axes, ("point", "segment", "face")):
    for s in scenes:
        ax.plot(tols, [out[f"{s}|{t}"][kind]["global"] for t in tols], "o--", color=col[s], alpha=.55, label=f"{s}, no focus")
        ax.plot(tols, [out[f"{s}|{t}"][kind]["focus_first"] for t in tols], "o-", color=col[s], label=f"{s}, focus-first")
    ax.set_title({"point": "click a control point", "segment": "click a skeleton segment", "face": "click an OB box face"}[kind], fontsize=10)
    ax.set_xlabel("point tolerance (px)  [segment = 0.75x]"); ax.set_xticks(tols); ax.grid(alpha=.3); ax.set_ylim(0, 1.02)
axes[0].set_ylabel("correct pick rate"); axes[2].legend(fontsize=6.5, loc="lower left")
fig.suptitle("Picking accuracy, all skeletons visible, whole furniture in a 1280x800 view (4 views averaged)", fontsize=10)
fig.tight_layout(); fig.savefig(ROOT / "docs/validation/results/img/V7_picking.png")
