"""V7: screen-space picking for the MPD edit mode (pure numpy).

Priority: control point (<= tol_p px) > skeleton segment (<= tol_s px) > OB face (inside projected quad, front-most)
          > mesh (ray-triangle, front-most) > nothing.
Skeletons are drawn in the foreground (meshes are translucent), so points/segments are not occluded.
Within a category: smallest screen distance; candidates within `tie_px` of the best prefer the focused part, then nearer depth.
"""
from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np


@dataclass
class Camera:
    eye: np.ndarray
    target: np.ndarray
    up: np.ndarray = field(default_factory=lambda: np.array([0.0, 0.0, 1.0]))
    fov_deg: float = 40.0
    width: int = 1280
    height: int = 800

    def __post_init__(self):
        f = self.target - self.eye; f = f / np.linalg.norm(f)
        r = np.cross(f, self.up); r = r / np.linalg.norm(r)
        u = np.cross(r, f)
        self.R = np.stack([r, u, -f])       # world -> camera rotation
        self.focal = 0.5 * self.height / np.tan(np.radians(self.fov_deg) / 2)

    def project(self, P):
        """world (n,3) -> pixel (n,2), depth (n,) (positive in front of the camera)."""
        C = (np.asarray(P, float) - self.eye) @ self.R.T
        z = -C[:, 2]
        zs = np.where(z > 1e-9, z, np.nan)
        px = np.stack([self.width / 2 + self.focal * C[:, 0] / zs, self.height / 2 - self.focal * C[:, 1] / zs], 1)
        return px, z

    def ray(self, px):
        x = (px[0] - self.width / 2) / self.focal; y = -(px[1] - self.height / 2) / self.focal
        d = self.R.T @ np.array([x, y, -1.0]); return self.eye, d / np.linalg.norm(d)


@dataclass
class Part:
    pid: int
    method: str
    V: np.ndarray
    F: np.ndarray
    points: np.ndarray
    controls: np.ndarray
    edges: np.ndarray


def ob_faces(n_points):
    if n_points != 8:
        return []
    return [(0, 1, 2, 3), (4, 5, 6, 7)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]


class Scene:
    """Flattened, projected pickable elements for one camera."""

    def __init__(self, parts: List[Part], cam: Camera):
        self.cam, self.parts = cam, parts
        P, Pp, Pk = [], [], []
        S0, S1, Sp, Sk = [], [], [], []
        Q, Qp, Qk = [], [], []
        for p in parts:
            pts = p.points
            for k in p.controls:
                P.append(pts[k]); Pp.append(p.pid); Pk.append(int(k))
            for e, (a, b) in enumerate(p.edges):
                S0.append(pts[a]); S1.append(pts[b]); Sp.append(p.pid); Sk.append(e)
            if p.method == "OB":
                for fi, f in enumerate(ob_faces(len(pts))):
                    Q.append(pts[list(f)]); Qp.append(p.pid); Qk.append(fi)
        self.pt_px, self.pt_z = cam.project(np.array(P)); self.pt_part = np.array(Pp); self.pt_key = np.array(Pk)
        a, za = cam.project(np.array(S0)); b, zb = cam.project(np.array(S1))
        self.sg_a, self.sg_b, self.sg_z = a, b, 0.5 * (za + zb); self.sg_part = np.array(Sp); self.sg_key = np.array(Sk)
        self.q_world = np.array(Q) if Q else np.zeros((0, 4, 3)); self.q_part = np.array(Qp); self.q_key = np.array(Qk)
        if len(Q):
            qp, qz = cam.project(self.q_world.reshape(-1, 3)); self.q_px = qp.reshape(-1, 4, 2); self.q_z = qz.reshape(-1, 4)
        self.tri = [(p.pid, p.V[p.F]) for p in parts]

    def pick(self, click, tol_p=8.0, tol_s=6.0, focused: Optional[int] = None, tie_px=2.0, focus_first=False):
        """Return (kind, part_id, key, ambiguous).
        focus_first: when a part is focused, its own points/segments are searched first (within tolerance);
        only if none is hit are the other parts considered."""
        if focus_first and focused is not None:
            r = self._pick(click, tol_p, tol_s, focused, tie_px, only=focused)
            if r[0] in ("point", "segment", "face"):
                return r
        return self._pick(click, tol_p, tol_s, focused, tie_px)

    def _pick(self, click, tol_p, tol_s, focused, tie_px, only=None):
        c = np.asarray(click, float)
        # 1. control points
        d = np.linalg.norm(self.pt_px - c, axis=1)
        if only is not None:
            d = np.where(self.pt_part == only, d, np.inf)
        res = self._choose(d, tol_p, self.pt_part, self.pt_z, focused, tie_px)
        if res is not None:
            i, amb = res; return "point", int(self.pt_part[i]), int(self.pt_key[i]), amb
        # 2. segments
        ab = self.sg_b - self.sg_a
        t = np.clip(((c - self.sg_a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1)
        d = np.linalg.norm(self.sg_a + t[:, None] * ab - c, axis=1)
        if only is not None:
            d = np.where(self.sg_part == only, d, np.inf)
        res = self._choose(d, tol_s, self.sg_part, self.sg_z, focused, tie_px)
        if res is not None:
            i, amb = res; return "segment", int(self.sg_part[i]), int(self.sg_key[i]), amb
        # 3. OB faces: inside the projected quad; front-most by ray-plane depth
        if len(self.q_px):
            inside = _inside_quads(self.q_px, c)
            if only is not None:
                inside &= self.q_part == only
            if inside.any():
                o, r = self.cam.ray(c)
                idx = np.where(inside)[0]
                depth = []
                for i in idx:
                    q = self.q_world[i]; n = np.cross(q[1] - q[0], q[3] - q[0]); den = n @ r
                    depth.append(((q[0] - o) @ n) / den if abs(den) > 1e-12 else np.inf)
                depth = np.array(depth)
                order = np.argsort(depth); best = idx[order[0]]
                if focused is not None:
                    front = depth[order[0]]
                    near = [idx[j] for j in order if depth[j] <= front * 1.02 and self.q_part[idx[j]] == focused]
                    if near:
                        best = near[0]
                amb = len(order) > 1 and depth[order[1]] - depth[order[0]] < 1e-3 * depth[order[0]]
                return "face", int(self.q_part[best]), int(self.q_key[best]), bool(amb)
        if only is not None:
            return "none", -1, -1, False
        # 4. mesh
        o, r = self.cam.ray(c)
        best, bt = None, np.inf
        for pid, T in self.tri:
            tt = _ray_tris(o, r, T)
            if tt < bt:
                best, bt = pid, tt
        if best is not None:
            return "mesh", int(best), -1, False
        return "none", -1, -1, False

    def front_face(self, click):
        c = np.asarray(click, float)
        inside = np.where(_inside_quads(self.q_px, c))[0] if len(self.q_px) else []
        o, r = self.cam.ray(c); best, bd = None, np.inf
        for i in inside:
            q = self.q_world[i]; n = np.cross(q[1] - q[0], q[3] - q[0]); den = n @ r
            dd = ((q[0] - o) @ n) / den if abs(den) > 1e-12 else np.inf
            if 0 < dd < bd:
                best, bd = i, dd
        return best

    @staticmethod
    def _choose(d, tol, part, z, focused, tie_px):
        ok = np.where(np.isfinite(d) & (d <= tol))[0]
        if len(ok) == 0:
            return None
        ok = ok[np.argsort(d[ok], kind="stable")]
        close = ok[d[ok] - d[ok[0]] < tie_px]
        amb = len(close) > 1
        if focused is not None and (part[close] == focused).any():
            close = close[part[close] == focused]
        i = close[np.argmin(z[close])]
        return int(i), bool(amb)


def _inside_quads(Q, c):
    e = np.roll(Q, -1, 1) - Q; rel = c[None, None, :] - Q
    cr = e[..., 0] * rel[..., 1] - e[..., 1] * rel[..., 0]
    return (cr >= 0).all(1) | (cr <= 0).all(1)


def _ray_tris(o, r, T):
    v0, v1, v2 = T[:, 0], T[:, 1], T[:, 2]
    e1, e2 = v1 - v0, v2 - v0
    p = np.cross(r, e2); det = (e1 * p).sum(1)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1.0 / np.where(ok, det, 1), 0)
    s = o - v0; u = (s * p).sum(1) * inv
    q = np.cross(s, e1); v = (q * r).sum(1) * inv
    t = (e2 * q).sum(1) * inv
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0)
    return float(t[hit].min()) if hit.any() else np.inf
