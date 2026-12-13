"""V1：↑↓ 按鍵次數與偏好學習模擬（離線估計，不是正式模型）。

資料：prediction results/exp3_rf_probability_routing_no_surface_scores_oof_predictions.csv
參數：與 Classifier/exp3_rf_probability_routing_no_surface_scores.py 相同（只讀取，不修改）。

輸出：validation/V1_cycle_presses/out/*.csv、docs/validation/results/img/V1_*.png、out/summary.json
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, StratifiedGroupKFold

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA = os.path.join(ROOT, "prediction results", "exp3_rf_probability_routing_no_surface_scores_oof_predictions.csv")
OUT = os.path.join(os.path.dirname(__file__), "out")
IMG = os.path.join(ROOT, "docs", "validation", "results", "img")
os.makedirs(OUT, exist_ok=True)
os.makedirs(IMG, exist_ok=True)

LABELS = ["M", "OB", "SL", "CA"]
FEATURES = ["linearity", "planarity", "elongation", "thickness_norm", "compactness", "rectangularity",
            "axis_alignment", "normal_disp_p95", "local_surface_bending_mean", "local_surface_bending_std",
            "local_surface_bending_p95", "hull_vertex_density", "boundary_edge_cv", "boundary_turning_std",
            "perimeter_rect_ratio"]
CLASS_WEIGHT = {"M": 1.0, "OB": 1.0, "SL": 3.0, "CA": 8.0}
CA_THRESHOLDS = [0.18, 0.20, 0.22, 0.25, 0.28, 0.30, 0.33, 0.35, 0.38, 0.40]
CA_MARGINS = [-0.20, -0.15, -0.10, -0.05, 0.00, 0.05]
SEED = 42


def make_model(seed):
    return RandomForestClassifier(n_estimators=500, max_depth=None, min_samples_leaf=1, max_features=0.5,
                                  class_weight=CLASS_WEIGHT, random_state=seed, n_jobs=-1)


def proba_aligned(model, X):
    p = model.predict_proba(X)
    out = np.zeros((len(X), len(LABELS)))
    for j, c in enumerate(model.classes_):
        out[:, LABELS.index(c)] = p[:, j]
    return out


def macro_f1(y, yp):
    f = []
    for c in LABELS:
        tp = np.sum((y == c) & (yp == c)); fp = np.sum((y != c) & (yp == c)); fn = np.sum((y == c) & (yp != c))
        pr = tp / (tp + fp) if tp + fp else 0.0; rc = tp / (tp + fn) if tp + fn else 0.0
        f.append(2 * pr * rc / (pr + rc) if pr + rc else 0.0)
    return np.mean(f), dict(zip(LABELS, f))


def route(proba, t, m):
    """Return ordered method lists after CA routing (CA moved to front when routed)."""
    ca, sl = LABELS.index("CA"), LABELS.index("SL")
    mask = (proba[:, ca] >= t) & (proba[:, ca] >= proba[:, sl] + m)
    orders = []
    for i, p in enumerate(proba):
        order = [LABELS[k] for k in np.argsort(-p, kind="stable")]
        if mask[i]:
            order.remove("CA"); order.insert(0, "CA")
        orders.append(order)
    return orders


def learn_routing(X, y, seed):
    """Inner 3-fold OOF to choose CA threshold/margin (same score as the research script)."""
    inner = StratifiedKFold(3, shuffle=True, random_state=seed)
    oof = np.zeros((len(y), 4))
    for k, (tr, va) in enumerate(inner.split(X, y), 1):
        m = make_model(seed + 100 + k); m.fit(X[tr], y[tr]); oof[va] = proba_aligned(m, X[va])
    best = (-1e9, 0.25, 0.0)
    for t in CA_THRESHOLDS:
        for mg in CA_MARGINS:
            pred = np.array([o[0] for o in route(oof, t, mg)])
            mf, per = macro_f1(y, pred)
            ca_rec = np.mean(pred[y == "CA"] == "CA")
            tp = np.sum((pred == "CA") & (y == "CA")); ca_prec = tp / max(1, np.sum(pred == "CA"))
            pen = 0.15 * (0.60 - ca_prec) if ca_prec < 0.60 else 0.0
            s = mf + 0.20 * per["SL"] + 0.30 * per["CA"] + 0.45 * ca_rec - pen
            if s > best[0]:
                best = (s, t, mg)
    return best[1], best[2]


def oof_orders(df, splitter, name):
    X = df[FEATURES].to_numpy(float); y = df["ground_truth"].to_numpy(); g = df["group"].to_numpy()
    proba = np.zeros((len(df), 4)); orders = [None] * len(df); params = []
    split = splitter.split(X, y, g) if isinstance(splitter, StratifiedGroupKFold) else splitter.split(X, y)
    for k, (tr, te) in enumerate(split, 1):
        t, mg = learn_routing(X[tr], y[tr], SEED + k)
        m = make_model(SEED + k); m.fit(X[tr], y[tr])
        p = proba_aligned(m, X[te]); proba[te] = p
        for i, o in zip(te, route(p, t, mg)):
            orders[i] = o
        params.append({"fold": k, "ca_threshold": t, "ca_margin": mg})
        print(f"[{name}] fold {k}: t={t} m={mg}", flush=True)
    return proba, orders, params


def press_stats(df, orders):
    y = df["ground_truth"].to_numpy()
    rank = np.array([o.index(t) for o, t in zip(orders, y)])  # 0 = first
    seq = rank                                   # pressing ↓ only
    opt = np.minimum(rank, 4 - rank)             # using ↑ to wrap when shorter
    rows = []
    for c in LABELS + ["全部"]:
        sel = np.ones(len(y), bool) if c == "全部" else (y == c)
        rows.append({"類別": c, "件數": int(sel.sum()),
                     "第一個就對": float(np.mean(rank[sel] == 0)),
                     "≤1 次": float(np.mean(seq[sel] <= 1)),
                     "平均次數（只按↓）": float(seq[sel].mean()),
                     "平均次數（可用↑）": float(opt[sel].mean()),
                     "最多次數": int(seq[sel].max())})
    return pd.DataFrame(rows), rank


# ---------------- preference learning ----------------
def simulate(df, proba, target, n_orders=20, alpha=1.0, beta=1.0, k=5, seed=0, mode="weights"):
    """Simulate a user processing furniture group by group.

    Each part: base order from core scores (proba, no CA routing to keep it simple),
    adjusted = score * w_cls * w_sim (development plan §7), user presses ↓ until target.
    Returns mean presses per position for (no learning, learning).
    """
    X = df[FEATURES].to_numpy(float)
    Xs = (X - X.mean(0)) / (X.std(0) + 1e-9)
    groups = df["group"].unique()
    rng = np.random.default_rng(seed)
    curves_base, curves_learn = [], []
    for r in range(n_orders):
        gorder = rng.permutation(groups)
        idx = np.concatenate([np.flatnonzero(df["group"].to_numpy() == g_) for g_ in gorder])
        C = np.zeros((4, 4))            # C[recommended, used]
        hist_X, hist_y = [], []
        base, learn = [], []
        for i in idx:
            p = proba[i]; tgt = LABELS.index(target[i])
            # baseline
            base.append(int(np.where(np.argsort(-p, kind="stable") == tgt)[0][0]))
            # learning
            rec = int(np.argmax(p))
            w_cls = (C[rec] + alpha) / (C[rec].sum() + 4 * alpha) * 4
            if len(hist_X) >= k:
                H = np.asarray(hist_X); d = np.linalg.norm(H - Xs[i], axis=1)
                nn = np.argsort(d)[:k]; cnt = np.bincount(np.asarray(hist_y)[nn], minlength=4)
                w_sim = (cnt + beta) / (k + 4 * beta) * 4
            else:
                w_sim = np.ones(4)
            adj = p * w_cls * w_sim; adj = adj / adj.sum()
            order = np.argsort(-adj, kind="stable")
            if mode == "override" and len(hist_X) >= k:
                # nearest-neighbour override: if >=3 of the 5 most similar past parts
                # (within a distance limit) ended with the same method Y, put Y first.
                close = nn[d[nn] < 1.0]
                if len(close) >= 3:
                    cnt2 = np.bincount(np.asarray(hist_y)[close], minlength=4)
                    yb = int(np.argmax(cnt2))
                    if cnt2[yb] >= 3:
                        base_order = list(np.argsort(-p, kind="stable"))
                        base_order.remove(yb); order = np.array([yb] + base_order)
            learn.append(int(np.where(order == tgt)[0][0]))
            C[rec, tgt] += 1; hist_X.append(Xs[i]); hist_y.append(tgt)
        curves_base.append(base); curves_learn.append(learn)
    return np.array(curves_base, float), np.array(curves_learn, float)


def main():
    df = pd.read_csv(DATA)
    df = df[df["ground_truth"].isin(LABELS)].reset_index(drop=True)
    results = {"n": int(len(df)), "groups": int(df["group"].nunique()), "splits": {}}

    split_defs = {
        "mixed": StratifiedKFold(5, shuffle=True, random_state=SEED),
        "grouped": StratifiedGroupKFold(5, shuffle=True, random_state=SEED),
    }
    stats = {}
    probas = {}
    for name, sp in split_defs.items():
        proba, orders, params = oof_orders(df, sp, name)
        tab, rank = press_stats(df, orders)
        tab.to_csv(os.path.join(OUT, f"presses_{name}.csv"), index=False)
        pd.DataFrame({"file": df["file"], "group": df["group"], "gt": df["ground_truth"],
                      "order": [">".join(o) for o in orders], "rank": rank}).to_csv(
            os.path.join(OUT, f"orders_{name}.csv"), index=False)
        stats[name] = tab; probas[name] = proba
        results["splits"][name] = {"routing": params, "table": tab.to_dict("records"),
                                   "rank_hist": np.bincount(rank, minlength=4).tolist()}
        print(tab.to_string(index=False))

    # ---- preference learning, grouped probabilities (unseen furniture) ----
    proba = probas["grouped"]
    y = df["ground_truth"].to_numpy()
    sims = {}
    # scenario A: user agrees with labels
    sims["A"] = simulate(df, proba, y)
    # scenario B: plate-like OB parts preferred as SL by this user
    plate = (y == "OB") & (df["planarity"] > df.loc[y == "OB", "planarity"].quantile(0.5)) & \
            (df["thickness_norm"] < df.loc[y == "OB", "thickness_norm"].quantile(0.5))
    yB = y.copy(); yB[plate.to_numpy()] = "SL"
    results["scenarioB_relabelled"] = int(plate.sum())
    sims["B"] = simulate(df, proba, yB)
    sims["A_override"] = simulate(df, proba, y, mode="override")
    sims["B_override"] = simulate(df, proba, yB, mode="override")

    results["preference"] = {}
    for key, (b, l) in sims.items():
        n = b.shape[1]; q = n // 5
        results["preference"][key] = {
            "mean_base": float(b.mean()), "mean_learn": float(l.mean()),
            "first20_base": float(b[:, :q].mean()), "first20_learn": float(l[:, :q].mean()),
            "last20_base": float(b[:, -q:].mean()), "last20_learn": float(l[:, -q:].mean()),
            "zero_rate_base": float((b == 0).mean()), "zero_rate_learn": float((l == 0).mean()),
            "last20_zero_base": float((b[:, -q:] == 0).mean()), "last20_zero_learn": float((l[:, -q:] == 0).mean()),
        }
        np.save(os.path.join(OUT, f"sim_{key}_base.npy"), b); np.save(os.path.join(OUT, f"sim_{key}_learn.npy"), l)

    json.dump(results, open(os.path.join(OUT, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # ---- plots ----
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = "Noto Sans CJK TC"
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
    for ax, name, title in zip(axes, ["mixed", "grouped"], ["混合切分（與研究相同）", "依家具分組（新家具）"]):
        ranks = pd.read_csv(os.path.join(OUT, f"orders_{name}.csv"))
        mat = np.zeros((4, 4))
        for ci, c in enumerate(LABELS):
            r = ranks.loc[ranks["gt"] == c, "rank"].to_numpy()
            mat[ci] = np.bincount(r, minlength=4) / max(1, len(r))
        left = np.zeros(4)
        colors = ["#2b8a5e", "#f08c00", "#e8590c", "#c92a2a"]
        for k in range(4):
            ax.barh(LABELS, mat[:, k], left=left, color=colors[k], label=f"按 {k} 次")
            left += mat[:, k]
        ax.set_title(title); ax.set_xlim(0, 1); ax.set_xlabel("比例")
    axes[0].legend(loc="lower left", fontsize=8, ncol=4, bbox_to_anchor=(0, -0.42))
    fig.tight_layout(); fig.savefig(os.path.join(IMG, "V1_presses_by_class.png"), dpi=160); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), sharey=True)
    for ax, key, title in zip(axes, ["A", "B"], ["情境 A：使用者同意標註", "情境 B：板狀件偏好輪廓骨架"]):
        b, l = sims[key]; _, lo = sims[key + "_override"]
        w = 60
        def roll(a):
            m = a.mean(0); return np.convolve(m, np.ones(w) / w, mode="valid")
        ax.plot(roll(b), color="#8a94a3", label="無偏好學習")
        ax.plot(roll(l), color="#4c5fd5", label="偏好學習：加權（計劃書 §7）")
        ax.plot(roll(lo), color="#e8590c", label="偏好學習：相似形狀優先")
        ax.set_title(title); ax.set_xlabel("處理到第幾個 part"); ax.grid(alpha=.3)
    axes[0].set_ylabel(f"平均按 ↓ 次數（{60} 件移動平均）"); axes[0].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(IMG, "V1_preference_learning.png"), dpi=160); plt.close(fig)
    print(json.dumps(results["preference"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.exit(main())
