"""Evaluation package: B2 baselines, perturbations, vision injection, and paired summary table."""

from aigeo.eval.baseline_b2 import run_b2_t04, run_b2_t05, run_b2_t09
from aigeo.eval.perturb import (
    build_narrow_room_scene,
    inject_floating_thin_frame,
    merge_parts_into_one,
    rigid_transform_scene,
)
from aigeo.eval.table import generate_summary_markdown
from aigeo.eval.vision_injection import build_vision_injection_suite, evaluate_vision_suite

__all__ = [
    "build_narrow_room_scene",
    "build_vision_injection_suite",
    "evaluate_vision_suite",
    "generate_summary_markdown",
    "inject_floating_thin_frame",
    "merge_parts_into_one",
    "rigid_transform_scene",
    "run_b2_t04",
    "run_b2_t05",
    "run_b2_t09",
]
