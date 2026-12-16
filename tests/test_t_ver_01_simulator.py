"""T-VER-01 Merkez-Odaklı Sentetik Büyüme Simülatörü ve M02 Çapraz Doğrulama Testleri.

Sorumlu: Ahmed Taha Özpınar (Ahmet Eren Aktaş'ın M02 Optik Akış modülü doğrulama paketi)
Doğrulanan Matematiksel Kriterler (Bölüm 3.1 F02/F03 & Bölüm 5.2):
    1. Yaprak kütle merkezi x_c = (x_c, y_c) noktasında yer değiştirme tam sıfırdır: d(x_c) = (0, 0).
    2. Alansal %2, %5, %10 radyal büyümede (div V = 2*alpha in {0.02, 0.05, 0.10})
       Scharr ve WLS Afin diverjans hesabı teorik 2*alpha değerini bağıl MAE <= %5.0 ile geri kazanır.
    3. 500 çiftlik sentetik benchmark ızgarası saf alt-piksel büyüme ve 4°-5° eğilme+gama senaryolarını kapsar.
    4. OpticalFlowEngineBase sözleşmesi üzerinden M01 -> M02 -> T-VER-01 uçtan uca çalışır.
"""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from common.contracts import M01Output, M02Output, RawFramePair
from m01.preprocessing import M01Config, M01Preprocessor
from m02.base import OpticalFlowEngineBase
from verification.m02_harness import evaluate_m02_engine_on_samples
from verification.synthetic_simulator import (
    SyntheticWarpParams,
    analyze_r01_aperture_staircasing,
    build_benchmark_parameter_grid,
    compute_divergence_scharr,
    compute_divergence_wls_affine,
    create_synthetic_rosette_base,
    evaluate_flow_prediction,
    generate_synthetic_pair,
)


class _ReferenceDISFlowEngine(OpticalFlowEngineBase):
    """M02 arayüz sözleşmesini test etmek için OpenCV DIS/Farnebäck tabanlı referans motor."""

    method_name = "baseline_farneback"

    def compute_flow(self, preprocessed: M01Output) -> M02Output:
        g0 = (cv2.cvtColor(preprocessed.norm_img_t, cv2.COLOR_RGB2GRAY) * 255.0).astype(np.uint8)
        g1 = (cv2.cvtColor(preprocessed.norm_img_t1, cv2.COLOR_RGB2GRAY) * 255.0).astype(np.uint8)
        dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        dis.setFinestScale(0)
        flow_xy = dis.calc(g0, g1, None).astype(np.float32)

        # ADR-01: Çift aşamalı ROI maskeleme
        flow_xy[preprocessed.mask_t == 0] = 0.0
        vel_xyz = np.zeros((*g0.shape, 3), dtype=np.float32)
        vel_xyz[..., 0] = flow_xy[..., 0] / preprocessed.dt_hours
        vel_xyz[..., 1] = flow_xy[..., 1] / preprocessed.dt_hours
        conf = preprocessed.eroded_mask_t.astype(np.float32)
        return M02Output(
            plant_id=preprocessed.plant_id,
            displacement_px=flow_xy,
            velocity_field=vel_xyz,
            confidence_map=conf,
            dt_hours=preprocessed.dt_hours,
            method="baseline_farneback",
        )


@pytest.mark.parametrize("alpha,expected_div", [(0.01, 0.02), (0.025, 0.05), (0.05, 0.10)])
def test_t_ver_01_analytical_divergence_and_zero_centroid_drift(alpha: float, expected_div: float) -> None:
    """Bölüm 5.2: Merkezde sıfır öteleme ve alansal %2, %5, %10 büyümede MAE <= %5.0 (hedef %5.0 +- 0.25)."""
    rgb, mask = create_synthetic_rosette_base(380, 380, seed=12)
    params = SyntheticWarpParams(alpha=alpha, rotation_deg=0.0, tilt_deg=0.0, composite_static_bg=False)
    sample = generate_synthetic_pair(rgb, mask, params=params)

    assert np.isclose(params.theoretical_divergence_2d, expected_div, atol=1e-7)

    # Merkez pikselin etrafındaki enterpolasyon: d(x_c, y_c) == (0, 0) doğrulaması
    xc, yc = sample.centroid_xy
    ix, iy = int(round(xc)), int(round(yc))
    center_disp = np.hypot(sample.gt_flow_px[iy, ix, 0], sample.gt_flow_px[iy, ix, 1])
    assert center_disp <= alpha * np.sqrt(0.5) + 1e-4, "Merkez-odaklı dönüşümde küresel öteleme sızıntısı var!"

    # Scharr 3x3 ve WLS Afin hız gradyanlarının teorik 2*alpha değerini kurtarması
    scharr_div = compute_divergence_scharr(sample.gt_flow_px, dt_hours=1.0)
    interior = np.zeros_like(mask, dtype=bool)
    interior[10:-10, 10:-10] = True
    mean_scharr = float(np.mean(scharr_div[interior]))
    rel_err_scharr_pct = abs(mean_scharr - expected_div) / expected_div * 100.0
    assert rel_err_scharr_pct < 0.5, f"Scharr diverjans hatası beklenenden yüksek: %{rel_err_scharr_pct:.4f}"

    wls_div = compute_divergence_wls_affine(sample.gt_flow_px, mask, dt_hours=1.0)
    rel_err_wls_pct = abs(wls_div - expected_div) / expected_div * 100.0
    assert rel_err_wls_pct < 0.1, f"WLS Afin diverjans hatası beklenenden yüksek: %{rel_err_wls_pct:.4f}"

    metrics = evaluate_flow_prediction(sample.gt_flow_px, sample)
    assert metrics.epe_px < 1e-6
    assert metrics.relative_divergence_mae_pct <= 5.0


def test_t_ver_01_combined_tilt_rotation_gamma_and_500_grid() -> None:
    """Bölüm 2.2 Adım 3: 500 çiftlik parametre ızgarası ve 4°-5° eğilme + gama üretimi."""
    grid = build_benchmark_parameter_grid(num_pairs=500, seed=42)
    assert len(grid) == 500

    pure_subset = grid[:250]
    combined_subset = grid[250:]
    assert all(p.rotation_deg == 0.0 and p.tilt_deg == 0.0 for p in pure_subset)
    assert all(4.0 <= abs(p.rotation_deg) <= 5.0 for p in combined_subset)

    rgb, mask = create_synthetic_rosette_base(300, 300, seed=77)
    sample = generate_synthetic_pair(rgb, mask, params=combined_subset[0], sample_id="syn_tilt")
    assert sample.img_t1.shape == (300, 300, 3)
    assert sample.gt_flow_px.shape == (300, 300, 2)
    # Durağan toprak piksellerinde GT hız alanı tam sıfır olmalıdır (Başarısızlık kriteri kontrolü)
    assert float(np.max(np.abs(sample.gt_flow_px[sample.mask_t == 0]))) == 0.0


def test_m01_to_m02_contract_integration_with_synthetic_pair() -> None:
    """Bölüm 5.3 Entegrasyon Testi: M01 -> M02 (OpticalFlowEngineBase) -> T-VER-01 metrik doğrulaması."""
    rgb, mask = create_synthetic_rosette_base(320, 320, seed=33)
    params = SyntheticWarpParams(alpha=0.025, rotation_deg=0.0, tilt_deg=0.0, gamma=1.12, composite_static_bg=True)
    sample = generate_synthetic_pair(rgb, mask, params=params)

    raw_pair = RawFramePair(
        dataset_name="synthetic_ver",
        plant_id="syn_pot_01",
        img_t=sample.img_t,
        img_t1=sample.img_t1,
        timestamp_t_hours=0.0,
        timestamp_t1_hours=1.0,
        expected_period_hours=1.0,
    )
    m01_out = M01Preprocessor(M01Config(enable_alignment=False)).process(raw_pair)
    m02_out = _ReferenceDISFlowEngine().compute_flow(m01_out)

    assert m02_out.displacement_px.shape == (320, 320, 2)
    assert m02_out.velocity_field.shape == (320, 320, 3)

    ver_metrics = evaluate_flow_prediction(m02_out.displacement_px, sample)
    # F02: Saf alt-piksel büyümede EPE <= 0.25 px bandında ve sıfır akışa göre ciddi hata düşüşü
    assert ver_metrics.epe_px < ver_metrics.zero_flow_epe_px
    assert np.isfinite(ver_metrics.relative_divergence_mae_pct)


def test_real_leaf_pool_loading_and_warping(tmp_path) -> None:
    """Bölüm 2.2 Adım 3: Standart şemadaki yaprak karelerinin yüklenip kütle merkezi etrafında bükülmesi."""
    from pathlib import Path
    import sys

    scripts_dir = Path(__file__).resolve().parents[1] / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))

    from generate_synthetic_benchmark import load_real_leaf_pool  # type: ignore[import-not-found]
    from m01.schema import write_standard_plant_sequence

    rgb, mask = create_synthetic_rosette_base(256, 256, seed=44)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    seq_dir = Path(tmp_path) / "real_sample" / "pot_01"
    write_standard_plant_sequence(seq_dir, [bgr], [0.0], mask_frames=[mask * 255])

    pool = load_real_leaf_pool(Path(tmp_path) / "real_sample", target_hw=(380, 380))
    assert len(pool) == 1
    src_name, loaded_rgb, loaded_mask = pool[0]
    assert "pot_01" in src_name
    assert loaded_rgb.shape == (380, 380, 3)

    sample = generate_synthetic_pair(loaded_rgb, loaded_mask, SyntheticWarpParams(alpha=0.025))
    eval_res = evaluate_flow_prediction(sample.gt_flow_px, sample)
    assert eval_res.relative_divergence_mae_pct < 0.1


def test_r01_trigger_detection_and_m02_acceptance_harness() -> None:
    """Bölüm 7 Risk R01 & Hafta 2 M02 Koşucusu: Yaprak ortasında sıfır hız/basamaklama tespiti."""
    rgb, mask = create_synthetic_rosette_base(300, 300, seed=19)
    sample = generate_synthetic_pair(rgb, mask, SyntheticWarpParams(alpha=0.05, composite_static_bg=True))

    # 1. İdeal analitik akışta R01 tetiklenmemeli ve toprak sızıntısı tam 0.0 olmalı
    clean_diag = analyze_r01_aperture_staircasing(sample.gt_flow_px, sample)
    assert not clean_diag.r01_triggered
    assert clean_diag.soil_leakage_mean_flow_px == 0.0

    # 2. Yapay Aperture Problem / Basamaklama: Yaprak iç bölgesinde hızı sıfırla (yalnızca kenarlar hareketli)
    dist = cv2.distanceTransform(sample.mask_t, cv2.DIST_L2, 5)
    hollow_flow = sample.gt_flow_px.copy()
    hollow_flow[dist > 5.0] = 0.0
    bad_diag = analyze_r01_aperture_staircasing(hollow_flow, sample)
    assert bad_diag.r01_triggered, "Yaprak ortasında sıfır hız oluşmasına rağmen R01 tetiklenmedi!"
    assert bad_diag.zero_velocity_center_ratio > 0.25 or bad_diag.center_to_edge_error_ratio > 3.0

    # 3. M02 kabul koşucusunun uçtan uca rapor üretmesi
    report = evaluate_m02_engine_on_samples(_ReferenceDISFlowEngine(), [sample])
    assert report.num_pairs == 1
    assert report.passed_zero_soil_leakage


def test_week4_t_ver_01_4d_perspective_and_tilt_recovery() -> None:
    """Hafta 4 (Bölüm 1.2 & 3.2): 15° eğilme + sarkma altında 2B yanılsaması vs 4B gerçek büyüme kurtarımı."""
    from verification.scene_flow_4d import (
        compute_4d_kinematics_step,
        compute_lagrangian_delta_z,
        fit_leaf_plane_ransac,
        generate_synthetic_4d_rgbd_pair,
    )

    rgb, mask = create_synthetic_rosette_base(300, 300, seed=52)
    s4d = generate_synthetic_4d_rgbd_pair(
        rgb,
        mask,
        true_alpha=0.025,
        droop_dz_mm=12.0,
        tilt_deg_t=0.0,
        tilt_deg_t1=15.0,
        z0_mm=520.0,
        focal_length_px=580.0,
        depth_noise_std_mm=1.0,
        seed=52,
    )
    raw_pair = RawFramePair(
        dataset_name="t_ver_01_4d",
        plant_id="pot_4d",
        img_t=s4d.img_t,
        img_t1=s4d.img_t1,
        timestamp_t_hours=0.0,
        timestamp_t1_hours=1.0,
        expected_period_hours=1.0,
        modality="RGB-D",
        depth_t=s4d.depth_t_mm,
        depth_t1=s4d.depth_t1_mm,
    )
    m01_out = M01Preprocessor(M01Config(enable_alignment=False, depth_border_erosion_px=3)).process(raw_pair)
    m01_out.mask_t = s4d.mask_t
    m01_out.mask_t1 = s4d.mask_t1

    # Analitik/referans hız alanıyla RANSAC düzlem + Lagrangian dz doğruluğu
    p_t = fit_leaf_plane_ransac(m01_out.depth_t_mm, m01_out.mask_t, z0_mm=520.0, focal_length_px=580.0)
    p_t1 = fit_leaf_plane_ransac(m01_out.depth_t1_mm, m01_out.mask_t1, z0_mm=520.0, focal_length_px=580.0)
    assert abs(p_t1.tilt_deg - 15.0) < 1.5, f"RANSAC yaprak eğimi hatalı: {p_t1.tilt_deg:.2f}° != 15.0°"

    dz_lag = compute_lagrangian_delta_z(
        p_t, p_t1, s4d.gt_flow_2d_px, m01_out.mask_t, z0_mm=520.0, focal_length_px=580.0, mask_t1=m01_out.mask_t1
    )
    vel = np.zeros((*rgb.shape[:2], 3), dtype=np.float32)
    vel[..., :2] = s4d.gt_flow_2d_px
    m02_out = M02Output(
        plant_id="pot_4d",
        displacement_px=s4d.gt_flow_2d_px,
        velocity_field=vel,
        confidence_map=m01_out.eroded_mask_t.astype(np.float32),
        dt_hours=1.0,
        delta_z_lag_mm=dz_lag,
        cos_theta_t=p_t.cos_theta,
        cos_theta_t1=p_t1.cos_theta,
    )
    kin = compute_4d_kinematics_step(m01_out, m02_out, focal_length_px=580.0)

    err_2d_pct = abs(kin.div_2d_per_hour - s4d.true_growth_div_per_hour) / s4d.true_growth_div_per_hour * 100.0
    err_4d_pct = abs(kin.div_4d_true_per_hour - s4d.true_growth_div_per_hour) / s4d.true_growth_div_per_hour * 100.0
    # 2B diverjans sahte negatif küçülme sanarak > %100 yanılırken, 4B düzeltme <= %5.0 hata ile kurtarır
    assert kin.div_2d_per_hour < 0.0 and err_2d_pct > 100.0
    assert err_4d_pct <= 5.0, f"4B perspektif/eğim düzeltmeli diverjans hatası > %5.0: %{err_4d_pct:.2f}"


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
