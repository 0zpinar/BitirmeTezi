"""M01–M04 modülleri arasındaki resmi girdi/çıktı veri sözleşmeleri (Bölüm 4.1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import numpy as np

from common.errors import ERR_RESOLUTION_MISMATCH, CorruptInputError, PlantKinematicsError

Modality = Literal["RGB", "RGB-D", "NIR"]
FlowMethod = Literal["baseline_farneback", "method_a_tvl1", "method_b_raft"]
SplitName = Literal["dev", "val", "test"]


@dataclass(slots=True)
class RawFramePair:
    """M01 Giriş Sözleşmesi: Ham RGB / RGB-D / NIR kare çifti ve zaman damgaları."""

    dataset_name: str
    plant_id: str
    img_t: np.ndarray
    img_t1: np.ndarray
    timestamp_t_hours: float
    timestamp_t1_hours: float
    expected_period_hours: float = 0.25
    modality: Modality = "RGB"
    depth_t: np.ndarray | None = None
    depth_t1: np.ndarray | None = None
    gt_mask_t: np.ndarray | None = None
    gt_mask_t1: np.ndarray | None = None
    frame_id_t: str = "0000"
    frame_id_t1: str = "0001"

    @property
    def dt_hours(self) -> float:
        return float(self.timestamp_t1_hours - self.timestamp_t_hours)

    def validate_shapes(self) -> None:
        """Girdi tensörlerinin boyut ve sonluluk (NaN/Inf) kontrolünü yapar."""
        if self.img_t is None or self.img_t1 is None:
            raise CorruptInputError("Görüntü dizileri None olamaz.")
        if self.img_t.size == 0 or self.img_t1.size == 0:
            raise CorruptInputError("Boş (sıfır elemanlı) görüntü tensörü verildi.")
        if not (np.isfinite(self.img_t).all() and np.isfinite(self.img_t1).all()):
            raise CorruptInputError("Görüntü tensöründe NaN veya Inf değer tespit edildi.")
        if self.img_t.shape != self.img_t1.shape:
            raise PlantKinematicsError(
                ERR_RESOLUTION_MISMATCH,
                f"Ardışık kare boyutları uyuşmuyor: {self.img_t.shape} vs {self.img_t1.shape}",
            )


@dataclass(slots=True)
class M01Output:
    """M01 Çıktı Sözleşmesi -> M02 Girişi (Ön-işleme, Kalibrasyon & ROI İzolasyonu)."""

    dataset_name: str
    plant_id: str
    norm_img_t: np.ndarray       # float32 [0, 1], HxWxC veya HxW
    norm_img_t1: np.ndarray      # float32 [0, 1], hizalanmış t+1 görüntüsü
    mask_t: np.ndarray           # uint8 {0, 1}, HxW bitki ROI maskesi
    mask_t1: np.ndarray          # uint8 {0, 1}, HxW hizalanmış bitki ROI maskesi
    eroded_mask_t: np.ndarray    # uint8 {0, 1}, ADR-01 2px sınır erozyonlu iç maske
    dt_hours: float
    is_valid: bool = True
    warp_matrix: np.ndarray | None = None  # R05: 2x3 afin veya 3x3 homografi matrisi
    depth_t_mm: np.ndarray | None = None   # Z <= 0 ve 3px sınır uçuşan pikselleri temizlenmiş
    depth_t1_mm: np.ndarray | None = None
    diagnostics: dict[str, float] = field(default_factory=dict)


@dataclass(slots=True)
class M02Output:
    """M02 Çıktı Sözleşmesi -> M03 Girişi (Elastik Optik Akış & 4B Sahne Akışı)."""

    plant_id: str
    displacement_px: np.ndarray           # HxWx2 float32: d = (dx, dy) [px]
    velocity_field: np.ndarray            # HxWx3 float32: V = (u, v, w) [px/saat]
    confidence_map: np.ndarray            # HxW float32 in [0, 1]
    dt_hours: float
    method: FlowMethod = "baseline_farneback"
    delta_z_lag_mm: np.ndarray | None = None  # HxW float32: RANSAC düzeltmeli Lagrangian dz
    cos_theta_t: float | None = None
    cos_theta_t1: float | None = None


@dataclass(slots=True)
class M03Output:
    """M03 Çıktı Sözleşmesi -> M04 Girişi (Kinematik Türev & Sirkadiyen Stres)."""

    plant_id: str
    divergence_2d: np.ndarray      # HxW float32 [saat^-1]: du/dx + dv/dy
    divergence_true: np.ndarray    # HxW float32 [saat^-1]: 4B perspektif + eğim düzeltmeli
    curl_z: np.ndarray             # HxW float32 [saat^-1]: |dv/dx - du/dy|
    mean_growth_rate: float        # Skaler özet [saat^-1]
    stress_score: float            # S in [0, 1]
    reliable_pixel_ratio: float    # Güvenilir piksel oranı [0, 1]
    warnings: list[str] = field(default_factory=list)
