"""Hafta 4: 4B Sahne Akışı (Lagrangian dz + RANSAC Yaprak Düzlemi) ve T-VER-01-4D Doğrulama Paketi.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar (T-VER-01 4B Doğrulama & M01->M02 4B Köprü Doğrulaması)
Kapsanan Denklemler & Bölümler (Rapor Bölüm 1.2, 3.2, 4.2 ADR-03 & 5.1 Adım 4):
    1. Metrik RANSAC Yaprak Düzlemi:
       X_mm = (x - cx) * z0 / f_px, Y_mm = (y - cy) * z0 / f_px
       Z_mm(X, Y) = a_m * X_mm + b_m * Y_mm + c_m  =>  cos(theta) = 1 / sqrt(1 + a_m^2 + b_m^2)
    2. Lagrangian Eksenel Derinlik Farkı:
       dz_Lag(x, y) = Z_{t+1}(x + dx, y + dy) - Z_t(x, y)
    3. Perspektif ve Eğim Düzeltmeli Gerçek 4B Diverjans [saat^-1]:
       (div V)_gercek = div V_2B + (2 * dz_Lag) / (z0 * dt) - Delta(ln cos(theta)) / dt
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from common.contracts import M01Output, M02Output
from verification.synthetic_simulator import (
    compute_divergence_wls_affine,
    compute_leaf_centroid,
)


@dataclass(slots=True)
class PlaneFitResult:
    """Metrik [mm] uzayda RANSAC yaprak düzlemi uydurma çıktısı."""

    slope_ax: float
    slope_by: float
    intercept_c_mm: float
    cos_theta: float
    tilt_deg: float
    inlier_ratio: float
    plane_depth_mm: np.ndarray


@dataclass(slots=True)
class Kinematics4DStepMetrics:
    """Tek bir (t -> t+1) zaman adımında 2B vs 4B düzeltmeli kinematik özet."""

    div_2d_per_hour: float
    perspective_term_per_hour: float
    tilt_term_per_hour: float
    div_4d_true_per_hour: float
    curl_abs_mean_per_hour: float
    mean_delta_z_lag_mm: float
    z0_mm: float
    cos_theta_t: float
    cos_theta_t1: float
    tilt_deg_t: float
    tilt_deg_t1: float


@dataclass(slots=True)
class Synthetic4DPairSample:
    """T-VER-01-4D: Bilinen 3B büyüme, sarkma (dz) ve eğilme (theta) içeren sentetik RGB-D çifti."""

    sample_id: str
    img_t: np.ndarray
    img_t1: np.ndarray
    depth_t_mm: np.ndarray
    depth_t1_mm: np.ndarray
    mask_t: np.ndarray
    mask_t1: np.ndarray
    gt_flow_2d_px: np.ndarray
    true_alpha: float
    true_growth_div_per_hour: float
    droop_dz_mm: float
    tilt_deg_t: float
    tilt_deg_t1: float
    z0_mm: float
    focal_length_px: float
    dt_hours: float = 1.0


def fit_leaf_plane_ransac(
    depth_mm: np.ndarray,
    plant_mask: np.ndarray,
    z0_mm: float = 530.0,
    focal_length_px: float = 580.0,
    inlier_threshold_mm: float = 4.0,
    num_iterations: int = 120,
    seed: int = 42,
) -> PlaneFitResult:
    """Bölüm 3.2 & ADR-03: Geçerli yaprak derinlik piksellerine metrik RANSAC düzlemi uydurur.

    Piksel koordinatları (x, y), iğne-deliği (pinhole) kamera modeliyle milimetre (X_mm, Y_mm)
    uzayına çevrilerek boyutsuz eğimler (a_m = dZ/dX, b_m = dZ/dY) ve cos(theta) hesaplanır.
    """
    h, w = depth_mm.shape[:2]
    valid = (plant_mask > 0) & np.isfinite(depth_mm) & (depth_mm > 0.0)
    ys, xs = np.nonzero(valid)

    if xs.size < 12:
        fallback_plane = np.where(plant_mask > 0, float(z0_mm), 0.0).astype(np.float32)
        return PlaneFitResult(
            slope_ax=0.0,
            slope_by=0.0,
            intercept_c_mm=float(z0_mm),
            cos_theta=1.0,
            tilt_deg=0.0,
            inlier_ratio=0.0,
            plane_depth_mm=fallback_plane,
        )

    cx, cy = compute_leaf_centroid(plant_mask)
    mm_per_px = float(z0_mm) / max(float(focal_length_px), 1.0)
    x_mm = (xs.astype(np.float64) - cx) * mm_per_px
    y_mm = (ys.astype(np.float64) - cy) * mm_per_px
    z_vals = depth_mm[ys, xs].astype(np.float64)

    n_pts = xs.size
    rng = np.random.default_rng(seed)
    best_inliers: np.ndarray | None = None
    best_count = -1

    # Hızlı vektörel RANSAC döngüsü
    sample_pool = min(n_pts, 1200)
    if n_pts > sample_pool:
        sub_idx = rng.choice(n_pts, size=sample_pool, replace=False)
        x_sub, y_sub, z_sub = x_mm[sub_idx], y_mm[sub_idx], z_vals[sub_idx]
    else:
        x_sub, y_sub, z_sub = x_mm, y_mm, z_vals

    n_sub = x_sub.size
    for _ in range(num_iterations):
        tri = rng.choice(n_sub, size=3, replace=False)
        p_mat = np.column_stack([x_sub[tri], y_sub[tri], np.ones(3, dtype=np.float64)])
        if abs(np.linalg.det(p_mat)) < 1e-4:
            continue
        params = np.linalg.solve(p_mat, z_sub[tri])
        # Fiziksel yaprak eğimi sınırı (< ~75 derece => sqrt(a^2+b^2) < 3.7)
        if np.hypot(params[0], params[1]) > 3.7:
            continue
        pred_sub = params[0] * x_sub + params[1] * y_sub + params[2]
        inl = np.abs(z_sub - pred_sub) <= inlier_threshold_mm
        cnt = int(np.count_nonzero(inl))
        if cnt > best_count:
            best_count = cnt
            pred_all = params[0] * x_mm + params[1] * y_mm + params[2]
            best_inliers = np.abs(z_vals - pred_all) <= inlier_threshold_mm

    design_all = np.column_stack([x_mm, y_mm, np.ones_like(x_mm)])
    if best_inliers is not None and int(np.count_nonzero(best_inliers)) >= 9:
        sol, _, _, _ = np.linalg.lstsq(design_all[best_inliers], z_vals[best_inliers], rcond=None)
        inlier_ratio = float(np.mean(best_inliers))
    else:
        sol, _, _, _ = np.linalg.lstsq(design_all, z_vals, rcond=None)
        inlier_ratio = 1.0

    a_m, b_m, c_m = float(sol[0]), float(sol[1]), float(sol[2])
    cos_th = float(1.0 / np.sqrt(1.0 + a_m * a_m + b_m * b_m))
    tilt_deg = float(np.rad2deg(np.arccos(np.clip(cos_th, -1.0, 1.0))))

    grid_y, grid_x = np.mgrid[0:h, 0:w].astype(np.float64)
    full_x_mm = (grid_x - cx) * mm_per_px
    full_y_mm = (grid_y - cy) * mm_per_px
    plane_full = (a_m * full_x_mm + b_m * full_y_mm + c_m).astype(np.float32)
    plane_masked = np.where(plant_mask > 0, np.maximum(plane_full, 0.0), 0.0).astype(np.float32)

    return PlaneFitResult(
        slope_ax=a_m,
        slope_by=b_m,
        intercept_c_mm=c_m,
        cos_theta=cos_th,
        tilt_deg=tilt_deg,
        inlier_ratio=inlier_ratio,
        plane_depth_mm=plane_masked,
    )


def compute_lagrangian_delta_z(
    plane_t: PlaneFitResult,
    plane_t1: PlaneFitResult,
    displacement_px: np.ndarray,
    mask_t: np.ndarray,
    z0_mm: float = 530.0,
    focal_length_px: float = 580.0,
    mask_t1: np.ndarray | None = None,
) -> np.ndarray:
    """Bölüm 3.2: Akışla takip edilen materyal noktanın RANSAC düzeltmeli Lagrangian derinlik farkı.

    Eulerian Z_{t+1}(x, y) - Z_t(x, y) yerine materyal noktanın yeni konumundaki
    Z_{t+1}(x + dx, y + dy) - Z_t(x, y) farkını analitik düzlem denklemi üzerinden
    sensör deliklerinden etkilenmeden hesaplar.
    """
    h, w = mask_t.shape[:2]
    grid_y, grid_x = np.mgrid[0:h, 0:w].astype(np.float64)
    mm_per_px = float(z0_mm) / max(float(focal_length_px), 1.0)

    cx0, cy0 = compute_leaf_centroid(mask_t)
    cx1, cy1 = compute_leaf_centroid(mask_t1 if mask_t1 is not None else mask_t)

    # t anında (x, y) noktasının RANSAC düzlemi üzerindeki derinliği Z_t(x, y)
    x0_mm = (grid_x - cx0) * mm_per_px
    y0_mm = (grid_y - cy0) * mm_per_px
    z_t = plane_t.slope_ax * x0_mm + plane_t.slope_by * y0_mm + plane_t.intercept_c_mm

    # t+1 anında akışla taşınan (x + dx, y + dy) materyal noktasının derinliği Z_{t+1}(x + dx, y + dy)
    x_lag = grid_x + displacement_px[..., 0].astype(np.float64)
    y_lag = grid_y + displacement_px[..., 1].astype(np.float64)
    x1_mm = (x_lag - cx1) * mm_per_px
    y1_mm = (y_lag - cy1) * mm_per_px
    z_t1_lag = plane_t1.slope_ax * x1_mm + plane_t1.slope_by * y1_mm + plane_t1.intercept_c_mm

    dz_lag = np.where(mask_t > 0, z_t1_lag - z_t, 0.0).astype(np.float32)
    return dz_lag


def compute_4d_kinematics_step(
    m01_out: M01Output,
    m02_out: M02Output,
    focal_length_px: float = 580.0,
) -> Kinematics4DStepMetrics:
    """Bölüm 3.2 (Denklem 1 & 2): 2B hız alanı + 4B derinlik/eğim terimlerinden gerçek büyümeyi hesaplar."""
    eval_mask = m01_out.eroded_mask_t if np.count_nonzero(m01_out.eroded_mask_t) >= 16 else m01_out.mask_t
    valid = eval_mask > 0

    gray = np.clip(cv2.cvtColor(m01_out.norm_img_t, cv2.COLOR_RGB2GRAY) * 255.0, 0, 255).astype(np.float32)
    gx = cv2.Scharr(gray, cv2.CV_32F, 1, 0, scale=1.0 / 32.0)
    gy = cv2.Scharr(gray, cv2.CV_32F, 0, 1, scale=1.0 / 32.0)
    weights = (np.hypot(gx, gy) + 1.0) * np.clip(m02_out.confidence_map, 0.05, 1.0)

    div_2d = compute_divergence_wls_affine(
        m02_out.displacement_px,
        eval_mask,
        weights=weights,
        dt_hours=m02_out.dt_hours,
    )

    # Denklem 2: Açısal burkulma (Curl: |dv/dx - du/dy|) [saat^-1]
    u_vel = m02_out.velocity_field[..., 0].astype(np.float32)
    v_vel = m02_out.velocity_field[..., 1].astype(np.float32)
    dv_dx = cv2.Scharr(v_vel, cv2.CV_32F, 1, 0, scale=1.0 / 32.0)
    du_dy = cv2.Scharr(u_vel, cv2.CV_32F, 0, 1, scale=1.0 / 32.0)
    curl_abs = np.abs(dv_dx - du_dy)
    curl_mean = float(np.mean(curl_abs[valid])) if np.any(valid) else 0.0

    z0_mm = float(m01_out.diagnostics.get("sequence_z0_mm", m01_out.diagnostics.get("z0_mm", 530.0)))
    dt = max(float(m02_out.dt_hours), 1e-6)

    # M02Output içinde hazır 4B alanları varsa kullan; yoksa M01 derinlik haritalarından RANSAC ile çıkar
    if (
        m02_out.delta_z_lag_mm is not None
        and m02_out.cos_theta_t is not None
        and m02_out.cos_theta_t1 is not None
    ):
        mean_dz = float(np.mean(m02_out.delta_z_lag_mm[valid])) if np.any(valid) else 0.0
        cos_t = float(m02_out.cos_theta_t)
        cos_t1 = float(m02_out.cos_theta_t1)
        tilt_t = float(np.rad2deg(np.arccos(np.clip(cos_t, -1.0, 1.0))))
        tilt_t1 = float(np.rad2deg(np.arccos(np.clip(cos_t1, -1.0, 1.0))))
    elif m01_out.depth_t_mm is not None and m01_out.depth_t1_mm is not None:
        p_t = fit_leaf_plane_ransac(m01_out.depth_t_mm, m01_out.mask_t, z0_mm=z0_mm, focal_length_px=focal_length_px)
        p_t1 = fit_leaf_plane_ransac(
            m01_out.depth_t1_mm, m01_out.mask_t1, z0_mm=z0_mm, focal_length_px=focal_length_px
        )
        dz_map = compute_lagrangian_delta_z(
            p_t,
            p_t1,
            m02_out.displacement_px,
            m01_out.mask_t,
            z0_mm=z0_mm,
            focal_length_px=focal_length_px,
            mask_t1=m01_out.mask_t1,
        )
        mean_dz = float(np.mean(dz_map[valid])) if np.any(valid) else 0.0
        cos_t, cos_t1 = p_t.cos_theta, p_t1.cos_theta
        tilt_t, tilt_t1 = p_t.tilt_deg, p_t1.tilt_deg
    else:
        mean_dz = 0.0
        cos_t, cos_t1 = 1.0, 1.0
        tilt_t, tilt_t1 = 0.0, 0.0

    # Denklem 1: Perspektif ölçek terimi +2*dz_Lag/(z0*dt) ve eğim daralması -Delta(ln cos(theta))/dt
    persp_term = (2.0 * mean_dz) / (max(z0_mm, 1.0) * dt)
    d_ln_cos = (np.log(max(cos_t1, 1e-4)) - np.log(max(cos_t, 1e-4))) / dt
    tilt_correction_term = float(-d_ln_cos)
    div_4d = float(div_2d + persp_term + tilt_correction_term)

    return Kinematics4DStepMetrics(
        div_2d_per_hour=float(div_2d),
        perspective_term_per_hour=float(persp_term),
        tilt_term_per_hour=tilt_correction_term,
        div_4d_true_per_hour=div_4d,
        curl_abs_mean_per_hour=curl_mean,
        mean_delta_z_lag_mm=mean_dz,
        z0_mm=z0_mm,
        cos_theta_t=cos_t,
        cos_theta_t1=cos_t1,
        tilt_deg_t=tilt_t,
        tilt_deg_t1=tilt_t1,
    )


def generate_synthetic_4d_rgbd_pair(
    img_t: np.ndarray,
    mask_t: np.ndarray,
    true_alpha: float = 0.025,
    droop_dz_mm: float = 12.0,
    tilt_deg_t: float = 0.0,
    tilt_deg_t1: float = 12.0,
    z0_mm: float = 520.0,
    focal_length_px: float = 580.0,
    depth_noise_std_mm: float = 1.2,
    dt_hours: float = 1.0,
    seed: int = 42,
    sample_id: str = "syn4d_0000",
) -> Synthetic4DPairSample:
    """T-VER-01-4D: Pinhole perspektif sarkması (dz) ve yaprak eğilmesi (theta) içeren sentetik RGB-D çifti.

    Fiziksel Model (Rapor Bölüm 1.2 Soru 2 & Bölüm 3.2):
        - Yaprak gerçek yüzeyinde doğrusal (1 + true_alpha) oranında büyür (gerçek alansal hız = 2 * true_alpha / dt).
        - Eşzamanlı olarak üst kameradan droop_dz_mm kadar aşağı sarkar (Z: z0 -> z0 + dz) ve
          yatay düzlemden tilt_deg_t1 açısına eğilir.
        - İğne-deliği kamerada X ekseni ölçeği s_x = (1 + alpha) * z0 / (z0 + dz),
          Y ekseni ölçeği s_y = s_x * cos(theta_{t+1}) / cos(theta_t) olarak daralır.
        - Derinlik sensörüne gerçekçi Gauss gürültüsü ve rastgele Z <= 0 delikleri eklenir.
    """
    rng = np.random.default_rng(seed)
    h, w = img_t.shape[:2]
    bin_mask_t = (mask_t > 0).astype(np.uint8)
    cx, cy = compute_leaf_centroid(bin_mask_t)

    th0 = np.deg2rad(float(tilt_deg_t))
    th1 = np.deg2rad(float(tilt_deg_t1))
    persp_ratio = float(z0_mm) / float(z0_mm + droop_dz_mm)

    sx = (1.0 + float(true_alpha)) * persp_ratio
    sy = sx * (float(np.cos(th1)) / max(float(np.cos(th0)), 1e-4))

    # Merkez-odaklı 2B görünür dönüşüm (x' = cx + sx*(x - cx), y' = cy + sy*(y - cy))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    x_prime = cx + sx * (xx - cx)
    y_prime = cy + sy * (yy - cy)

    map_x = (cx + (xx - cx) / max(sx, 1e-5)).astype(np.float32)
    map_y = (cy + (yy - cy) / max(sy, 1e-5)).astype(np.float32)

    warped_img = cv2.remap(
        img_t.astype(np.float32),
        map_x,
        map_y,
        interpolation=cv2.INTER_LANCZOS4,
        borderMode=cv2.BORDER_REFLECT_101,
    )
    warped_mask_f = cv2.remap(
        bin_mask_t.astype(np.float32),
        map_x,
        map_y,
        interpolation=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0.0,
    )
    bin_mask_t1 = (warped_mask_f >= 0.5).astype(np.uint8)

    alpha_matte = cv2.GaussianBlur(warped_mask_f, (3, 3), 0.6)[..., None]
    composed = alpha_matte * warped_img + (1.0 - alpha_matte) * img_t.astype(np.float32)
    img_t1_u8 = np.clip(np.round(composed), 0, 255).astype(np.uint8)

    gt_flow = np.zeros((h, w, 2), dtype=np.float32)
    gt_flow[..., 0][bin_mask_t > 0] = (x_prime - xx)[bin_mask_t > 0].astype(np.float32)
    gt_flow[..., 1][bin_mask_t > 0] = (y_prime - yy)[bin_mask_t > 0].astype(np.float32)

    # Metrik RGB-D derinlik haritaları (hafif eğimli saksı/tabla arka planı z_soil ile gerçekçi derinlik gradyanı)
    mm_per_px = float(z0_mm) / float(focal_length_px)
    x_mm_0 = (xx - cx) * mm_per_px
    y_mm_0 = (yy - cy) * mm_per_px
    y_mm_1 = (yy - cy) * mm_per_px

    z_soil_plane = float(z0_mm + 55.0) + 0.12 * x_mm_0 + 0.08 * y_mm_0
    depth_t = z_soil_plane.copy()
    depth_t1 = z_soil_plane.copy()

    leaf_z0 = float(z0_mm) + np.tan(th0) * y_mm_0
    leaf_z1 = float(z0_mm + droop_dz_mm) + np.tan(th1) * y_mm_1
    depth_t[bin_mask_t > 0] = leaf_z0[bin_mask_t > 0]
    depth_t1[bin_mask_t1 > 0] = leaf_z1[bin_mask_t1 > 0]

    if depth_noise_std_mm > 0:
        depth_t += rng.normal(0.0, depth_noise_std_mm, size=(h, w))
        depth_t1 += rng.normal(0.0, depth_noise_std_mm, size=(h, w))
        # Gerçekçi Kinect/RealSense Z <= 0 sensör delikleri (%1.5 oranında) ve tekil uçuşan piksel aykırıları
        holes_t = rng.random((h, w)) < 0.015
        holes_t1 = rng.random((h, w)) < 0.015
        outliers_t1 = rng.random((h, w)) < 0.01
        depth_t[holes_t] = 0.0
        depth_t1[holes_t1] = 0.0
        depth_t1[outliers_t1] += 45.0  # RANSAC'ın temizleyeceği derinlik sıçraması

    # Kesin logaritmik büyüme oranı (küçük alpha için ~ 2*alpha / dt)
    true_div_rate = float(2.0 * np.log(1.0 + true_alpha) / dt_hours)

    return Synthetic4DPairSample(
        sample_id=sample_id,
        img_t=img_t.copy(),
        img_t1=img_t1_u8,
        depth_t_mm=np.maximum(depth_t, 0.0).astype(np.float32),
        depth_t1_mm=np.maximum(depth_t1, 0.0).astype(np.float32),
        mask_t=bin_mask_t,
        mask_t1=bin_mask_t1,
        gt_flow_2d_px=gt_flow,
        true_alpha=float(true_alpha),
        true_growth_div_per_hour=true_div_rate,
        droop_dz_mm=float(droop_dz_mm),
        tilt_deg_t=float(tilt_deg_t),
        tilt_deg_t1=float(tilt_deg_t1),
        z0_mm=float(z0_mm),
        focal_length_px=float(focal_length_px),
        dt_hours=float(dt_hours),
    )
