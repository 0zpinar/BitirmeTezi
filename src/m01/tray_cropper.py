"""Aberystwyth Çoklu-Saksı Tepsi Kırpma ve R05 Mikro-Titreme Hizalama (ECC / ORB).

Rapor Bölüm 2.1 (Aberystwyth 20 saksı/tepsi ~380x380 px ROI kırpımı) ve
Bölüm 7 Risk R05 B-Planı (Sabit Saksı/Arka Plan Referanslı ECC / ORB Hizalaması).
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(slots=True)
class TrayGridSpec:
    """Çoklu-saksı tepsi ızgara tanımı (Aberystwyth PSI_Tray kalibrasyonu: 4 satır x 5 sütun = 20 saksı)."""

    rows: int = 4
    cols: int = 5
    roi_size: tuple[int, int] = (380, 380)  # (width, height)
    margin_top: int = 80
    margin_bottom: int = 60
    margin_left: int = 168
    margin_right: int = 160


def crop_tray_to_pots(
    tray_img: np.ndarray,
    grid: TrayGridSpec | None = None,
    tray_prefix: str = "tray01",
) -> dict[str, np.ndarray]:
    """Tam tepsi karesini her saksı için sabit merkezli ROI'lere böler."""
    if tray_img is None or tray_img.size == 0:
        raise ValueError("Boş tepsi görüntüsü kırpılamaz.")

    spec = grid or TrayGridSpec()
    h, w = tray_img.shape[:2]
    usable_h = h - spec.margin_top - spec.margin_bottom
    usable_w = w - spec.margin_left - spec.margin_right
    if usable_h <= 0 or usable_w <= 0:
        raise ValueError(f"Tepsi kenar boşlukları görüntü boyutundan ({w}x{h}) büyük.")

    cell_h = usable_h / spec.rows
    cell_w = usable_w / spec.cols
    roi_w, roi_h = spec.roi_size

    crops: dict[str, np.ndarray] = {}
    pot_idx = 1
    for r in range(spec.rows):
        for c in range(spec.cols):
            cy = int(round(spec.margin_top + (r + 0.5) * cell_h))
            cx = int(round(spec.margin_left + (c + 0.5) * cell_w))

            half_w = min(roi_w // 2, w // 2)
            half_h = min(roi_h // 2, h // 2)
            x0 = int(np.clip(cx - half_w, 0, max(0, w - 2 * half_w)))
            y0 = int(np.clip(cy - half_h, 0, max(0, h - 2 * half_h)))
            crop = tray_img[y0 : y0 + 2 * half_h, x0 : x0 + 2 * half_w].copy()

            if (crop.shape[1], crop.shape[0]) != (roi_w, roi_h):
                crop = cv2.resize(crop, (roi_w, roi_h), interpolation=cv2.INTER_AREA)

            plant_id = f"{tray_prefix}_pot_{pot_idx:02d}"
            crops[plant_id] = crop
            pot_idx += 1

    return crops


def _to_gray_uint8(img: np.ndarray) -> np.ndarray:
    if img.ndim == 2:
        arr = img
    else:
        arr = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    if arr.dtype != np.uint8:
        scale = 255.0 if arr.max() <= 1.05 else 1.0
        arr = np.clip(arr * scale, 0, 255).astype(np.uint8)
    return arr


def align_background_subpixel(
    ref_img: np.ndarray,
    moving_img: np.ndarray,
    plant_mask_moving: np.ndarray | None = None,
    max_shift_px: float = 12.0,
) -> tuple[np.ndarray, np.ndarray, float]:
    """R05 B-Planı: Bitki maskesi dışındaki durağan arka plandan alt-piksel hizalama yapar.

    Önce ECC (afin/ötelenme) dener; yakınsamazsa ORB + RANSAC yedek adımına geçer.

    Returns:
        aligned_img: ref_img koordinat sistemine hizalanmış moving_img.
        warp_2x3: 2x3 afin dönüşüm matrisi (moving -> ref).
        cc_score: Hizalama korelasyon katsayısı.
    """
    h, w = ref_img.shape[:2]
    gray_ref = _to_gray_uint8(ref_img)
    gray_mov = _to_gray_uint8(moving_img)

    bg_mask: np.ndarray | None = None
    if plant_mask_moving is not None:
        k_dil = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
        dilated_plant = cv2.dilate((plant_mask_moving > 0).astype(np.uint8), k_dil, iterations=1)
        bg = (dilated_plant == 0).astype(np.uint8) * 255
        # Görüntü dış kenarındaki sınır yansıması artefaktlarını ECC maskesinden çıkar
        b_pad = min(8, h // 12, w // 12)
        if b_pad > 0:
            bg[:b_pad, :] = 0
            bg[-b_pad:, :] = 0
            bg[:, :b_pad] = 0
            bg[:, -b_pad:] = 0
        if np.count_nonzero(bg) > int(0.12 * h * w):
            bg_mask = bg

    warp_2x3 = np.eye(2, 3, dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 100, 1e-6)

    try:
        cc, candidate = cv2.findTransformECC(
            templateImage=gray_ref,
            inputImage=gray_mov,
            warpMatrix=warp_2x3.copy(),
            motionType=cv2.MOTION_EUCLIDEAN,
            criteria=criteria,
            inputMask=bg_mask,
            gaussFiltSize=5,
        )
        tx, ty = float(candidate[0, 2]), float(candidate[1, 2])
        if np.hypot(tx, ty) <= max_shift_px and np.isfinite(candidate).all():
            aligned = cv2.warpAffine(
                moving_img,
                candidate,
                (w, h),
                flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                borderMode=cv2.BORDER_REFLECT_101,
            )
            return aligned, candidate, float(cc)
    except cv2.error:
        pass

    # Yedek (Fallback): ORB öznitelik eşleştirme + RANSAC kısmi afin
    orb = cv2.ORB_create(nfeatures=500)
    kp1, des1 = orb.detectAndCompute(gray_ref, bg_mask)
    kp2, des2 = orb.detectAndCompute(gray_mov, bg_mask)
    if des1 is not None and des2 is not None and len(kp1) >= 8 and len(kp2) >= 8:
        matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
        matches = matcher.match(des2, des1)  # moving -> ref
        if len(matches) >= 6:
            pts_mov = np.float32([kp2[m.queryIdx].pt for m in matches]).reshape(-1, 1, 2)
            pts_ref = np.float32([kp1[m.trainIdx].pt for m in matches]).reshape(-1, 1, 2)
            mat, inliers = cv2.estimateAffinePartial2D(pts_mov, pts_ref, method=cv2.RANSAC, ransacReprojThreshold=2.5)
            if mat is not None and np.isfinite(mat).all():
                tx, ty = float(mat[0, 2]), float(mat[1, 2])
                if np.hypot(tx, ty) <= max_shift_px:
                    aligned = cv2.warpAffine(
                        moving_img,
                        mat.astype(np.float32),
                        (w, h),
                        flags=cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_REFLECT_101,
                    )
                    inlier_ratio = float(np.mean(inliers)) if inliers is not None else 0.5
                    inv_mat = cv2.invertAffineTransform(mat.astype(np.float32))
                    return aligned, inv_mat, inlier_ratio

    # Hizalama gerekmiyorsa birim matris döndür
    return moving_img.copy(), warp_2x3, 1.0


def compensate_global_background_motion(
    flow_uv: np.ndarray,
    plant_mask: np.ndarray,
) -> np.ndarray:
    """R05 C-Planı: Durağan arka plan piksellerindeki medyan hız vektörünü tüm akıştan çıkarır."""
    bg = plant_mask == 0
    if not np.any(bg):
        return flow_uv.copy()
    med_u = float(np.median(flow_uv[..., 0][bg]))
    med_v = float(np.median(flow_uv[..., 1][bg]))
    corrected = flow_uv.copy()
    corrected[..., 0] -= med_u
    corrected[..., 1] -= med_v
    return corrected
