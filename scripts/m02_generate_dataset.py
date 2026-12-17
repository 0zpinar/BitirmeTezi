"""M02 (Hafta 1): 500 çiftlik yapay büyüme test verisini tek komutla üretir.

Sorumlu: Ahmet Eren Aktaş

Kullanım:
  python scripts/m02_generate_dataset.py --n-plants 50 --pairs-per-plant 10
  # gerçek yaprak görüntüleriyle (M01 çıktısı: <ad>_rgb.png + <ad>_mask.png):
  python scripts/m02_generate_dataset.py --source data/processed/<klasör> --out data/synthetic_benchmark/m02_real

Çıktı varsayılan olarak data/synthetic_benchmark/m02/ altına yazılır (.gitignore'da, depoya girmez;
aynı tohumla tekrar üretilebilir).

Bitki bazında ayırma (rapor 2.2/1): %60 dev, %20 val, %20 test. Aynı bitkinin
çiftleri asla iki farklı kümeye düşmez.
"""
import argparse
import csv
import sys
from pathlib import Path

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from m02.procedural import rosette  # noqa: E402
from m02.synth import GrowthParams, make_pair, save_pair  # noqa: E402

SCALES = [1.02, 1.05, 1.10]


def load_sources(args):
    if args.source:
        src = Path(args.source)
        for rgb in sorted(src.glob("*_rgb.png")):
            mpath = rgb.with_name(rgb.name.replace("_rgb.png", "_mask.png"))
            if not mpath.exists():
                print(f"UYARI: maske yok, atlandı: {rgb.name}")
                continue
            img = cv2.imread(str(rgb), cv2.IMREAD_COLOR)
            mask = cv2.imread(str(mpath), cv2.IMREAD_GRAYSCALE) > 127
            if img is None or mask.sum() < 100:
                print(f"UYARI: bozuk/boş görüntü, atlandı: {rgb.name}")
                continue
            yield rgb.stem.replace("_rgb", ""), img, mask, None
    else:
        for i in range(args.n_plants):
            tex = float(np.random.default_rng(i).uniform(0.2, 1.0))
            img, mask, bg = rosette(args.size, args.size, seed=1000 + i, texture=tex)
            yield f"plant{i:03d}", img, mask, bg


def split_of(idx, n):
    r = idx / n
    return "dev" if r < 0.6 else ("val" if r < 0.8 else "test")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(PROJECT_ROOT / "data" / "synthetic_benchmark" / "m02"))
    ap.add_argument("--source", default=None)
    ap.add_argument("--n-plants", type=int, default=50)
    ap.add_argument("--pairs-per-plant", type=int, default=10)
    ap.add_argument("--size", type=int, default=384)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    sources = list(load_sources(args))
    rng = np.random.default_rng(args.seed)
    rows = []
    for pi, (name, img, mask, bg) in enumerate(sources):
        split = split_of(pi, len(sources))
        for k in range(args.pairs_per_plant):
            shake = rng.random() < 0.3
            p = GrowthParams(
                scale=SCALES[k % len(SCALES)],
                mode="uniform" if rng.random() < 0.5 else "nonuniform",
                rotation_deg=float(rng.uniform(-1, 1)),
                shake_px=tuple(float(x) for x in rng.uniform(-1, 1, 2)) if shake else (0.0, 0.0),
                brightness_gain=float(rng.uniform(0.95, 1.05)),
                noise_sigma=float(rng.uniform(0, 3)),
                seed=int(rng.integers(0, 2**31 - 1)),
            )
            pair = make_pair(img, mask, p, background=bg)
            fn = f"{name}_{k:02d}.npz"
            save_pair(out / fn, pair)
            rows.append(dict(file=fn, plant=name, split=split, scale=p.scale, mode=p.mode,
                             rotation_deg=round(p.rotation_deg, 3),
                             shake_x=round(p.shake_px[0], 3), shake_y=round(p.shake_px[1], 3),
                             brightness=round(p.brightness_gain, 3),
                             noise=round(p.noise_sigma, 2), seed=p.seed))
        print(f"\r{pi + 1}/{len(sources)} bitki", end="", flush=True)
    with open(out / "index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"\n{len(rows)} çift yazıldı -> {out}/index.csv")


if __name__ == "__main__":
    main()
