"""Hafta 8: Tablo 6.2 Ablasyon, ChronoRoot NIR Çapraz Genelleme, Tip-1..4 Hata Analizi ve F05 PC GUI Testleri.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from common.errors import CorruptInputError
from m01.preprocessing import segment_plant_roi
from m01.schema import write_standard_plant_sequence
from verification.synthetic_simulator import create_synthetic_rosette_base
from verification.week8_ablation_and_error_analysis import (
    run_structured_error_taxonomy,
    run_table62_ablation_study,
)
from verification.week8_pc_gui_session import (
    DesktopAnalysisSession,
    verify_cli_gui_sha256_parity,
)


def test_table62_ablation_exp0_to_abl4_component_contributions() -> None:
    """Rapor Tablo 6.2: EXP-0 -> ABL-1..4 bileşen katkıları (B1 toprak düşüşü, B2 ışık EPE, B4 4B sarkma MAE)."""
    rgb, mask = create_synthetic_rosette_base(224, 224, seed=801)
    rows = run_table62_ablation_study(
        [("test_leaf_abl", rgb, mask)],
        num_test_pairs=4,
        seed=42,
        measure_hd_latency=False,
    )
    by_code = {r.experiment_code: r for r in rows}
    assert {"EXP-0 (Base)", "ABL-1", "ABL-2", "ABL-3", "ABL-4 (Tam 4B)"}.issubset(by_code.keys())

    # B1: Toprak ROI maskesi açıldığında toprak sahte diverjansı %100 düşmeli
    assert by_code["ABL-1"].soil_false_div_abs == 0.0
    assert by_code["ABL-1"].soil_false_div_drop_pct >= 99.0

    # B2: Retinex ışık normalizasyonu gama/eğilme altında EPE'yi düşürmeli
    assert by_code["ABL-2"].combined_gamma_epe_px["mean"] <= by_code["EXP-0 (Base)"].combined_gamma_epe_px["mean"]
    assert by_code["ABL-2"].combined_gamma_epe_px["mean"] <= 1.25

    # B4: 4B derinlik düzeltmesi sarkma+12° eğilme hatasını <= %5.0 bandına indirmeli (2B'de > %50)
    assert by_code["ABL-3"].droop_tilt_4d_mae_pct > 50.0
    assert by_code["ABL-4 (Tam 4B)"].droop_tilt_4d_mae_pct <= 5.0


def test_chronoroot_backlit_nir_segmentation_and_cross_dataset_generalization() -> None:
    """Grup 4 ChronoRoot 2.0: Arkadan aydınlatmalı parlak agar plakasında koyu Arabidopsis fideleri segmente edilmeli."""
    h, w = 240, 320
    # Dış koyu Petri çerçevesi (~30), iç parlak arkadan aydınlatmalı agar (~195), ortada koyu fide (~95)
    plate = np.full((h, w), 28, dtype=np.uint8)
    plate[20 : h - 20, 24 : w - 24] = 195
    cv2.line(plate, (160, 75), (160, 175), 92, 6)
    cv2.ellipse(plate, (144, 92), (18, 9), -25, 0, 360, 96, -1)
    cv2.ellipse(plate, (176, 92), (18, 9), 25, 0, 360, 96, -1)

    mask = segment_plant_roi(plate, modality="NIR")
    area_ratio = float(np.count_nonzero(mask)) / float(mask.size)
    # Agar plakası (~%72) yerine yalnızca koyu fide (~%1–%10) segmente edilmeli!
    assert 0.008 <= area_ratio <= 0.15, f"Arkadan aydınlatmalı NIR agar plakası yanlış segmente edildi: {area_ratio:.4f}"
    assert mask[92, 144] == 1 and mask[92, 176] == 1
    assert mask[45, 50] == 0

    # Normal koyu arka plan + parlak ön-plan NIR davranışı da korunmalı
    bright_on_dark = np.full((160, 160), 20, dtype=np.uint8)
    cv2.circle(bright_on_dark, (80, 80), 28, 210, -1)
    mask_bod = segment_plant_roi(bright_on_dark, modality="NIR")
    assert mask_bod[80, 80] == 1 and mask_bod[10, 10] == 0


def test_tip1_to_tip4_structured_error_taxonomy_and_root_cause_panel(tmp_path: Path) -> None:
    """Rapor Bölüm 6.3: Tip-1..Tip-4 yapılandırılmış kök neden hata analizi ve 4x3 ara katman PNG üretimi."""
    rgb, mask = create_synthetic_rosette_base(224, 224, seed=808)
    out_png = tmp_path / "error_taxonomy.png"
    tax = run_structured_error_taxonomy([("err_leaf", rgb, mask)], out_png=out_png, seed=42)

    assert out_png.exists() and out_png.stat().st_size > 10_000
    assert tax["tip2_soil_moss_leakage"]["moss_spots_rejected"] is True
    assert tax["tip2_soil_moss_leakage"]["m01_filtered_miou"] >= tax["tip2_soil_moss_leakage"]["raw_exg_miou"]
    assert tax["tip3_fast_circadian_jump"]["coarse_to_fine_prealign_epe_px"] < tax["tip3_fast_circadian_jump"]["no_prealign_epe_px"]
    assert tax["tip4_specular_leaf_glare"]["with_m01_inpaint_and_deglare_epe_px"] <= tax["tip4_specular_leaf_glare"]["no_inpaint_deglare_epe_px"]
    assert len(tax["transparent_boundary_and_failure_cases"]) >= 4


def test_f05_pc_gui_session_sub200ms_frame_switch_sha256_parity_and_nan_failsafe(tmp_path: Path) -> None:
    """F05 & M04 Fail-Safe: <= 200 ms kare geçişi, CLI-GUI %100 SHA-256 eşliği ve NaN/geçersiz klasörde sıfır çökme."""
    # 1) Geçersiz klasör -> çökmeden error_dump.json yazmalı (Bölüm 4.1 M04)
    sess = DesktopAnalysisSession(error_log_dir=tmp_path / "err_logs")
    bad_res = sess.load_and_run_sequence(tmp_path / "non_existent_folder")
    assert bad_res["ok"] is False
    dump_path = Path(bad_res["error"]["dump_file_path"])
    assert dump_path.exists()
    dump_json = json.loads(dump_path.read_text(encoding="utf-8"))
    assert dump_json["error_code"] == "ERR_INVALID_DIRECTORY"

    # 2) NaN içeren metrik dışa aktarımı -> engellenip error_dump.json kaydı düşmeli
    with pytest.raises(CorruptInputError):
        sess.export_report({"mean_div": float("nan")}, tmp_path / "bad_export")
    assert sess.last_error_dump is not None and sess.last_error_dump.error_code == "ERR_CORRUPT_INPUT"

    # 3) Geçerli 4 karelik zaman serisi: CLI-GUI SHA-256 %100 eşlik ve <= 200 ms kare geçişi
    seq_dir = tmp_path / "gui_sample_plant"
    rgbs, msks = [], []
    base_rgb, base_m = create_synthetic_rosette_base(160, 160, seed=820)
    for k in range(4):
        sc = 1.0 + 0.03 * k
        m_aff = cv2.getRotationMatrix2D((80.0, 80.0), 0.0, sc).astype(np.float32)
        w_rgb = cv2.warpAffine(base_rgb, m_aff, (160, 160), borderMode=cv2.BORDER_REPLICATE)
        w_m = cv2.warpAffine(base_m, m_aff, (160, 160), flags=cv2.INTER_NEAREST, borderValue=0)
        rgbs.append(cv2.cvtColor(w_rgb, cv2.COLOR_RGB2BGR))
        msks.append(w_m * 255)
    write_standard_plant_sequence(seq_dir, rgbs, [0.0, 4.0, 8.0, 12.0], mask_frames=msks)

    parity = verify_cli_gui_sha256_parity(
        seq_dir, tmp_path / "parity_work", modality="RGB", expected_period_hours=4.0, flow_method="farneback", seed=42
    )
    assert parity["sha256_100pct_identical"] is True
    assert parity["passed_f05_le_200ms"] is True
    assert parity["frame_switch_p95_ms"] <= 200.0
    assert Path(parity["preview_png"]).exists()


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
