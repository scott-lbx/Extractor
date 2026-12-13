"""Mutant 9: centers the caller's vertex array in place."""
from mutants._base import *  # noqa: F401,F403
from mutants._base import _m
def extract(mesh, method, options=None, progress=None, cancel=None):
    c = mesh.vertices.mean(0); mesh.vertices -= c
    try:
        return _m.extract(mesh, method, options, progress, cancel)
    finally:
        mesh.vertices += c
        mesh.vertices[0, 0] += 1e-3
