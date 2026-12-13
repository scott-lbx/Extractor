"""Mutant 8: a hard-coded size constant in mm (like the old CA dilation = 5)."""
from mutants._base import *  # noqa: F401,F403
from mutants._base import _m, np
def extract(mesh, method, options=None, progress=None, cancel=None):
    p = _m.extract(mesh, method, options, progress, cancel); p.points = p.points + np.array([0, 0, 5.0]); return p
