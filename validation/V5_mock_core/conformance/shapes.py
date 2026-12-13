"""Synthetic test shapes (no external triangulation engine needed). All closed shapes are watertight
with outward, consistent winding. Units: mm-like magnitudes, Z up."""
import numpy as np
import trimesh


def _clean(V, F):
    m = trimesh.Trimesh(np.asarray(V, float), np.asarray(F, np.int64), process=True)
    m.fix_normals()
    return np.asarray(m.vertices, np.float64), np.asarray(m.faces, np.int32)


def box(ex=(400.0, 500.0, 450.0), center=(0.0, 0.0, 225.0), rot_z_deg=0.0):
    m = trimesh.creation.box(extents=ex)
    T = trimesh.transformations.rotation_matrix(np.radians(rot_z_deg), [0, 0, 1])
    T[:3, 3] = center
    m.apply_transform(T)
    return np.asarray(m.vertices, np.float64), np.asarray(m.faces, np.int32)


def cylinder(r=20.0, h=700.0, sections=32):
    m = trimesh.creation.cylinder(radius=r, height=h, sections=sections)
    m.apply_translation([0, 0, h / 2])
    return np.asarray(m.vertices, np.float64), np.asarray(m.faces, np.int32)


def plate(ex=(600.0, 400.0, 18.0)):
    return box(ex, center=(0, 0, 450.0))


def extrude_fan(poly2d, height):
    """Extrude a simple polygon that is star-shaped w.r.t. its first vertex (fan triangulation)."""
    P = np.asarray(poly2d, float)
    if _area(P) < 0:
        P = P[::-1]
    n = len(P)
    V = np.vstack([np.c_[P, np.zeros(n)], np.c_[P, np.full(n, height)]])
    F = []
    for i in range(1, n - 1):
        F.append([0, i + 1, i]); F.append([n, n + i, n + i + 1])
    for i in range(n):
        j = (i + 1) % n
        F.append([i, j, n + j]); F.append([i, n + j, n + i])
    return _clean(V, F)


def _area(P):
    x, y = P[:, 0], P[:, 1]
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)


def l_shape():
    return extrude_fan([(0, 0), (400, 0), (400, 60), (60, 60), (60, 500), (0, 500)], 40.0)


def bent_tube(R=300.0, r=15.0, n_path=24, n_ring=12):
    th = np.linspace(0, np.pi / 2, n_path)
    ph = np.linspace(0, 2 * np.pi, n_ring, endpoint=False)
    V = []
    for t in th:
        c = np.array([R * np.cos(t), 0.0, R * np.sin(t)])
        tang = np.array([-np.sin(t), 0.0, np.cos(t)])
        a = np.array([np.cos(t), 0.0, np.sin(t)]); b = np.cross(tang, a)
        for p in ph:
            V.append(c + r * (np.cos(p) * a + np.sin(p) * b))
    V = np.array(V)
    F = []
    for i in range(n_path - 1):
        for j in range(n_ring):
            a0, a1 = i * n_ring + j, i * n_ring + (j + 1) % n_ring
            b0, b1 = a0 + n_ring, a1 + n_ring
            F += [[a0, b0, b1], [a0, b1, a1]]
    c0 = len(V); V = np.vstack([V, [R, 0, 0], [0, 0, R]]); c1 = c0 + 1
    last = (n_path - 1) * n_ring
    for j in range(n_ring):
        F.append([c0, j, (j + 1) % n_ring]); F.append([c1, last + (j + 1) % n_ring, last + j])
    return _clean(V, F)


def open_box():
    V, F = box()
    return V, F[2:]   # remove one face (2 triangles) -> not watertight


def collinear():
    V = np.c_[np.linspace(0, 100, 6), np.zeros(6), np.zeros(6)]
    F = np.array([[0, 1, 2], [2, 3, 4], [3, 4, 5]], np.int32)
    return V, F


def dense_capsule(target=15000):
    k = int(np.sqrt(target)) + 1
    m = trimesh.creation.capsule(height=600.0, radius=40.0, count=[k, k])
    return np.asarray(m.vertices, np.float64), np.asarray(m.faces, np.int32)


CLOSED = {"box": box, "cylinder": cylinder, "plate": plate, "l_shape": l_shape, "bent_tube": bent_tube}
