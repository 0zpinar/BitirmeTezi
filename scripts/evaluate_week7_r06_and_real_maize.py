"""Hafta 7: R06 Kanopi Doygunluğu/Yoğun Örtüşme, Gerçek Yaprak Bileşen Merdiveni ve Gerçek Mısır Doğrulama Koşucusu.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar (M01 & Çapraz Doğrulama)
Kullanım:
    .\\.venv\\Scripts\\python.exe scripts/evaluate_week7_r06_and_real_maize.py
"""

from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path
import sys
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from evaluate_week6_raft_r03_and_drought import _load_strict_test_leaf_pool  # type: ignore[import-not-found] # noqa: E402
from verification.week7_r06_and_maize_validation import (  # noqa: E402
    evaluate_r06_canopy_saturation_recovery,
    evaluate_r06_heavy_overlap_and_soft_confidence,
    evaluate_real_leaf_component_ladder,
    evaluate_real_maize_drought_validation,
)


def _save_fig_safe(fig: plt.Figure, out_path: Path, dpi: int = 140) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    out_path.write_bytes(buf.getvalue())
    return out_path


def render_r06_and_ladder_png(
    r06_rows: list[dict[str, Any]],
    ladder_rows: list[dict[str, Any]],
    out_png: Path,
) -> Path:
    """Görsel 1: Yoğun Tip-1 Örtüşmede R06 + Soft Güven Etkisi ve Gerçek Aberystwyth Test Bileşen Merdiveni."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.2))

    # Panel 1: Yoğun Tip-1 Örtüşme (>%40) — Ham vs İkili B3 vs Sürekli Soft vs R06 B/C-Planı
    labels = [r["engine_key"].replace("baseline_farneback_full", "Farneback\n(Full)").replace("method_a_tvl1", "Method A\n(TV-L1)").replace("method_b_r03_dis", "Method B\n(R03 DIS)") for r in r06_rows]
    x = np.arange(len(labels))
    w = 0.20
    ax1.bar(x - 1.5 * w, [r["raw_mean_div_mae_pct"] for r in r06_rows], w, label="Raw Whole-Leaf Mean", color="#c94c4c")
    ax1.bar(x - 0.5 * w, [r["binary_b3_wls_mae_pct"] for r in r06_rows], w, label="Binary B3 WLS", color="#e09f3e")
    ax1.bar(x + 0.5 * w, [r["soft_b3_wls_mae_pct"] for r in r06_rows], w, label="PR #6 Soft C^2 WLS", color="#3a86ff")
    ax1.bar(x + 1.5 * w, [r["r06_fused_mae_pct"] for r in r06_rows], w, label="R06 B+C (Apex + IQR)", color="#2a9d8f")
    ax1.axhline(5.0, color="#264653", linestyle="--", linewidth=1.1, label="F03 Gate (5%)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=9)
    ax1.set_ylabel("Divergence Relative MAE [%]")
    ax1.set_title("1. Heavy Tip-1 Overlap (>40%): Soft Confidence & R06 B/C-Plan")
    ax1.grid(axis="y", alpha=0.3)
    ax1.legend(fontsize=8)

    # Panel 2: Gerçek Ayrılmış Aberystwyth Test Yaprakları Bileşen Merdiveni (EPE %95 Bootstrap GA)
    y_pos = np.arange(len(ladder_rows))
    epe_means = [r["epe_px"]["mean"] for r in ladder_rows]
    epe_lo = [max(0.0, r["epe_px"]["mean"] - r["epe_px"]["ci95_low"]) for r in ladder_rows]
    epe_hi = [max(0.0, r["epe_px"]["ci95_high"] - r["epe_px"]["mean"]) for r in ladder_rows]
    colors = ["#2a9d8f" if r["passed_f02_combined_le_125"] else "#d95d39" for r in ladder_rows]

    ax2.barh(y_pos, epe_means, xerr=[epe_lo, epe_hi], color=colors, alpha=0.9, capsize=3)
    ax2.axvline(1.25, color="#1d3557", linestyle="--", linewidth=1.2, label="F02 Combined Gate (1.25 px)")
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels([r["label"] for r in ladder_rows], fontsize=8)
    ax2.invert_yaxis()
    ax2.set_xlabel("Combined Tilt+Gamma+Glare EPE [px] (95% Bootstrap CI)")
    ax2.set_title("2. Real Aberystwyth Test Leaves: Fair Component Ladder")
    ax2.grid(axis="x", alpha=0.3)
    ax2.legend(fontsize=8)

    fig.suptitle("Week 7 Cross-Verification: R06 Occlusion Recovery & Real-Leaf Component Ladder (seed=42)", fontsize=11, fontweight="bold")
    fig.tight_layout()
    return _save_fig_safe(fig, out_png)


def render_real_maize_droop_png(
    maize_res: dict[str, Any],
    sat_res: dict[str, Any],
    out_png: Path,
) -> Path:
    """Görsel 2: Gerçek Zenodo 10991581 Mısır Kuraklık Serisi (Alan/Canlılık + v_yan Sarkma) ve R06 p03 Kurtarma."""
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15.2, 4.8))

    rows = [r for r in maize_res.get("timeseries_rows", []) if r["pair_key"] == "test_central_reliable_pair"]
    pair_info = maize_res.get("pairs", {}).get("test_central_reliable_pair", {})

    if rows:
        days = [r["day_index"] for r in rows]
        ax1.plot(days, [r["control_area_norm"] for r in rows], "-o", color="#2a7ab9", label="Plant 3 Control (Irrigated)")
        ax1.plot(days, [r["drought_area_norm"] for r in rows], "--s", color="#d95d39", label="Plant 2 Drought")
        g_day = pair_info.get("m03_stres_growth_alarm_day")
        if g_day is not None:
            ax1.axvline(g_day, color="#e63946", linestyle=":", linewidth=1.8, label=f"Growth Alarm (Day {g_day})")
        ax1.set_title("1. Real Maize (Zenodo 10991581): Normalized Area")
        ax1.set_xlabel("Day (2020-10-14 = Day 0)")
        ax1.set_ylabel("Area / Day-0 Area")
        ax1.grid(alpha=0.3)
        ax1.legend(fontsize=8)

        ax2.plot(days, [r["control_ngb_vitality"] for r in rows], "-o", color="#2a9d8f", label="Control NGB Vitality")
        ax2.plot(days, [r["drought_ngb_vitality"] for r in rows], "--s", color="#e9c46a", label="Drought NGB Vitality")
        ax2_r = ax2.twinx()
        ax2_r.bar([d - 0.16 for d in days[1:]], [r["control_v_yan_px_per_h"] for r in rows[1:]], width=0.30, alpha=0.35, color="#2a7ab9", label="Control v_yan")
        ax2_r.bar([d + 0.16 for d in days[1:]], [r["drought_v_yan_px_per_h"] for r in rows[1:]], width=0.30, alpha=0.45, color="#e63946", label="Drought v_yan")
        ax2.set_title("2. NGB Vitality vs Side-View Droop v_yan (gamma=0)")
        ax2.set_xlabel("Day")
        ax2.set_ylabel("NGB Vitality (NIR-B)/(NIR+B)")
        ax2_r.set_ylabel("Droop Velocity v_yan [px/h]")
        ax2.grid(alpha=0.3)
        ax2.legend(loc="lower left", fontsize=7.5)
        ax2_r.legend(loc="upper right", fontsize=7.5)
    else:
        ax1.text(0.5, 0.5, "No Real Maize Data", ha="center", va="center")
        ax2.text(0.5, 0.5, "No Real Maize Data", ha="center", va="center")

    # Panel 3: R06 Kanopi Doygunluğu Kurtarma (Hafta 6 vs Hafta 7 F1 Karşılaştırması)
    split_keys = [k for k in ("dev_komatsuna_p03", "val_komatsuna_p02", "test_komatsuna_p01") if k in sat_res]
    if split_keys:
        x3 = np.arange(len(split_keys))
        f1_w6 = [sat_res[k]["week6_before_r06"]["f1"] for k in split_keys]
        f1_w7 = [sat_res[k]["week7_after_r06"]["f1"] for k in split_keys]
        ax3.bar(x3 - 0.18, f1_w6, 0.34, label="Week 6 (Before R06)", color="#a8dadc")
        ax3.bar(x3 + 0.18, f1_w7, 0.34, label="Week 7 (With R06)", color="#1d3557")
        ax3.axhline(0.88, color="#e63946", linestyle="--", linewidth=1.2, label="F04 Gate (F1 >= 0.88)")
        ax3.set_xticks(x3)
        ax3.set_xticklabels([k.replace("_komatsuna_", "\n") for k in split_keys], fontsize=8.5)
        ax3.set_ylim(0.0, 1.08)
        ax3.set_ylabel("Drought Classification F1-Score")
        ax3.set_title("3. Canopy Saturation Recovery (komatsuna_p03 R06)")
        ax3.grid(axis="y", alpha=0.3)
        ax3.legend(fontsize=8)

    fig.suptitle("Week 7 Real Maize Drought Validation (R04/PR #5) & R06 Saturation Recovery", fontsize=11, fontweight="bold")
    fig.tight_layout()
    return _save_fig_safe(fig, out_png)


def main() -> int:
    parser = argparse.ArgumentParser(description="Hafta 7 R06, Bileşen Merdiveni ve Gerçek Mısır Doğrulama Koşucusu")
    parser.add_argument("--aberystwyth-dir", type=Path, default=PROJECT_ROOT / "data" / "processed" / "aberystwyth")
    parser.add_argument("--ab-split", type=Path, default=PROJECT_ROOT / "data" / "splits" / "aberystwyth_20pots_split.json")
    parser.add_argument("--komatsuna-dir", type=Path, default=PROJECT_ROOT / "data" / "processed" / "komatsuna")
    parser.add_argument("--drought-dir", type=Path, default=PROJECT_ROOT / "data" / "processed" / "controlled_drought_week6")
    parser.add_argument("--maize-dir", type=Path, default=PROJECT_ROOT / "data" / "processed" / "maize_sideview_real")
    parser.add_argument("--out-dir", type=Path, default=PROJECT_ROOT / "outputs" / "week7_r06_maize")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    print("[1/4] Ayrılmış Aberystwyth test yaprakları yükleniyor ve R06 yoğun Tip-1 örtüşme + PR #6 soft güven sınanıyor...", flush=True)
    test_pool = _load_strict_test_leaf_pool(args.aberystwyth_dir, args.ab_split, seed=args.seed)
    r06_overlap = evaluate_r06_heavy_overlap_and_soft_confidence(test_pool, num_pairs=8, seed=args.seed)

    print("[2/4] Gerçek ayrılmış Aberystwyth test yapraklarında 4 basamaklı adil bileşen merdiveni çalıştırılıyor...", flush=True)
    real_ladder = evaluate_real_leaf_component_ladder(test_pool, num_pairs=12, seed=args.seed)

    print("[3/4] Geç evre kanopi doygunluğu kurtarma (komatsuna_p03 R06 + val/test F04 doğrulaması) çalıştırılıyor...", flush=True)
    sat_recovery = evaluate_r06_canopy_saturation_recovery(args.komatsuna_dir, args.drought_dir)

    print("[4/4] Gerçek Zenodo 10991581 yan-görünüm mısır kuraklık serisi (R04 gamma=0 + m03.stres çapraz doğrulaması)...", flush=True)
    maize_val = evaluate_real_maize_drought_validation(args.maize_dir)

    csv_rows = maize_val.get("timeseries_rows", [])
    csv_path = out_dir / "week7_maize_timeseries.csv"
    if csv_rows:
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()), lineterminator="\n")
            writer.writeheader()
            writer.writerows(csv_rows)

    png_r06 = render_r06_and_ladder_png(r06_overlap, real_ladder, out_dir / "week7_r06_overlap_and_real_ladder.png")
    png_maize = render_real_maize_droop_png(maize_val, sat_recovery, out_dir / "week7_real_maize_droop_and_stress.png")

    report = {
        "week": 7,
        "milestone": "6-7. Hafta 2. Iterasyon: R06 Kanopi Doygunlugu/Yogun Ortusme, Gercek Yaprak Bilesen Merdiveni ve Gercek Misir Dogrulamasi",
        "seed": args.seed,
        "test_split_leaf_sources": len(test_pool),
        "r06_heavy_overlap_and_soft_confidence": r06_overlap,
        "real_leaf_component_ladder": real_ladder,
        "r06_canopy_saturation_recovery": sat_recovery,
        "real_maize_zenodo_10991581_validation": {k: v for k, v in maize_val.items() if k != "timeseries_rows"},
        "visual_artifacts": {
            "r06_overlap_and_real_ladder_png": str(png_r06.relative_to(PROJECT_ROOT)),
            "real_maize_droop_and_stress_png": str(png_maize.relative_to(PROJECT_ROOT)),
            "maize_timeseries_csv": str(csv_path.relative_to(PROJECT_ROOT)),
        },
    }
    report_path = out_dir / "week7_r06_and_maize_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    print(f"\n[TAMAM] Hafta 7 Raporu: {report_path}")
    for row in r06_overlap:
        print(
            f"  [R06 Örtüşme] {row['engine_key']:24s} | Ham MAE=%{row['raw_mean_div_mae_pct']:5.1f} -> "
            f"Soft WLS=%{row['soft_b3_wls_mae_pct']:5.1f} | R06=%{row['r06_fused_mae_pct']:5.1f} "
            f"(Azalım: -%{row['error_reduction_raw_to_r06_pct']:.1f})"
        )
    for k, v in sat_recovery.items():
        print(
            f"  [R06 Doygunluk] {k:18s} | W6 F1={v['week6_before_r06']['f1']:.4f} -> "
            f"W7 R06 F1={v['week7_after_r06']['f1']:.4f} | Kazanç=+{v['week7_after_r06']['lead_time_gain_hours']:.1f}sa | "
            f"Kontrol FA={v['week7_after_r06']['control_false_alarms']}"
        )
    central = maize_val.get("pairs", {}).get("test_central_reliable_pair")
    if central:
        print(
            f"  [Gerçek Mısır Test] Büyüme Alarmı=Gün {central['m03_stres_growth_alarm_day']} | "
            f"Renk Alarmı={central['m03_stres_color_alarm_day']} | "
            f"Erken Tespit=+{central['early_detection_lead_hours']:.1f}sa | "
            f"Green Uyumu={central['polygonal_green_agreement_drought']:.4f} / {central['polygonal_green_agreement_control']:.4f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
