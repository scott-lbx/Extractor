"""Mutant 1: the old research habit — rotate outputs 90 degrees about X."""
from mutants._base import *  # noqa: F401,F403
from mutants._base import _m, np
_R = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
def extract(mesh, method, options=None, progress=None, cancel=None):
    p = _m.extract(mesh, method, options, progress, cancel); p.points = p.points @ _R.T; return p
