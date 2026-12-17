"""Hafta 5 Ara Savunma MVP: M01 -> M02 -> M03 -> M04 Uçtan Uca Entegrasyon, Green Teoremi ve F05 Testleri.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
Kapsanan Doğrulama Kapıları (Rapor Bölüm 3.1, 4.1, 4.2 ADR-04, 5.1 Adım 5 & 5.3):
    - T-VER-02 / ADR-04: Örtüşmeyen (C=1) üst yapraklarda B-spline/poligonal Green sınır akısı uyumu >= %95.
    - T-VER-01 (PR #2 M02 Entegrasyonu): TVL1Engine ile saf EPE <= 0.20 px, eğilme EPE <= 1.25 px, MAE <= %5.0.
    - T-SYS-01 / F05: Sabit tohum (seed=42) ile M01->M02->M03->M04 ardışık 2 koşuda %100 özdeş SHA-256 çıktısı.
    - T-ROB-01 (M03 & M04 Fail-Safe): Düşük güven (< %50 -> WARN_LOW_CONFIDENCE & R06), gece boşluğu ve NaN reddi.
"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

import cv2
import numpy as np
import pytest

from common.contracts import M01Output, M02Output
from common.errors import (
    ERR_RESOLUTION_MISMATCH,
    WARN_LOW_CONFIDENCE,
    CorruptInputError,
    PlantKinematicsError,
)
from m01.schema import safe_imread, write_standard_plant_sequence
from m02.engines import TVL1Engine
from verification.m02_harness import evaluate_m02_engine_on_samples
from verification.mvp_pipeline import (
    DeterministicMVPReporter,
    MVP4DKinematicsAnalyzer,
    benchmark_q01_hd_latency,
    compute_file_sha256,
    compute_polygonal_green_boundary_flux,
    render_24h_isophase_circadian_curve_png,
    render_green_theorem_verification_png,
    render_mvp_kinematic_heatmap_panel,
    run_plant_mvp_sequence,
)
from verification.scene_flow_4d import generate_synthetic_4d_rgbd_pair
from verification.synthetic_simulator import (
    SyntheticWarpParams,
    create_synthetic_rosette_base,
    generate_synthetic_pair,
)


def test_f03_adr04_polygonal_bspline_green_theorem_on_non_overlapping_leaves() -> None:
    """F03 & ADR-04: B-spline/poligonal Green teoremi (∬ div V dA == ∮ u dy - v dx) uyumu >= %95 olmalı."""
    _, mask = create_synthetic_rosette_base(320, 320, seed=17)
    yy, xx = np.mgrid[0:320, 0:320].astype(np.float32)
    cx, cy = 160.0, 160.0

    # Doğrusal büyüme + dönme + kayma hız alanı: div V = a1 + b2 = 0.030 + 0.020 = 0.050 saat^-1
    u_field = 0.030 * (xx - cx) - 0.045 * (yy - cy) + 1.25
    v_field = 0.045 * (xx - cx) + 0.020 * (yy - cy) - 0.80
    flow_px = np.zeros((320, 320, 2), dtype=np.float32)
    flow_px[..., 0][mask > 0] = u_field[mask > 0]
    flow_px[..., 1][mask > 0] = v_field[mask > 0]

    # Kısmi yaprak örtüşmesi senaryosu: Sağ alt kadrandaki bir lob C(x,y)=0 (örtüşmüş) işaretlenir
    conf = mask.astype(np.float32)
    conf[190:, 190:] = 0.0

    green = compute_polygonal_green_boundary_flux(
        flow_px,
        mask,
        confidence_map=conf,
        dt_hours=1.0,
        collar_px=2,
        smooth_sigma=1.5,
    )
    assert green.num_contours >= 1
    assert green.passed_95pct_gate and green.agreement_ratio >= 0.97, (
        f"Green teoremi sınır akısı uyumu yetersiz: {green.agreement_ratio:.4f} < 0.95"
    )
    rel_growth_err = abs(green.growth_rate_from_boundary_per_h - 0.050) / 0.050
    assert rel_growth_err <= 0.03, (
        f"R01 C-Planı sınır akısı büyüme hızı teorik 0.050 değerinden saptı: {green.growth_rate_from_boundary_per_h:.5f}"
    )


def test_pr2_merged_tvl1_engine_passes_t_ver_01_with_m01_pre_flow_isolation() -> None:
    """PR #2 Entegrasyon Testi: Ahmet Eren Aktaş'ın TVL1Engine sınıfı M01 ADR-01 izolasyonuyla tüm kapıları geçer."""
    rgb, mask = create_synthetic_rosette_base(256, 256, seed=42)
    samples = [
        generate_synthetic_pair(
            rgb,
            mask,
            SyntheticWarpParams(alpha=0.025, rotation_deg=0.0, tilt_deg=0.0, gamma=1.06, composite_static_bg=True),
            sample_id="pure_01",
        ),
        generate_synthetic_pair(
            rgb,
            mask,
            SyntheticWarpParams(alpha=0.025, rotation_deg=4.5, tilt_deg=4.0, gamma=0.92, composite_static_bg=True),
            sample_id="comb_01",
        ),
    ]
    report = evaluate_m02_engine_on_samples(TVL1Engine(), samples, pre_flow_roi_isolation=True)
    assert report.passed_f02_pure_epe, f"Saf EPE > 0.20 px: {report.pure_growth_mean_epe_px}"
    assert report.passed_f02_combined_epe, f"Eğilme EPE > 1.25 px: {report.combined_tilt_mean_epe_px}"
    assert report.passed_f03_divergence_mae, f"Diverjans MAE > %5.0: %{report.pure_growth_mean_div_mae_pct}"
    assert report.passed_zero_soil_leakage


def test_m01_to_m04_end_to_end_system_f05_determinism_and_night_gap_handling(tmp_path: Path) -> None:
    """F05 & Sistem Testi: M01->M02->M03->M04 uçtan uca akış, gece boşluğu, PNG üretimi ve %100 SHA-256 tekrarlanabilirliği."""
    rgb0, mask0 = create_synthetic_rosette_base(220, 220, seed=64)
    s4d_1 = generate_synthetic_4d_rgbd_pair(
        rgb0, mask0, true_alpha=0.025, droop_dz_mm=8.0, tilt_deg_t=0.0, tilt_deg_t1=8.0, dt_hours=4.0, seed=64
    )
    s4d_2 = generate_synthetic_4d_rgbd_pair(
        s4d_1.img_t1, s4d_1.mask_t1, true_alpha=0.020, droop_dz_mm=4.0, tilt_deg_t=8.0, tilt_deg_t1=10.0, dt_hours=4.0, seed=65
    )

    # 1) RGB-D dizisi: 0. kare bebek fide (<%1 alan -> M01 tarafından şeffaf atlanmalı), 1-2-3 geçerli kareler
    soil_bgr = np.full((220, 220, 3), 78, dtype=np.uint8)
    rgbd_dir = tmp_path / "komatsuna_mvp_p01"
    write_standard_plant_sequence(
        rgbd_dir,
        rgb_frames=[
            soil_bgr,
            cv2.cvtColor(s4d_1.img_t, cv2.COLOR_RGB2BGR),
            cv2.cvtColor(s4d_1.img_t1, cv2.COLOR_RGB2BGR),
            cv2.cvtColor(s4d_2.img_t1, cv2.COLOR_RGB2BGR),
        ],
        elapsed_hours=[0.0, 4.0, 8.0, 12.0],
        depth_frames=[
            s4d_1.depth_t_mm.astype(np.uint16),
            s4d_1.depth_t_mm.astype(np.uint16),
            s4d_1.depth_t1_mm.astype(np.uint16),
            s4d_2.depth_t1_mm.astype(np.uint16),
        ],
    )

    # 2) Gece boşluklu RGB dizisi: 0.00 sa, 0.25 sa, ardından gece boşluğu -> 24.00 sa, 24.25 sa
    rgb_dir = tmp_path / "aberystwyth_mvp_pot01"
    f_bgr0 = cv2.cvtColor(s4d_1.img_t, cv2.COLOR_RGB2BGR)
    f_bgr1 = cv2.cvtColor(s4d_1.img_t1, cv2.COLOR_RGB2BGR)
    write_standard_plant_sequence(
        rgb_dir,
        rgb_frames=[f_bgr0, f_bgr1, f_bgr0, f_bgr1],
        elapsed_hours=[0.0, 0.25, 24.0, 24.25],
    )

    rep_rgbd_a = run_plant_mvp_sequence(rgbd_dir, "komatsuna", "RGB-D", 4.0, flow_method="farneback", seed=42)
    rep_rgbd_b = run_plant_mvp_sequence(rgbd_dir, "komatsuna", "RGB-D", 4.0, flow_method="farneback", seed=42)
    rep_rgb = run_plant_mvp_sequence(rgb_dir, "aberystwyth", "RGB", 0.25, flow_method="farneback", seed=42)

    assert len(rep_rgbd_a.skipped_steps) == 1
    assert len(rep_rgbd_a.steps) == 2
    assert rep_rgbd_a.passed_green_95pct_gate

    # Gece boşluğu tespiti ve doğrudan It -> It+24sa eş-faz çifti üretimi
    assert len(rep_rgb.steps) == 2
    assert rep_rgb.steps[1].had_preceding_night_gap is True
    assert len(rep_rgb.isophase_24h_steps) >= 1

    # F05: 2 ardışık çalışmada JSON ve CSV çıktıları bit-bit (%100) aynı olmalı
    out_a = tmp_path / "out_run_a"
    out_b = tmp_path / "out_run_b"
    reporter = DeterministicMVPReporter()
    payload_a = {
        "seed": 42,
        "mean_4d": rep_rgbd_a.mean_div_4d_per_h,
        "green": rep_rgbd_a.mean_green_agreement_ratio,
        "timeseries_rows": [{**asdict(s), "warnings": ";".join(s.warnings)} for s in rep_rgbd_a.steps],
    }
    payload_b = {
        "seed": 42,
        "mean_4d": rep_rgbd_b.mean_div_4d_per_h,
        "green": rep_rgbd_b.mean_green_agreement_ratio,
        "timeseries_rows": [{**asdict(s), "warnings": ";".join(s.warnings)} for s in rep_rgbd_b.steps],
    }
    json_a = reporter.export_report(payload_a, out_a)
    json_b = reporter.export_report(payload_b, out_b)
    assert compute_file_sha256(json_a) == compute_file_sha256(json_b)
    assert compute_file_sha256(out_a / "mvp_timeseries_metrics.csv") == compute_file_sha256(
        out_b / "mvp_timeseries_metrics.csv"
    )

    # Görsel çıktıların (ısı haritası + Green + 24sa eş-faz eğrisi) bozuksuz üretilmesi
    assert rep_rgbd_a.representative_m01 is not None
    assert rep_rgbd_a.representative_m02 is not None
    assert rep_rgbd_a.representative_m03 is not None
    assert rep_rgbd_a.representative_green is not None

    p_heat = render_mvp_kinematic_heatmap_panel(
        rep_rgbd_a.representative_m01,
        rep_rgbd_a.representative_m02,
        rep_rgbd_a.representative_m03,
        rep_rgbd_a.representative_green,
        out_a / "heatmap.png",
    )
    p_green = render_green_theorem_verification_png(rep_rgbd_a.steps, out_a / "green.png", "p01")
    p_circ = render_24h_isophase_circadian_curve_png(rep_rgbd_a, rep_rgb, out_a / "circadian.png")

    for img_p in (p_heat, p_green, p_circ):
        loaded = safe_imread(img_p)
        assert loaded.ndim == 3 and loaded.shape[0] >= 400 and loaded.shape[1] >= 900


def test_m03_and_m04_fail_safe_on_low_confidence_and_nan_metrics(tmp_path: Path) -> None:
    """Bölüm 4.1 M03 & M04 Fail-Safe: Düşük güvende WARN_LOW_CONFIDENCE + R06, boyut farkı ve NaN engeli."""
    rgb, mask = create_synthetic_rosette_base(128, 128, seed=9)
    norm = rgb.astype(np.float32) / 255.0
    eroded = cv2.erode(mask, np.ones((5, 5), dtype=np.uint8), iterations=1)

    m01_out = M01Output(
        dataset_name="test",
        plant_id="p_low_conf",
        norm_img_t=norm,
        norm_img_t1=norm,
        mask_t=mask,
        mask_t1=mask,
        eroded_mask_t=eroded,
        dt_hours=1.0,
    )
    flow = np.zeros((128, 128, 2), dtype=np.float32)
    vel = np.zeros((128, 128, 3), dtype=np.float32)
    low_conf = np.zeros((128, 128), dtype=np.float32)  # %0 güvenilir piksel (< %50)
    m02_low = M02Output("p_low_conf", flow, vel, low_conf, dt_hours=1.0)

    analyzer = MVP4DKinematicsAnalyzer()
    m03_res = analyzer.analyze(m01_out, m02_low)
    assert any(WARN_LOW_CONFIDENCE in w for w in m03_res.warnings)

    # Boyut uyuşmazlığı -> ERR_RESOLUTION_MISMATCH
    bad_m02 = M02Output("p_low_conf", np.zeros((64, 64, 2), np.float32), np.zeros((64, 64, 3), np.float32), low_conf, 1.0)
    with pytest.raises(PlantKinematicsError) as e_res:
        analyzer.analyze(m01_out, bad_m02)
    assert e_res.value.code == ERR_RESOLUTION_MISMATCH

    # M04 NaN metrik koruması -> CorruptInputError
    reporter = DeterministicMVPReporter()
    with pytest.raises(CorruptInputError):
        reporter.export_report({"bad_metric": float("nan")}, tmp_path / "bad_out")


def test_issue3_green_xaxis_ticks_q01_hardware_and_relative_outdir_cli(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Issue #3 regresyon testi: Green X-ekseni saat etiketleri, Q01 donanım kaydı, sentetik etiket ve göreli --out-dir."""
    import json
    import sys

    rgb0, mask0 = create_synthetic_rosette_base(192, 192, seed=71)
    s4d = generate_synthetic_4d_rgbd_pair(
        rgb0, mask0, true_alpha=0.02, droop_dz_mm=4.0, tilt_deg_t=0.0, tilt_deg_t1=4.0, dt_hours=4.0, seed=71
    )
    rgbd_dir = tmp_path / "komatsuna_mini"
    write_standard_plant_sequence(
        rgbd_dir,
        rgb_frames=[
            cv2.cvtColor(s4d.img_t, cv2.COLOR_RGB2BGR),
            cv2.cvtColor(s4d.img_t1, cv2.COLOR_RGB2BGR),
            cv2.cvtColor(s4d.img_t, cv2.COLOR_RGB2BGR),
        ],
        elapsed_hours=[0.0, 4.0, 8.0],
        depth_frames=[
            s4d.depth_t_mm.astype(np.uint16),
            s4d.depth_t1_mm.astype(np.uint16),
            s4d.depth_t_mm.astype(np.uint16),
        ],
    )

    rep = run_plant_mvp_sequence(rgbd_dir, "komatsuna", "RGB-D", 4.0, flow_method="farneback", seed=42)
    green_png = render_green_theorem_verification_png(rep.steps, tmp_path / "green_ticks.png", "mini")
    green_img = safe_imread(green_png)
    # Alt eksen saat etiketleri kuşağında (y: 398..426) koyu yazı pikselleri bulunmalı (boş 252 tuval olmamalı)
    tick_band = green_img[398:426, 80:930]
    assert int(np.count_nonzero(tick_band < 180)) >= 40, "Green grafiğinde X ekseni saat değerleri çizilmedi."

    # Q01 çıktısında CPU modeli ve mantıksal çekirdek sayısı yer almalı
    q01_res = benchmark_q01_hd_latency(s4d.img_t, s4d.img_t1, num_runs=1, flow_method="farneback")
    assert "hardware" in q01_res
    assert len(str(q01_res["hardware"]["cpu_model"]).strip()) > 0
    assert int(q01_res["hardware"]["logical_cores"]) >= 1

    # Göreli --out-dir ve Aberystwyth yokken sentetik kaynak etiketinin doğrulanması
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import run_week5_mvp  # type: ignore[import-not-found]

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run_week5_mvp, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_week5_mvp.py",
            "--rgbd-plant-dir",
            "komatsuna_mini",
            "--engine",
            "farneback",
            "--ver-pairs",
            "2",
            "--out-dir",
            "outputs/rel_test",
        ],
    )
    rc = run_week5_mvp.main()
    assert rc == 0
    out_text = capsys.readouterr().out
    assert "sentetik rozet çifti (synthetic_rosette)" in out_text
    assert "gerçek yaprak çifti" not in out_text

    saved_json = json.loads((tmp_path / "outputs" / "rel_test" / "mvp_summary_report.json").read_text(encoding="utf-8"))
    assert saved_json["m02_pr2_cross_verification"]["source"] == "synthetic_rosette"
    assert "hardware" in saved_json["q01_hd_1024_latency"]


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
