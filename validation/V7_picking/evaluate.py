"""V7: evaluate picking on synthetic furniture scenes (chair 9 parts, cabinet 20, bookshelf 34) and several views.
Skeletons come from the V5 mock core (rank -> recommended method; CA is replaced by the next method)."""
import json, pathlib, sys, time
import numpy as np
import trimesh

HERE = pathlib.Path(__file__).parent; ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(ROOT / "validation/V5_mock_core"))
import mpd_core_mock as core  # noqa: E402
from picking import Camera, Part, Scene, ob_faces  # noqa: E402

rng = np.random.default_rng(0)


def box(ex, c):
    m = trimesh.creation.box(extents=ex); m.apply_translation(c); return m


def cyl(r, h, c, axis="z"):
    m = trimesh.creation.cylinder(radius=r, height=h, sections=24)
    if axis == "x":
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    if axis == "y":
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    m.apply_translation(c); return m


def chair():
    P = [cyl(15, 430, (x, y, 215)) for x in (-200, 200) for y in (-200, 200)]
    P += [box((450, 450, 30), (0, 0, 445)), cyl(15, 450, (-200, 200, 685)), cyl(15, 450, (200, 200, 685)),
          box((420, 20, 200), (0, 200, 800)), cyl(10, 400, (0, -200, 150), "x")]
    return P


def cabinet():
    W, D, H = 800, 400, 900
    P = [box((18, D, H), (-W / 2, 0, H / 2 + 100)), box((18, D, H), (W / 2, 0, H / 2 + 100)),
         box((W, D, 18), (0, 0, H + 100)), box((W, D, 18), (0, 0, 100)), box((W, 10, H), (0, D / 2, H / 2 + 100))]
    P += [box((W - 36, D - 20, 18), (0, 0, 100 + H * k / 4)) for k in (1, 2, 3)]
    P += [box((W / 2 - 5, 18, H / 2 - 10), (s * W / 4, -D / 2 - 10, 100 + H * 3 / 4)) for s in (-1, 1)]
    P += [cyl(6, 120, (s * 40, -D / 2 - 30, 100 + H * 3 / 4)) for s in (-1, 1)]
    P += [box((W / 2 - 5, 18, H / 4 - 10), (s * W / 4, -D / 2 - 10, 100 + H * 0.375)) for s in (-1, 1)]
    P += [cyl(6, 100, (s * W / 4, -D / 2 - 30, 100 + H * 0.375), "x") for s in (-1, 1)]
    P += [cyl(20, 100, (x, y, 50)) for x in (-W / 2 + 40, W / 2 - 40) for y in (-D / 2 + 40, D / 2 - 40)]
    return P


def bookshelf():
    W, D, H, cols = 1600, 350, 2000, 4
    P = [box((20, D, H), (-W / 2, 0, H / 2)), box((20, D, H), (W / 2, 0, H / 2)), box((W, D, 20), (0, 0, H)),
         box((W, D, 20), (0, 0, 80)), box((W, 8, H), (0, D / 2, H / 2))]
    cw = W / cols
    P += [box((20, D, H - 100), (-W / 2 + cw * k, 0, (H + 80) / 2)) for k in (1, 2, 3)]
    for i in range(cols):
        x = -W / 2 + cw * (i + 0.5)
        P += [box((cw - 20, D - 10, 18), (x, 0, 80 + (H - 80) * k / 5)) for k in (2, 3, 4, 5) if k < 5] + \
             [box((cw - 20, D - 10, 18), (x, 0, 80 + (H - 80) * 1 / 5))]
    P += [box((cw - 24, 18, (H - 80) / 5 - 10), (-W / 2 + cw * (i + 0.5), -D / 2 - 10, 80 + (H - 80) / 10)) for i in range(cols)]
    P += [cyl(6, 120, (-W / 2 + cw * (i + 0.5), -D / 2 - 30, 80 + (H - 80) / 10), "x") for i in range(cols)]
    P += [box((W, 20, 60), (0, -D / 2 + 20, 30)), box((W, 20, 60), (0, D / 2 - 20, 30))]
    return P


def build(meshes):
    parts = []
    for i, m in enumerate(meshes):
        mi = core.MeshInput(str(i), np.asarray(m.vertices, float), np.asarray(m.faces, np.int32), "mm", 0.01)
        order = [x for x in core.rank_methods(mi).order if x != "CA"]
        p = core.extract(mi, order[0])
        parts.append(Part(i, p.method, mi.vertices, mi.faces, p.points, p.control_indices, p.edges))
    return parts


def cameras(parts, zoom=1.0):
    V = np.vstack([p.V for p in parts]); c = 0.5 * (V.min(0) + V.max(0)); R = np.linalg.norm(V.max(0) - V.min(0)) / 2
    dist = R / np.sin(np.radians(20)) * 1.05 / zoom
    dirs = {"front_3q": (-0.6, -1.0, 0.45), "front": (0, -1, 0.05), "side": (1, 0, 0.05), "top_3q": (0.4, -0.6, 1.2)}
    return {k: Camera(c + dist * np.array(d) / np.linalg.norm(d), c) for k, d in dirs.items()}


def on_screen(px, cam, margin=10):
    return np.isfinite(px).all(-1) & (px[..., 0] > margin) & (px[..., 0] < cam.width - margin) & \
        (px[..., 1] > margin) & (px[..., 1] < cam.height - margin)


def evaluate(scene, tol_p, tol_s, n_rep=3):
    cam = scene.cam
    stats = {k: {"n": 0, "ok": 0, "ok_focus": 0, "ok_ff": 0, "amb": 0, "switch_n": 0, "switch_ok": 0, "lost_to": {}}
             for k in ("point", "segment", "face")}
    times = []
    n_parts = len(scene.parts)

    def run(kind, target, click):
        s = stats[kind]; s["n"] += 1
        t = time.perf_counter(); r = scene.pick(click, tol_p, tol_s); times.append(time.perf_counter() - t)
        rf = scene.pick(click, tol_p, tol_s, focused=target[0])
        rff = scene.pick(click, tol_p, tol_s, focused=target[0], focus_first=True)
        if (r[0], r[1], r[2]) == (kind,) + target:
            s["ok"] += 1
        else:
            s["lost_to"][r[0]] = s["lost_to"].get(r[0], 0) + 1
        s["ok_focus"] += int((rf[0], rf[1], rf[2]) == (kind,) + target)
        s["ok_ff"] += int((rff[0], rff[1], rff[2]) == (kind,) + target)
        s["amb"] += int(r[3])
        if kind == "segment":  # focus switching: another part is focused, user clicks this part's line
            other = int(rng.choice([i for i in range(n_parts) if i != target[0]]))
            rs = scene.pick(click, tol_p, tol_s, focused=other, focus_first=True)
            s["switch_n"] += 1; s["switch_ok"] += int(rs[1] == target[0])

    for i in np.where(on_screen(scene.pt_px, cam))[0]:
        for _ in range(n_rep):
            rad = rng.uniform(0, 0.6 * tol_p); a = rng.uniform(0, 2 * np.pi)
            run("point", (int(scene.pt_part[i]), int(scene.pt_key[i])), scene.pt_px[i] + rad * np.array([np.cos(a), np.sin(a)]))
    for i in range(len(scene.sg_a)):
        a, b = scene.sg_a[i], scene.sg_b[i]
        if not (on_screen(a[None], cam)[0] and on_screen(b[None], cam)[0]) or np.linalg.norm(b - a) < 2 * tol_p + 6:
            continue
        nrm = np.array([-(b - a)[1], (b - a)[0]]) / np.linalg.norm(b - a)
        for _ in range(n_rep):
            t = rng.uniform(0.25, 0.75); off = rng.uniform(-0.6, 0.6) * tol_s
            run("segment", (int(scene.sg_part[i]), int(scene.sg_key[i])), a + t * (b - a) + off * nrm)
    for i in range(len(scene.q_px)):
        q = scene.q_px[i]
        if not on_screen(q, cam).all():
            continue
        x, y = q[:, 0], q[:, 1]; area = 0.5 * abs(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))
        if area < 900:
            continue
        for _ in range(n_rep):
            u, v = rng.uniform(0.3, 0.7, 2)
            pt = (1 - u) * (1 - v) * q[0] + u * (1 - v) * q[1] + u * v * q[2] + (1 - u) * v * q[3]
            if scene.front_face(pt) != i:      # only count faces that are front-most at the click
                continue
            run("face", (int(scene.q_part[i]), int(scene.q_key[i])), pt)
    return stats, times


def main():
    scenes = {"chair (9 parts)": chair(), "cabinet (20 parts)": cabinet(), "bookshelf (34 parts)": bookshelf()}
    tols = [(4, 3), (6, 4.5), (8, 6), (10, 7.5)]
    rows = []
    for sname, meshes in scenes.items():
        parts = build(meshes)
        meth = {m: sum(p.method == m for p in parts) for m in ("M", "OB", "SL")}
        for vname, cam in cameras(parts).items():
            sc = Scene(parts, cam)
            for tp, ts in tols:
                st, tm = evaluate(sc, tp, ts)
                row = {"scene": sname, "view": vname, "tol_p": tp, "tol_s": ts, "methods": meth,
                       "n_points": int(len(sc.pt_px)), "n_segments": int(len(sc.sg_a)), "n_faces": int(len(sc.q_px)),
                       "pick_ms_median": 1000 * float(np.median(tm)), "pick_ms_p95": 1000 * float(np.percentile(tm, 95))}
                for k, s in st.items():
                    n = max(s["n"], 1)
                    row[k] = {"clicks": s["n"], "acc": s["ok"] / n, "acc_focus": s["ok_focus"] / n, "acc_focus_first": s["ok_ff"] / n,
                              "ambiguous": s["amb"] / n, "lost_to": s["lost_to"],
                              "focus_switch_acc": (s["switch_ok"] / s["switch_n"]) if s["switch_n"] else None}
                rows.append(row)
                print(sname, vname, tp, {k: (round(row[k]["acc"], 2), round(row[k]["acc_focus_first"], 2), row[k]["clicks"]) for k in st},
                      "switch", round(row["segment"]["focus_switch_acc"] or 0, 2),
                      round(row["pick_ms_median"], 2))
    (HERE / "out").mkdir(exist_ok=True)
    json.dump(rows, open(HERE / "out/results.json", "w"), indent=1)


if __name__ == "__main__":
    main()
