"""M03: Kinematik analizör (KinematicAnalyzerBase uygulaması).

M01'in yaprak maskesini ve M02'nin ok haritasını alır, M04'e gidecek M03Output'u üretir.
Rapor karşılığı: Bölüm 4 (M03 modülü), F03, Q02.
Sorumlu: Sinan Kabak
"""

from __future__ import annotations

import numpy as np

from common.contracts import M01Output, M02Output, M03Output
from common.errors import (
    ERR_RESOLUTION_MISMATCH,
    WARN_LOW_CONFIDENCE,
    CorruptInputError,
    InvalidFrameError,
    PlantKinematicsError,
)
from m03.base import KinematicAnalyzerBase
from m03.kinematics import compute_curl, compute_divergence


class KinematicAnalyzer(KinematicAnalyzerBase):
    """Ok haritasından büyüme (diverjans) ve dönme (curl) haritalarını ve özetini çıkarır."""

    def __init__(
        self,
        sigma: float = 2.0,               # yumuşatma deneyine göre önerilen 2-4 aralığından
        min_confidence: float = 0.5,      # M02 güven haritasında "güvenilir" sayılma eşiği
        min_reliable_ratio: float = 0.5,  # güvenilir piksel oranı bunun altındaysa uyarı (Rapor Bölüm 4)
    ) -> None:
        self.sigma = sigma
        self.min_confidence = min_confidence
        self.min_reliable_ratio = min_reliable_ratio

    def analyze(self, m01_out: M01Output, m02_out: M02Output) -> M03Output:
        # 1) Girdi kontrolleri: hatalı girdiyi sessizce işleme (Q02)
        if not m01_out.is_valid:
            raise InvalidFrameError("M01 bu kare çiftini geçersiz işaretledi.", {"plant_id": m01_out.plant_id})
        flow = np.asarray(m02_out.displacement_px)
        if not np.isfinite(flow).all():
            raise CorruptInputError("Ok haritasında NaN veya Inf değer var.", {"plant_id": m02_out.plant_id})
        if flow.shape[:2] != m01_out.mask_t.shape:
            raise PlantKinematicsError(
                ERR_RESOLUTION_MISMATCH,
                f"Ok haritası {flow.shape[:2]} ile maske {m01_out.mask_t.shape} boyutu uyuşmuyor.",
            )

        # 2) Haritalar: büyüme (diverjans) ve dönme (curl, sözleşmeye göre mutlak değer)
        div = compute_divergence(flow, m02_out.dt_hours, self.sigma, mask=m01_out.mask_t)
        curl = np.abs(compute_curl(flow, m02_out.dt_hours, self.sigma, mask=m01_out.mask_t)).astype(np.float32)

        # 3) Güvenilir pikseller: kenarı 2 px daraltılmış yaprak içi (ADR-01) VE M02'nin güvendiği yerler
        yaprak = m01_out.mask_t > 0
        guvenilir = (m01_out.eroded_mask_t > 0) & (m02_out.confidence_map >= self.min_confidence)
        oran = float(guvenilir.sum() / max(int(yaprak.sum()), 1))

        # 4) Tek sayılık özet: güvenilir piksellerdeki büyüme hızının ORTANCASI (uç değerlere dayanıklı)
        warnings: list[str] = []
        if guvenilir.any():
            ortalama_buyume = float(np.median(div[guvenilir]))
        else:
            ortalama_buyume = 0.0
            warnings.append(f"{WARN_LOW_CONFIDENCE}: güvenilir piksel yok, büyüme hızı hesaplanamadı")
        if oran < self.min_reliable_ratio:
            warnings.append(f"{WARN_LOW_CONFIDENCE}: güvenilir piksel oranı %{oran * 100:.0f} (< %{self.min_reliable_ratio * 100:.0f})")

        # 5) Henüz yapılmayan kısımlar açıkça belirtiliyor
        warnings.append("divergence_true = divergence_2d: 4B perspektif düzeltmesi henüz yok (ek hedef)")
        warnings.append("stress_score henüz hesaplanmıyor (Hafta 6-7, stres tespiti)")

        return M03Output(
            plant_id=m02_out.plant_id,
            divergence_2d=div,
            divergence_true=div.copy(),
            curl_z=curl,
            mean_growth_rate=ortalama_buyume,
            stress_score=0.0,
            reliable_pixel_ratio=oran,
            warnings=warnings,
        )