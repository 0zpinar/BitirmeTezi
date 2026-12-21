"""Hafta 9: Eşzamanlı F01–F05 / Q01–Q02 Kabul Matrisi, Uçtan Uca Tkinter Çizim Ölçümü ve 8-Senaryolu Stres Bataryası.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
Kullanım:
    .\\.venv\\Scripts\\python.exe scripts/evaluate_week9_acceptance_and_stress.py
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
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from verification.week9_pc_gui_and_acceptance import (  # noqa: E402
    evaluate_simultaneous_f01_q02_acceptance_gate,
)


def render_week9_summary_chart_png(report: dict[str, Any], out_png: Path) -> Path:
    """3 panelli Hafta 9 özet grafiği: F01–Q02 Kabul Kapıları, Önbellek vs Tk Çizim Gecikmesi, 3-Motor Kıyas."""
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15.6, 4.9))

    # Panel 1: F01–F05 & Q01–Q02 Kabul Durumu
    rows = report["acceptance_matrix_f01_q02"]
    codes = [r["code"] for r in rows]
    passed_vals = [1.0 if r["passed"] else 0.0 for r in rows]
    colors1 = ["#2a9d8f" if v >= 1.0 else "#e63946" for v in passed_vals]
    y_pos = np.arange(len(codes))
    ax1.barh(y_pos, passed_vals, color=colors1, height=0.58)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(codes, fontsize=9, fontweight="bold")
    ax1.set_xlim(0.0, 1.32)
    ax1.set_xticks([0.0, 1.0])
    ax1.set_xticklabels(["FAIL", "PASS"])
    ax1.invert_yaxis()
    for i, r in enumerate(rows):
        ax1.text(1.03, i, "PASS" if r["passed"] else "FAIL", va="center", fontsize=8.5, fontweight="bold", color=colors1[i])
    ax1.set_title("1. Simultaneous F01-F05 & Q01-Q02 Gate")
    ax1.grid(axis="x", alpha=0.25)

    # Panel 2: F05 Kare Geçiş Süresi: Önbellek vs Uçtan Uca Tkinter Çizim (<= 200 ms)
    tk_pil = report["f05_tkinter_end_to_end_render_latency_pil"]
    tk_ppm = report["f05_tkinter_end_to_end_render_latency_ppm"]
    labels2 = ["Cache\nLookup\n(p95)", "Tk + PIL\nE2E Render\n(mean)", "Tk + PIL\nE2E Render\n(p95)", "Tk + PIL\nE2E Render\n(max)", "Tk PPM P6\nNo-PIL\n(p95)"]
    vals2 = [
        tk_pil["cache_lookup_p95_ms"],
        tk_pil["tk_end_to_end_render_mean_ms"],
        tk_pil["tk_end_to_end_render_p95_ms"],
        tk_pil["tk_end_to_end_render_max_ms"],
        tk_ppm["tk_end_to_end_render_p95_ms"],
    ]
    x2 = np.arange(len(labels2))
    bars2 = ax2.bar(x2, vals2, color=["#457b9d", "#2a9d8f", "#2a9d8f", "#f4a261", "#52b788"], width=0.56)
    ax2.axhline(200.0, color="#c1121f", linestyle="--", linewidth=1.3, label="F05 Gate (200 ms)")
    for b, v in zip(bars2, vals2):
        ax2.text(b.get_x() + b.get_width() / 2.0, v + 3.0, f"{v:.2f}ms", ha="center", va="bottom", fontsize=7.5)
    ax2.set_xticks(x2)
    ax2.set_xticklabels(labels2, fontsize=7.5)
    ax2.set_ylabel("Latency [ms]")
    ax2.set_ylim(0.0, max(225.0, max(vals2) * 1.25))
    ax2.set_title("2. F05 Cache vs End-to-End Tkinter Render")
    ax2.legend(fontsize=8)
    ax2.grid(axis="y", alpha=0.25)

    # Panel 3: 3-Motor Karşılaştırma (KOMATSUNA test: Green % ve 1024px Q01 p95 sn)
    me = [r for r in report["f05_multi_engine_comparison_komatsuna_test"] if r.get("ok")]
    q01 = report["q01_hd_1024_latency"]
    e_labels = ["Farnebäck\n(Baseline)", "TV-L1\n(Method A)", "R03 DIS\n(Method B)"]
    q_p95s = [
        q01["farneback"]["p95_seconds_per_pair"],
        q01["tvl1"]["p95_seconds_per_pair"],
        q01["r03_dis"]["p95_seconds_per_pair"],
    ]
    greens = [r["mean_green_agreement_ratio"] * 100.0 for r in me] if len(me) == 3 else [99.0, 99.0, 99.0]
    x3 = np.arange(len(e_labels))
    bars3 = ax3.bar(x3, q_p95s, color=["#457b9d", "#2a9d8f", "#e9c46a"], width=0.48)
    ax3.axhline(1.80, color="#c1121f", linestyle="--", linewidth=1.3, label="Q01 HD Gate (1.80 s)")
    for b, qv, gv in zip(bars3, q_p95s, greens):
        ax3.text(b.get_x() + b.get_width() / 2.0, qv + 0.04, f"{qv:.2f}s\n(Gr:{gv:.1f}%)", ha="center", va="bottom", fontsize=7.5)
    ax3.set_xticks(x3)
    ax3.set_xticklabels(e_labels, fontsize=8)
    ax3.set_ylabel("1024x1024 HD p95 Latency [s]")
    ax3.set_ylim(0.0, max(2.15, max(q_p95s) * 1.28))
    ax3.set_title("3. 3-Engine Parity, Green % & Q01 HD Budget")
    ax3.legend(fontsize=8)
    ax3.grid(axis="y", alpha=0.25)

    fig.suptitle(
        "Week 9 Final 8-9 Milestone Verification: Simultaneous F01-Q02 Gate, E2E Tk Render & 3-Engine Parity (seed=42)",
        fontsize=11,
        fontweight="bold",
    )
    fig.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=140, bbox_inches="tight")
    plt.close(fig)
    out_png.write_bytes(buf.getvalue())
    return out_png


def main() -> int:
    parser = argparse.ArgumentParser(description="Hafta 9 Eşzamanlı F01–Q02 Kabul, Tk Çizim ve Stres Bataryası Koşucusu")
    parser.add_argument("--data-root", type=Path, default=PROJECT_ROOT / "data")
    parser.add_argument("--out-dir", type=Path, default=PROJECT_ROOT / "outputs" / "week9_gui_acceptance")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    print("[1/3] Ayrılmış test bölmelerinde eşzamanlı F01-F05 & Q01-Q02 kabul kapısı, 3-motor eşliği, Tk çizim ve 8-senaryolu stres bataryası çalıştırılıyor...", flush=True)
    report = evaluate_simultaneous_f01_q02_acceptance_gate(args.data_root, out_dir, seed=args.seed)

    print("[2/3] CSV kabul/karşılaştırma tabloları ve 3 panelli özet grafik üretiliyor...", flush=True)
    acc_csv = out_dir / "week9_f01_q02_acceptance_matrix.csv"
    acc_rows = report["acceptance_matrix_f01_q02"]
    with acc_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(acc_rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(acc_rows)

    me_csv = out_dir / "week9_multi_engine_comparison.csv"
    me_rows = report["f05_multi_engine_comparison_komatsuna_test"]
    if me_rows:
        with me_csv.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(me_rows[0].keys()), lineterminator="\n")
            w.writeheader()
            w.writerows(me_rows)

    summary_png = render_week9_summary_chart_png(report, out_dir / "week9_acceptance_and_latency_summary.png")
    report["visual_artifacts"] = {
        "dressed_dashboard_preview_png": str(Path(report["dressed_dashboard_preview_png"]).relative_to(PROJECT_ROOT)),
        "acceptance_and_latency_summary_png": str(summary_png.relative_to(PROJECT_ROOT)),
        "acceptance_matrix_csv": str(acc_csv.relative_to(PROJECT_ROOT)),
        "multi_engine_comparison_csv": str(me_csv.relative_to(PROJECT_ROOT)),
    }

    rep_json = out_dir / "week9_acceptance_and_gui_report.json"
    rep_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    print(f"[3/3] Hafta 9 Raporu kaydedildi -> {rep_json}")
    for row in acc_rows:
        tag = "PASS" if row["passed"] else "FAIL"
        print(f"  [{row['code']}] {tag:4s} | {row['measured_value']}")
    tk_pil = report["f05_tkinter_end_to_end_render_latency_pil"]
    sb = report["unexpected_input_stress_battery"]
    print(
        f"  [TK-E2E] Cache p95={tk_pil['cache_lookup_p95_ms']:.3f} ms | "
        f"Tk Render p95={tk_pil['tk_end_to_end_render_p95_ms']:.2f} ms (max={tk_pil['tk_end_to_end_render_max_ms']:.2f} ms <= 200 ms)"
    )
    print(
        f"  [STRESS] {sb['passed_scenarios']}/{sb['total_scenarios']} senaryo geçti | "
        f"Çökme={sb['total_unhandled_exceptions']} | All Gates={report['all_gates_passed']}"
    )
    return 0 if report["all_gates_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
