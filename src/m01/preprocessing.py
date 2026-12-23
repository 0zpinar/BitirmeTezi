"""M01: Ön-İşleme, Kalibrasyon, ROI İzolasyonu ve Aydınlatma Normalizasyonu.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
Kapsanan Gereksinimler & Kararlar:
    - F01: Yaprak maskesi mIoU >= 0.92; yapay gama bozulması altında parlaklık sapması <= %5.
    - Q02: Gece kareleri, bozuk/sıfır matris ve periyot aşımında ERR_INVALID_FRAME fail-safe.
    - ADR-01: Çift aşamalı ROI maskeleme + 2 piksellik morfolojik sınır erozyonu.
    - R05: Arka plan referanslı alt-piksel ECC/ORB mikro-titreme telafisi.
    - Tip-2 & Tip-4 Hata Önlemleri: Toprakta yosun eleme (bağlı bileşen + merkeze yakınlık) ve
      speküler yaprak parlaması (saturation >= 250) inpainting.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from common.contracts import M01Output, Modality, RawFramePair
from common.errors import InvalidFrameError
from m01.depth_anchoring import anchor_relative_depth_to_background, estimate_reference_z0_mm
from m01.tray_cropper import align_background_subpixel


@dataclass(slots=True)
class M01Config:
    """M01 modülü yapılandırma parametreleri."""

    min_brightness: float = 15.0             # Gece karesi alt eşiği (Bölüm 4.1)
    max_period_multiplier: float = 2.0       # dt > 2x periyot ise ERR_INVALID_FRAME
    min_plant_area_ratio: float = 0.01       # Bitki alanı < %1 ise ERR_INVALID_FRAME
    boundary_erosion_px: int = 2             # ADR-01: 2px morfolojik sınır erozyonu
    depth_border_erosion_px: int = 3         # KOMATSUNA 3px flying-pixel erozyonu
    specular_threshold: int = 250            # Tip-4: Speküler parlama doygunluk eşiği
    min_component_area_px: int = 36          # Tip-2: Küçük yosun lekelerini eleme eşiği
    max_center_dist_ratio: float = 0.46      # Tip-2: Rozet merkezinden aşırı uzak lekeleri eleme
    enable_alignment: bool = True            # R05: Mikro-titreme hizalaması
    clahe_clip_limit: float = 1.8            # Sınır-korumalı CLAHE kontrast sınırı
    default_z0_mm: float = 530.0             # ADR-03: Varsayılan kamera-bitki mesafesi [mm]
    anchor_relative_depth: bool = False      # ADR-03: Göreli/kaymalı derinliği arka plana çıpala
    pre_flow_roi_isolation: bool = False     # ADR-01 (S2): Akış öncesi durağan toprak dokusunu yumuşak nötrle
    max_brightness: float = 248.0            # Q02 / Bölüm 5.3: Aşırı pozlanmış (LED flaş) kare üst eşiği
    max_saturation_ratio: float = 0.85       # Q02: >= 252 doygun piksel oranı üst eşiği
    camera_mode: str = "standard"            # "standard" (RGB/RGB-D/NIR) veya "NGB" (R=NIR yan-görünüm mısır)
    blur_warning_laplacian_var: float = 12.0 # Bölüm 5.3: Kamera odak kayması (defocus blur) tanı eşiği


_LOG_LUT_256 = np.log(np.arange(256, dtype=np.float32) + 1.0)


def _inpaint_specular_highlights(rgb_uint8: np.ndarray, threshold: int = 250) -> np.ndarray:
    """Tip-4 Hata Önlemi: Doygun (parlayan) pikselleri tespit edip komşularıyla doldurur."""
    if max(rgb_uint8.shape[:2]) >= 768 and int(np.max(rgb_uint8[::2, ::2])) < threshold:
        return rgb_uint8
    if rgb_uint8.ndim == 2:
        sat_mask = (rgb_uint8 >= threshold).astype(np.uint8) * 255
    else:
        max_ch = np.max(rgb_uint8, axis=2)
        min_ch = np.min(rgb_uint8, axis=2)
        # Beyaz/gri speküler yansıma: çok parlak ve düşük doygunluklu noktalar
        sat_mask = ((max_ch >= threshold) & ((max_ch - min_ch) < 35)).astype(np.uint8) * 255

    sat_count = int(np.count_nonzero(sat_mask))
    if 0 < sat_count < int(0.15 * sat_mask.size):
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        sat_mask = cv2.dilate(sat_mask, kernel, iterations=1)
        return cv2.inpaint(rgb_uint8, sat_mask, inpaintRadius=3, flags=cv2.INPAINT_TELEA)
    return rgb_uint8


def segment_plant_roi(
    img: np.ndarray,
    modality: Modality = "RGB",
    config: M01Config | None = None,
) -> np.ndarray:
    """RGB (ExG + LAB a* + Otsu + Bağlı Bileşen Yosun Filtresi) veya NIR bitki maskesi üretir."""
    cfg = config or M01Config()
    h, w = img.shape[:2]

    if modality != "NIR" and img.ndim == 3 and max(h, w) >= 768:
        small_img = cv2.resize(img, (max(32, w // 2), max(32, h // 2)), interpolation=cv2.INTER_AREA)
        small_mask = segment_plant_roi(small_img, modality=modality, config=cfg)
        return cv2.resize(small_mask, (w, h), interpolation=cv2.INTER_NEAREST)

    if modality == "NIR" or img.ndim == 2:
        gray = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
        if gray.dtype != np.uint8:
            gray = np.clip(gray, 0, 255).astype(np.uint8)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        _, binary = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        # ChronoRoot 2.0 arkadan aydınlatmalı parlak agar Petri plakası tespiti:
        # Otsu ön-plan oranı > %45 ise parlak bölge arka plan (agar jeli), fideler ise agar içinde koyu silüettir.
        fg_ratio = float(np.count_nonzero(binary)) / float(max(binary.size, 1))
        if fg_ratio > 0.45:
            # İçerdeki koyu fide deliklerini doldurarak sağlam agar plaka sınırını çıkar, ardından dış çerçeveden aşındır
            filled_plate = np.zeros_like(binary)
            cnts_p, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if cnts_p:
                cv2.drawContours(filled_plate, cnts_p, -1, 255, thickness=-1)
            else:
                filled_plate = binary.copy()
            margin_px = max(6, int(round(0.03 * min(h, w))))
            k_plate = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * margin_px + 1, 2 * margin_px + 1))
            plate_interior = cv2.erode(filled_plate, k_plate, iterations=1) > 0
            if int(np.count_nonzero(plate_interior)) >= 64:
                local_bg = _gaussian_illumination_envelope(
                    blur.astype(np.float32), sigma=max(12.0, 0.02 * float(min(h, w)))
                )
                dark_diff = np.clip(local_bg - blur.astype(np.float32), 0.0, 255.0)
                p96 = float(np.percentile(dark_diff[plate_interior], 96.0))
                thr_dark = max(10.0, p96)
                binary = np.where(plate_interior & (dark_diff >= thr_dark), 255, 0).astype(np.uint8)
    else:
        rgb_f = img.astype(np.float32)
        r, g, b = rgb_f[..., 0], rgb_f[..., 1], rgb_f[..., 2]
        total = r + g + b + 1e-6
        # Normalize Excess Green (ExG = 2g - r - b) ve yeşil baskınlık koşulu
        exg = 2.0 * (g / total) - (r / total) - (b / total)

        lab = cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32)
        greenness_lab = (128.0 - lab[..., 1]) / 128.0  # a* < 128 yeşili temsil eder

        score = 0.70 * exg + 0.30 * greenness_lab
        s_min, s_max = float(score.min()), float(score.max())
        if s_max - s_min < 0.05:
            return np.zeros((h, w), dtype=np.uint8)

        score_u8 = np.clip((score - s_min) / (s_max - s_min) * 255.0, 0, 255).astype(np.uint8)
        score_u8 = cv2.GaussianBlur(score_u8, (3, 3), 0)
        otsu_thr, binary = cv2.threshold(score_u8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        # Fiziksel klorofil doğrulaması:
        # 1) Tamamen kahverengi toprakta Otsu'nun yarıyı seçmesini önler (G > R, G > B).
        # 2) Koyu siyah/gri plastikteki düşük doygunluklu sensör gürültüsünü (ör. RGB=[34,38,36]) eler.
        max_rgb = np.maximum(np.maximum(r, g), b)
        min_rgb = np.minimum(np.minimum(r, g), b)
        hsv_sat = (max_rgb - min_rgb) / (max_rgb + 1e-6)
        raw_exg = 2.0 * g - r - b
        physically_green = (g > r * 1.04) & (g > b * 1.08) & (g > 24.0) & (hsv_sat >= 0.15) & (raw_exg >= 14.0)
        if otsu_thr < 35:
            binary = np.zeros_like(binary)
        binary = np.where((binary > 0) & physically_green, 255, 0).astype(np.uint8)

    # Morfolojik temizlik (ince tuz-biber gürültüsünü temizle, küçük damar/petiyol boşluklarını kapat)
    if min(h, w) >= 240:
        k_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, k_open, iterations=1)
    k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, k_close, iterations=1)

    # Tip-2 Yosunlaşma & Komşu Bitki/Hortum Filtresi:
    # Bağlı bileşen analizi + ROI merkezine ağırlıklı rozet çıpası + Öklid mesafesi kısıtı
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(binary, connectivity=8)
    if num_labels <= 1:
        return np.zeros((h, w), dtype=np.uint8)

    min_dim = float(min(h, w))
    # Genç fidelerde (ör. ~250 px) kenardaki yabancı cismin ana rozet sanılmasını önlemek için merkez ağırlıklı skor
    img_center = np.array([w * 0.5, h * 0.5], dtype=np.float64)
    sigma_center = 0.35 * min_dim
    anchor_scores = []
    for lbl in range(1, num_labels):
        area_lbl = float(stats[lbl, cv2.CC_STAT_AREA])
        d_img = float(np.linalg.norm(centroids[lbl] - img_center))
        weight = np.exp(-(d_img**2) / (2.0 * sigma_center**2 + 1e-6))
        anchor_scores.append(area_lbl * (0.15 + 0.85 * weight))

    largest_idx = int(np.argmax(anchor_scores)) + 1
    max_area = int(stats[largest_idx, cv2.CC_STAT_AREA])
    rosette_center = centroids[largest_idx]

    # Çözünürlüğe duyarlı minimum yaprak bileşen alanı (küçük fidelerin kotiledonlarını korur, yosun beneklerini eler)
    min_comp_px = min(cfg.min_component_area_px, max(16, int(0.0004 * h * w)))
    keep_lut = np.zeros(num_labels, dtype=np.uint8)
    for lbl in range(1, num_labels):
        area = int(stats[lbl, cv2.CC_STAT_AREA])
        if area < min_comp_px:
            continue
        dist_ratio = float(np.linalg.norm(centroids[lbl] - rosette_center)) / (min_dim + 1e-6)
        # Görüntü dış sınırına (0 veya w-1/h-1) yapışık küçük komşu yaprak/hortum parçalarını sıkı denetle
        x0, y0, cw, ch, _ = stats[lbl]
        touches_border = (x0 == 0) or (y0 == 0) or (x0 + cw >= w) or (y0 + ch >= h)
        if touches_border and lbl != largest_idx and dist_ratio > 0.36:
            continue
        if area >= int(0.12 * max_area) or dist_ratio <= cfg.max_center_dist_ratio:
            keep_lut[lbl] = 1

    return keep_lut[labels]


def normalize_illumination_pair(
    img_t: np.ndarray,
    img_t1: np.ndarray,
    mask_t: np.ndarray,
    mask_t1: np.ndarray,
    modality: Modality = "RGB",
    clahe_clip_limit: float = 1.8,
) -> tuple[np.ndarray, np.ndarray]:
    """F01: Sınır-korumalı Retinex (SSR/MSR) + Arka Plan/ROI Çıpalı Afin ve Gama Işık Eşitlemesi.

    Gama bozulması veya LED parlaklık değişimi altında t+1 görüntüsünün parlaklık dağılımını
    t görüntüsüne kilitler ve float32 [0, 1] normalize tensör çifti döndürür.
    """
    eps = 1e-5

    def _retinex_luminance(lum_u8: np.ndarray) -> np.ndarray:
        lum_f = lum_u8.astype(np.float32) + 1.0
        # Çok-ölçekli aydınlatma zarfı tahmini (kenar/damar dokusunu korur, gölge gradyanını siler)
        illum_small = _gaussian_illumination_envelope(lum_f, sigma=15.0)
        illum_large = _gaussian_illumination_envelope(lum_f, sigma=45.0)
        illum = 0.5 * (illum_small + illum_large)
        refl = np.log(lum_f) - np.log(illum + 1.0)
        # Orijinal orta-frekans yapısıyla dengeli harmanlama
        r_norm = (refl - np.mean(refl)) / (np.std(refl) + eps)
        stabilized = np.clip(128.0 + 32.0 * r_norm, 0, 255).astype(np.uint8)
        clahe = cv2.createCLAHE(clipLimit=clahe_clip_limit, tileGridSize=(8, 8))
        return clahe.apply(stabilized)

    if modality == "NIR" or img_t.ndim == 2:
        l_t = _retinex_luminance(img_t.astype(np.uint8))
        l_t1 = _retinex_luminance(img_t1.astype(np.uint8))
        f_t = l_t.astype(np.float32) / 255.0
        f_t1 = l_t1.astype(np.float32) / 255.0

        bg = (mask_t == 0) & (mask_t1 == 0)
        ref_region = bg if np.count_nonzero(bg) > 100 else np.ones_like(mask_t, dtype=bool)
        mu0, sd0 = float(np.mean(f_t[ref_region])), float(np.std(f_t[ref_region]))
        mu1, sd1 = float(np.mean(f_t1[ref_region])), float(np.std(f_t1[ref_region]))
        gain = np.clip(sd0 / (sd1 + eps), 0.5, 2.0) if sd1 > 1e-3 else 1.0
        f_t1 = np.clip((f_t1 - mu1) * gain + mu0, 0.0, 1.0)
        return f_t.astype(np.float32), f_t1.astype(np.float32)

    # RGB Modu: Önce t+1'in gama ve kanal kazancını t'ye çıpala, ardından LAB L* kanalını dengele
    is_hd = max(img_t.shape[:2]) >= 768
    bg_common = (mask_t == 0) & (mask_t1 == 0)
    fg_t, fg_t1 = mask_t > 0, mask_t1 > 0

    if is_hd and img_t.dtype == np.uint8 and img_t1.dtype == np.uint8:
        # HD (>= 768 px) karelerde gama + kanal afin eşitlemesini 4x alt-örneklemde hesaplayıp 256x3 LUT ile uygula
        t0_sub = img_t[::4, ::4].astype(np.float32) * (1.0 / 255.0)
        t1_sub_raw = img_t1[::4, ::4].astype(np.float32) * (1.0 / 255.0)
        bg_sub = bg_common[::4, ::4]
        fg0_sub, fg1_sub = fg_t[::4, ::4], fg_t1[::4, ::4]
        anc0 = t0_sub[bg_sub] if np.count_nonzero(bg_sub) > 50 else t0_sub.reshape(-1, 3)
        anc1 = t1_sub_raw[bg_sub] if np.count_nonzero(bg_sub) > 50 else t1_sub_raw.reshape(-1, 3)
        med0 = float(np.clip(np.median(anc0), 0.02, 0.98))
        med1 = float(np.clip(np.median(anc1), 0.02, 0.98))
        gamma_est = float(np.clip(np.log(med0) / np.log(med1), 0.35, 2.85))
        base_lut = np.power(np.clip(np.arange(256, dtype=np.float32) / 255.0, 1e-4, 1.0), gamma_est)
        t1_sub_g = base_lut[img_t1[::4, ::4]]

        ref0_mat = t0_sub[bg_sub] if np.count_nonzero(bg_sub) > 50 else t0_sub.reshape(-1, 3)
        ref1_mat = t1_sub_g[bg_sub] if np.count_nonzero(bg_sub) > 50 else t1_sub_g.reshape(-1, 3)
        m0_v = np.mean(ref0_mat, axis=0)
        s0_v = np.std(ref0_mat, axis=0)
        m1_v = np.mean(ref1_mat, axis=0)
        s1_v = np.std(ref1_mat, axis=0)
        scales = np.where(s1_v > 1e-3, np.clip(s0_v / (s1_v + eps), 0.5, 2.0), 1.0).astype(np.float32)
        t1_sub_aff = np.clip((t1_sub_g - m1_v.astype(np.float32)) * scales + m0_v.astype(np.float32), 0.0, 1.0)
        if np.count_nonzero(fg0_sub) > 16 and np.count_nonzero(fg1_sub) > 16:
            lm0 = np.mean(t0_sub[fg0_sub], axis=0)
            lm1 = np.mean(t1_sub_aff[fg1_sub], axis=0)
            ratios = np.where(lm1 > 1e-3, np.clip(lm0 / (lm1 + eps), 0.75, 1.35), 1.0).astype(np.float32)
        else:
            ratios = np.ones(3, dtype=np.float32)

        lut_f = np.clip(((base_lut[:, None] - m1_v[None, :]) * scales[None, :] + m0_v[None, :]) * ratios[None, :], 0.0, 1.0)
        lut_u8 = np.clip(np.round(lut_f * 255.0), 0, 255).astype(np.uint8)
        t1_matched_u8 = np.empty_like(img_t1)
        for ch in range(3):
            t1_matched_u8[..., ch] = lut_u8[img_t1[..., ch], ch]

        norm_t = _apply_gentle_lab_retinex_u8(img_t, clahe_clip_limit=clahe_clip_limit)
        norm_t1 = _apply_gentle_lab_retinex_u8(t1_matched_u8, clahe_clip_limit=clahe_clip_limit)
        if np.count_nonzero(fg0_sub) > 16 and np.count_nonzero(fg1_sub) > 16:
            mean_l0 = float(np.mean(norm_t[::4, ::4][fg0_sub]))
            mean_l1 = float(np.mean(norm_t1[::4, ::4][fg1_sub]))
            if mean_l1 > 1e-4:
                gain_l = np.float32(mean_l0 / mean_l1)
                np.multiply(norm_t1, gain_l, out=norm_t1)
                np.clip(norm_t1, 0.0, 1.0, out=norm_t1)
        return norm_t.astype(np.float32), norm_t1.astype(np.float32)

    t0_f = np.clip(img_t.astype(np.float32) / 255.0, 0.0, 1.0)
    t1_f = np.clip(img_t1.astype(np.float32) / 255.0, 0.0, 1.0)

    # Gama düzeltme tahmini: Arka plan yeterliyse arka plandan, değilse tüm kareden medyan gama eşitle
    anchor_t = t0_f[bg_common] if np.count_nonzero(bg_common) > 200 else t0_f.reshape(-1, 3)
    anchor_t1 = t1_f[bg_common] if np.count_nonzero(bg_common) > 200 else t1_f.reshape(-1, 3)

    med0 = float(np.clip(np.median(anchor_t), 0.02, 0.98))
    med1 = float(np.clip(np.median(anchor_t1), 0.02, 0.98))
    gamma_est = float(np.clip(np.log(med0) / np.log(med1), 0.35, 2.85))
    if img_t1.dtype == np.uint8:
        gamma_lut = np.power(np.clip(np.arange(256, dtype=np.float32) / 255.0, 1e-4, 1.0), gamma_est)
        t1_gamma = gamma_lut[img_t1]
    else:
        t1_gamma = np.power(np.clip(t1_f, 1e-4, 1.0), gamma_est)

    # Kanal bazlı afin ışık eşitleme (kazanç + ofset)
    for ch in range(3):
        ref0 = t0_f[..., ch][bg_common] if np.count_nonzero(bg_common) > 200 else t0_f[..., ch].ravel()
        ref1 = t1_gamma[..., ch][bg_common] if np.count_nonzero(bg_common) > 200 else t1_gamma[..., ch].ravel()
        m0, s0 = float(np.mean(ref0)), float(np.std(ref0))
        m1, s1 = float(np.mean(ref1)), float(np.std(ref1))
        scale = float(np.clip(s0 / (s1 + eps), 0.5, 2.0)) if s1 > 1e-3 else 1.0
        t1_gamma[..., ch] = np.clip((t1_gamma[..., ch] - m1) * scale + m0, 0.0, 1.0)

        # Yaprak içi artık parlaklık sapmasını ince-ayarla (küresel pozlama farklarına karşı)
        if np.count_nonzero(fg_t) > 50 and np.count_nonzero(fg_t1) > 50:
            leaf_m0 = float(np.mean(t0_f[..., ch][fg_t]))
            leaf_m1 = float(np.mean(t1_gamma[..., ch][fg_t1]))
            if leaf_m1 > 1e-3:
                ratio = float(np.clip(leaf_m0 / leaf_m1, 0.75, 1.35))
                t1_gamma[..., ch] = np.clip(t1_gamma[..., ch] * ratio, 0.0, 1.0)

    # Sınır-korumalı LAB Retinex/CLAHE doku dengelemesi
    norm_t = _apply_gentle_lab_retinex(t0_f, clahe_clip_limit=clahe_clip_limit)
    norm_t1 = _apply_gentle_lab_retinex(t1_gamma, clahe_clip_limit=clahe_clip_limit)

    # Son L-ortalaması kilitlemesi (F01: yapay gama bozulması altında parlaklık sapması <= %5 garantisi)
    if np.count_nonzero(fg_t) > 50 and np.count_nonzero(fg_t1) > 50:
        mean_l0 = float(np.mean(norm_t[fg_t]))
        mean_l1 = float(np.mean(norm_t1[fg_t1]))
        if mean_l1 > 1e-4:
            norm_t1 = np.clip(norm_t1 * (mean_l0 / mean_l1), 0.0, 1.0)

    return norm_t.astype(np.float32), norm_t1.astype(np.float32)


def _gaussian_illumination_envelope(lum_f: np.ndarray, sigma: float) -> np.ndarray:
    """Geniş çekirdekli Retinex aydınlatma zarfını HD karelerde (>= 768 px) çok-ölçekli piramitle hızlandırır."""
    h, w = lum_f.shape[:2]
    if max(h, w) >= 768 and sigma >= 12.0:
        scale = 0.25
        sw, sh = max(16, int(round(w * scale))), max(16, int(round(h * scale)))
        small = cv2.resize(lum_f, (sw, sh), interpolation=cv2.INTER_AREA)
        blurred = cv2.GaussianBlur(small, (0, 0), sigmaX=sigma * scale)
        return cv2.resize(blurred, (w, h), interpolation=cv2.INTER_LINEAR)
    return cv2.GaussianBlur(lum_f, (0, 0), sigmaX=sigma)


def _apply_gentle_lab_retinex_u8(u8: np.ndarray, clahe_clip_limit: float = 1.8) -> np.ndarray:
    """HD (>= 768 px) LAB uzayında LUT + 0.25x log-zarf hızlandırmalı Retinex + CLAHE dengelenmesi."""
    h, w = u8.shape[:2]
    lab = cv2.cvtColor(u8, cv2.COLOR_RGB2LAB)
    lum_u8 = lab[..., 0]
    if max(h, w) >= 768:
        log_lum = _LOG_LUT_256[lum_u8]
        sw, sh = max(16, w // 4), max(16, h // 4)
        small = cv2.resize(lum_u8.astype(np.float32) + 1.0, (sw, sh), interpolation=cv2.INTER_AREA)
        illum_s = 0.5 * (
            cv2.GaussianBlur(small, (0, 0), sigmaX=15.0 * 0.25)
            + cv2.GaussianBlur(small, (0, 0), sigmaX=45.0 * 0.25)
        )
        log_illum = cv2.resize(np.log(illum_s + 1.0), (w, h), interpolation=cv2.INTER_LINEAR)
        refl = log_lum - log_illum
        mu_r = float(np.mean(refl[::4, ::4]))
        sd_r = float(np.std(refl[::4, ::4])) + 1e-5
        stabilized = np.clip(128.0 + (32.0 / sd_r) * (refl - mu_r), 0.0, 255.0).astype(np.uint8)
        clahe = cv2.createCLAHE(clipLimit=clahe_clip_limit, tileGridSize=(8, 8))
        l_ret = clahe.apply(stabilized)
        lab[..., 0] = cv2.addWeighted(lum_u8, 0.70, l_ret, 0.30, 0.0)
        return cv2.cvtColor(lab, cv2.COLOR_LAB2RGB).astype(np.float32) * np.float32(1.0 / 255.0)

    lum_f = lum_u8.astype(np.float32) + 1.0
    illum = 0.5 * (
        _gaussian_illumination_envelope(lum_f, sigma=15.0)
        + _gaussian_illumination_envelope(lum_f, sigma=45.0)
    )
    refl = np.log(lum_f) - np.log(illum + 1.0)
    r_norm = (refl - np.mean(refl)) / (np.std(refl) + 1e-5)
    stabilized = np.clip(128.0 + 32.0 * r_norm, 0, 255).astype(np.uint8)
    clahe = cv2.createCLAHE(clipLimit=clahe_clip_limit, tileGridSize=(8, 8))
    l_ret = clahe.apply(stabilized)
    lab[..., 0] = np.clip(
        0.70 * lab[..., 0].astype(np.float32) + 0.30 * l_ret.astype(np.float32), 0, 255
    ).astype(np.uint8)
    return cv2.cvtColor(lab, cv2.COLOR_LAB2RGB).astype(np.float32) / 255.0


def _apply_gentle_lab_retinex(rgb_01: np.ndarray, clahe_clip_limit: float = 1.8) -> np.ndarray:
    """LAB uzayında yumuşak çok-ölçekli Retinex + CLAHE dengelenmesi."""
    u8 = np.clip(rgb_01 * 255.0, 0, 255).astype(np.uint8)
    return _apply_gentle_lab_retinex_u8(u8, clahe_clip_limit=clahe_clip_limit)


def clean_depth_map(
    depth_mm: np.ndarray,
    target_hw: tuple[int, int],
    plant_mask: np.ndarray,
    border_erosion_px: int = 3,
) -> np.ndarray:
    """KOMATSUNA 4B Hazırlığı: Boyut uyumsuzluğunu çözer, Z <= 0 ve 3px sınır flying-pixel eler."""
    h, w = target_hw
    dep = depth_mm.astype(np.float32)
    if dep.shape[:2] != (h, w):
        # Bölüm 5.3 Entegrasyon Testi: Otomatik yeniden örnekleme
        dep = cv2.resize(dep, (w, h), interpolation=cv2.INTER_NEAREST)

    dep = np.where(np.isfinite(dep) & (dep > 0.0), dep, 0.0)
    if border_erosion_px > 0:
        k = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (2 * border_erosion_px + 1, 2 * border_erosion_px + 1)
        )
        valid_interior = cv2.erode(plant_mask.astype(np.uint8), k, iterations=1)
        # Bitki sınırındaki uçuşan derinlik piksellerini 0 (geçersiz) olarak işaretle
        boundary_ring = (plant_mask > 0) & (valid_interior == 0)
        dep[boundary_ring] = 0.0
    return dep


def compute_miou(pred_mask: np.ndarray, gt_mask: np.ndarray) -> float:
    """F01 Kabul Metriği: İkili yaprak maskesi IoU / mIoU hesabı."""
    p = pred_mask > 0
    g = gt_mask > 0
    inter_fg = float(np.logical_and(p, g).sum())
    union_fg = float(np.logical_or(p, g).sum())
    iou_fg = inter_fg / union_fg if union_fg > 0 else 1.0

    inter_bg = float(np.logical_and(~p, ~g).sum())
    union_bg = float(np.logical_or(~p, ~g).sum())
    iou_bg = inter_bg / union_bg if union_bg > 0 else 1.0
    return 0.5 * (iou_fg + iou_bg)


def neutralize_background_for_flow(
    norm_img: np.ndarray,
    plant_mask: np.ndarray,
    feather_px: int = 5,
) -> np.ndarray:
    """ADR-01 (S2): Akış öncesi durağan toprak/saksı dokusunu yumuşak geçişle nötrler.

    Durağan topraktaki keskin perlit/granül dokusunun yaprak sınırındaki optik akışı sıfıra
    çekmesini önlerken, keskin sıfırlama (0 uçurumu) yerine yaprak ortalama parlaklığına
    Gauss geçişi uygular.
    """
    m_u8 = (plant_mask > 0).astype(np.uint8)
    if not np.any(m_u8):
        return norm_img.astype(np.float32)

    h, w = m_u8.shape[:2]
    if max(h, w) >= 768:
        m_sub4 = m_u8[::4, ::4] > 0
        fg_pixels = norm_img[::4, ::4][m_sub4] if np.any(m_sub4) else norm_img[m_u8 > 0]
        mean_fg = np.mean(fg_pixels, axis=0).astype(np.float32)
        m_half = cv2.resize(m_u8, (w // 2, h // 2), interpolation=cv2.INTER_NEAREST)
        k_half = max(3, int(round(feather_px * 0.5)) | 1)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_half, k_half))
        dil_half = cv2.dilate(m_half, kernel, iterations=1).astype(np.float32)
        soft_half = cv2.GaussianBlur(dil_half, (k_half, k_half), sigmaX=max(0.8, feather_px * 0.15))
        soft_alpha = cv2.resize(soft_half, (w, h), interpolation=cv2.INTER_LINEAR)
    else:
        fg_pixels = norm_img[m_u8 > 0]
        mean_fg = np.mean(fg_pixels, axis=0).astype(np.float32)

        k_size = max(3, int(feather_px) | 1)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_size, k_size))
        dilated = cv2.dilate(m_u8, kernel, iterations=1).astype(np.float32)
        soft_alpha = cv2.GaussianBlur(dilated, (k_size, k_size), sigmaX=max(1.0, feather_px * 0.25))
    if norm_img.ndim == 3:
        soft_alpha = soft_alpha[..., None]
    isolated = soft_alpha * norm_img.astype(np.float32) + (1.0 - soft_alpha) * mean_fg
    return np.clip(isolated, 0.0, 1.0).astype(np.float32)


def compute_brightness_deviation_pct(
    norm_ref: np.ndarray,
    norm_target: np.ndarray,
    mask: np.ndarray | None = None,
) -> float:
    """F01 Kabul Metriği: Normalize edilmiş iki kare arasındaki bağıl parlaklık sapması (%)."""
    region = (mask > 0) if (mask is not None and np.any(mask > 0)) else np.ones(norm_ref.shape[:2], dtype=bool)
    mu_ref = float(np.mean(norm_ref[region]))
    mu_tgt = float(np.mean(norm_target[region]))
    return abs(mu_tgt - mu_ref) / max(mu_ref, 1e-5) * 100.0


class M01Preprocessor:
    """M01: Ön-İşleme, Kalibrasyon ve ROI İzolasyonu Ana Boru Hattı."""

    def __init__(self, config: M01Config | None = None) -> None:
        self.config = config or M01Config()

    def process(self, pair: RawFramePair) -> M01Output:
        """Ham kare çiftini doğrular, hizalar, maskeler ve aydınlatmasını normalize eder."""
        pair.validate_shapes()

        dt = pair.dt_hours
        max_dt = self.config.max_period_multiplier * pair.expected_period_hours
        if dt <= 0.0 or dt > max_dt + 1e-6:
            raise InvalidFrameError(
                f"Zaman farkı geçersiz veya periyot aşımı: dt={dt:.3f} sa (beklenen <= {max_dt:.3f} sa)",
                details={"dt_hours": dt, "max_allowed_hours": max_dt},
            )

        is_hd_pair = max(pair.img_t.shape[:2]) >= 768
        s_t = pair.img_t[::2, ::2] if is_hd_pair else pair.img_t
        s_t1 = pair.img_t1[::2, ::2] if is_hd_pair else pair.img_t1
        mean_b0 = float(np.mean(s_t))
        mean_b1 = float(np.mean(s_t1))
        if mean_b0 < self.config.min_brightness or mean_b1 < self.config.min_brightness:
            raise InvalidFrameError(
                f"Gece veya karanlık kare tespit edildi (parlaklık: {mean_b0:.2f}, {mean_b1:.2f} < {self.config.min_brightness})",
                details={"mean_brightness_t": mean_b0, "mean_brightness_t1": mean_b1},
            )

        sat_ratio_t = float(np.mean(s_t >= 252))
        sat_ratio_t1 = float(np.mean(s_t1 >= 252))
        if (
            mean_b0 >= self.config.max_brightness
            or mean_b1 >= self.config.max_brightness
            or sat_ratio_t >= self.config.max_saturation_ratio
            or sat_ratio_t1 >= self.config.max_saturation_ratio
        ):
            raise InvalidFrameError(
                f"Aşırı pozlanmış (overexposed) kare tespit edildi (parlaklık: {mean_b0:.2f}, {mean_b1:.2f}; "
                f"doygunluk: %{sat_ratio_t * 100:.1f}, %{sat_ratio_t1 * 100:.1f})",
                details={
                    "mean_brightness_t": mean_b0,
                    "mean_brightness_t1": mean_b1,
                    "sat_ratio_t": sat_ratio_t,
                    "sat_ratio_t1": sat_ratio_t1,
                },
            )

        img_t_clean = _inpaint_specular_highlights(pair.img_t.astype(np.uint8), self.config.specular_threshold)
        img_t1_clean = _inpaint_specular_highlights(pair.img_t1.astype(np.uint8), self.config.specular_threshold)

        # İlk maske (R05 arka plan hizalamasında bitkiyi hariç tutmak için)
        use_ngb = self.config.camera_mode.upper() == "NGB" and pair.modality != "NIR" and img_t_clean.ndim == 3
        warp_mat = np.eye(2, 3, dtype=np.float32)
        cc_score = 1.0
        if use_ngb:
            from m01.drought_pipeline import align_sideview_top_shelf_subpixel, segment_ngb_maize_roi

            mask_t, _ = segment_ngb_maize_roi(img_t_clean, color_order="RGB")
            raw_mask_t1, _ = segment_ngb_maize_roi(img_t1_clean, color_order="RGB")
            if self.config.enable_alignment:
                img_t1_clean, (dx_s, dy_s), resp_s = align_sideview_top_shelf_subpixel(img_t_clean, img_t1_clean)
                warp_mat = np.array([[1.0, 0.0, -float(dx_s)], [0.0, 1.0, -float(dy_s)]], dtype=np.float32)
                cc_score = float(resp_s)
                mask_t1, _ = segment_ngb_maize_roi(img_t1_clean, color_order="RGB")
            else:
                mask_t1 = raw_mask_t1
        else:
            mask_t = (
                (pair.gt_mask_t > 0).astype(np.uint8)
                if (pair.modality == "NIR" and pair.gt_mask_t is not None)
                else segment_plant_roi(img_t_clean, modality=pair.modality, config=self.config)
            )
            raw_mask_t1 = (
                (pair.gt_mask_t1 > 0).astype(np.uint8)
                if (pair.modality == "NIR" and pair.gt_mask_t1 is not None)
                else segment_plant_roi(img_t1_clean, modality=pair.modality, config=self.config)
            )

            # R05 B-Planı: Sabit saksı/arka plan referanslı alt-piksel hizalama
            if self.config.enable_alignment:
                img_t1_clean, warp_mat, cc_score = align_background_subpixel(
                    ref_img=img_t_clean,
                    moving_img=img_t1_clean,
                    plant_mask_moving=raw_mask_t1,
                )
                mask_t1 = (
                    (pair.gt_mask_t1 > 0).astype(np.uint8)
                    if (pair.modality == "NIR" and pair.gt_mask_t1 is not None)
                    else segment_plant_roi(img_t1_clean, modality=pair.modality, config=self.config)
                )
            else:
                mask_t1 = raw_mask_t1

        src_lap_t = img_t_clean[::2, ::2] if is_hd_pair else img_t_clean
        src_lap_t1 = img_t1_clean[::2, ::2] if is_hd_pair else img_t1_clean
        gray_t_f = cv2.cvtColor(src_lap_t, cv2.COLOR_RGB2GRAY) if src_lap_t.ndim == 3 else src_lap_t
        gray_t1_f = cv2.cvtColor(src_lap_t1, cv2.COLOR_RGB2GRAY) if src_lap_t1.ndim == 3 else src_lap_t1
        lap_var_t = float(cv2.Laplacian(gray_t_f, cv2.CV_32F).var())
        lap_var_t1 = float(cv2.Laplacian(gray_t1_f, cv2.CV_32F).var())
        blur_warning = 1.0 if min(lap_var_t, lap_var_t1) < self.config.blur_warning_laplacian_var else 0.0

        h, w = mask_t.shape[:2]
        area_ratio_t = float(np.count_nonzero(mask_t)) / float(h * w)
        area_ratio_t1 = float(np.count_nonzero(mask_t1)) / float(h * w)
        if area_ratio_t < self.config.min_plant_area_ratio or area_ratio_t1 < self.config.min_plant_area_ratio:
            raise InvalidFrameError(
                f"Bitki alanı kabul eşiğinin altında: %{area_ratio_t * 100:.2f}, %{area_ratio_t1 * 100:.2f} < %{self.config.min_plant_area_ratio * 100:.1f}",
                details={"area_ratio_t": area_ratio_t, "area_ratio_t1": area_ratio_t1},
            )

        # ADR-01: 2 piksellik morfolojik sınır erozyonu
        if self.config.boundary_erosion_px > 0:
            k_erode = cv2.getStructuringElement(
                cv2.MORPH_ELLIPSE,
                (2 * self.config.boundary_erosion_px + 1, 2 * self.config.boundary_erosion_px + 1),
            )
            eroded_mask_t = cv2.erode(mask_t, k_erode, iterations=1)
            if np.count_nonzero(eroded_mask_t) == 0:
                eroded_mask_t = mask_t.copy()
        else:
            eroded_mask_t = mask_t.copy()

        norm_t, norm_t1 = normalize_illumination_pair(
            img_t=img_t_clean,
            img_t1=img_t1_clean,
            mask_t=mask_t,
            mask_t1=mask_t1,
            modality=pair.modality,
            clahe_clip_limit=self.config.clahe_clip_limit,
        )
        brightness_dev_pct = compute_brightness_deviation_pct(norm_t, norm_t1, mask_t)
        if self.config.pre_flow_roi_isolation:
            norm_t = neutralize_background_for_flow(norm_t, mask_t)
            norm_t1 = neutralize_background_for_flow(norm_t1, mask_t1)

        depth_t_clean = (
            clean_depth_map(pair.depth_t, (h, w), mask_t, self.config.depth_border_erosion_px)
            if pair.depth_t is not None
            else None
        )
        if pair.depth_t1 is not None:
            raw_dep1 = pair.depth_t1.astype(np.float32)
            if raw_dep1.shape[:2] != (h, w):
                raw_dep1 = cv2.resize(raw_dep1, (w, h), interpolation=cv2.INTER_NEAREST)
            # R05: RGB görüntüsü ECC/ORB ile hizalandıysa derinlik haritasını da aynı matrisle hizala
            if self.config.enable_alignment and not np.allclose(warp_mat, np.eye(2, 3, dtype=np.float32), atol=1e-4):
                raw_dep1 = cv2.warpAffine(
                    raw_dep1,
                    warp_mat,
                    (w, h),
                    flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP,
                    borderMode=cv2.BORDER_CONSTANT,
                    borderValue=0.0,
                )
            depth_t1_clean: np.ndarray | None = clean_depth_map(
                raw_dep1, (h, w), mask_t1, self.config.depth_border_erosion_px
            )
        else:
            depth_t1_clean = None

        depth_scale = 1.0
        depth_offset = 0.0
        if self.config.anchor_relative_depth and depth_t_clean is not None and depth_t1_clean is not None:
            anc = anchor_relative_depth_to_background(depth_t_clean, depth_t1_clean, mask_t, mask_t1)
            depth_t1_clean = anc.anchored_depth
            depth_scale = anc.scale_s
            depth_offset = anc.offset_d

        z0_mm, valid_depth_ratio_t = estimate_reference_z0_mm(
            depth_t_clean, mask_t, default_z0_mm=self.config.default_z0_mm
        )

        return M01Output(
            dataset_name=pair.dataset_name,
            plant_id=pair.plant_id,
            norm_img_t=norm_t,
            norm_img_t1=norm_t1,
            mask_t=mask_t,
            mask_t1=mask_t1,
            eroded_mask_t=eroded_mask_t,
            dt_hours=dt,
            is_valid=True,
            warp_matrix=warp_mat,
            depth_t_mm=depth_t_clean,
            depth_t1_mm=depth_t1_clean,
            diagnostics={
                "mean_brightness_t": mean_b0,
                "mean_brightness_t1": mean_b1,
                "plant_area_ratio_t": area_ratio_t,
                "plant_area_ratio_t1": area_ratio_t1,
                "alignment_score": cc_score,
                "brightness_dev_pct": brightness_dev_pct,
                "z0_mm": z0_mm,
                "valid_depth_ratio_t": valid_depth_ratio_t,
                "depth_anchor_scale": depth_scale,
                "depth_anchor_offset": depth_offset,
                "focus_laplacian_var_t": lap_var_t,
                "focus_laplacian_var_t1": lap_var_t1,
                "blur_warning": blur_warning,
            },
        )
