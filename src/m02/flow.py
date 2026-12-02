"""Optik akış yöntemleri ve güvenilirlik haritası (M02, Hafta 2).

Sorumlu: Ahmet Eren Aktaş
Hepsi aynı arayüzü kullanır: compute_flow(f1, f2, method, **params) -> HxWx2 float32
Kayma yönü kare1 -> kare2 (u: yatay, v: dikey, piksel).
"""
from __future__ import annotations

import time

import cv2
import numpy as np

# Geliştirme kümesinde (bitki seed 100-102) taranarak seçildi; test kümesine bakılmadı.
# Büyük pencere (≥21) yaprak kenarında toprakla karışıp büyümeyi küçük gösteriyor.
FARNEBACK_DEFAULTS = dict(pyr_scale=0.5, levels=3, winsize=7, iterations=3,
                          poly_n=5, poly_sigma=1.1, flags=0)

TVL1_DEFAULTS = dict(tau=0.25, lambda_=0.5, theta=0.3, nscales=5, warps=5,
                     epsilon=0.01, innnerIterations=30, outerIterations=10,
                     scaleStep=0.8, gamma=0.0, medianFiltering=5)


def to_gray(img):
    if img.ndim == 3:
        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return img


def farneback(f1, f2, **kw):
    p = {**FARNEBACK_DEFAULTS, **kw}
    return cv2.calcOpticalFlowFarneback(to_gray(f1), to_gray(f2), None, **p)


_tvl1_cache: dict = {}


def tvl1(f1, f2, **kw):
    p = {**TVL1_DEFAULTS, **kw}
    key = tuple(sorted(p.items()))
    if key not in _tvl1_cache:
        _tvl1_cache[key] = cv2.optflow.DualTVL1OpticalFlow_create(
            tau=p["tau"], lambda_=p["lambda_"], theta=p["theta"],
            nscales=p["nscales"], warps=p["warps"], epsilon=p["epsilon"],
            innnerIterations=p["innnerIterations"],
            outerIterations=p["outerIterations"], scaleStep=p["scaleStep"],
            gamma=p["gamma"], medianFiltering=p["medianFiltering"])
    return _tvl1_cache[key].calc(to_gray(f1), to_gray(f2), None)


METHODS = {"farneback": farneback, "tvl1": tvl1}


def compute_flow(f1, f2, method="farneback", **kw):
    if method not in METHODS:
        raise ValueError(f"bilinmeyen yöntem: {method} (seçenekler: {list(METHODS)})")
    return METHODS[method](f1, f2, **kw).astype(np.float32)


def timed_flow(f1, f2, method="farneback", **kw):
    t0 = time.perf_counter()
    fl = compute_flow(f1, f2, method, **kw)
    return fl, time.perf_counter() - t0


def forward_backward_reliability(f1, f2, method="farneback", tol_abs=0.5,
                                 tol_rel=0.05, **kw):
    """İleri-geri tutarlılık kontrolü.

    İleri akış F (1->2) ve geri akış B (2->1) hesaplanır. Güvenilir bir noktada
    x -> x+F(x) -> x+F(x)+B(x+F(x)) ≈ x olmalıdır. Hata eşikten büyükse nokta
    "güvenilmez" işaretlenir (yaprak örtüşmesi, parlama vb.).

    Döner: (ileri_akış, güvenilir_mi[HxW bool], fb_hatası[HxW])
    """
    F = compute_flow(f1, f2, method, **kw)
    B = compute_flow(f2, f1, method, **kw)
    h, w = F.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    mx, my = xx + F[..., 0], yy + F[..., 1]
    Bw = np.stack([cv2.remap(B[..., i], mx, my, cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_REPLICATE) for i in range(2)], -1)
    err = np.linalg.norm(F + Bw, axis=-1)
    mag2 = (F ** 2).sum(-1) + (Bw ** 2).sum(-1)
    reliable = err < (tol_abs + tol_rel * np.sqrt(mag2))
    outside = (mx < 0) | (mx > w - 1) | (my < 0) | (my > h - 1)
    reliable &= ~outside
    return F, reliable, err
