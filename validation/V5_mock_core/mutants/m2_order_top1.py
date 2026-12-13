"""Mutant 2: Ranking.order contains only the recommended method."""
from mutants._base import *  # noqa: F401,F403
from mutants._base import _m
def rank_methods(mesh, options=None):
    r = _m.rank_methods(mesh, options); r.order = r.order[:1]; return r
def rank_methods_batch(meshes, options=None):
    return [rank_methods(m) if not isinstance(x, _m.CoreError) else x for m, x in zip(meshes, _m.rank_methods_batch(meshes))]
