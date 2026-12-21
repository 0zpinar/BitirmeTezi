"""M02 Hafta 8: Bileşen deneyi — rapor Tablo 6.2 (EXP-0, ABL-1..3) tek komutla.

Sorumlu: Ahmet Eren Aktaş

Kullanım:
  python scripts/m02_bilesen_deneyi.py                 # tam deney (~15 dk + zaman serisi ~10 dk)
  python scripts/m02_bilesen_deneyi.py --no-series     # yalnızca bileşen tablosu
  python scripts/m02_bilesen_deneyi.py --quick         # hızlı deneme (2 bitki, kısa seri)
Çıktılar (outputs/ .gitignore'da): outputs/m02/bilesen_deneyi/
  summary.md, per_pair.csv, stats.csv, failures.csv, alarm_rates.csv, alarms.csv, machine.json
Ayrıntı: src/m02/ablation.py, docs/Hafta8_M02_Bilesen_Deneyi_AhmetEren.md
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from m02.ablation import (ABLATION_CONFIGS, ALARM_CONFIG_NAMES, ablation_tests,  # noqa: E402
                          build_ablation_benchmark, build_alarm_series, failure_cases,
                          m03_masked_smoothing, run_ablation, run_alarm_series,
                          summary_markdown)


def write_csv(path, rows):
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        fields = list(dict.fromkeys(k for r in rows for k in r))
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-plants", type=int, default=6, help="senaryo başına bitki")
    ap.add_argument("--size", type=int, default=320)
    ap.add_argument("--threads", type=int, default=1,
                    help="OpenCV iş parçacığı sayısı (tüm satırlar için aynı; süre ölçümü bununla)")
    ap.add_argument("--series-sets", type=int, default=8, help="zaman serisi set sayısı")
    ap.add_argument("--no-series", action="store_true", help="erken tespit serisini atla")
    ap.add_argument("--quick", action="store_true", help="2 bitki, 3 set: hızlı deneme")
    ap.add_argument("--out", default=str(PROJECT_ROOT / "outputs" / "m02" / "bilesen_deneyi"))
    args = ap.parse_args()
    if args.quick:
        args.n_plants, args.series_sets = 2, 3

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    print(f"M03 maskeli yumuşatma: {'var' if m03_masked_smoothing() else 'yok'}")

    bench = build_ablation_benchmark(n_plants=args.n_plants, size=args.size)
    print(f"Bileşen deneyi: {len(bench)} çift x {len(ABLATION_CONFIGS)} satır, "
          f"iş parçacığı={args.threads}")
    t0 = time.time()
    rows, machine = run_ablation(
        bench, threads=args.threads,
        progress=lambda i, n: print(f"\r{i}/{n} çift  ({time.time() - t0:.0f} sn)", end="", flush=True))
    print()
    machine["m03_masked_smoothing"] = m03_masked_smoothing()
    tests = ablation_tests(rows)

    alarm_rows = None
    if not args.no_series:
        items = build_alarm_series(n_sets=args.series_sets)
        cfgs = {k: ABLATION_CONFIGS[k] for k in ALARM_CONFIG_NAMES}
        print(f"Erken tespit serisi: {len(items)} çift x {len(cfgs)} satır")
        t1 = time.time()
        rate_rows, alarm_rows = run_alarm_series(
            items, cfgs, threads=args.threads,
            progress=lambda i, n: print(f"\r{i}/{n} çift  ({time.time() - t1:.0f} sn)", end="", flush=True))
        print()
        write_csv(out / "alarm_rates.csv", rate_rows)
        write_csv(out / "alarms.csv", alarm_rows)

    write_csv(out / "per_pair.csv", rows)
    write_csv(out / "stats.csv", tests)
    write_csv(out / "failures.csv", failure_cases(rows))
    (out / "machine.json").write_text(json.dumps(machine, indent=2), encoding="utf-8")
    md = summary_markdown(rows, machine, tests, alarm_rows)
    (out / "summary.md").write_text(md, encoding="utf-8")
    print(md)
    print(f"Yazıldı: {out}")


if __name__ == "__main__":
    main()
