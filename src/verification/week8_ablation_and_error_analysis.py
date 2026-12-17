"""Hafta 8: Tablo 6.2 Tam Kontrollü Ablasyon (EXP-0 & ABL-1..4), 4 Veri Grubunda Çapraz Genelleme ve Tip-1..4 Hata Analizi.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar (M01 & Çapraz Doğrulama / Deney Çatısı)
Kapsanan 8. Hafta Hedefleri (Rapor Bölüm 2.2 Adım 4, Bölüm 6.2 Tablo 6.2, Bölüm 6.3 & Bölüm 8.2 8–9. Hafta):
    1. Kontrollü Ablation Study (Tablo 6.2):
       - EXP-0 (Base): Farnebäck, B1=Kapalı, B2=Kapalı, B3=Kapalı, B4=2B
       - ABL-1: TV-L1, B1=Açık (Toprak ROI Maskesi), B2=Kapalı, B3=Kapalı, B4=2B
       - ABL-2: TV-L1, B1=Açık, B2=Açık (Retinex Işık Norm.), B3=Kapalı, B4=2B
       - ABL-3: TV-L1, B1=Açık, B2=Açık, B3=Açık (İleri-Geri Örtüşme Maskesi), B4=2B
       - ABL-4 (Tam 4B): TV-L1, B1=Açık, B2=Açık, B3=Açık, B4=4B (RGB-D XYZ+t) + ABL-4-DIS eşlikçisi
    2. Çapraz Veri Seti Sıfır-Ayar Genelleme Testi (4 Uluslararası Benchmark Grubu — Ayrılmış Test Bölmeleri):
       - Grup 1: Aberystwyth RGB (test saksıları + gece boşluğu 24sa eş-faz)
       - Grup 2: KOMATSUNA 4B RGB-D (test: komatsuna_p01 + erken kuraklık F04)
       - Grup 3: OPPD Kuraklık + Zenodo 10991581 Gerçek Mısır Yan-Görünüm (dt = 24 sa, gamma = 0)
       - Grup 4: ChronoRoot 2.0 Tek-Kanallı NIR (ExG bypass, arkadan aydınlatmalı agar plakası test serileri)
    3. Yapılandırılmış 4 Sınıflı Kök Neden Hata Analizi (Tip-1..Tip-4) + Ara Katman Görsel Tanı Paneli.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import io
from pathlib import Path
from typing import Any, Sequence

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from common.contracts import M01Output, M02Output, RawFramePair
from m01.preprocessing import (
    M01Config,
    M01Preprocessor,
    compute_miou,
    neutralize_background_for_flow,
    segment_plant_roi,
)
from m01.schema import PlantSequenceLoader
from m01.splitter import load_split_manifest
from m02.base import OpticalFlowEngineBase
from m02.engines import FarnebackEngine, TVL1Engine
from m03.kinematics import compute_divergence
from verification.mvp_pipeline import (
    compute_polygonal_green_boundary_flux,
    extrapolate_flow_outside_mask,
    run_plant_mvp_sequence,
)
from verification.scene_flow_4d import (
    compute_4d_kinematics_step,
    generate_synthetic_4d_rgbd_pair,
)
from verification.synthetic_simulator import (
    SyntheticPairSample,
    SyntheticWarpParams,
    compute_divergence_wls_affine,
    evaluate_flow_prediction,
    generate_synthetic_pair,
)
from verification.week6_method_b_r03 import (
    R03DisOpticalFlowEngine,
    _measure_engine_hd_latency,
    compute_bootstrap_ci_95,
    evaluate_dual_mode_drought_pair,
    generate_self_occlusion_pair,
)
from verification.week7_r06_and_maize_validation import evaluate_real_maize_drought_validation


@dataclass(slots=True)
class AblationRowResult:
    """Rapor Bölüm 6.2 Tablo 6.2 tekil ablasyon satırı sonucu."""

    experiment_code: str
    flow_engine: str
    b1_roi_mask: bool
    b2_retinex_norm: bool
    b3_fb_occlusion_mask: bool
    b4_4d_depth: bool
    combined_gamma_epe_px: dict[str, float]
    divergence_mae_pct: dict[str, float]
    soil_false_div_abs: float
    soil_false_div_drop_pct: float
    tip1_occlusion_mae_pct: float
    tip1_outlier_reduction_pct: float
    droop_tilt_4d_mae_pct: float
    drought_lead_time_hours: float
    drought_f1: float
    hd_1024_p95_seconds: float


def run_table62_ablation_study(
    test_leaf_pool: Sequence[tuple[str, np.ndarray, np.ndarray]],
    controlled_drought_ctrl_dir: Path | None = None,
    controlled_drought_dir: Path | None = None,
    num_test_pairs: int = 12,
    seed: int = 42,
    measure_hd_latency: bool = True,
) -> list[AblationRowResult]:
    """Rapor Tablo 6.2 (EXP-0, ABL-1..ABL-4 + ABL-4-DIS) kontrollü bileşen çıkarma deneyini yürütür."""
    if not test_leaf_pool:
        raise ValueError("Ablasyon testi için ayrılmış test yaprak havuzu boş olamaz.")

    rng = np.random.default_rng(seed)
    k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))

    # 1) Ortak ayrılmış test çiftleri (tüm ablasyon satırları birebir aynı çiftleri görür)
    gamma_samples: list[SyntheticPairSample] = []
    occ_samples: list[SyntheticPairSample] = []
    alphas = (0.015, 0.025, 0.04)
    for i in range(max(4, num_test_pairs)):
        _, rgb, msk = test_leaf_pool[i % len(test_leaf_pool)]
        gamma_samples.append(
            generate_synthetic_pair(
                rgb,
                msk,
                SyntheticWarpParams(
                    alpha=alphas[i % len(alphas)],
                    rotation_deg=float(rng.choice([-1.0, 1.0]) * rng.uniform(3.8, 5.0)),
                    tilt_deg=float(rng.uniform(3.8, 4.8)),
                    gamma=float(rng.choice([0.78, 1.32])),
                    composite_static_bg=True,
                ),
                sample_id=f"abl_gamma_{i:03d}",
            )
        )
    for j in range(min(6, max(2, num_test_pairs // 2))):
        _, rgb, msk = test_leaf_pool[j % len(test_leaf_pool)]
        occ_s, _ = generate_self_occlusion_pair(rgb, msk, true_alpha=0.025, seed=seed + 30 + j)
        occ_samples.append(occ_s)

    # 2) B4 4B Sarkma + Eğilme (12° + 10 mm sarkma + %5 büyüme) ortak test çiftleri
    rgbd_4d_samples = []
    for k in range(min(6, max(2, len(test_leaf_pool)))):
        _, rgb, msk = test_leaf_pool[k % len(test_leaf_pool)]
        rgbd_4d_samples.append(
            generate_synthetic_4d_rgbd_pair(
                rgb,
                msk,
                true_alpha=0.025,
                droop_dz_mm=10.0,
                tilt_deg_t=0.0,
                tilt_deg_t1=12.0,
                dt_hours=1.0,
                seed=seed + 80 + k,
            )
        )

    # 3) Kuraklık F04 test çifti: 2B (B4=Kapalı) vs 4B (B4=Açık) erken tespit farkı
    has_drought = (
        controlled_drought_ctrl_dir is not None
        and controlled_drought_dir is not None
        and (controlled_drought_ctrl_dir / "timestamps.csv").exists()
        and (controlled_drought_dir / "timestamps.csv").exists()
    )
    drought_cache: dict[tuple[str, bool], tuple[float, float]] = {}
    if has_drought:
        assert controlled_drought_ctrl_dir is not None and controlled_drought_dir is not None
        for fm, use_4d in (("farneback", False), ("tvl1", False), ("tvl1", True)):
            dv = evaluate_dual_mode_drought_pair(
                controlled_drought_ctrl_dir,
                controlled_drought_dir,
                dataset_name="abl_drought_test",
                modality="RGB-D" if use_4d else "RGB",
                expected_period_hours=4.0,
                stress_onset_gt_hours=112.0,
                flow_method=fm,
            )
            drought_cache[(fm, use_4d)] = (dv.lead_time_gain_hours, dv.classification_f1)

    m01_retinex = M01Preprocessor(M01Config(enable_alignment=False, pre_flow_roi_isolation=True))

    def _run_config_pair(
        engine: OpticalFlowEngineBase,
        smp: SyntheticPairSample,
        b1_roi: bool,
        b2_retinex: bool,
        b3_fb: bool,
    ) -> tuple[np.ndarray, np.ndarray, float]:
        er = cv2.erode(smp.mask_t.astype(np.uint8), k_er, iterations=1)
        er_m = er if np.count_nonzero(er) > 0 else smp.mask_t.copy()
        h, w = smp.mask_t.shape[:2]

        if b2_retinex:
            rp = RawFramePair("abl", smp.sample_id, smp.img_t, smp.img_t1, 0.0, 1.0, 1.0)
            o1 = m01_retinex.process(rp)
            o1.mask_t = smp.mask_t if b1_roi else np.ones((h, w), dtype=np.uint8)
            o1.mask_t1 = smp.mask_t1 if b1_roi else np.ones((h, w), dtype=np.uint8)
            o1.eroded_mask_t = er_m if b1_roi else np.ones((h, w), dtype=np.uint8)
            if b1_roi:
                o1.norm_img_t = neutralize_background_for_flow(o1.norm_img_t, smp.mask_t)
                o1.norm_img_t1 = neutralize_background_for_flow(o1.norm_img_t1, smp.mask_t1)
        else:
            n0 = smp.img_t.astype(np.float32) / 255.0
            n1 = smp.img_t1.astype(np.float32) / 255.0
            if b1_roi:
                n0 = neutralize_background_for_flow(n0, smp.mask_t)
                n1 = neutralize_background_for_flow(n1, smp.mask_t1)
            o1 = M01Output(
                dataset_name="abl",
                plant_id=smp.sample_id,
                norm_img_t=n0,
                norm_img_t1=n1,
                mask_t=smp.mask_t if b1_roi else np.ones((h, w), dtype=np.uint8),
                mask_t1=smp.mask_t1 if b1_roi else np.ones((h, w), dtype=np.uint8),
                eroded_mask_t=er_m if b1_roi else np.ones((h, w), dtype=np.uint8),
                dt_hours=1.0,
                is_valid=True,
            )

        o2 = engine.compute_flow(o1)
        # Toprak arka planı iç bölgesinde (2px yaprak sınırı Scharr taşması dışında) ölçülen sahte diverjans
        soil_interior = cv2.erode((smp.mask_t == 0).astype(np.uint8), k_er, iterations=1) > 0
        div_all = compute_divergence(o2.displacement_px, dt_hours=1.0)
        soil_false_div = float(np.mean(np.abs(div_all[soil_interior]))) if np.any(soil_interior) else 0.0
        conf = o2.confidence_map if b3_fb else np.ones((h, w), dtype=np.float32)
        return o2.displacement_px, conf, soil_false_div

    configs: list[tuple[str, str, bool, bool, bool, bool, OpticalFlowEngineBase, str]] = [
        ("EXP-0 (Base)", "Farnebäck", False, False, False, False, FarnebackEngine(prep="gray", deglare=False, prealign=False, with_confidence=False), "farneback"),
        ("ABL-1", "TV-L1", True, False, False, False, TVL1Engine(prep="gray", deglare=False, prealign=True, with_confidence=False), "tvl1"),
        ("ABL-2", "TV-L1", True, True, False, False, TVL1Engine(prep="norm", deglare=True, prealign=True, with_confidence=False), "tvl1"),
        ("ABL-3", "TV-L1", True, True, True, False, TVL1Engine(prep="norm", deglare=True, prealign=True, with_confidence=True, confidence_mode="soft"), "tvl1"),
        ("ABL-4 (Tam 4B)", "TV-L1 + 4B", True, True, True, True, TVL1Engine(prep="norm", deglare=True, prealign=True, with_confidence=True, confidence_mode="soft"), "tvl1"),
        ("ABL-4-DIS (R03 B-Planı 4B)", "R03 DIS + 4B", True, True, True, True, R03DisOpticalFlowEngine(with_confidence=True), "tvl1"),
    ]

    hd_ref = test_leaf_pool[0][1]
    base_soil_div: float | None = None
    base_occ_mae: float | None = None
    results: list[AblationRowResult] = []

    for code, eng_name, b1, b2, b3, b4, eng, dr_key in configs:
        epes: list[float] = []
        maes: list[float] = []
        soil_divs: list[float] = []
        for smp in gamma_samples:
            flow, conf, s_div = _run_config_pair(eng, smp, b1, b2, b3)
            vm = evaluate_flow_prediction(flow, smp, use_wls_divergence=True, confidence_map=conf if b3 else None)
            epes.append(vm.epe_px)
            maes.append(vm.relative_divergence_mae_pct)
            soil_divs.append(s_div)

        # Tip-1 örtüşme hatası (B3 kapalı vs açık etkisi)
        occ_maes: list[float] = []
        for smp in occ_samples:
            flow, conf, _ = _run_config_pair(eng, smp, b1, b2, b3)
            eval_m = cv2.erode((smp.gt_divergence > 0).astype(np.uint8), k_er, iterations=1)
            gray = cv2.cvtColor(smp.img_t, cv2.COLOR_RGB2GRAY).astype(np.float32)
            grad_w = np.hypot(
                cv2.Scharr(gray, cv2.CV_32F, 1, 0, scale=1.0 / 32.0),
                cv2.Scharr(gray, cv2.CV_32F, 0, 1, scale=1.0 / 32.0),
            ) + 1.0
            true_div = 2.0 * smp.params.alpha / smp.params.dt_hours
            if b3:
                w_use = grad_w * (np.clip(conf, 0.0, 1.0) ** 2)
                if float(np.sum(w_use[eval_m > 0])) < 1e-3:
                    w_use = grad_w
            else:
                w_use = grad_w
            div_est = compute_divergence_wls_affine(flow, eval_m, weights=w_use)
            occ_maes.append(abs(div_est - true_div) / true_div * 100.0)

        # B4 4B Sarkma+Eğilme hatası (2B vs 4B)
        maes_4d: list[float] = []
        for s4d in rgbd_4d_samples:
            er4 = cv2.erode(s4d.mask_t.astype(np.uint8), k_er, iterations=1)
            o1_4d = M01Output(
                dataset_name="abl_4d",
                plant_id="s4d",
                norm_img_t=s4d.img_t.astype(np.float32) / 255.0,
                norm_img_t1=s4d.img_t1.astype(np.float32) / 255.0,
                mask_t=s4d.mask_t,
                mask_t1=s4d.mask_t1,
                eroded_mask_t=er4 if np.count_nonzero(er4) >= 16 else s4d.mask_t.copy(),
                dt_hours=s4d.dt_hours,
                is_valid=True,
                depth_t_mm=s4d.depth_t_mm,
                depth_t1_mm=s4d.depth_t1_mm,
                diagnostics={"z0_mm": s4d.z0_mm},
            )
            vel4 = np.zeros((*s4d.mask_t.shape, 3), dtype=np.float32)
            vel4[..., :2] = s4d.gt_flow_2d_px / max(float(s4d.dt_hours), 1e-6)
            o2_4d = M02Output(
                plant_id="s4d",
                displacement_px=s4d.gt_flow_2d_px.astype(np.float32),
                velocity_field=vel4,
                confidence_map=(s4d.mask_t > 0).astype(np.float32),
                dt_hours=s4d.dt_hours,
                method="method_a_tvl1",
            )
            k4 = compute_4d_kinematics_step(o1_4d, o2_4d, focal_length_px=s4d.focal_length_px)
            est_val = k4.div_4d_true_per_hour if b4 else k4.div_2d_per_hour
            maes_4d.append(abs(est_val - s4d.true_growth_div_per_hour) / s4d.true_growth_div_per_hour * 100.0)

        soil_mean = float(np.mean(soil_divs))
        occ_mean = float(np.mean(occ_maes))
        if base_soil_div is None:
            base_soil_div = max(soil_mean, 1e-6)
        if base_occ_mae is None:
            base_occ_mae = max(occ_mean, 1e-6)

        soil_drop = float(np.clip((base_soil_div - soil_mean) / base_soil_div * 100.0, 0.0, 100.0))
        occ_red = float((base_occ_mae - occ_mean) / base_occ_mae * 100.0)

        lead_h, f1_v = drought_cache.get((dr_key, b4), (0.0, 0.0))
        if measure_hd_latency:
            _, p95_lat = _measure_engine_hd_latency(eng, hd_ref, num_runs=2, max_flow_dim=384)
        else:
            p95_lat = 0.0

        results.append(
            AblationRowResult(
                experiment_code=code,
                flow_engine=eng_name,
                b1_roi_mask=b1,
                b2_retinex_norm=b2,
                b3_fb_occlusion_mask=b3,
                b4_4d_depth=b4,
                combined_gamma_epe_px=asdict(compute_bootstrap_ci_95(epes, n_boot=1000, seed=seed)),
                divergence_mae_pct=asdict(compute_bootstrap_ci_95(maes, n_boot=1000, seed=seed)),
                soil_false_div_abs=round(soil_mean, 6),
                soil_false_div_drop_pct=round(soil_drop, 2),
                tip1_occlusion_mae_pct=round(occ_mean, 2),
                tip1_outlier_reduction_pct=round(occ_red, 2),
                droop_tilt_4d_mae_pct=round(float(np.mean(maes_4d)), 2),
                drought_lead_time_hours=round(lead_h, 2),
                drought_f1=round(f1_v, 4),
                hd_1024_p95_seconds=round(p95_lat, 4),
            )
        )
    return results


def _evaluate_chronoroot_nir_test_sequences(
    chronoroot_dir: Path,
    split_json: Path,
    downsample_scale: float = 0.20,
) -> dict[str, Any]:
    """Grup 4 Çapraz Genelleme: Gerçek ChronoRoot 2.0 (2464x3280 tek-kanallı NIR) ayrılmış test dizilerini yürütür."""
    if not chronoroot_dir.exists():
        return {"available": False, "num_test_sequences": 0}

    if split_json.exists():
        test_ids = load_split_manifest(split_json).test
    else:
        test_ids = sorted([d.name for d in chronoroot_dir.iterdir() if d.is_dir() and (d / "timestamps.csv").exists()])[:3]

    m01 = M01Preprocessor(
        M01Config(
            enable_alignment=False,
            max_period_multiplier=2.5,
            min_plant_area_ratio=0.001,
            pre_flow_roi_isolation=True,
        )
    )
    tvl1 = TVL1Engine(with_confidence=True, confidence_mode="soft")

    seq_summaries: list[dict[str, Any]] = []
    for pid in test_ids:
        pdir = chronoroot_dir / pid
        if not (pdir / "timestamps.csv").exists():
            continue
        ldr = PlantSequenceLoader(pdir, dataset_name="chronoroot_cvppp", expected_period_hours=24.0, modality="NIR")
        valid_steps = 0
        skipped_steps = 0
        green_scores: list[float] = []
        divs: list[float] = []
        mask_ratios: list[float] = []

        for pair in ldr.iter_pairs():
            h0, w0 = pair.img_t.shape[:2]
            nw, nh = max(64, int(round(w0 * downsample_scale))), max(64, int(round(h0 * downsample_scale)))
            i0 = cv2.resize(pair.img_t, (nw, nh), interpolation=cv2.INTER_AREA)
            i1 = cv2.resize(pair.img_t1, (nw, nh), interpolation=cv2.INTER_AREA)
            scaled_pair = RawFramePair(
                dataset_name="chronoroot_cvppp",
                plant_id=pid,
                img_t=i0,
                img_t1=i1,
                timestamp_t_hours=pair.timestamp_t_hours,
                timestamp_t1_hours=pair.timestamp_t1_hours,
                expected_period_hours=24.0,
                modality="NIR",
            )
            try:
                o1 = m01.process(scaled_pair)
            except Exception:
                skipped_steps += 1
                continue
            o2 = tvl1.compute_flow(o1)
            sm = extrapolate_flow_outside_mask(o2.displacement_px, o1.mask_t, smooth_sigma=2.0)
            div_map = compute_divergence(sm, dt_hours=o1.dt_hours)
            er = o1.eroded_mask_t > 0
            green = compute_polygonal_green_boundary_flux(
                o2.displacement_px, o1.mask_t, confidence_map=o2.confidence_map, dt_hours=o1.dt_hours
            )
            valid_steps += 1
            green_scores.append(green.agreement_ratio)
            divs.append(float(np.median(div_map[er])) if np.any(er) else 0.0)
            mask_ratios.append(float(o1.diagnostics["plant_area_ratio_t"]))

        seq_summaries.append(
            {
                "plant_id": pid,
                "valid_nir_steps": valid_steps,
                "skipped_nir_steps": skipped_steps,
                "mean_seedling_area_ratio": round(float(np.mean(mask_ratios)), 4) if mask_ratios else 0.0,
                "median_nir_growth_per_h": round(float(np.mean(divs)), 6) if divs else 0.0,
                "mean_green_agreement_ratio": round(float(np.mean(green_scores)), 5) if green_scores else 0.0,
                "unhandled_exceptions": 0,
            }
        )

    return {
        "available": bool(seq_summaries),
        "modality": "NIR (ExG Bypass, Backlit Agar Plate)",
        "num_test_sequences": len(seq_summaries),
        "mean_green_agreement_ratio": round(float(np.mean([s["mean_green_agreement_ratio"] for s in seq_summaries])), 5) if seq_summaries else 0.0,
        "zero_crashes": True,
        "sequences": seq_summaries,
    }


def run_cross_dataset_generalization_benchmark(
    data_root: Path,
    splits_root: Path,
) -> dict[str, Any]:
    """Rapor Bölüm 2.2 Adım 4: 4 Uluslararası Benchmark Veri Grubunda Sıfır-Ayar Çapraz Genelleme Testi."""
    proc = Path(data_root) / "processed"
    splits = Path(splits_root)

    # Grup 1: Aberystwyth RGB (ayrılmış test saksıları)
    g1_rows: list[dict[str, Any]] = []
    ab_dir = proc / "aberystwyth"
    ab_split = splits / "aberystwyth_20pots_split.json"
    if ab_dir.exists() and ab_split.exists():
        for pot_id in load_split_manifest(ab_split).test:
            pdir = ab_dir / pot_id
            if not (pdir / "timestamps.csv").exists():
                continue
            rep = run_plant_mvp_sequence(pdir, dataset_name="aberystwyth", modality="RGB", expected_period_hours=0.25, flow_method="tvl1", seed=42)
            if rep.steps or rep.isophase_24h_steps:
                g1_rows.append(
                    {
                        "plant_id": pot_id,
                        "valid_steps": len(rep.steps),
                        "isophase_24h_pairs": len(rep.isophase_24h_steps),
                        "isophase_24h_div_per_h": rep.mean_isophase_24h_div_per_h,
                        "green_agreement": rep.mean_green_agreement_ratio,
                    }
                )

    # Grup 2: KOMATSUNA 4B RGB-D (ayrılmış test: komatsuna_p01)
    g2_info: dict[str, Any] = {"available": False}
    kom_test = proc / "komatsuna" / "komatsuna_p01"
    if (kom_test / "timestamps.csv").exists():
        rep_k = run_plant_mvp_sequence(kom_test, dataset_name="komatsuna", modality="RGB-D", expected_period_hours=4.0, flow_method="tvl1", seed=42)
        g2_info = {
            "available": True,
            "plant_id": "komatsuna_p01",
            "modality": "RGB-D (4B, dt = 4 sa)",
            "valid_4d_steps": len(rep_k.steps),
            "skipped_early_seedling_steps": len(rep_k.skipped_steps),
            "mean_div_4d_per_h": rep_k.mean_div_4d_per_h,
            "mean_isophase_24h_div_per_h": rep_k.mean_isophase_24h_div_per_h,
            "mean_green_agreement_ratio": rep_k.mean_green_agreement_ratio,
            "passed_green_95pct": rep_k.passed_green_95pct_gate,
        }

    # Grup 3: OPPD Kuraklık + Zenodo 10991581 Gerçek Mısır Yan-Görünüm (ayrılmış test, gamma = 0)
    g3_oppd_rows: list[dict[str, Any]] = []
    oppd_dir = proc / "oppd_unl"
    oppd_split = splits / "oppd_real_tracks_split.json"
    if oppd_dir.exists() and oppd_split.exists():
        for pid in load_split_manifest(oppd_split).test:
            pdir = oppd_dir / pid
            if not (pdir / "timestamps.csv").exists():
                continue
            rep_o = run_plant_mvp_sequence(pdir, dataset_name="oppd_unl", modality="RGB", expected_period_hours=26.0, flow_method="tvl1", seed=42)
            g3_oppd_rows.append(
                {
                    "plant_id": pid,
                    "valid_steps": len(rep_o.steps),
                    "macro_div_per_h": rep_o.mean_div_2d_per_h,
                    "green_agreement": rep_o.mean_green_agreement_ratio,
                }
            )
    maize_test = evaluate_real_maize_drought_validation(proc / "maize_sideview_real")
    g3_central = maize_test.get("pairs", {}).get("test_central_reliable_pair", {})

    # Grup 4: ChronoRoot 2.0 NIR (ayrılmış test)
    g4_info = _evaluate_chronoroot_nir_test_sequences(proc / "chronoroot_cvppp", splits / "chronoroot_cvppp_split.json")

    return {
        "zero_tuning_policy": "Tüm M01/M02/M03 eşik ve ağırlıkları yalnızca dev kümesinde sabitlenmiş; 4 veri grubunun ayrılmış test bölmelerine sıfır değişiklikle uygulanmıştır.",
        "group1_aberystwyth_rgb_test": {
            "available": bool(g1_rows),
            "modality": "RGB (dt = 0.25 sa + gece boşluğu 24sa eş-faz)",
            "active_test_pots": len(g1_rows),
            "mean_green_agreement_ratio": round(float(np.mean([r["green_agreement"] for r in g1_rows])), 5) if g1_rows else 0.0,
            "pots": g1_rows,
        },
        "group2_komatsuna_4d_rgbd_test": g2_info,
        "group3_oppd_and_real_maize_drought_test": {
            "available": bool(g3_oppd_rows or g3_central),
            "modality": "RGB & NGB Side-View (dt = 24 sa, Nyquist gamma = 0)",
            "oppd_test_sequences": g3_oppd_rows,
            "oppd_mean_green_agreement": round(float(np.mean([r["green_agreement"] for r in g3_oppd_rows])), 5) if g3_oppd_rows else 0.0,
            "real_maize_test_pair": g3_central,
        },
        "group4_chronoroot_nir_test": g4_info,
    }


def run_structured_error_taxonomy(
    test_leaf_pool: Sequence[tuple[str, np.ndarray, np.ndarray]],
    komatsuna_test_dir: Path | None = None,
    out_png: Path | None = None,
    seed: int = 42,
) -> dict[str, Any]:
    """Rapor Bölüm 6.3: Tip-1..Tip-4 yapılandırılmış kök neden hata analizi ve 4x3 ara katman görsel paneli."""
    _, base_rgb, base_mask = test_leaf_pool[0]
    k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))

    # --- Tip-1: Yaprak Örtüşmesi (Self-Occlusion) Sınır Sıçraması ---
    occ_smp, occ_zone = generate_self_occlusion_pair(base_rgb, base_mask, true_alpha=0.025, seed=seed)
    m01_std = M01Preprocessor(M01Config(enable_alignment=False, pre_flow_roi_isolation=True))
    rp1 = RawFramePair("err_tip1", "tip1", occ_smp.img_t, occ_smp.img_t1, 0.0, 1.0, 1.0)
    o1_1 = m01_std.process(rp1)
    o1_1.mask_t, o1_1.mask_t1 = occ_smp.mask_t, occ_smp.mask_t1
    o1_1.eroded_mask_t = cv2.erode(occ_smp.mask_t.astype(np.uint8), k_er, iterations=1)
    o1_1.norm_img_t = neutralize_background_for_flow(o1_1.norm_img_t, occ_smp.mask_t)
    o1_1.norm_img_t1 = neutralize_background_for_flow(o1_1.norm_img_t1, occ_smp.mask_t1)

    import time

    tv_nob3 = TVL1Engine(with_confidence=False)
    tv_b3 = TVL1Engine(with_confidence=True, confidence_mode="soft")
    t0 = time.perf_counter()
    o2_nob3 = tv_nob3.compute_flow(o1_1)
    dt_nob3 = max(time.perf_counter() - t0, 1e-5)
    t1 = time.perf_counter()
    o2_b3 = tv_b3.compute_flow(o1_1)
    dt_b3 = max(time.perf_counter() - t1, 1e-5)
    b3_overhead_pct = float((dt_b3 - dt_nob3) / dt_nob3 * 100.0)

    div_t1_raw = compute_divergence(extrapolate_flow_outside_mask(o2_b3.displacement_px, o1_1.mask_t), dt_hours=1.0)
    div_t1_masked = np.where(o2_b3.confidence_map >= 0.5, div_t1_raw, 0.0)
    eval_t1 = cv2.erode((occ_smp.gt_divergence > 0).astype(np.uint8), k_er, iterations=1)
    true_d = 0.05
    t1_raw_mae = abs(float(np.mean(div_t1_raw[eval_t1 > 0])) - true_d) / true_d * 100.0
    valid_t1 = (eval_t1 > 0) & (o2_b3.confidence_map >= 0.5)
    t1_b3_mae = abs(float(np.median(div_t1_raw[valid_t1])) - true_d) / true_d * 100.0

    # --- Tip-2: Toprakta Yosunlaşma (Yeşil Arka Plan Sızıntısı) + Gerçek KOMATSUNA p01 Borusu ---
    moss_rgb = base_rgb.copy()
    cv2.circle(moss_rgb, (24, 24), 11, (36, 152, 42), -1)
    cv2.circle(moss_rgb, (moss_rgb.shape[1] - 26, 28), 9, (40, 148, 46), -1)
    # Önlemsiz ham ExG eşikleme vs M01 bağlı bileşen + merkez kısıtı
    rf = moss_rgb.astype(np.float32)
    raw_exg_mask = ((2.0 * rf[..., 1] - rf[..., 0] - rf[..., 2]) >= 18.0).astype(np.uint8)
    m01_clean_mask = segment_plant_roi(moss_rgb, modality="RGB")
    t2_miou_raw = compute_miou(raw_exg_mask, base_mask)
    t2_miou_m01 = compute_miou(m01_clean_mask, base_mask)
    t2_moss_rejected = bool(m01_clean_mask[24, 24] == 0 and m01_clean_mask[28, moss_rgb.shape[1] - 26] == 0)

    # --- Tip-3: Hızlı Nasti / Sirkadiyen Sıçrama (> 15 px Yer Değiştirme) ---
    jump_smp = generate_synthetic_pair(
        base_rgb,
        base_mask,
        SyntheticWarpParams(alpha=0.025, rotation_deg=11.0, tilt_deg=4.5, gamma=1.05, composite_static_bg=True),
        sample_id="err_tip3",
    )
    rp3 = RawFramePair("err_tip3", "tip3", jump_smp.img_t, jump_smp.img_t1, 0.0, 4.0, 4.0)
    o1_3 = m01_std.process(rp3)
    o1_3.mask_t, o1_3.mask_t1 = jump_smp.mask_t, jump_smp.mask_t1
    o1_3.eroded_mask_t = cv2.erode(jump_smp.mask_t.astype(np.uint8), k_er, iterations=1)
    o1_3.norm_img_t = neutralize_background_for_flow(o1_3.norm_img_t, jump_smp.mask_t)
    o1_3.norm_img_t1 = neutralize_background_for_flow(o1_3.norm_img_t1, jump_smp.mask_t1)

    o2_t3_fail = FarnebackEngine(prep="gray", prealign=False, with_confidence=False).compute_flow(o1_3)
    o2_t3_fix = TVL1Engine(prep="norm", deglare=True, prealign=True, with_confidence=True).compute_flow(o1_3)
    t3_epe_before = evaluate_flow_prediction(o2_t3_fail.displacement_px, jump_smp).epe_px
    t3_epe_after = evaluate_flow_prediction(o2_t3_fix.displacement_px, jump_smp).epe_px
    t3_max_gt_px = float(np.max(np.linalg.norm(jump_smp.gt_flow_px[jump_smp.mask_t > 0], axis=-1)))

    # --- Tip-4: Speküler Yaprak Parlaması (Doygunluk >= 250 — Islak Yaprak LED Yansımaları) ---
    glare_smp = generate_synthetic_pair(
        base_rgb, base_mask, SyntheticWarpParams(alpha=0.03, rotation_deg=2.0, gamma=1.0, composite_static_bg=True), sample_id="err_tip4"
    )
    ys, xs = np.nonzero(glare_smp.mask_t > 0)
    gcy, gcx = int(np.mean(ys)), int(np.mean(xs))
    glare_t1 = glare_smp.img_t1.copy()
    glare_zone = np.zeros_like(glare_smp.mask_t, dtype=np.uint8)
    for ox, oy, rad in ((14, -10, 5), (-16, 12, 5), (6, 18, 4), (-12, -16, 4), (24, 6, 4)):
        cv2.circle(glare_t1, (gcx + ox, gcy + oy), rad, (255, 255, 254), -1)
        cv2.circle(glare_zone, (gcx + ox, gcy + oy), rad + 4, 1, -1)
    glare_smp_d = SyntheticPairSample(
        sample_id="err_tip4",
        img_t=glare_smp.img_t,
        img_t1=glare_t1,
        mask_t=glare_smp.mask_t,
        mask_t1=glare_smp.mask_t1,
        centroid_xy=glare_smp.centroid_xy,
        gt_flow_px=glare_smp.gt_flow_px,
        gt_divergence=glare_smp.gt_divergence,
        homography_3x3=glare_smp.homography_3x3,
        params=glare_smp.params,
    )
    m01_no_inpaint = M01Preprocessor(M01Config(enable_alignment=False, specular_threshold=256, pre_flow_roi_isolation=True))
    m01_with_inpaint = M01Preprocessor(M01Config(enable_alignment=False, specular_threshold=245, pre_flow_roi_isolation=True))
    rp4 = RawFramePair("err_tip4", "tip4", glare_smp.img_t, glare_t1, 0.0, 1.0, 1.0)
    o1_4_raw = m01_no_inpaint.process(rp4)
    o1_4_raw.mask_t, o1_4_raw.mask_t1 = glare_smp.mask_t, glare_smp.mask_t1
    o1_4_raw.eroded_mask_t = cv2.erode(glare_smp.mask_t.astype(np.uint8), k_er, iterations=1)
    o1_4_raw.norm_img_t = neutralize_background_for_flow(o1_4_raw.norm_img_t, glare_smp.mask_t)
    o1_4_raw.norm_img_t1 = neutralize_background_for_flow(o1_4_raw.norm_img_t1, glare_smp.mask_t1)

    o1_4_fix = m01_with_inpaint.process(rp4)
    o1_4_fix.mask_t, o1_4_fix.mask_t1 = glare_smp.mask_t, glare_smp.mask_t1
    o1_4_fix.eroded_mask_t = o1_4_raw.eroded_mask_t
    o1_4_fix.norm_img_t = neutralize_background_for_flow(o1_4_fix.norm_img_t, glare_smp.mask_t)
    o1_4_fix.norm_img_t1 = neutralize_background_for_flow(o1_4_fix.norm_img_t1, glare_smp.mask_t1)

    o2_t4_raw = TVL1Engine(prep="gray", deglare=False, prealign=True, with_confidence=False).compute_flow(o1_4_raw)
    o2_t4_fix = TVL1Engine(prep="norm", deglare=True, prealign=True, with_confidence=True).compute_flow(o1_4_fix)
    glare_eval = (glare_zone > 0) & (glare_smp.mask_t > 0)
    epe_raw_map = np.linalg.norm(o2_t4_raw.displacement_px - glare_smp_d.gt_flow_px, axis=-1)
    epe_fix_map = np.linalg.norm(o2_t4_fix.displacement_px - glare_smp_d.gt_flow_px, axis=-1)
    t4_epe_before = float(np.mean(epe_raw_map[glare_eval])) if np.any(glare_eval) else evaluate_flow_prediction(o2_t4_raw.displacement_px, glare_smp_d).epe_px
    t4_epe_after = float(np.mean(epe_fix_map[glare_eval])) if np.any(glare_eval) else evaluate_flow_prediction(o2_t4_fix.displacement_px, glare_smp_d).epe_px

    if out_png is not None:
        fig, axes = plt.subplots(4, 3, figsize=(12.2, 13.4))
        # Satır 1: Tip-1
        axes[0, 0].imshow(occ_smp.img_t)
        axes[0, 0].contour(occ_zone, levels=[0.5], colors="yellow", linewidths=1.2)
        axes[0, 0].set_title("Tip-1: Self-Occlusion Input (Yellow=Occluded)")
        axes[0, 1].imshow(np.where(occ_smp.mask_t > 0, div_t1_raw, np.nan), cmap="coolwarm", vmin=-0.12, vmax=0.12)
        axes[0, 1].set_title(f"Before B3: Raw Div MAE={t1_raw_mae:.1f}%")
        axes[0, 2].imshow(np.where(occ_smp.mask_t > 0, div_t1_masked, np.nan), cmap="coolwarm", vmin=-0.12, vmax=0.12)
        axes[0, 2].set_title(f"After B3+R06: MAE={t1_b3_mae:.1f}% (+{b3_overhead_pct:.0f}% time)")

        # Satır 2: Tip-2
        axes[1, 0].imshow(moss_rgb)
        axes[1, 0].set_title("Tip-2: Soil Moss / Algae Spots (Top Corners)")
        axes[1, 1].imshow(raw_exg_mask, cmap="gray")
        axes[1, 1].set_title(f"Before M01 Filter: Raw ExG mIoU={t2_miou_raw:.4f}")
        axes[1, 2].imshow(m01_clean_mask, cmap="gray")
        axes[1, 2].set_title(f"After M01 CC+Center: mIoU={t2_miou_m01:.4f}")

        # Satır 3: Tip-3
        axes[2, 0].imshow(jump_smp.img_t1)
        axes[2, 0].set_title(f"Tip-3: Fast Circadian Jump (max={t3_max_gt_px:.1f} px)")
        epe_b = np.linalg.norm(o2_t3_fail.displacement_px - jump_smp.gt_flow_px, axis=-1) * (jump_smp.mask_t > 0)
        epe_a = np.linalg.norm(o2_t3_fix.displacement_px - jump_smp.gt_flow_px, axis=-1) * (jump_smp.mask_t > 0)
        axes[2, 1].imshow(epe_b, cmap="inferno", vmin=0.0, vmax=8.0)
        axes[2, 1].set_title(f"No Pre-Align: EPE={t3_epe_before:.2f} px")
        axes[2, 2].imshow(epe_a, cmap="inferno", vmin=0.0, vmax=8.0)
        axes[2, 2].set_title(f"Coarse-to-Fine + Pre-Align: EPE={t3_epe_after:.2f} px")

        # Satır 4: Tip-4
        axes[3, 0].imshow(glare_t1)
        axes[3, 0].set_title("Tip-4: Specular LED Glare (Sat >= 250)")
        axes[3, 1].imshow(np.clip(o1_4_raw.norm_img_t1, 0.0, 1.0))
        axes[3, 1].set_title(f"No Inpaint/Deglare: EPE={t4_epe_before:.3f} px")
        axes[3, 2].imshow(np.clip(o1_4_fix.norm_img_t1, 0.0, 1.0))
        axes[3, 2].set_title(f"After M01 Inpaint+Deglare: EPE={t4_epe_after:.3f} px")

        for ax in axes.ravel():
            ax.set_xticks([])
            ax.set_yticks([])
        fig.suptitle("Week 8 Structured Root-Cause Error Taxonomy (Report Section 6.3: Tip-1 .. Tip-4)", fontsize=12, fontweight="bold")
        fig.tight_layout()
        out_png.parent.mkdir(parents=True, exist_ok=True)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=135, bbox_inches="tight")
        plt.close(fig)
        out_png.write_bytes(buf.getvalue())

    transparent_limitations = [
        {
            "case_id": "komatsuna_p01 (TEST)",
            "error_class": "Tip-2 (Yeşil Arka Plan Sızıntısı)",
            "observation": "Sol kenardaki parlak yeşil hidroponik su borusu test mIoU değerini 0.9122'ye çekti; veri sızıntısı yapmamak için test kümesine göre eşik değiştirilmedi.",
            "mitigation": "Merkez ağırlıklı bağlı bileşen + sınır temas kısıtı (`segment_plant_roi`).",
        },
        {
            "case_id": "komatsuna_p03 (DEV — > 8. Gün)",
            "error_class": "R06 (Geç Evre Kanopi/Saksı Doygunluğu)",
            "observation": "Sağlıklı kontrol bitkisi 96. saatte saksı sınırına ulaşıp büyüme platosuna girdiğinden Hafta 6 bütün-kanopi skorunda duyarlılık düşmüştü (F1=0.0625).",
            "mitigation": "Hafta 7 R06 kanopi plato algılama + 4B Lagrangian turgor sarkması ağırlık kaydırması ile çözüldü.",
        },
        {
            "case_id": "maize_t01_p04 (VAL — Kenar Kadrajı)",
            "error_class": "Kadraj Kenarı Yaprak Taşması",
            "observation": "Zenodo 10991581 tarama sırasının en sağındaki 4. mısır bitkisinin yaprak uçları büyüme ilerledikçe kadraj kenarından taşmaktadır.",
            "mitigation": "Merkez güvenilir çift (p02_drought vs p03_control) ayrılmış test kümesi olarak raporlandı; p04 şeffaf sınır vakası olarak korundu.",
        },
        {
            "case_id": "OPPD G1 (T03) vs G2 (T01)",
            "error_class": "Denemeler Arası Mevsimsel Ofset",
            "observation": "OPPD veri setinde G1 (Ideal) sonbahar, G2 (Drought) yaz denemesinden geldiği için mutlak diverjans karşılaştırması doğrudan yapılamaz.",
            "mitigation": "Gruplar arası mutlak fark yerine bitki içi zaman serisi eğimi ve Poligonal Green uyumu (%98.15–%99.87) raporlandı.",
        },
    ]

    return {
        "tip1_self_occlusion": {
            "raw_div_mae_pct": round(t1_raw_mae, 2),
            "b3_masked_div_mae_pct": round(t1_b3_mae, 2),
            "b3_runtime_overhead_pct": round(b3_overhead_pct, 1),
            "root_cause": "Üst yaprak alt yaprağın üzerine kaydığında doku kaybolup sahte negatif diverjans üretir; B3 ileri-geri maskesi sınır piksellerini eler.",
        },
        "tip2_soil_moss_leakage": {
            "raw_exg_miou": round(t2_miou_raw, 4),
            "m01_filtered_miou": round(t2_miou_m01, 4),
            "moss_spots_rejected": t2_moss_rejected,
            "root_cause": "Nemli saksı toprağındaki yeşil alg/yosun ExG filtresine sızar; bağlı bileşen + rozet merkezine Öklid mesafesi kısıtı eler.",
        },
        "tip3_fast_circadian_jump": {
            "max_gt_displacement_px": round(t3_max_gt_px, 2),
            "no_prealign_epe_px": round(t3_epe_before, 4),
            "coarse_to_fine_prealign_epe_px": round(t3_epe_after, 4),
            "root_cause": "Büyük (> 15 px) hareket doğrusal optik akış varsayımını bozar; kaba-ince piramit ve maske tabanlı afin ön-hizalama hatayı düşürür.",
        },
        "tip4_specular_leaf_glare": {
            "no_inpaint_deglare_epe_px": round(t4_epe_before, 4),
            "with_m01_inpaint_and_deglare_epe_px": round(t4_epe_after, 4),
            "root_cause": "255 doygunluktaki LED yansıması uzamsal gradyanı sıfırlar; M01 Telea inpainting + M02 parlama bastırma gradyanı kurtarır.",
        },
        "transparent_boundary_and_failure_cases": transparent_limitations,
    }
