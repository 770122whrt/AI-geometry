"""Geometry I/O layer (desensitized world-space triangle meshes across GLB, USD, IFC)."""

from aigeo.io.formats import (
    ModelFormat,
    extract_official_model,
    load_ifc,
    load_scene,
    load_usd,
)
from aigeo.io.glb import (
    GLTF_UP_AXIS,
    RawPart,
    RawScene,
    extract_official_glb,
    load_glb,
    part_signature,
)

__all__ = [
    "GLTF_UP_AXIS",
    "ModelFormat",
    "RawPart",
    "RawScene",
    "extract_official_glb",
    "extract_official_model",
    "load_glb",
    "load_ifc",
    "load_scene",
    "load_usd",
    "part_signature",
]
