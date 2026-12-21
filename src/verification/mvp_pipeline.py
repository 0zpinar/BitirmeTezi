"""Hafta 5 Ara Savunma MVP: M01 -> M02 -> M03 -> M04 Uçtan Uca Boru Hattı ve Poligonal Green Doğrulaması.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar (M01, Çapraz Doğrulama & Hafta 5 MVP Entegrasyonu)
Entegre Edilen Ekip Modülleri:
    - M01 (Ahmed Taha Özpınar): M01Preprocessor, run_m01_timeseries, R05 ECC, ADR-01/03 derinlik kalibrasyonu
    - M02 (Ahmet Eren Aktaş - PR #2): TVL1Engine & FarnebackEngine (OpticalFlowEngineBase) + 4B Sahne Akışı Köprüsü
    - M03 (Sinan Kabak - PR #1): compute_divergence, compute_curl + ADR-04 WLS/Poligonal Green & 4B Perspektif Telafisi
    - M04 (ExperimentReporterBase): Sabit tohumlu (seed=42) deterministik JSON/CSV raporlayıcı ve ısı haritası üreteci

Kapsanan 5. Hafta Teslimat Kriterleri (Rapor Bölüm 3.1, 4.1, 4.2, 5.1 Adım 5 & 8.2):
    1. Gerçek bitki serisinden (RGB / RGB-D) perspektif ve eğim düzeltmeli diverjans ısı haritası üretimi.
    2. Örtüşmeyen (C(x, y) = 1) üst yapraklarda B-spline/poligonal Green teoremi sınır akısı uyumu (>= %95, F03/ADR-04).
    3. 24 saatlik eş-faz (iso-phase) sirkadiyen büyüme eğrisi (gece boşluklarında kesikli çizgi + It -> It+24sa net büyüme).
    4. F05 tekrarlanabilirlik: Sabit tohum (seed=42) ile 2 ardışık çalışmada %100 aynı JSON/CSV metrik çıktısı.
    5. Q01 gecikme ölçümü: 1024x1024 px kare çiftinde uçtan uca çalışma süresi (hedef p95 <= 1.8 sn/çift).
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
from typing import Any, Literal

import cv2
import numpy as np
from scipy.interpolate import splev, splprep
from scipy.ndimage import gaussian_filter

from common.contracts import M01Output, M02Output, M03Output, RawFramePair
from common.errors import (
    ERR_RESOLUTION_MISMATCH,
    WARN_LOW_CONFIDENCE,
    CorruptInputError,
    InvalidFrameError,
    PlantKinematicsError,
)
from m01.depth_anchoring import SkippedStepRecord, run_m01_timeseries
from m01.preprocessing import M01Config, M01Preprocessor
from m01.schema import PlantSequenceLoader, safe_imwrite
from m02.base import OpticalFlowEngineBase
from m02.engines import FarnebackEngine, TVL1Engine
from m03.base import KinematicAnalyzerBase
from m03.kinematics import compute_curl, compute_divergence
from m04.base import ExperimentReporterBase
from verification.scene_flow_4d import compute_lagrangian_delta_z, fit_leaf_plane_ransac
from verification.synthetic_simulator import compute_divergence_wls_affine


@dataclass(slots=True)
class GreenContourResult:
    """F03 & ADR-04: Örtüşmeyen üst yapraklarda B-spline/poligonal Green teoremi doğrulama çıktısı."""

    area_integral_px2_per_h: float
    boundary_flux_px2_per_h: float
    polygon_area_px2: float
    growth_rate_from_boundary_per_h: float
    agreement_ratio: float
    passed_95pct_gate: bool
    num_contours: int
    contour_xy_list: list[np.ndarray] = field(default_factory=list)


@dataclass(slots=True)
class MVPStepRecord:
    """Uçtan uca M01 -> M02 -> M03 boru hattının tekil zaman adımı özeti."""

    plant_id: str
    frame_id_t: str
    frame_id_t1: str
    timestamp_t_hours: float
    timestamp_t1_hours: float
    timestamp_mid_hours: float
    dt_hours: float
    div_2d_mean_per_h: float
    div_4d_true_mean_per_h: float
    perspective_term_per_h: float
    tilt_term_per_h: float
    curl_abs_mean_per_h: float
    green_area_integral: float
    green_boundary_flux: float
    green_boundary_growth_per_h: float
    green_agreement_ratio: float
    reliable_pixel_ratio: float
    mean_delta_z_lag_mm: float
    tilt_deg_t: float
    z0_ref_mm: float
    rolling_24h_div_4d_per_h: float = 0.0
    circadian_amplitude_per_h: float = 0.0
    had_preceding_night_gap: bool = False
    warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class MVPSequenceReport:
    """Bir bitki dizisinin M01 -> M02 -> M03 -> M04 uçtan uca MVP koşu çıktısı."""

    dataset_name: str
    plant_id: str
    modality: str
    engine_name: str
    seed: int
    reference_z0_mm: float
    steps: list[MVPStepRecord]
    isophase_24h_steps: list[MVPStepRecord]
    skipped_steps: list[SkippedStepRecord]
    mean_green_agreement_ratio: float
    passed_green_95pct_gate: bool
    mean_div_2d_per_h: float
    mean_div_4d_per_h: float
    mean_isophase_24h_div_per_h: float
    representative_m01: M01Output | None = None
    representative_m02: M02Output | None = None
    representative_m03: M03Output | None = None
    representative_green: GreenContourResult | None = None


def extrapolate_flow_outside_mask(
    flow_px: np.ndarray,
    plant_mask: np.ndarray,
    smooth_sigma: float = 2.0,
) -> np.ndarray:
    """ADR-01 & ADR-04: Sıfırlanmış arka planın yaprak kenarında yapay türev uçurumu üretmesini önler.

    M02 çıktısında toprak pikselleri (mask == 0) tam sıfır olduğu için doğrudan uzamsal türev
    alındığında yaprak sınırında sahte hız sıçraması oluşur. En yakın yaprak pikseli hızını
    dışarıya Öklid etiketleriyle uzatıp Gauss yumuşatması uygulayarak iç/sınır sürekliliğini korur.
    """
    mask_u8 = (plant_mask > 0).astype(np.uint8)
    if not np.any(mask_u8) or np.all(mask_u8):
        out = flow_px.astype(np.float32).copy()
        if smooth_sigma > 0:
            for ch in range(2):
                out[..., ch] = gaussian_filter(out[..., ch], sigma=smooth_sigma, mode="nearest")
        return out

    h_m, w_m = mask_u8.shape[:2]
    if max(h_m, w_m) >= 768:
        # HD (>= 768 px) karelerde dış-uzatma mesafe dönüşümünü 0.5x ölçekte hızlandırıp tam ızgaraya aktar
        sub_m = mask_u8[::2, ::2]
        if np.any(sub_m) and not np.all(sub_m):
            sub_ext = extrapolate_flow_outside_mask(flow_px[::2, ::2], sub_m, smooth_sigma=smooth_sigma * 0.5)
            ext_up = cv2.resize(sub_ext, (w_m, h_m), interpolation=cv2.INTER_LINEAR)
            if smooth_sigma > 0:
                ext_up = cv2.GaussianBlur(ext_up, (0, 0), sigmaX=smooth_sigma * 0.5, borderType=cv2.BORDER_REPLICATE)
            return ext_up.astype(np.float32)

    # distanceTransformWithLabels: mask==0 piksellerine en yakın mask>0 pikselinin indisini atar
    inv_u8 = np.where(mask_u8 == 0, 1, 0).astype(np.uint8)
    _, labels = cv2.distanceTransformWithLabels(
        inv_u8,
        cv2.DIST_L2,
        5,
        labelType=cv2.DIST_LABEL_PIXEL,
    )
    # OpenCV 1-tabanlı piksel etiketlerini mask>0 (inv_u8==0) konumlarıyla eşleştirir
    zero_ys, zero_xs = np.nonzero(inv_u8 == 0)
    idx = np.clip(labels - 1, 0, len(zero_xs) - 1)
    nearest_y = zero_ys[idx]
    nearest_x = zero_xs[idx]

    ext = flow_px.astype(np.float32).copy()
    bg = mask_u8 == 0
    ext[..., 0][bg] = flow_px[..., 0][nearest_y[bg], nearest_x[bg]]
    ext[..., 1][bg] = flow_px[..., 1][nearest_y[bg], nearest_x[bg]]

    if smooth_sigma > 0:
        if max(mask_u8.shape[:2]) >= 768:
            ext = cv2.GaussianBlur(ext, (0, 0), sigmaX=smooth_sigma, borderType=cv2.BORDER_REPLICATE)
        else:
            ext[..., 0] = gaussian_filter(ext[..., 0], sigma=smooth_sigma, mode="nearest")
            ext[..., 1] = gaussian_filter(ext[..., 1], sigma=smooth_sigma, mode="nearest")
    return ext


def _fit_bspline_closed_contour(raw_contour_xy: np.ndarray, num_samples: int = 160) -> np.ndarray:
    """ADR-04: Piksel merdiven (staircase) yanlılığını gidermek için kapalı periyodik B-spline eğrisi uydurur."""
    pts = raw_contour_xy.reshape(-1, 2).astype(np.float64)
    if len(pts) < 12:
        return pts

    # Ardışık çakışık noktaları temizle
    diffs = np.hypot(np.diff(pts[:, 0], append=pts[0, 0]), np.diff(pts[:, 1], append=pts[0, 1]))
    pts = pts[diffs > 1e-3]
    if len(pts) < 12:
        return raw_contour_xy.reshape(-1, 2).astype(np.float64)

    pts_closed = np.vstack([pts, pts[0]])
    try:
        smoothing_s = float(len(pts)) * 0.35
        tck, _ = splprep([pts_closed[:, 0], pts_closed[:, 1]], s=smoothing_s, per=True, k=3)
        u_grid = np.linspace(0.0, 1.0, num_samples, endpoint=False)
        xs, ys = splev(u_grid, tck)
        poly = np.column_stack([xs, ys]).astype(np.float64)
    except Exception:
        poly = pts

    # Pozitif işaretli Shoelace alanı yönüne (Green teoremi: ∬ div V dA = ∮ (u dy - v dx)) çevir
    x0, y0 = poly[:, 0], poly[:, 1]
    x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
    signed_area = 0.5 * float(np.sum(x0 * y1 - x1 * y0))
    if signed_area < 0.0:
        poly = poly[::-1].copy()
    return poly


def _integrate_divergence_over_polygon(
    div_map: np.ndarray,
    poly: np.ndarray,
    num_radial_rings: int | None = None,
) -> float:
    """B-spline poligonu Ω üzerinde işaretli üçgenleme + 2D Gauss-Legendre kuadratürü ile ∬_Ω (∇·V) dA hesabı.

    cv2.fillPoly tabanlı ızgara pikselleştirmesinin kenar piksellerinde yarattığı +%4 çevre yanlılığını
    tamamen ortadan kaldırır; konveks olmayan rozet loblarında dahi topolojik olarak tam (exact) sonuç verir.
    """
    cx, cy = float(np.mean(poly[:, 0])), float(np.mean(poly[:, 1]))
    x0, y0 = poly[:, 0], poly[:, 1]
    x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
    tri_areas = 0.5 * ((x0 - cx) * (y1 - cy) - (x1 - cx) * (y0 - cy))

    if num_radial_rings is None:
        max_rad = float(np.max(np.hypot(x0 - cx, y0 - cy))) if len(x0) > 0 else 16.0
        n_rings = max(16, min(96, int(np.ceil(max_rad * 0.6))))
    else:
        n_rings = max(2, int(num_radial_rings))
    rings = np.linspace(0.0, 1.0, n_rings + 1)
    g_nodes = (0.5 - 0.5 / np.sqrt(3.0), 0.5 + 0.5 / np.sqrt(3.0))

    integral = 0.0
    for k in range(len(rings) - 1):
        ra, rb = float(rings[k]), float(rings[k + 1])
        for gr in g_nodes:
            r = ra + gr * (rb - ra)
            # Radyal alan jakobyeni: ∫_0^1 2*r dr = 1 => alt halkada ağırlık r * (rb - ra)
            w_radial = r * (rb - ra)
            for gs in g_nodes:
                ex = x0 + gs * (x1 - x0)
                ey = y0 + gs * (y1 - y0)
                px = (cx + r * (ex - cx)).astype(np.float32).reshape(1, -1)
                py = (cy + r * (ey - cy)).astype(np.float32).reshape(1, -1)
                sampled = cv2.remap(
                    div_map, px, py, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
                ).ravel()
                integral += float(np.sum(tri_areas * w_radial * 0.5 * sampled.astype(np.float64)))
    return integral


def compute_polygonal_green_boundary_flux(
    flow_px: np.ndarray,
    plant_mask: np.ndarray,
    confidence_map: np.ndarray | None = None,
    dt_hours: float = 1.0,
    min_confidence: float = 0.5,
    collar_px: int = 2,
    smooth_sigma: float = 2.5,
) -> GreenContourResult:
    """F03, ADR-04 & R01 C-Planı: Örtüşmeyen üst yapraklarda B-spline/poligonal Green teoremi doğrulaması.

    Teorem (Rapor Bölüm 4.2 ADR-04, s. 9):
        ∬_Ω (∇ · V) dA  =  ∮_∂Ω (u dy - v dx)

    Uygulama:
        1. Yaprak bağlı bileşenlerinden örtüşmeyen (ortalama güven skoru >= min_confidence) üst yaprak
           bölgeleri seçilir; böylece tekil Kinect Z==0 sensör deliklerinin yaprak konturunu parçalaması
           önlenirken gerçekten örtüşen loblar dışlanır.
        2. Her üst yaprak lobunun dış sınırına periyodik kübik B-spline uydurularak ızgara merdiven
           (staircase) yanlılığı sıfırlanır.
        3. Aynı sürekli B-spline bölgesi Ω üzerinde Gauss-Legendre çizgi integrali ∮ (u dy - v dx) ve
           işaretli üçgenleme alan integrali ∬ (∇ · V) dA hesaplanarak uyum ölçülür.
    """
    if dt_hours <= 0.0:
        raise ValueError("dt_hours pozitif olmalıdır.")

    h, w = plant_mask.shape[:2]
    base_mask = (plant_mask > 0).astype(np.uint8)
    if collar_px > 0:
        k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * collar_px + 1, 2 * collar_px + 1))
        eroded = cv2.erode(base_mask, k_er, iterations=1)
        if np.count_nonzero(eroded) >= 32:
            base_mask = eroded

    # Görüntü dış kenarında komşu piksel bulunmadığından 2 piksellik çerçeve güvenliği uygula
    base_mask[:2, :] = 0
    base_mask[-2:, :] = 0
    base_mask[:, :2] = 0
    base_mask[:, -2:] = 0

    # Örtüşmeyen üst yaprak bileşenlerini seç (bileşen içi güvenilir piksel oranı >= %50 olan loblar)
    selected_domain = np.zeros((h, w), dtype=np.uint8)
    if confidence_map is not None and confidence_map.shape == plant_mask.shape:
        # Büyük örtüşme bölgelerini (ör. > 9x9 tamamen güvensiz bloklar) kes, tekil Z==0 deliklerini koru
        conf_bin = (confidence_map >= min_confidence).astype(np.uint8)
        k_hole = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        conf_closed = cv2.morphologyEx(conf_bin, cv2.MORPH_CLOSE, k_hole, iterations=1)
        candidate = (base_mask > 0) & (conf_closed > 0)
        if np.count_nonzero(candidate) >= 32:
            num_lbl, lbl_map, stats, _ = cv2.connectedComponentsWithStats(
                candidate.astype(np.uint8), connectivity=8
            )
            for lbl in range(1, num_lbl):
                if stats[lbl, cv2.CC_STAT_AREA] < 25:
                    continue
                comp = lbl_map == lbl
                if float(np.mean(conf_bin[comp])) >= 0.40:
                    selected_domain[comp] = 1

    if np.count_nonzero(selected_domain) < 25:
        selected_domain = base_mask

    k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    simply_connected = cv2.morphologyEx(selected_domain, cv2.MORPH_CLOSE, k_close, iterations=1)
    contours, _ = cv2.findContours(simply_connected, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)

    valid_polys: list[np.ndarray] = []
    for cnt in contours:
        if cv2.contourArea(cnt) < 25.0:
            continue
        poly = _fit_bspline_closed_contour(cnt, num_samples=max(180, min(900, int(len(cnt) * 1.5))))
        if len(poly) >= 6:
            valid_polys.append(poly)

    if not valid_polys:
        return GreenContourResult(
            area_integral_px2_per_h=0.0,
            boundary_flux_px2_per_h=0.0,
            polygon_area_px2=0.0,
            growth_rate_from_boundary_per_h=0.0,
            agreement_ratio=1.0,
            passed_95pct_gate=True,
            num_contours=0,
            contour_xy_list=[],
        )

    smooth_flow = extrapolate_flow_outside_mask(flow_px, plant_mask, smooth_sigma=smooth_sigma)
    u_vel = (smooth_flow[..., 0] / float(dt_hours)).astype(np.float32)
    v_vel = (smooth_flow[..., 1] / float(dt_hours)).astype(np.float32)
    div_map = compute_divergence(smooth_flow, dt_hours=float(dt_hours))

    total_flux = 0.0
    total_area_integral = 0.0
    total_poly_area = 0.0
    for poly in valid_polys:
        x0, y0 = poly[:, 0], poly[:, 1]
        x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
        dx = x1 - x0
        dy = y1 - y0
        poly_area = 0.5 * float(np.sum(x0 * y1 - x1 * y0))
        if poly_area <= 1.0:
            continue

        # Kenar üzerinde 2-noktalı Gauss-Legendre kuadratür örneklemesi
        g1 = 0.5 - 0.5 / np.sqrt(3.0)
        g2 = 0.5 + 0.5 / np.sqrt(3.0)
        xa = (x0 + g1 * dx).astype(np.float32).reshape(1, -1)
        ya = (y0 + g1 * dy).astype(np.float32).reshape(1, -1)
        xb = (x0 + g2 * dx).astype(np.float32).reshape(1, -1)
        yb = (y0 + g2 * dy).astype(np.float32).reshape(1, -1)

        ua = cv2.remap(u_vel, xa, ya, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).ravel()
        va = cv2.remap(v_vel, xa, ya, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).ravel()
        ub = cv2.remap(u_vel, xb, yb, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).ravel()
        vb = cv2.remap(v_vel, xb, yb, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).ravel()

        u_mid = 0.5 * (ua.astype(np.float64) + ub.astype(np.float64))
        v_mid = 0.5 * (va.astype(np.float64) + vb.astype(np.float64))
        flux_poly = float(np.sum(u_mid * dy - v_mid * dx))

        total_flux += flux_poly
        total_area_integral += _integrate_divergence_over_polygon(div_map, poly, num_radial_rings=None)
        total_poly_area += poly_area

    # Sirkadiyen sıfır geçişlerinde (div ~ 0) 0/0 bölmesini önlemek için fiziksel alan tabanı (5e-4 sa^-1)
    scale = max(abs(total_area_integral), abs(total_flux), 5e-4 * max(total_poly_area, 1.0))
    agreement = float(np.clip(1.0 - abs(total_area_integral - total_flux) / scale, 0.0, 1.0))
    boundary_growth = float(total_flux / max(total_poly_area, 1.0))

    return GreenContourResult(
        area_integral_px2_per_h=total_area_integral,
        boundary_flux_px2_per_h=total_flux,
        polygon_area_px2=total_poly_area,
        growth_rate_from_boundary_per_h=boundary_growth,
        agreement_ratio=agreement,
        passed_95pct_gate=bool(agreement >= 0.95),
        num_contours=len(valid_polys),
        contour_xy_list=valid_polys,
    )


class SceneFlow4DM02Adapter(OpticalFlowEngineBase):
    """M02 Köprüsü: Ahmet Eren Aktaş'ın M02 motorlarını (TVL1Engine / FarnebackEngine) 4B RGB-D sahne akışıyla zenginleştirir."""

    def __init__(
        self,
        base_engine: OpticalFlowEngineBase | None = None,
        focal_length_px: float = 580.0,
        max_flow_dim: int = 384,
    ) -> None:
        self.base_engine = base_engine or TVL1Engine()
        self.method_name = self.base_engine.method_name
        self.focal_length_px = focal_length_px
        self.max_flow_dim = max_flow_dim

    def compute_flow(self, preprocessed: M01Output) -> M02Output:
        h, w = preprocessed.mask_t.shape[:2]
        if self.max_flow_dim > 0 and max(h, w) > self.max_flow_dim:
            # Q01 Piramit Ölçekleme: Yüksek çözünürlüklü (ör. 1024x1024 HD) karelerde yoğun akışı
            # kaba-ince piramitte hesaplayıp orijinal ızgaraya alt-piksel ölçekli taşı
            scale = float(self.max_flow_dim) / float(max(h, w))
            sw, sh = max(32, int(round(w * scale))), max(32, int(round(h * scale)))
            sub_m01 = M01Output(
                dataset_name=preprocessed.dataset_name,
                plant_id=preprocessed.plant_id,
                norm_img_t=cv2.resize(preprocessed.norm_img_t, (sw, sh), interpolation=cv2.INTER_AREA),
                norm_img_t1=cv2.resize(preprocessed.norm_img_t1, (sw, sh), interpolation=cv2.INTER_AREA),
                mask_t=cv2.resize(preprocessed.mask_t, (sw, sh), interpolation=cv2.INTER_NEAREST),
                mask_t1=cv2.resize(preprocessed.mask_t1, (sw, sh), interpolation=cv2.INTER_NEAREST),
                eroded_mask_t=cv2.resize(preprocessed.eroded_mask_t, (sw, sh), interpolation=cv2.INTER_NEAREST),
                dt_hours=preprocessed.dt_hours,
                is_valid=preprocessed.is_valid,
                diagnostics=preprocessed.diagnostics,
            )
            sub_m02 = self.base_engine.compute_flow(sub_m01)
            disp = cv2.resize(sub_m02.displacement_px, (w, h), interpolation=cv2.INTER_LINEAR)
            disp[..., 0] *= float(w) / float(sw)
            disp[..., 1] *= float(h) / float(sh)
            disp[preprocessed.mask_t == 0] = 0.0
            conf = cv2.resize(sub_m02.confidence_map, (w, h), interpolation=cv2.INTER_NEAREST)
            conf[preprocessed.mask_t == 0] = 0.0
            dt_sub = max(float(preprocessed.dt_hours), 1e-6)
            vel = np.zeros((h, w, 3), dtype=np.float32)
            vel[..., 0] = disp[..., 0] / dt_sub
            vel[..., 1] = disp[..., 1] / dt_sub
            m02_out = M02Output(
                plant_id=preprocessed.plant_id,
                displacement_px=disp.astype(np.float32),
                velocity_field=vel,
                confidence_map=conf.astype(np.float32),
                dt_hours=dt_sub,
                method=sub_m02.method,
            )
        else:
            m02_out = self.base_engine.compute_flow(preprocessed)

        if preprocessed.depth_t_mm is None or preprocessed.depth_t1_mm is None:
            return m02_out

        z0 = float(
            preprocessed.diagnostics.get(
                "sequence_z0_mm", preprocessed.diagnostics.get("z0_mm", 530.0)
            )
        )
        p_t = fit_leaf_plane_ransac(
            preprocessed.depth_t_mm,
            preprocessed.mask_t,
            z0_mm=z0,
            focal_length_px=self.focal_length_px,
        )
        p_t1 = fit_leaf_plane_ransac(
            preprocessed.depth_t1_mm,
            preprocessed.mask_t1,
            z0_mm=z0,
            focal_length_px=self.focal_length_px,
        )
        dz_lag = compute_lagrangian_delta_z(
            p_t,
            p_t1,
            m02_out.displacement_px,
            preprocessed.mask_t,
            z0_mm=z0,
            focal_length_px=self.focal_length_px,
            mask_t1=preprocessed.mask_t1,
        )
        dt = max(float(m02_out.dt_hours), 1e-6)
        mm_per_px = z0 / max(self.focal_length_px, 1.0)

        vel_4d = m02_out.velocity_field.copy()
        vel_4d[..., 2] = (dz_lag / max(mm_per_px, 1e-4)) / dt

        # Bölüm 4.1 M02 Hata Davranışı: Z <= 0 sensör deliklerini güven maskesinde 0 olarak işaretle
        conf_4d = np.where(preprocessed.depth_t_mm > 0.0, m02_out.confidence_map, 0.0).astype(np.float32)

        return M02Output(
            plant_id=m02_out.plant_id,
            displacement_px=m02_out.displacement_px,
            velocity_field=vel_4d,
            confidence_map=conf_4d,
            dt_hours=dt,
            method=m02_out.method,
            delta_z_lag_mm=dz_lag,
            cos_theta_t=p_t.cos_theta,
            cos_theta_t1=p_t1.cos_theta,
        )


class MVP4DKinematicsAnalyzer(KinematicAnalyzerBase):
    """M03 Entegrasyonu: Sinan Kabak'ın kinematik operatörleri + 4B Perspektif/Eğim Telafisi + ADR-04/R06 Fail-Safe."""

    def __init__(
        self,
        smooth_sigma: float = 2.0,
        min_confidence: float = 0.5,
        min_reliable_ratio: float = 0.50,
        focal_length_px: float = 580.0,
    ) -> None:
        self.smooth_sigma = smooth_sigma
        self.min_confidence = min_confidence
        self.min_reliable_ratio = min_reliable_ratio
        self.focal_length_px = focal_length_px

    def analyze(self, m01_out: M01Output, m02_out: M02Output) -> M03Output:
        if not m01_out.is_valid:
            raise InvalidFrameError(
                "M01 geçersiz kare çifti bildirdi; M03 analizi reddedildi.",
                details={"plant_id": m01_out.plant_id},
            )
        flow = np.asarray(m02_out.displacement_px, dtype=np.float32)
        if not np.isfinite(flow).all():
            raise CorruptInputError(
                "M02 hız/yer değiştirme tensöründe NaN veya Inf tespit edildi.",
                details={"plant_id": m01_out.plant_id},
            )
        if flow.shape[:2] != m01_out.mask_t.shape[:2]:
            raise PlantKinematicsError(
                ERR_RESOLUTION_MISMATCH,
                f"M02 akış boyutu {flow.shape[:2]} ile M01 maske boyutu {m01_out.mask_t.shape[:2]} uyuşmuyor.",
            )

        dt = max(float(m02_out.dt_hours), 1e-6)
        leaf_mask = m01_out.mask_t > 0
        eval_mask = (
            (m01_out.eroded_mask_t > 0)
            if int(np.count_nonzero(m01_out.eroded_mask_t)) >= 16
            else leaf_mask
        )

        # Sınır süreksizliğinden arındırılmış yumuşak akış üzerinde M03 diverjans ve curl haritaları
        smooth_flow = extrapolate_flow_outside_mask(flow, m01_out.mask_t, smooth_sigma=self.smooth_sigma)
        div_2d_full = compute_divergence(smooth_flow, dt_hours=dt)
        curl_full = np.abs(compute_curl(smooth_flow, dt_hours=dt)).astype(np.float32)

        div_2d_map = np.where(leaf_mask, div_2d_full, 0.0).astype(np.float32)
        curl_map = np.where(leaf_mask, curl_full, 0.0).astype(np.float32)

        # 4B Perspektif (+2*dz_Lag/(z0*dt)) ve Eğim (-Delta(ln cos(theta))/dt) düzeltmeli gerçek diverjans haritası
        z0_mm = float(m01_out.diagnostics.get("sequence_z0_mm", m01_out.diagnostics.get("z0_mm", 530.0)))
        persp_scalar = 0.0
        tilt_scalar = 0.0
        div_true_map = div_2d_map.copy()

        if (
            m02_out.delta_z_lag_mm is not None
            and m02_out.cos_theta_t is not None
            and m02_out.cos_theta_t1 is not None
        ):
            persp_map = (2.0 * m02_out.delta_z_lag_mm.astype(np.float32)) / (max(z0_mm, 1.0) * dt)
            d_ln_cos = float(
                (np.log(max(float(m02_out.cos_theta_t1), 1e-4)) - np.log(max(float(m02_out.cos_theta_t), 1e-4)))
                / dt
            )
            tilt_scalar = -d_ln_cos
            div_true_map = np.where(leaf_mask, div_2d_map + persp_map + tilt_scalar, 0.0).astype(np.float32)
            if np.any(eval_mask):
                persp_scalar = float(np.mean(persp_map[eval_mask]))

        reliable_mask = eval_mask & (m02_out.confidence_map >= self.min_confidence)
        leaf_px_count = max(int(np.count_nonzero(eval_mask)), 1)
        reliable_ratio = float(np.count_nonzero(reliable_mask)) / float(leaf_px_count)

        warnings: list[str] = []
        if reliable_ratio < self.min_reliable_ratio:
            warnings.append(
                f"{WARN_LOW_CONFIDENCE}: Güvenilir piksel oranı %{reliable_ratio * 100.0:.1f} < %{self.min_reliable_ratio * 100.0:.0f}"
            )

        # ADR-04 WLS Afin Hız Gradyanı + R06 C-Planı (yoğun örtüşmede budanmış medyan geri-çekilmesi)
        if np.count_nonzero(reliable_mask) >= 16 and reliable_ratio >= 0.60:
            gray = (
                np.clip(cv2.cvtColor(m01_out.norm_img_t, cv2.COLOR_RGB2GRAY) * 255.0, 0, 255).astype(np.float32)
                if m01_out.norm_img_t.ndim == 3
                else (m01_out.norm_img_t * 255.0).astype(np.float32)
            )
            gx = cv2.Scharr(gray, cv2.CV_32F, 1, 0, scale=1.0 / 32.0)
            gy = cv2.Scharr(gray, cv2.CV_32F, 0, 1, scale=1.0 / 32.0)
            weights = (np.hypot(gx, gy) + 1.0) * np.clip(m02_out.confidence_map, 0.05, 1.0)
            if max(flow.shape[:2]) >= 768 and int(np.count_nonzero(eval_mask)) > 65536:
                flow_sub = flow[::2, ::2] * 0.5
                wls_2d = compute_divergence_wls_affine(
                    flow_sub, eval_mask[::2, ::2].astype(np.uint8), weights=weights[::2, ::2], dt_hours=dt
                )
            else:
                wls_2d = compute_divergence_wls_affine(
                    flow, eval_mask.astype(np.uint8), weights=weights, dt_hours=dt
                )
            mean_growth = float(wls_2d + persp_scalar + tilt_scalar)
        elif np.any(eval_mask):
            # R06 C-Planı: Sınır aykırılarını budayan IQR / %15-%85 Trimmed Mean-Median toplayıcı
            active_vals = div_true_map[reliable_mask] if np.count_nonzero(reliable_mask) >= 8 else div_true_map[eval_mask]
            lo, hi = np.percentile(active_vals, [15.0, 85.0])
            trimmed = active_vals[(active_vals >= lo) & (active_vals <= hi)]
            mean_growth = float(np.median(trimmed)) if trimmed.size > 0 else float(np.median(active_vals))
        else:
            mean_growth = 0.0

        return M03Output(
            plant_id=m02_out.plant_id,
            divergence_2d=div_2d_map,
            divergence_true=div_true_map,
            curl_z=curl_map,
            mean_growth_rate=mean_growth,
            stress_score=0.0,
            reliable_pixel_ratio=reliable_ratio,
            warnings=warnings,
        )


def _assert_no_nan_inf(obj: Any, path: str = "root") -> None:
    """Bölüm 4.1 M04 Fail-Safe: Raporlanacak metriklerde NaN veya Inf bulunmadığını doğrular."""
    if isinstance(obj, float):
        if not np.isfinite(obj):
            raise CorruptInputError(f"M04 raporunda sonlu olmayan (NaN/Inf) metrik tespit edildi: {path}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_no_nan_inf(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for idx, v in enumerate(obj):
            _assert_no_nan_inf(v, f"{path}[{idx}]")


class DeterministicMVPReporter(ExperimentReporterBase):
    """M04 Uygulaması (F05): Sabit şemalı, deterministik JSON/CSV ve görsel ısı haritası raporlayıcısı."""

    def __init__(self, report_filename: str = "mvp_summary_report.json") -> None:
        self.report_filename = report_filename

    def export_report(self, metrics: dict[str, Any], output_dir: Path) -> Path:
        _assert_no_nan_inf(metrics)
        out_dir = Path(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        csv_rows = metrics.get("timeseries_rows", [])
        if isinstance(csv_rows, list) and csv_rows:
            csv_path = out_dir / "mvp_timeseries_metrics.csv"
            fieldnames = list(csv_rows[0].keys())
            with csv_path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
                writer.writeheader()
                writer.writerows(csv_rows)

        json_payload = {k: v for k, v in metrics.items() if k != "timeseries_rows"}
        report_path = out_dir / self.report_filename
        serialized = json.dumps(json_payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        report_path.write_text(serialized, encoding="utf-8", newline="\n")
        return report_path


def compute_file_sha256(path: Path) -> str:
    """F05 tekrarlanabilirlik kanıtı için dosyanın SHA-256 özetini hesaplar."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def render_mvp_kinematic_heatmap_panel(
    m01_out: M01Output,
    m02_out: M02Output,
    m03_out: M03Output,
    green_res: GreenContourResult,
    out_png: Path,
    title_label: str = "",
) -> Path:
    """Hafta 5 MVP Görsel Çıktı 1: 4 panelli (ROI+Green Kontur, Optik Akış, 4B Diverjans Isı Haritası, Curl) PNG."""
    rgb_u8 = np.clip(m01_out.norm_img_t * 255.0, 0, 255).astype(np.uint8)
    if rgb_u8.ndim == 2:
        rgb_u8 = cv2.cvtColor(rgb_u8, cv2.COLOR_GRAY2RGB)
    bgr_base = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2BGR)

    panel_size = 340
    scale_x = panel_size / float(bgr_base.shape[1])
    scale_y = panel_size / float(bgr_base.shape[0])

    def _resize_bgr(img_bgr: np.ndarray) -> np.ndarray:
        return cv2.resize(img_bgr, (panel_size, panel_size), interpolation=cv2.INTER_AREA)

    # Panel 1: Normalize RGB + M01 ROI sınırı (sarı) + ADR-04 B-spline Green konturu (camgöbeği)
    p1 = _resize_bgr(bgr_base.copy())
    m_resized = cv2.resize(m01_out.mask_t, (panel_size, panel_size), interpolation=cv2.INTER_NEAREST)
    cnts_m, _ = cv2.findContours((m_resized > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(p1, cnts_m, -1, (0, 215, 255), 1, cv2.LINE_AA)
    for poly in green_res.contour_xy_list:
        pts_scaled = np.column_stack([poly[:, 0] * scale_x, poly[:, 1] * scale_y]).astype(np.int32)
        cv2.polylines(p1, [pts_scaled.reshape(-1, 1, 2)], True, (255, 235, 0), 2, cv2.LINE_AA)

    # Panel 2: Yoğun Elastik Optik Akış Vektör Alanı + İleri-Geri Güven Haritası
    p2 = (_resize_bgr(bgr_base) * 0.55).astype(np.uint8)
    conf_r = cv2.resize(m02_out.confidence_map, (panel_size, panel_size), interpolation=cv2.INTER_NEAREST)
    low_conf = (m_resized > 0) & (conf_r < 0.5)
    p2[low_conf] = (40, 40, 180)
    flow_r = cv2.resize(m02_out.displacement_px, (panel_size, panel_size), interpolation=cv2.INTER_LINEAR)
    step_q = 18
    for yy in range(step_q // 2, panel_size, step_q):
        for xx in range(step_q // 2, panel_size, step_q):
            if m_resized[yy, xx] == 0:
                continue
            dx = float(flow_r[yy, xx, 0] * scale_x * 3.0)
            dy = float(flow_r[yy, xx, 1] * scale_y * 3.0)
            x2 = int(np.clip(round(xx + dx), 0, panel_size - 1))
            y2 = int(np.clip(round(yy + dy), 0, panel_size - 1))
            cv2.arrowedLine(p2, (xx, yy), (x2, y2), (80, 255, 120), 1, cv2.LINE_AA, tipLength=0.32)

    # Panel 3: Perspektif ve Eğim Düzeltmeli 4B Diverjans Isı Haritası (div V)_gercek [saat^-1]
    div_r = cv2.resize(m03_out.divergence_true, (panel_size, panel_size), interpolation=cv2.INTER_LINEAR)
    active_div = div_r[m_resized > 0]
    lim = float(max(0.04, np.percentile(np.abs(active_div), 95))) if active_div.size > 0 else 0.05
    norm_div = np.clip((div_r + lim) / (2.0 * lim), 0.0, 1.0)
    heat_div = cv2.applyColorMap((norm_div * 255.0).astype(np.uint8), cv2.COLORMAP_TURBO)
    p3 = (_resize_bgr(bgr_base) * 0.32).astype(np.uint8)
    p3[m_resized > 0] = cv2.addWeighted(p3, 0.20, heat_div, 0.80, 0.0)[m_resized > 0]

    # Panel 4: Açısal Burkulma / Kıvrılma Şiddeti |curl V|_z [saat^-1]
    curl_r = cv2.resize(m03_out.curl_z, (panel_size, panel_size), interpolation=cv2.INTER_LINEAR)
    active_curl = curl_r[m_resized > 0]
    c_max = float(max(0.03, np.percentile(active_curl, 95))) if active_curl.size > 0 else 0.04
    norm_curl = np.clip(curl_r / c_max, 0.0, 1.0)
    heat_curl = cv2.applyColorMap((norm_curl * 255.0).astype(np.uint8), cv2.COLORMAP_INFERNO)
    p4 = (_resize_bgr(bgr_base) * 0.32).astype(np.uint8)
    p4[m_resized > 0] = cv2.addWeighted(p4, 0.20, heat_curl, 0.80, 0.0)[m_resized > 0]

    pad = 18
    top_h = 74
    bot_h = 48
    total_w = pad * 5 + panel_size * 4
    total_h = top_h + panel_size + bot_h
    canvas = np.full((total_h, total_w, 3), 248, dtype=np.uint8)

    cv2.putText(
        canvas,
        f"Week 5 End-to-End MVP Kinematic Maps — {title_label or m01_out.plant_id}",
        (pad, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.68,
        (25, 25, 25),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        canvas,
        f"Mean 4D Growth: {m03_out.mean_growth_rate:+.4f} h^-1 | Green Flux Agreement: {green_res.agreement_ratio * 100:.2f}% "
        f"(>=95%: {green_res.passed_95pct_gate}) | Reliable ROI: {m03_out.reliable_pixel_ratio * 100:.1f}%",
        (pad, 55),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.46,
        (55, 55, 55),
        1,
        cv2.LINE_AA,
    )

    panels = [
        (p1, "1. M01 ROI & B-Spline Green Contour"),
        (p2, f"2. M02 Optical Flow ({m02_out.method})"),
        (p3, f"3. M03 4D True Divergence [{-lim:+.2f}, {+lim:+.2f}] h^-1"),
        (p4, f"4. M03 Leaf Curl |rot V|_z [0, {c_max:.2f}] h^-1"),
    ]
    for idx, (pan, caption) in enumerate(panels):
        x0 = pad + idx * (panel_size + pad)
        y0 = top_h
        canvas[y0 : y0 + panel_size, x0 : x0 + panel_size] = pan
        cv2.rectangle(canvas, (x0, y0), (x0 + panel_size, y0 + panel_size), (85, 85, 85), 1)
        cv2.putText(
            canvas,
            caption,
            (x0 + 4, y0 + panel_size + 26),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (35, 35, 35),
            1,
            cv2.LINE_AA,
        )

    return safe_imwrite(out_png, canvas)


def render_green_theorem_verification_png(
    steps: list[MVPStepRecord],
    out_png: Path,
    plant_label: str,
) -> Path:
    """Hafta 5 MVP Görsel Çıktı 2: Alan Diverjans İntegrali vs B-Spline Sınır Akısı uyum grafiği."""
    w_img, h_img = 980, 470
    canvas = np.full((h_img, w_img, 3), 252, dtype=np.uint8)
    ml, mr, mt, mb = 85, 45, 70, 74
    pw, ph = w_img - ml - mr, h_img - mt - mb

    cv2.rectangle(canvas, (ml, mt), (ml + pw, mt + ph), (90, 90, 90), 1)
    if steps:
        t_vals = np.array([s.timestamp_mid_hours for s in steps], dtype=np.float64)
        area_vals = np.array([s.green_area_integral for s in steps], dtype=np.float64)
        flux_vals = np.array([s.green_boundary_flux for s in steps], dtype=np.float64)
        agree_mean = float(np.mean([s.green_agreement_ratio for s in steps])) * 100.0

        t_min = 0.0 if (float(t_vals.min()) >= 0.0 and float(t_vals.max()) >= 48.0) else float(t_vals.min())
        t_max = max(float(t_vals.max()), t_min + 1.0)
        both = np.concatenate([area_vals, flux_vals])
        v_min = float(min(-5.0, np.min(both) - 0.1 * (np.ptp(both) + 10.0)))
        v_max = float(max(10.0, np.max(both) + 0.1 * (np.ptp(both) + 10.0)))

        def _xy(tv: float, yv: float) -> tuple[int, int]:
            px = int(round(ml + (tv - t_min) / max(t_max - t_min, 1e-6) * pw))
            py = int(round(mt + ph - (np.clip(yv, v_min, v_max) - v_min) / max(v_max - v_min, 1e-6) * ph))
            return px, py

        _, y0 = _xy(t_min, 0.0)
        cv2.line(canvas, (ml, y0), (ml + pw, y0), (185, 185, 185), 1, cv2.LINE_AA)

        if len(steps) >= 2:
            pts_area = np.array([_xy(t, v) for t, v in zip(t_vals, area_vals)], dtype=np.int32)
            pts_flux = np.array([_xy(t, v) for t, v in zip(t_vals, flux_vals)], dtype=np.int32)
            cv2.polylines(canvas, [pts_area], False, (205, 85, 35), 2, cv2.LINE_AA)
            cv2.polylines(canvas, [pts_flux], False, (45, 165, 55), 1, cv2.LINE_AA)
        for t, vf in zip(t_vals, flux_vals):
            cx, cy = _xy(float(t), float(vf))
            cv2.circle(canvas, (cx, cy), 3, (30, 145, 45), -1, cv2.LINE_AA)

        # X ekseni saat etiketleri ve kılavuz çizgileri
        if t_max - t_min >= 48.0:
            x_ticks = [float(h) for h in range(int(np.ceil(t_min / 24.0)) * 24, int(t_max) + 1, 24)]
            x_fmt = "{:.0f}h"
        else:
            x_ticks = [float(h) for h in np.linspace(t_min, t_max, 6)]
            x_fmt = "{:.1f}h"
        for xt in x_ticks:
            tx, _ = _xy(xt, v_min)
            cv2.line(canvas, (tx, mt + ph), (tx, mt + ph + 5), (90, 90, 90), 1)
            lbl = x_fmt.format(xt)
            cv2.putText(
                canvas,
                lbl,
                (tx - 4 * len(lbl), mt + ph + 20),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.40,
                (55, 55, 55),
                1,
                cv2.LINE_AA,
            )

        for yt in np.linspace(v_min, v_max, 5):
            _, py = _xy(t_min, float(yt))
            cv2.line(canvas, (ml - 5, py), (ml, py), (90, 90, 90), 1)
            cv2.putText(canvas, f"{yt:+.0f}", (16, py + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (55, 55, 55), 1, cv2.LINE_AA)
    else:
        agree_mean = 100.0

    cv2.putText(
        canvas,
        f"ADR-04 / F03 Polygonal Green Theorem Verification ({plant_label})",
        (ml, 34),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (25, 25, 25),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        canvas,
        f"Blue Line: Area Integral sum(div V dA) [px^2/h] | Green Dots: B-Spline Contour Flux oint(u dy - v dx) | "
        f"Mean Agreement: {agree_mean:.2f}% (Target >= 95%)",
        (ml, 56),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.41,
        (65, 65, 65),
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        canvas,
        "Elapsed Time [hours]",
        (ml + pw // 2 - 70, h_img - 14),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.46,
        (40, 40, 40),
        1,
        cv2.LINE_AA,
    )
    return safe_imwrite(out_png, canvas)


def _draw_dashed_line(
    canvas: np.ndarray,
    p0: tuple[int, int],
    p1: tuple[int, int],
    color: tuple[int, int, int],
    thickness: int = 1,
    dash_px: int = 8,
) -> None:
    """Bölüm 4.1 M03: Gece boşluklarını sirkadiyen grafikte kesikli çizgi ile gösterir."""
    dist = float(np.hypot(p1[0] - p0[0], p1[1] - p0[1]))
    if dist < 1.0:
        return
    n_seg = max(1, int(dist // (2 * dash_px)))
    for i in range(n_seg + 1):
        t_start = min(1.0, (2 * i * dash_px) / dist)
        t_end = min(1.0, ((2 * i + 1) * dash_px) / dist)
        if t_end <= t_start:
            continue
        xa = int(round(p0[0] + t_start * (p1[0] - p0[0])))
        ya = int(round(p0[1] + t_start * (p1[1] - p0[1])))
        xb = int(round(p0[0] + t_end * (p1[0] - p0[0])))
        yb = int(round(p0[1] + t_end * (p1[1] - p0[1])))
        cv2.line(canvas, (xa, ya), (xb, yb), color, thickness, cv2.LINE_AA)


def render_24h_isophase_circadian_curve_png(
    rgbd_report: MVPSequenceReport,
    rgb_report: MVPSequenceReport | None,
    out_png: Path,
) -> Path:
    """Hafta 5 MVP Görsel Çıktı 3: KOMATSUNA 4B Sirkadiyen Eğri + Aberystwyth Gece Boşluklu 24sa Eş-Faz Eğrisi."""
    has_rgb = rgb_report is not None and (len(rgb_report.steps) > 0 or len(rgb_report.isophase_24h_steps) > 0)
    w_img = 1080
    h_img = 680 if has_rgb else 440
    canvas = np.full((h_img, w_img, 3), 252, dtype=np.uint8)
    ml, mr = 88, 42
    pw = w_img - ml - mr

    # Üst Panel: KOMATSUNA 4B (RGB-D) 10-Günlük Sirkadiyen Dalga + 24sa Eş-Faz Net Büyüme
    mt1, ph1 = 68, (240 if has_rgb else 300)
    steps1 = rgbd_report.steps
    max_h1 = max((s.timestamp_mid_hours for s in steps1), default=240.0)
    max_h1 = max(max_h1, 24.0)
    for day in range(int(np.ceil(max_h1 / 24.0))):
        if day % 2 == 1:
            x0 = int(ml + (day * 24.0 / max_h1) * pw)
            x1 = int(ml + min(1.0, (day + 1) * 24.0 / max_h1) * pw)
            cv2.rectangle(canvas, (x0, mt1), (x1, mt1 + ph1), (240, 244, 248), -1)

    cv2.rectangle(canvas, (ml, mt1), (ml + pw, mt1 + ph1), (90, 90, 90), 1)
    if steps1:
        v2d = np.array([s.div_2d_mean_per_h for s in steps1], dtype=np.float64)
        v4d = np.array([s.div_4d_true_mean_per_h for s in steps1], dtype=np.float64)
        v24 = np.array([s.rolling_24h_div_4d_per_h for s in steps1], dtype=np.float64)
        ts1 = np.array([s.timestamp_mid_hours for s in steps1], dtype=np.float64)
        vmin1 = float(min(-0.03, np.percentile(np.concatenate([v2d, v4d]), 3) - 0.01))
        vmax1 = float(max(0.06, np.percentile(np.concatenate([v2d, v4d]), 97) + 0.01))

        def _xy1(tv: float, yv: float) -> tuple[int, int]:
            px = int(round(ml + (tv / max_h1) * pw))
            py = int(round(mt1 + ph1 - (np.clip(yv, vmin1, vmax1) - vmin1) / max(vmax1 - vmin1, 1e-6) * ph1))
            return px, py

        _, yz1 = _xy1(0.0, 0.0)
        cv2.line(canvas, (ml, yz1), (ml + pw, yz1), (180, 180, 180), 1, cv2.LINE_AA)
        if len(steps1) >= 2:
            p_2d = np.array([_xy1(t, v) for t, v in zip(ts1, v2d)], dtype=np.int32)
            p_4d = np.array([_xy1(t, v) for t, v in zip(ts1, v4d)], dtype=np.int32)
            p_24 = np.array([_xy1(t, v) for t, v in zip(ts1, v24)], dtype=np.int32)
            cv2.polylines(canvas, [p_2d], False, (185, 135, 95), 1, cv2.LINE_AA)
            cv2.polylines(canvas, [p_4d], False, (55, 160, 45), 2, cv2.LINE_AA)
            cv2.polylines(canvas, [p_24], False, (35, 55, 210), 2, cv2.LINE_AA)
        for day_t in range(0, int(max_h1) + 1, 24):
            tx, _ = _xy1(float(day_t), vmin1)
            cv2.putText(canvas, f"{day_t}h", (tx - 12, mt1 + ph1 + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (55, 55, 55), 1, cv2.LINE_AA)
        for yt in np.linspace(vmin1, vmax1, 4):
            _, py = _xy1(0.0, float(yt))
            cv2.putText(canvas, f"{yt:+.3f}", (14, py + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (55, 55, 55), 1, cv2.LINE_AA)

    cv2.putText(
        canvas,
        f"Week 5 End-to-End MVP: 24-Hour Iso-Phase & Circadian Growth Curves (Engine: {rgbd_report.engine_name})",
        (ml, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.63,
        (25, 25, 25),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        canvas,
        f"Top ({rgbd_report.plant_id} RGB-D): Blue=2D Div | Green=4D True Div | Red=24h Iso-Phase Net Growth "
        f"(Mean={rgbd_report.mean_isophase_24h_div_per_h:+.4f} h^-1)",
        (ml, 53),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.42,
        (60, 60, 60),
        1,
        cv2.LINE_AA,
    )

    # Alt Panel: Aberystwyth Saf RGB (Gece boşluklarında kesikli çizgi + It -> It+24sa Eş-Faz Net Büyüme)
    if has_rgb and rgb_report is not None:
        mt2, ph2 = mt1 + ph1 + 68, 225
        cv2.putText(
            canvas,
            f"Bottom ({rgb_report.plant_id} RGB w/ Night Gap): Solid=Daytime Steps | Dashed=Skipped Night Gap (M01 Fail-Safe) "
            f"| Red Diamond=Direct It->It+24h Iso-Phase ({rgb_report.mean_isophase_24h_div_per_h:+.4f} h^-1)",
            (ml, mt2 - 14),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.39,
            (55, 55, 55),
            1,
            cv2.LINE_AA,
        )
        cv2.rectangle(canvas, (ml, mt2), (ml + pw, mt2 + ph2), (90, 90, 90), 1)
        all_t2 = (
            [s.timestamp_mid_hours for s in rgb_report.steps]
            + [s.timestamp_t1_hours for s in rgb_report.isophase_24h_steps]
            + [sk.timestamp_t1_hours for sk in rgb_report.skipped_steps]
        )
        max_h2 = max(max(all_t2, default=25.0), 24.5)
        vals2 = [s.div_2d_mean_per_h for s in rgb_report.steps] + [
            s.div_2d_mean_per_h for s in rgb_report.isophase_24h_steps
        ]
        vmin2 = float(min(-0.04, min(vals2, default=-0.02) - 0.015))
        vmax2 = float(max(0.06, max(vals2, default=0.03) + 0.015))

        def _xy2(tv: float, yv: float) -> tuple[int, int]:
            px = int(round(ml + (tv / max_h2) * pw))
            py = int(round(mt2 + ph2 - (np.clip(yv, vmin2, vmax2) - vmin2) / max(vmax2 - vmin2, 1e-6) * ph2))
            return px, py

        # Büyük (> 6 saat) gece ve seyrek çekim boşluklarını arka plan şeridiyle açıkça işaretle
        large_gaps = [
            sk for sk in rgb_report.skipped_steps if (sk.timestamp_t1_hours - sk.timestamp_t_hours) >= 6.0
        ]
        for g_idx, sk in enumerate(large_gaps):
            gx0, _ = _xy2(sk.timestamp_t_hours, vmin2)
            gx1, _ = _xy2(sk.timestamp_t1_hours, vmin2)
            gap_dur = sk.timestamp_t1_hours - sk.timestamp_t_hours
            is_night_band = g_idx == 0
            band_color = (232, 236, 245) if is_night_band else (243, 244, 246)
            cv2.rectangle(canvas, (gx0 + 1, mt2 + 1), (max(gx0 + 2, gx1 - 1), mt2 + ph2 - 1), band_color, -1)
            cv2.line(canvas, (gx0, mt2), (gx0, mt2 + ph2), (195, 200, 210), 1)
            cv2.line(canvas, (gx1, mt2), (gx1, mt2 + ph2), (195, 200, 210), 1)
            band_lbl = f"Night Gap ({gap_dur:.1f}h, Skipped)" if is_night_band else f"Sparse Gap ({gap_dur:.1f}h, Skipped)"
            if gx1 - gx0 >= 120:
                cv2.putText(
                    canvas,
                    band_lbl,
                    (gx0 + max(8, (gx1 - gx0 - 7 * len(band_lbl)) // 2), mt2 + 22),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.38,
                    (95, 100, 120),
                    1,
                    cv2.LINE_AA,
                )
        cv2.rectangle(canvas, (ml, mt2), (ml + pw, mt2 + ph2), (90, 90, 90), 1)

        _, yz2 = _xy2(0.0, 0.0)
        cv2.line(canvas, (ml, yz2), (ml + pw, yz2), (180, 180, 180), 1, cv2.LINE_AA)
        for i, st in enumerate(rgb_report.steps):
            p_cur = _xy2(st.timestamp_mid_hours, st.div_2d_mean_per_h)
            cv2.circle(canvas, p_cur, 4, (45, 145, 65), -1, cv2.LINE_AA)
            if i > 0:
                p_prev = _xy2(rgb_report.steps[i - 1].timestamp_mid_hours, rgb_report.steps[i - 1].div_2d_mean_per_h)
                gap_span = st.timestamp_t_hours - rgb_report.steps[i - 1].timestamp_t1_hours
                if gap_span >= 6.0:
                    _draw_dashed_line(canvas, p_prev, p_cur, (110, 115, 135), thickness=2, dash_px=9)
                elif st.had_preceding_night_gap or gap_span > 0.6:
                    _draw_dashed_line(canvas, p_prev, p_cur, (150, 165, 150), thickness=1, dash_px=4)
                else:
                    cv2.line(canvas, p_prev, p_cur, (45, 145, 65), 2, cv2.LINE_AA)

        for iso_st in rgb_report.isophase_24h_steps:
            px_i, py_i = _xy2(iso_st.timestamp_t1_hours, iso_st.div_2d_mean_per_h)
            diamond = np.array([[px_i, py_i - 6], [px_i + 6, py_i], [px_i, py_i + 6], [px_i - 6, py_i]], dtype=np.int32)
            cv2.fillConvexPoly(canvas, diamond, (30, 45, 215), cv2.LINE_AA)
            cv2.line(canvas, (ml, py_i), (px_i, py_i), (30, 45, 215), 1, cv2.LINE_AA)

        for ht in np.linspace(0.0, max_h2, 6):
            tx, _ = _xy2(float(ht), vmin2)
            cv2.putText(canvas, f"{ht:.1f}h", (tx - 14, mt2 + ph2 + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (55, 55, 55), 1, cv2.LINE_AA)
        for yt in np.linspace(vmin2, vmax2, 4):
            _, py = _xy2(0.0, float(yt))
            cv2.putText(canvas, f"{yt:+.3f}", (14, py + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (55, 55, 55), 1, cv2.LINE_AA)

    return safe_imwrite(out_png, canvas)


def run_plant_mvp_sequence(
    plant_dir: Path,
    dataset_name: str = "komatsuna",
    modality: Literal["RGB", "RGB-D", "NIR"] = "RGB-D",
    expected_period_hours: float = 4.0,
    flow_method: Literal["tvl1", "farneback", "r03_dis"] = "tvl1",
    seed: int = 42,
    focal_length_px: float = 580.0,
    step: int = 1,
    m01_config: M01Config | None = None,
    max_input_dim: int | None = None,
) -> MVPSequenceReport:
    """Seçilen bir bitki klasörünü M01 -> M02 -> M03 sözleşmeleri üzerinden uçtan uca koşturur."""
    np.random.seed(seed)
    cv2.setRNGSeed(seed)

    cfg = m01_config or M01Config(
        enable_alignment=True,
        depth_border_erosion_px=3,
        anchor_relative_depth=False,
        pre_flow_roi_isolation=True,
    )
    m01 = M01Preprocessor(cfg)
    if flow_method == "r03_dis":
        from verification.week6_method_b_r03 import R03DisOpticalFlowEngine

        base_m02: OpticalFlowEngineBase = R03DisOpticalFlowEngine(with_confidence=True)
        resolved_engine_name = "method_b_r03_dis"
    elif flow_method == "farneback":
        base_m02 = FarnebackEngine()
        resolved_engine_name = base_m02.method_name
    else:
        base_m02 = TVL1Engine()
        resolved_engine_name = base_m02.method_name
    m02 = SceneFlow4DM02Adapter(base_engine=base_m02, focal_length_px=focal_length_px)
    m03 = MVP4DKinematicsAnalyzer(smooth_sigma=2.0, focal_length_px=focal_length_px)

    loader = PlantSequenceLoader(
        plant_dir=plant_dir,
        dataset_name=dataset_name,
        expected_period_hours=expected_period_hours,
        modality=modality,
    )
    seq_m01 = run_m01_timeseries(
        loader,
        preprocessor=m01,
        mode="consecutive",
        step=step,
        max_input_dim=max_input_dim,
    )
    skipped_t0s = {round(sk.timestamp_t_hours, 3) for sk in seq_m01.skipped_steps}

    steps: list[MVPStepRecord] = []
    rep_m01: M01Output | None = None
    rep_m02: M02Output | None = None
    rep_m03: M03Output | None = None
    rep_green: GreenContourResult | None = None
    mid_target_idx = max(0, len(seq_m01.valid_outputs) // 2)

    for idx, (pair, m01_out) in enumerate(seq_m01.valid_outputs):
        m02_out = m02.compute_flow(m01_out)
        m03_out = m03.analyze(m01_out, m02_out)
        green_res = compute_polygonal_green_boundary_flux(
            m02_out.displacement_px,
            m01_out.mask_t,
            confidence_map=m02_out.confidence_map,
            dt_hours=m02_out.dt_hours,
            smooth_sigma=2.5,
        )

        eval_mask = m01_out.eroded_mask_t > 0 if np.count_nonzero(m01_out.eroded_mask_t) >= 16 else (m01_out.mask_t > 0)
        div_2d_mean = float(np.mean(m03_out.divergence_2d[eval_mask])) if np.any(eval_mask) else 0.0
        curl_mean = float(np.mean(m03_out.curl_z[eval_mask])) if np.any(eval_mask) else 0.0

        mean_dz = (
            float(np.mean(m02_out.delta_z_lag_mm[eval_mask]))
            if (m02_out.delta_z_lag_mm is not None and np.any(eval_mask))
            else 0.0
        )
        persp_term = (2.0 * mean_dz) / (max(seq_m01.reference_z0_mm, 1.0) * max(m02_out.dt_hours, 1e-6))
        tilt_term = 0.0
        tilt_deg_t = 0.0
        if m02_out.cos_theta_t is not None and m02_out.cos_theta_t1 is not None:
            tilt_term = -float(
                (np.log(max(m02_out.cos_theta_t1, 1e-4)) - np.log(max(m02_out.cos_theta_t, 1e-4)))
                / max(m02_out.dt_hours, 1e-6)
            )
            tilt_deg_t = float(np.rad2deg(np.arccos(np.clip(m02_out.cos_theta_t, -1.0, 1.0))))

        had_gap = False
        if idx > 0:
            prev_t1 = seq_m01.valid_outputs[idx - 1][0].timestamp_t1_hours
            if pair.timestamp_t_hours - prev_t1 > 2.0 * expected_period_hours or round(prev_t1, 3) in skipped_t0s:
                had_gap = True

        steps.append(
            MVPStepRecord(
                plant_id=loader.plant_id,
                frame_id_t=pair.frame_id_t,
                frame_id_t1=pair.frame_id_t1,
                timestamp_t_hours=round(pair.timestamp_t_hours, 4),
                timestamp_t1_hours=round(pair.timestamp_t1_hours, 4),
                timestamp_mid_hours=round(0.5 * (pair.timestamp_t_hours + pair.timestamp_t1_hours), 4),
                dt_hours=round(pair.dt_hours, 4),
                div_2d_mean_per_h=round(div_2d_mean, 6),
                div_4d_true_mean_per_h=round(m03_out.mean_growth_rate, 6),
                perspective_term_per_h=round(persp_term, 6),
                tilt_term_per_h=round(tilt_term, 6),
                curl_abs_mean_per_h=round(curl_mean, 6),
                green_area_integral=round(green_res.area_integral_px2_per_h, 4),
                green_boundary_flux=round(green_res.boundary_flux_px2_per_h, 4),
                green_boundary_growth_per_h=round(green_res.growth_rate_from_boundary_per_h, 6),
                green_agreement_ratio=round(green_res.agreement_ratio, 5),
                reliable_pixel_ratio=round(m03_out.reliable_pixel_ratio, 4),
                mean_delta_z_lag_mm=round(mean_dz, 4),
                tilt_deg_t=round(tilt_deg_t, 2),
                z0_ref_mm=round(seq_m01.reference_z0_mm, 2),
                had_preceding_night_gap=had_gap,
                warnings=list(m03_out.warnings),
            )
        )
        if idx == mid_target_idx or rep_m01 is None:
            rep_m01, rep_m02, rep_m03, rep_green = m01_out, m02_out, m03_out, green_res

    # 24 saatlik kayan pencere (kesintisiz serilerde) + doğrudan It -> It+24sa eş-faz çiftleri (gece boşluklu serilerde)
    k_win = max(1, int(round(24.0 / max(expected_period_hours * step, 0.25))))
    divs_2d_arr = np.array([s.div_2d_mean_per_h for s in steps], dtype=np.float64)
    divs_4d_arr = np.array([s.div_4d_true_mean_per_h for s in steps], dtype=np.float64)
    for i, st in enumerate(steps):
        w0 = max(0, i - k_win + 1)
        win_2d = divs_2d_arr[w0 : i + 1]
        win_4d = divs_4d_arr[w0 : i + 1]
        m24 = float(np.mean(win_4d))
        m2d_24 = float(np.mean(win_2d))
        a_sirk = float(np.sqrt((2.0 / max(len(win_2d), 1)) * np.sum((win_2d - m2d_24) ** 2)))
        st.rolling_24h_div_4d_per_h = round(m24, 6)
        st.circadian_amplitude_per_h = round(a_sirk, 6)

    # Doğrudan It -> It+24sa eş-faz çiftleri (ADR-03 & Bölüm 4.1 M03)
    iso_steps: list[MVPStepRecord] = []
    iso_m01 = run_m01_timeseries(loader, preprocessor=m01, mode="isophase_24h", max_input_dim=max_input_dim)
    for pair_iso, out1_iso in iso_m01.valid_outputs:
        out2_iso = m02.compute_flow(out1_iso)
        out3_iso = m03.analyze(out1_iso, out2_iso)
        green_iso = compute_polygonal_green_boundary_flux(
            out2_iso.displacement_px,
            out1_iso.mask_t,
            confidence_map=out2_iso.confidence_map,
            dt_hours=out2_iso.dt_hours,
            smooth_sigma=2.5,
        )
        eval_m = out1_iso.eroded_mask_t > 0 if np.count_nonzero(out1_iso.eroded_mask_t) >= 16 else (out1_iso.mask_t > 0)
        d2_iso = float(np.mean(out3_iso.divergence_2d[eval_m])) if np.any(eval_m) else 0.0
        iso_steps.append(
            MVPStepRecord(
                plant_id=loader.plant_id,
                frame_id_t=pair_iso.frame_id_t,
                frame_id_t1=pair_iso.frame_id_t1,
                timestamp_t_hours=round(pair_iso.timestamp_t_hours, 4),
                timestamp_t1_hours=round(pair_iso.timestamp_t1_hours, 4),
                timestamp_mid_hours=round(0.5 * (pair_iso.timestamp_t_hours + pair_iso.timestamp_t1_hours), 4),
                dt_hours=round(pair_iso.dt_hours, 4),
                div_2d_mean_per_h=round(d2_iso, 6),
                div_4d_true_mean_per_h=round(out3_iso.mean_growth_rate, 6),
                perspective_term_per_h=0.0,
                tilt_term_per_h=0.0,
                curl_abs_mean_per_h=0.0,
                green_area_integral=round(green_iso.area_integral_px2_per_h, 4),
                green_boundary_flux=round(green_iso.boundary_flux_px2_per_h, 4),
                green_boundary_growth_per_h=round(green_iso.growth_rate_from_boundary_per_h, 6),
                green_agreement_ratio=round(green_iso.agreement_ratio, 5),
                reliable_pixel_ratio=round(out3_iso.reliable_pixel_ratio, 4),
                mean_delta_z_lag_mm=0.0,
                tilt_deg_t=0.0,
                z0_ref_mm=round(iso_m01.reference_z0_mm, 2),
                warnings=list(out3_iso.warnings),
            )
        )

    all_green = [s.green_agreement_ratio for s in steps] or [s.green_agreement_ratio for s in iso_steps]
    mean_green = float(np.mean(all_green)) if all_green else 1.0
    mean_d2 = float(np.mean(divs_2d_arr)) if len(divs_2d_arr) else 0.0
    mean_d4 = float(np.mean(divs_4d_arr)) if len(divs_4d_arr) else 0.0
    if iso_steps:
        mean_iso24 = float(np.mean([s.div_4d_true_mean_per_h for s in iso_steps]))
    elif steps:
        mean_iso24 = float(np.mean([s.rolling_24h_div_4d_per_h for s in steps]))
    else:
        mean_iso24 = 0.0

    return MVPSequenceReport(
        dataset_name=dataset_name,
        plant_id=loader.plant_id,
        modality=modality,
        engine_name=resolved_engine_name,
        seed=seed,
        reference_z0_mm=round(seq_m01.reference_z0_mm, 2),
        steps=steps,
        isophase_24h_steps=iso_steps,
        skipped_steps=seq_m01.skipped_steps,
        mean_green_agreement_ratio=round(mean_green, 5),
        passed_green_95pct_gate=bool(mean_green >= 0.95),
        mean_div_2d_per_h=round(mean_d2, 6),
        mean_div_4d_per_h=round(mean_d4, 6),
        mean_isophase_24h_div_per_h=round(mean_iso24, 6),
        representative_m01=rep_m01,
        representative_m02=rep_m02,
        representative_m03=rep_m03,
        representative_green=rep_green,
    )


def get_hardware_summary() -> dict[str, Any]:
    """Q01 şeffaflığı için gecikme ölçümünün alındığı donanım (CPU modeli ve çekirdek sayısı) özetini döndürür."""
    cpu_name = ""
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            ) as key:
                val, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                cpu_name = str(val).strip()
        except OSError:
            cpu_name = ""
    if not cpu_name:
        cpu_name = (platform.processor() or platform.machine() or "unknown_cpu").strip()
    return {
        "cpu_model": cpu_name,
        "logical_cores": int(os.cpu_count() or 1),
        "os_platform": f"{platform.system()} {platform.release()}",
        "q01_reference_spec": "Tek GPU / 8-cekirdek CPU uzerinde p95 <= 1.8 sn/cift (Rapor Bolum 3.1 Q01)",
    }


def benchmark_q01_hd_latency(
    base_img_t: np.ndarray,
    base_img_t1: np.ndarray,
    num_runs: int = 5,
    flow_method: Literal["tvl1", "farneback", "r03_dis"] = "farneback",
) -> dict[str, Any]:
    """Q01 Kalite Kısıtı: 1024x1024 px çözünürlükte M01 -> M02 -> M03 uçtan uca gecikme ölçümü (p95 <= 1.8 sn)."""
    hd_t = cv2.resize(base_img_t, (1024, 1024), interpolation=cv2.INTER_LINEAR)
    hd_t1 = cv2.resize(base_img_t1, (1024, 1024), interpolation=cv2.INTER_LINEAR)

    m01 = M01Preprocessor(M01Config(enable_alignment=False, pre_flow_roi_isolation=True))
    if flow_method == "r03_dis":
        from verification.week6_method_b_r03 import R03DisOpticalFlowEngine

        eng: OpticalFlowEngineBase = R03DisOpticalFlowEngine(with_confidence=False)
    elif flow_method == "tvl1":
        eng = TVL1Engine(with_confidence=False)
    else:
        eng = FarnebackEngine(with_confidence=True)
    m02 = SceneFlow4DM02Adapter(base_engine=eng)
    m03 = MVP4DKinematicsAnalyzer(smooth_sigma=2.0)

    pair = RawFramePair(
        dataset_name="q01_hd_benchmark",
        plant_id="hd_1024",
        img_t=hd_t,
        img_t1=hd_t1,
        timestamp_t_hours=0.0,
        timestamp_t1_hours=1.0,
        expected_period_hours=1.0,
    )
    # Isınma (JIT/önbellek) turu
    o1 = m01.process(pair)
    o2 = m02.compute_flow(o1)
    _ = m03.analyze(o1, o2)

    durations: list[float] = []
    for _ in range(max(1, num_runs)):
        t0 = time.perf_counter()
        out1 = m01.process(pair)
        out2 = m02.compute_flow(out1)
        _ = m03.analyze(out1, out2)
        durations.append(time.perf_counter() - t0)

    p95 = float(np.percentile(durations, 95))
    mean_s = float(np.mean(durations))
    hw = get_hardware_summary()
    return {
        "resolution": [1024, 1024],
        "engine": flow_method,
        "num_runs": len(durations),
        "mean_seconds_per_pair": round(mean_s, 4),
        "p95_seconds_per_pair": round(p95, 4),
        "passed_q01_le_1_8s": bool(p95 <= 1.80),
        "hardware": hw,
    }
