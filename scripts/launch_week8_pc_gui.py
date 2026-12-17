"""Hafta 8: F05 Etkileşimli Masaüstü Analiz Arayüzü (Tkinter PC GUI) Başlatıcı ve Headless Duman Testi.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
Kullanım:
    # Canlı etkileşimli masaüstü penceresini açmak için:
    .\\.venv\\Scripts\\python.exe scripts/launch_week8_pc_gui.py

    # Otomatik CI / CLI doğrulaması için (pencere açmadan F05 <= 200 ms ve SHA-256 testi):
    .\\.venv\\Scripts\\python.exe scripts/launch_week8_pc_gui.py --headless-smoke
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

from verification.week8_pc_gui_session import (  # noqa: E402
    launch_tkinter_desktop_gui,
    verify_cli_gui_sha256_parity,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="4B Bitki Büyüme & Erken Stres Masaüstü PC GUI (F05)")
    parser.add_argument(
        "--plant-dir",
        type=Path,
        default=None,
        help="Varsayılan olarak açılacak standart şema bitki klasörü.",
    )
    parser.add_argument(
        "--headless-smoke",
        action="store_true",
        help="GUI pencere döngüsüne girmeden F05 CLI-GUI SHA-256 eşliği ve <= 200 ms kare geçişini doğrular.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=PROJECT_ROOT / "outputs" / "week8_ablation_gui",
        help="--headless-smoke önizleme ve rapor çıktı klasörü.",
    )
    args = parser.parse_args()

    default_dir = args.plant_dir
    if default_dir is None:
        kom_p01 = PROJECT_ROOT / "data" / "processed" / "komatsuna" / "komatsuna_p01"
        default_dir = kom_p01 if (kom_p01 / "timestamps.csv").exists() else (
            PROJECT_ROOT / "data" / "processed" / "sample_aberystwyth" / "psi_tray01_pot_01"
        )

    if args.headless_smoke:
        res = verify_cli_gui_sha256_parity(default_dir, args.out_dir, flow_method="tvl1", seed=42)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        if not (res["sha256_100pct_identical"] and res["passed_f05_le_200ms"]):
            return 1
        return 0

    return launch_tkinter_desktop_gui(default_plant_dir=default_dir)


if __name__ == "__main__":
    raise SystemExit(main())
