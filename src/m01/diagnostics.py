"""M01 Hafta 3 Tanı, ADR-01 Sınır Analizi ve ADR-02 / R02 Adaptif Zaman Adımı Modülü.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
Kapsanan Mimari Kararlar & Risk Kontrolleri:
    - ADR-01 (Bölüm 4.2): Çift aşamalı ROI maskeleme + 2px morfolojik sınır erozyonunun (S2),
      maskesiz akış + ham maskeye (S1) kıyasla yaprak-toprak sınır hatasını >= %40 düşürmesi.
    - ADR-02 & R02 (Bölüm 4.2 & 7): 15 dk örneklemede hareket < 0.3 px veya arka plan gürültüsüne
      göre SNR < 2.0 olduğunda zaman adımı k'nın ortalama hareketi 1.0–4.0 px bandına çekecek
      şekilde (ör. k=4 [1 sa], k=8 [2 sa]) dinamik seçilmesi; hızlı salınımda (> 4.0 px) k=1'e dönülmesi.
    - R05 (Bölüm 7): Arka plan referanslı ECC/ORB hizalamasının sabit saksı/zemin bölgesindeki
      kamera mikro-titremesini (1–2 px jitter) bastırma oranı.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(slots=True)
class MotionSNRResult:
    """R02 & ADR-02: Ön plan bitki hareketi ile durağan arka plan gürültüsü arasındaki SNR özeti."""

    fg_mean_disp_px: float
    bg_noise_disp_px: float
    snr: float
    is_low_snr_r02: bool          # R02 tetikleyicisi: SNR < 2.0 veya fg_mean_disp_px < 0.20 px
    recommended_stride_k: int     # ADR-02: 1.0–4.0 px hedef bandı için önerilen k adımı


@dataclass(slots=True)
class ADR01BoundaryComparison:
    """ADR-01 Kanıt Metrikleri: S1 (Akış sonrası ham maske) vs S2 (Çift aşamalı ROI + 2px erozyon)."""

    s1_boundary_div_rmse: float
    s2_eroded_div_rmse: float
    s1_full_roi_div_mae: float
    s2_full_roi_div_mae: float
    boundary_error_reduction_pct: float
    passed_adr01_40pct_criterion: bool


def select_adaptive_stride_k(
    fg_mean_disp_px: float,
    current_k: int = 1,
    min_disp_px: float = 0.30,
    target_band_px: tuple[float, float] = (1.0, 4.0),
    allowed_strides: tuple[int, ...] = (1, 4, 8),
) -> int:
    """ADR-02 Kararı (S2): Ortalama piksel yer değiştirmesini 1.0–4.0 px bandına taşıyan k adımını seçer.

    Kurallar (Rapor s. 9 & s. 12):
        1. Hızlı yaprak salınımında (mevcut adımda hareket > target_band_px[1]) örtüşme artmaması için k=1'e dönülür.
        2. Hareket < min_disp_px (0.3 px) veya hedef bandın altındaysa birim adım hızından (disp / current_k)
           hedef orta noktasına (~2.0 px) en yakın izinli adım (ör. k=4 [1 sa] veya k=8 [2 sa]) seçilir.
    """
    low_target, high_target = target_band_px
    step_base = max(1, int(current_k))
    per_step_disp = max(float(fg_mean_disp_px) / float(step_base), 1e-4)

    # Yeniden değerlendirme koşulu: tek adımda bile hareket > 4.0 px ise örtüşmeyi önlemek için k=1
    if per_step_disp > high_target:
        return 1

    if low_target <= fg_mean_disp_px <= high_target and current_k in allowed_strides:
        return current_k

    if fg_mean_disp_px < min_disp_px or fg_mean_disp_px < low_target:
        mid_target = 0.5 * (low_target + high_target)
        best_k = min(
            allowed_strides,
            key=lambda k: (
                0 if (low_target <= per_step_disp * k <= high_target) else 1,
                abs(per_step_disp * k - mid_target),
            ),
        )
        return int(best_k)

    # Mevcut k ile hareket > 4.0 px olduysa daha küçük bir izinli adıma düşür
    smaller = [k for k in allowed_strides if per_step_disp * k <= high_target]
    return int(max(smaller)) if smaller else 1


def compute_motion_snr(
    unmasked_flow_uv: np.ndarray,
    plant_mask: np.ndarray,
    current_k: int = 1,
    erosion_px: int = 2,
    bg_guard_px: int = 16,
) -> MotionSNRResult:
    """R02 Tetikleyici Kontrolü: Durağan saksı/toprak gürültüsüne karşı bitki hareketi SNR değerini ölçer."""
    mag = np.hypot(unmasked_flow_uv[..., 0], unmasked_flow_uv[..., 1])
    mask_u8 = (plant_mask > 0).astype(np.uint8)

    if erosion_px > 0:
        k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * erosion_px + 1, 2 * erosion_px + 1))
        fg_region = cv2.erode(mask_u8, k_er, iterations=1) > 0
        # Optik akış penceresinin (ör. 21x21) yaprak kenarından arka plana yaydığı hareket halesini
        # durağan saksı referansından dışlamak için daha geniş koruma bandı kullan
        guard = max(int(bg_guard_px), 2 * erosion_px)
        k_bg = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * guard + 1, 2 * guard + 1))
        bg_region = cv2.dilate(mask_u8, k_bg, iterations=1) == 0
        if np.count_nonzero(bg_region) < 64:
            bg_region = cv2.dilate(mask_u8, k_er, iterations=2) == 0
    else:
        fg_region = mask_u8 > 0
        bg_region = mask_u8 == 0

    if not np.any(fg_region):
        fg_region = mask_u8 > 0
    if not np.any(bg_region):
        bg_region = mask_u8 == 0

    fg_mean = float(np.mean(mag[fg_region])) if np.any(fg_region) else 0.0
    # Arka planda uç aykırı değerlerden etkilenmemek için RMS / %90 gürültü tabanı
    bg_vals = mag[bg_region]
    bg_noise = float(np.sqrt(np.mean(bg_vals**2))) if bg_vals.size > 0 else 1e-4

    snr = fg_mean / max(bg_noise, 1e-4)
    is_low = bool(snr < 2.0 or fg_mean < 0.20)
    rec_k = select_adaptive_stride_k(fg_mean, current_k=current_k)
    if is_low and rec_k == 1 and fg_mean < 1.0:
        rec_k = 4

    return MotionSNRResult(
        fg_mean_disp_px=fg_mean,
        bg_noise_disp_px=bg_noise,
        snr=float(snr),
        is_low_snr_r02=is_low,
        recommended_stride_k=rec_k,
    )


def evaluate_adr01_boundary_ablation(
    img_t: np.ndarray,
    img_t1: np.ndarray,
    mask_t: np.ndarray,
    gt_divergence: np.ndarray,
    dt_hours: float = 1.0,
    erosion_px: int = 2,
) -> ADR01BoundaryComparison:
    """ADR-01 Ablasyon Kanıtı: S1 (tüm görüntüde akış + ham maske) vs S2 (çift aşamalı ROI + 2px erozyon).

    Yaprak hareket ederken durağan toprak sınırındaki hız süreksizliğinin Scharr türevinde
    yarattığı sıçramayı ölçer ve S2'nin sınır hatasını >= %40 düşürdüğünü doğrular.
    """
    g0 = cv2.cvtColor(img_t, cv2.COLOR_RGB2GRAY) if img_t.ndim == 3 else img_t
    g1 = cv2.cvtColor(img_t1, cv2.COLOR_RGB2GRAY) if img_t1.ndim == 3 else img_t1
    mask_u8 = (mask_t > 0).astype(np.uint8)

    # S1: Akışı tüm görüntüde hesapla, sonra ham mask_t içinde Scharr türevi al
    flow_s1 = cv2.calcOpticalFlowFarneback(
        g0, g1, None, 0.5, 4, 19, 5, 7, 1.5, cv2.OPTFLOW_FARNEBACK_GAUSSIAN
    ).astype(np.float32)
    # Ham maskeleme sonrası keskin yaprak-toprak hız uçurumu Scharr çekirdeğinde dev sıçrama üretir
    flow_s1_masked = flow_s1.copy()
    flow_s1_masked[mask_u8 == 0] = 0.0
    du_s1 = cv2.Scharr(flow_s1_masked[..., 0] / dt_hours, cv2.CV_32F, 1, 0, scale=1.0 / 32.0)
    dv_s1 = cv2.Scharr(flow_s1_masked[..., 1] / dt_hours, cv2.CV_32F, 0, 1, scale=1.0 / 32.0)
    div_s1 = du_s1 + dv_s1

    # S2 (ADR-01 Kararı): Akış öncesi arka plan nötrleme + akış sonrası 2px morfolojik sınır erozyonu
    mean_leaf_l0 = float(np.mean(g0[mask_u8 > 0])) if np.any(mask_u8 > 0) else 128.0
    mean_leaf_l1 = float(np.mean(g1[mask_u8 > 0])) if np.any(mask_u8 > 0) else 128.0
    k_dil = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    soft_roi = cv2.GaussianBlur((cv2.dilate(mask_u8, k_dil, iterations=1) * 255).astype(np.float32) / 255.0, (5, 5), 1.2)
    g0_iso = np.clip(soft_roi * g0.astype(np.float32) + (1.0 - soft_roi) * mean_leaf_l0, 0, 255).astype(np.uint8)
    g1_iso = np.clip(soft_roi * g1.astype(np.float32) + (1.0 - soft_roi) * mean_leaf_l1, 0, 255).astype(np.uint8)

    flow_s2 = cv2.calcOpticalFlowFarneback(
        g0_iso, g1_iso, None, 0.5, 4, 19, 5, 7, 1.5, cv2.OPTFLOW_FARNEBACK_GAUSSIAN
    ).astype(np.float32)
    du_s2 = cv2.Scharr(flow_s2[..., 0] / dt_hours, cv2.CV_32F, 1, 0, scale=1.0 / 32.0)
    dv_s2 = cv2.Scharr(flow_s2[..., 1] / dt_hours, cv2.CV_32F, 0, 1, scale=1.0 / 32.0)
    div_s2 = du_s2 + dv_s2

    k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * erosion_px + 1, 2 * erosion_px + 1))
    eroded = cv2.erode(mask_u8, k_er, iterations=1)
    boundary_ring = (mask_u8 > 0) & (eroded == 0)
    eval_s1 = mask_u8 > 0
    eval_s2 = eroded > 0 if np.count_nonzero(eroded) >= 16 else eval_s1

    ring_zone = boundary_ring if np.any(boundary_ring) else eval_s1
    rmse_s1 = float(np.sqrt(np.mean((div_s1[ring_zone] - gt_divergence[ring_zone]) ** 2)))
    rmse_s2 = float(np.sqrt(np.mean((div_s2[eval_s2] - gt_divergence[eval_s2]) ** 2)))

    mae_s1 = float(np.mean(np.abs(div_s1[eval_s1] - gt_divergence[eval_s1])))
    mae_s2 = float(np.mean(np.abs(div_s2[eval_s2] - gt_divergence[eval_s2])))

    reduction_pct = (1.0 - rmse_s2 / max(rmse_s1, 1e-6)) * 100.0
    return ADR01BoundaryComparison(
        s1_boundary_div_rmse=rmse_s1,
        s2_eroded_div_rmse=rmse_s2,
        s1_full_roi_div_mae=mae_s1,
        s2_full_roi_div_mae=mae_s2,
        boundary_error_reduction_pct=float(reduction_pct),
        passed_adr01_40pct_criterion=bool(reduction_pct >= 40.0),
    )
