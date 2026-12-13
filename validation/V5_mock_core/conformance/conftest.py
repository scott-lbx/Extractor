"""Conformance tests for the core layer API (核心層 API 介面規格書 v0.2).

Run against the mock (default):     pytest validation/V5_mock_core/conformance
Run against the delivered package:  pytest validation/V5_mock_core/conformance --core mpd_core
(or set the environment variable MPD_CORE_MODULE=mpd_core)
"""
import importlib
import os
import sys
from dataclasses import dataclass

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))   # makes mpd_core_mock importable

import shapes  # noqa: E402

METHODS = ("M", "OB", "SL", "CA")
ROLES = {"M": {"centerline_end", "centerline_node"}, "OB": {"upper_anchor", "lower_anchor"},
         "SL": {"silhouette_vertex"}, "CA": {"medial_site"}}


def pytest_addoption(parser):
    parser.addoption("--core", default=os.environ.get("MPD_CORE_MODULE", "mpd_core_mock"),
                     help="module name of the core package under test")


def pytest_configure(config):
    config.addinivalue_line("markers", "perf: performance targets of spec section 9")
    config.addinivalue_line("markers", "spec(item): spec reference, e.g. 12.2-7 or 7.2")


@pytest.fixture(scope="session")
def core(request):
    return importlib.import_module(request.config.getoption("--core"))


@pytest.fixture(scope="session")
def core_name(request):
    return request.config.getoption("--core")


@dataclass
class _MeshInput:  # used only if the package under test does not export MeshInput
    part_id: str
    vertices: np.ndarray
    faces: np.ndarray
    units: str = "mm"
    tolerance: float = 0.01


def mk(core, VF, part_id="part-0001", units="mm", tolerance=0.01):
    V, F = VF
    cls = getattr(core, "MeshInput", _MeshInput)
    return cls(part_id=part_id, vertices=np.array(V, np.float64), faces=np.array(F, np.int32), units=units,
               tolerance=tolerance)


def diag(V):
    return float(np.linalg.norm(np.max(V, 0) - np.min(V, 0)))


def csr(core_binding):
    from scipy import sparse
    pw = core_binding.preview
    return sparse.csr_matrix((pw.data, pw.indices, pw.indptr), shape=tuple(pw.shape))


@pytest.fixture(scope="session")
def closed_meshes(core):
    return {k: mk(core, f(), part_id="part-%s" % k) for k, f in shapes.CLOSED.items()}


def code_of(excinfo):
    return getattr(excinfo.value, "code", None)
