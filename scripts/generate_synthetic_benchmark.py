"""Hafta 1 MVP Adım 1: Merkez-Odaklı Sentetik Büyüme Simülatörü (T-VER-01) CLI Üreteci.

Sorumlu: Ahmed Taha Özpınar
Kullanım Örnekleri:
    # Tam 500 çiftlik sentetik benchmark doğrulaması (analitik WLS + referans Farnebäck EPE/MAE):
    .venv\\Scripts\\python.exe scripts/generate_synthetic_benchmark.py --num-pairs 500 --verify-baseline

    # Gerçek yaprak görüntüleri (Aberystwyth / KOMATSUNA standart şema klasörü) üzerinden sentetik bükülme üretimi:
    .venv\\Scripts\\python.exe scripts/generate_synthetic_benchmark.py --real-dir data/processed/sample_aberystwyth --num-pairs 500 --verify-baseline

    # Görüntü çiftlerini ve .npy GT akış haritalarını OneDrive dışı diske kaydetme:
    .venv\\Scripts\\python.exe scripts/generate_synthetic_benchmark.py --num-pairs 500 --out-dir C:/Datasets/synthetic_500 --save-files
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from m01.preprocessing import segment_plant_roi  # noqa: E402
from m01.schema import safe_imread, safe_imwrite  # noqa: E402
from verification.synthetic_simulator import (  # noqa: E402
    build_benchmark_parameter_grid,
    create_synthetic_rosette_base,
    evaluate_flow_prediction,
    generate_synthetic_pair,
)


def _run_farneback_baseline(img_t: np.ndarray, img_t1: np.ndarray) -> np.ndarray:
    """Ahmet Eren Aktaş'ın M02 modülü öncesi boru hattı duman testi için referans Farnebäck çağrısı."""
    g0 = cv2.cvtColor(img_t, cv2.COLOR_RGB2GRAY)
    g1 = cv2.cvtColor(img_t1, cv2.COLOR_RGB2GRAY)
    flow = cv2.calcOpticalFlowFarneback(
        g0,
        g1,
        None,
        pyr_scale=0.5,
        levels=4,
        winsize=21,
        iterations=5,
        poly_n=7,
        poly_sigma=1.5,
        flags=cv2.OPTFLOW_FARNEBACK_GAUSSIAN,
    )
    return flow.astype(np.float32)


def load_real_leaf_pool(
    real_dir: Path,
    target_hw: tuple[int, int] | None = None,
    max_sources: int = 64,
) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """Standart şema veya ham klasördeki gerçek yaprak karelerini ve GT/M01 maskelerini yükler."""
    real_dir = Path(real_dir)
    if not real_dir.exists():
        raise FileNotFoundError(f"Gerçek görüntü klasörü bulunamadı: {real_dir}")

    candidates = sorted(real_dir.rglob("rgb_*.png"))
    if not candidates:
        candidates = sorted(
            [
                p
                for p in list(real_dir.rglob("*.png")) + list(real_dir.rglob("*.jpg"))
                if not p.stem.lower().endswith(("_mask", "_gt", "_label", "_fg"))
                and not p.name.lower().startswith(("mask_", "depth_", "label_"))
            ]
        )
    if not candidates:
        raise FileNotFoundError(f"Gerçek yaprak görüntüsü bulunamadı: {real_dir}")

    # Tüm bitkileri ve büyüme evrelerini dengeli örneklemek için aday havuzunda eşit adımlı gezin
    stride = max(1, len(candidates) // (max_sources * 2))
    sampled_candidates = candidates[::stride]

    pool: list[tuple[str, np.ndarray, np.ndarray]] = []
    for img_path in sampled_candidates:
        if len(pool) >= max_sources:
            break
        bgr = safe_imread(img_path, cv2.IMREAD_COLOR)
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

        # Eşleşen GT maske varsa yükle, yoksa M01 ROI segmentasyonu ile çıkar
        mask_candidates = [
            img_path.with_name(img_path.name.replace("rgb_", "mask_")),
            img_path.with_name(img_path.name.replace("rgb_", "label_")),
            img_path.with_name(f"{img_path.stem}_mask.png"),
            img_path.with_name(f"{img_path.stem}_fg.png"),
        ]
        mp = next((mc for mc in mask_candidates if mc != img_path and mc.exists()), None)
        if mp is not None:
            raw_m = safe_imread(mp, cv2.IMREAD_GRAYSCALE)
            mask = (raw_m > 0).astype(np.uint8)
        else:
            mask = segment_plant_roi(rgb, modality="RGB")

        if target_hw is not None and (rgb.shape[0], rgb.shape[1]) != target_hw:
            th, tw = target_hw
            rgb = cv2.resize(rgb, (tw, th), interpolation=cv2.INTER_AREA)
            mask = (cv2.resize(mask, (tw, th), interpolation=cv2.INTER_NEAREST) > 0).astype(np.uint8)

        # M01 sözleşmesindeki (%1.0) minimum bitki alanı eşiğini sağlayan gelişmiş yaprak karelerini al
        min_required_px = max(36, int(0.015 * rgb.shape[0] * rgb.shape[1]))
        if np.count_nonzero(mask) >= min_required_px:
            rel_id = f"{img_path.parent.name}/{img_path.name}"
            pool.append((rel_id, rgb, mask))

    if not pool:
        raise ValueError(f"Yeterli bitki maskesi içeren gerçek yaprak karesi bulunamadı: {real_dir}")
    return pool


def main() -> int:
    parser = argparse.ArgumentParser(description="T-VER-01 Merkez-Odaklı Sentetik Büyüme Simülatörü")
    parser.add_argument("--num-pairs", type=int, default=12, help="Üretilecek sentetik çift sayısı (tam benchmark: 500).")
    parser.add_argument("--height", type=int, default=380, help="Görüntü yüksekliği [px].")
    parser.add_argument("--width", type=int, default=380, help="Görüntü genişliği [px].")
    parser.add_argument("--seed", type=int, default=42, help="Sabit rastgele tohum.")
    parser.add_argument(
        "--real-dir",
        type=Path,
        default=None,
        help="Gerçek yaprak görüntülerinin (Aberystwyth/KOMATSUNA şema klasörü) bulunduğu dizin.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=PROJECT_ROOT / "outputs" / "t_ver_01_summary",
        help="Özet JSON raporunun (ve --save-files seçiliyse karelerin) yazılacağı dizin.",
    )
    parser.add_argument("--save-files", action="store_true", help="Görüntü çiftlerini ve .npy GT akışlarını diske kaydeder.")
    parser.add_argument(
        "--verify-baseline",
        action="store_true",
        help="Analitik GT doğrulamasına ek olarak referans Farnebäck akış metriklerini de raporlar.",
    )
    args = parser.parse_args()

    real_pool: list[tuple[str, np.ndarray, np.ndarray]] | None = None
    if args.real_dir is not None:
        real_pool = load_real_leaf_pool(args.real_dir, target_hw=(args.height, args.width))

    param_grid = build_benchmark_parameter_grid(num_pairs=args.num_pairs, seed=args.seed)
    gt_self_check_maes: list[float] = []
    baseline_pure_epes: list[float] = []
    baseline_pure_reductions: list[float] = []
    baseline_combined_epes: list[float] = []
    records: list[dict] = []

    args.out_dir.mkdir(parents=True, exist_ok=True)

    for idx, params in enumerate(param_grid):
        sid = f"syn_{idx:04d}"
        if real_pool is not None:
            src_name, base_rgb, base_mask = real_pool[idx % len(real_pool)]
        else:
            src_name = f"procedural_seed_{args.seed + (idx % 20)}"
            base_rgb, base_mask = create_synthetic_rosette_base(
                height=args.height, width=args.width, seed=args.seed + (idx % 20)
            )

        sample = generate_synthetic_pair(base_rgb, base_mask, params=params, sample_id=sid)

        # Analitik Ground-Truth akışı kendi üzerinde doğrulama (ideal EPE = 0, MAE ~ %0)
        gt_eval = evaluate_flow_prediction(sample.gt_flow_px, sample)
        gt_self_check_maes.append(gt_eval.relative_divergence_mae_pct)

        entry: dict = {
            "sample_id": sid,
            "source_frame": src_name,
            "params": asdict(params),
            "centroid_xy": [round(sample.centroid_xy[0], 4), round(sample.centroid_xy[1], 4)],
            "theoretical_div_2d": round(params.theoretical_divergence_2d, 6),
            "gt_wls_div_mae_pct": round(gt_eval.relative_divergence_mae_pct, 5),
        }

        if args.verify_baseline:
            fb_flow = _run_farneback_baseline(sample.img_t, sample.img_t1)
            fb_eval = evaluate_flow_prediction(fb_flow, sample)
            entry["baseline_farneback"] = {
                "epe_px": round(fb_eval.epe_px, 4),
                "zero_flow_epe_px": round(fb_eval.zero_flow_epe_px, 4),
                "epe_reduction_pct": round(fb_eval.epe_reduction_pct, 2),
                "relative_divergence_mae_pct": round(fb_eval.relative_divergence_mae_pct, 2),
            }
            if params.rotation_deg == 0.0 and params.tilt_deg == 0.0:
                baseline_pure_epes.append(fb_eval.epe_px)
                baseline_pure_reductions.append(fb_eval.epe_reduction_pct)
            else:
                baseline_combined_epes.append(fb_eval.epe_px)

        if args.save_files:
            pair_dir = args.out_dir / "pairs" / sid
            safe_imwrite(pair_dir / "img_t.png", cv2.cvtColor(sample.img_t, cv2.COLOR_RGB2BGR))
            safe_imwrite(pair_dir / "img_t1.png", cv2.cvtColor(sample.img_t1, cv2.COLOR_RGB2BGR))
            safe_imwrite(pair_dir / "mask_t.png", sample.mask_t * 255)
            np.save(pair_dir / "gt_flow_px.npy", sample.gt_flow_px)

        records.append(entry)

    summary = {
        "num_pairs": args.num_pairs,
        "seed": args.seed,
        "source_mode": "real_images" if real_pool is not None else "procedural_rosette",
        "resolution": [args.width, args.height],
        "gt_wls_self_verification_mean_mae_pct": round(float(np.mean(gt_self_check_maes)), 6),
        "baseline_pure_growth_mean_epe_px": (
            round(float(np.mean(baseline_pure_epes)), 4) if baseline_pure_epes else None
        ),
        "baseline_pure_growth_mean_epe_reduction_pct": (
            round(float(np.mean(baseline_pure_reductions)), 2) if baseline_pure_reductions else None
        ),
        "baseline_combined_tilt_mean_epe_px": (
            round(float(np.mean(baseline_combined_epes)), 4) if baseline_combined_epes else None
        ),
        "samples": records,
    }
    report_path = args.out_dir / "t_ver_01_report.json"
    report_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[TAMAM] T-VER-01 Sentetik Simülatör {args.num_pairs} çift üretti ({summary['source_mode']}) -> {report_path}")
    print(f"  -> Analitik GT Öz-Doğrulama Diverjans MAE: %{summary['gt_wls_self_verification_mean_mae_pct']:.5f} (Hedef <= %5.0)")
    if baseline_pure_epes:
        print(
            f"  -> Referans Farnebäck Saf Büyüme Ortalama EPE: {np.mean(baseline_pure_epes):.4f} px "
            f"(Hedef <= 0.20 px | Sıfır-akışa göre azalma: %{np.mean(baseline_pure_reductions):.2f})"
        )
    if baseline_combined_epes:
        print(f"  -> Referans Farnebäck Eğilme+Büyüme Ortalama EPE: {np.mean(baseline_combined_epes):.4f} px (Hedef <= 1.25 px)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
