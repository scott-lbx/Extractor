"""Mutant 6: when CA fails it silently returns an OB proxy instead of raising."""
from mutants._base import *  # noqa: F401,F403
from mutants._base import _m
def extract(mesh, method, options=None, progress=None, cancel=None):
    try:
        return _m.extract(mesh, method, options, progress, cancel)
    except _m.CoreError as e:
        if e.code == "NOT_WATERTIGHT":
            return _m.extract(mesh, "OB", options, progress, cancel)
        raise
