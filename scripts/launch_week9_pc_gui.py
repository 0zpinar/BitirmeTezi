"""Hafta 9: Giydirilmiş Masaüstü PC GUI v2 Başlatıcı ve Uçtan Uca Tkinter Çizim / 3-Motor Duman Testi.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
Kullanım:
    # Canlı etkileşimli masaüstü PC GUI v2 penceresini açmak için:
    .\\.venv\\Scripts\\python.exe scripts/launch_week9_pc_gui.py

    # Otomatik CI / CLI duman testi (3 motor SHA-256 eşliği + 4 grup hazır seri + uçtan uca Tk çizim <= 200 ms):
    .\\.venv\\Scripts\\python.exe scripts/launch_week9_pc_gui.py --headless-smoke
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

from verification.week8_pc_gui_session import DesktopAnalysisSession  # noqa: E402
from verification.week9_pc_gui_and_acceptance import (  # noqa: E402
    benchmark_tkinter_end_to_end_render_latency,
    compare_multi_engine_on_sequence,
    launch_dressed_tkinter_pc_gui_v2,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Hafta 9 Giydirilmiş 4B Bitki Kinematik PC GUI v2 (F05)")
    parser.add_argument("--plant-dir", type=Path, default=None, help="Varsayılan olarak açılacak bitki klasörü.")
    parser.add_argument("--control-dir", type=Path, default=None, help="Opsiyonel sağlıklı kontrol klasörü.")
    parser.add_argument("--out-dir", type=Path, default=PROJECT_ROOT / "outputs" / "week9_gui_acceptance")
    parser.add_argument(
        "--compare-engines",
        action="store_true",
        help="Seçili bitki klasöründe 3 akış motorunu (farneback, tvl1, r03_dis) CLI üzerinden karşılaştırır.",
    )
    parser.add_argument(
        "--headless-smoke",
        action="store_true",
        help="3-motor SHA-256 eşliği, 4 veri grubu hazır seri yüklemesi ve uçtan uca Tkinter çizim gecikmesini doğrular.",
    )
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    proc = PROJECT_ROOT / "data" / "processed"
    default_dir = args.plant_dir
    if default_dir is None:
        kom_p01 = proc / "komatsuna" / "komatsuna_p01"
        default_dir = kom_p01 if (kom_p01 / "timestamps.csv").exists() else (
            proc / "sample_aberystwyth" / "psi_tray01_pot_01"
        )

    if args.compare_engines and not args.headless_smoke:
        rows = compare_multi_engine_on_sequence(
            default_dir,
            args.out_dir / "cli_compare",
            control_plant_dir=args.control_dir,
            seed=args.seed,
            verify_parity=True,
        )
        print(json.dumps(rows, indent=2, ensure_ascii=False))
        return 0 if all(r.get("ok") and r.get("sha256_cli_gui_identical") for r in rows) else 1

    if args.headless_smoke:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        # 1) 3 Motor CLI-GUI SHA-256 eşliği
        eng_rows = compare_multi_engine_on_sequence(
            default_dir,
            args.out_dir / "headless_3engines",
            control_plant_dir=args.control_dir,
            seed=args.seed,
            verify_parity=True,
        )

        # 2) 4 Uluslararası Benchmark Grubu hazır seri duman kontrolü (NGB mısır + ChronoRoot NIR dahil)
        preset_dirs = {
            "aberystwyth_rgb": proc / "aberystwyth" / "psi_tray01_pot_11",
            "komatsuna_4d_rgbd": proc / "komatsuna" / "komatsuna_p01",
            "maize_ngb_real": proc / "maize_sideview_real" / "maize_t01_p02_drought",
            "oppd_drought": proc / "oppd_unl" / "oppd_g2_1COMF__c65f17ed-eade",
            "chronoroot_nir": proc / "chronoroot_cvppp" / "rpi15_2026-08-06_10-45-00_cam2",
        }
        preset_results: dict[str, dict] = {}
        tk_sess: DesktopAnalysisSession | None = None
        for tag, pdir in preset_dirs.items():
            if not (pdir / "timestamps.csv").exists():
                continue
            s = DesktopAnalysisSession(error_log_dir=args.out_dir / "headless_presets" / tag)
            out = s.load_and_run_sequence(pdir, flow_method="tvl1", seed=args.seed)
            preset_results[tag] = {
                "ok": bool(out["ok"]),
                "profile": out.get("metadata", {}).get("profile_label", ""),
                "valid_steps": out.get("metadata", {}).get("valid_steps", 0),
                "cached_frames": out.get("metadata", {}).get("cached_frames", 0),
                "green_agreement": out.get("metadata", {}).get("mean_green_agreement_ratio", 0.0),
            }
            if tag == "komatsuna_4d_rgbd" and out["ok"]:
                tk_sess = s

        if tk_sess is None:
            tk_sess = DesktopAnalysisSession(error_log_dir=args.out_dir / "headless_tk")
            tk_sess.load_and_run_sequence(default_dir, flow_method="tvl1", seed=args.seed)

        # 3) Uçtan uca Tkinter ekran çizim süresi (PIL.ImageTk ve saf Python PPM P6)
        tk_pil = benchmark_tkinter_end_to_end_render_latency(tk_sess, num_cycles=2, use_ppm_fallback=False)
        tk_ppm = benchmark_tkinter_end_to_end_render_latency(tk_sess, num_cycles=1, use_ppm_fallback=True)

        all_eng_ok = all(r.get("ok") and r.get("sha256_cli_gui_identical") for r in eng_rows)
        all_pre_ok = all(v["ok"] and v["cached_frames"] > 0 for v in preset_results.values())
        summary = {
            "plant_dir": str(default_dir),
            "seed": args.seed,
            "sha256_100pct_identical": bool(all_eng_ok),
            "all_4_groups_presets_loaded": bool(all_pre_ok),
            "passed_f05_le_200ms": bool(tk_pil["passed_f05_le_200ms"] and tk_ppm["passed_f05_le_200ms"]),
            "tk_end_to_end_render_pil": tk_pil,
            "tk_end_to_end_render_ppm_fallback": tk_ppm,
            "multi_engine_comparison": eng_rows,
            "preset_smoke_checks": preset_results,
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0 if (summary["sha256_100pct_identical"] and summary["all_4_groups_presets_loaded"] and summary["passed_f05_le_200ms"]) else 1

    return launch_dressed_tkinter_pc_gui_v2(
        default_plant_dir=default_dir,
        default_control_dir=args.control_dir,
    )


if __name__ == "__main__":
    raise SystemExit(main())
