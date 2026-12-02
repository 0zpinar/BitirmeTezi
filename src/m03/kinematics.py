"""M03 kinematik türev operatörleri: diverjans (büyüme) ve curl (dönme).

Sorumlu: Sinan Kabak
"""

from __future__ import annotations

import numpy as np


def _split_flow(flow_px: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """HxWx2 ok haritasını u (yatay kayma) ve v (dikey kayma) tablolarına ayırır."""
    flow = np.asarray(flow_px, dtype=np.float64)
    if flow.ndim != 3 or flow.shape[2] != 2:
        raise ValueError(f"flow_px HxWx2 olmalı, gelen boyut: {flow.shape}")
    return flow[..., 0], flow[..., 1]


def compute_divergence(flow_px: np.ndarray, dt_hours: float = 1.0) -> np.ndarray:
    """Büyüme hızı haritası: div = du/dx + dv/dy  [saat^-1].

    Pozitif: yaprak genişliyor. Sıfır: sadece kayma veya dönme. Negatif: küçülme/sarkma.
    """
    if dt_hours <= 0:
        raise ValueError("dt_hours pozitif olmalı")
    u, v = _split_flow(flow_px)
    du_dx = np.gradient(u, axis=1)   # u'nun sağa doğru değişimi
    dv_dy = np.gradient(v, axis=0)   # v'nin aşağı doğru değişimi
    return ((du_dx + dv_dy) / dt_hours).astype(np.float32)


def compute_curl(flow_px: np.ndarray, dt_hours: float = 1.0) -> np.ndarray:
    """Dönme haritası: curl = dv/dx - du/dy  [saat^-1].

    Sıfır: dönme yok. Pozitif veya negatif: yaprak bir yöne ya da diğer yöne dönüyor.
    """
    if dt_hours <= 0:
        raise ValueError("dt_hours pozitif olmalı")
    u, v = _split_flow(flow_px)
    dv_dx = np.gradient(v, axis=1)   # v'nin sağa doğru değişimi
    du_dy = np.gradient(u, axis=0)   # u'nun aşağı doğru değişimi
    return ((dv_dx - du_dy) / dt_hours).astype(np.float32)