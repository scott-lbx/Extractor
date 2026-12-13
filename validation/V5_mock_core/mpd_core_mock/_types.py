"""Data types of the core API (spec v0.2 section 4, 7.1, 8). Python 3.9 compatible."""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

METHODS = ("M", "OB", "SL", "CA")

ERROR_CODES = (
    "INVALID_MESH", "NOT_WATERTIGHT", "DEGENERATE_GEOMETRY", "TOO_LARGE", "UNSUPPORTED_METHOD",
    "MODEL_NOT_LOADED", "MODEL_SCHEMA_MISMATCH", "BINDING_MISMATCH", "CANCELLED", "INTERNAL",
)


class CoreError(Exception):
    """The single exception type of the core layer (spec section 8)."""

    def __init__(self, code: str, message: str = "", part_id: Optional[str] = None,
                 details: Optional[Dict[str, Any]] = None):
        if code not in ERROR_CODES:
            raise ValueError("unknown error code %r" % code)
        super().__init__("[%s] %s" % (code, message))
        self.code = code
        self.message = message
        self.part_id = part_id
        self.details = dict(details or {})


@dataclass
class MeshInput:
    part_id: str
    vertices: np.ndarray            # float64 (N, 3)
    faces: np.ndarray               # int32 (M, 3)
    units: str = "mm"
    tolerance: float = 0.01


@dataclass
class ApiInfo:
    api_version: str
    package_version: str
    model_version: str
    feature_names: List[str]
    methods: List[str]
    functions: Dict[str, str] = field(default_factory=dict)   # spec F-number -> function name (see spec issue list)


@dataclass
class Ranking:
    part_id: str
    scores: Dict[str, float]
    order: List[str]
    recommended: str
    baseline: str
    ca_adjusted: bool
    features: np.ndarray
    feature_names: List[str]
    model_version: str


@dataclass
class Proxy:
    part_id: str
    method: str
    points: np.ndarray              # float64 (P, 3)
    edges: np.ndarray               # int32 (E, 2)
    roles: List[str]
    radii: Optional[np.ndarray]
    control_indices: np.ndarray     # int32 (K,)
    closed: bool
    implementation: str
    meta: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PreviewWeights:
    format: str
    shape: Tuple[int, int]
    indptr: np.ndarray
    indices: np.ndarray
    data: np.ndarray
    exact: bool
    max_error_hint: Optional[float] = None


@dataclass
class Binding:
    binding_id: str
    part_id: str
    method: str
    vertex_count: int
    control_rest: np.ndarray        # float64 (K, 3)
    preview: PreviewWeights
    state: Any = None


@dataclass
class DeformResult:
    part_id: str
    vertices: np.ndarray
    faces: Optional[np.ndarray]
    topology_changed: bool
    warnings: List[str] = field(default_factory=list)


@dataclass
class MethodInfo:
    code: str
    name: str
    description: str
    requires_watertight: bool
    preview_exact: bool
    default_n_controls: int
