"""M03 kinematik türev operatörleri: diverjans (büyüme) ve curl (dönme).

Sorumlu: Sinan Kabak
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter


def _split_flow(flow_px: np.ndarray, sigma: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """HxWx2 ok haritasını u (yatay kayma) ve v (dikey kayma) tablolarına ayırır.

    sigma > 0 ise türevden önce u ve v'yi Gauss filtresiyle yumuşatır (Rapor Bölüm 3.1, ADR-04).
    """
    flow = np.asarray(flow_px, dtype=np.float64)
    if flow.ndim != 3 or flow.shape[2] != 2:
        raise ValueError(f"flow_px HxWx2 olmalı, gelen boyut: {flow.shape}")
    if sigma < 0:
        raise ValueError("sigma negatif olamaz")
    u, v = flow[..., 0], flow[..., 1]
    if sigma > 0:
        u = gaussian_filter(u, sigma, mode="nearest")
        v = gaussian_filter(v, sigma, mode="nearest")
    return u, v


def compute_divergence(flow_px: np.ndarray, dt_hours: float = 1.0, sigma: float = 0.0) -> np.ndarray:
    """Büyüme hızı haritası: div = du/dx + dv/dy  [saat^-1].

    Pozitif: yaprak genişliyor. Sıfır: sadece kayma veya dönme. Negatif: küçülme/sarkma.
    sigma: türevden önce yumuşatma miktarı (piksel). 0 = yumuşatma yok.
    Yumuşatma deneyine göre önerilen aralık: 2-4 (scripts/m03_yumusatma_deneyi.py).
    """
    if dt_hours <= 0:
        raise ValueError("dt_hours pozitif olmalı")
    u, v = _split_flow(flow_px, sigma)
    du_dx = np.gradient(u, axis=1)   # u'nun sağa doğru değişimi
    dv_dy = np.gradient(v, axis=0)   # v'nin aşağı doğru değişimi
    return ((du_dx + dv_dy) / dt_hours).astype(np.float32)


def compute_curl(flow_px: np.ndarray, dt_hours: float = 1.0, sigma: float = 0.0) -> np.ndarray:
    """Dönme haritası: curl = dv/dx - du/dy  [saat^-1].

    Sıfır: dönme yok. Pozitif veya negatif: yaprak bir yöne ya da diğer yöne dönüyor.
    sigma: türevden önce yumuşatma miktarı (piksel). 0 = yumuşatma yok.
    """
    if dt_hours <= 0:
        raise ValueError("dt_hours pozitif olmalı")
    u, v = _split_flow(flow_px, sigma)
    dv_dx = np.gradient(v, axis=1)   # v'nin sağa doğru değişimi
    du_dy = np.gradient(u, axis=0)   # u'nun aşağı doğru değişimi
    return ((dv_dx - du_dy) / dt_hours).astype(np.float32)



def compute_boundary_flux(flow_px: np.ndarray, mask: np.ndarray, dt_hours: float = 1.0, sigma: float = 0.0) -> float:
    """Green teoreminin sağ tarafı: yaprak sınırından dışarı çıkan net akış [piksel^2 / saat].

    Yaprağın her kenar parçasında, oku dışarı doğru bileşeni kadar sayar (dışarı +, içeri -).
    Kenar parçasındaki ok, içerideki ve dışarıdaki komşu pikselin ortalaması alınarak bulunur.
    Not: Maske görüntünün en kenarına değmemeli (orada dış komşu piksel yok).
    """
    if dt_hours <= 0:
        raise ValueError("dt_hours pozitif olmalı")
    u, v = _split_flow(flow_px, sigma)
    m = np.asarray(mask) > 0
    if m.shape != u.shape:
        raise ValueError(f"mask boyutu {m.shape}, ok haritası boyutu {u.shape} ile uyuşmuyor")

    u_yuz = (u[:, :-1] + u[:, 1:]) / 2      # yan yana iki piksel arasındaki dikey kenardaki yatay ok
    v_yuz = (v[:-1, :] + v[1:, :]) / 2      # alt alta iki piksel arasındaki yatay kenardaki dikey ok

    akis = 0.0
    akis += u_yuz[m[:, :-1] & ~m[:, 1:]].sum()   # içeride, sağ komşusu dışarıda: sağa giden ok dışarı çıkar
    akis -= u_yuz[~m[:, :-1] & m[:, 1:]].sum()   # içeride, sol komşusu dışarıda: sola giden ok dışarı çıkar
    akis += v_yuz[m[:-1, :] & ~m[1:, :]].sum()   # içeride, alt komşusu dışarıda: aşağı giden ok dışarı çıkar
    akis -= v_yuz[~m[:-1, :] & m[1:, :]].sum()   # içeride, üst komşusu dışarıda: yukarı giden ok dışarı çıkar
    return float(akis / dt_hours)


def green_check(flow_px: np.ndarray, mask: np.ndarray, dt_hours: float = 1.0, sigma: float = 0.0) -> dict[str, float]:
    """Green teoremi kontrolü: içerideki toplam büyüme == sınırdan dışarı çıkan akış.

    Dönüş:
        alan_integrali: yaprak içindeki diverjansların toplamı
        sinir_akisi:    yaprak sınırından dışarı çıkan net akış
        uyum:           1 = tam uyum (Rapor hedefi: >= 0,95)
        buyume_hizi_sinirdan: sınır akışı / yaprak alanı (iç kısma hiç bakmadan büyüme hızı, R01 C planı)
    """
    m = np.asarray(mask) > 0
    alan = int(m.sum())
    if alan == 0:
        raise ValueError("mask boş: yaprak pikseli yok")
    alan_integrali = float(compute_divergence(flow_px, dt_hours, sigma)[m].sum())
    sinir_akisi = compute_boundary_flux(flow_px, m, dt_hours, sigma)
    olcek = max(abs(alan_integrali), abs(sinir_akisi), 1e-6 * alan)   # ikisi de ~0 ise bölme hatası olmasın
    uyum = 1.0 - abs(alan_integrali - sinir_akisi) / olcek
    return {
        "alan_integrali": alan_integrali,
        "sinir_akisi": sinir_akisi,
        "uyum": float(uyum),
        "buyume_hizi_sinirdan": sinir_akisi / alan,
    }