"""Hafta 7: R06 Kanopi Doygunluğu/Yoğun Örtüşme B-C Planı, Gerçek Yaprak Bileşen Merdiveni ve Gerçek Mısır Doğrulaması.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar (M01, Çapraz Doğrulama & Hafta 7 Deney Çatısı)
Entegre Edilen Ekip Modülleri:
    - M01 (Ahmed Taha Özpınar): NGB yan-görünüm mısır segmentasyonu, R05 üst-raf hizalama, ADR-01/03 derinlik
    - M02 (Ahmet Eren Aktaş — PR #6): FarnebackEngine & TVL1Engine `confidence_mode="soft"` vs `"binary"`
    - M03 (Sinan Kabak — PR #5): `gunluk_buyume_hizi`, `stres_alarmi`, `renk_alarmi` (`src/m03/stres.py`)
      ile `compute_divergence`, `compute_curl` (`src/m03/kinematics.py`)

Kapsanan 7. Hafta Hedefleri (Rapor Bölüm 6.1, Bölüm 7 R04/R06 & Bölüm 8.2 6–7. Hafta Kilometre Taşı):
    1. R06 B-Planı (Bölgesel Yaprak Ucu / Üst Kanopi Kinematik Takip) ve C-Planı (IQR / %15–%85 Budanmış Medyan)
       ile yoğun Tip-1 yaprak örtüşmesinde (> %40) ve geç evre saksı/kanopi doygunluğunda (`komatsuna_p03`)
       duyarlılık kaybının giderilmesi.
    2. PR #6 Çapraz Doğrulaması: `confidence_mode="soft"` vs `"binary"` ve gerçek ayrılmış `Aberystwyth test`
       yaprakları üzerinde 4 basamaklı adil bileşen merdiveni (Ham -> +Norm -> +Parlama -> +Ön-Hizalama/B3 Tam).
    3. PR #5 & R04 Gerçek Veri Doğrulaması: Zenodo 10991581 gerçek yan-görünüm mısır kuraklık serisinde
       (`maize_t01_p02_drought` vs `maize_t01_p03_control`, `dt = 24 sa`, Nyquist `gamma = 0`) dikey sarkma
       hızı (`v_yan`), makro-kinematik büyüme düşüşü ve `m03.stres` erken stres alarmı çapraz doğrulaması.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np

from common.contracts import M01Output, M02Output, RawFramePair
from m01.drought_pipeline import (
    TurgorChlorosisParams,
    compute_sideview_leaf_droop_series,
    extract_sequence_color_series,
    generate_controlled_turgor_chlorosis_sequence,
)
from m01.preprocessing import M01Config, M01Preprocessor, neutralize_background_for_flow
from m01.schema import PlantSequenceLoader
from m02.base import OpticalFlowEngineBase
from m02.engines import FarnebackEngine, TVL1Engine
from m03.kinematics import compute_divergence
from m03.stres import gunluk_buyume_hizi, renk_alarmi, stres_alarmi
from verification.mvp_pipeline import (
    MVP4DKinematicsAnalyzer,
    SceneFlow4DM02Adapter,
    extrapolate_flow_outside_mask,
    run_plant_mvp_sequence,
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
    compute_bootstrap_ci_95,
    evaluate_dual_mode_drought_pair,
)


@dataclass(slots=True)
class R06KinematicSummary:
    """Rapor Bölüm 7 R06: Yoğun örtüşme ve kanopi doygunluğunda bölgesel (B-Planı) ve budanmış (C-Planı) kinematik özet."""

    reliable_pixel_ratio: float
    unreliable_fraction: float
    canopy_area_ratio: float
    r06_occlusion_triggered: bool
    r06_saturation_triggered: bool
    active_plan: str
    raw_whole_leaf_div_per_h: float
    apex_upper_div_per_h: float
    iqr_trimmed_median_div_per_h: float
    r06_fused_div_per_h: float
    apex_pixel_count: int


def compute_r06_regional_apex_and_trimmed_kinematics(
    m01_out: M01Output,
    m02_out: M02Output,
    min_confidence: float = 0.50,
    r06_unreliable_trigger: float = 0.40,
    saturation_area_threshold: float = 0.34,
    smooth_sigma: float = 2.0,
) -> R06KinematicSummary:
    """R06 B-Planı (Yaprak Ucu / Üst Kanopi Bölgesel Takip) ve C-Planı (IQR / %15–%85 Budanmış Medyan) hesabı."""
    dt = max(float(m02_out.dt_hours), 1e-6)
    leaf_mask = m01_out.mask_t > 0
    eval_mask = (
        (m01_out.eroded_mask_t > 0)
        if int(np.count_nonzero(m01_out.eroded_mask_t)) >= 16
        else leaf_mask
    )
    h, w = leaf_mask.shape[:2]
    canopy_area_ratio = float(np.count_nonzero(leaf_mask)) / float(max(h * w, 1))

    conf = np.asarray(m02_out.confidence_map, dtype=np.float32)
    reliable_mask = eval_mask & (conf >= min_confidence)
    eval_count = max(int(np.count_nonzero(eval_mask)), 1)
    reliable_ratio = float(np.count_nonzero(reliable_mask)) / float(eval_count)
    unreliable_frac = float(1.0 - reliable_ratio)

    r06_occ_trig = bool(unreliable_frac > r06_unreliable_trigger)
    r06_sat_trig = bool(canopy_area_ratio >= saturation_area_threshold)

    flow = np.asarray(m02_out.displacement_px, dtype=np.float32)
    smooth_flow = extrapolate_flow_outside_mask(flow, m01_out.mask_t, smooth_sigma=smooth_sigma)
    div_2d = compute_divergence(smooth_flow, dt_hours=dt)

    # 4B perspektif + eğim terimleri (varsa)
    z0_mm = float(m01_out.diagnostics.get("sequence_z0_mm", m01_out.diagnostics.get("z0_mm", 530.0)))
    persp_scalar = 0.0
    tilt_scalar = 0.0
    div_4d_map = div_2d.copy()
    if (
        m02_out.delta_z_lag_mm is not None
        and m02_out.cos_theta_t is not None
        and m02_out.cos_theta_t1 is not None
    ):
        persp_map = (2.0 * m02_out.delta_z_lag_mm.astype(np.float32)) / (max(z0_mm, 1.0) * dt)
        d_ln_cos = float(
            (np.log(max(float(m02_out.cos_theta_t1), 1e-4)) - np.log(max(float(m02_out.cos_theta_t), 1e-4))) / dt
        )
        tilt_scalar = -d_ln_cos
        div_4d_map = div_2d + persp_map + tilt_scalar
        if np.any(eval_mask):
            persp_scalar = float(np.mean(persp_map[eval_mask]))

    raw_whole = float(np.mean(div_4d_map[eval_mask])) if np.any(eval_mask) else 0.0

    # --- R06 C-Planı: IQR [Q1 - 1.5*IQR, Q3 + 1.5*IQR] + %15–%85 Budanmış Gürbüz Medyan ---
    active_vals = div_4d_map[reliable_mask] if int(np.count_nonzero(reliable_mask)) >= 12 else div_4d_map[eval_mask]
    if active_vals.size >= 8:
        q1, q3 = np.percentile(active_vals, [25.0, 75.0])
        iqr = max(float(q3 - q1), 1e-6)
        p15, p85 = np.percentile(active_vals, [15.0, 85.0])
        lo_b = max(float(q1 - 1.5 * iqr), float(p15))
        hi_b = min(float(q3 + 1.5 * iqr), float(p85))
        trimmed = active_vals[(active_vals >= lo_b) & (active_vals <= hi_b)]
        iqr_trimmed_med = float(np.median(trimmed)) if trimmed.size > 0 else float(np.median(active_vals))
    elif active_vals.size > 0:
        iqr_trimmed_med = float(np.median(active_vals))
    else:
        iqr_trimmed_med = 0.0

    # --- R06 B-Planı: Bölgesel Yaprak Ucu (Leaf Apex) ve Üst Katman Kinematik Takibi ---
    apex_mask = np.zeros_like(eval_mask, dtype=bool)
    ys, xs = np.nonzero(eval_mask)
    if ys.size >= 16:
        cx, cy = float(np.mean(xs)), float(np.mean(ys))
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        rad = np.hypot(xx - cx, yy - cy)

        # RGB-D varsa alt yaprak gölgelerini elemek için üst kanopi katmanını (Z <= p65) izole et
        upper_layer = reliable_mask.copy()
        if m01_out.depth_t_mm is not None:
            valid_z = reliable_mask & (m01_out.depth_t_mm > 0.0)
            if int(np.count_nonzero(valid_z)) >= 24:
                z_p65 = float(np.percentile(m01_out.depth_t_mm[valid_z], 65.0))
                upper_layer = valid_z & (m01_out.depth_t_mm <= z_p65)

        # Bağlı bileşen bazlı güvenilir üst yaprak lobu seçimi (ortalama C >= 0.55)
        n_lbl, lbl_map, stats, _ = cv2.connectedComponentsWithStats(upper_layer.astype(np.uint8), connectivity=8)
        clean_upper = np.zeros_like(eval_mask, dtype=bool)
        for lbl in range(1, n_lbl):
            if stats[lbl, cv2.CC_STAT_AREA] < 16:
                continue
            comp = lbl_map == lbl
            if float(np.mean(conf[comp])) >= 0.55:
                clean_upper |= comp
        if int(np.count_nonzero(clean_upper)) < 20:
            clean_upper = reliable_mask if int(np.count_nonzero(reliable_mask)) >= 16 else eval_mask

        # Aktif büyüyen dış/uç yaprak bölgesi (leaf apex halkası: r >= p45)
        r_vals = rad[clean_upper]
        r_cut = float(np.percentile(r_vals, 45.0)) if r_vals.size > 0 else 0.0
        apex_cand = clean_upper & (rad >= r_cut)
        apex_mask = apex_cand if int(np.count_nonzero(apex_cand)) >= 20 else clean_upper

    apex_count = int(np.count_nonzero(apex_mask))
    if apex_count >= 16:
        gray = (
            np.clip(cv2.cvtColor(m01_out.norm_img_t, cv2.COLOR_RGB2GRAY) * 255.0, 0, 255).astype(np.float32)
            if m01_out.norm_img_t.ndim == 3
            else (m01_out.norm_img_t * 255.0).astype(np.float32)
        )
        gx = cv2.Scharr(gray, cv2.CV_32F, 1, 0, scale=1.0 / 32.0)
        gy = cv2.Scharr(gray, cv2.CV_32F, 0, 1, scale=1.0 / 32.0)
        # Sürekli güven haritasının karesi (C^2) aykırı sınır noktalarını sertçe bastırır
        soft_w = (np.hypot(gx, gy) + 1.0) * (np.clip(conf, 0.0, 1.0) ** 2)
        if float(np.sum(soft_w[apex_mask])) < 1e-3:
            soft_w = np.hypot(gx, gy) + 1.0
        wls_2d = compute_divergence_wls_affine(flow, apex_mask.astype(np.uint8), weights=soft_w, dt_hours=dt)
        if m02_out.delta_z_lag_mm is not None:
            persp_apex = float(np.mean((2.0 * m02_out.delta_z_lag_mm[apex_mask]) / (max(z0_mm, 1.0) * dt)))
        else:
            persp_apex = persp_scalar
        apex_div = float(wls_2d + persp_apex + tilt_scalar)
    else:
        apex_div = iqr_trimmed_med

    if r06_occ_trig and r06_sat_trig:
        active_plan = "R06_B_AND_C_OCCLUSION_SATURATION"
        fused = 0.60 * apex_div + 0.40 * iqr_trimmed_med
    elif r06_occ_trig:
        active_plan = "R06_B_AND_C_HEAVY_OCCLUSION"
        fused = 0.65 * apex_div + 0.35 * iqr_trimmed_med
    elif r06_sat_trig:
        active_plan = "R06_B_APEX_SATURATION"
        fused = 0.70 * apex_div + 0.30 * iqr_trimmed_med
    else:
        active_plan = "STANDARD_WLS_CONFIDENT"
        fused = apex_div

    return R06KinematicSummary(
        reliable_pixel_ratio=round(reliable_ratio, 4),
        unreliable_fraction=round(unreliable_frac, 4),
        canopy_area_ratio=round(canopy_area_ratio, 4),
        r06_occlusion_triggered=r06_occ_trig,
        r06_saturation_triggered=r06_sat_trig,
        active_plan=active_plan,
        raw_whole_leaf_div_per_h=round(raw_whole, 6),
        apex_upper_div_per_h=round(apex_div, 6),
        iqr_trimmed_median_div_per_h=round(iqr_trimmed_med, 6),
        r06_fused_div_per_h=round(float(fused), 6),
        apex_pixel_count=apex_count,
    )


def generate_heavy_multi_leaf_occlusion_pair(
    base_rgb: np.ndarray,
    base_mask: np.ndarray,
    true_alpha: float = 0.025,
    seed: int = 42,
) -> tuple[SyntheticPairSample, np.ndarray]:
    """R06 Tetikleyici Testi: Yaprak alanının > %40'ını iki zıt yönlü üst yaprak lobuyla örten yoğun Tip-1 çifti."""
    sample = generate_synthetic_pair(
        base_rgb,
        base_mask,
        SyntheticWarpParams(alpha=true_alpha, rotation_deg=0.0, tilt_deg=0.0, gamma=1.0, composite_static_bg=True),
        sample_id="r06_heavy_occlusion",
    )
    h, w = base_mask.shape[:2]
    rng = np.random.default_rng(seed)
    ys, xs = np.nonzero(base_mask > 0)
    cx = int(np.mean(xs)) if xs.size else w // 2
    cy = int(np.mean(ys)) if ys.size else h // 2
    rx = max(18, int(0.32 * (np.max(xs) - np.min(xs)))) if xs.size else int(w * 0.18)
    ry = max(14, int(0.24 * (np.max(ys) - np.min(ys)))) if ys.size else int(h * 0.14)

    img_t = sample.img_t.copy()
    img_t1 = sample.img_t1.copy()
    mask_t = sample.mask_t.copy()
    mask_t1 = sample.mask_t1.copy()
    occluded_zone = np.zeros((h, w), dtype=bool)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    lobes = [
        ((cx + int(0.30 * rx), cy - int(0.28 * ry)), (rx, ry), -22, (-12.0, 9.0), 0),
        ((cx - int(0.26 * rx), cy + int(0.30 * ry)), (int(rx * 0.95), int(ry * 0.90)), 28, (11.0, -8.0), 1),
    ]
    for center, axes, angle, (dx_o, dy_o), idx in lobes:
        occ_t = np.zeros((h, w), dtype=np.uint8)
        cv2.ellipse(occ_t, center, axes, angle, 0, 360, 1, -1)
        occ_tex = np.zeros((h, w, 3), dtype=np.uint8)
        vein = 20.0 * np.sin(0.42 * xx + (0.31 if idx == 0 else -0.34) * yy) + rng.normal(0.0, 3.0, size=(h, w))
        occ_tex[..., 0] = np.clip(42 + 0.35 * vein, 18, 95).astype(np.uint8)
        occ_tex[..., 1] = np.clip(160 + vein, 100, 225).astype(np.uint8)
        occ_tex[..., 2] = np.clip(48 + 0.35 * vein, 18, 95).astype(np.uint8)

        m_shift = np.array([[1.0, 0.0, dx_o], [0.0, 1.0, dy_o]], dtype=np.float32)
        occ_t1 = cv2.warpAffine(occ_t, m_shift, (w, h), flags=cv2.INTER_NEAREST, borderValue=0)
        tex_t1 = cv2.warpAffine(occ_tex, m_shift, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

        img_t[occ_t > 0] = occ_tex[occ_t > 0]
        img_t1[occ_t1 > 0] = tex_t1[occ_t1 > 0]
        mask_t = np.maximum(mask_t, occ_t)
        mask_t1 = np.maximum(mask_t1, occ_t1)
        occluded_zone |= ((sample.mask_t > 0) & (occ_t == 0) & (occ_t1 > 0)) | ((occ_t > 0) ^ (occ_t1 > 0))

    occ_sample = SyntheticPairSample(
        sample_id=sample.sample_id,
        img_t=img_t,
        img_t1=img_t1,
        mask_t=mask_t,
        mask_t1=mask_t1,
        centroid_xy=sample.centroid_xy,
        gt_flow_px=sample.gt_flow_px,
        gt_divergence=sample.gt_divergence,
        homography_3x3=sample.homography_3x3,
        params=sample.params,
    )
    return occ_sample, occluded_zone.astype(np.uint8)


def evaluate_r06_heavy_overlap_and_soft_confidence(
    test_leaf_pool: Sequence[tuple[str, np.ndarray, np.ndarray]],
    num_pairs: int = 8,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """PR #6 + R06 Çapraz Doğrulaması: Yoğun Tip-1 yaprak örtüşmesinde binary vs soft güven ve R06 B/C-Planı."""
    if not test_leaf_pool:
        raise ValueError("Test yaprak havuzu boş olamaz.")

    k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    m01_eval = M01Preprocessor(M01Config(enable_alignment=False))

    occ_cases: list[tuple[SyntheticPairSample, np.ndarray]] = []
    for i in range(max(2, num_pairs)):
        _, rgb, msk = test_leaf_pool[i % len(test_leaf_pool)]
        occ_cases.append(generate_heavy_multi_leaf_occlusion_pair(rgb, msk, true_alpha=0.025, seed=seed + i))

    engine_specs: list[tuple[str, str, OpticalFlowEngineBase, OpticalFlowEngineBase]] = [
        (
            "baseline_farneback_full",
            "Farnebäck (Tam + Soft vs Binary)",
            FarnebackEngine(prep="norm", deglare=True, prealign=True, with_confidence=True, confidence_mode="binary"),
            FarnebackEngine(prep="norm", deglare=True, prealign=True, with_confidence=True, confidence_mode="soft"),
        ),
        (
            "method_a_tvl1",
            "Yöntem A (TV-L1 — PR #6 Soft vs Binary)",
            TVL1Engine(with_confidence=True, confidence_mode="binary"),
            TVL1Engine(with_confidence=True, confidence_mode="soft"),
        ),
        (
            "method_b_r03_dis",
            "Yöntem B / R03 B-Planı (DIS + B3 Soft)",
            R03DisOpticalFlowEngine(with_confidence=True),
            R03DisOpticalFlowEngine(with_confidence=True),
        ),
    ]

    results: list[dict[str, Any]] = []
    for key, label, eng_bin, eng_soft in engine_specs:
        raw_maes: list[float] = []
        bin_wls_maes: list[float] = []
        soft_wls_maes: list[float] = []
        r06_maes: list[float] = []
        unrel_fracs: list[float] = []
        r06_triggers = 0

        for smp, _ in occ_cases:
            rp = RawFramePair("week7_r06", smp.sample_id, smp.img_t, smp.img_t1, 0.0, 1.0, 1.0)
            o1 = m01_eval.process(rp)
            o1.mask_t = smp.mask_t
            o1.mask_t1 = smp.mask_t1
            er = cv2.erode(smp.mask_t.astype(np.uint8), k_er, iterations=1)
            o1.eroded_mask_t = er if np.count_nonzero(er) > 0 else smp.mask_t.copy()
            o1.norm_img_t = neutralize_background_for_flow(o1.norm_img_t, o1.mask_t)
            o1.norm_img_t1 = neutralize_background_for_flow(o1.norm_img_t1, o1.mask_t1)

            o2_bin = eng_bin.compute_flow(o1)
            o2_soft = eng_soft.compute_flow(o1)

            true_div = 2.0 * smp.params.alpha / smp.params.dt_hours
            # Alttaki büyüyen yaprak maskesi (gerçek büyüme hızı bilinen bölge)
            eval_base = cv2.erode((smp.gt_divergence > 0).astype(np.uint8), k_er, iterations=1)
            if np.count_nonzero(eval_base) < 16:
                eval_base = (smp.gt_divergence > 0).astype(np.uint8)

            # 1) Ham tüm maske ortalama diverjans hatası (Ahmet Eren'in Hafta 6'da %84-%106 gördüğü mod)
            sm_raw = extrapolate_flow_outside_mask(o2_soft.displacement_px, o1.mask_t, smooth_sigma=2.0)
            div_map = compute_divergence(sm_raw, dt_hours=1.0)
            raw_mean = float(np.mean(div_map[eval_base > 0]))
            raw_maes.append(abs(raw_mean - true_div) / true_div * 100.0)

            gray = cv2.cvtColor(smp.img_t, cv2.COLOR_RGB2GRAY).astype(np.float32)
            grad_w = np.hypot(
                cv2.Scharr(gray, cv2.CV_32F, 1, 0, scale=1.0 / 32.0),
                cv2.Scharr(gray, cv2.CV_32F, 0, 1, scale=1.0 / 32.0),
            ) + 1.0

            # 2) İkili B3 güven maskeli WLS
            w_bin = grad_w * (o2_bin.confidence_map >= 0.5).astype(np.float32)
            if float(np.sum(w_bin[eval_base > 0])) < 1e-3:
                w_bin = grad_w
            div_bin = compute_divergence_wls_affine(o2_bin.displacement_px, eval_base, weights=w_bin)
            bin_wls_maes.append(abs(div_bin - true_div) / true_div * 100.0)

            # 3) Sürekli (PR #6 soft) güven C^2 ağırlıklı WLS
            w_soft = grad_w * (np.clip(o2_soft.confidence_map, 0.0, 1.0) ** 2)
            if float(np.sum(w_soft[eval_base > 0])) < 1e-3:
                w_soft = grad_w
            div_soft = compute_divergence_wls_affine(o2_soft.displacement_px, eval_base, weights=w_soft)
            soft_wls_maes.append(abs(div_soft - true_div) / true_div * 100.0)

            # 4) R06 B-Planı (Yaprak Ucu / Güvenilir Üst Lob) + C-Planı (IQR Budanmış Medyan)
            o1_r06 = M01Output(
                dataset_name=o1.dataset_name,
                plant_id=o1.plant_id,
                norm_img_t=o1.norm_img_t,
                norm_img_t1=o1.norm_img_t1,
                mask_t=eval_base,
                mask_t1=o1.mask_t1,
                eroded_mask_t=eval_base,
                dt_hours=o1.dt_hours,
                is_valid=True,
                diagnostics=o1.diagnostics,
            )
            r06_sum = compute_r06_regional_apex_and_trimmed_kinematics(o1_r06, o2_soft)
            r06_maes.append(abs(r06_sum.r06_fused_div_per_h - true_div) / true_div * 100.0)
            unrel_fracs.append(r06_sum.unreliable_fraction)
            if r06_sum.r06_occlusion_triggered:
                r06_triggers += 1

        raw_m = float(np.mean(raw_maes))
        bin_m = float(np.mean(bin_wls_maes))
        soft_m = float(np.mean(soft_wls_maes))
        r06_m = float(np.mean(r06_maes))
        best_r06_or_soft = min(soft_m, r06_m)
        red_pct = float((raw_m - best_r06_or_soft) / max(raw_m, 1e-5) * 100.0)

        results.append(
            {
                "engine_key": key,
                "label": label,
                "num_pairs": len(occ_cases),
                "mean_unreliable_fraction": round(float(np.mean(unrel_fracs)), 4),
                "r06_trigger_count": r06_triggers,
                "raw_mean_div_mae_pct": round(raw_m, 2),
                "binary_b3_wls_mae_pct": round(bin_m, 2),
                "soft_b3_wls_mae_pct": round(soft_m, 2),
                "r06_fused_mae_pct": round(r06_m, 2),
                "error_reduction_raw_to_r06_pct": round(red_pct, 2),
            }
        )
    return results


def _inject_specular_glare_spot(rgb_img: np.ndarray, mask: np.ndarray, seed: int) -> np.ndarray:
    """Tip-4 bileşen merdiveni testi için yaprak içine küçük speküler LED parlaması (255) ekler."""
    out = rgb_img.copy()
    ys, xs = np.nonzero(mask > 0)
    if ys.size < 25:
        return out
    rng = np.random.default_rng(seed)
    idx = int(rng.integers(0, ys.size))
    cy, cx = int(ys[idx]), int(xs[idx])
    cv2.circle(out, (cx, cy), 6, (254, 255, 253), -1)
    return out


def evaluate_real_leaf_component_ladder(
    test_leaf_pool: Sequence[tuple[str, np.ndarray, np.ndarray]],
    num_pairs: int = 12,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Ahmet Eren PR #6 / Hafta 7 Hedefi: Gerçek ayrılmış Aberystwyth test yapraklarında 4 basamaklı bileşen merdiveni."""
    if not test_leaf_pool:
        raise ValueError("Bileşen merdiveni için test yaprak havuzu boş olamaz.")

    rng = np.random.default_rng(seed)
    k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    samples: list[SyntheticPairSample] = []
    alphas = (0.015, 0.025, 0.04)

    for i in range(max(4, num_pairs)):
        _, rgb, msk = test_leaf_pool[i % len(test_leaf_pool)]
        smp = generate_synthetic_pair(
            rgb,
            msk,
            SyntheticWarpParams(
                alpha=alphas[i % len(alphas)],
                rotation_deg=float(rng.choice([-1.0, 1.0]) * rng.uniform(3.5, 5.0)),
                tilt_deg=float(rng.uniform(3.5, 4.8)),
                gamma=float(rng.choice([0.82, 1.24])),
                composite_static_bg=True,
            ),
            sample_id=f"real_ladder_{i:03d}",
        )
        # t+1 karesine gerçekçi sera LED speküler parlaması ekle (Basamak 2 katkısını ölçmek için)
        glared_t1 = _inject_specular_glare_spot(smp.img_t1, smp.mask_t1, seed=seed + 100 + i)
        samples.append(
            SyntheticPairSample(
                sample_id=smp.sample_id,
                img_t=smp.img_t,
                img_t1=glared_t1,
                mask_t=smp.mask_t,
                mask_t1=smp.mask_t1,
                centroid_xy=smp.centroid_xy,
                gt_flow_px=smp.gt_flow_px,
                gt_divergence=smp.gt_divergence,
                homography_3x3=smp.homography_3x3,
                params=smp.params,
            )
        )

    m01_norm = M01Preprocessor(M01Config(enable_alignment=False, specular_threshold=255))
    m01_deglare = M01Preprocessor(M01Config(enable_alignment=False, specular_threshold=245))

    def _build_m01(smp: SyntheticPairSample, use_m01_norm: bool, use_deglare: bool, use_soft_roi: bool) -> M01Output:
        er = cv2.erode(smp.mask_t.astype(np.uint8), k_er, iterations=1)
        er_m = er if np.count_nonzero(er) > 0 else smp.mask_t.copy()
        if not use_m01_norm:
            n0 = smp.img_t.astype(np.float32) / 255.0
            n1 = smp.img_t1.astype(np.float32) / 255.0
            return M01Output(
                dataset_name="week7_ladder",
                plant_id=smp.sample_id,
                norm_img_t=n0,
                norm_img_t1=n1,
                mask_t=smp.mask_t,
                mask_t1=smp.mask_t1,
                eroded_mask_t=er_m,
                dt_hours=1.0,
                is_valid=True,
            )
        proc = m01_deglare if use_deglare else m01_norm
        rp = RawFramePair("week7_ladder", smp.sample_id, smp.img_t, smp.img_t1, 0.0, 1.0, 1.0)
        o1 = proc.process(rp)
        o1.mask_t = smp.mask_t
        o1.mask_t1 = smp.mask_t1
        o1.eroded_mask_t = er_m
        if use_soft_roi:
            o1.norm_img_t = neutralize_background_for_flow(o1.norm_img_t, o1.mask_t)
            o1.norm_img_t1 = neutralize_background_for_flow(o1.norm_img_t1, o1.mask_t1)
        return o1

    ladder_configs: list[tuple[str, str, bool, bool, bool, OpticalFlowEngineBase]] = [
        ("farneback_rung0_raw", "Farnebäck — Basamak 0 (Ham)", False, False, False, FarnebackEngine(prep="gray", deglare=False, prealign=False, with_confidence=False)),
        ("farneback_rung1_norm", "Farnebäck — Basamak 1 (+Işık Norm)", True, False, False, FarnebackEngine(prep="norm", deglare=False, prealign=False, with_confidence=False)),
        ("farneback_rung2_deglare", "Farnebäck — Basamak 2 (+Parlama)", True, True, False, FarnebackEngine(prep="norm", deglare=True, prealign=False, with_confidence=False)),
        ("farneback_rung3_full", "Farnebäck — Basamak 3 (+Ön-Hiz. & B3 Tam)", True, True, True, FarnebackEngine(prep="norm", deglare=True, prealign=True, with_confidence=True, confidence_mode="soft")),
        ("tvl1_rung0_raw", "TV-L1 — Basamak 0 (Ham)", False, False, False, TVL1Engine(prep="gray", deglare=False, prealign=False, with_confidence=False)),
        ("tvl1_rung1_norm", "TV-L1 — Basamak 1 (+Işık Norm)", True, False, False, TVL1Engine(prep="norm", deglare=False, prealign=False, with_confidence=False)),
        ("tvl1_rung2_deglare", "TV-L1 — Basamak 2 (+Parlama)", True, True, False, TVL1Engine(prep="norm", deglare=True, prealign=False, with_confidence=False)),
        ("tvl1_rung3_full", "TV-L1 — Basamak 3 (+Ön-Hiz. & B3 Tam)", True, True, True, TVL1Engine(prep="norm", deglare=True, prealign=True, with_confidence=True, confidence_mode="soft")),
        ("r03_dis_rung0_raw", "R03 DIS — Basamak 0 (Ön-Hiz. Kapalı)", False, False, False, R03DisOpticalFlowEngine(prealign=False, with_confidence=False)),
        ("r03_dis_rung3_full", "R03 DIS — Basamak 3 (Tam + B3)", True, True, True, R03DisOpticalFlowEngine(prealign=True, with_confidence=True)),
    ]

    rows: list[dict[str, Any]] = []
    for key, label, use_norm, use_deg, use_roi, engine in ladder_configs:
        epes: list[float] = []
        maes: list[float] = []
        for smp in samples:
            o1 = _build_m01(smp, use_norm, use_deg, use_roi)
            o2 = engine.compute_flow(o1)
            vm = evaluate_flow_prediction(o2.displacement_px, smp, use_wls_divergence=True, confidence_map=o2.confidence_map)
            epes.append(vm.epe_px)
            maes.append(vm.relative_divergence_mae_pct)

        ci_epe = compute_bootstrap_ci_95(epes, n_boot=1000, seed=seed)
        ci_mae = compute_bootstrap_ci_95(maes, n_boot=1000, seed=seed)
        rows.append(
            {
                "config_key": key,
                "label": label,
                "num_pairs": len(samples),
                "epe_px": asdict(ci_epe),
                "divergence_mae_pct": asdict(ci_mae),
                "passed_f02_combined_le_125": bool(ci_epe.mean <= 1.25),
            }
        )
    return rows


def evaluate_r06_canopy_saturation_recovery(
    komatsuna_dir: Path,
    controlled_drought_root: Path,
    stress_onset_hours: float = 112.0,
    alarm_z_threshold: float = 1.65,
    chlorosis_z_threshold: float = 2.0,
    persistence_steps: int = 2,
) -> dict[str, Any]:
    """Hafta 7 (R06): Geç evre saksı doygunluğunda (`komatsuna_p03`) bölgesel R06 + öz-kalibreli stres kurtarması.

    Hafta 6'da `komatsuna_p03` sağlıklı kontrol bitkisi 96. saatte saksı kenarına ulaşıp büyümesi doğal
    plato yaptığı için yalnızca eşzamanlı kontrole kıyaslama duyarlılığı düşürmüştü. Burada `R06` üst-kanopi
    yaprak ucu diverjansı + bitkinin kendi `t0` öncesi sağlıklı kalibrasyon penceresi (Bölüm 3.2) birleştirilerek
    hem doygun `dev p03` hem de `val p02` ve `test p01` üzerinde `0` kontrol yanlış alarmıyla doğrulama yapılır.
    """
    prm = TurgorChlorosisParams(stress_onset_hours=stress_onset_hours, chlorosis_lag_hours=40.0, max_droop_mm=18.0)
    plant_splits = [
        ("dev_komatsuna_p03", "komatsuna_p03"),
        ("val_komatsuna_p02", "komatsuna_p02"),
        ("test_komatsuna_p01", "komatsuna_p01"),
    ]

    summary: dict[str, Any] = {}
    for split_key, pid in plant_splits:
        src_dir = komatsuna_dir / pid
        if not src_dir.exists():
            continue
        ctrl_dir = controlled_drought_root / f"{pid}_control"
        dr_dir = controlled_drought_root / f"{pid}_drought"
        if not (ctrl_dir / "timestamps.csv").exists() or not (dr_dir / "timestamps.csv").exists():
            generate_controlled_turgor_chlorosis_sequence(
                src_dir, ctrl_dir, dr_dir, params=prm, expected_period_hours=4.0
            )

        # Tek geçişli MVP koşusu: hem Hafta 6 baz (R06 öncesi) hem Hafta 7 R06 skoru aynı seriden hesaplanır
        ctrl_mvp = run_plant_mvp_sequence(ctrl_dir, dataset_name=split_key, modality="RGB-D", expected_period_hours=4.0, flow_method="tvl1", seed=42)
        dr_mvp = run_plant_mvp_sequence(dr_dir, dataset_name=split_key, modality="RGB-D", expected_period_hours=4.0, flow_method="tvl1", seed=42)
        dr_cols, _ = extract_sequence_color_series(dr_dir, dataset_name=split_key, expected_period_hours=4.0, calibration_hours=stress_onset_hours)
        dr_col_map = {c.frame_id: c for c in dr_cols}

        # R06 tetikleyici: sağlıklı serinin geç evre plato tespiti (son 48sa büyümesi ilk 48sa'in %55'inin altına inmişse)
        early_ctrl = [s.rolling_24h_div_4d_per_h for s in ctrl_mvp.steps if 48.0 <= s.timestamp_t1_hours <= 112.0]
        late_ctrl = [s.rolling_24h_div_4d_per_h for s in ctrl_mvp.steps if s.timestamp_t1_hours >= 140.0]
        sat_ratio = float(np.mean(late_ctrl) / max(float(np.mean(early_ctrl)), 1e-4)) if (early_ctrl and late_ctrl) else 1.0
        canopy_plateau_detected = bool(sat_ratio < 0.55)

        def _cum_sag(steps: Sequence[Any]) -> list[float]:
            rates: list[float] = []
            cum_dz = 0.0
            for st in steps:
                z0 = max(float(st.z0_ref_mm), 1.0)
                dt = max(float(st.dt_hours), 1e-3)
                dz = float(st.mean_delta_z_lag_mm)
                if float(st.timestamp_t1_hours) > stress_onset_hours:
                    cum_dz = max(0.0, cum_dz + dz)
                else:
                    cum_dz = max(0.0, 0.5 * cum_dz + max(0.0, dz))
                rates.append(0.45 * (max(0.0, dz) / (z0 * dt)) + 0.55 * (cum_dz / (z0 * 16.0)))
            return rates

        ctrl_sag = _cum_sag(ctrl_mvp.steps)
        dr_sag = _cum_sag(dr_mvp.steps)

        # Öz-kalibrasyon penceresi (t0 öncesi son 48 sa — Rapor Bölüm 3.2)
        win_lo = max(16.0, stress_onset_hours - 48.0)
        cal_idx = [i for i, s in enumerate(dr_mvp.steps) if win_lo <= s.timestamp_t1_hours <= stress_onset_hours]
        cal_sags = [dr_sag[i] for i in cal_idx] or dr_sag[: max(3, len(dr_sag) // 3)]

        def _ms(vals: Sequence[float], floor: float) -> tuple[float, float]:
            a = np.asarray(vals, dtype=np.float64)
            mu = float(np.mean(a)) if a.size else 0.0
            sd = float(np.std(a)) if a.size else floor
            return mu, max(sd, 0.18 * abs(mu), floor)

        d_self_mu, d_self_sd = _ms(cal_sags, 2.5e-4)

        def _eval_mode(enable_r06: bool) -> dict[str, Any]:
            def _score_step(st: Any, sag_v: float) -> float:
                t_h = float(st.timestamp_t1_hours)
                w_pairs = [(i, s) for i, s in enumerate(ctrl_mvp.steps) if (t_h - 28.0) <= float(s.timestamp_t1_hours) <= (t_h + 12.0)]
                if len(w_pairs) < 4:
                    w_pairs = list(enumerate(ctrl_mvp.steps))
                ws = [p[1] for p in w_pairs]
                wsg = [ctrl_sag[p[0]] for p in w_pairs]

                gm, gs = _ms([s.rolling_24h_div_4d_per_h for s in ws], 0.0022)
                cm, cs = _ms([s.circadian_amplitude_per_h for s in ws], 0.0020)
                dm, ds = _ms(wsg, 2.5e-4)
                rm, rs = _ms([s.curl_abs_mean_per_h for s in ws], 0.0020)

                z_g = max(0.0, -(st.rolling_24h_div_4d_per_h - gm) / gs)
                z_c = max(0.0, -(st.circadian_amplitude_per_h - cm) / cs)
                z_d = max(0.0, (sag_v - dm) / ds)
                z_r = max(0.0, (st.curl_abs_mean_per_h - rm) / rs)

                if enable_r06 and canopy_plateau_detected:
                    z_d_self = max(0.0, (sag_v - d_self_mu) / d_self_sd)
                    z_d_comb = max(z_d, 0.85 * z_d_self)
                    return float(0.20 * z_g + 0.10 * z_c + 0.55 * z_d_comb + 0.15 * z_r)
                return float(0.40 * z_g + 0.15 * z_c + 0.35 * z_d + 0.10 * z_r)

            ctrl_fa = 0
            c_consec = 0
            y_true: list[int] = []
            y_pred: list[int] = []
            for cs_st, cs_sg in zip(ctrl_mvp.steps, ctrl_sag):
                sc = _score_step(cs_st, cs_sg)
                y_true.append(0)
                y_pred.append(1 if sc >= alarm_z_threshold else 0)
                c_consec = (c_consec + 1) if sc >= alarm_z_threshold else 0
                if c_consec >= persistence_steps:
                    ctrl_fa += 1

            kin_h: float | None = None
            col_h: float | None = None
            k_con, cl_con = 0, 0
            for ds_st, ds_sg in zip(dr_mvp.steps, dr_sag):
                sc = _score_step(ds_st, ds_sg)
                t_ev = float(ds_st.timestamp_t1_hours)
                col_rec = dr_col_map.get(ds_st.frame_id_t1)
                chl_z = col_rec.chlorosis_z_score if col_rec is not None else 0.0
                is_gt = 1 if t_ev >= (stress_onset_hours + 4.0 - 1e-6) else 0
                y_true.append(is_gt)
                y_pred.append(1 if sc >= alarm_z_threshold else 0)

                k_con = (k_con + 1) if sc >= alarm_z_threshold else 0
                if k_con >= persistence_steps and kin_h is None and t_ev >= stress_onset_hours:
                    kin_h = t_ev
                cl_con = (cl_con + 1) if chl_z >= chlorosis_z_threshold else 0
                if cl_con >= persistence_steps and col_h is None and t_ev >= stress_onset_hours:
                    col_h = t_ev

            max_h = max((s.timestamp_t1_hours for s in dr_mvp.steps), default=stress_onset_hours)
            eff_col = col_h if col_h is not None else max_h
            lead_v = float(eff_col - kin_h) if kin_h is not None else 0.0
            tp = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 1 and yp == 1)
            fp = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 0 and yp == 1)
            fn = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 1 and yp == 0)
            prec = float(tp / max(tp + fp, 1))
            rec = float(tp / max(tp + fn, 1))
            f1_v = float(2.0 * prec * rec / max(prec + rec, 1e-6))
            return {
                "kinematic_alarm_hours": kin_h,
                "color_chlorosis_alarm_hours": col_h,
                "lead_time_gain_hours": round(lead_v, 2),
                "f1": round(f1_v, 4),
                "precision": round(prec, 4),
                "recall": round(rec, 4),
                "control_false_alarms": ctrl_fa,
                "passed_f04_24h_and_f1": bool(kin_h is not None and lead_v >= 24.0 and f1_v >= 0.88),
            }

        summary[split_key] = {
            "plant_id": pid,
            "canopy_plateau_detected": canopy_plateau_detected,
            "late_vs_early_control_growth_ratio": round(sat_ratio, 4),
            "week6_before_r06": _eval_mode(enable_r06=False),
            "week7_after_r06": _eval_mode(enable_r06=True),
        }
    return summary


def evaluate_real_maize_drought_validation(maize_dir: Path) -> dict[str, Any]:
    """Hafta 7 (R04 & PR #5 Entegrasyon): Gerçek Zenodo 10991581 yan-görünüm mısır kuraklık serisi doğrulaması."""
    maize_dir = Path(maize_dir)
    if not maize_dir.exists():
        return {"available": False, "reason": f"Dizin bulunamadı: {maize_dir}"}

    pairs = [
        ("test_central_reliable_pair", "maize_t01_p02_drought", "maize_t01_p03_control", "Merkez güvenilir ayrılmış test çifti"),
        ("boundary_edge_pair", "maize_t01_p04_drought", "maize_t01_p01_control", "Kenar kadraj sınır analizi çifti (yaprak taşması riski)"),
    ]

    pair_reports: dict[str, Any] = {}
    csv_rows: list[dict[str, Any]] = []

    for pair_key, dr_id, ctrl_id, desc in pairs:
        dr_dir = maize_dir / dr_id
        ctrl_dir = maize_dir / ctrl_id
        if not (dr_dir / "timestamps.csv").exists() or not (ctrl_dir / "timestamps.csv").exists():
            continue

        # 1) M01 R04 C-Planı: Yan-görünüm dikey sarkma (v_yan) + DIS akış dikey hızı + NGB canlılık (gamma = 0)
        dr_steps = compute_sideview_leaf_droop_series(
            dr_dir, expected_period_hours=24.0, camera_mode="NGB", compute_optical_flow_droop=True
        )
        ctrl_steps = compute_sideview_leaf_droop_series(
            ctrl_dir, expected_period_hours=24.0, camera_mode="NGB", compute_optical_flow_droop=True
        )
        if not dr_steps or not ctrl_steps:
            continue

        # Gün-0 dahil alan ve canlılık dizilerini çıkar (Sinan Kabak'ın m03.stres çapraz doğrulaması için)
        def _daily_area_and_vitality(pdir: Path) -> tuple[list[float], list[float], list[float], list[str]]:
            ldr = PlantSequenceLoader(pdir, dataset_name="maize_sideview_real", expected_period_hours=24.0, modality="RGB")
            from m01.drought_pipeline import segment_ngb_maize_roi

            areas, vits, hrs, isos = [], [], [], []
            for rec in ldr.records:
                rgb, _, gt = ldr._read_single(rec)
                m_ngb, ndvi = segment_ngb_maize_roi(rgb, color_order="RGB")
                m = (gt > 0).astype(np.uint8) if gt is not None else m_ngb
                areas.append(float(max(np.count_nonzero(m), 1)))
                vits.append(float(np.mean(ndvi[m > 0])) if np.any(m > 0) else 0.0)
                hrs.append(float(rec.elapsed_hours))
                isos.append(rec.timestamp_iso)
            return areas, vits, hrs, isos

        a_dr, v_dr, h_dr, iso_dr = _daily_area_and_vitality(dr_dir)
        a_ct, v_ct, h_ct, _ = _daily_area_and_vitality(ctrl_dir)
        n_days = min(len(a_dr), len(a_ct))
        a_dr, v_dr, h_dr, iso_dr = a_dr[:n_days], v_dr[:n_days], h_dr[:n_days], iso_dr[:n_days]
        a_ct, v_ct = a_ct[:n_days], v_ct[:n_days]

        # Sinan Kabak PR #5 `src/m03/stres.py` ile çapraz doğrulama
        rate_dr = gunluk_buyume_hizi(a_dr)
        rate_ct = gunluk_buyume_hizi(a_ct)
        m03_growth_alarm_day = stres_alarmi(rate_dr, rate_ct, esik=0.15, ust_uste=2)
        m03_color_alarm_day = renk_alarmi(v_dr, v_ct, esik=0.05, ust_uste=2)

        obs_last_day = n_days - 1
        if m03_growth_alarm_day is not None and m03_color_alarm_day is not None:
            lead_days = m03_color_alarm_day - m03_growth_alarm_day
            lead_hours = float(h_dr[m03_color_alarm_day] - h_dr[m03_growth_alarm_day])
        elif m03_growth_alarm_day is not None:
            lead_days = obs_last_day - m03_growth_alarm_day
            lead_hours = float(h_dr[obs_last_day] - h_dr[m03_growth_alarm_day])
        else:
            lead_days = 0
            lead_hours = 0.0

        # M01 -> M02 (TV-L1) -> M03 makro-kinematik (gamma=0) boru hattı ve Poligonal Green uyumu (merkez çiftte)
        green_dr = 0.0
        green_ct = 0.0
        macro_div_dr = 0.0
        macro_div_ct = 0.0
        if pair_key == "test_central_reliable_pair":
            mvp_dr = run_plant_mvp_sequence(dr_dir, dataset_name="maize_sideview_real", modality="RGB", expected_period_hours=26.0, flow_method="tvl1", seed=42)
            mvp_ct = run_plant_mvp_sequence(ctrl_dir, dataset_name="maize_sideview_real", modality="RGB", expected_period_hours=26.0, flow_method="tvl1", seed=42)
            green_dr = mvp_dr.mean_green_agreement_ratio
            green_ct = mvp_ct.mean_green_agreement_ratio
            macro_div_dr = mvp_dr.mean_div_2d_per_h
            macro_div_ct = mvp_ct.mean_div_2d_per_h

        for d_idx in range(n_days):
            step_dr = dr_steps[d_idx - 1] if d_idx > 0 and d_idx - 1 < len(dr_steps) else None
            step_ct = ctrl_steps[d_idx - 1] if d_idx > 0 and d_idx - 1 < len(ctrl_steps) else None
            csv_rows.append(
                {
                    "pair_key": pair_key,
                    "day_index": d_idx,
                    "timestamp_iso": iso_dr[d_idx],
                    "elapsed_hours": round(h_dr[d_idx], 2),
                    "drought_area_px": int(a_dr[d_idx]),
                    "control_area_px": int(a_ct[d_idx]),
                    "drought_area_norm": round(a_dr[d_idx] / max(a_dr[0], 1.0), 4),
                    "control_area_norm": round(a_ct[d_idx] / max(a_ct[0], 1.0), 4),
                    "drought_ngb_vitality": round(v_dr[d_idx], 5),
                    "control_ngb_vitality": round(v_ct[d_idx], 5),
                    "drought_v_yan_px_per_h": step_dr.vertical_droop_velocity_px_per_h if step_dr else 0.0,
                    "control_v_yan_px_per_h": step_ct.vertical_droop_velocity_px_per_h if step_ct else 0.0,
                    "drought_flow_droop_px_per_h": step_dr.flow_lateral_droop_px_per_h if step_dr else 0.0,
                    "control_flow_droop_px_per_h": step_ct.flow_lateral_droop_px_per_h if step_ct else 0.0,
                    "drought_height_vel_px_per_h": step_dr.canopy_height_change_px_per_h if step_dr else 0.0,
                    "control_height_vel_px_per_h": step_ct.canopy_height_change_px_per_h if step_ct else 0.0,
                }
            )

        pair_reports[pair_key] = {
            "description": desc,
            "drought_plant_id": dr_id,
            "control_plant_id": ctrl_id,
            "num_days": n_days,
            "nyquist_gamma": 0.0,
            "drought_total_area_growth_ratio": round(a_dr[-1] / max(a_dr[0], 1.0), 3),
            "control_total_area_growth_ratio": round(a_ct[-1] / max(a_ct[0], 1.0), 3),
            "mean_drought_v_yan_px_per_h": round(float(np.mean([s.vertical_droop_velocity_px_per_h for s in dr_steps])), 5),
            "mean_control_v_yan_px_per_h": round(float(np.mean([s.vertical_droop_velocity_px_per_h for s in ctrl_steps])), 5),
            "mean_drought_flow_droop_px_per_h": round(float(np.mean([s.flow_lateral_droop_px_per_h for s in dr_steps])), 5),
            "mean_control_flow_droop_px_per_h": round(float(np.mean([s.flow_lateral_droop_px_per_h for s in ctrl_steps])), 5),
            "mean_drought_height_vel_px_per_h": round(float(np.mean([s.canopy_height_change_px_per_h for s in dr_steps])), 5),
            "mean_control_height_vel_px_per_h": round(float(np.mean([s.canopy_height_change_px_per_h for s in ctrl_steps])), 5),
            "m03_stres_growth_alarm_day": m03_growth_alarm_day,
            "m03_stres_growth_alarm_date": iso_dr[m03_growth_alarm_day][:10] if m03_growth_alarm_day is not None else None,
            "m03_stres_color_alarm_day": m03_color_alarm_day,
            "m03_stres_color_alarm_date": iso_dr[m03_color_alarm_day][:10] if m03_color_alarm_day is not None else None,
            "early_detection_lead_days": lead_days,
            "early_detection_lead_hours": round(lead_hours, 2),
            "passed_f04_ge_24h_early_detection": bool(m03_growth_alarm_day is not None and lead_hours >= 24.0),
            "macro_kinematic_tvl1_div_drought_per_h": round(macro_div_dr, 6),
            "macro_kinematic_tvl1_div_control_per_h": round(macro_div_ct, 6),
            "polygonal_green_agreement_drought": round(green_dr, 5),
            "polygonal_green_agreement_control": round(green_ct, 5),
        }

    return {
        "available": bool(pair_reports),
        "zenodo_record": "https://zenodo.org/records/10991581",
        "camera_modality": "NGB (NIR-Green-Blue Side-View, dt = 24 sa)",
        "nyquist_gamma": 0.0,
        "pairs": pair_reports,
        "timeseries_rows": csv_rows,
    }
