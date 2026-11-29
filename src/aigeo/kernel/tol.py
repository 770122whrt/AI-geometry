"""Centralized numerical tolerances for the geometry kernel (SI units: meters, radians)."""

from __future__ import annotations

import math

LEN_TOL: float = 1e-3  # 1 mm (FAQ #10)
SURFACE_CONTACT_EPS_M: float = 1e-6  # geometric contact after failed solid reconstruction
REL_TOL: float = 3e-3  # 0.3% relative tolerance for sphere mesh vs ideal (FAQ #10)
ANG_RES_DEG: float = 0.1  # 0.1 deg angular resolution (FAQ #10)
ANG_TOL_RAD: float = math.radians(ANG_RES_DEG)
AREA_EPS: float = 1e-6  # 1 mm^2
VOL_EPS: float = 1e-7  # 0.1 cm^3
NORMAL_DOT_TOL: float = 0.995  # ~5.7 deg for grouping coplanar normals
STRICT_NORMAL_DOT: float = 0.9998  # ~1.1 deg for parallel/perpendicular planes
