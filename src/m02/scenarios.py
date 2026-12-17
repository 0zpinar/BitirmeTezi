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

from m02.procedural import rosette
from m02.synth import GrowthParams, make_pair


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


# ---------------------------------------------------------------------------
# Hafta 6: Tip-1 yaprak örtüşmesi senaryosu (güvenilirlik haritasını sınamak için)
# ---------------------------------------------------------------------------
def _leaf_ellipse(shape, center, axes, angle):
    m = np.zeros(shape, np.uint8)
    cv2.ellipse(m, (int(round(center[0])), int(round(center[1]))),
                (int(axes[0]), int(axes[1])), float(angle), 0, 360, 1, -1)
    return m.astype(bool)


def make_overlap_pair(seed=6000, size=320, scale=1.03, shift_px=8.0):
    """Tip-1: başka bir yaprak (örtücü) bitkinin üstüne doğru kayar.

    Kare1'de görünen ama kare2'de örtücünün altında kalan yaprak noktalarının
    gerçek karşılığı görüntüde YOKTUR; akış orada doğru olamaz ve güvenilirlik
    haritasının bu noktaları "güvenilmez" işaretlemesi beklenir.

    Döner: (SynthPair, occluded[HxW bool], occluder[HxW bool])
      pair.mask1 = bitki ∪ örtücü (kare1'de görünen tüm yaprak),
      pair.flow_gt: bitkide büyüme akışı, örtücüde öteleme (shift_px),
      occluded: kare1'de görünen ve kare2'de kapanan bitki noktaları,
      occluder: kare1'deki örtücü yaprak (büyüme ölçümünde dışarıda tutulur;
                kendi hareketi öteleme olduğundan bitkinin büyüme oranını bozar).
    """
    rng = np.random.default_rng(seed)
    img, mask, bg = rosette(size, size, seed=seed, texture=float(rng.uniform(0.4, 1.0)))
    pr = make_pair(img, mask, GrowthParams(scale=scale, mode="nonuniform",
                                           seed=int(rng.integers(1e9)), noise_sigma=1.5),
                   background=bg)

    # Örtücü yaprak: başka bir bitkinin dokusu, elips biçiminde, bitki kenarından içeri kayar
    tex, _, _ = rosette(size, size, seed=seed + 7919, texture=1.0)
    ys, xs = np.nonzero(mask)
    cx, cy = xs.mean(), ys.mean()
    a = rng.uniform(0, 2 * np.pi)
    r_plant = np.sqrt(mask.sum() / np.pi)
    dirv = np.array([np.cos(a), np.sin(a)])
    c1 = np.array([cx, cy]) + dirv * r_plant * 0.95       # bitki kenarına yakın
    d = -dirv * shift_px                                   # merkeze doğru kayma
    axes = (int(0.20 * size), int(0.07 * size))
    ang = np.degrees(a) + 90 + rng.uniform(-25, 25)
    occ1 = _leaf_ellipse(mask.shape, c1, axes, ang)
    occ2 = _leaf_ellipse(mask.shape, c1 + d, axes, ang)

    h, w = mask.shape
    M = np.float32([[1, 0, d[0]], [0, 1, d[1]]])
    tex2 = cv2.warpAffine(tex, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    f1, f2 = pr.frame1.copy(), pr.frame2.copy()
    f1[occ1] = tex[occ1]
    f2[occ2] = tex2[occ2]

    flow = pr.flow_gt.copy()
    flow[occ1] = d.astype(np.float32)
    visible_plant = mask & ~occ1
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    tx, ty = xx + flow[..., 0], yy + flow[..., 1]
    occ2_at_target = cv2.remap(occ2.astype(np.uint8), tx, ty, cv2.INTER_NEAREST,
                               borderMode=cv2.BORDER_CONSTANT, borderValue=0).astype(bool)
    occluded = visible_plant & occ2_at_target

    div = pr.div_gt.copy()
    div[occ1] = np.nan
    pair = replace(pr, frame1=f1, frame2=f2, mask1=mask | occ1, mask2=pr.mask2 | occ2,
                   flow_gt=flow, div_gt=div,
                   params={**pr.params, "overlap_shift_px": float(shift_px)})
    return pair, occluded, occ1
