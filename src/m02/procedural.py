"""Yukarıdan bakış rozet (Arabidopsis benzeri) yapay bitki görüntüsü (M02, Hafta 1).

Sorumlu: Ahmet Eren Aktaş


Gerçek veri (Aberystwyth, M01'den gelecek) hazır olana kadar üreteci ve akış
yöntemlerini denemek içindir. Yaprak içi bilerek az desenli tutulur; raporda
"en zor teknik kısım" olarak geçen düz yeşil yaprak problemini taklit eder.
"""
from __future__ import annotations

import cv2
import numpy as np


def _noise(shape, rng, sigma):
    n = rng.standard_normal(shape).astype(np.float32)
    n = cv2.GaussianBlur(n, (0, 0), sigma)
    return n / (n.std() + 1e-8)


def soil(h, w, rng):
    base = np.array([45, 70, 95], np.float32)  # BGR kahverengi
    tex = 18 * _noise((h, w), rng, 1.0) + 12 * _noise((h, w), rng, 6.0)
    img = base[None, None, :] + tex[..., None]
    # küçük taş/perlit parçaları
    for _ in range(int(h * w / 900)):
        x, y = rng.integers(0, w), rng.integers(0, h)
        cv2.circle(img, (int(x), int(y)), int(rng.integers(1, 3)),
                   tuple(float(c) for c in rng.uniform(120, 200, 3)), -1)
    return np.clip(img, 0, 255).astype(np.uint8)


def rosette(h=384, w=384, n_leaves=None, seed=0, texture=0.5):
    """Döner: (image BGR uint8, mask bool, background BGR uint8).
    texture: 0 = tamamen düz yeşil yaprak, 1 = belirgin damar/desen."""
    rng = np.random.default_rng(seed)
    bg = soil(h, w, rng)
    img = bg.astype(np.float32).copy()
    mask = np.zeros((h, w), np.uint8)
    cx, cy = w / 2 + rng.uniform(-10, 10), h / 2 + rng.uniform(-10, 10)
    n = n_leaves or int(rng.integers(7, 11))
    angles = np.sort(rng.uniform(0, 2 * np.pi, n))
    base_len = min(h, w) * 0.27

    leaf_noise = _noise((h, w), rng, 3.0)
    fine = _noise((h, w), rng, 0.8)

    for i, a in enumerate(angles):
        L = base_len * rng.uniform(0.6, 1.0)
        W = L * rng.uniform(0.35, 0.5)
        # yaprak sapı + yaprak ayası (elips)
        ex = cx + np.cos(a) * L * 0.62
        ey = cy + np.sin(a) * L * 0.62
        lm = np.zeros((h, w), np.uint8)
        cv2.ellipse(lm, (int(ex), int(ey)), (int(L * 0.45), int(W / 2)),
                    np.degrees(a), 0, 360, 255, -1)
        cv2.line(lm, (int(cx), int(cy)), (int(ex), int(ey)), 255, max(2, int(W * 0.12)))
        lmb = lm > 0

        g = np.array([40, 140 + rng.uniform(-15, 15), 60 + rng.uniform(-10, 10)], np.float32)
        col = g[None, None, :] * (1 + 0.06 * texture * leaf_noise[..., None]
                                  + 0.03 * texture * fine[..., None])
        # orta damar ve yan damarlar
        vein = np.zeros((h, w), np.uint8)
        x0, y0 = int(cx), int(cy)
        x1, y1 = int(cx + np.cos(a) * L * 1.05), int(cy + np.sin(a) * L * 1.05)
        cv2.line(vein, (x0, y0), (x1, y1), 255, 2)
        for t in np.linspace(0.4, 0.9, 4):
            px, py = cx + np.cos(a) * L * t, cy + np.sin(a) * L * t
            for sgn in (-1, 1):
                b = a + sgn * 0.8
                cv2.line(vein, (int(px), int(py)),
                         (int(px + np.cos(b) * W * 0.4), int(py + np.sin(b) * W * 0.4)), 255, 1)
        vein = cv2.GaussianBlur(vein.astype(np.float32) / 255, (0, 0), 0.8)
        col = col * (1 + 0.35 * texture * vein[..., None])
        # alttaki yaprağın üstüne çiz (sonraki yapraklar örtüşür -> Tip-1 hatası)
        # hafif gölge: yaprak kenarına doğru koyulaşma
        dist = cv2.distanceTransform(lm, cv2.DIST_L2, 5)
        shade = np.clip(dist / (W * 0.25 + 1e-6), 0, 1) * 0.25 + 0.75
        col = col * shade[..., None]
        img[lmb] = col[lmb]
        mask |= lm

    img = cv2.GaussianBlur(img, (0, 0), 0.6)
    return np.clip(img, 0, 255).astype(np.uint8), mask > 0, bg
