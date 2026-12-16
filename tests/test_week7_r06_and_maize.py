"""Hafta 7: NGB Mısır Segmentasyonu, R05 Üst-Raf Hizalama, R06 Yoğun Örtüşme & Gerçek Mısır Çapraz Doğrulama Testleri.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from m01.drought_pipeline import (
    align_sideview_top_shelf_subpixel,
    compute_sideview_leaf_droop_series,
    segment_ngb_maize_roi,
)
from m01.schema import write_standard_plant_sequence
from m03.stres import gunluk_buyume_hizi, renk_alarmi, stres_alarmi
from verification.synthetic_simulator import create_synthetic_rosette_base
from verification.week7_r06_and_maize_validation import (
    evaluate_r06_heavy_overlap_and_soft_confidence,
    evaluate_real_leaf_component_ladder,
    evaluate_real_maize_drought_validation,
    generate_heavy_multi_leaf_occlusion_pair,
)


def _make_mock_ngb_maize_frame(
    height: int = 240,
    width: int = 180,
    scale: float = 1.0,
    droop_px: int = 0,
    vitality_drop: float = 0.0,
    shift_xy: tuple[float, float] = (0.0, 0.0),
) -> np.ndarray:
    """NGB (R=NIR, G, B) yan-görünüm mısır test karesi (üst sabit lamba rafı + yan yaprak kanatları)."""
    rgb = np.full((height, width, 3), [175, 165, 185], dtype=np.uint8)
    # Üst %12'de sabit periyodik olmayan LED lamba rafı/bracket deseni (R05 faz korelasyonu tek tepe versin)
    for x, rw, rh in ((12, 14, 16), (42, 22, 14), (82, 10, 18), (110, 28, 12), (152, 14, 17)):
        cv2.rectangle(rgb, (x, 4), (min(width - 2, x + rw), 4 + rh), (60, 65, 70), -1)
    cv2.line(rgb, (0, 24), (width, 24), (45, 50, 55), 3)

    # NGB yaprak rengi: sağlıklı yaprakta R(NIR) yüksek (~215), B düşük (~55) -> NDVI_NGB ~ 0.59
    nir_val = int(np.clip(215 - 85 * vitality_drop, 80, 235))
    b_val = int(np.clip(55 + 65 * vitality_drop, 40, 175))
    leaf_col = (nir_val, 145, b_val)

    cx = width // 2
    base_y = height - 16
    top_y = max(36, int(round(base_y - 115 * scale)))
    cv2.line(rgb, (cx, base_y), (cx, top_y), leaf_col, max(5, int(round(6 * scale))))

    wing_w = int(round(52 * scale))
    for sign in (-1, 1):
        pts = np.array(
            [
                [cx, top_y + 18],
                [cx + sign * (wing_w // 2), top_y + 8 + droop_px // 2],
                [cx + sign * wing_w, top_y + 24 + droop_px],
            ],
            dtype=np.int32,
        )
        cv2.polylines(rgb, [pts], False, leaf_col, max(5, int(round(7 * scale))), lineType=cv2.LINE_AA)

    if abs(shift_xy[0]) > 1e-3 or abs(shift_xy[1]) > 1e-3:
        m = np.array([[1.0, 0.0, shift_xy[0]], [0.0, 1.0, shift_xy[1]]], dtype=np.float32)
        rgb = cv2.warpAffine(rgb, m, (width, height), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    return rgb


def test_ngb_maize_segmentation_and_top_shelf_r05_subpixel_alignment() -> None:
    """Hafta 7 M01: NGB mısır segmentasyonu üst rafı dışlamalı ve R05 faz korelasyonu kamera kaymasını telafi etmeli."""
    ref_rgb = _make_mock_ngb_maize_frame(scale=1.0, droop_px=0, shift_xy=(0.0, 0.0))
    shifted_rgb = _make_mock_ngb_maize_frame(scale=1.08, droop_px=4, shift_xy=(5.5, -2.5))

    mask_bin, ndvi_map = segment_ngb_maize_roi(ref_rgb, color_order="RGB")
    assert int(np.count_nonzero(mask_bin[:28, :])) == 0, "Üst %12 LED lamba rafı maskeden dışlanmalı."
    assert int(np.count_nonzero(mask_bin)) > 400
    assert float(np.mean(ndvi_map[mask_bin > 0])) > 0.45

    aligned, (dx, dy), resp = align_sideview_top_shelf_subpixel(ref_rgb, shifted_rgb, shelf_ratio=0.14)
    assert resp >= 0.20
    assert abs(dx - 5.5) <= 1.2 and abs(dy - (-2.5)) <= 1.2
    shelf_err_before = float(np.mean(np.abs(ref_rgb[:26].astype(float) - shifted_rgb[:26].astype(float))))
    shelf_err_after = float(np.mean(np.abs(ref_rgb[:26].astype(float) - aligned[:26].astype(float))))
    assert shelf_err_after < shelf_err_before * 0.45


def test_r06_heavy_overlap_trigger_and_soft_confidence_error_suppression() -> None:
    """Hafta 7 R06 + PR #6: Yoğun Tip-1 yaprak örtüşmesinde R06/soft güven ham ortalama hatasını sertçe düşürmeli."""
    rgb, mask = create_synthetic_rosette_base(240, 240, seed=707)
    occ_smp, occ_zone = generate_heavy_multi_leaf_occlusion_pair(rgb, mask, true_alpha=0.025, seed=42)
    assert int(np.count_nonzero(occ_zone)) > 400

    rows = evaluate_r06_heavy_overlap_and_soft_confidence([("synth_r06", rgb, mask)], num_pairs=2, seed=42)
    by_key = {r["engine_key"]: r for r in rows}
    assert "method_a_tvl1" in by_key and "method_b_r03_dis" in by_key
    tv = by_key["method_a_tvl1"]
    assert tv["r06_fused_mae_pct"] < tv["raw_mean_div_mae_pct"]
    assert tv["soft_b3_wls_mae_pct"] < tv["raw_mean_div_mae_pct"]
    assert tv["error_reduction_raw_to_r06_pct"] >= 35.0


def test_real_leaf_component_ladder_monotonic_improvement() -> None:
    """Hafta 7 PR #6 Bileşen Merdiveni: Tam yapılandırma (Basamak 3) ham yapılandırmaya (Basamak 0) göre EPE'yi düşürmeli."""
    rgb, mask = create_synthetic_rosette_base(224, 224, seed=711)
    ladder = evaluate_real_leaf_component_ladder([("ladder_leaf", rgb, mask)], num_pairs=4, seed=42)
    by_cfg = {r["config_key"]: r for r in ladder}

    assert by_cfg["tvl1_rung3_full"]["epe_px"]["mean"] < by_cfg["tvl1_rung0_raw"]["epe_px"]["mean"]
    assert by_cfg["farneback_rung3_full"]["epe_px"]["mean"] < by_cfg["farneback_rung0_raw"]["epe_px"]["mean"]
    assert by_cfg["tvl1_rung3_full"]["passed_f02_combined_le_125"] is True


def test_real_or_mock_maize_sideview_droop_and_m03_stres_cross_validation(tmp_path: Path) -> None:
    """Hafta 7 R04 + PR #5: NGB yan-görünüm mısır kuraklık serisinde büyüme/sarkma alarmı renk düşüşünden önce gelmeli."""
    maize_root = tmp_path / "maize_sideview_mock"
    hours = [float(24 * d) for d in range(8)]
    isos = [f"2020-10-{14 + d:02d}T10:30:00" for d in range(8)]

    ctrl_bgrs, ctrl_masks = [], []
    dr_bgrs, dr_masks = [], []
    for d in range(8):
        c_rgb = _make_mock_ngb_maize_frame(scale=1.0 + 0.08 * d, droop_px=d, vitality_drop=0.0)
        # Kuraklık bitkisi 2. günden itibaren büyümesi yavaşlayıp sarkar, ancak canlılık rengi 6. güne kadar düşmez
        dr_scale = 1.0 + (0.08 * d if d <= 1 else 0.08 + 0.01 * (d - 1))
        dr_droop = 1 if d <= 1 else (1 + 6 * (d - 1))
        dr_vit_drop = 0.0 if d < 6 else 0.22 * (d - 5)
        d_rgb = _make_mock_ngb_maize_frame(scale=dr_scale, droop_px=dr_droop, vitality_drop=dr_vit_drop)

        mc, _ = segment_ngb_maize_roi(c_rgb, color_order="RGB")
        md, _ = segment_ngb_maize_roi(d_rgb, color_order="RGB")
        ctrl_bgrs.append(cv2.cvtColor(c_rgb, cv2.COLOR_RGB2BGR))
        ctrl_masks.append(mc * 255)
        dr_bgrs.append(cv2.cvtColor(d_rgb, cv2.COLOR_RGB2BGR))
        dr_masks.append(md * 255)

    write_standard_plant_sequence(maize_root / "maize_t01_p03_control", ctrl_bgrs, hours, isos, mask_frames=ctrl_masks, condition="control")
    write_standard_plant_sequence(maize_root / "maize_t01_p02_drought", dr_bgrs, hours, isos, mask_frames=dr_masks, condition="drought")

    dr_steps = compute_sideview_leaf_droop_series(
        maize_root / "maize_t01_p02_drought", expected_period_hours=24.0, camera_mode="NGB", compute_optical_flow_droop=True
    )
    assert len(dr_steps) == 7
    assert dr_steps[0].view_tag == "side_ngb"
    # Kuraklık başlangıcı (Gün 1) sonrasındaki tüm adımlarda pozitif aşağı sarkma hızı v_yan > 0.12 px/sa olmalı
    assert float(np.mean([s.vertical_droop_velocity_px_per_h for s in dr_steps[1:]])) > 0.12

    val = evaluate_real_maize_drought_validation(maize_root)
    assert val["available"] is True
    assert val["nyquist_gamma"] == 0.0
    central = val["pairs"]["test_central_reliable_pair"]
    assert central["passed_f04_ge_24h_early_detection"] is True
    assert central["early_detection_lead_hours"] >= 24.0

    # Sinan'ın m03.stres çapraz kontrolü doğrudan doğrulama
    g_ctrl = gunluk_buyume_hizi([int(np.count_nonzero(m)) for m in ctrl_masks])
    g_dr = gunluk_buyume_hizi([int(np.count_nonzero(m)) for m in dr_masks])
    assert stres_alarmi(g_dr, g_ctrl, esik=0.15, ust_uste=2) is not None
    assert renk_alarmi([0.6] * 8, [0.6] * 8) is None


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
