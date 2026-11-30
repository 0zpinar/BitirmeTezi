"""Hafta 3 M01 Mimari Karar (ADR-01, ADR-02) ve Risk (R02, R05) Kanıt Deneyleri CLI Aracı.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
Üretilen Deneysel Kanıtlar (Rapor Bölüm 4.2, 5.1 Adım 3, 6.2 & 7):
    1. ADR-01 (B1 Ablasyon): Çift aşamalı ROI maskeleme + 2px sınır erozyonunun (S2),
       maskesiz akış + ham maskeye (S1) göre sınır diverjans hatasını >= %40 düşürdüğü kanıtı.
    2. R05 B-Planı & C-Planı: 2592x1944 tepsi kırpımı (20 saksı) ve gerçek KOMATSUNA dizilerinde
       kamera mikro-titremesinin (1.8 px jitter) ECC/ORB hizalamasıyla alt-piksel bastırılması.
    3. R02 & ADR-02: 15 dk örneklemede alt-piksel büyümenin (< 0.20 px) arka plan sensör gürültüsü
       altında ezilmesi (SNR < 2.0) ve k=4 (1 sa) / k=8 (2 sa) adımıyla SNR > 6.0 kurtarımı.

Kullanım:
    .venv\\Scripts\\python.exe scripts/evaluate_m01_week3_adr_proofs.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from generate_synthetic_benchmark import load_real_leaf_pool  # type: ignore[import-not-found] # noqa: E402
from m01.diagnostics import (  # noqa: E402
    compute_motion_snr,
    evaluate_adr01_boundary_ablation,
)
from m01.schema import safe_imread  # noqa: E402
from m01.tray_cropper import (  # noqa: E402
    TrayGridSpec,
    align_background_subpixel,
    compensate_global_background_motion,
    crop_tray_to_pots,
)
from verification.synthetic_simulator import (  # noqa: E402
    SyntheticWarpParams,
    create_synthetic_rosette_base,
    generate_synthetic_pair,
)


def run_adr01_experiment(real_pool: list[tuple[str, np.ndarray, np.ndarray]]) -> dict:
    """ADR-01 Kanıtı: Gerçek KOMATSUNA yapraklarında S1 vs S2 sınır diverjans hatası düşüşü."""
    reductions: list[float] = []
    s1_rmses: list[float] = []
    s2_rmses: list[float] = []
    s1_maes: list[float] = []
    s2_maes: list[float] = []

    rng = np.random.default_rng(42)
    for idx, (_, rgb, mask) in enumerate(real_pool[:20]):
        sample = generate_synthetic_pair(
            rgb,
            mask,
            SyntheticWarpParams(alpha=0.025, gamma=1.04, composite_static_bg=True),
            sample_id=f"adr01_{idx:02d}",
        )
        # Gerçekçi toprak/arka plan nem-ışık mikro dalgalanması ekle (yalnızca bitki dışı piksellerde)
        img_t1_noisy = sample.img_t1.astype(np.float32)
        soil_flicker = cv2.GaussianBlur(rng.normal(0.0, 4.5, size=rgb.shape[:2]).astype(np.float32), (5, 5), 1.2)
        for ch in range(3):
            img_t1_noisy[..., ch][sample.mask_t1 == 0] = np.clip(
                img_t1_noisy[..., ch][sample.mask_t1 == 0] + soil_flicker[sample.mask_t1 == 0], 0, 255
            )

        res = evaluate_adr01_boundary_ablation(
            sample.img_t,
            img_t1_noisy.astype(np.uint8),
            sample.mask_t,
            sample.gt_divergence,
            dt_hours=1.0,
            erosion_px=2,
        )
        reductions.append(res.boundary_error_reduction_pct)
        s1_rmses.append(res.s1_boundary_div_rmse)
        s2_rmses.append(res.s2_eroded_div_rmse)
        s1_maes.append(res.s1_full_roi_div_mae)
        s2_maes.append(res.s2_full_roi_div_mae)

    mean_red = float(np.mean(reductions))
    return {
        "num_tested_real_leaves": min(20, len(real_pool)),
        "s1_mean_boundary_div_rmse": round(float(np.mean(s1_rmses)), 5),
        "s2_mean_eroded_div_rmse": round(float(np.mean(s2_rmses)), 5),
        "s1_mean_full_roi_mae": round(float(np.mean(s1_maes)), 5),
        "s2_mean_full_roi_mae": round(float(np.mean(s2_maes)), 5),
        "mean_boundary_error_reduction_pct": round(mean_red, 2),
        "passed_adr01_ge_40pct": bool(mean_red >= 40.0),
    }


def run_r05_tray_and_ecc_jitter_experiment(
    real_pool: list[tuple[str, np.ndarray, np.ndarray]],
    raw_tray_dir: Path | None = None,
) -> dict:
    """R05 Kanıtı: Gerçek Aberystwyth 20-saksı tepsi kırpımı + kamera titremesi (1–2 px) ECC/ORB telafisi."""
    rng = np.random.default_rng(101)

    # 1. Varsa gerçek Aberystwyth tepsi PNG karesi, yoksa 2592x1944 sentetik tepsi üzerinde 20 saksı kırpımı
    real_tray_files = sorted(raw_tray_dir.glob("*.png")) if (raw_tray_dir and raw_tray_dir.exists()) else []
    if real_tray_files:
        tray_bgr = safe_imread(real_tray_files[0], cv2.IMREAD_COLOR)
        tray = cv2.cvtColor(tray_bgr, cv2.COLOR_BGR2RGB)
        tray_source = f"real_aberystwyth ({real_tray_files[0].name})"
    else:
        tray = rng.integers(55, 95, size=(1944, 2592, 3), dtype=np.uint8)
        tray = cv2.GaussianBlur(tray, (5, 5), 1.0)
        tray_source = "synthetic_2592x1944"

    crops = crop_tray_to_pots(tray, grid=TrayGridSpec(rows=4, cols=5, roi_size=(380, 380)))

    # 2. Gerçek saksı karelerinde (1.8–2.0 px normlu) kamera mikro-titremesi telafisi
    injected_jitters: list[float] = []
    ecc_shift_residuals: list[float] = []
    raw_bg_flows: list[float] = []
    ecc_bg_flows: list[float] = []
    cplan_bg_flows: list[float] = []

    jitter_shifts = [(1.65, -1.15), (-1.40, 1.25), (1.80, 0.90), (-1.10, -1.55)]
    for idx, (_, rgb, mask) in enumerate(real_pool[:16]):
        dx_j, dy_j = jitter_shifts[idx % len(jitter_shifts)]
        injected_jitters.append(float(np.hypot(dx_j, dy_j)))

        sample = generate_synthetic_pair(
            rgb, mask, SyntheticWarpParams(alpha=0.02, composite_static_bg=True)
        )
        h, w = rgb.shape[:2]
        m_jit = np.array([[1.0, 0.0, dx_j], [0.0, 1.0, dy_j]], dtype=np.float32)
        jittered_t1 = cv2.warpAffine(sample.img_t1, m_jit, (w, h), borderMode=cv2.BORDER_REFLECT_101)

        g0 = cv2.cvtColor(sample.img_t, cv2.COLOR_RGB2GRAY)
        g_jit = cv2.cvtColor(jittered_t1, cv2.COLOR_RGB2GRAY)
        flow_raw = cv2.calcOpticalFlowFarneback(
            g0, g_jit, None, 0.5, 4, 21, 5, 7, 1.5, cv2.OPTFLOW_FARNEBACK_GAUSSIAN
        ).astype(np.float32)

        # R05 B-Planı: Arka plan ECC/ORB alt-piksel hizalama
        aligned_t1, warp_2x3, _ = align_background_subpixel(
            sample.img_t, jittered_t1, plant_mask_moving=sample.mask_t1
        )
        tx_est, ty_est = float(warp_2x3[0, 2]), float(warp_2x3[1, 2])
        ecc_shift_residuals.append(float(np.hypot(tx_est - dx_j, ty_est - dy_j)))

        g_aligned = cv2.cvtColor(aligned_t1, cv2.COLOR_RGB2GRAY)
        flow_ecc = cv2.calcOpticalFlowFarneback(
            g0, g_aligned, None, 0.5, 4, 21, 5, 7, 1.5, cv2.OPTFLOW_FARNEBACK_GAUSSIAN
        ).astype(np.float32)

        # R05 C-Planı: Küresel medyan arka plan hızı çıkarma
        flow_cplan = compensate_global_background_motion(flow_raw, sample.mask_t)

        # Yaprak büyüme halesinin (21x21 Farnebäck penceresi) dışındaki gerçek durağan saksı/toprak bölgesi
        k_halo = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (29, 29))
        far_bg = cv2.dilate((sample.mask_t1 > 0).astype(np.uint8), k_halo, iterations=1) == 0
        inner = np.zeros_like(far_bg)
        inner[12:-12, 12:-12] = True
        eval_bg = far_bg & inner
        if np.count_nonzero(eval_bg) < 64:
            eval_bg = (sample.mask_t == 0) & inner

        raw_bg_flows.append(float(np.mean(np.hypot(flow_raw[..., 0][eval_bg], flow_raw[..., 1][eval_bg]))))
        ecc_bg_flows.append(float(np.mean(np.hypot(flow_ecc[..., 0][eval_bg], flow_ecc[..., 1][eval_bg]))))
        cplan_bg_flows.append(float(np.mean(np.hypot(flow_cplan[..., 0][eval_bg], flow_cplan[..., 1][eval_bg]))))

    mean_inj = float(np.mean(injected_jitters))
    mean_shift_res = float(np.mean(ecc_shift_residuals))
    shift_supp_pct = (1.0 - mean_shift_res / max(mean_inj, 1e-6)) * 100.0

    mean_raw = float(np.mean(raw_bg_flows))
    mean_ecc = float(np.mean(ecc_bg_flows))
    mean_cplan = float(np.mean(cplan_bg_flows))
    ecc_flow_red_pct = (1.0 - mean_ecc / max(mean_raw, 1e-6)) * 100.0

    return {
        "tray_source": tray_source,
        "tray_resolution_tested": [int(tray.shape[1]), int(tray.shape[0])],
        "cropped_pot_count": len(crops),
        "pot_roi_resolution": [380, 380],
        "injected_camera_jitter_px": round(mean_inj, 4),
        "r05_b_plan_ecc_residual_shift_px": round(mean_shift_res, 4),
        "ecc_shift_suppression_pct": round(shift_supp_pct, 2),
        "unaligned_bg_jitter_flow_px": round(mean_raw, 4),
        "r05_b_plan_ecc_bg_flow_px": round(mean_ecc, 4),
        "r05_c_plan_median_bg_flow_px": round(mean_cplan, 4),
        "ecc_bg_flow_suppression_pct": round(ecc_flow_red_pct, 2),
        "passed_r05_subpixel_suppression": bool(mean_ecc < 0.20 and mean_shift_res < 0.20 and shift_supp_pct >= 85.0),
    }


def run_r02_adr02_snr_stride_experiment(real_pool: list[tuple[str, np.ndarray, np.ndarray]]) -> dict:
    """R02 & ADR-02 Kanıtı: 15 dk (k=1) düşük SNR (< 2.0) tespiti ve k=4 (1 sa) / k=8 (2 sa) SNR iyileşmesi."""
    rng = np.random.default_rng(77)
    subset = real_pool[: min(8, len(real_pool))]

    # Saatlik doğrusal büyüme hızı alpha_per_hour = 0.016 => 15 dk'da (0.25 sa) alpha = 0.004 (< 0.20 px alt-piksel rejim)
    stride_results: dict[str, dict] = {}
    for k_step, label in ((1, "15dk_k1"), (4, "1saat_k4"), (8, "2saat_k8")):
        dt_h = 0.25 * k_step
        alpha_k = 0.016 * dt_h
        fg_disps: list[float] = []
        bg_noises: list[float] = []
        snrs: list[float] = []
        rec_ks: list[int] = []

        for _, rgb, mask in subset:
            sample = generate_synthetic_pair(
                rgb, mask, SyntheticWarpParams(alpha=alpha_k, dt_hours=dt_h, composite_static_bg=True)
            )
            # Gerçekçi kamera sensör okuma gürültüsü (sigma = 2.8 yoğunluk birimi — durağan toprakta sabit taban gürültüsü)
            noisy_t1 = np.clip(
                sample.img_t1.astype(np.float32) + rng.normal(0.0, 2.8, size=rgb.shape).astype(np.float32),
                0,
                255,
            ).astype(np.uint8)

            g0 = cv2.cvtColor(sample.img_t, cv2.COLOR_RGB2GRAY)
            g1 = cv2.cvtColor(noisy_t1, cv2.COLOR_RGB2GRAY)
            flow = cv2.calcOpticalFlowFarneback(
                g0, g1, None, 0.5, 4, 21, 5, 7, 1.5, cv2.OPTFLOW_FARNEBACK_GAUSSIAN
            ).astype(np.float32)
            snr_res = compute_motion_snr(flow, sample.mask_t, current_k=k_step)
            fg_disps.append(snr_res.fg_mean_disp_px)
            bg_noises.append(snr_res.bg_noise_disp_px)
            snrs.append(snr_res.snr)
            rec_ks.append(snr_res.recommended_stride_k)

        mean_fg = float(np.mean(fg_disps))
        mean_bg = float(np.mean(bg_noises))
        mean_snr = mean_fg / max(mean_bg, 1e-4)
        stride_results[label] = {
            "stride_k": k_step,
            "dt_hours": dt_h,
            "fg_mean_disp_px": round(mean_fg, 4),
            "bg_noise_disp_px": round(mean_bg, 4),
            "snr": round(mean_snr, 2),
            "r02_low_snr_triggered": bool(mean_snr < 2.0 or mean_fg < 0.20),
            "recommended_stride_k": int(round(float(np.median(rec_ks)))),
        }

    return stride_results


def main() -> int:
    default_ab = PROJECT_ROOT / "data" / "processed" / "aberystwyth"
    default_kom = PROJECT_ROOT / "data" / "processed" / "komatsuna"
    default_real = default_ab if default_ab.exists() else default_kom

    parser = argparse.ArgumentParser(description="Hafta 3 M01 ADR-01, ADR-02/R02 ve R05 Kanıt Deneyleri")
    parser.add_argument("--real-dir", type=Path, default=default_real)
    parser.add_argument("--raw-tray-dir", type=Path, default=PROJECT_ROOT / "data" / "raw" / "aberystwyth")
    parser.add_argument(
        "--out-report",
        type=Path,
        default=PROJECT_ROOT / "outputs" / "m01_week3_adr" / "week3_adr_r05_r02_report.json",
    )
    args = parser.parse_args()

    if args.real_dir.exists():
        real_pool = load_real_leaf_pool(args.real_dir, target_hw=(256, 256), max_sources=24)
        dataset_used = args.real_dir.name
    else:
        real_pool = [
            (f"syn_{i}", *create_synthetic_rosette_base(256, 256, seed=10 + i)) for i in range(16)
        ]
        dataset_used = "synthetic_rosette"

    adr01_res = run_adr01_experiment(real_pool)
    r05_res = run_r05_tray_and_ecc_jitter_experiment(real_pool, raw_tray_dir=args.raw_tray_dir)
    r02_res = run_r02_adr02_snr_stride_experiment(real_pool)

    report = {
        "dataset_evaluated": dataset_used,
        "adr01_boundary_erosion_ablation": adr01_res,
        "r05_tray_cropping_and_ecc_jitter": r05_res,
        "r02_adr02_temporal_stride_snr": r02_res,
    }
    args.out_report.parent.mkdir(parents=True, exist_ok=True)
    args.out_report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[TAMAM] Hafta 3 M01 ADR & Risk Kanıt Raporu kaydedildi ({dataset_used}) -> {args.out_report}")
    print(
        f"  -> [ADR-01] Sınır Diverjans Hatası Düşüşü: %{adr01_res['mean_boundary_error_reduction_pct']:.2f} "
        f"(Hedef >= %40.0: {adr01_res['passed_adr01_ge_40pct']})"
    )
    print(
        f"  -> [R05]    Kamera Titremesi (ECC): Kayma {r05_res['injected_camera_jitter_px']:.2f} px -> "
        f"Artık {r05_res['r05_b_plan_ecc_residual_shift_px']:.4f} px (-%{r05_res['ecc_shift_suppression_pct']:.1f}) | "
        f"BG Akış: {r05_res['unaligned_bg_jitter_flow_px']:.4f} -> {r05_res['r05_b_plan_ecc_bg_flow_px']:.4f} px"
    )
    print(
        f"  -> [R02]    SNR (15dk k=1 -> 1sa k=4 -> 2sa k=8): "
        f"{r02_res['15dk_k1']['snr']}x -> {r02_res['1saat_k4']['snr']}x -> {r02_res['2saat_k8']['snr']}x"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
