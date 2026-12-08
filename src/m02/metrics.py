"""Değerlendirme ölçütleri (M02, Hafta 2).

Sorumlu: Ahmet Eren Aktaş


- EPE (ortalama kayma hatası): F02 hedefi ≤ 1,25 piksel.
- Kenar / iç bölge EPE oranı: R01 riskinin erken göstergesi (iç ≥ 3× kenar ise risk).
- Ölçek uydurma: akıştan tek bir büyüme oranı çıkaran HIZLI TEŞHİS aracı.
  (Asıl büyüme hızı hesabı Sinan'ın M03 modülündedir; bu sadece M02 akışının
  büyümeyi taşıyıp taşımadığını görmek için.)
"""
from __future__ import annotations

import cv2
import numpy as np


def eval_mask(mask1, erode_px=2):
    """ADR-01: maske kenarı 2 piksel daraltılarak değerlendirilir."""
    k = 2 * erode_px + 1
    return cv2.erode(mask1.astype(np.uint8), np.ones((k, k), np.uint8)).astype(bool)


def epe_map(flow, flow_gt):
    return np.linalg.norm(flow - flow_gt, axis=-1)


def border_interior_masks(mask, band_px=8):
    m = mask.astype(np.uint8)
    inner = cv2.erode(m, np.ones((2 * band_px + 1,) * 2, np.uint8)).astype(bool)
    border = mask & ~inner
    return border, inner


def fit_scale(flow, mask, center=None):
    """flow ≈ (s-1)·(x-c) + t modelini en küçük kareler ile uydurur; s'yi döndürür.
    t (öteleme) da modelde olduğu için kamera titremesi ölçeği bozmaz."""
    ys, xs = np.nonzero(mask)
    if center is None:
        cx, cy = xs.mean(), ys.mean()
    else:
        cx, cy = center
    rx, ry = xs - cx, ys - cy
    u, v = flow[ys, xs, 0], flow[ys, xs, 1]
    # bilinmeyenler: k=(s-1), tx, ty
    A = np.zeros((2 * len(xs), 3))
    A[0::2, 0], A[0::2, 1] = rx, 1
    A[1::2, 0], A[1::2, 2] = ry, 1
    b = np.empty(2 * len(xs))
    b[0::2], b[1::2] = u, v
    sol, *_ = np.linalg.lstsq(A, b, rcond=None)
    return 1.0 + sol[0]


def evaluate(flow, pair, reliable=None):
    m = eval_mask(pair.mask1)
    if reliable is not None:
        m_rel = m & reliable
    else:
        m_rel = m
    e = epe_map(flow, pair.flow_gt)
    border, inner = border_interior_masks(m)
    # Gerçek ölçek, gerçek akışa aynı model uydurularak bulunur (dönme ve
    # düzgün olmayan büyümede de adil karşılaştırma için).
    s_true = fit_scale(pair.flow_gt, m)
    s_est = fit_scale(flow, m_rel if m_rel.sum() > 50 else m)
    out = {
        "epe": float(e[m].mean()),
        "epe_border": float(e[border].mean()) if border.any() else np.nan,
        "epe_interior": float(e[inner].mean()) if inner.any() else np.nan,
        "scale_true": float(s_true),
        "scale_est": float(s_est),
        # büyüme hatası: (ölçülen büyüme - gerçek büyüme) / gerçek büyüme
        "growth_err_pct": float(100 * abs((s_est - 1) - (s_true - 1)) / max(s_true - 1, 1e-9)),
    }
    out["interior_border_ratio"] = out["epe_interior"] / max(out["epe_border"], 1e-9)
    if reliable is not None:
        out["reliable_frac"] = float(reliable[m].mean())
        out["epe_reliable"] = float(e[m_rel].mean()) if m_rel.any() else np.nan
    return out


# ---------------------------------------------------------------------------
# Hafta 6: büyüme (diverjans) hatası ve güvenilirlik haritasının kalitesi
# ---------------------------------------------------------------------------
def divergence_error(flow, pair, smooth_sigma=2.0, erode_px=4):
    """Akıştan hesaplanan diverjansın gerçek diverjansa göre bağıl hatası (%).

    Diverjans M03 ile aynı formülle (np.gradient) ve M03 gibi Gauss yumuşatmalı
    akıştan hesaplanır. Bağıl hata = ort|div_ölçülen − div_gerçek| / ort|div_gerçek|
    (yaprak içinde, kenardan erode_px uzakta).
    """
    f = np.asarray(flow, np.float32)
    if smooth_sigma > 0:
        f = np.stack([cv2.GaussianBlur(f[..., i], (0, 0), smooth_sigma) for i in range(2)], -1)
    div = np.gradient(f[..., 0], axis=1) + np.gradient(f[..., 1], axis=0)
    # Gerçek diverjansın tanımlı olduğu bölge (örtücü yaprak gibi NaN alanlar dahil değil)
    # kenarlarından da erode_px uzak tutulur: sınırda sayısal türev iki hareketi karıştırır.
    m = eval_mask(pair.mask1 & np.isfinite(pair.div_gt), erode_px)
    if not m.any():
        return float("nan")
    gt = pair.div_gt[m]
    return float(100 * np.abs(div[m] - gt).mean() / max(np.abs(gt).mean(), 1e-9))


def mean_divergence_error(flow, pair, smooth_sigma=2.0, erode_px=4):
    """Yaprak geneli ORTALAMA büyüme hızının bağıl hatası (%).

    M03'ün raporladığı tek sayı (ortalama büyüme hızı) bu ortalamadan gelir; piksel
    piksel diverjans gürültülü olsa bile ortalama doğru olabilir.
    """
    f = np.asarray(flow, np.float32)
    if smooth_sigma > 0:
        f = np.stack([cv2.GaussianBlur(f[..., i], (0, 0), smooth_sigma) for i in range(2)], -1)
    div = np.gradient(f[..., 0], axis=1) + np.gradient(f[..., 1], axis=0)
    m = eval_mask(pair.mask1 & np.isfinite(pair.div_gt), erode_px)
    if not m.any():
        return float("nan")
    gt = float(pair.div_gt[m].mean())
    return float(100 * abs(float(div[m].mean()) - gt) / max(abs(gt), 1e-9))


def sparsification(epe, score, fracs=np.linspace(0, 0.9, 10)):
    """Seyreltme eğrisi: en düşük güvenli %k nokta atılınca kalan ortalama EPE.

    score yüksek = güvenilir. Aynı eğri gerçek hataya göre (kehanet / oracle) de
    çizilir; iki eğri arasındaki alan (AUSE) ne kadar küçükse güvenilirlik
    haritası hatalı noktaları o kadar doğru sıralıyor demektir.
    Döner: (fracs, eğri, kehanet_eğrisi, AUSE)
    """
    epe = np.asarray(epe, np.float64).ravel()
    score = np.asarray(score, np.float64).ravel()
    n = epe.size
    # Eşit güvenli noktalarda sıra rastgele olmasın: eşitlikte EPE'yi bilmeden bozmak için
    # kararlı sıralama + sabit tohumlu küçük titreşim.
    jitter = np.random.default_rng(0).uniform(0, 1e-9, n)
    order_conf = np.argsort(score + jitter, kind="stable")     # en güvensiz önce
    order_orc = np.argsort(-epe, kind="stable")                  # en hatalı önce
    curve, oracle = [], []
    for f in fracs:
        k = int(round(f * n))
        curve.append(epe[order_conf[k:]].mean())
        oracle.append(epe[order_orc[k:]].mean())
    curve, oracle = np.array(curve), np.array(oracle)
    gap = curve - oracle
    fr = np.asarray(fracs, np.float64)
    ause = float(((gap[1:] + gap[:-1]) / 2 * np.diff(fr)).sum() / (fr[-1] - fr[0]))
    return np.asarray(fracs), curve, oracle, ause


def reliability_quality(flow, confidence, pair, occluded=None, thr=0.5):
    """Güvenilirlik haritasının ne kadar işe yaradığını ölçer (yaprak içinde, 2 px erozyon).

    reliable = confidence >= thr (M03'ün min_confidence kuralı).
    Döner: reliable_frac, epe_reliable, epe_unreliable, ause,
           (örtüşme verilirse) occ_recall: kapanan noktaların güvenilmez bulunma oranı,
           false_alarm: kapanmayan noktaların yanlışlıkla güvenilmez bulunma oranı.
    """
    m = eval_mask(pair.mask1)
    e = epe_map(flow, pair.flow_gt)
    conf = np.asarray(confidence, np.float32)
    rel = conf >= thr
    out = {
        "reliable_frac": float(rel[m].mean()),
        "epe_all": float(e[m].mean()),
        "epe_reliable": float(e[m & rel].mean()) if (m & rel).any() else float("nan"),
        "epe_unreliable": float(e[m & ~rel].mean()) if (m & ~rel).any() else float("nan"),
        "ause": sparsification(e[m], conf[m])[3],
    }
    if occluded is not None:
        occ = occluded & m
        vis = m & ~occluded
        out["occ_recall"] = float((~rel[occ]).mean()) if occ.any() else float("nan")
        out["false_alarm"] = float((~rel[vis]).mean()) if vis.any() else float("nan")
    return out
