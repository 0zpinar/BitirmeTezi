"""Sentetik Doğrulama (Verification / T-VER-01 & R01) paketi."""

from verification.m02_harness import (
    M02AcceptanceReport,
    evaluate_m02_engine_on_samples,
)
from verification.synthetic_simulator import (
    R01Diagnostics,
    SyntheticPairSample,
    SyntheticWarpParams,
    VerificationMetrics,
    analyze_r01_aperture_staircasing,
    build_benchmark_parameter_grid,
    build_centered_homography,
    compute_divergence_scharr,
    compute_divergence_wls_affine,
    compute_leaf_centroid,
    create_synthetic_rosette_base,
    evaluate_flow_prediction,
    generate_synthetic_pair,
)

__all__ = [
    "M02AcceptanceReport",
    "R01Diagnostics",
    "SyntheticPairSample",
    "SyntheticWarpParams",
    "VerificationMetrics",
    "analyze_r01_aperture_staircasing",
    "build_benchmark_parameter_grid",
    "build_centered_homography",
    "compute_divergence_scharr",
    "compute_divergence_wls_affine",
    "compute_leaf_centroid",
    "create_synthetic_rosette_base",
    "evaluate_flow_prediction",
    "evaluate_m02_engine_on_samples",
    "generate_synthetic_pair",
]
