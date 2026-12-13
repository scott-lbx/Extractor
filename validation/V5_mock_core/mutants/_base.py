"""Helpers for mutants: each mutant re-exports the mock and breaks exactly one rule of the spec."""
import copy
import numpy as np
from mpd_core_mock import *  # noqa: F401,F403
import mpd_core_mock as _m
