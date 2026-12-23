"""Hafta 9: M01 Dizi-İçi Hata Yalıtımı, PC GUI v2 Çoklu Modalite/Motor Eşliği, Uçtan Uca Tk Çizim ve Stres Testleri.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from common.contracts import RawFramePair
from common.errors import ERR_CORRUPT_INPUT, ERR_INVALID_FRAME, ERR_RESOLUTION_MISMATCH
from m01.depth_anchoring import run_m01_timeseries
from m01.preprocessing import M01Config, M01Preprocessor
from m01.schema import PlantSequenceLoader, safe_imwrite, write_standard_plant_sequence
from verification.synthetic_simulator import create_synthetic_rosette_base
from verification.week8_pc_gui_session import DesktopAnalysisSession
from verification.week9_pc_gui_and_acceptance import (
    benchmark_tkinter_end_to_end_render_latency,
    compare_multi_engine_on_sequence,
    run_team_contract_integration_smoke_suite,
    run_unexpected_input_stress_battery,
)


def _make_sample_sequence(seq_dir: Path, num_frames: int = 5, seed: int = 901) -> list[np.ndarray]:
    base_rgb, base_m = create_synthetic_rosette_base(160, 160, seed=seed)
    bgrs: list[np.ndarray] = []
    msks: list[np.ndarray] = []
    for k in range(num_frames):
        m_aff = cv2.getRotationMatrix2D((80.0, 80.0), 0.0, 1.0 + 0.025 * k).astype(np.float32)
        wr = cv2.warpAffine(base_rgb, m_aff, (160, 160), borderMode=cv2.BORDER_REPLICATE)
        wm = cv2.warpAffine(base_m, m_aff, (160, 160), flags=cv2.INTER_NEAREST, borderValue=0)
        bgrs.append(cv2.cvtColor(wr, cv2.COLOR_RGB2BGR))
        msks.append(wm * 255)
    write_standard_plant_sequence(seq_dir, bgrs, [float(k) for k in range(num_frames)], mask_frames=msks)
    return bgrs


def test_m01_mid_sequence_fault_isolation_overexposure_and_blur_diagnostics(tmp_path: Path) -> None:
    """Q02 & Bölüm 5.3: Dizi ortasındaki 0-bayt PNG, çözünürlük uyuşmazlığı, LED aşırı pozlama ve blur yalıtımı."""
    seq_dir = tmp_path / "faulty_seq"
    bgrs = _make_sample_sequence(seq_dir, num_frames=7, seed=905)
    # Kare 2: 0-bayt bozuk dosya; Kare 4: patlamış LED beyaz flaş (254); Kare 5: boyut uyuşmazlığı
    (seq_dir / "rgb_0002.png").write_bytes(b"")
    safe_imwrite(seq_dir / "rgb_0004.png", np.full_like(bgrs[4], 254))
    safe_imwrite(seq_dir / "rgb_0005.png", cv2.resize(bgrs[5], (188, 174), interpolation=cv2.INTER_LINEAR))

    ldr = PlantSequenceLoader(seq_dir, dataset_name="fault_test", expected_period_hours=1.0, modality="RGB")
    res = run_m01_timeseries(ldr, M01Preprocessor(M01Config(enable_alignment=False, pre_flow_roi_isolation=True)))

    # 0->1 çifti geçerli kalmalı; bozuk, aşırı pozlanmış ve boyut uyuşmaz çiftler şeffaf atlanmalı
    assert len(res.valid_outputs) >= 1
    codes = {sk.error_code for sk in res.skipped_steps}
    assert ERR_CORRUPT_INPUT in codes
    assert ERR_INVALID_FRAME in codes
    assert ERR_RESOLUTION_MISMATCH in codes

    # Ağır odak kayması (defocus blur) diagnostics alanında yakalanmalı ve 0 çökme vermeli
    rgb0 = cv2.cvtColor(bgrs[0], cv2.COLOR_BGR2RGB)
    blur0 = cv2.GaussianBlur(rgb0, (0, 0), sigmaX=6.5)
    out_blur = M01Preprocessor(M01Config(enable_alignment=False)).process(
        RawFramePair("blur", "p_blur", blur0, blur0, 0.0, 1.0, 1.0, modality="RGB")
    )
    assert out_blur.diagnostics["blur_warning"] == 1.0
    assert out_blur.diagnostics["focus_laplacian_var_t"] < 12.0

    # write_standard_plant_sequence yeniden yazıldığında eski yetim (stale) maske dosyalarını temizlemeli
    stale_dir = tmp_path / "stale_mask_check"
    m_full = np.full((160, 160), 255, dtype=np.uint8)
    write_standard_plant_sequence(stale_dir, bgrs[:4], [0.0, 1.0, 2.0, 3.0], mask_frames=[m_full] * 4)
    assert (stale_dir / "mask_0001.png").exists() and (stale_dir / "mask_0002.png").exists()
    write_standard_plant_sequence(stale_dir, bgrs[:4], [0.0, 1.0, 2.0, 3.0], mask_frames=[m_full, None, None, m_full])
    assert (stale_dir / "mask_0000.png").exists() and (stale_dir / "mask_0003.png").exists()
    assert not (stale_dir / "mask_0001.png").exists() and not (stale_dir / "mask_0002.png").exists()


def test_pc_gui_v2_all_modalities_ngb_nir_and_3_engine_sha256_parity(tmp_path: Path) -> None:
    """F05 & 4-Grup Uyumu: NGB mısır, arkadan aydınlatmalı NIR agar ve 3 akış motorunda %100 CLI-GUI SHA-256 eşliği."""
    # 1) Standart RGB dizisinde 3 motor (farneback, tvl1, r03_dis) karşılaştırma ve SHA-256 eşliği
    rgb_dir = tmp_path / "rgb_plant"
    _make_sample_sequence(rgb_dir, num_frames=4, seed=911)
    rows = compare_multi_engine_on_sequence(rgb_dir, tmp_path / "cmp_3eng", seed=42, verify_parity=True)
    assert len(rows) == 3
    assert all(r["ok"] and r["sha256_cli_gui_identical"] for r in rows)
    engine_names = {r["engine_name"] for r in rows}
    assert engine_names == {"baseline_farneback", "method_a_tvl1", "method_b_r03_dis"}

    # 2) Sentetik NGB (R=NIR, G, B) yan-görünüm mısır dizisi -> otomatik NGB profiliyle >0 geçerli kare üretmeli
    ngb_dir = tmp_path / "maize_t01_synth_ngb"
    ngb_frames = []
    for k in range(3):
        img = np.full((180, 180, 3), [70, 80, 75], dtype=np.uint8)  # RGB sırası: arka plan düşük NDVI_NGB
        img[:20, :] = [180, 180, 180]  # Üst LED lamba rafı (kesilmeli)
        # Mısır gövde ve yaprakları: R(NIR)=215 yüksek, B=45 düşük -> NDVI_NGB = 170/260 = 0.65 >= 0.22
        cv2.rectangle(img, (84, 52 - k * 2), (96, 162), (215, 130, 45), -1)
        cv2.ellipse(img, (62, 95 + k * 2), (28, 8), -18, 0, 360, (215, 130, 45), -1)
        cv2.ellipse(img, (118, 95 + k * 2), (28, 8), 18, 0, 360, (215, 130, 45), -1)
        ngb_frames.append(cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    write_standard_plant_sequence(ngb_dir, ngb_frames, [0.0, 24.0, 48.0])
    sess_ngb = DesktopAnalysisSession(error_log_dir=tmp_path / "ngb_logs")
    out_ngb = sess_ngb.load_and_run_sequence(ngb_dir, flow_method="farneback", seed=42)
    assert out_ngb["ok"] is True
    assert "NGB" in out_ngb["metadata"]["profile_label"]
    assert out_ngb["metadata"]["cached_frames"] >= 2

    # 3) Arkadan aydınlatmalı ChronoRoot NIR agar plakası -> otomatik NIR profiliyle >0 geçerli kare üretmeli
    nir_dir = tmp_path / "rpi99_chronoroot_cam1"
    nir_frames = []
    for k in range(3):
        plate = np.full((240, 320), 28, dtype=np.uint8)
        plate[20:220, 24:296] = 195
        cv2.line(plate, (160, 75), (160, 175 + k * 2), 92, 6)
        cv2.ellipse(plate, (144, 92), (18 + k, 9), -25, 0, 360, 96, -1)
        cv2.ellipse(plate, (176, 92), (18 + k, 9), 25, 0, 360, 96, -1)
        nir_frames.append(plate)
    write_standard_plant_sequence(nir_dir, nir_frames, [0.0, 24.0, 48.0])
    sess_nir = DesktopAnalysisSession(error_log_dir=tmp_path / "nir_logs")
    out_nir = sess_nir.load_and_run_sequence(nir_dir, flow_method="farneback", seed=42)
    assert out_nir["ok"] is True
    assert out_nir["metadata"]["modality"] == "NIR"
    assert out_nir["metadata"]["cached_frames"] >= 2


def test_f05_end_to_end_tkinter_widget_render_latency_and_ppm_fallback(tmp_path: Path) -> None:
    """F05 (Hafta 9): Gerçek Tkinter widget çizim süresi (PIL.ImageTk ve saf PPM P6 yedeği) <= 200 ms olmalı."""
    seq_dir = tmp_path / "tk_lat_seq"
    _make_sample_sequence(seq_dir, num_frames=5, seed=922)
    sess = DesktopAnalysisSession(error_log_dir=tmp_path / "tk_logs")
    out = sess.load_and_run_sequence(seq_dir, modality="RGB", expected_period_hours=1.0, flow_method="farneback", seed=42)
    assert out["ok"] is True and len(sess.cached_frames_rgb) == 4

    lat_pil = benchmark_tkinter_end_to_end_render_latency(sess, num_cycles=2, use_ppm_fallback=False)
    lat_ppm = benchmark_tkinter_end_to_end_render_latency(sess, num_cycles=1, use_ppm_fallback=True)
    assert lat_pil["passed_f05_le_200ms"] is True
    assert lat_pil["tk_end_to_end_render_p95_ms"] <= 200.0
    assert lat_pil["tk_end_to_end_render_mean_ms"] >= lat_pil["cache_lookup_mean_ms"]
    assert lat_ppm["render_backend"] == "stdlib_PPM_P6"
    assert lat_ppm["passed_f05_le_200ms"] is True
    assert lat_ppm["tk_end_to_end_render_p95_ms"] <= 200.0


def test_unexpected_input_8_scenario_stress_battery_zero_crashes(tmp_path: Path) -> None:
    """Q02 & Bölüm 5.3: 8 beklenmedik/bozuk girdi senaryosunda 0 yakalanmamış hata (unhandled exception = 0)."""
    res = run_unexpected_input_stress_battery(tmp_path / "stress_work", seed=42)
    assert res["total_scenarios"] == 8
    assert res["total_unhandled_exceptions"] == 0
    assert res["passed_scenarios"] == 8
    assert res["all_passed_zero_crashes"] is True


def test_team_m01_m02_m03_m04_contract_integration_smoke() -> None:
    """Ekip Sözleşme Duman Testi: Ahmed Taha (M01), Ahmet Eren (M02) ve Sinan (M03/M04) canlı modül entegrasyonu."""
    smoke = run_team_contract_integration_smoke_suite(seed=42)
    assert smoke["all_team_contracts_passed"] is True
    assert all(smoke["checks"].values())


def test_minimalist_dashboard_preserves_real_leaf_photo_and_aspect_ratio(tmp_path: Path) -> None:
    """Demoda Panel 1 zeytin yeşili maske boyaması yerine gerçek kamera fotoğrafını doğal renk ve en-boy oranıyla göstermeli."""
    seq_dir = tmp_path / "white_bg_portrait_leaf"
    bgrs: list[np.ndarray] = []
    # Dikey (200x140) gerçek beyaz hidroponik tabla arka planı + ortada yeşil yaprak
    for k in range(3):
        rgb = np.full((200, 140, 3), [245, 245, 245], dtype=np.uint8)
        r_leaf = 24 + k * 2
        cv2.ellipse(rgb, (70, 100), (r_leaf, int(r_leaf * 1.3)), 0, 0, 360, (42, 138, 48), -1)
        cv2.ellipse(rgb, (70 - r_leaf // 2, 100), (14, 10), -20, 0, 360, (55, 155, 58), -1)
        cv2.ellipse(rgb, (70 + r_leaf // 2, 100), (14, 10), 20, 0, 360, (55, 155, 58), -1)
        bgrs.append(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
    write_standard_plant_sequence(seq_dir, bgrs, [0.0, 4.0, 8.0])

    sess = DesktopAnalysisSession(error_log_dir=tmp_path / "real_photo_logs")
    out = sess.load_and_run_sequence(seq_dir, modality="RGB", expected_period_hours=4.0, flow_method="farneback", seed=42)
    assert out["ok"] is True and len(sess.cached_frames_rgb) >= 2

    panel_rgb, _, _ = sess.get_frame_view(0)
    # Sol üst panel (Panel 1: Gerçek Görüntü) içindeki fotoğraf alanında beyaz arka plan zeytin yeşiline dönmemiş olmalı
    tl_region = panel_rgb[45:255, 120:260]
    bg_corner = panel_rgb[50:80, 145:175]
    assert float(np.mean(bg_corner)) > 210.0, f"Gerçek beyaz arka plan korunmadı: mean={float(np.mean(bg_corner)):.1f}"
    # Merkezde yeşil yaprak doğal yeşil olarak görünmeli (G > R ve G > B)
    leaf_center = tl_region[90:120, 55:85]
    assert float(np.mean(leaf_center[:, :, 1])) > float(np.mean(leaf_center[:, :, 0])) + 20.0


if __name__ == "__main__":
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
