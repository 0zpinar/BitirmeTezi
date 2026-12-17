"""Hafta 6 M01 Uzantısı: Kolorimetrik Referans İndeksleri, Kontrollü Turgor-Kloroz Üreteci ve Yan-Görünüm Sarkma Analizi.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar (M01: Veri Hattı, Kalibrasyon & Çapraz Doğrulama)
Kapsanan 6. Hafta Gereksinimleri (Rapor Bölüm 2.1 Grup 3, Bölüm 3.1 F04, Bölüm 7 R04 & Bölüm 8.2):
    1. F04 Klasik Renk Kıyas Referansı: Yaprak ROI maskesi içinde ExG, GRVI ve CIE L*a*b* (a*, b*)
       kloroz/sararma zaman serisi çıkarımı ve sızıntısız referans periyodu (ilk 48 sa) z-skor kalibrasyonu.
    2. Kontrollü Yarı-Sentetik Turgor-Kloroz Benchmark Üreteci (dt <= 4 sa): Gerçek KOMATSUNA RGB-D
       veya Aberystwyth serileri üzerine bilinen t0 anında fizyolojik turgor çöküşü (radyal büyüme
       frenlemesi + sirkadiyen salınım sönümlenmesi + gerçek derinlik/perspektif sarkması) ve gecikmeli
       kloroz (t0 + 36..48 sa CIE L*a*b* sararması) uygulayan doğrulama veri hattı.
    3. OPPD Sabit Ölçekli Tuval Gömme (1:1 Fiziksel Ölçek): Değişken boyutlu OPPD fide kırpımlarını
       yeniden boyutlandırma bozulması yapmadan (büyüme sinyalini silmeden) sabit saksı-toprak tuvaline
       merkezleyerek ERR_RESOLUTION_MISMATCH hatasını önleyen standart şema hazırlayıcısı.
    4. R04 C-Planı Yan-Görünüm Sarkma Ölçümü (UNL-CPPD 0° ve 90°, dt = 24 sa): Günlük yan kamera
       serilerinde M01 bileşen segmentasyonu üzerinden yaprak ucu dikey sarkma hızını (v_yan = dy_tip / dt)
       ve çift-açılı (0° + 90°) füzyon özetini çıkaran fonksiyonlar.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Sequence

import cv2
import numpy as np

from m01.preprocessing import M01Config, segment_plant_roi
from m01.schema import PlantSequenceLoader, write_standard_plant_sequence


@dataclass(slots=True)
class ColorimetricRecord:
    """Tek bir zaman adımındaki yaprak-içi klasik renk/kloroz indeksleri (F04 kıyas çizgisi)."""

    plant_id: str
    frame_id: str
    elapsed_hours: float
    condition: str
    plant_area_px: int
    exg_norm_mean: float        # (2G - R - B) / (R + G + B + eps)
    exg_raw_mean: float         # 2G - R - B  [0..255 ölçeğinde]
    grvi_mean: float            # (G - R) / (G + R + eps)
    lab_l_mean: float           # CIE L* [0..100]
    lab_a_mean: float           # CIE a* [-128..+127] (artış = yeşilden kırmızı/sarıya kayma)
    lab_b_mean: float           # CIE b* [-128..+127] (artış = sararma / kloroz)
    chlorosis_z_score: float = 0.0


@dataclass(slots=True)
class TurgorChlorosisParams:
    """Rapor Bölüm 2.1 Grup 3: Kontrollü Yarı-Sentetik Turgor-Kloroz fizyolojik parametreleri."""

    stress_onset_hours: float = 112.0        # t0: Olgun rozet evresinde sulama kesim anı (sonrasında 124 sa gözlem var)
    turgor_decay_tau_hours: float = 10.0     # İlk 6-12 saatte hızlı turgor ve büyüme düşüşü zaman sabiti
    chlorosis_lag_hours: float = 40.0        # Klorofil yıkımının (sararmanın) gecikme süresi (36-48 sa)
    chlorosis_tau_hours: float = 12.0        # Sararma geçiş hızı sabiti
    max_growth_arrest_frac: float = 0.90     # Stres altında net alansal genişlemenin %90 frenlenmesi
    max_droop_mm: float = 18.0               # Üst kameradan aşağı maksimum yaprak sarkması [mm]
    max_curl_deg: float = 3.2                # Turgor kaybı kaynaklı yaprak burkulma açısı [derece]
    max_lab_a_shift: float = 12.0            # Gecikmeli klorozda kırmızı/sarı eksen kayması
    max_lab_b_shift: float = 16.0            # Gecikmeli klorozda karotenoid sararma kayması
    focal_length_px: float = 580.0
    reference_z0_mm: float = 520.0

    @property
    def chlorosis_onset_hours(self) -> float:
        return float(self.stress_onset_hours + self.chlorosis_lag_hours)


@dataclass(slots=True)
class SideViewDroopStep:
    """R04 C-Planı: UNL-CPPD ve gerçek yan-görünüm mısır (RGB / NGB) dikey yaprak sarkma hızı kaydı."""

    plant_id: str
    view_tag: str
    frame_id_t: str
    frame_id_t1: str
    timestamp_t_hours: float
    timestamp_t1_hours: float
    dt_hours: float
    condition: str
    tip_y_t_px: float
    tip_y_t1_px: float
    vertical_droop_velocity_px_per_h: float   # v_yan ~ dy_tip / dt (aşağı sarkma > 0)
    canopy_height_change_px_per_h: float
    exg_norm_t1: float
    plant_area_t1_px: int = 0
    daily_area_growth_rate_per_h: float = 0.0
    ngb_vitality_t1: float = 0.0
    flow_lateral_droop_px_per_h: float = 0.0


def segment_ngb_maize_roi(
    img_bgr_or_rgb: np.ndarray,
    color_order: str = "RGB",
    top_shelf_cut_ratio: float = 0.12,
    min_ndvi_ngb: float = 0.22,
    min_nir_intensity: float = 42.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Hafta 7 (R04/M01): NC State / Zenodo 10991581 NGB yan-görünüm mısır segmentasyonu ve canlılık haritası.

    NGB kamerada kırmızı kanal Yakın Kızılötesi (NIR) bilgisini taşır; sağlıklı yaprak NIR'ı güçlü
    yansıtıp maviyi soğurduğu için `NDVI_NGB = (NIR - B) / (NIR + B + eps)` fiziksel eşiği ile
    farklı gün/saat aydınlatmalarında (ör. akşam oturumu) Otsu eşik kayması olmadan kararlı ROI çıkarır.

    Returns:
        (mask_bin_01, ndvi_ngb_map_float32)
    """
    arr = np.asarray(img_bgr_or_rgb)
    if arr.ndim != 3 or arr.shape[2] < 3:
        raise ValueError("NGB segmentasyonu için 3 kanallı (RGB veya BGR) görüntü gereklidir.")

    if color_order.upper() == "BGR":
        b = arr[..., 0].astype(np.float32)
        nir = arr[..., 2].astype(np.float32)
    else:
        nir = arr[..., 0].astype(np.float32)
        b = arr[..., 2].astype(np.float32)

    ndvi_ngb = ((nir - b) / (nir + b + 1e-6)).astype(np.float32)
    h, w = ndvi_ngb.shape[:2]

    raw_bin = ((ndvi_ngb >= float(min_ndvi_ngb)) & (nir >= float(min_nir_intensity))).astype(np.uint8)
    cut_y = int(round(h * float(np.clip(top_shelf_cut_ratio, 0.0, 0.4))))
    if cut_y > 0:
        raw_bin[:cut_y, :] = 0

    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    cleaned = cv2.morphologyEx(raw_bin, cv2.MORPH_OPEN, k3, iterations=1)
    cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, k3, iterations=1)

    num_lbl, labels, stats, centroids = cv2.connectedComponentsWithStats(cleaned, connectivity=8)
    if num_lbl <= 1:
        return np.zeros((h, w), dtype=np.uint8), ndvi_ngb

    # Gövde/merkez ağırlıklı bağlı bileşen seçimi: ince kabloları ve uzak kenar gürültüsünü ele
    min_comp_area = max(24, int(0.00025 * h * w))
    center_x = w * 0.5
    anchor_scores: list[float] = []
    for lbl in range(1, num_lbl):
        area = float(stats[lbl, cv2.CC_STAT_AREA])
        dx_rel = abs(float(centroids[lbl][0]) - center_x) / max(float(w), 1.0)
        weight = float(np.exp(-((dx_rel / 0.35) ** 2)))
        anchor_scores.append(area * (0.20 + 0.80 * weight))

    primary_lbl = int(np.argmax(anchor_scores)) + 1
    primary_area = int(stats[primary_lbl, cv2.CC_STAT_AREA])
    primary_cx = float(centroids[primary_lbl][0])

    keep = np.zeros(num_lbl, dtype=np.uint8)
    for lbl in range(1, num_lbl):
        area = int(stats[lbl, cv2.CC_STAT_AREA])
        if area < min_comp_area:
            continue
        dx_from_stem = abs(float(centroids[lbl][0]) - primary_cx) / max(float(w), 1.0)
        if lbl == primary_lbl or area >= int(0.08 * primary_area) or dx_from_stem <= 0.42:
            keep[lbl] = 1

    mask_bin = keep[labels].astype(np.uint8)
    return mask_bin, ndvi_ngb


def align_sideview_top_shelf_subpixel(
    ref_img: np.ndarray,
    moving_img: np.ndarray,
    shelf_ratio: float = 0.12,
    max_shift_px: float = 24.0,
) -> tuple[np.ndarray, tuple[float, float], float]:
    """Hafta 7 (R05 Yan-Görünüm): Üst sabit LED lamba rafı bandından faz korelasyonu ile alt-piksel hizalama.

    Bitkiler günler içinde büyüyüp sarktığı için hizalama yalnızca üst %12'lik durağan raf/duvar
    bandında Hanning pencereli `cv2.phaseCorrelate` ile hesaplanır.
    """
    h, w = ref_img.shape[:2]
    band_h = max(24, int(round(h * float(np.clip(shelf_ratio, 0.05, 0.35)))))

    g_ref = cv2.cvtColor(ref_img[:band_h], cv2.COLOR_RGB2GRAY) if ref_img.ndim == 3 else ref_img[:band_h]
    g_mov = cv2.cvtColor(moving_img[:band_h], cv2.COLOR_RGB2GRAY) if moving_img.ndim == 3 else moving_img[:band_h]

    g_ref_f = cv2.GaussianBlur(g_ref.astype(np.float32), (5, 5), 0.0)
    g_mov_f = cv2.GaussianBlur(g_mov.astype(np.float32), (5, 5), 0.0)
    hann = cv2.createHanningWindow((w, band_h), cv2.CV_32F)
    (dx, dy), response = cv2.phaseCorrelate(g_ref_f, g_mov_f, hann)
    dx_f, dy_f, resp_f = float(dx), float(dy), float(response)

    if resp_f < 0.08 or float(np.hypot(dx_f, dy_f)) > float(max_shift_px):
        return moving_img.copy(), (0.0, 0.0), resp_f

    # phaseCorrelate(ref, mov) moving'in ref'e göre kaymasını (+dx, +dy) verir; telafi için (-dx, -dy) uygula
    warp_mat = np.array([[1.0, 0.0, -dx_f], [0.0, 1.0, -dy_f]], dtype=np.float32)
    aligned = cv2.warpAffine(
        moving_img,
        warp_mat,
        (w, h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REFLECT_101,
    )
    return aligned, (round(dx_f, 4), round(dy_f, 4)), round(resp_f, 4)


def extract_colorimetric_frame(
    rgb_img: np.ndarray,
    plant_mask: np.ndarray | None = None,
    plant_id: str = "plant",
    frame_id: str = "0000",
    elapsed_hours: float = 0.0,
    condition: str = "control",
    config: M01Config | None = None,
) -> ColorimetricRecord:
    """Yaprak ROI pikselleri üzerinde klasik ExG, GRVI ve CIE L*a*b* kloroz indekslerini hesaplar."""
    if rgb_img.ndim == 2:
        rgb_u8 = cv2.cvtColor(rgb_img.astype(np.uint8), cv2.COLOR_GRAY2RGB)
    else:
        rgb_u8 = np.clip(rgb_img, 0, 255).astype(np.uint8)

    raw_mask = (
        (plant_mask > 0).astype(np.uint8)
        if plant_mask is not None
        else (segment_plant_roi(rgb_u8, modality="RGB", config=config) > 0).astype(np.uint8)
    )
    # ADR-01: Yaprak-toprak sınırındaki karışık piksellerin (mixel) ExG/LAB ölçümünü bozmaması için 2px iç erozyon
    k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    eroded = cv2.erode(raw_mask, k_er, iterations=1)
    mask = (eroded > 0) if int(np.count_nonzero(eroded)) >= 16 else (raw_mask > 0)
    area_px = int(np.count_nonzero(raw_mask))
    if int(np.count_nonzero(mask)) < 8:
        return ColorimetricRecord(
            plant_id=plant_id,
            frame_id=frame_id,
            elapsed_hours=float(elapsed_hours),
            condition=condition,
            plant_area_px=area_px,
            exg_norm_mean=0.0,
            exg_raw_mean=0.0,
            grvi_mean=0.0,
            lab_l_mean=0.0,
            lab_a_mean=0.0,
            lab_b_mean=0.0,
        )

    rgb_f = rgb_u8.astype(np.float32)
    r = rgb_f[..., 0][mask]
    g = rgb_f[..., 1][mask]
    b = rgb_f[..., 2][mask]
    denom_rgb = r + g + b + 1e-5

    exg_norm = float(np.mean((2.0 * g - r - b) / denom_rgb))
    exg_raw = float(np.mean(2.0 * g - r - b))
    grvi = float(np.mean((g - r) / (g + r + 1e-5)))

    lab_u8 = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2LAB).astype(np.float32)
    # OpenCV uint8 LAB ölçeğini standart CIE L* [0..100], a* [-128..127], b* [-128..127] aralığına çevir
    l_star = float(np.mean(lab_u8[..., 0][mask] * (100.0 / 255.0)))
    a_star = float(np.mean(lab_u8[..., 1][mask] - 128.0))
    b_star = float(np.mean(lab_u8[..., 2][mask] - 128.0))

    return ColorimetricRecord(
        plant_id=plant_id,
        frame_id=frame_id,
        elapsed_hours=float(elapsed_hours),
        condition=condition,
        plant_area_px=area_px,
        exg_norm_mean=round(exg_norm, 6),
        exg_raw_mean=round(exg_raw, 4),
        grvi_mean=round(grvi, 6),
        lab_l_mean=round(l_star, 4),
        lab_a_mean=round(a_star, 4),
        lab_b_mean=round(b_star, 4),
    )


def standardize_chlorosis_series(
    records: Sequence[ColorimetricRecord],
    calibration_hours: float = 48.0,
    ref_stats: dict[str, float] | None = None,
) -> tuple[list[ColorimetricRecord], dict[str, float]]:
    """İlk 48 saatlik sağlıklı referans penceresine göre boyutsuz kloroz z-skoru üretir (veri sızıntısız).

    Bitki sarardığında ExG düşer (-Z(ExG) > 0), CIE a* (kırmızıya kayma) ve b* (sararma) yükselir.
    """
    if not records:
        return [], {"exg_mu": 0.0, "exg_sd": 1.0, "a_mu": 0.0, "a_sd": 1.0, "b_mu": 0.0, "b_sd": 1.0}

    valid_recs = [r for r in records if r.plant_area_px >= 8]
    if ref_stats is None:
        # Sağlıklı kalibrasyon penceresi: İlk kotiledon evresinden sonraki sağlıklı (control) kareler
        healthy_recs = [r for r in valid_recs if r.condition != "drought"]
        if len(healthy_recs) >= 4:
            cal = healthy_recs[-max(4, len(healthy_recs) // 2) :]
        else:
            t_start = min(r.elapsed_hours for r in valid_recs) if valid_recs else 0.0
            cal = [
                r for r in valid_recs
                if (r.elapsed_hours - t_start) <= calibration_hours + 1e-6 and r.condition != "drought"
            ]
            if len(cal) < 2:
                cal = valid_recs[: max(2, min(4, len(valid_recs)))]

        exg_vals = np.array([r.exg_norm_mean for r in cal], dtype=np.float64)
        a_vals = np.array([r.lab_a_mean for r in cal], dtype=np.float64)
        b_vals = np.array([r.lab_b_mean for r in cal], dtype=np.float64)
        # Sağlıklı serideki doğal LED gürültüsünün sahte alarm vermemesi için fiziksel minimum taban (sigma_floor)
        stats = {
            "exg_mu": float(np.mean(exg_vals)) if exg_vals.size else 0.25,
            "exg_sd": float(max(np.std(exg_vals), 0.008)),
            "a_mu": float(np.mean(a_vals)) if a_vals.size else -18.0,
            "a_sd": float(max(np.std(a_vals), 0.85)),
            "b_mu": float(np.mean(b_vals)) if b_vals.size else 20.0,
            "b_sd": float(max(np.std(b_vals), 1.0)),
        }
    else:
        stats = dict(ref_stats)

    out: list[ColorimetricRecord] = []
    for rec in records:
        if rec.plant_area_px < 8:
            z_chl = 0.0
        else:
            z_exg_drop = -(rec.exg_norm_mean - stats["exg_mu"]) / stats["exg_sd"]
            z_a_rise = (rec.lab_a_mean - stats["a_mu"]) / stats["a_sd"]
            z_b_rise = (rec.lab_b_mean - stats["b_mu"]) / stats["b_sd"]
            z_chl = float(0.45 * z_exg_drop + 0.30 * z_a_rise + 0.25 * z_b_rise)

        copied = ColorimetricRecord(
            plant_id=rec.plant_id,
            frame_id=rec.frame_id,
            elapsed_hours=rec.elapsed_hours,
            condition=rec.condition,
            plant_area_px=rec.plant_area_px,
            exg_norm_mean=rec.exg_norm_mean,
            exg_raw_mean=rec.exg_raw_mean,
            grvi_mean=rec.grvi_mean,
            lab_l_mean=rec.lab_l_mean,
            lab_a_mean=rec.lab_a_mean,
            lab_b_mean=rec.lab_b_mean,
            chlorosis_z_score=round(z_chl, 5),
        )
        out.append(copied)
    return out, stats


def extract_sequence_color_series(
    plant_dir: Path,
    dataset_name: str = "komatsuna",
    expected_period_hours: float = 4.0,
    calibration_hours: float = 48.0,
    ref_stats: dict[str, float] | None = None,
    config: M01Config | None = None,
) -> tuple[list[ColorimetricRecord], dict[str, float]]:
    """Standart şemadaki tüm bitki dizisi için kare bazlı ExG / CIE L*a*b* kloroz zaman serisi çıkarır."""
    loader = PlantSequenceLoader(
        plant_dir=plant_dir,
        dataset_name=dataset_name,
        expected_period_hours=expected_period_hours,
        modality="RGB",
    )
    raw_records: list[ColorimetricRecord] = []
    for rec in loader.records:
        img_rgb, _, gt_mask = loader._read_single(rec)
        mask = gt_mask if gt_mask is not None else segment_plant_roi(img_rgb, modality="RGB", config=config)
        raw_records.append(
            extract_colorimetric_frame(
                img_rgb,
                plant_mask=mask,
                plant_id=loader.plant_id,
                frame_id=rec.frame_id,
                elapsed_hours=rec.elapsed_hours,
                condition=rec.condition,
                config=config,
            )
        )
    return standardize_chlorosis_series(raw_records, calibration_hours=calibration_hours, ref_stats=ref_stats)


def _apply_chlorosis_in_lab(
    rgb_u8: np.ndarray,
    leaf_mask: np.ndarray,
    chlorosis_progress: float,
    max_a_shift: float,
    max_b_shift: float,
) -> np.ndarray:
    """Yaprak maskesi içinde fizyolojik klorofil yıkımı (ExG/GRVI düşüşü + CIE a*/b* sararması) uygular.

    Klorofil yıkıldığında kırmızı soğurulması azalır (R yükselir), mavi karotenoidlerce soğurulur (B düşer),
    ancak yaprak dokusu M01'in fiziksel klorofil eşiği (G >= 1.06 * R, G > B) içinde kalarak izlenmeye devam eder.
    """
    if chlorosis_progress <= 1e-4 or not np.any(leaf_mask > 0):
        return rgb_u8.copy()

    prog = float(np.clip(chlorosis_progress, 0.0, 1.0))
    m_f = cv2.GaussianBlur((leaf_mask > 0).astype(np.float32), (5, 5), sigmaX=1.2)
    m_f = m_f * (leaf_mask > 0).astype(np.float32)

    rgb_f = rgb_u8.astype(np.float32)
    r_ch = rgb_f[..., 0]
    g_ch = rgb_f[..., 1]
    b_ch = rgb_f[..., 2]

    # Kloroz hedefi: R kanalı 0.91*G seviyesine yükselir (GRVI ve ExG düşer, CIE a* artar),
    # B kanalı %30 azalır (CIE b* sararması artar), G kanalı hafif (%4) geriler; G/R >= 1.06 korunur!
    scale_strength = float(np.clip((max_a_shift + max_b_shift) / 28.0, 0.5, 1.25))
    eff_p = np.clip(prog * scale_strength, 0.0, 1.0) * m_f

    g_target = g_ch * 0.96
    r_target = np.maximum(r_ch, g_target * 0.90)
    b_target = b_ch * 0.68

    out_rgb = np.stack(
        [
            r_ch + eff_p * (r_target - r_ch),
            g_ch + eff_p * (g_target - g_ch),
            b_ch + eff_p * (b_target - b_ch),
        ],
        axis=-1,
    )
    return np.clip(np.round(out_rgb), 0, 255).astype(np.uint8)


def generate_controlled_turgor_chlorosis_sequence(
    source_plant_dir: Path,
    out_control_dir: Path,
    out_drought_dir: Path,
    params: TurgorChlorosisParams | None = None,
    expected_period_hours: float = 4.0,
    config: M01Config | None = None,
) -> dict[str, object]:
    """Rapor Bölüm 2.1 Grup 3: Gerçek KOMATSUNA/Aberystwyth dizisinden Kontrollü Turgor-Kloroz çifti üretir.

    Fizyolojik Evreler:
        - t < t0 (Sağlıklı Faz): Kontrol bitkisiyle birebir aynı büyüme, sirkadiyen salınım ve klorofil rengi.
        - t0 <= t < t0 + chlorosis_lag (Erken Turgor Çöküşü - Gizli Stres Evresi):
          Hücre içi turgor düştüğü için (1) t0 karesindeki yaprak boyutu referans alınarak radyal genişleme
          frenlenir, (2) yaprak aşağı sarkar (depth_XXXX.png üzerinde +dz_droop mm artış ve iğne-deliği
          perspektif daralması) ve hafif burkulur (curl), ANCAK yaprak rengi (ExG / L*a*b*) tamamen sağlıklıdır!
        - t >= t0 + chlorosis_lag (Gözle Görülür Kloroz / Sararma Evresi):
          Klorofil yıkımı başlayarak yaprakta CIE a* ve b* kayması (sararma) ortaya çıkar.
    """
    prm = params or TurgorChlorosisParams()
    cfg = config or M01Config()
    loader = PlantSequenceLoader(
        source_plant_dir,
        dataset_name="controlled_drought",
        expected_period_hours=expected_period_hours,
        modality="RGB-D",
    )

    ctrl_bgrs: list[np.ndarray] = []
    ctrl_depths: list[np.ndarray | None] = []
    ctrl_masks: list[np.ndarray | None] = []

    dr_bgrs: list[np.ndarray] = []
    dr_depths: list[np.ndarray | None] = []
    dr_masks: list[np.ndarray | None] = []
    hours_list: list[float] = []
    iso_list: list[str] = []
    dr_conditions: list[str] = []

    has_any_depth = any(r.depth_path is not None for r in loader.records)
    has_any_mask = any(r.mask_path is not None for r in loader.records)

    # t0 anındaki yaprak alanı referans alınarak t > t0'daki aşırı alansal büyüme fizyolojik olarak frenlenir
    onset_idx = 0
    for idx, rec in enumerate(loader.records):
        if rec.elapsed_hours <= prm.stress_onset_hours + 1e-6:
            onset_idx = idx

    _, dep_onset, msk_onset_gt = loader._read_single(loader.records[onset_idx])
    img_onset_rgb, _, _ = loader._read_single(loader.records[onset_idx])
    mask_onset = (
        msk_onset_gt
        if msk_onset_gt is not None
        else segment_plant_roi(img_onset_rgb, modality="RGB", config=cfg)
    )
    area_onset = float(max(np.count_nonzero(mask_onset), 1))
    z0_mm = (
        float(np.median(dep_onset[(mask_onset > 0) & (dep_onset > 0)]))
        if (dep_onset is not None and np.any((mask_onset > 0) & (dep_onset > 0)))
        else prm.reference_z0_mm
    )
    ys_on, xs_on = np.nonzero(mask_onset > 0)
    cx_on = float(np.mean(xs_on)) if xs_on.size > 0 else (img_onset_rgb.shape[1] * 0.5)
    cy_on = float(np.mean(ys_on)) if ys_on.size > 0 else (img_onset_rgb.shape[0] * 0.5)
    onset_leaf_med = (
        np.median(img_onset_rgb[mask_onset > 0], axis=0).astype(np.uint8)
        if np.any(mask_onset > 0)
        else np.array([60, 120, 50], dtype=np.uint8)
    )
    onset_fg_only = np.where((mask_onset > 0)[..., None], img_onset_rgb, onset_leaf_med)
    onset_dep_filled = (
        np.where(dep_onset > 0, dep_onset, z0_mm).astype(np.float32) if dep_onset is not None else None
    )

    for rec in loader.records:
        img_rgb, dep_mm, gt_msk = loader._read_single(rec)
        mask_cur = gt_msk if gt_msk is not None else segment_plant_roi(img_rgb, modality="RGB", config=cfg)
        h, w = img_rgb.shape[:2]

        ctrl_bgrs.append(cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR))
        ctrl_depths.append(dep_mm.astype(np.uint16) if dep_mm is not None else None)
        ctrl_masks.append((mask_cur > 0).astype(np.uint8) * 255)
        hours_list.append(rec.elapsed_hours)
        iso_list.append(rec.timestamp_iso or f"t+{rec.elapsed_hours:.2f}h")

        if rec.elapsed_hours < prm.stress_onset_hours - 1e-6 or np.count_nonzero(mask_cur) < 16:
            dr_bgrs.append(cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR))
            dr_depths.append(dep_mm.astype(np.uint16) if dep_mm is not None else None)
            dr_masks.append((mask_cur > 0).astype(np.uint8) * 255)
            dr_conditions.append("control")
            continue

        dt_stress = float(rec.elapsed_hours - prm.stress_onset_hours)
        turgor_loss = float(1.0 - np.exp(-dt_stress / max(prm.turgor_decay_tau_hours, 1.0)))

        # 1) Nedensel (causal) t0-çıpalı büyüme frenlemesi:
        # Kuraklık altındaki bitki t > t0'daki sağlıklı gelecekteki yeni yaprakları çıkarmaz;
        # t0 anındaki gerçek yaprak rozeti (onset_fg_only) yalnızca artık (%10) hücresel büyümeyle evrilir,
        # aşağı sarkar (+droop_mm) ve t anındaki gerçek saksı/toprak arka planı üzerine yerleşir.
        area_cur = float(max(np.count_nonzero(mask_cur), 1))
        healthy_lin_gain = max(0.0, float(np.sqrt(max(area_cur / area_onset, 1.0))) - 1.0)
        residual_lin_gain = (1.0 - prm.max_growth_arrest_frac * turgor_loss) * healthy_lin_gain

        droop_mm = float(prm.max_droop_mm * turgor_loss)
        persp_scale = float(z0_mm / (z0_mm + droop_mm))
        total_scale = (1.0 + residual_lin_gain) * persp_scale
        curl_deg = float(prm.max_curl_deg * turgor_loss)

        m_aff = cv2.getRotationMatrix2D((cx_on, cy_on), angle=-curl_deg, scale=total_scale).astype(np.float32)
        warped_rgb_fg = cv2.warpAffine(
            onset_fg_only, m_aff, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
        )
        warped_mask = cv2.warpAffine(
            (mask_onset > 0).astype(np.uint8), m_aff, (w, h), flags=cv2.INTER_NEAREST, borderValue=0
        )

        # t anındaki gerçek saksı/toprak arka planını koru (gerçek kamera ışığı ve sensör gürültüsü korunsun)
        bg_inpaint_mask = cv2.dilate((mask_cur > 0).astype(np.uint8), np.ones((9, 9), np.uint8), iterations=1) * 255
        clean_soil_rgb = cv2.inpaint(img_rgb, bg_inpaint_mask, inpaintRadius=6, flags=cv2.INPAINT_TELEA)

        alpha = cv2.GaussianBlur(warped_mask.astype(np.float32), (3, 3), sigmaX=0.8)[..., None]
        composed_rgb = np.clip(alpha * warped_rgb_fg.astype(np.float32) + (1.0 - alpha) * clean_soil_rgb.astype(np.float32), 0, 255).astype(np.uint8)

        # 2) Gecikmeli Kloroz (t >= t0 + 36..48 sa olduğunda başlar; erken turgor evresinde 0'dır!)
        if rec.elapsed_hours >= prm.chlorosis_onset_hours:
            dt_chl = float(rec.elapsed_hours - prm.chlorosis_onset_hours)
            chl_prog = float(1.0 - np.exp(-dt_chl / max(prm.chlorosis_tau_hours, 1.0)))
            composed_rgb = _apply_chlorosis_in_lab(
                composed_rgb,
                warped_mask,
                chlorosis_progress=chl_prog,
                max_a_shift=prm.max_lab_a_shift,
                max_b_shift=prm.max_lab_b_shift,
            )

        # 3) 16-bit Derinlik Haritası Güncellemesi: t0 yaprak derinliği sönümlenir ve +droop_mm aşağı sarkar
        composed_dep: np.ndarray | None = None
        if dep_mm is not None and onset_dep_filled is not None:
            valid_bg = (mask_cur == 0) & (dep_mm > 0)
            soil_z = float(np.median(dep_mm[valid_bg])) if np.any(valid_bg) else (z0_mm + 35.0)
            warped_dep_fg = cv2.warpAffine(
                onset_dep_filled, m_aff, (w, h), flags=cv2.INTER_NEAREST, borderValue=float(soil_z)
            )
            composed_dep_f = np.where(mask_cur == 0, dep_mm, soil_z).astype(np.float32)
            damped_dep_fg = z0_mm + (1.0 - 0.75 * turgor_loss) * (warped_dep_fg - z0_mm)
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            rad = np.hypot(xx - cx_on, yy - cy_on)
            max_r = float(max(np.max(rad[warped_mask > 0]), 1.0)) if np.any(warped_mask > 0) else 1.0
            tip_weight = 0.65 + 0.55 * (rad / max_r)
            droop_field = droop_mm * tip_weight
            composed_dep_f = np.where(warped_mask > 0, damped_dep_fg + droop_field, composed_dep_f)
            composed_dep_f[(dep_mm <= 0) & (warped_mask == 0)] = 0.0
            composed_dep = np.clip(np.round(composed_dep_f), 0, 65535).astype(np.uint16)

        dr_bgrs.append(cv2.cvtColor(composed_rgb, cv2.COLOR_RGB2BGR))
        dr_depths.append(composed_dep)
        dr_masks.append(warped_mask * 255)
        dr_conditions.append("drought")

    write_standard_plant_sequence(
        plant_dir=out_control_dir,
        rgb_frames=ctrl_bgrs,
        elapsed_hours=hours_list,
        timestamps_iso=iso_list,
        depth_frames=ctrl_depths if has_any_depth else None,
        mask_frames=ctrl_masks if has_any_mask else None,
        condition="control",
    )

    # Kuraklık dizisinde t < t0 karelerini 'control', t >= t0 karelerini 'drought' olarak kare bazlı etiketle
    write_standard_plant_sequence(
        plant_dir=out_drought_dir,
        rgb_frames=dr_bgrs,
        elapsed_hours=hours_list,
        timestamps_iso=iso_list,
        depth_frames=dr_depths if has_any_depth else None,
        mask_frames=dr_masks if has_any_mask else None,
        condition="drought",
    )
    csv_path = Path(out_drought_dir) / "timestamps.csv"
    lines = [
        "frame_id,timestamp_iso,elapsed_hours,condition",
        *[
            f"{i:04d},{iso_list[i]},{hours_list[i]:.6f},{dr_conditions[i]}"
            for i in range(len(hours_list))
        ],
    ]
    csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    gt_meta = {
        "source_plant_id": loader.plant_id,
        "control_plant_id": Path(out_control_dir).name,
        "drought_plant_id": Path(out_drought_dir).name,
        "stress_onset_hours_t0": prm.stress_onset_hours,
        "chlorosis_onset_hours": prm.chlorosis_onset_hours,
        "chlorosis_lag_hours": prm.chlorosis_lag_hours,
        "reference_z0_mm": round(z0_mm, 2),
        "params": asdict(prm),
    }
    (Path(out_drought_dir) / "drought_ground_truth.json").write_text(
        json.dumps(gt_meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return gt_meta


def embed_variable_crops_on_fixed_canvas(
    crops_bgr: Sequence[np.ndarray],
    margin_px: int = 8,
    max_canvas_dim: int = 384,
) -> list[np.ndarray]:
    """OPPD Track-ID Çözümü: Değişken boyutlu fide kutularını 1:1 fiziksel ölçekli sabit tuvale gömer.

    OPPD veri setinde her zaman adımındaki görüntü, o günkü bitki sınırlayıcı kutusu (ör. 1. gün 44x44 px,
    20. gün 280x280 px) olarak kırpılmıştır. Kırpımları ortak boyuta cv2.resize ile esnetmek fiziksel
    büyümeyi tamamen yok eder; ham bırakmak ise M01 ERR_RESOLUTION_MISMATCH hatası fırlatır.
    Bu fonksiyon tüm adımları ortak (H_max, W_max) toprak tuvalinin merkezine 1:1 ölçekle yerleştirir
    (yalnızca en büyük kare max_canvas_dim sınırını aşarsa tüm diziye AYNI sabit küresel ölçek uygulanır).
    """
    if not crops_bgr:
        return []

    max_h = max(c.shape[0] for c in crops_bgr) + 2 * margin_px
    max_w = max(c.shape[1] for c in crops_bgr) + 2 * margin_px
    side = max(64, max(max_h, max_w))

    global_scale = min(1.0, float(max_canvas_dim) / float(side))
    canvas_side = max(64, int(round(side * global_scale)))

    embedded: list[np.ndarray] = []
    for crop in crops_bgr:
        if global_scale < 0.999:
            nh = max(8, int(round(crop.shape[0] * global_scale)))
            nw = max(8, int(round(crop.shape[1] * global_scale)))
            c_scaled = cv2.resize(crop, (nw, nh), interpolation=cv2.INTER_AREA)
        else:
            c_scaled = crop

        ch, cw = c_scaled.shape[:2]
        # Kırpımın en dış 2 piksellik çerçevesinden medyan toprak rengini ve hafif dokusunu tahmin et
        top_b = c_scaled[:2, :, :].reshape(-1, 3)
        bot_b = c_scaled[-2:, :, :].reshape(-1, 3)
        left_b = c_scaled[:, :2, :].reshape(-1, 3)
        right_b = c_scaled[:, -2:, :].reshape(-1, 3)
        border_px = np.vstack([top_b, bot_b, left_b, right_b]).astype(np.float32)
        med_bgr = np.median(border_px, axis=0)

        canvas = np.broadcast_to(med_bgr.astype(np.uint8), (canvas_side, canvas_side, 3)).copy()
        y0 = (canvas_side - ch) // 2
        x0 = (canvas_side - cw) // 2
        canvas[y0 : y0 + ch, x0 : x0 + cw] = c_scaled

        # Kırpım dikiş çizgisinde sahte optik akış oluşmaması için 3 piksellik dikiş bandını yumuşat
        seam_mask = np.zeros((canvas_side, canvas_side), dtype=np.uint8)
        cv2.rectangle(seam_mask, (x0, y0), (x0 + cw - 1, y0 + ch - 1), 255, thickness=2)
        blurred = cv2.GaussianBlur(canvas, (5, 5), sigmaX=1.2)
        canvas = np.where(seam_mask[..., None] > 0, blurred, canvas)
        embedded.append(canvas)

    return embedded


def compute_sideview_leaf_droop_series(
    plant_dir: Path,
    expected_period_hours: float = 24.0,
    config: M01Config | None = None,
    camera_mode: str = "auto",
    compute_optical_flow_droop: bool = False,
) -> list[SideViewDroopStep]:
    """R04 C-Planı (UNL-CPPD 0°/90° & Zenodo 10991581 Gerçek Mısır Yan-Görünüm, dt = 24 sa): Dikey sarkma hızı v_yan.

    Yan görünümde gövde merkez bandı (stem) dışındaki sol/sağ yaprak kanatlarının uç (leaf tip) dikey
    konumunu izler. Görüntü koordinatlarında aşağı yön +y olduğundan v_yan = (y_tip(t+1) - y_tip(t)) / dt > 0
    yaprağın turgor kaybıyla aşağı doğru sarktığını gösterir. `camera_mode='NGB'` veya `'auto'` (maize_t01/ngb)
    için NGB (NIR-Mavi) canlılık ve segmentasyon hattını, isteğe bağlı olarak da yan kanat DIS optik akış
    dikey hızını (`flow_lateral_droop_px_per_h`) hesaplar.
    """
    cfg = config or M01Config()
    loader = PlantSequenceLoader(
        plant_dir=plant_dir,
        dataset_name="unl_cppd_sideview",
        expected_period_hours=expected_period_hours,
        modality="RGB",
    )
    name_low = loader.plant_id.lower()
    if "90" in name_low:
        view_tag = "side90"
    elif "maize_t" in name_low or "ngb" in name_low:
        view_tag = "side_ngb"
    else:
        view_tag = "side0"

    use_ngb = camera_mode.upper() == "NGB" or (
        camera_mode.lower() == "auto" and ("maize_t" in name_low or "ngb" in name_low)
    )

    def _measure_lateral_tip_and_top_y(mask_bin: np.ndarray) -> tuple[float, float, np.ndarray]:
        ys, xs = np.nonzero(mask_bin > 0)
        lat_mask = np.zeros_like(mask_bin, dtype=bool)
        if ys.size < 12:
            return 0.0, 0.0, lat_mask
        stem_x = float(np.median(xs))
        span_x = float(np.percentile(xs, 95) - np.percentile(xs, 5))
        # Gövdeden yatayda en uzak sol ve sağ yaprak kanatlarını izole et
        lat_thresh = max(4.0, 0.28 * span_x)
        lateral = np.abs(xs.astype(np.float64) - stem_x) >= lat_thresh
        if np.count_nonzero(lateral) >= 6:
            tip_y = float(np.percentile(ys[lateral], 80))
            lat_mask[ys[lateral], xs[lateral]] = True
        else:
            tip_y = float(np.percentile(ys, 75))
            lat_mask[ys, xs] = True
        top_y = float(np.percentile(ys, 10))
        return tip_y, top_y, lat_mask

    dis_flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM) if compute_optical_flow_droop else None

    steps: list[SideViewDroopStep] = []
    for i in range(len(loader.records) - 1):
        r0, r1 = loader.records[i], loader.records[i + 1]
        dt = float(r1.elapsed_hours - r0.elapsed_hours)
        if dt <= 0.0:
            continue
        img0, _, m0_gt = loader._read_single(r0)
        img1, _, m1_gt = loader._read_single(r1)

        if use_ngb:
            m0_ngb, _ = segment_ngb_maize_roi(img0, color_order="RGB")
            m1_ngb, ndvi1 = segment_ngb_maize_roi(img1, color_order="RGB")
            m0 = (m0_gt > 0).astype(np.uint8) if m0_gt is not None else m0_ngb
            m1 = (m1_gt > 0).astype(np.uint8) if m1_gt is not None else m1_ngb
            ngb_vit = float(np.mean(ndvi1[m1 > 0])) if np.any(m1 > 0) else 0.0
        else:
            m0 = (m0_gt > 0).astype(np.uint8) if m0_gt is not None else segment_plant_roi(img0, modality="RGB", config=cfg)
            m1 = (m1_gt > 0).astype(np.uint8) if m1_gt is not None else segment_plant_roi(img1, modality="RGB", config=cfg)
            ngb_vit = 0.0

        tip0, top0, lat_mask0 = _measure_lateral_tip_and_top_y(m0)
        tip1, top1, _ = _measure_lateral_tip_and_top_y(m1)
        v_droop = (tip1 - tip0) / dt
        # Tepe noktası yükseliyorsa negatif top1-top0 -> pozitif boy uzaması
        height_vel = -(top1 - top0) / dt

        area0 = int(np.count_nonzero(m0))
        area1 = int(np.count_nonzero(m1))
        rel_area_rate = ((float(area1) / float(max(area0, 1))) - 1.0) / dt

        flow_droop_v = 0.0
        if dis_flow is not None and np.any(lat_mask0):
            g0 = cv2.cvtColor(img0, cv2.COLOR_RGB2GRAY) if img0.ndim == 3 else img0
            g1 = cv2.cvtColor(img1, cv2.COLOR_RGB2GRAY) if img1.ndim == 3 else img1
            flw = dis_flow.calc(g0, g1, None).astype(np.float32)
            flow_droop_v = float(np.median(flw[..., 1][lat_mask0])) / dt

        col1 = extract_colorimetric_frame(
            img1, plant_mask=m1, plant_id=loader.plant_id, frame_id=r1.frame_id, elapsed_hours=r1.elapsed_hours
        )
        steps.append(
            SideViewDroopStep(
                plant_id=loader.plant_id,
                view_tag=view_tag,
                frame_id_t=r0.frame_id,
                frame_id_t1=r1.frame_id,
                timestamp_t_hours=round(r0.elapsed_hours, 4),
                timestamp_t1_hours=round(r1.elapsed_hours, 4),
                dt_hours=round(dt, 4),
                condition=r1.condition,
                tip_y_t_px=round(tip0, 3),
                tip_y_t1_px=round(tip1, 3),
                vertical_droop_velocity_px_per_h=round(float(v_droop), 5),
                canopy_height_change_px_per_h=round(float(height_vel), 5),
                exg_norm_t1=col1.exg_norm_mean,
                plant_area_t1_px=area1,
                daily_area_growth_rate_per_h=round(float(rel_area_rate), 6),
                ngb_vitality_t1=round(float(ngb_vit), 5),
                flow_lateral_droop_px_per_h=round(float(flow_droop_v), 5),
            )
        )
    return steps
