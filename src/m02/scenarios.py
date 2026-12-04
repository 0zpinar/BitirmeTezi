"""Dayanıklılık (zor durum) senaryoları — rapor 5.3 ve 6.3 (M02, Hafta 3).

Sorumlu: Ahmet Eren Aktaş


Her senaryo yalnızca kare2'nin GÖRÜNÜŞÜNÜ bozar (ışık, gölge, bulanıklık,
parlama) veya hareketi büyütür; gerçek akış her zaman bilinir. Böylece "yöntem
hangi koşulda ne kadar bozuluyor" sorusu sayıyla cevaplanır.
"""
from __future__ import annotations

from dataclasses import replace

import cv2
import numpy as np

from .procedural import rosette
from .synth import GrowthParams, make_pair


def _shadow(img, rng, strength=0.35):
    """Lambanın yer değiştirmesi: kareye yumuşak, düzgün olmayan aydınlatma."""
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    a = rng.uniform(0, 2 * np.pi)
    ramp = (np.cos(a) * (xx / w - 0.5) + np.sin(a) * (yy / h - 0.5))
    blob = np.zeros((h, w), np.float32)
    cv2.circle(blob, (int(rng.uniform(0.3, 0.7) * w), int(rng.uniform(0.3, 0.7) * h)),
               int(0.18 * min(h, w)), 1.0, -1)
    blob = cv2.GaussianBlur(blob, (0, 0), 0.08 * min(h, w))
    gain = 1.0 + strength * ramp - strength * 0.8 * blob
    return np.clip(img.astype(np.float32) * gain[..., None], 0, 255).astype(np.uint8)


def _glare(img, mask, rng, n=4):
    """Tip-4: ıslak yaprakta parlama — doygun beyaz lekeler."""
    out = img.astype(np.float32)
    ys, xs = np.nonzero(mask)
    for _ in range(n):
        i = rng.integers(len(xs))
        spot = np.zeros(mask.shape, np.float32)
        cv2.circle(spot, (int(xs[i]), int(ys[i])), int(rng.integers(4, 9)), 1.0, -1)
        spot = cv2.GaussianBlur(spot, (0, 0), 2.0)[..., None]
        out = out * (1 - spot) + 250 * spot
    return np.clip(out, 0, 255).astype(np.uint8)


SCENARIOS = {
    # ad: (büyüme ölçekleri, görüntü bozma fonksiyonu, doku düzeyi)
    "temel":          ([1.02, 1.05], None, None),
    "duz_yaprak":     ([1.02, 1.05], None, 0.0),          # R01: neredeyse desensiz
    "buyuk_hareket":  ([1.15, 1.25], None, None),         # Tip-3: uzun kare aralığı
    "isik_global":    ([1.03], "light", None),            # ±%20 parlaklık
    "golge":          ([1.03], "shadow", None),           # lamba yer değiştirdi
    "bulanik":        ([1.03], "blur", None),             # odak kayması
    "parlama":        ([1.03], "glare", None),            # Tip-4
    "yuksek_gurultu": ([1.03], "noise", None),
}


def make_scenario_pairs(name, n_plants=6, seed0=5000, size=320):
    scales, corrupt, tex = SCENARIOS[name]
    pairs = []
    for i in range(n_plants):
        rng = np.random.default_rng(seed0 + i)
        texture = tex if tex is not None else float(rng.uniform(0.3, 1.0))
        img, mask, bg = rosette(size, size, seed=seed0 + i, texture=texture)
        for s in scales:
            p = GrowthParams(scale=s, mode="nonuniform", seed=int(rng.integers(1e9)),
                             noise_sigma=1.5)
            pr = make_pair(img, mask, p, background=bg)
            f2 = pr.frame2
            if corrupt == "light":
                f2 = np.clip(f2.astype(np.float32) * rng.choice([0.8, 1.2]), 0, 255).astype(np.uint8)
            elif corrupt == "shadow":
                f2 = _shadow(f2, rng)
            elif corrupt == "blur":
                f2 = cv2.GaussianBlur(f2, (0, 0), 1.3)
            elif corrupt == "glare":
                f2 = _glare(f2, pr.mask2, rng)
            elif corrupt == "noise":
                f2 = np.clip(f2 + rng.normal(0, 7, f2.shape), 0, 255).astype(np.uint8)
            pairs.append(replace(pr, frame2=f2))
    return pairs
