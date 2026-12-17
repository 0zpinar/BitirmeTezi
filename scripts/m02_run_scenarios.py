"""M02 (Hafta 3) dayanıklılık deneyi: yapılandırma × zor senaryo matrisi (tek komut).

Sorumlu: Ahmet Eren Aktaş

Kullanım:
  python scripts/m02_run_scenarios.py --n-plants 5
Ayar geliştirme bitkilerinde (seed 100-102) yapıldı; burada farklı bitkiler
(seed 5000+) kullanılır.
Çıktılar (outputs/ .gitignore'da): outputs/m02/scenarios.csv, outputs/m02/scenarios.md
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from m02.flow import compute_flow, compute_flow_prealigned  # noqa: E402
from m02.metrics import evaluate  # noqa: E402
from m02.scenarios import SCENARIOS, make_scenario_pairs  # noqa: E402

CONFIGS = {
    # ad: (yöntem, ön işleme, kaba hizalama)
    "FB":            ("farneback", "gray", False),
    "FB+hiz":        ("farneback", "gray", True),
    "TVL1":          ("tvl1", "gray", False),
    "TVL1+norm":     ("tvl1", "norm", False),
    "TVL1+hiz":      ("tvl1", "gray", True),
    "TVL1+norm+hiz": ("tvl1", "norm", True),
    "ONERILEN":      ("tvl1", "norm", True, True),   # + parlama giderme
}
TARGET = 1.25


def noisy_mask(mask, rng, level="orta"):
    """M01 maskesinin kusurlu olduğu durum.
    orta : kenar ±1 px oynar + bitki yakınında 2 küçük yanlış leke (yosun, Tip-2)
           -> IoU ≈ 0,90 (M01 hedefi 0,92'nin biraz altı)
    kotu : kenar ±2 px + 5 leke -> IoU ≈ 0,80
    """
    r, n_blob = (1, 2) if level == "orta" else (2, 5)
    m = mask.astype(np.uint8)
    k = np.ones((2 * r + 1, 2 * r + 1), np.uint8)
    m = cv2.dilate(m, k) if rng.random() < 0.5 else cv2.erode(m, k)
    ys, xs = np.nonzero(mask)
    for _ in range(n_blob):
        i = rng.integers(len(xs))
        c = (int(xs[i] + rng.integers(-30, 31)), int(ys[i] + rng.integers(-30, 31)))
        cv2.circle(m, c, int(rng.integers(3, 7)), int(rng.random() < 0.5), -1)
    return m.astype(bool)


def iou(a, b):
    return float((a & b).sum() / max((a | b).sum(), 1))


def run_cfg(p, cfg, m1=None, m2=None):
    meth, prep, pre, *rest = CONFIGS[cfg]
    dg = bool(rest and rest[0])
    if pre:
        return compute_flow_prealigned(p.frame1, p.frame2, m1 if m1 is not None else p.mask1,
                                       m2 if m2 is not None else p.mask2, meth, prep=prep,
                                       deglare=dg)
    return compute_flow(p.frame1, p.frame2, meth, prep=prep, deglare=dg)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(PROJECT_ROOT / "outputs" / "m02"))
    ap.add_argument("--n-plants", type=int, default=5)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    rows = []
    rng = np.random.default_rng(0)
    for sc in SCENARIOS:
        pairs = make_scenario_pairs(sc, n_plants=args.n_plants, seed0=5000)
        for p in pairs:
            for cfg in CONFIGS:
                e = evaluate(run_cfg(p, cfg), p)
                rows.append(dict(senaryo=sc, config=cfg, maske="temiz", **e))
            if sc in ("temel", "buyuk_hareket"):  # maske hassasiyeti
                for lv in ("orta", "kotu"):
                    m1, m2 = noisy_mask(p.mask1, rng, lv), noisy_mask(p.mask2, rng, lv)
                    for cfg in [c for c in CONFIGS if CONFIGS[c][2]]:  # kaba hizalamalılar
                        e = evaluate(run_cfg(p, cfg, m1, m2), p)
                        rows.append(dict(senaryo=sc, config=cfg, maske=lv,
                                         maske_iou=iou(p.mask1, m1), **e))
        print(f"tamam: {sc}")

    df = pd.DataFrame(rows)
    df.to_csv(out / "scenarios.csv", index=False)
    clean = df[df.maske == "temiz"]
    piv = clean.pivot_table(index="senaryo", columns="config", values="epe").round(2)
    piv = piv[list(CONFIGS)]
    passed = (piv <= TARGET).sum().rename("hedefi geçen senaryo")
    worst = piv.max().rename("en kötü EPE")
    gerr = clean.pivot_table(index="senaryo", columns="config", values="growth_err_pct").round(1)[list(CONFIGS)]
    mk = df[df.senaryo.isin(["temel", "buyuk_hareket"]) & df.config.map(lambda c: CONFIGS[c][2])]
    mk = mk.pivot_table(index=["senaryo", "maske"], columns="config", values="epe").round(2)
    ious = df[df.maske != "temiz"].groupby("maske").maske_iou.mean().round(3)

    with open(out / "scenarios.md", "w", encoding="utf-8") as f:
        f.write(f"# M02 dayanıklılık deneyi ({args.n_plants} doğrulama bitkisi / senaryo)\n\n")
        f.write(f"## Ortalama kayma hatası EPE (px), hedef ≤ {TARGET}\n\n" + piv.to_markdown() + "\n\n")
        f.write(pd.concat([passed, worst], axis=1).T.to_markdown() + "\n\n")
        f.write("## Kaba büyüme hatası (%) — teşhis amaçlı, asıl hesap M03\n\n" + gerr.to_markdown() + "\n\n")
        f.write("## M01 maskesi kusurluyken kaba hizalama (EPE px)\n\n")
        f.write("Ortalama maske IoU: " + ", ".join(f"{k}={v}" for k, v in ious.items()) + "\n\n")
        f.write(mk.to_markdown() + "\n")
    print((out / "scenarios.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
