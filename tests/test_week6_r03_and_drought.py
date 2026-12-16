"""Hafta 6: Alternatif Akış (Yöntem A vs Yöntem B / R03), OPPD/UNL-CPPD ve Erken Kuraklık Stresi (F04) Testleri.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
Kapsanan Doğrulama Kapıları (Rapor Bölüm 2.1 Grup 3, Bölüm 3.1 F04, Bölüm 3.2 Denklem 3, Bölüm 6.1–6.3 & Bölüm 7 R03/R04):
    - M01 Kolorimetrik Referans & Kontrollü Turgor-Kloroz Fizyolojisi: Erken turgor evresinde (t0 <= t < t0+lag)
      renk indeksleri sabit kalırken sarkma/büyüme düşüşü oluşmalı; t >= t0+lag sonrasında kloroz yükselmelidir.
    - OPPD 1:1 Sabit Ölçekli Tuval Gömme: Değişken boyutlu fide kutuları fiziksel büyüme oranı bozulmadan
      ve ERR_RESOLUTION_MISMATCH fırlatmadan ortak tuvale yerleşmelidir.
    - R03 Adil Model Karşılaştırması & B3 Örtüşme Maskesi: Aynı test kümesinde %95 bootstrap güven aralığı
      üretilmeli ve B3 ileri-geri tutarlılık maskesi Tip-1 yaprak örtüşmesi hatasını düşürmelidir.
    - F04 / T-VAL-01 & R04 Nyquist Kuralı: Çift-modlu stres indeksi ExG/L*a*b* sararmasından >= 24 saat önce
      alarm vermeli (F1 >= 0.88) ve dt = 24 sa günlük serilerde otomatik gamma = 0 ile v_yan > 0 doğrulanmalıdır.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from m01.drought_pipeline import (
    TurgorChlorosisParams,
    compute_sideview_leaf_droop_series,
    embed_variable_crops_on_fixed_canvas,
    extract_sequence_color_series,
    generate_controlled_turgor_chlorosis_sequence,
)
from m01.schema import write_standard_plant_sequence
from verification.scene_flow_4d import generate_synthetic_4d_rgbd_pair
from verification.synthetic_simulator import create_synthetic_rosette_base
from verification.week6_method_b_r03 import (
    R03DisOpticalFlowEngine,
    evaluate_dual_mode_drought_pair,
    evaluate_fair_flow_models,
    generate_self_occlusion_pair,
)


def test_oppd_variable_crop_fixed_canvas_embedding_preserves_physical_growth() -> None:
    """OPPD değişken boyutlu bitki kutuları cv2.resize ile esnetilmeden 1:1 fiziksel ölçekle gömülmelidir."""
    # 1. gün 48x48 küçük fide, 10. gün 120x120 büyümüş bitki
    crop_day1 = np.full((48, 48, 3), [45, 60, 80], dtype=np.uint8)
    cv2.circle(crop_day1, (24, 24), 12, (40, 175, 55), -1)

    crop_day10 = np.full((120, 120, 3), [45, 60, 80], dtype=np.uint8)
    cv2.circle(crop_day10, (60, 60), 36, (40, 175, 55), -1)

    embedded = embed_variable_crops_on_fixed_canvas([crop_day1, crop_day10], margin_px=10, max_canvas_dim=256)
    assert len(embedded) == 2
    assert embedded[0].shape == embedded[1].shape == (140, 140, 3)

    # Yeşil piksel oranı (~9 kat alan artışı = (36/12)^2) fiziksel olarak korunmalı!
    g_area_1 = int(np.count_nonzero(embedded[0][..., 1] > 120))
    g_area_10 = int(np.count_nonzero(embedded[1][..., 1] > 120))
    ratio = g_area_10 / max(g_area_1, 1)
    assert 7.0 <= ratio <= 11.0, f"Fiziksel alan büyüme oranı (~9x) bozuldu: {ratio:.2f}x"


def test_r03_dis_engine_fair_comparison_and_b3_occlusion_suppression() -> None:
    """Hafta 6 Adil Karşılaştırma: R03 DIS motoru ve B3 ileri-geri örtüşme maskesi Tip-1 hatasını düşürmeli."""
    rgb, mask = create_synthetic_rosette_base(256, 256, seed=901)
    pool = [("test_leaf_01", rgb, mask)]

    summaries, r03_dec = evaluate_fair_flow_models(pool, num_test_pairs=4, seed=42, measure_hd_latency=False)
    by_lbl = {s.model_label: s for s in summaries}

    assert "method_a_tvl1" in by_lbl
    assert "method_b_r03_dis" in by_lbl
    assert by_lbl["method_a_tvl1"].pure_divergence_mae_pct.mean <= 5.0
    assert by_lbl["method_a_tvl1"].pure_divergence_mae_pct.ci95_low <= by_lbl["method_a_tvl1"].pure_divergence_mae_pct.ci95_high
    assert isinstance(r03_dec.r03_triggered, bool)

    # Tip-1 yaprak örtüşmesinde B3 güven maskesi (C(x,y) >= 0.5) alttaki yaprak diverjans hatasını azaltmalı
    occ_sample, occ_zone = generate_self_occlusion_pair(rgb, mask, true_alpha=0.025, seed=42)
    assert int(np.count_nonzero(occ_zone)) > 50
    assert by_lbl["method_a_tvl1"].occlusion_tip1_b3_masked_div_mae_pct < by_lbl["method_a_tvl1"].occlusion_tip1_raw_div_mae_pct

    # R03DisOpticalFlowEngine doğrudan sözleşme uyumu
    dis_eng = R03DisOpticalFlowEngine(with_confidence=True)
    assert dis_eng.method_name == "method_b_raft"


def test_f04_controlled_drought_early_lead_time_and_nyquist_sideview_droop(tmp_path: Path) -> None:
    """F04 & R04: Kinematik stres skoru ExG sararmasından >= 24sa önce alarm vermeli ve günlük seride gamma=0 olmalı."""
    # 1) 4-saatlik 4B seri (0..136 saat = 35 kare): sağlıklı rozet düzenli büyürken t0=56 sa'de kuraklık başlar
    base_rgb, base_mask = create_synthetic_rosette_base(176, 176, seed=77)
    hours = [float(4 * k) for k in range(35)]  # 0 .. 136 saat
    rgbs_src: list[np.ndarray] = []
    deps_src: list[np.ndarray] = []
    msks_src: list[np.ndarray] = []

    cur_dep0 = np.where(base_mask > 0, 500.0, 540.0).astype(np.uint16)
    for step_idx, h_val in enumerate(hours):
        if step_idx == 0:
            rgbs_src.append(cv2.cvtColor(base_rgb, cv2.COLOR_RGB2BGR))
            deps_src.append(cur_dep0.copy())
            msks_src.append(base_mask * 255)
        else:
            # Sirkadiyen salınımlı kümülatif sağlıklı büyüme (ardışık bulanıklaştırma birikimini önlemek için doğrudan base_rgb'den üretilir)
            cum_alpha = min(0.28, 0.008 * step_idx)
            circ_tilt = 2.0 * float(np.sin(2.0 * np.pi * h_val / 24.0))
            nxt = generate_synthetic_4d_rgbd_pair(
                base_rgb, base_mask, true_alpha=cum_alpha, droop_dz_mm=0.0, tilt_deg_t=0.0, tilt_deg_t1=circ_tilt, dt_hours=4.0, seed=77 + step_idx
            )
            rgbs_src.append(cv2.cvtColor(nxt.img_t1, cv2.COLOR_RGB2BGR))
            deps_src.append(np.clip(np.round(nxt.depth_t1_mm), 0, 65535).astype(np.uint16))
            msks_src.append(nxt.mask_t1 * 255)

    src_dir = tmp_path / "source_healthy_4d"
    write_standard_plant_sequence(src_dir, rgbs_src, hours, depth_frames=deps_src, mask_frames=msks_src)

    ctrl_dir = tmp_path / "plant_ctrl"
    dr_dir = tmp_path / "plant_drought"
    prm = TurgorChlorosisParams(stress_onset_hours=56.0, chlorosis_lag_hours=44.0, max_droop_mm=20.0)
    meta = generate_controlled_turgor_chlorosis_sequence(src_dir, ctrl_dir, dr_dir, params=prm, expected_period_hours=4.0)
    assert meta["chlorosis_onset_hours"] == 100.0

    # Fizyolojik kontrol: Gizli stres evresinde (t = 60..92 sa < 100 sa) kloroz z-skoru eşik altında kalmalı
    dr_cols, _ = extract_sequence_color_series(dr_dir, expected_period_hours=4.0, calibration_hours=48.0)
    latent_scores = [c.chlorosis_z_score for c in dr_cols if 60.0 <= c.elapsed_hours <= 92.0]
    late_scores = [c.chlorosis_z_score for c in dr_cols if c.elapsed_hours >= 120.0]
    assert max(latent_scores) < 1.5, f"Erken turgor evresinde sahte renk değişimi oluştu: {max(latent_scores)}"
    assert max(late_scores) > 2.5, f"Gecikmeli kloroz evresinde sararma oluşmadı: {max(late_scores)}"

    val_res = evaluate_dual_mode_drought_pair(
        ctrl_dir,
        dr_dir,
        modality="RGB-D",
        expected_period_hours=4.0,
        stress_onset_gt_hours=56.0,
        flow_method="farneback",
    )
    assert val_res.nyquist_macro_mode_active is False
    assert val_res.passed_24h_early_detection, f"Erken tespit < 24 sa: {val_res.lead_time_gain_hours} sa"
    assert val_res.passed_f1_ge_088, f"Stres F1 < 0.88: {val_res.classification_f1}"

    # 2) Günlük (dt = 24 sa) seride Nyquist gamma = 0 zorunluluğu ve UNL-CPPD dikey sarkma v_yan > 0
    sv_dir = tmp_path / "maize_drought_side0"
    sv_rgbs: list[np.ndarray] = []
    sv_msks: list[np.ndarray] = []
    for day in range(4):
        canvas = np.full((180, 180, 3), 215, dtype=np.uint8)
        m = np.zeros((180, 180), dtype=np.uint8)
        cv2.line(canvas, (90, 160), (90, 65), (40, 150, 60), 6)
        cv2.line(m, (90, 160), (90, 65), 255, 6)
        tip_drop = day * 9
        pts = np.array([[90, 75], [130, 68 + tip_drop // 2], [156, 82 + tip_drop]], dtype=np.int32)
        cv2.polylines(canvas, [pts], False, (40, 160, 60), 5)
        cv2.polylines(m, [pts], False, 255, 5)
        sv_rgbs.append(canvas)
        sv_msks.append(m)

    write_standard_plant_sequence(sv_dir, sv_rgbs, [0.0, 24.0, 48.0, 72.0], mask_frames=sv_msks, condition="drought")
    droop_steps = compute_sideview_leaf_droop_series(sv_dir, expected_period_hours=24.0)
    assert len(droop_steps) == 3
    assert all(s.vertical_droop_velocity_px_per_h > 0.20 for s in droop_steps)

    daily_res = evaluate_dual_mode_drought_pair(
        sv_dir, sv_dir, modality="RGB", expected_period_hours=24.0, stress_onset_gt_hours=24.0, flow_method="farneback"
    )
    assert daily_res.nyquist_macro_mode_active is True
    assert daily_res.gamma_circadian_weight == 0.0


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
