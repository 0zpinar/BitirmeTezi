"""Optik akış yöntemleri ve güvenilirlik haritası (M02).

Sorumlu: Ahmet Eren Aktaş
Hafta 2: Farnebäck, TV-L1, ileri-geri güvenilirlik haritası.
Hafta 3: ışığa dayanıklı ön işleme, parlama giderme (Tip-4), kaba-ince hesap
         (maske tabanlı afin hizalama + artık akış, Tip-3).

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


def remove_glare(img, v_thr=230, s_thr=60):
    """Tip-4: ıslak yapraktaki parlamayı bulup çevresinden doldurur.
    Parlama = çok parlak (V yüksek) ve rengi solmuş (S düşük) pikseller."""
    if img.ndim != 3:
        return img
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    g = ((hsv[..., 2] >= v_thr) & (hsv[..., 1] <= s_thr)).astype(np.uint8)
    if not g.any():
        return img
    g = cv2.dilate(g, np.ones((5, 5), np.uint8))
    return cv2.inpaint(img, g, 5, cv2.INPAINT_TELEA)


def preprocess(img, mode="gray", sigma=12.0, deglare=False):
    """Akıştan önce görüntü hazırlığı.

    gray : düz gri seviye (varsayılan, eski davranış)
    norm : yerel kontrast normalizasyonu  (I - ort) / std, ortalama ve std
           sigma pikselik Gauss pencerede. Yumuşak gölge ve parlaklık farkını
           siler, sadece yaprak deseni kalır. ADR-01'deki ışık sorunu için.
    clahe: uyarlamalı histogram eşitleme.
    deglare: önce parlama giderilir (remove_glare).
    Çıktı her zaman tek kanallı uint8 (Farnebäck 8 bit istiyor).
    """
    if deglare:
        img = remove_glare(img)
    g = to_gray(img)
    if mode == "gray":
        return g
    if mode == "clahe":
        return cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(g)
    if mode == "norm":
        f = g.astype(np.float32)
        mu = cv2.GaussianBlur(f, (0, 0), sigma)
        var = cv2.GaussianBlur(f * f, (0, 0), sigma) - mu * mu
        z = (f - mu) / np.sqrt(np.maximum(var, 4.0))
        return np.clip(z * 42.5 + 127.5, 0, 255).astype(np.uint8)  # ±3σ -> 0..255
    raise ValueError(f"bilinmeyen ön işleme: {mode}")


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

TVL1_RESIDUAL = dict(nscales=3, warps=2, outerIterations=3, innnerIterations=15)


def compute_flow(f1, f2, method="farneback", prep="gray", deglare=False, **kw):
    if method not in METHODS:
        raise ValueError(f"bilinmeyen yöntem: {method} (seçenekler: {list(METHODS)})")
    g1, g2 = preprocess(f1, prep, deglare=deglare), preprocess(f2, prep, deglare=deglare)
    return METHODS[method](g1, g2, **kw).astype(np.float32)


def timed_flow(f1, f2, method="farneback", prep="gray", **kw):
    t0 = time.perf_counter()
    fl = compute_flow(f1, f2, method, prep=prep, **kw)
    return fl, time.perf_counter() - t0


def forward_backward_reliability(f1, f2, method="farneback", tol_abs=0.5,
                                 tol_rel=0.05, prep="gray", **kw):
    """İleri-geri tutarlılık kontrolü.

    İleri akış F (1->2) ve geri akış B (2->1) hesaplanır. Güvenilir bir noktada
    x -> x+F(x) -> x+F(x)+B(x+F(x)) ≈ x olmalıdır. Hata eşikten büyükse nokta
    "güvenilmez" işaretlenir (yaprak örtüşmesi, parlama vb.).

    Döner: (ileri_akış, güvenilir_mi[HxW bool], fb_hatası[HxW])
    """
    F = compute_flow(f1, f2, method, prep=prep, **kw)
    B = compute_flow(f2, f1, method, prep=prep, **kw)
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


# ---------------------------------------------------------------------------
# Kaba-ince hesap: önce global hizalama, sonra kalan küçük hareket (Tip-3)
# ---------------------------------------------------------------------------
def estimate_affine_from_masks(mask1, mask2, iters=200):
    """İki karenin yaprak maskesinden 2x3 afin dönüşüm A kestirir (kare1 -> kare2).

    Toprak sabit kaldığı için gri görüntüyle hizalama kimliğe (A=I) takılır; bu
    yüzden ECC, yumuşatılmış maskeler üzerinde çalıştırılır. Bitki büyümesinin
    kaba kısmı (ölçek + dönme + öteleme) burada yakalanır.
    """
    a = cv2.GaussianBlur(mask1.astype(np.float32), (0, 0), 4)
    b = cv2.GaussianBlur(mask2.astype(np.float32), (0, 0), 4)
    W = np.eye(2, 3, dtype=np.float32)  # ECC: a(x) ≈ b(W x)
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, iters, 1e-6)
    try:
        _, W = cv2.findTransformECC(a, b, W, cv2.MOTION_AFFINE, crit, None, 5)
    except cv2.error:
        return np.eye(2, 3, dtype=np.float32), False
    return W, True


def compute_flow_prealigned(f1, f2, mask1, mask2, method="farneback", prep="gray", **kw):
    """Kaba-ince akış: F(x) = A·(x + r(x)) − x.

    1) A: maskelerden afin hizalama (büyük, düzgün hareket).
    2) g2(x) = f2(A·x): kare2 kare1 koordinatlarına çekilir.
    3) r: f1 ile g2 arasındaki küçük artık akış (Farnebäck / TV-L1).
    """
    if method == "tvl1":
        # Hizalamadan sonra kalan hareket küçük: az katman/iterasyon yeterli,
        # doğruluk aynı kalırken ~5 kat hızlı. 3 katman, M01 maskesi IoU≈0,90 iken
        # de sağlam kalmak için seçildi (2 katman kusurlu maskede bozuluyor).
        kw = {**TVL1_RESIDUAL, **kw}
    W, ok = estimate_affine_from_masks(mask1, mask2)
    h, w = mask1.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ax = W[0, 0] * xx + W[0, 1] * yy + W[0, 2]
    ay = W[1, 0] * xx + W[1, 1] * yy + W[1, 2]
    g2 = cv2.remap(f2, ax, ay, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    r = compute_flow(f1, g2, method, prep=prep, **kw)
    px, py = xx + r[..., 0], yy + r[..., 1]
    Fx = W[0, 0] * px + W[0, 1] * py + W[0, 2] - xx
    Fy = W[1, 0] * px + W[1, 1] * py + W[1, 2] - yy
    return np.stack([Fx, Fy], -1).astype(np.float32)
