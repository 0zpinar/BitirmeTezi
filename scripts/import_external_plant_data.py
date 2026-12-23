"""Harici (Dışarıdan) Bitki Kuraklık Verisi İndirici ve Fotoğraf/Video İçe Aktarıcı CLI.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
Kullanım Örnekleri:
    # 1) Wageningen NPEC açık erişimli gerçek Kinoa (Chenopodium quinoa) Kuraklık vs Kontrol
    #    çiftlerini indir, 3 motorla doğrula ve görsel kuruma kanıt paneli üret:
    .\\.venv\\Scripts\\python.exe scripts/import_external_plant_data.py --fetch-npec-quinoa

    # 2) Kendi çektiğiniz ham .jpg/.png klasörünü veya .mp4/.webm/.avi time-lapse videosunu
    #    standart M01 şemasına çevir ve PC GUI v2'de açmaya hazırla:
    .\\.venv\\Scripts\\python.exe scripts/import_external_plant_data.py --input C:\\Verim\\bitki_fotolari --out-dir data/processed/external_custom/bitki_01 --dt-hours 2.0 --run-check
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from verification.external_validation import (  # noqa: E402
    download_npec_quinoa_external_drought_pairs,
    download_wikimedia_fittonia_recovery_sequence,
    evaluate_and_render_external_quinoa_validation,
    import_external_folder_or_video_to_schema,
)
from verification.week8_pc_gui_session import DesktopAnalysisSession  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Harici bitki kuraklık verisi indirici (Wageningen NPEC Kinoa) ve özel fotoğraf/video içe aktarıcı"
    )
    parser.add_argument(
        "--fetch-npec-quinoa",
        action="store_true",
        help="2-fazlı Wageningen NPEC Kinoa çiftlerini ve Wikimedia Fittonia canlanma serisini indirip doğrular.",
    )
    parser.add_argument(
        "--fetch-fittonia",
        action="store_true",
        help="Yalnızca Wikimedia Commons Fittonia albivenis (3.5 sa) sulama/canlanma serisini indirir.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Özel harici görüntü klasörü (.jpg/.png) veya time-lapse video (.mp4/.webm/.ogv/.avi) yolu.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Standart M01 şeması hedef klasörü (özel --input için).",
    )
    parser.add_argument("--dt-hours", type=float, default=1.0, help="Sabit çekim aralığı (saat).")
    parser.add_argument("--max-frames", type=int, default=40, help="En fazla içe aktarılacak kare sayısı.")
    parser.add_argument("--max-dim", type=int, default=640, help="En büyük kenar çözünürlüğü (px).")
    parser.add_argument("--condition", type=str, default="unknown", help="Koşul etiketi (drought/control/unknown).")
    parser.add_argument("--control-dir", type=Path, default=None, help="Opsiyonel sağlıklı kontrol klasörü (--run-check için).")
    parser.add_argument("--flow-method", choices=["tvl1", "r03_dis", "farneback"], default="tvl1")
    parser.add_argument("--run-check", action="store_true", help="İçe aktarılan klasörde hemen analiz duman testi koşturur.")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if args.input is not None:
        out_target = args.out_dir or (PROJECT_ROOT / "data" / "processed" / "external_custom" / args.input.stem)
        info = import_external_folder_or_video_to_schema(
            input_path=args.input,
            output_plant_dir=out_target,
            dt_hours=args.dt_hours,
            max_frames=args.max_frames,
            max_dim=args.max_dim,
            condition=args.condition,
        )
        result: dict = {"import_summary": info}
        if args.run_check:
            sess = DesktopAnalysisSession(error_log_dir=PROJECT_ROOT / "outputs" / "external_validation" / "custom_check")
            res = sess.load_and_run_sequence(
                out_target,
                flow_method=args.flow_method,  # type: ignore[arg-type]
                seed=args.seed,
                control_plant_dir=args.control_dir,
                render_cache=False,
            )
            result["analysis_check"] = res
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if (not args.run_check or result["analysis_check"].get("ok")) else 1

    if args.fetch_fittonia and not args.fetch_npec_quinoa:
        fit_root = args.out_dir or (PROJECT_ROOT / "data" / "processed" / "external_wikimedia_fittonia")
        print(f"[1/1] Wikimedia Fittonia albivenis sulama/canlanma serisi indiriliyor -> {fit_root}")
        fit_manifest = download_wikimedia_fittonia_recovery_sequence(fit_root)
        print(json.dumps(fit_manifest, indent=2, ensure_ascii=False))
        return 0

    # Varsayılan veya --fetch-npec-quinoa modu (2-fazlı NPEC Kinoa + Wikimedia Fittonia birlikte)
    data_root = args.out_dir or (PROJECT_ROOT / "data" / "processed" / "external_npec_quinoa")
    fit_root = PROJECT_ROOT / "data" / "processed" / "external_wikimedia_fittonia"
    out_val = PROJECT_ROOT / "outputs" / "external_validation"

    print(f"[1/3] 2-fazlı Wageningen NPEC Kinoa (23 Ara - 15 Oca) çiftleri indiriliyor -> {data_root}")
    manifest = download_npec_quinoa_external_drought_pairs(data_root)
    counts_txt = ", ".join(f"{k}:{v['num_frames']}k" for k, v in manifest["plants"].items())
    print(f"      İndirildi: {len(manifest['plants'])} saksı ({counts_txt})")

    print(f"[2/3] Wikimedia Fittonia albivenis (3.5 sa canlanma) indiriliyor -> {fit_root}")
    fit_manifest = download_wikimedia_fittonia_recovery_sequence(fit_root)
    print(f"      İndirildi: {fit_manifest['num_frames']} kare ({fit_manifest['duration_hours']} sa)")

    print(f"[3/3] 3 motor doğrulaması, CLI-GUI SHA-256 eşliği ve görsel kanıt panelleri üretiliyor -> {out_val}")
    report = evaluate_and_render_external_quinoa_validation(
        data_root,
        out_val,
        seed=args.seed,
        fittonia_dir=Path(fit_manifest["plant_dir"]),
    )

    summary = {
        "source_name": report["source_name"],
        "publication_doi": report["publication_doi"],
        "all_sha256_cli_gui_identical": report["all_sha256_cli_gui_identical"],
        "all_green_ge_95pct": report["all_green_ge_95pct"],
        "bastille_sustained_drought_alarm_detected": report["bastille_sustained_drought_alarm_detected"],
        "pasto_sustained_drought_alarm_detected": report["pasto_sustained_drought_alarm_detected"],
        "zero_control_false_sustained_alarms": report["zero_control_false_sustained_alarms"],
        "visual_proof_png": report["visual_proof_png"],
        "bastille_physical_drying": report["bastille_pair"]["physical_drying_summary"],
        "pasto_physical_drying": report["pasto_pair"]["physical_drying_summary"],
        "fittonia_recovery": report.get("fittonia_recovery"),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    passed = bool(
        report["all_sha256_cli_gui_identical"]
        and report["all_green_ge_95pct"]
        and (report["bastille_sustained_drought_alarm_detected"] or report["pasto_sustained_drought_alarm_detected"])
        and report["zero_control_false_sustained_alarms"]
    )
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
