"""Mutant 5: deform accumulates the previous call (not a pure function)."""
from mutants._base import *  # noqa: F401,F403
from mutants._base import _m
def deform(binding, control_points):
    r = _m.deform(binding, control_points); binding.state["V0"] = r.vertices.copy(); return r
