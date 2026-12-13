"""Mutant 4: OB corners in a different order (upper/lower interleaved)."""
from mutants._base import *  # noqa: F401,F403
from mutants._base import _m, np
_P = [0, 4, 1, 5, 2, 6, 3, 7]
def extract(mesh, method, options=None, progress=None, cancel=None):
    p = _m.extract(mesh, method, options, progress, cancel)
    if p.method == "OB":
        p.points = p.points[_P]; p.roles = [p.roles[i] for i in _P]
    return p
