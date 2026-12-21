"""M02 optik akış motorlarının ekip arayüzüne (OpticalFlowEngineBase) uyarlanması.

Sorumlu: Ahmet Eren Aktaş

M01Output (normalize kare çifti + ROI maskeleri) alır, M02Output (kayma, hız, güven
haritası) döndürür. Böylece M01 -> M02 -> M03 hattı ve T-VER-01 kabul koşucusu
(verification.m02_harness) bu motorları doğrudan çalıştırabilir.

Motorlar:
  FarnebackEngine : Hafta 2 referans yöntem.
  TVL1Engine      : Hafta 3 önerilen yapılandırma (varsayılan): TV-L1 + yerel kontrast
                    normalizasyonu + parlama giderme + maske tabanlı kaba hizalama.
"""
from __future__ import annotations

import cv2
import numpy as np

from common.contracts import FlowMethod, M01Output, M02Output
from common.errors import ERR_RESOLUTION_MISMATCH, CorruptInputError, PlantKinematicsError
from m02.base import OpticalFlowEngineBase
from m02.flow import compute_flow, compute_flow_prealigned, reliability_map


# Hafta 10 (Q02, beklenmedik girdi): yaprakta bu değerden az parlaklık değişimi varsa (siyah,
# tamamen düz veya bozuk kare) akış anlamsızdır; güven 0 verilir ve M03 "düşük güven" uyarır.
MIN_LEAF_CONTRAST = 2.0 / 255.0


def check_inputs(m01: M01Output) -> None:
    """M02'ye gelen M01 çıktısını denetler; sorun varsa anlaşılır, kodlu hata fırlatır (Q02)."""
    shapes = {name: np.asarray(getattr(m01, name)).shape[:2]
              for name in ("norm_img_t", "norm_img_t1", "mask_t", "mask_t1")}
    if len(set(shapes.values())) != 1:
        raise PlantKinematicsError(
            ERR_RESOLUTION_MISMATCH,
            "M02: kareler ve maskeler aynı boyutta olmalı: "
            + ", ".join(f"{k}={v[1]}x{v[0]}" for k, v in shapes.items()),
            {"plant_id": m01.plant_id})
    for name in ("norm_img_t", "norm_img_t1"):
        if not np.isfinite(np.asarray(getattr(m01, name), np.float32)).all():
            raise CorruptInputError(f"M02: {name} içinde NaN veya Inf değer var.",
                                    {"plant_id": m01.plant_id})


def leaf_contrast(img: np.ndarray, mask: np.ndarray) -> float:
    """Yaprak bölgesindeki parlaklık değişimi (standart sapma, [0, 1] ölçeğinde)."""
    a = np.asarray(img, np.float32)
    g = a.mean(axis=-1) if a.ndim == 3 else a
    m = np.asarray(mask) > 0
    return float(g[m].std()) if m.sum() > 1 else 0.0


def _to_bgr_u8(img: np.ndarray) -> np.ndarray:
    """M01'in float32 [0,1] RGB (veya gri) tensörünü M02'nin beklediği uint8 BGR'ye çevirir."""
    u8 = np.clip(np.asarray(img, dtype=np.float32) * 255.0, 0, 255).astype(np.uint8)
    if u8.ndim == 3 and u8.shape[2] == 3:
        return cv2.cvtColor(u8, cv2.COLOR_RGB2BGR)
    if u8.ndim == 3:
        return u8[..., 0]
    return u8


class _M02EngineBase(OpticalFlowEngineBase):
    method_name: FlowMethod
    _flow_method: str

    def __init__(self, prep: str = "gray", deglare: bool = False, prealign: bool = False,
                 with_confidence: bool = True, tol_abs: float = 0.5, tol_rel: float = 0.05,
                 confidence_mode: str = "binary", boundary_check: bool = False, **flow_kw):
        self.prep = prep
        self.deglare = deglare
        self.prealign = prealign
        self.with_confidence = with_confidence
        self.tol_abs = tol_abs
        self.tol_rel = tol_rel
        self.confidence_mode = confidence_mode
        self.boundary_check = boundary_check
        self.flow_kw = flow_kw

    def _flow(self, a, b, ma, mb):
        if self.prealign:
            return compute_flow_prealigned(a, b, ma, mb, self._flow_method, prep=self.prep,
                                           deglare=self.deglare, **self.flow_kw)
        return compute_flow(a, b, self._flow_method, prep=self.prep, deglare=self.deglare,
                            **self.flow_kw)

    def compute_flow(self, preprocessed: M01Output) -> M02Output:
        check_inputs(preprocessed)
        f1 = _to_bgr_u8(preprocessed.norm_img_t)
        f2 = _to_bgr_u8(preprocessed.norm_img_t1)
        m1 = np.asarray(preprocessed.mask_t) > 0
        m2 = np.asarray(preprocessed.mask_t1) > 0

        F = self._flow(f1, f2, m1, m2)
        h, w = F.shape[:2]

        if self.with_confidence:
            # İleri-geri tutarlılık: x -> x+F(x) -> geri akışla x'e dönülmeli
            B = self._flow(f2, f1, m2, m1)
            confidence = reliability_map(F, B, self.tol_abs, self.tol_rel,
                                         mode=self.confidence_mode, boundary=self.boundary_check)
        else:
            confidence = np.ones((h, w), np.float32)

        # Dokusuz (siyah / düz) kare: akış anlamsız, hiçbir noktaya güvenilmez
        if min(leaf_contrast(preprocessed.norm_img_t, m1),
               leaf_contrast(preprocessed.norm_img_t1, m2)) < MIN_LEAF_CONTRAST:
            confidence = np.zeros((h, w), np.float32)

        # ADR-01: toprak / arka plan pikselleri hareket taşımaz
        F[~m1] = 0.0
        confidence[~m1] = 0.0

        dt = float(preprocessed.dt_hours) if preprocessed.dt_hours else 1.0
        vel = np.zeros((h, w, 3), np.float32)
        vel[..., 0] = F[..., 0] / dt
        vel[..., 1] = F[..., 1] / dt
        return M02Output(
            plant_id=preprocessed.plant_id,
            displacement_px=F.astype(np.float32),
            velocity_field=vel,
            confidence_map=confidence,
            dt_hours=dt,
            method=self.method_name,
        )


class FarnebackEngine(_M02EngineBase):
    """Hafta 2 referans motoru (Farnebäck, geliştirme bitkilerinde ayarlanmış winsize=7)."""

    method_name: FlowMethod = "baseline_farneback"
    _flow_method = "farneback"


class TVL1Engine(_M02EngineBase):
    """Hafta 3 önerilen motor: TV-L1 + normalizasyon + parlama giderme + kaba hizalama."""

    method_name: FlowMethod = "method_a_tvl1"
    _flow_method = "tvl1"

    def __init__(self, prep: str = "norm", deglare: bool = True, prealign: bool = True, **kw):
        super().__init__(prep=prep, deglare=deglare, prealign=prealign, **kw)
