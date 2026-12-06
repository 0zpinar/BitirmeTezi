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
