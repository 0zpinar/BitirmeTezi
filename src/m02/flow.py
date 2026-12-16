"""Optik akış yöntemleri ve güvenilirlik haritası (M02).

Sorumlu: Ahmet Eren Aktaş
Hafta 2: Farnebäck, TV-L1, ileri-geri güvenilirlik haritası.
Hafta 3: ışığa dayanıklı ön işleme, parlama giderme (Tip-4), kaba-ince hesap
         (maske tabanlı afin hizalama + artık akış, Tip-3).
Hafta 5: tek giriş noktası measure_motion, ADR-02 kare aralığı seçimi
         (select_frame_step), ileri-geri kontrolün tek fonksiyonda toplanması
         (fb_consistency; engines.py de bunu kullanır).
Hafta 6: sürekli güven haritası ve hareket sınırı testi (reliability_map).
Hafta 7: kaba-ince akışta toprak takası (bg_swap): yaprak kenarında büyümenin eksik ölçülmesini giderir.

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


def fb_consistency(F, B, tol_abs=0.5, tol_rel=0.05):
    """İleri-geri tutarlılık testi (ortak çekirdek).

    F: ileri akış (1->2), B: geri akış (2->1), ikisi de HxWx2.
    Güvenilir bir noktada x -> x+F(x) -> x+F(x)+B(x+F(x)) ≈ x olmalıdır.
    Eşik hareketle birlikte büyür: tol_abs + tol_rel·sqrt(|F|² + |B_w|²).
    Kare dışına çıkan noktalar da güvenilmezdir.

    Döner: (güvenilir_mi[HxW bool], fb_hatası[HxW float32], eşik[HxW float32])
    """
    h, w = F.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    mx, my = xx + F[..., 0], yy + F[..., 1]
    Bw = np.stack([cv2.remap(B[..., i], mx, my, cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_REPLICATE) for i in range(2)], -1)
    err = np.linalg.norm(F + Bw, axis=-1).astype(np.float32)
    thr = (tol_abs + tol_rel * np.sqrt((F ** 2).sum(-1) + (Bw ** 2).sum(-1))).astype(np.float32)
    inside = (mx >= 0) & (mx <= w - 1) & (my >= 0) & (my <= h - 1)
    reliable = (err < thr) & inside
    return reliable, err, thr


def motion_boundary(F, a=0.01, b=0.002):
    """Hareket sınırı testi (Sundaram vd. 2010): akış komşulukta sert değişiyorsa
    (|∇u|² + |∇v|² > a·|F|² + b) nokta iki farklı hareketin sınırındadır; örtüşen
    yaprak kenarında akış orada bulanıklaşır. Döner: HxW bool (True = sınır)."""
    gu = np.gradient(F[..., 0])
    gv = np.gradient(F[..., 1])
    g2 = gu[0] ** 2 + gu[1] ** 2 + gv[0] ** 2 + gv[1] ** 2
    return g2 > a * (F ** 2).sum(-1) + b


def reliability_map(F, B, tol_abs=0.5, tol_rel=0.05, mode="binary", boundary=False):
    """Güvenilirlik haritası C(x,y) ∈ [0, 1] (Hafta 6).

    mode="binary": C = 1 (ileri-geri tutarlı) / 0 (tutarsız) — Hafta 2–5 davranışı.
    mode="soft"  : C = 2^(−(hata/eşik)²). Hata = eşik iken C = 0,5 olduğundan
                   M03'ün "C ≥ 0,5 güvenilir" kuralı ikili haritayla AYNI noktaları
                   seçer; fark, M03'ün ağırlıklı (WLS) hesabında az tutarlı noktaların
                   daha az ağırlık almasıdır.
    boundary=True: hareket sınırındaki noktalar (motion_boundary) ayrıca 0 yapılır.
    """
    rel, err, thr = fb_consistency(F, B, tol_abs, tol_rel)
    if mode == "binary":
        C = rel.astype(np.float32)
    elif mode == "soft":
        C = np.exp2(-(err / np.maximum(thr, 1e-6)) ** 2).astype(np.float32)
        C[~rel & (err < thr)] = 0.0   # eşik içinde ama kare dışına çıkan noktalar
    else:
        raise ValueError(f"bilinmeyen güven modu: {mode}")
    if boundary:
        C[motion_boundary(F)] = 0.0
    return C


def forward_backward_reliability(f1, f2, method="farneback", tol_abs=0.5,
                                 tol_rel=0.05, prep="gray", **kw):
    """İleri-geri tutarlılık kontrolü (Hafta 2 arayüzü, fb_consistency kullanır).

    Hata eşikten büyükse nokta "güvenilmez" işaretlenir (yaprak örtüşmesi,
    parlama vb.). Döner: (ileri_akış, güvenilir_mi[HxW bool], fb_hatası[HxW])
    """
    F = compute_flow(f1, f2, method, prep=prep, **kw)
    B = compute_flow(f2, f1, method, prep=prep, **kw)
    reliable, err, _ = fb_consistency(F, B, tol_abs, tol_rel)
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


def compute_flow_prealigned(f1, f2, mask1, mask2, method="farneback", prep="gray",
                            bg_swap=False, swap_feather=3.0, swap_margin=2, **kw):
    """Kaba-ince akış: F(x) = A·(x + r(x)) − x.

    1) A: maskelerden afin hizalama (büyük, düzgün hareket).
    2) g2(x) = f2(A·x): kare2 kare1 koordinatlarına çekilir.
    3) r: f1 ile g2 arasındaki küçük artık akış (Farnebäck / TV-L1).

    bg_swap (Hafta 7): g2'de toprak da A ile çekildiği için, gerçekte durağan olan toprak
    artık akışta ters yönde (büzülüyormuş gibi) hareket eder; düzenlileştirme bu sahte
    hareketi yaprak kenarına taşır ve büyüme (diverjans) eksik ölçülür. bg_swap=True iken
    iki karede de bitki olmayan yerlere (swap_margin px güvenlik payıyla, swap_feather
    yumuşak geçişle) g2'de kare1'in kendi toprağı konur; ışık değişimi olmasın diye bu toprak
    önce kare2'nin ışığına uydurulur (_match_lighting). Toprağın artık hareketi böylece 0
    olur ve yaprak kenarı kirlenmez. Ayrıntı: docs/Hafta7_M02_Toprak_Takasi_AhmetEren.md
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
    if bg_swap:
        soil1 = _match_lighting(f1, f2, mask1, mask2)
        g2 = _swap_background(soil1, g2, mask1, mask2, ax, ay, swap_feather, swap_margin)
    r = compute_flow(f1, g2, method, prep=prep, **kw)
    px, py = xx + r[..., 0], yy + r[..., 1]
    Fx = W[0, 0] * px + W[0, 1] * py + W[0, 2] - xx
    Fy = W[1, 0] * px + W[1, 1] * py + W[1, 2] - yy
    return np.stack([Fx, Fy], -1).astype(np.float32)


def _match_lighting(f1, f2, mask1, mask2, sigma=15.0):
    """Kare1'in toprağını kare2'nin ışığına uydurur: toprakta (iki karede de bitki olmayan
    yer) yerel parlaklık oranı G = ort(f2) / ort(f1) bulunur (maskeli Gauss ortalaması) ve
    kare1 bu oranla çarpılır. Genel ışık değişimi ve yumuşak gölge böylece taşınır."""
    soil = ((np.asarray(mask1) == 0) & (np.asarray(mask2) == 0)).astype(np.float32)
    a = f1.astype(np.float32)
    b = f2.astype(np.float32)
    w = cv2.GaussianBlur(soil, (0, 0), sigma) + 1e-6
    if a.ndim == 3:
        w3 = w[..., None]
        s3 = soil[..., None]
    else:
        w3, s3 = w, soil
    mb = cv2.GaussianBlur(b * s3, (0, 0), sigma) / w3
    ma = cv2.GaussianBlur(a * s3, (0, 0), sigma) / w3
    gain = np.clip((mb + 1.0) / (ma + 1.0), 0.2, 5.0)
    return np.clip(a * gain + 0.5, 0, 255).astype(f1.dtype)


def _swap_background(src, g2, mask1, mask2, ax, ay, feather=3.0, margin=0):
    """g2'de (kare1 koordinatlarına çekilmiş kare2) iki karede de bitki olmayan yere src'yi
    (ışığı uydurulmuş kare1) yumuşak geçişle koyar."""
    m2w = cv2.remap(np.asarray(mask2, np.float32), ax, ay, cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    plant = np.maximum(m2w, np.asarray(mask1, np.float32))
    if margin > 0:   # M01 maskesi kusurluysa yaprak kenarını korumak için güvenlik payı
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * margin + 1, 2 * margin + 1))
        plant = cv2.dilate(plant, k)
    if feather > 0:
        plant = cv2.GaussianBlur(plant, (0, 0), feather)
    a = np.clip(plant, 0.0, 1.0)
    if g2.ndim == 3:
        a = a[..., None]
    out = a * g2.astype(np.float32) + (1.0 - a) * src.astype(np.float32)
    return np.clip(out + 0.5, 0, 255).astype(g2.dtype) if g2.dtype == np.uint8 else out.astype(g2.dtype)


# ---------------------------------------------------------------------------
# ADR-02: hareket 1–4 piksel aralığına düşecek şekilde kare aralığı seçimi
# ---------------------------------------------------------------------------
def leaf_motion_px(f1, f2, mask, q=90):
    """Yaprak üzerindeki kaymanın q. yüzdeliği (hızlı Farnebäck ile)."""
    fl = compute_flow(f1, f2, "farneback")
    mag = np.linalg.norm(fl, axis=-1)[mask]
    return float(np.percentile(mag, q)) if mag.size else 0.0


def select_frame_step(frames, masks, lo=1.0, hi=4.0, max_step=12, start=0):
    """start karesinden itibaren, yapraktaki hareketin (90. yüzdelik) [lo, hi]
    aralığına düştüğü EN BÜYÜK adımı döndürür.

    - Hareket k=1'de bile hi'yi aşıyorsa 1 döner (yapraklar hızlı salınıyor;
      ADR-02: ardışık karelere geri dönülür, büyük hareketi kaba-ince akış çözer).
    - Hiçbir adımda lo'ya ulaşılamazsa en büyük adım döner (büyüme çok yavaş).
    Döner: (adım, {adım: hareket_px})
    """
    motions = {}
    best = None
    for k in range(1, min(max_step, len(frames) - 1 - start) + 1):
        m = leaf_motion_px(frames[start], frames[start + k], masks[start])
        motions[k] = m
        if m > hi:
            break
        if m >= lo:
            best = k
    if best is None:
        best = 1 if motions and motions[1] > hi else max(motions, default=1)
    return best, motions


# ---------------------------------------------------------------------------
# M02 ana giriş noktası (M01 -> M02 -> M03 hattı; ekip sözleşmesi için engines.py)
# ---------------------------------------------------------------------------
RECOMMENDED = dict(method="tvl1", prep="norm", deglare=True, prealign=True, bg_swap=True)


def measure_motion(f1, f2, mask1, mask2, method="tvl1", prep="norm", deglare=True,
                   prealign=True, reliability=True, tol_abs=0.5, tol_rel=0.05, **kw):
    """M02'nin dışarıya açılan tek fonksiyonu (sözleşmesiz, numpy girdili).

    Girdi : f1, f2 HxWx3 uint8 (M01'den ışığı dengelenmiş kareler),
            mask1, mask2 HxW bool (M01 yaprak maskeleri).
    Çıktı : dict(flow=HxWx2 float32, reliable=HxW bool, fb_error=HxW float32,
                 reliable_frac=float, low_confidence=bool, seconds=float)
    low_confidence: yaprak üzerinde güvenilir nokta < %50 (rapor M03 kuralı).
    """
    t0 = time.perf_counter()
    mask1, mask2 = np.asarray(mask1, bool), np.asarray(mask2, bool)

    def one(a, b, ma, mb):
        if prealign:
            return compute_flow_prealigned(a, b, ma, mb, method, prep=prep, deglare=deglare, **kw)
        plain = {k: v for k, v in kw.items() if not k.startswith(("bg_swap", "swap_"))}
        return compute_flow(a, b, method, prep=prep, deglare=deglare, **plain)

    F = one(f1, f2, mask1, mask2)
    out = dict(flow=F)
    if reliability:
        B = one(f2, f1, mask2, mask1)
        rel, err, _ = fb_consistency(F, B, tol_abs, tol_rel)
        frac = float(rel[mask1].mean()) if mask1.any() else 0.0
        out.update(reliable=rel, fb_error=err, reliable_frac=frac, low_confidence=frac < 0.5)
    out["seconds"] = time.perf_counter() - t0
    return out
