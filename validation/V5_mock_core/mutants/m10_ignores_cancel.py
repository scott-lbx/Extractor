"""Mutant 10: ignores the cancel event."""
from mutants._base import *  # noqa: F401,F403
from mutants._base import _m
def extract(mesh, method, options=None, progress=None, cancel=None):
    return _m.extract(mesh, method, options, progress, None)
def bind(mesh, proxy, options=None, progress=None, cancel=None):
    return _m.bind(mesh, proxy, options, progress, None)
