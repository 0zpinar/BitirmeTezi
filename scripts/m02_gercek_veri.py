"""M02 Hafta 9: Farklı veri setlerinde deneme (gerçek görüntü dizileri, tek komut).

Sorumlu: Ahmet Eren Aktaş

Önce veri seti indirilip standart şemaya çevrilmeli (Ahmed'in betiği):
  .venv\\Scripts\\python.exe scripts\\prepare_datasets.py --download komatsuna
  .venv\\Scripts\\python.exe scripts\\prepare_datasets.py --convert komatsuna
Sonra:
  .venv\\Scripts\\python.exe scripts\\m02_gercek_veri.py                    # KOMATSUNA, tüm bitkiler
  .venv\\Scripts\\python.exe scripts\\m02_gercek_veri.py --every 3          # her 3 çiftten biri (hızlı)
  .venv\\Scripts\\python.exe scripts\\m02_gercek_veri.py --data-dir data/processed/aberystwyth --dataset aberystwyth --period 0.25
Çıktılar: outputs/m02/gercek_veri/<veri seti>/ (summary.md, per_pair.csv, skipped.csv, machine.json)
Ayrıntı: src/m02/realdata.py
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
from m02.realdata import find_plants, real_summary_markdown, run_real  # noqa: E402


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
    ap.add_argument("--dataset", default="komatsuna")
    ap.add_argument("--data-dir", default=None, help="varsayılan: data/processed/<dataset>")
    ap.add_argument("--period", type=float, default=4.0, help="beklenen kare aralığı (saat)")
    ap.add_argument("--plants", nargs="*", default=None, help="yalnızca bu bitkiler (ör. komatsuna_p01)")
    ap.add_argument("--every", type=int, default=1, help="her N çiftten birini kullan")
    ap.add_argument("--max-pairs", type=int, default=None, help="bitki başına en fazla çift")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    data_dir = Path(args.data_dir) if args.data_dir else PROJECT_ROOT / "data" / "processed" / args.dataset
    plants = find_plants(data_dir) if data_dir.exists() else []
    if args.plants:
        plants = [p for p in plants if p.name in set(args.plants)]
    if not plants:
        print(f"Bitki klasörü bulunamadı: {data_dir} (önce prepare_datasets.py --download/--convert)")
        return 1
    out = Path(args.out) if args.out else PROJECT_ROOT / "outputs" / "m02" / "gercek_veri" / args.dataset
    out.mkdir(parents=True, exist_ok=True)

    print(f"{args.dataset}: {len(plants)} bitki, her {args.every} çiftten biri, iş parçacığı={args.threads}")
    t0 = time.time()
    rows, skipped, machine = run_real(
        plants, dataset=args.dataset, period_hours=args.period, every=args.every,
        max_pairs=args.max_pairs, threads=args.threads,
        progress=lambda i, n: print(f"\r{i}/{n} çift  ({time.time() - t0:.0f} sn)", end="", flush=True))
    print()
    write_csv(out / "per_pair.csv", rows)
    write_csv(out / "skipped.csv", skipped)
    (out / "machine.json").write_text(json.dumps(machine, indent=2), encoding="utf-8")
    split = {}
    for sf in (PROJECT_ROOT / "data" / "splits").glob(f"{args.dataset}*split.json"):
        man = json.loads(sf.read_text(encoding="utf-8"))
        split.update({p: k for k in ("dev", "val", "test") for p in man.get(k, [])})
    md = real_summary_markdown(rows, skipped, machine, title=args.dataset.upper(), split=split)
    (out / "summary.md").write_text(md, encoding="utf-8")
    print(md)
    print(f"Yazıldı: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
