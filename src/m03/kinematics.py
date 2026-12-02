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