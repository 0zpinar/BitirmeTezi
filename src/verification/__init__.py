"""Sentetik Doğrulama (Verification / T-VER-01, R01 & 4B Sahne Akışı) paketi."""

from verification.m02_harness import (
    M02AcceptanceReport,
    evaluate_m02_engine_on_samples,
)
from verification.scene_flow_4d import (
    Kinematics4DStepMetrics,
    PlaneFitResult,
    Synthetic4DPairSample,
    compute_4d_kinematics_step,
    compute_lagrangian_delta_z,
    fit_leaf_plane_ransac,
    generate_synthetic_4d_rgbd_pair,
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
    "Kinematics4DStepMetrics",
    "M02AcceptanceReport",
    "PlaneFitResult",
    "R01Diagnostics",
    "Synthetic4DPairSample",
    "SyntheticPairSample",
    "SyntheticWarpParams",
    "VerificationMetrics",
    "analyze_r01_aperture_staircasing",
    "build_benchmark_parameter_grid",
    "build_centered_homography",
    "compute_4d_kinematics_step",
    "compute_divergence_scharr",
    "compute_divergence_wls_affine",
    "compute_lagrangian_delta_z",
    "compute_leaf_centroid",
    "create_synthetic_rosette_base",
    "evaluate_flow_prediction",
    "evaluate_m02_engine_on_samples",
    "fit_leaf_plane_ransac",
    "generate_synthetic_4d_rgbd_pair",
    "generate_synthetic_pair",
]
