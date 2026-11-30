"""Hafta 2 M01 Gerçek Benchmark Doğrulama Aracı (F01: ROI mIoU, Işık Normalizasyonu ve 4B Derinlik).

Sorumlu: Ahmed Taha Özpınar
Amaç:
    Standart şemaya dönüştürülmüş gerçek benchmark veri setleri (ör. KOMATSUNA 300 kare RGB-D + GT Maske)
    üzerinde Plant-ID ayrık bölme manifestosuna (`dev` / `val` / `test`) sadık kalarak F01 kabul
    kriterlerini (`mIoU >= 0.92`, gama bozulması altında parlaklık sapması `<= %5.0`) nicel olarak raporlar.

Kullanım:
    .venv\\Scripts\\python.exe scripts/evaluate_m01_real_benchmark.py ^
        --dataset-dir data/processed/komatsuna ^
        --split-manifest data/splits/komatsuna_5plants_split.json ^
        --expected-dt 4.0
"""

from __future__ import annotations

import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from common.contracts import RawFramePair  # noqa: E402
from common.errors import InvalidFrameError  # noqa: E402
from m01.preprocessing import (  # noqa: E402
    M01Config,
    M01Preprocessor,
    clean_depth_map,
    compute_brightness_deviation_pct,
    compute_miou,
    segment_plant_roi,
)
from m01.schema import PlantSequenceLoader  # noqa: E402
from m01.splitter import load_split_manifest  # noqa: E402


def evaluate_plant_sequence(
    plant_dir: Path,
    expected_dt: float,
    config: M01Config,
) -> dict:
    """Tek bir bitki serisinin tüm karelerinde ROI mIoU, gama sapması ve derinlik bütünlüğünü ölçer."""
    loader = PlantSequenceLoader(
        plant_dir,
        dataset_name=plant_dir.parent.name,
        expected_period_hours=expected_dt,
        modality="RGB-D",
    )

    frame_mious: list[float] = []
    valid_depth_means_mm: list[float] = []
    for rec in loader.records:
        rgb, dep, gt_mask = loader._read_single(rec)
        if gt_mask is not None and np.count_nonzero(gt_mask) >= int(0.01 * gt_mask.size):
            pred_mask = segment_plant_roi(rgb, modality="RGB", config=config)
            frame_mious.append(compute_miou(pred_mask, gt_mask))
            if dep is not None:
                cleaned = clean_depth_map(dep, (rgb.shape[0], rgb.shape[1]), pred_mask, config.depth_border_erosion_px)
                valid_z = cleaned[cleaned > 0]
                if valid_z.size > 0:
                    valid_depth_means_mm.append(float(np.mean(valid_z)))

    # Yapay gama bozulması (gamma = 1.38) ve gerçek ardışık kare aydınlatma sapması kontrolü
    # Bölüm 4.1 sözleşmesi gereği bitki alanı < %1 olan ilk çimlenme karelerinde
    # ERR_INVALID_FRAME yakalanır ve atlanan kare sayısı şeffaf biçimde raporlanır (Bölüm 5.3 Kabul Testi).
    proc = M01Preprocessor(replace(config, enable_alignment=False))
    gamma_devs: list[float] = []
    real_pair_devs: list[float] = []
    skipped_pairs = 0

    for idx, pair in enumerate(loader.iter_pairs(step=1)):
        if idx % 3 == 0:
            try:
                out_real = proc.process(pair)
                real_pair_devs.append(out_real.diagnostics["brightness_dev_pct"])

                gamma_img = np.clip(np.power(pair.img_t.astype(np.float32) / 255.0, 1.38) * 255.0, 0, 255).astype(np.uint8)
                gamma_pair = RawFramePair(
                    dataset_name=pair.dataset_name,
                    plant_id=pair.plant_id,
                    img_t=pair.img_t,
                    img_t1=gamma_img,
                    timestamp_t_hours=0.0,
                    timestamp_t1_hours=expected_dt,
                    expected_period_hours=expected_dt,
                )
                out_gamma = proc.process(gamma_pair)
                gamma_devs.append(out_gamma.diagnostics["brightness_dev_pct"])
            except InvalidFrameError:
                skipped_pairs += 1

    return {
        "plant_id": plant_dir.name,
        "num_frames": len(loader.records),
        "mean_miou": round(float(np.mean(frame_mious)), 4) if frame_mious else None,
        "min_miou": round(float(np.min(frame_mious)), 4) if frame_mious else None,
        "gamma_138_mean_brightness_dev_pct": round(float(np.mean(gamma_devs)), 3) if gamma_devs else None,
        "real_step_mean_brightness_dev_pct": round(float(np.mean(real_pair_devs)), 3) if real_pair_devs else None,
        "mean_leaf_depth_mm": round(float(np.mean(valid_depth_means_mm)), 2) if valid_depth_means_mm else None,
        "skipped_sub_1pct_pairs": skipped_pairs,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Hafta 2 M01 Gerçek Benchmark F01 Değerlendirme Aracı")
    parser.add_argument("--dataset-dir", type=Path, default=PROJECT_ROOT / "data" / "processed" / "komatsuna")
    parser.add_argument(
        "--split-manifest",
        type=Path,
        default=PROJECT_ROOT / "data" / "splits" / "komatsuna_5plants_split.json",
    )
    parser.add_argument("--expected-dt", type=float, default=4.0)
    parser.add_argument(
        "--out-report",
        type=Path,
        default=PROJECT_ROOT / "outputs" / "m01_week2_benchmark" / "komatsuna_f01_report.json",
    )
    args = parser.parse_args()

    manifest = load_split_manifest(args.split_manifest)
    cfg = M01Config()

    split_buckets: dict[str, list[dict]] = {"dev": [], "val": [], "test": []}
    for pdir in sorted([d for d in args.dataset_dir.iterdir() if d.is_dir()]):
        split_name = manifest.get_split_for_plant(pdir.name)
        res = evaluate_plant_sequence(pdir, expected_dt=args.expected_dt, config=cfg)
        res["split"] = split_name
        split_buckets[split_name].append(res)

    split_summaries: dict[str, dict] = {}
    all_mious: list[float] = []
    all_gamma_devs: list[float] = []
    for s_name, items in split_buckets.items():
        mious = [x["mean_miou"] for x in items if x["mean_miou"] is not None]
        gdevs = [x["gamma_138_mean_brightness_dev_pct"] for x in items if x["gamma_138_mean_brightness_dev_pct"] is not None]
        all_mious.extend(mious)
        all_gamma_devs.extend(gdevs)
        split_summaries[s_name] = {
            "num_plants": len(items),
            "mean_miou": round(float(np.mean(mious)), 4) if mious else None,
            "mean_gamma_brightness_dev_pct": round(float(np.mean(gdevs)), 3) if gdevs else None,
            "passed_f01_miou_ge_092": bool(mious and float(np.mean(mious)) >= 0.92),
            "passed_f01_brightness_le_5pct": bool(gdevs and float(np.mean(gdevs)) <= 5.0),
        }

    overall_miou = float(np.mean(all_mious)) if all_mious else 0.0
    overall_gdev = float(np.mean(all_gamma_devs)) if all_gamma_devs else 0.0

    report = {
        "dataset": args.dataset_dir.name,
        "split_manifest": str(args.split_manifest.name),
        "total_plants": sum(len(v) for v in split_buckets.values()),
        "overall_mean_miou": round(overall_miou, 4),
        "overall_gamma_brightness_dev_pct": round(overall_gdev, 3),
        "passed_f01_overall": bool(overall_miou >= 0.92 and overall_gdev <= 5.0),
        "splits": split_summaries,
        "plants": [item for s in ("dev", "val", "test") for item in split_buckets[s]],
    }

    args.out_report.parent.mkdir(parents=True, exist_ok=True)
    args.out_report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[TAMAM] M01 Gerçek Veri F01 Raporu kaydedildi -> {args.out_report}")
    for s_name, s_val in split_summaries.items():
        print(
            f"  -> [{s_name.upper():4s}] Bitki: {s_val['num_plants']} | "
            f"mIoU: {s_val['mean_miou']} (Hedef >= 0.92) | "
            f"Gama Sapması: %{s_val['mean_gamma_brightness_dev_pct']} (Hedef <= %5.0)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
