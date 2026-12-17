"""Hafta 8: Tablo 6.2 Ablasyon (EXP-0 & ABL-1..4), 4 Veri Grubu Çapraz Genelleme, Tip-1..4 Hata Analizi ve F05 GUI Koşucusu.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
Kullanım:
    .\\.venv\\Scripts\\python.exe scripts/evaluate_week8_ablation_and_errors.py
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import asdict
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
from verification.week8_ablation_and_error_analysis import (  # noqa: E402
    AblationRowResult,
    run_cross_dataset_generalization_benchmark,
    run_structured_error_taxonomy,
    run_table62_ablation_study,
)
from verification.week8_pc_gui_session import verify_cli_gui_sha256_parity  # noqa: E402


def render_ablation_chart_png(rows: list[AblationRowResult], out_png: Path) -> Path:
    """Görsel 1: Tablo 6.2 Ablation Study (EXP-0 & ABL-1..4) Bileşen Katkısı Grafiği."""
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15.4, 4.9))
    codes = [r.experiment_code.replace(" (Base)", "\n(Base)").replace(" (Tam 4B)", "\n(Full 4D)").replace(" (R03 B-Planı 4B)", "\n(R03 DIS 4D)") for r in rows]
    x = np.arange(len(codes))

    # Panel 1: Gama/Eğilme EPE [px] (%95 Bootstrap GA)
    epes = [r.combined_gamma_epe_px["mean"] for r in rows]
    elo = [max(0.0, r.combined_gamma_epe_px["mean"] - r.combined_gamma_epe_px["ci95_low"]) for r in rows]
    ehi = [max(0.0, r.combined_gamma_epe_px["ci95_high"] - r.combined_gamma_epe_px["mean"]) for r in rows]
    ax1.bar(x, epes, yerr=[elo, ehi], color=["#c94c4c" if e > 1.25 else "#2a9d8f" for e in epes], capsize=3)
    ax1.axhline(1.25, color="#1d3557", linestyle="--", linewidth=1.2, label="F02 Gate (1.25 px)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(codes, fontsize=7.5)
    ax1.set_ylabel("Combined Tilt+Gamma EPE [px]")
    ax1.set_title("1. Illumination & Tilt Accuracy (B1 + B2)")
    ax1.grid(axis="y", alpha=0.3)
    ax1.legend(fontsize=8)

    # Panel 2: Toprak Sahte Diverjans Düşüşü (%) & Tip-1 Örtüşme MAE (%)
    ax2.bar(x - 0.18, [r.soil_false_div_drop_pct for r in rows], 0.34, label="Soil False-Div Drop [%]", color="#457b9d")
    ax2.bar(x + 0.18, [r.tip1_occlusion_mae_pct for r in rows], 0.34, label="Tip-1 Occlusion MAE [%]", color="#e76f51")
    ax2.set_xticks(x)
    ax2.set_xticklabels(codes, fontsize=7.5)
    ax2.set_ylabel("Percentage [%]")
    ax2.set_title("2. Soil Rejection (B1) & Occlusion Suppression (B3)")
    ax2.grid(axis="y", alpha=0.3)
    ax2.legend(fontsize=8)

    # Panel 3: B4 4B Sarkma+Eğilme MAE (%) (2B vs 4B)
    m4d = [r.droop_tilt_4d_mae_pct for r in rows]
    ax3.bar(x, m4d, color=["#2a9d8f" if v <= 5.0 else "#e63946" for v in m4d])
    ax3.axhline(5.0, color="#1d3557", linestyle="--", linewidth=1.2, label="F03 Gate (5.0%)")
    ax3.set_xticks(x)
    ax3.set_xticklabels(codes, fontsize=7.5)
    ax3.set_ylabel("3D Droop+12deg Tilt Growth MAE [%]")
    ax3.set_title("3. 2D Failure vs 4D Depth Recovery (B4)")
    ax3.grid(axis="y", alpha=0.3)
    ax3.legend(fontsize=8)

    fig.suptitle("Week 8 Controlled Ablation Study (Report Table 6.2: EXP-0 & ABL-1..4, Held-Out Test Split, seed=42)", fontsize=11, fontweight="bold")
    fig.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=140, bbox_inches="tight")
    plt.close(fig)
    out_png.write_bytes(buf.getvalue())
    return out_png


def main() -> int:
    parser = argparse.ArgumentParser(description="Hafta 8 Ablasyon, Çapraz Genelleme, Hata Analizi ve F05 GUI Doğrulayıcı")
    parser.add_argument("--data-root", type=Path, default=PROJECT_ROOT / "data")
    parser.add_argument("--out-dir", type=Path, default=PROJECT_ROOT / "outputs" / "week8_ablation_gui")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    ab_dir = args.data_root / "processed" / "aberystwyth"
    ab_split = args.data_root / "splits" / "aberystwyth_20pots_split.json"
    dr_ctrl = args.data_root / "processed" / "controlled_drought_week6" / "komatsuna_p01_control"
    dr_st = args.data_root / "processed" / "controlled_drought_week6" / "komatsuna_p01_drought"

    print("[1/4] Rapor Tablo 6.2 Kontrollü Ablation Study (EXP-0 & ABL-1..4) ayrılmış test bölmesinde çalıştırılıyor...", flush=True)
    test_pool = _load_strict_test_leaf_pool(ab_dir, ab_split, seed=args.seed)
    abl_rows = run_table62_ablation_study(
        test_pool,
        controlled_drought_ctrl_dir=dr_ctrl,
        controlled_drought_dir=dr_st,
        num_test_pairs=12,
        seed=args.seed,
        measure_hd_latency=True,
    )

    csv_path = out_dir / "week8_ablation_table_metrics.csv"
    flat_rows: list[dict[str, Any]] = []
    for r in abl_rows:
        flat_rows.append(
            {
                "experiment_code": r.experiment_code,
                "flow_engine": r.flow_engine,
                "b1_roi_mask": r.b1_roi_mask,
                "b2_retinex_norm": r.b2_retinex_norm,
                "b3_fb_occlusion_mask": r.b3_fb_occlusion_mask,
                "b4_4d_depth": r.b4_4d_depth,
                "epe_mean_px": r.combined_gamma_epe_px["mean"],
                "epe_ci95_low": r.combined_gamma_epe_px["ci95_low"],
                "epe_ci95_high": r.combined_gamma_epe_px["ci95_high"],
                "div_mae_mean_pct": r.divergence_mae_pct["mean"],
                "soil_false_div_abs": r.soil_false_div_abs,
                "soil_false_div_drop_pct": r.soil_false_div_drop_pct,
                "tip1_occlusion_mae_pct": r.tip1_occlusion_mae_pct,
                "tip1_outlier_reduction_pct": r.tip1_outlier_reduction_pct,
                "droop_tilt_4d_mae_pct": r.droop_tilt_4d_mae_pct,
                "drought_lead_time_hours": r.drought_lead_time_hours,
                "drought_f1": r.drought_f1,
                "hd_1024_p95_seconds": r.hd_1024_p95_seconds,
            }
        )
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(flat_rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(flat_rows)

    png_abl = render_ablation_chart_png(abl_rows, out_dir / "week8_ablation_study_chart.png")

    print("[2/4] 4 Uluslararası Benchmark Veri Grubunda Sıfır-Ayar Çapraz Genelleme (ChronoRoot NIR dahil) çalıştırılıyor...", flush=True)
    cross_ds = run_cross_dataset_generalization_benchmark(args.data_root, args.data_root / "splits")

    print("[3/4] Yapılandırılmış 4 Sınıflı Kök Neden Hata Analizi (Tip-1..Tip-4) ve görsel tanı paneli üretiliyor...", flush=True)
    png_err = out_dir / "week8_error_taxonomy_root_causes.png"
    err_tax = run_structured_error_taxonomy(
        test_pool,
        komatsuna_test_dir=args.data_root / "processed" / "komatsuna" / "komatsuna_p01",
        out_png=png_err,
        seed=args.seed,
    )

    print("[4/4] F05 PC GUI vs CLI SHA-256 tekrarlanabilirlik eşliği ve <= 200 ms kare geçiş tepki testi çalıştırılıyor...", flush=True)
    gui_target = args.data_root / "processed" / "komatsuna" / "komatsuna_p01"
    if not (gui_target / "timestamps.csv").exists():
        gui_target = args.data_root / "processed" / "sample_aberystwyth" / "psi_tray01_pot_01"
    gui_parity = verify_cli_gui_sha256_parity(gui_target, out_dir, flow_method="tvl1", seed=args.seed)

    report = {
        "week": 8,
        "milestone": "8-9. Hafta 1. Iterasyon: Tablo 6.2 Ablasyon (EXP-0 & ABL-1..4), 4-Grup Capraz Genelleme, Tip-1..4 Hata Analizi ve F05 PC GUI",
        "seed": args.seed,
        "table62_ablation_study": [asdict(r) for r in abl_rows],
        "cross_dataset_generalization_4_groups": cross_ds,
        "structured_error_taxonomy_section63": err_tax,
        "f05_pc_gui_cli_parity_and_latency": gui_parity,
        "visual_artifacts": {
            "ablation_chart_png": str(png_abl.relative_to(PROJECT_ROOT)),
            "error_taxonomy_panel_png": str(png_err.relative_to(PROJECT_ROOT)),
            "pc_gui_dashboard_preview_png": str((out_dir / "week8_pc_gui_dashboard_preview.png").relative_to(PROJECT_ROOT)),
            "ablation_table_csv": str(csv_path.relative_to(PROJECT_ROOT)),
        },
    }
    rep_path = out_dir / "week8_ablation_and_cross_dataset_report.json"
    rep_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    print(f"\n[TAMAM] Hafta 8 Raporu: {rep_path}")
    for r in abl_rows:
        print(
            f"  [{r.experiment_code:24s}] EPE={r.combined_gamma_epe_px['mean']:.3f}px | "
            f"MAE=%{r.divergence_mae_pct['mean']:.2f} | SoilDrop=%{r.soil_false_div_drop_pct:.1f} | "
            f"Tip1=%{r.tip1_occlusion_mae_pct:.2f} | 4D-MAE=%{r.droop_tilt_4d_mae_pct:.2f} | "
            f"Lead=+{r.drought_lead_time_hours:.0f}h (F1={r.drought_f1:.3f}) | p95={r.hd_1024_p95_seconds:.3f}s"
        )
    print(
        f"  [F05 PC GUI] SHA-256 Eşit={gui_parity['sha256_100pct_identical']} | "
        f"Kare Geçişi p95={gui_parity['frame_switch_p95_ms']:.3f} ms (<=200ms: {gui_parity['passed_f05_le_200ms']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
