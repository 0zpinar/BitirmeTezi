"""M01 Hafta 4: ADR-03 Arka Plan Derinlik Çıpalama, z0 Kalibrasyonu ve 10 Günlük Seri Besleyicisi.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
Kapsanan Gereksinimler & Mimari Kararlar:
    - ADR-03 & R04 B-Planı (Rapor Bölüm 4.2 & 7):
      Saf RGB / monoküler derinlik veya sensör ölçek kayması (flicker) olan serilerde
      durağan saksı/toprak pikselleri (~M_t) referans alınarak En Küçük Kareler ile
      Z*_{t+1} = s * Z_hat_{t+1} + d çıpalaması yapılması.
    - Bölüm 3.2 & 5.1 Adım 4 (Hafta 4):
      KOMATSUNA 4B (RGB-D) 10 günlük seride referans kamera-bitki mesafesi z0 [mm]
      kalibrasyonu ve geçersiz/bebek fide karelerini (ERR_INVALID_FRAME) gizlemeden
      şeffaf biçimde raporlayan kesintisiz zaman serisi yürütücüsü.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal

import cv2
import numpy as np

from common.contracts import M01Output, RawFramePair
from common.errors import (
    ERR_RESOLUTION_MISMATCH,
    CorruptInputError,
    InvalidFrameError,
    PlantKinematicsError,
)
from m01.schema import PlantSequenceLoader

if TYPE_CHECKING:
    from m01.preprocessing import M01Preprocessor


@dataclass(slots=True)
class DepthAnchorResult:
    """ADR-03 arka plan referanslı doğrusal derinlik çıpalama çıktısı (Z* = s * Z + d)."""

    anchored_depth: np.ndarray
    scale_s: float
    offset_d: float
    bg_rmse_before: float
    bg_rmse_after: float
    num_anchor_pixels: int


@dataclass(slots=True)
class SkippedStepRecord:
    """Bölüm 5.3 Kabul Testi: Atlanan kare çiftlerinin şeffaf kayıt özeti."""

    frame_id_t: str
    frame_id_t1: str
    timestamp_t_hours: float
    timestamp_t1_hours: float
    error_code: str
    reason: str


@dataclass(slots=True)
class SequenceM01RunResult:
    """10 günlük zaman serisinin M01 ön-işleme ve kalibrasyon koşu çıktısı."""

    dataset_name: str
    plant_id: str
    mode: Literal["consecutive", "isophase_24h"]
    reference_z0_mm: float
    valid_outputs: list[tuple[RawFramePair, M01Output]] = field(default_factory=list)
    skipped_steps: list[SkippedStepRecord] = field(default_factory=list)

    @property
    def total_attempted_pairs(self) -> int:
        return len(self.valid_outputs) + len(self.skipped_steps)


def estimate_reference_z0_mm(
    depth_mm: np.ndarray | None,
    plant_mask: np.ndarray,
    default_z0_mm: float = 530.0,
) -> tuple[float, float]:
    """Bölüm 3.2: Yaprak ROI içindeki geçerli derinlik piksellerinden medyan z0 [mm] mesafesini hesaplar.

    Returns:
        z0_mm: Medyan kamera-yaprak mesafesi [mm].
        valid_ratio: Yaprak maskesi içinde Z > 0 geçerli derinlik oranı [0, 1].
    """
    if depth_mm is None:
        return float(default_z0_mm), 0.0

    fg = plant_mask > 0
    fg_count = int(np.count_nonzero(fg))
    if fg_count == 0:
        return float(default_z0_mm), 0.0

    valid_fg = fg & np.isfinite(depth_mm) & (depth_mm > 0.0)
    valid_count = int(np.count_nonzero(valid_fg))
    valid_ratio = float(valid_count) / float(fg_count)
    if valid_count < 8:
        return float(default_z0_mm), valid_ratio

    z0_med = float(np.median(depth_mm[valid_fg]))
    return z0_med, valid_ratio


def anchor_relative_depth_to_background(
    ref_depth: np.ndarray,
    target_depth: np.ndarray,
    mask_t: np.ndarray,
    mask_t1: np.ndarray,
    guard_dilation_px: int = 6,
) -> DepthAnchorResult:
    """ADR-03 & R04 B-Planı: Durağan saksı/toprak pikselleriyle Z*_{t+1} = s * Z_{t+1} + d çıpalaması yapar.

    Monoküler derinlik tahmini (ör. Depth Anything V2) veya pozlama kaynaklı derinlik
    ölçek kaymalarında (flicker), bitki dışı durağan zemini referans alarak kareler arası
    ölçek (s) ve ofset (d) kaymasını En Küçük Kareler (IQR budamalı) ile sıfırlar.
    """
    ref_f = ref_depth.astype(np.float64)
    tgt_f = target_depth.astype(np.float64)

    plant_union = ((mask_t > 0) | (mask_t1 > 0)).astype(np.uint8)
    if guard_dilation_px > 0:
        k_guard = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (2 * guard_dilation_px + 1, 2 * guard_dilation_px + 1)
        )
        plant_union = cv2.dilate(plant_union, k_guard, iterations=1)

    bg_valid = (
        (plant_union == 0)
        & np.isfinite(ref_f)
        & np.isfinite(tgt_f)
        & (ref_f > 0.0)
        & (tgt_f > 0.0)
    )
    n_bg = int(np.count_nonzero(bg_valid))
    if n_bg < 20:
        return DepthAnchorResult(
            anchored_depth=target_depth.astype(np.float32).copy(),
            scale_s=1.0,
            offset_d=0.0,
            bg_rmse_before=0.0,
            bg_rmse_after=0.0,
            num_anchor_pixels=n_bg,
        )

    z_ref = ref_f[bg_valid]
    z_tgt = tgt_f[bg_valid]
    rmse_before = float(np.sqrt(np.mean((z_tgt - z_ref) ** 2)))

    # Sayısal kondisyon (ortogonalizasyon) için merkezlenmiş koordinatlarda (z_tgt - mu_t) çöz
    # ve sensör sıçramalarını (outliers) iteratif MAD (Medyan Mutlak Sapma) ile buda
    mu_t = float(np.median(z_tgt))
    mu_r = float(np.median(z_ref))
    u_t = z_tgt - mu_t
    v_r = z_ref - mu_r

    if float(np.std(u_t)) > 1.5:
        inl = np.ones_like(z_ref, dtype=bool)
        s_est, c_est = 1.0, 0.0
        for _ in range(3):
            if int(np.count_nonzero(inl)) < 16 or float(np.std(u_t[inl])) <= 1e-4:
                break
            design_c = np.column_stack([u_t[inl], np.ones(int(np.count_nonzero(inl)), dtype=np.float64)])
            sol, _, _, _ = np.linalg.lstsq(design_c, v_r[inl], rcond=None)
            s_est, c_est = float(sol[0]), float(sol[1])
            res = np.abs((mu_r + c_est + s_est * u_t) - z_ref)
            mad = max(float(np.median(res)) * 1.4826, 0.8)
            inl = res <= 3.0 * mad
        d_est = mu_r + c_est - s_est * mu_t
    else:
        inl = np.abs(v_r) <= max(float(np.median(np.abs(v_r))) * 1.4826 * 3.0, 2.5)
        s_est = float(mu_r / max(mu_t, 1e-4))
        d_est = 0.0

    # Fiziksel kararlılık: negatif/aşırı bozuk ölçek uydurmalarını sınırla
    if not np.isfinite(s_est) or s_est <= 0.1 or s_est >= 10.0:
        s_est = float(mu_r / max(mu_t, 1e-4))
        d_est = 0.0

    anchored = np.where(tgt_f > 0.0, s_est * tgt_f + d_est, 0.0).astype(np.float32)
    anchored = np.maximum(anchored, 0.0)
    eval_inl = inl if int(np.count_nonzero(inl)) >= 16 else np.ones_like(z_ref, dtype=bool)
    rmse_after = float(np.sqrt(np.mean((anchored[bg_valid][eval_inl].astype(np.float64) - z_ref[eval_inl]) ** 2)))

    return DepthAnchorResult(
        anchored_depth=anchored,
        scale_s=s_est,
        offset_d=d_est,
        bg_rmse_before=rmse_before,
        bg_rmse_after=rmse_after,
        num_anchor_pixels=n_bg,
    )


def run_m01_timeseries(
    loader: PlantSequenceLoader,
    preprocessor: M01Preprocessor | None = None,
    mode: Literal["consecutive", "isophase_24h"] = "consecutive",
    step: int = 1,
    calibration_window_hours: float = 48.0,
    isolate_corrupt_frames: bool = True,
    max_input_dim: int | None = None,
) -> SequenceM01RunResult:
    """Bölüm 5.1 Adım 4 & Bölüm 5.3: 10 günlük bitki serisini şeffaf hata kaydıyla M01'den geçirir.

    İlk kalibrasyon periyodundaki (varsayılan 48 saat, Rapor Bölüm 3.2 s. 7) geçerli
    karelerden ortalama kamera-bitki mesafesi z0_mm değerini kilitler ve tüm geçerli
    M01Output nesnelerinin diagnostics['sequence_z0_mm'] alanına yazar.
    `isolate_corrupt_frames=True` iken dizi ortasındaki bozuk PNG veya çözünürlük uyuşmazlığı
    tüm seriyi durdurmak yerine şeffaf biçimde `skipped_steps` içine kaydedilir.
    """
    if preprocessor is None:
        from m01.preprocessing import M01Preprocessor as _M01Preprocessor

        m01 = _M01Preprocessor()
    else:
        m01 = preprocessor

    index_pairs: list[tuple[int, int, float]] = []
    if mode == "isophase_24h":
        times = np.array([r.elapsed_hours for r in loader.records], dtype=np.float64)
        for i, r0 in enumerate(loader.records):
            diffs = np.abs((times - r0.elapsed_hours) - 24.0)
            j = int(np.argmin(diffs))
            if j > i and diffs[j] <= 0.5:
                index_pairs.append((i, j, 24.0))
    else:
        if step < 1:
            raise ValueError("Adım (step) >= 1 olmalıdır.")
        for i in range(len(loader.records) - step):
            index_pairs.append((i, i + step, float(loader.expected_period_hours * step)))

    valid_items: list[tuple[RawFramePair, M01Output]] = []
    skipped: list[SkippedStepRecord] = []

    for i, j, exp_dt in index_pairs:
        r0, r1 = loader.records[i], loader.records[j]
        try:
            img0, dep0, msk0 = loader._read_single(r0)
            img1, dep1, msk1 = loader._read_single(r1)
            # Çözünürlük uyuşmazlığını max_input_dim ölçeklemesinden önce denetle (Q02 şeffaflığı)
            if img0.shape != img1.shape:
                raise PlantKinematicsError(
                    ERR_RESOLUTION_MISMATCH,
                    f"Ardışık kare boyutları uyuşmuyor: {img0.shape} vs {img1.shape}",
                )

            if max_input_dim is not None and max_input_dim > 0:
                h0, w0 = img0.shape[:2]
                if max(h0, w0) > max_input_dim:
                    sc = float(max_input_dim) / float(max(h0, w0))
                    nw, nh = max(32, int(round(w0 * sc))), max(32, int(round(h0 * sc)))
                    img0 = cv2.resize(img0, (nw, nh), interpolation=cv2.INTER_AREA)
                    img1 = cv2.resize(img1, (nw, nh), interpolation=cv2.INTER_AREA)
                    if dep0 is not None:
                        dep0 = cv2.resize(dep0, (nw, nh), interpolation=cv2.INTER_NEAREST)
                    if dep1 is not None:
                        dep1 = cv2.resize(dep1, (nw, nh), interpolation=cv2.INTER_NEAREST)
                    if msk0 is not None:
                        msk0 = cv2.resize(msk0, (nw, nh), interpolation=cv2.INTER_NEAREST)
                    if msk1 is not None:
                        msk1 = cv2.resize(msk1, (nw, nh), interpolation=cv2.INTER_NEAREST)

            pair = RawFramePair(
                dataset_name=loader.dataset_name,
                plant_id=loader.plant_id,
                img_t=img0,
                img_t1=img1,
                timestamp_t_hours=r0.elapsed_hours,
                timestamp_t1_hours=r1.elapsed_hours,
                expected_period_hours=exp_dt,
                modality=loader.modality,
                depth_t=dep0,
                depth_t1=dep1,
                gt_mask_t=msk0,
                gt_mask_t1=msk1,
                frame_id_t=r0.frame_id,
                frame_id_t1=r1.frame_id,
            )
            out = m01.process(pair)
            valid_items.append((pair, out))
        except InvalidFrameError as exc:
            skipped.append(
                SkippedStepRecord(
                    frame_id_t=r0.frame_id,
                    frame_id_t1=r1.frame_id,
                    timestamp_t_hours=r0.elapsed_hours,
                    timestamp_t1_hours=r1.elapsed_hours,
                    error_code=exc.code,
                    reason=str(exc),
                )
            )
        except (CorruptInputError, PlantKinematicsError) as exc:
            if not isolate_corrupt_frames:
                raise
            skipped.append(
                SkippedStepRecord(
                    frame_id_t=r0.frame_id,
                    frame_id_t1=r1.frame_id,
                    timestamp_t_hours=r0.elapsed_hours,
                    timestamp_t1_hours=r1.elapsed_hours,
                    error_code=exc.code,
                    reason=str(exc),
                )
            )

    # İlk 48 saatlik sağlıklı kalibrasyon penceresinden sabit z0 referansı belirle
    cal_z0s = [
        out.diagnostics["z0_mm"]
        for pair, out in valid_items
        if "z0_mm" in out.diagnostics
        and out.diagnostics.get("valid_depth_ratio_t", 0.0) > 0.05
        and pair.timestamp_t_hours <= calibration_window_hours + 1e-6
    ]
    if not cal_z0s:
        cal_z0s = [
            out.diagnostics["z0_mm"]
            for _, out in valid_items
            if "z0_mm" in out.diagnostics and out.diagnostics.get("valid_depth_ratio_t", 0.0) > 0.05
        ]

    seq_z0 = float(np.median(cal_z0s)) if cal_z0s else 530.0
    for _, out in valid_items:
        out.diagnostics["sequence_z0_mm"] = seq_z0

    return SequenceM01RunResult(
        dataset_name=loader.dataset_name,
        plant_id=loader.plant_id,
        mode=mode,
        reference_z0_mm=seq_z0,
        valid_outputs=valid_items,
        skipped_steps=skipped,
    )
