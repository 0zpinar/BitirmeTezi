"""M02 Hafta 6: Farnebäck / TV-L1 adil karşılaştırması + güvenilirlik haritası deneyi (tek komut).

Sorumlu: Ahmet Eren Aktaş

Kullanım:
  python scripts/m02_compare_methods.py                       # 4 bitki / senaryo, 1 iş parçacığı (~15 dk)
  python scripts/m02_compare_methods.py --n-plants 2 --quick  # hızlı deneme
Çıktılar (outputs/ .gitignore'da): outputs/m02/karsilastirma/
  per_pair.csv, reliability.csv, stats.csv, machine.json, summary.md
Ayrıntı: src/m02/compare.py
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
from m02.compare import (CONFIGS, build_benchmark, method_tests, run_comparison,  # noqa: E402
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
    ap.add_argument("--n-plants", type=int, default=4)
    ap.add_argument("--size", type=int, default=320)
    ap.add_argument("--threads", type=int, default=1,
                    help="OpenCV iş parçacığı sayısı (tüm yöntemler için aynı)")
    ap.add_argument("--quick", action="store_true", help="yalnızca 3 senaryo + örtüşme")
    ap.add_argument("--out", default=str(PROJECT_ROOT / "outputs" / "m02" / "karsilastirma"))
    args = ap.parse_args()

    scen = ["temel", "isik_global", "buyuk_hareket"] if args.quick else None
    bench = build_benchmark(n_plants=args.n_plants, size=args.size, scenarios=scen)
    print(f"{len(bench)} çift x {len(CONFIGS)} yapılandırma, iş parçacığı={args.threads}")
    t0 = time.time()
    rows, rel_rows, machine = run_comparison(
        bench, threads=args.threads,
        progress=lambda i, n: print(f"\r{i}/{n} çift  ({time.time() - t0:.0f} sn)", end="", flush=True))
    print()
    tests = method_tests(rows)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "per_pair.csv", rows)
    write_csv(out / "reliability.csv", rel_rows)
    write_csv(out / "stats.csv", tests)
    (out / "machine.json").write_text(json.dumps(machine, indent=2), encoding="utf-8")
    md = summary_markdown(rows, rel_rows, machine, tests)
    (out / "summary.md").write_text(md, encoding="utf-8")
    print(md)
    print(f"Yazıldı: {out}")


if __name__ == "__main__":
    main()
