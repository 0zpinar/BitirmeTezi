"""M01 Veri Hattı, Ön-İşleme ve Q02 Hata Dayanıklılığı Birim/Entegrasyon Testleri.

Test Kapsamı:
    - T-SPLIT-01 : Plant-ID %60/%20/%20 ayrık bölme ve sıfır veri sızıntısı (Adım 1).
    - T-SCHEMA-01: Standart şema okuma/yazma, karışık zaman sırası düzeltme ve 24sa eş-faz (Adım 2 & ADR-03).
    - T-UNIT-01  : F01 yaprak maskesi mIoU >= 0.92, Tip-2 yosun eleme ve gama parlaklık sapması <= %5.
    - T-R05-01   : Aberystwyth 20-saksı tepsi kırpma ve ECC arka plan mikro-titreme hizalaması.
    - T-ROB-01   : Gece karesi, 6 saatlik veri kaybı, tek piksel maske, NaN ve bozuk dosyada 0 çökme (Q02).
"""

from __future__ import annotations

import csv
from pathlib import Path

import cv2
import numpy as np
import pytest

from common.contracts import RawFramePair
from common.errors import (
    ERR_CORRUPT_INPUT,
    ERR_DATA_LEAKAGE,
    ERR_INVALID_FRAME,
    CorruptInputError,
    DataLeakageError,
    InvalidFrameError,
)
from m01.diagnostics import (
    compute_motion_snr,
    evaluate_adr01_boundary_ablation,
    select_adaptive_stride_k,
)
from m01.preprocessing import (
    M01Config,
    M01Preprocessor,
    clean_depth_map,
    compute_miou,
    segment_plant_roi,
)
from m01.schema import PlantSequenceLoader, parse_timestamp_to_hours, write_standard_plant_sequence
from m01.splitter import (
    PlantSplitManifest,
    create_plant_id_split,
    load_split_manifest,
    save_split_manifest,
)
from m01.tray_cropper import TrayGridSpec, align_background_subpixel, crop_tray_to_pots
from verification.synthetic_simulator import create_synthetic_rosette_base


def test_plant_id_disjoint_split_and_reproducibility(tmp_path: Path) -> None:
    """Bölüm 2.2 Adım 1: 20 saksıda %60/%20/%20 ayrım, tekrarlanabilirlik ve sızıntı engeli."""
    pids = [f"pot_{i:02d}" for i in range(1, 21)]
    strata = {pid: ("drought" if i > 10 else "control") for i, pid in enumerate(pids, start=1)}

    m1 = create_plant_id_split(pids, dataset_name="aberystwyth", seed=42, strata=strata)
    m2 = create_plant_id_split(pids, dataset_name="aberystwyth", seed=42, strata=strata)

    assert (len(m1.dev), len(m1.val), len(m1.test)) == (12, 4, 4)
    assert m1.dev == m2.dev and m1.val == m2.val and m1.test == m2.test
    assert set(m1.dev).isdisjoint(m1.val)
    assert set(m1.dev).isdisjoint(m1.test)
    assert set(m1.val).isdisjoint(m1.test)

    saved = save_split_manifest(m1, tmp_path / "split.json")
    loaded = load_split_manifest(saved)
    assert loaded.dev == m1.dev

    # Yapay veri sızıntısı enjekte edildiğinde ERR_DATA_LEAKAGE fırlatılmalı
    leaked = PlantSplitManifest(
        dataset_name="bad",
        seed=42,
        ratios=(0.6, 0.2, 0.2),
        dev=["pot_01", "pot_02"],
        val=["pot_02"],
        test=["pot_03"],
    )
    with pytest.raises(DataLeakageError) as exc_info:
        leaked.verify_no_leakage()
    assert exc_info.value.code == ERR_DATA_LEAKAGE


def test_standard_schema_out_of_order_and_isophase_24h(tmp_path: Path) -> None:
    """Bölüm 2.2 Adım 2 & ADR-03: Karışık zaman sırası düzeltme ve It -> It+24sa eş-faz çifti."""
    plant_dir = tmp_path / "psi_pot_01"
    rgb0, m0 = create_synthetic_rosette_base(128, 128, seed=1)
    bgr = cv2.cvtColor(rgb0, cv2.COLOR_RGB2BGR)

    # Bilerek sırası karışık saatler: 24.0 sa, 0.0 sa, 0.25 sa (arada gece boşluğu var)
    write_standard_plant_sequence(
        plant_dir=plant_dir,
        rgb_frames=[bgr, bgr, bgr],
        elapsed_hours=[24.0, 0.0, 0.25],
        mask_frames=[m0 * 255, m0 * 255, m0 * 255],
    )

    loader = PlantSequenceLoader(plant_dir, expected_period_hours=0.25)
    sorted_hours = [r.elapsed_hours for r in loader.records]
    assert sorted_hours == [0.0, 0.25, 24.0]

    iso_pairs = list(loader.iter_isophase_pairs(target_hours=24.0, tolerance_hours=0.2))
    assert len(iso_pairs) == 1
    assert np.isclose(iso_pairs[0].dt_hours, 24.0)

    hrs, ref = parse_timestamp_to_hours("2026-05-10_08-15")
    hrs2, _ = parse_timestamp_to_hours("2026-05-10_09-00", ref)
    assert hrs == 0.0 and np.isclose(hrs2, 0.75)

    # Gerçek Aberystwyth çift tireli (--) ve saniyeli dosya adı zaman damgası doğrulaması
    ab_h0, ab_ref = parse_timestamp_to_hours("PSI_Tray031_2016-01-05--20-50-09_top")
    ab_h1, _ = parse_timestamp_to_hours("PSI_Tray031_2016-01-06--20-59-27_top", ab_ref)
    assert ab_h0 == 0.0 and np.isclose(ab_h1, 24.155, atol=1e-3)


def test_f01_roi_miou_moss_rejection_and_gamma_normalization() -> None:
    """F01 Kabul Testi: ROI mIoU >= 0.92, Tip-2 yosun eleme ve gama altında parlaklık sapması <= %5."""
    rgb_t, gt_mask = create_synthetic_rosette_base(320, 320, seed=21)

    # Tip-2 Senaryosu: Saksı köşesine küçük yeşil alg/yosun lekesi ekle
    rgb_with_moss = rgb_t.copy()
    cv2.circle(rgb_with_moss, (14, 14), 4, (40, 155, 45), -1)

    pred_mask = segment_plant_roi(rgb_with_moss, modality="RGB")
    miou = compute_miou(pred_mask, gt_mask)
    assert miou >= 0.92, f"F01 ROI mIoU kabul eşiğinin altında: {miou:.4f} < 0.92"
    assert pred_mask[14, 14] == 0, "Tip-2 saksı köşesindeki yosun lekesi elenemedi!"

    # Yapay gama bozulması (gamma = 1.38 ile karartılmış t+1 karesi)
    gamma_distorted = np.clip(np.power(rgb_t.astype(np.float32) / 255.0, 1.38) * 255.0, 0, 255).astype(np.uint8)
    pair = RawFramePair(
        dataset_name="aberystwyth",
        plant_id="pot_05",
        img_t=rgb_t,
        img_t1=gamma_distorted,
        timestamp_t_hours=0.0,
        timestamp_t1_hours=0.25,
        expected_period_hours=0.25,
    )
    out = M01Preprocessor(M01Config(enable_alignment=False)).process(pair)
    dev_pct = out.diagnostics["brightness_dev_pct"]
    assert dev_pct <= 5.0, f"F01 parlaklık sapması kabul eşiğinin üstünde: %{dev_pct:.2f} > %5.0"
    assert np.count_nonzero(out.eroded_mask_t) < np.count_nonzero(out.mask_t)


def test_r05_tray_cropping_and_ecc_jitter_alignment() -> None:
    """R05 B-Planı: 2592x1944 tepsiden 20 saksı kırpımı ve kamera titremesi (jitter) telafisi."""
    tray = np.full((1944, 2592, 3), 90, dtype=np.uint8)
    crops = crop_tray_to_pots(tray, grid=TrayGridSpec(rows=4, cols=5, roi_size=(380, 380)))
    assert len(crops) == 20
    assert all(c.shape == (380, 380, 3) for c in crops.values())

    # Mikro-titreme testi: (+2.4 px, -1.6 px) kaydırılmış görüntü
    ref_rgb, ref_mask = create_synthetic_rosette_base(256, 256, seed=99)
    shift_gt = np.array([[1.0, 0.0, 2.4], [0.0, 1.0, -1.6]], dtype=np.float32)
    jittered = cv2.warpAffine(ref_rgb, shift_gt, (256, 256), borderMode=cv2.BORDER_REFLECT_101)

    before_err = float(np.mean(np.abs(ref_rgb.astype(np.float32) - jittered.astype(np.float32))))
    aligned, _, _ = align_background_subpixel(ref_rgb, jittered, plant_mask_moving=ref_mask)
    after_err = float(np.mean(np.abs(ref_rgb[20:-20, 20:-20].astype(np.float32) - aligned[20:-20, 20:-20].astype(np.float32))))
    assert after_err < before_err * 0.45, f"ECC hizalama titreme hatasını yeterince düşürmedi ({before_err:.2f} -> {after_err:.2f})"


def test_q02_negative_and_edge_cases_fail_safe(tmp_path: Path) -> None:
    """Bölüm 5.3 & Q02: Gece karesi, 6sa veri kaybı, tek piksel bitki, NaN, bozuk dosya ve RGB-D boyut farkı."""
    proc = M01Preprocessor()
    valid_rgb, valid_mask = create_synthetic_rosette_base(160, 160, seed=5)

    # 1. Tamamen siyah / gece karesi (parlaklık < 15) -> ERR_INVALID_FRAME
    night_frame = np.zeros_like(valid_rgb)
    with pytest.raises(InvalidFrameError) as e_night:
        proc.process(RawFramePair("aberystwyth", "p1", night_frame, valid_rgb, 0.0, 0.25, 0.25))
    assert e_night.value.code == ERR_INVALID_FRAME

    # 2. 6 saatlik veri kaybı (dt = 6.0 > 2 * 0.25) -> ERR_INVALID_FRAME
    with pytest.raises(InvalidFrameError) as e_gap:
        proc.process(RawFramePair("aberystwyth", "p1", valid_rgb, valid_rgb, 0.0, 6.0, 0.25))
    assert e_gap.value.code == ERR_INVALID_FRAME

    # 3. Tek piksellik yaprak / sadece toprak (bitki alanı < %1) -> ERR_INVALID_FRAME
    soil_only = np.full((160, 160, 3), 80, dtype=np.uint8)
    soil_only[80, 80] = [30, 200, 30]
    with pytest.raises(InvalidFrameError) as e_area:
        proc.process(RawFramePair("aberystwyth", "p1", soil_only, soil_only, 0.0, 0.25, 0.25))
    assert e_area.value.code == ERR_INVALID_FRAME

    # 4. NaN içeren görüntü matrisi -> ERR_CORRUPT_INPUT
    nan_img = valid_rgb.astype(np.float32)
    nan_img[10, 10, 0] = np.nan
    with pytest.raises(CorruptInputError) as e_nan:
        proc.process(RawFramePair("aberystwyth", "p1", nan_img, nan_img, 0.0, 0.25, 0.25))
    assert e_nan.value.code == ERR_CORRUPT_INPUT

    # 5. Bozuk (0-bayt / sahte uzantılı) PNG dosyası -> ERR_CORRUPT_INPUT
    bad_dir = tmp_path / "corrupt_plant"
    bad_dir.mkdir()
    (bad_dir / "rgb_0000.png").write_bytes(b"not_a_valid_png_stream")
    (bad_dir / "rgb_0001.png").write_bytes(b"")
    with (bad_dir / "timestamps.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["frame_id", "timestamp_iso", "elapsed_hours", "condition"])
        w.writerow(["0000", "t0", "0.0", "control"])
        w.writerow(["0001", "t1", "0.25", "control"])
    loader = PlantSequenceLoader(bad_dir)
    with pytest.raises(CorruptInputError):
        next(loader.iter_pairs())

    # 6. Entegrasyon Testi: RGB-D derinlik boyutu uyuşmazlığı + Z <= 0 delik temizliği
    low_res_depth = np.full((80, 80), 480.0, dtype=np.float32)
    low_res_depth[40, 40] = -15.0  # Geçersiz sensör deliği (Z <= 0)
    cleaned_depth = clean_depth_map(low_res_depth, target_hw=(160, 160), plant_mask=valid_mask, border_erosion_px=3)
    assert cleaned_depth.shape == (160, 160)
    assert float(cleaned_depth.min()) >= 0.0


def test_converters_preserve_night_gaps_and_prevent_sideview_leakage(tmp_path: Path) -> None:
    """Bölüm 2.1 & 8.2: Aberystwyth gece boşluğu koruma, UNL-CPPD 0°/90° sızıntısız bölme ve NIR şeması."""
    import sys

    scripts_dir = Path(__file__).resolve().parents[1] / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))

    from prepare_datasets import (  # type: ignore[import-not-found]
        convert_aberystwyth_trays,
        convert_chronoroot_cvppp,
        convert_oppd_unl_drought,
        verify_dataset_directory,
    )
    from m01.schema import safe_imwrite

    # 1. Aberystwyth gece boşluğu (18:00 -> ertesi gün 08:00 = 14.0 saat fark korunmalı)
    tray_raw = tmp_path / "raw_aberystwyth"
    tray_img = np.full((400, 500, 3), 90, dtype=np.uint8)
    safe_imwrite(tray_raw / "2026-05-10_18-00.png", tray_img)
    safe_imwrite(tray_raw / "2026-05-11_08-00.png", tray_img)

    ab_out = tmp_path / "proc_aberystwyth"
    pids = convert_aberystwyth_trays(
        tray_raw,
        ab_out,
        grid=TrayGridSpec(rows=2, cols=2, roi_size=(128, 128), margin_top=10, margin_bottom=10, margin_left=10, margin_right=10),
    )
    assert len(pids) == 4
    ab_loader = PlantSequenceLoader(ab_out / pids[0], expected_period_hours=0.25)
    assert [r.elapsed_hours for r in ab_loader.records] == [0.0, 14.0]

    # 2. OPPD Kuraklık & UNL-CPPD 0°/90° yan görünüm sızıntı engeli + doğrulayıcı
    unl_raw = tmp_path / "raw_unl"
    splits_out = tmp_path / "splits"
    sample_bgr = cv2.cvtColor(create_synthetic_rosette_base(128, 128, seed=3)[0], cv2.COLOR_RGB2BGR)
    for m_idx, cond_suffix in ((1, ""), (2, "_drought"), (3, "")):
        for view in ("side0", "side90"):
            d = unl_raw / f"maize_{m_idx:02d}{cond_suffix}_{view}"
            safe_imwrite(d / "2026-06-01_12-00.png", sample_bgr)
            safe_imwrite(d / "2026-06-02_12-00.png", sample_bgr)

    unl_out = tmp_path / "proc_unl"
    unl_ids = convert_oppd_unl_drought(unl_raw, unl_out, splits_dir=splits_out)
    assert len(unl_ids) == 6

    unl_manifest = load_split_manifest(splits_out / "oppd_unl_split.json")
    for base in ("maize_01", "maize_02_drought", "maize_03"):
        s0 = unl_manifest.get_split_for_plant(f"{base}_side0")
        s90 = unl_manifest.get_split_for_plant(f"{base}_side90")
        assert s0 == s90, f"Aynı fiziksel bitkinin 0° ve 90° görünümleri farklı kümelere sızdı: {base}"

    ver_report = verify_dataset_directory(unl_out, expected_period_hours=24.0)
    assert ver_report["has_drought_and_control_labels"] is True
    assert ver_report["unl_cppd_paired_side_views_count"] == 3

    # 3. ChronoRoot 2.0 NIR + GT maske dönüşümü
    cr_raw = tmp_path / "raw_chronoroot" / "plate_01"
    nir_img = np.full((128, 128), 110, dtype=np.uint8)
    gt_m = np.zeros((128, 128), dtype=np.uint8)
    gt_m[40:80, 40:80] = 255
    safe_imwrite(cr_raw / "0000_rgb.png", nir_img)
    safe_imwrite(cr_raw / "0000_mask.png", gt_m)
    safe_imwrite(cr_raw / "0001_rgb.png", nir_img)
    safe_imwrite(cr_raw / "0001_mask.png", gt_m)

    cr_out = tmp_path / "proc_chronoroot"
    cr_ids = convert_chronoroot_cvppp(cr_raw.parent, cr_out)
    assert cr_ids == ["plate_01"]
    cr_loader = PlantSequenceLoader(cr_out / "plate_01", modality="NIR")
    pair_nir = next(cr_loader.iter_pairs())
    assert pair_nir.img_t.ndim == 2 and pair_nir.gt_mask_t is not None


def test_week3_adr01_boundary_ablation_and_adr02_r02_adaptive_stride(tmp_path: Path) -> None:
    """Hafta 3: ADR-01 (>= %40 sınır hatası düşüşü), ADR-02 adaptif adım k ve R02 çok-adımlı pencere."""
    from verification.synthetic_simulator import SyntheticWarpParams, generate_synthetic_pair

    # 1. ADR-02 dinamik adım k seçimi ve hızlı salınımda k=1 geri-dönüşü
    assert select_adaptive_stride_k(0.18, current_k=1) == 8   # 0.18 * 8 = 1.44 px in [1.0, 4.0]
    assert select_adaptive_stride_k(0.45, current_k=1) == 4   # 0.45 * 4 = 1.80 px in [1.0, 4.0]
    assert select_adaptive_stride_k(2.20, current_k=1) == 1   # Zaten ideal bantta
    assert select_adaptive_stride_k(5.60, current_k=1) == 1   # Hızlı yaprak salınımı -> örtüşmeyi önle (k=1)

    # 2. R02 düşük SNR (< 2.0) tespiti
    rgb, mask = create_synthetic_rosette_base(256, 256, seed=61)
    rng = np.random.default_rng(61)
    noisy_flow = rng.normal(0.0, 0.25, size=(256, 256, 2)).astype(np.float32)
    snr_low = compute_motion_snr(noisy_flow, mask, current_k=1)
    assert snr_low.is_low_snr_r02
    assert snr_low.recommended_stride_k in (4, 8)

    # 3. R02 B-Planı çok-adımlı pencere (t+1, t+4, t+8) üretimi
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    seq_dir = tmp_path / "pot_multistride"
    write_standard_plant_sequence(
        seq_dir,
        rgb_frames=[bgr] * 10,
        elapsed_hours=[i * 0.25 for i in range(10)],
    )
    loader = PlantSequenceLoader(seq_dir, expected_period_hours=0.25)
    win = loader.iter_multistride_window(0, strides=(1, 4, 8))
    assert set(win.keys()) == {1, 4, 8}
    assert np.isclose(win[1].dt_hours, 0.25)
    assert np.isclose(win[4].dt_hours, 1.00)
    assert np.isclose(win[8].dt_hours, 2.00)

    # 4. ADR-01 S1 vs S2 sınır diverjans hatası düşüşü (>= %40 kanıtı)
    sample = generate_synthetic_pair(rgb, mask, SyntheticWarpParams(alpha=0.04, composite_static_bg=True))
    adr01 = evaluate_adr01_boundary_ablation(
        sample.img_t, sample.img_t1, sample.mask_t, sample.gt_divergence, dt_hours=1.0, erosion_px=2
    )
    assert adr01.passed_adr01_40pct_criterion, (
        f"ADR-01 sınır hatası düşüşü %40 altında kaldı: %{adr01.boundary_error_reduction_pct:.2f}"
    )


def test_week4_adr03_depth_anchoring_and_transparent_timeseries_runner(tmp_path: Path) -> None:
    """Hafta 4: ADR-03 arka plan derinlik çıpalama, z0 kalibrasyonu ve şeffaf 10-günlük seri yürütücü."""
    from m01.depth_anchoring import anchor_relative_depth_to_background, run_m01_timeseries

    rgb, mask = create_synthetic_rosette_base(240, 240, seed=81)
    rng = np.random.default_rng(81)
    depth_ref = np.where(mask > 0, 515.0, 565.0).astype(np.float32)
    depth_ref += rng.normal(0.0, 0.8, size=depth_ref.shape).astype(np.float32)

    # 1. Yapay monoküler ölçek + ofset kayması (Z_bozuk = 1.40 * Z + 38 mm) -> ADR-03 çıpalaması
    drifted = depth_ref * 1.40 + 38.0
    anc = anchor_relative_depth_to_background(depth_ref, drifted, mask, mask)
    assert anc.bg_rmse_before > 200.0
    assert anc.bg_rmse_after < 1.5, f"ADR-03 arka plan derinlik çıpalaması yetersiz: {anc.bg_rmse_after:.3f} mm"

    # 2. Şeffaf zaman serisi koşucusu: 0. kare sadece toprak (<%1 alan -> skipped), 1. ve 2. kare geçerli bitki
    soil_only_bgr = np.full((240, 240, 3), 75, dtype=np.uint8)
    valid_bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    dep_u16 = depth_ref.astype(np.uint16)

    seq_dir = tmp_path / "komatsuna_mock_p01"
    write_standard_plant_sequence(
        seq_dir,
        rgb_frames=[soil_only_bgr, valid_bgr, valid_bgr],
        elapsed_hours=[0.0, 4.0, 8.0],
        depth_frames=[dep_u16, dep_u16, dep_u16],
    )
    loader = PlantSequenceLoader(seq_dir, dataset_name="komatsuna", expected_period_hours=4.0, modality="RGB-D")
    res = run_m01_timeseries(loader, M01Preprocessor(M01Config(enable_alignment=False, depth_border_erosion_px=2)))

    assert len(res.skipped_steps) == 1
    assert res.skipped_steps[0].error_code == ERR_INVALID_FRAME
    assert len(res.valid_outputs) == 1
    assert np.isclose(res.reference_z0_mm, 515.0, atol=3.0)
    assert np.isclose(res.valid_outputs[0][1].diagnostics["sequence_z0_mm"], res.reference_z0_mm)


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
