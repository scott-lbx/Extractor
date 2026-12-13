"""Mutant 3: preview weights not normalized (rows do not sum to 1)."""
from mutants._base import *  # noqa: F401,F403
from mutants._base import _m
def bind(mesh, proxy, options=None, progress=None, cancel=None):
    b = _m.bind(mesh, proxy, options, progress, cancel); b.preview.data = b.preview.data * 1.1; return b
