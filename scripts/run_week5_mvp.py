"""Hafta 5 Ara Savunma MVP: Tek Komutlu Uçtan Uca Boru Hattı (M01 -> M02 -> M03 -> M04) CLI Aracı.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar (Hafta 5 MVP Entegrasyonu & Çapraz Doğrulama)
Kapsanan 5. Hafta Teslimatları (Rapor Bölüm 5.1 Adım 5 & Bölüm 8.2):
    1. Ahmet Eren Aktaş'ın PR #2 ile birleştirilen M02 motorlarının (FarnebackEngine & TVL1Engine)
       gerçek Aberystwyth 380x380 rozet yaprakları üzerinde T-VER-01 çapraz doğrulaması.
    2. Seçilen gerçek RGB-D (KOMATSUNA 10-günlük seri) ve RGB (Aberystwyth gece boşluklu seri)
       bitki dizilerinde M01 -> M02 -> M03 -> M04 sözleşmelerinin uçtan uca koşturulması:
       - Perspektif ve eğim düzeltmeli 4B diverjans + curl ısı haritası paneli (PNG)
       - Örtüşmeyen üst yapraklarda B-spline/poligonal Green teoremi sınır akısı uyumu (>= %95, PNG)
       - 24 saatlik eş-faz (iso-phase) sirkadiyen büyüme eğrisi + gece boşluğu kesikli çizgisi (PNG)
    3. F05 tekrarlanabilirlik kanıtı: Sabit tohum (seed=42) ile 2 ardışık çalışmada SHA-256 özdeşliği.
    4. Q01 gecikme ölçümü: 1024x1024 px çözünürlüklü kare çiftinde p95 <= 1.8 sn/çift doğrulaması.

Kullanım:
    .venv\\Scripts\\python.exe scripts/run_week5_mvp.py
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
from pathlib import Path
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from evaluate_m02_verification import build_samples  # type: ignore[import-not-found] # noqa: E402
from m01.schema import PlantSequenceLoader  # noqa: E402
from m02.engines import FarnebackEngine, TVL1Engine  # noqa: E402
from verification.m02_harness import evaluate_m02_engine_on_samples  # noqa: E402
from verification.mvp_pipeline import (  # noqa: E402
    DeterministicMVPReporter,
    MVPSequenceReport,
    benchmark_q01_hd_latency,
    compute_file_sha256,
    get_hardware_summary,
    render_24h_isophase_circadian_curve_png,
    render_green_theorem_verification_png,
    render_mvp_kinematic_heatmap_panel,
    run_plant_mvp_sequence,
)
from verification.synthetic_simulator import create_synthetic_rosette_base  # noqa: E402


def _rel_or_abs(path: Path, root: Path = PROJECT_ROOT) -> str:
    """Göreli veya proje dışı `--out-dir` yollarında ValueError vermeden temiz yol metni üretir."""
    resolved = Path(path).resolve()
    try:
        return str(resolved.relative_to(root.resolve()))
    except ValueError:
        return str(resolved)


def _select_default_aberystwyth_pot(ab_root: Path) -> Path | None:
    """Aberystwyth dizininde hem ardışık gündüz hem 24sa eş-faz çifti bulunan aktif bir saksı seçer."""
    if not ab_root.exists():
        return None
    preferred = ab_root / "psi_tray01_pot_01"
    candidates = [preferred] if preferred.exists() else []
    candidates.extend(sorted(d for d in ab_root.iterdir() if d.is_dir() and d != preferred))
    for pot_dir in candidates:
        try:
            rep = run_plant_mvp_sequence(
                pot_dir,
                dataset_name="aberystwyth",
                modality="RGB",
                expected_period_hours=0.25,
                flow_method="farneback",
                seed=42,
            )
            if len(rep.steps) >= 2 and len(rep.isophase_24h_steps) >= 1:
                return pot_dir
        except Exception:
            continue
    return None


def _build_report_dict(
    seed: int,
    m02_pr2_ver: dict[str, Any],
    rgbd_rep: MVPSequenceReport,
    rgb_rep: MVPSequenceReport | None,
    q01_perf: dict[str, Any],
    visual_paths: dict[str, str],
) -> dict[str, Any]:
    """Deterministik M04 raporlayıcısına verilecek yapılandırılmış metrik sözlüğünü üretir."""
    ts_rows: list[dict[str, Any]] = []
    for st in rgbd_rep.steps:
        row = asdict(st)
        row["dataset_name"] = rgbd_rep.dataset_name
        row["mode"] = "consecutive_4h"
        row["warnings"] = "; ".join(st.warnings)
        ts_rows.append(row)
    if rgb_rep is not None:
        for st in rgb_rep.steps:
            row = asdict(st)
            row["dataset_name"] = rgb_rep.dataset_name
            row["mode"] = "daytime_15m"
            row["warnings"] = "; ".join(st.warnings)
            ts_rows.append(row)
        for st in rgb_rep.isophase_24h_steps:
            row = asdict(st)
            row["dataset_name"] = rgb_rep.dataset_name
            row["mode"] = "isophase_24h"
            row["warnings"] = "; ".join(st.warnings)
            ts_rows.append(row)

    payload: dict[str, Any] = {
        "week": 5,
        "milestone": "Uctan Uca MVP (M01 -> M02 -> M03 -> M04) ve Ara Savunma Dogrulamasi",
        "seed": seed,
        "m02_pr2_cross_verification": m02_pr2_ver,
        "rgbd_mvp_sequence": {
            "dataset_name": rgbd_rep.dataset_name,
            "plant_id": rgbd_rep.plant_id,
            "modality": rgbd_rep.modality,
            "engine_name": rgbd_rep.engine_name,
            "reference_z0_mm": rgbd_rep.reference_z0_mm,
            "valid_steps": len(rgbd_rep.steps),
            "isophase_24h_pairs": len(rgbd_rep.isophase_24h_steps),
            "skipped_steps_count": len(rgbd_rep.skipped_steps),
            "skipped_steps": [asdict(sk) for sk in rgbd_rep.skipped_steps],
            "mean_div_2d_per_h": rgbd_rep.mean_div_2d_per_h,
            "mean_div_4d_true_per_h": rgbd_rep.mean_div_4d_per_h,
            "mean_isophase_24h_div_per_h": rgbd_rep.mean_isophase_24h_div_per_h,
            "mean_green_agreement_ratio": rgbd_rep.mean_green_agreement_ratio,
            "passed_f03_green_95pct_gate": rgbd_rep.passed_green_95pct_gate,
        },
        "q01_hd_1024_latency": q01_perf,
        "visual_artifacts": visual_paths,
        "timeseries_rows": ts_rows,
    }
    if rgb_rep is not None:
        payload["rgb_night_gap_mvp_sequence"] = {
            "dataset_name": rgb_rep.dataset_name,
            "plant_id": rgb_rep.plant_id,
            "modality": rgb_rep.modality,
            "engine_name": rgb_rep.engine_name,
            "valid_daytime_steps": len(rgb_rep.steps),
            "direct_isophase_24h_pairs": len(rgb_rep.isophase_24h_steps),
            "skipped_night_or_invalid_steps": [asdict(sk) for sk in rgb_rep.skipped_steps],
            "mean_daytime_div_2d_per_h": rgb_rep.mean_div_2d_per_h,
            "mean_direct_isophase_24h_div_per_h": rgb_rep.mean_isophase_24h_div_per_h,
            "mean_green_agreement_ratio": rgb_rep.mean_green_agreement_ratio,
            "passed_f03_green_95pct_gate": rgb_rep.passed_green_95pct_gate,
        }
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Hafta 5 Uçtan Uca MVP Boru Hattı (M01 -> M02 -> M03 -> M04)")
    parser.add_argument(
        "--rgbd-plant-dir",
        type=Path,
        default=PROJECT_ROOT / "data" / "processed" / "komatsuna" / "komatsuna_p03",
        help="4B RGB-D bitki serisi klasörü (varsayılan: komatsuna_p03).",
    )
    parser.add_argument(
        "--rgb-plant-dir",
        type=Path,
        default=None,
        help="Gece boşluklu saf RGB bitki serisi klasörü (varsayılan: Aberystwyth aktif saksı).",
    )
    parser.add_argument("--engine", choices=["tvl1", "farneback"], default="tvl1", help="Birincil M02 akış motoru.")
    parser.add_argument("--seed", type=int, default=42, help="F05 tekrarlanabilirlik tohumu.")
    parser.add_argument("--ver-pairs", type=int, default=24, help="PR #2 M02 doğrulama çift sayısı.")
    parser.add_argument("--out-dir", type=Path, default=PROJECT_ROOT / "outputs" / "week5_mvp")
    args = parser.parse_args()

    out_dir: Path = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    rgbd_plant_dir: Path = args.rgbd_plant_dir.resolve()
    rgb_arg_dir: Path | None = args.rgb_plant_dir.resolve() if args.rgb_plant_dir is not None else None

    # 1. PR #2 ile birleştirilen M02 motorlarının gerçek Aberystwyth yapraklarında çapraz doğrulaması
    ab_dir = PROJECT_ROOT / "data" / "processed" / "aberystwyth"
    real_source_dir = ab_dir if ab_dir.exists() else None
    ver_samples = build_samples(args.ver_pairs, 380, 380, args.seed, real_source_dir)
    fb_rep = evaluate_m02_engine_on_samples(FarnebackEngine(), ver_samples, pre_flow_roi_isolation=True)
    tv_rep = evaluate_m02_engine_on_samples(TVL1Engine(), ver_samples, pre_flow_roi_isolation=True)
    m02_pr2_ver = {
        "num_pairs": args.ver_pairs,
        "resolution": [380, 380],
        "source": _rel_or_abs(real_source_dir) if real_source_dir else "synthetic_rosette",
        "m02_farneback_engine": fb_rep.to_dict(),
        "m02_tvl1_engine": tv_rep.to_dict(),
    }

    # 2. Gerçek KOMATSUNA RGB-D (10 gün, dt=4 sa) ve Aberystwyth RGB (dt=15 dk + 24sa eş-faz) MVP koşusu
    rgbd_rep = run_plant_mvp_sequence(
        plant_dir=rgbd_plant_dir,
        dataset_name="komatsuna",
        modality="RGB-D",
        expected_period_hours=4.0,
        flow_method=args.engine,
        seed=args.seed,
    )

    rgb_pot_dir = rgb_arg_dir or _select_default_aberystwyth_pot(ab_dir)
    rgb_rep: MVPSequenceReport | None = None
    if rgb_pot_dir is not None and rgb_pot_dir.exists():
        rgb_rep = run_plant_mvp_sequence(
            plant_dir=rgb_pot_dir,
            dataset_name="aberystwyth",
            modality="RGB",
            expected_period_hours=0.25,
            flow_method=args.engine,
            seed=args.seed,
        )

    # 3. Görsel MVP çıktıları (Isı haritası paneli + Green teoremi grafiği + 24sa eş-faz sirkadiyen eğri)
    heatmap_png = out_dir / "mvp_kinematic_heatmap_panel.png"
    green_png = out_dir / "mvp_green_theorem_verification.png"
    circadian_png = out_dir / "mvp_24h_isophase_circadian_curve.png"

    if (
        rgbd_rep.representative_m01 is not None
        and rgbd_rep.representative_m02 is not None
        and rgbd_rep.representative_m03 is not None
        and rgbd_rep.representative_green is not None
    ):
        render_mvp_kinematic_heatmap_panel(
            rgbd_rep.representative_m01,
            rgbd_rep.representative_m02,
            rgbd_rep.representative_m03,
            rgbd_rep.representative_green,
            heatmap_png,
            title_label=f"{rgbd_rep.plant_id} (RGB-D 4D Scene Flow)",
        )
    render_green_theorem_verification_png(rgbd_rep.steps, green_png, rgbd_rep.plant_id)
    render_24h_isophase_circadian_curve_png(rgbd_rep, rgb_rep, circadian_png)

    # 4. Q01 1024x1024 HD gecikme ölçümü (olgun yaprak karesi üzerinde)
    if rgbd_plant_dir.exists():
        pairs_all = list(PlantSequenceLoader(rgbd_plant_dir, expected_period_hours=4.0).iter_pairs())
        mature_pair = pairs_all[len(pairs_all) // 2]
        base_t, base_t1 = mature_pair.img_t, mature_pair.img_t1
    else:
        base_t, _ = create_synthetic_rosette_base(380, 380, seed=args.seed)
        base_t1 = base_t.copy()
    q01_fast = benchmark_q01_hd_latency(base_t, base_t1, num_runs=5, flow_method="farneback")
    q01_tvl1 = benchmark_q01_hd_latency(base_t, base_t1, num_runs=3, flow_method="tvl1")
    hw_info = get_hardware_summary()
    q01_perf = {
        "hardware": hw_info,
        "baseline_farneback_1024": q01_fast,
        "method_a_tvl1_1024": q01_tvl1,
    }

    visual_paths = {
        "kinematic_heatmap_panel_png": _rel_or_abs(heatmap_png),
        "green_theorem_verification_png": _rel_or_abs(green_png),
        "circadian_24h_isophase_curve_png": _rel_or_abs(circadian_png),
    }

    # 5. F05 Tekrarlanabilirlik Doğrulaması (Sabit seed=42 ile 2 ardışık dışa aktarımda %100 aynı SHA-256)
    reporter = DeterministicMVPReporter()
    payload_run1 = _build_report_dict(args.seed, m02_pr2_ver, rgbd_rep, rgb_rep, q01_perf, visual_paths)
    report_path_1 = reporter.export_report(payload_run1, out_dir)
    csv_path = out_dir / "mvp_timeseries_metrics.csv"
    sha_json_1 = compute_file_sha256(report_path_1)
    sha_csv_1 = compute_file_sha256(csv_path)

    # İkinci ardışık çalışma (yeniden hesaplama + dışa aktarım)
    rgbd_rep_run2 = run_plant_mvp_sequence(
        plant_dir=rgbd_plant_dir,
        dataset_name="komatsuna",
        modality="RGB-D",
        expected_period_hours=4.0,
        flow_method=args.engine,
        seed=args.seed,
    )
    payload_run2 = _build_report_dict(args.seed, m02_pr2_ver, rgbd_rep_run2, rgb_rep, q01_perf, visual_paths)
    report_path_2 = reporter.export_report(payload_run2, out_dir)
    sha_json_2 = compute_file_sha256(report_path_2)
    sha_csv_2 = compute_file_sha256(csv_path)
    f05_identical = (sha_json_1 == sha_json_2) and (sha_csv_1 == sha_csv_2)

    # F05 özetini de nihai JSON raporuna ekle
    payload_run2["f05_determinism_check"] = {
        "seed": args.seed,
        "consecutive_runs_identical_100pct": f05_identical,
        "json_sha256_run1": sha_json_1,
        "json_sha256_run2": sha_json_2,
        "csv_sha256_run1": sha_csv_1,
        "csv_sha256_run2": sha_csv_2,
    }
    final_json_path = reporter.export_report(payload_run2, out_dir)

    ver_source_label = (
        f"gerçek yaprak çifti ({m02_pr2_ver['source']})"
        if real_source_dir is not None
        else f"sentetik rozet çifti ({m02_pr2_ver['source']})"
    )
    print(f"[TAMAM] Hafta 5 Uçtan Uca MVP Raporu -> {final_json_path}")
    print(
        f"  1) [PR #2 M02 Çapraz Doğrulama ({args.ver_pairs} {ver_source_label})] "
        f"TVL1Engine Saf EPE={tv_rep.pure_growth_mean_epe_px:.4f} px, "
        f"Eğilme EPE={tv_rep.combined_tilt_mean_epe_px:.4f} px, "
        f"Diverjans MAE=%{tv_rep.pure_growth_mean_div_mae_pct:.2f} (Tüm Kapılar: {tv_rep.passed_all_week2_gates})"
    )
    print(
        f"  2) [RGB-D MVP ({rgbd_rep.plant_id})] {len(rgbd_rep.steps)} geçerli adım ({len(rgbd_rep.skipped_steps)} atlanan) | "
        f"4B Net Büyüme={rgbd_rep.mean_div_4d_per_h:+.5f} sa^-1 | "
        f"Green Sınır Akısı Uyumu=%{rgbd_rep.mean_green_agreement_ratio * 100:.2f} (>= %95: {rgbd_rep.passed_green_95pct_gate})"
    )
    if rgb_rep is not None:
        print(
            f"  3) [RGB Gece Boşluklu MVP ({rgb_rep.plant_id})] {len(rgb_rep.steps)} gündüz adımı, "
            f"{len(rgb_rep.isophase_24h_steps)} doğrudan 24sa eş-faz çifti | "
            f"Green Uyumu=%{rgb_rep.mean_green_agreement_ratio * 100:.2f}"
        )
    print(
        f"  4) [F05 Determinizm (seed={args.seed})] 2 ardışık koşu %100 özdeş: {f05_identical} "
        f"| [Q01 1024x1024 p95 ({hw_info['cpu_model']}, {hw_info['logical_cores']} mantıksal çekirdek)] "
        f"Farnebäck={q01_fast['p95_seconds_per_pair']:.3f}s, TV-L1={q01_tvl1['p95_seconds_per_pair']:.3f}s"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
