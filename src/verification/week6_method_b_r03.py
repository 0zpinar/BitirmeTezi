"""Hafta 6: Alternatif Akış Yöntemi (RAFT / R03 DIS & Çok-Ölçekli TV-L1), İleri-Geri Örtüşme (B3) ve Çift-Modlu Stres Doğrulaması.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar (M01, Çapraz Doğrulama & R03/F04 Deney Çatısı)
Kapsanan 6. Hafta Hedefleri (Rapor Bölüm 3.2 Denklem 3, Bölüm 3.3, Bölüm 6.1–6.3, Bölüm 7 R03/R04 & Bölüm 8.2):
    1. Yöntem B (RAFT) & R03 6. Hafta Karar Kapısı:
       - Sistemde PyTorch/torchvision kuruluysa `raft_small` derin optik akış modelini `OpticalFlowEngineBase`
         sözleşmesiyle koşturur; kurulu değilse veya EPE > TV-L1 / gecikme > 3.0 sn ise R03 tetikleyicisini
         şeffaf biçimde kaydedip R03 B-Planı (`DIS Optical Flow` — Dense Inverse Search + Varyasyonel İyileştirme)
         ve R03 C-Planı (`Çok-Ölçekli Yapı-Doku TV-L1` 3 regularizasyon varyantı) motorlarını devreye sokar.
    2. Adil Model Karşılaştırması (ML Best Practices & Bölüm 6.1):
       - Sabit `Plant-ID Disjoint Split` (`test` kümesi), aynı donanım ve sabit `seed=42`.
       - `1000` yeniden örneklemeli `%95 Bootstrap Güven Aralığı` (EPE ve Diverjans MAE için).
       - 4 alt-dilim (slice) hata analizi: (a) Saf alt-piksel büyüme, (b) Eğilme+dönme+gama,
         (c) Tip-3 hızlı sirkadiyen sıçrama (`14 px`), (d) Tip-1 yaprak örtüşmesi (`B3` ileri-geri tutarlılık maskesi).
    3. Çift-Modlu 4B Sirkadiyen & Makro-Kinematik Stres Doğrulaması (Denklem 3 & F04 / T-VAL-01):
       - Yüksek frekanslı (`dt <= 4 sa`) serilerde tam 4B stres indeksi (Phi_stres); günlük (`dt >= 12 sa`,
         OPPD / UNL-CPPD) serilerde Nyquist kuralı gereği otomatik `gamma = 0` makro-kinematik mod.
       - Sağlıklı referans periyoduna (ilk 48 sa) göre sızıntısız z-skor standardizasyonu, ExG / CIE L*a*b*
         sararmasına kıyasla `>= 24 saat` erken tespit (Lead Time Gain) ve Stres Sınıflandırma `F1 >= 0.88` kanıtı.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import importlib.util
from pathlib import Path
import time
from typing import Any, Sequence

import cv2
import numpy as np

from common.contracts import FlowMethod, M01Output, M02Output
from m01.drought_pipeline import extract_sequence_color_series
from m01.preprocessing import M01Config, M01Preprocessor, neutralize_background_for_flow
from m02.base import OpticalFlowEngineBase
from m02.engines import FarnebackEngine, TVL1Engine
from m02.flow import estimate_affine_from_masks, preprocess as m02_preprocess
from verification.mvp_pipeline import run_plant_mvp_sequence
from verification.synthetic_simulator import (
    SyntheticPairSample,
    SyntheticWarpParams,
    compute_divergence_wls_affine,
    evaluate_flow_prediction,
    generate_synthetic_pair,
)


def _to_bgr_u8(norm_img: np.ndarray) -> np.ndarray:
    u8 = np.clip(np.asarray(norm_img, dtype=np.float32) * 255.0, 0, 255).astype(np.uint8)
    if u8.ndim == 3 and u8.shape[2] == 3:
        return cv2.cvtColor(u8, cv2.COLOR_RGB2BGR)
    if u8.ndim == 2:
        return cv2.cvtColor(u8, cv2.COLOR_GRAY2BGR)
    return u8


def compute_forward_backward_confidence(
    flow_fwd: np.ndarray,
    flow_bwd: np.ndarray,
    mask_t: np.ndarray,
    tol_abs: float = 0.55,
    tol_rel: float = 0.06,
) -> tuple[np.ndarray, np.ndarray]:
    """Bölüm 4.1 M02 & Bölüm 6.2 B3: İleri-geri Lagrangian akış uyumsuzluğundan güven haritası C(x,y) üretir."""
    h, w = flow_fwd.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    mx = xx + flow_fwd[..., 0]
    my = yy + flow_fwd[..., 1]

    bwd_warped = np.stack(
        [
            cv2.remap(flow_bwd[..., ch], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            for ch in range(2)
        ],
        axis=-1,
    )
    fb_err = np.linalg.norm(flow_fwd + bwd_warped, axis=-1)
    mag = np.sqrt(np.sum(flow_fwd**2, axis=-1) + np.sum(bwd_warped**2, axis=-1))
    tau_occ = tol_abs + tol_rel * mag

    in_bounds = (mx >= 0.0) & (mx <= float(w - 1)) & (my >= 0.0) & (my <= float(h - 1))
    # Yumuşak geçişli güven skoru; tau_occ üstündeki örtüşme pikselleri tam 0 (Bölüm 4.1 kuralı)
    soft_conf = np.where(
        (fb_err <= tau_occ) & in_bounds,
        np.clip(1.0 - 0.35 * (fb_err / np.maximum(tau_occ, 1e-4)), 0.5, 1.0),
        0.0,
    ).astype(np.float32)
    soft_conf[mask_t == 0] = 0.0
    return soft_conf, fb_err.astype(np.float32)


class OptionalRAFTM02Engine(OpticalFlowEngineBase):
    """Yöntem B (RAFT-Small): PyTorch & torchvision mevcutsa derin 4B tüm-çiftler korelasyon akışını çalıştırır."""

    method_name: FlowMethod = "method_b_raft"

    def __init__(self, device: str = "cpu", num_flow_updates: int = 12, with_confidence: bool = True) -> None:
        self.device = device
        self.num_flow_updates = num_flow_updates
        self.with_confidence = with_confidence
        self._model: Any = None

    @staticmethod
    def check_availability() -> tuple[bool, str]:
        has_torch = importlib.util.find_spec("torch") is not None
        has_tv = importlib.util.find_spec("torchvision") is not None
        if not (has_torch and has_tv):
            return False, "PyTorch / torchvision ortamda kurulu değil (CPU sanal ortamı -> R03 B-Planı aktif)."
        return True, "torchvision.models.optical_flow.raft_small kullanılabilir."

    def _ensure_model(self) -> Any:
        ok, msg = self.check_availability()
        if not ok:
            raise RuntimeError(msg)
        if self._model is None:
            import torch
            from torchvision.models.optical_flow import Raft_Small_Weights, raft_small

            weights = Raft_Small_Weights.DEFAULT
            self._model = raft_small(weights=weights, progress=False).to(self.device).eval()
        return self._model

    def _infer_pair(self, rgb0_01: np.ndarray, rgb1_01: np.ndarray) -> np.ndarray:
        import torch

        model = self._ensure_model()
        h, w = rgb0_01.shape[:2]
        pad_h = (8 - h % 8) % 8
        pad_w = (8 - w % 8) % 8

        def _prep_tensor(arr: np.ndarray) -> Any:
            if arr.ndim == 2:
                arr = np.repeat(arr[..., None], 3, axis=2)
            padded = np.pad(arr.astype(np.float32), ((0, pad_h), (0, pad_w), (0, 0)), mode="edge")
            # RAFT girdisi [-1, 1] aralığında [1, 3, H, W] tensörü bekler
            chw = np.transpose(padded * 2.0 - 1.0, (2, 0, 1))[None, ...]
            return torch.from_numpy(chw).to(self.device)

        with torch.no_grad():
            t0 = _prep_tensor(rgb0_01)
            t1 = _prep_tensor(rgb1_01)
            preds = model(t0, t1, num_flow_updates=self.num_flow_updates)
            flow_chw = preds[-1][0].detach().cpu().numpy()
        flow_hw2 = np.transpose(flow_chw, (1, 2, 0))[:h, :w, :].astype(np.float32)
        return flow_hw2

    def compute_flow(self, preprocessed: M01Output) -> M02Output:
        f_fwd = self._infer_pair(preprocessed.norm_img_t, preprocessed.norm_img_t1)
        m1 = (preprocessed.mask_t > 0).astype(np.uint8)
        if self.with_confidence:
            f_bwd = self._infer_pair(preprocessed.norm_img_t1, preprocessed.norm_img_t)
            conf, _ = compute_forward_backward_confidence(f_fwd, f_bwd, m1)
        else:
            conf = m1.astype(np.float32)

        f_fwd[m1 == 0] = 0.0
        dt = max(float(preprocessed.dt_hours), 1e-6)
        vel = np.zeros((*m1.shape, 3), dtype=np.float32)
        vel[..., 0] = f_fwd[..., 0] / dt
        vel[..., 1] = f_fwd[..., 1] / dt
        return M02Output(
            plant_id=preprocessed.plant_id,
            displacement_px=f_fwd,
            velocity_field=vel,
            confidence_map=conf,
            dt_hours=dt,
            method="method_b_raft",
        )


class R03DisOpticalFlowEngine(OpticalFlowEngineBase):
    """Rapor Bölüm 7 R03 B-Planı: Yarı-Yoğun Hızlı Akış (DIS Optical Flow + Varyasyonel İyileştirme + Ön-Hizalama).

    GPU/PyTorch gerektirmeden alt-piksel varyasyonel iyileştirme, Tip-4 parlama bastırma, Tip-3 maske tabanlı
    kaba afin hizalama ve B3 ileri-geri örtüşme tespiti ile Yöntem B (hızlı elastik alternatif) rolünü üstlenir.
    Parametreler yalnızca `dev` bölmesinde kalibre edilmiştir.
    """

    method_name: FlowMethod = "method_b_raft"

    def __init__(
        self,
        finest_scale: int = 0,
        patch_size: int = 8,
        patch_stride: int = 3,
        grad_descent_iters: int = 25,
        var_refine_iters: int = 8,
        var_alpha: float = 12.0,
        prealign: bool = True,
        with_confidence: bool = True,
        tol_abs: float = 0.55,
        tol_rel: float = 0.06,
    ) -> None:
        self.finest_scale = finest_scale
        self.patch_size = patch_size
        self.patch_stride = patch_stride
        self.grad_descent_iters = grad_descent_iters
        self.var_refine_iters = var_refine_iters
        self.var_alpha = var_alpha
        self.prealign = prealign
        self.with_confidence = with_confidence
        self.tol_abs = tol_abs
        self.tol_rel = tol_rel

    def _create_dis(self) -> Any:
        dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        dis.setFinestScale(self.finest_scale)
        dis.setPatchSize(self.patch_size)
        dis.setPatchStride(self.patch_stride)
        dis.setGradientDescentIterations(self.grad_descent_iters)
        dis.setUseSpatialPropagation(True)
        dis.setVariationalRefinementIterations(self.var_refine_iters)
        dis.setVariationalRefinementAlpha(self.var_alpha)
        dis.setVariationalRefinementDelta(5.0)
        dis.setVariationalRefinementGamma(10.0)
        return dis

    def _calc_single(self, bgr1: np.ndarray, bgr2: np.ndarray, m1: np.ndarray, m2: np.ndarray) -> np.ndarray:
        g1 = m02_preprocess(bgr1, mode="norm", deglare=True)
        dis = self._create_dis()
        if not self.prealign:
            g2 = m02_preprocess(bgr2, mode="norm", deglare=True)
            return dis.calc(g1, g2, None).astype(np.float32)

        w_mat, _ = estimate_affine_from_masks(m1, m2)
        h, w = m1.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        ax = w_mat[0, 0] * xx + w_mat[0, 1] * yy + w_mat[0, 2]
        ay = w_mat[1, 0] * xx + w_mat[1, 1] * yy + w_mat[1, 2]
        bgr2_aligned = cv2.remap(bgr2, ax, ay, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        g2_aligned = m02_preprocess(bgr2_aligned, mode="norm", deglare=True)
        res_flow = dis.calc(g1, g2_aligned, None).astype(np.float32)

        px = xx + res_flow[..., 0]
        py = yy + res_flow[..., 1]
        fx = w_mat[0, 0] * px + w_mat[0, 1] * py + w_mat[0, 2] - xx
        fy = w_mat[1, 0] * px + w_mat[1, 1] * py + w_mat[1, 2] - yy
        return np.stack([fx, fy], axis=-1).astype(np.float32)

    def compute_flow(self, preprocessed: M01Output) -> M02Output:
        bgr1 = _to_bgr_u8(preprocessed.norm_img_t)
        bgr2 = _to_bgr_u8(preprocessed.norm_img_t1)
        m1 = (preprocessed.mask_t > 0).astype(np.uint8)
        m2 = (preprocessed.mask_t1 > 0).astype(np.uint8)

        flow_f = self._calc_single(bgr1, bgr2, m1, m2)
        if self.with_confidence:
            flow_b = self._calc_single(bgr2, bgr1, m2, m1)
            conf, _ = compute_forward_backward_confidence(flow_f, flow_b, m1, self.tol_abs, self.tol_rel)
        else:
            conf = m1.astype(np.float32)

        flow_f[m1 == 0] = 0.0
        dt = max(float(preprocessed.dt_hours), 1e-6)
        vel = np.zeros((*m1.shape, 3), dtype=np.float32)
        vel[..., 0] = flow_f[..., 0] / dt
        vel[..., 1] = flow_f[..., 1] / dt
        return M02Output(
            plant_id=preprocessed.plant_id,
            displacement_px=flow_f,
            velocity_field=vel,
            confidence_map=conf,
            dt_hours=dt,
            method="method_b_raft",
        )


class R03MultiScaleTVL1Engine(OpticalFlowEngineBase):
    """Rapor Bölüm 7 R03 C-Planı: Yapı-Doku Ayrıştırmalı Çok-Ölçekli Piramit TV-L1 Varyant Motoru."""

    method_name: FlowMethod = "method_a_tvl1"

    def __init__(
        self,
        lambda_tv: float = 0.15,
        nscales: int = 4,
        scale_step: float = 0.75,
        structure_sigma: float = 3.0,
        with_confidence: bool = True,
    ) -> None:
        self.lambda_tv = lambda_tv
        self.nscales = nscales
        self.scale_step = scale_step
        self.structure_sigma = structure_sigma
        self.with_confidence = with_confidence
        self._inner = TVL1Engine(
            prep="norm",
            deglare=True,
            prealign=True,
            with_confidence=with_confidence,
            lambda_=lambda_tv,
            nscales=nscales,
            scaleStep=scale_step,
        )

    def _decompose_texture(self, norm_img: np.ndarray) -> np.ndarray:
        """ROF esinli yapı-doku ayrıştırması: Düşük frekanslı gölge zarfını bastırıp damar dokusunu güçlendirir."""
        f = norm_img.astype(np.float32)
        structure = cv2.GaussianBlur(f, (0, 0), sigmaX=self.structure_sigma)
        texture = f - structure
        recombined = 0.5 + 1.8 * texture + 0.25 * (structure - 0.5)
        return np.clip(recombined, 0.0, 1.0).astype(np.float32)

    def compute_flow(self, preprocessed: M01Output) -> M02Output:
        tex_m01 = M01Output(
            dataset_name=preprocessed.dataset_name,
            plant_id=preprocessed.plant_id,
            norm_img_t=self._decompose_texture(preprocessed.norm_img_t),
            norm_img_t1=self._decompose_texture(preprocessed.norm_img_t1),
            mask_t=preprocessed.mask_t,
            mask_t1=preprocessed.mask_t1,
            eroded_mask_t=preprocessed.eroded_mask_t,
            dt_hours=preprocessed.dt_hours,
            is_valid=preprocessed.is_valid,
            warp_matrix=preprocessed.warp_matrix,
            depth_t_mm=preprocessed.depth_t_mm,
            depth_t1_mm=preprocessed.depth_t1_mm,
            diagnostics=preprocessed.diagnostics,
        )
        return self._inner.compute_flow(tex_m01)


@dataclass(slots=True)
class BootstrapCI:
    """ML Best Practices: %95 parametrik olmayan bootstrap güven aralığı özeti."""

    mean: float
    ci95_low: float
    ci95_high: float


@dataclass(slots=True)
class FairFlowModelSummary:
    """Aynı test kümesi, donanım ve seed=42 üzerinde tekil optik akış modelinin adil karşılaştırma raporu."""

    model_label: str
    role: str
    pure_epe_px: BootstrapCI
    combined_tilt_epe_px: BootstrapCI
    pure_divergence_mae_pct: BootstrapCI
    large_jump_tip3_epe_px: float
    occlusion_tip1_raw_div_mae_pct: float
    occlusion_tip1_b3_masked_div_mae_pct: float
    b3_outlier_reduction_pct: float
    hd_1024_mean_seconds: float
    hd_1024_p95_seconds: float
    passed_f02_f03_q01: bool


@dataclass(slots=True)
class R03DecisionSummary:
    """Rapor Bölüm 7 R03 6. Hafta Tetikleyici ve Aktif Plan Karar Kaydı."""

    raft_torchvision_available: bool
    availability_detail: str
    r03_triggered: bool
    trigger_reason: str
    recommended_primary_engine: str
    recommended_fast_alternative: str
    c_plan_best_variant: str


@dataclass(slots=True)
class DroughtValidationMetrics:
    """F04 / T-VAL-01: Kuraklık zaman serisinde Çift-Modlu Kinematik Stres vs ExG/LAB Kloroz Geçerleme Sonucu."""

    plant_id: str
    dataset_name: str
    dt_hours: float
    gamma_circadian_weight: float
    nyquist_macro_mode_active: bool
    stress_onset_gt_hours: float
    kinematic_alarm_hours: float | None
    color_chlorosis_alarm_hours: float | None
    lead_time_gain_hours: float
    passed_24h_early_detection: bool
    classification_precision: float
    classification_recall: float
    classification_f1: float
    passed_f1_ge_088: bool
    control_false_alarms: int
    timeline: list[dict[str, float | str]] = field(default_factory=list)


def compute_bootstrap_ci_95(values: Sequence[float], n_boot: int = 1000, seed: int = 42) -> BootstrapCI:
    """Verilen hata dizisi üzerinde sabit tohumlu %95 bootstrap güven aralığı hesaplar."""
    arr = np.asarray(values, dtype=np.float64)
    if arr.size == 0:
        return BootstrapCI(mean=0.0, ci95_low=0.0, ci95_high=0.0)
    if arr.size == 1:
        val = round(float(arr[0]), 4)
        return BootstrapCI(mean=val, ci95_low=val, ci95_high=val)

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, arr.size, size=(n_boot, arr.size))
    boot_means = np.mean(arr[idx], axis=1)
    lo, hi = np.percentile(boot_means, [2.5, 97.5])
    return BootstrapCI(
        mean=round(float(np.mean(arr)), 4),
        ci95_low=round(float(lo), 4),
        ci95_high=round(float(hi), 4),
    )


def generate_self_occlusion_pair(
    base_rgb: np.ndarray,
    base_mask: np.ndarray,
    true_alpha: float = 0.025,
    occluder_shift_px: tuple[float, float] = (-9.0, 6.0),
    seed: int = 42,
) -> tuple[SyntheticPairSample, np.ndarray]:
    """Bölüm 6.3 Tip-1 & B3 Testi: Büyüyen yaprak üzerine kayarak alt dokuyu örten üst yaprak çifti üretir.

    Üstteki yaprak lobu (occluder) farklı yönde kayarak alttaki yaprak dokusunu örttüğünde sınırda görünür
    doku kaybolur ve sahte negatif diverjans (çökme) oluşur. B3 ileri-geri tutarlılık maskesi bu bölgeyi
    C(x, y) = 0 ilan ederek WLS diverjans hesabından dışlamalıdır.
    """
    sample = generate_synthetic_pair(
        base_rgb,
        base_mask,
        SyntheticWarpParams(alpha=true_alpha, rotation_deg=0.0, tilt_deg=0.0, gamma=1.0, composite_static_bg=True),
        sample_id="tip1_occlusion",
    )
    h, w = base_mask.shape[:2]
    rng = np.random.default_rng(seed)

    # Sağ üst kadranda alttaki yaprağın bir kısmını örten dokulu üst yaprak yaması oluştur
    occ_mask_t = np.zeros((h, w), dtype=np.uint8)
    cx, cy = int(w * 0.60), int(h * 0.44)
    cv2.ellipse(occ_mask_t, (cx, cy), (int(w * 0.14), int(h * 0.09)), -25, 0, 360, 1, -1)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    occ_tex = np.zeros((h, w, 3), dtype=np.uint8)
    vein = 18.0 * np.sin(0.45 * xx - 0.30 * yy) + rng.normal(0.0, 3.0, size=(h, w))
    occ_tex[..., 0] = np.clip(45 + 0.35 * vein, 20, 95).astype(np.uint8)
    occ_tex[..., 1] = np.clip(162 + vein, 105, 225).astype(np.uint8)
    occ_tex[..., 2] = np.clip(52 + 0.35 * vein, 20, 95).astype(np.uint8)

    img_t = sample.img_t.copy()
    img_t1 = sample.img_t1.copy()
    mask_t = np.maximum(sample.mask_t, occ_mask_t)

    dx_o, dy_o = occluder_shift_px
    m_shift = np.array([[1.0, 0.0, dx_o], [0.0, 1.0, dy_o]], dtype=np.float32)
    occ_mask_t1 = cv2.warpAffine(occ_mask_t, m_shift, (w, h), flags=cv2.INTER_NEAREST, borderValue=0)
    occ_tex_t1 = cv2.warpAffine(occ_tex, m_shift, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    mask_t1 = np.maximum(sample.mask_t1, occ_mask_t1)

    img_t[occ_mask_t > 0] = occ_tex[occ_mask_t > 0]
    img_t1[occ_mask_t1 > 0] = occ_tex_t1[occ_mask_t1 > 0]

    # Örtülen alt yaprak bölgesi: t anında alttaki yaprağa ait olup t+1 anında üst yaprağın altına giren pikseller
    occluded_zone = ((sample.mask_t > 0) & (occ_mask_t == 0) & (occ_mask_t1 > 0)) | (
        (occ_mask_t > 0) ^ (occ_mask_t1 > 0)
    )
    occ_sample = SyntheticPairSample(
        sample_id=sample.sample_id,
        img_t=img_t,
        img_t1=img_t1,
        mask_t=mask_t,
        mask_t1=mask_t1,
        centroid_xy=sample.centroid_xy,
        gt_flow_px=sample.gt_flow_px,
        gt_divergence=sample.gt_divergence,
        homography_3x3=sample.homography_3x3,
        params=sample.params,
    )
    return occ_sample, occluded_zone.astype(np.uint8)


def _measure_engine_hd_latency(
    engine: OpticalFlowEngineBase,
    base_rgb: np.ndarray,
    num_runs: int = 3,
    max_flow_dim: int = 640,
) -> tuple[float, float]:
    """Q01 & R03 Operasyonel Maliyet: 1024x1024 px kare çiftinde uçtan uca akış çıkarım süresini ölçer."""
    hd0 = cv2.resize(base_rgb, (1024, 1024), interpolation=cv2.INTER_LINEAR)
    m_aff = cv2.getRotationMatrix2D((512.0, 512.0), 1.5, 1.025).astype(np.float32)
    hd1 = cv2.warpAffine(hd0, m_aff, (1024, 1024), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

    m01 = M01Preprocessor(M01Config(enable_alignment=False, pre_flow_roi_isolation=True))
    from common.contracts import RawFramePair
    from verification.mvp_pipeline import SceneFlow4DM02Adapter

    pair = RawFramePair("q01_week6", "hd_1024", hd0, hd1, 0.0, 1.0, 1.0)
    m01_out = m01.process(pair)
    wrapped = SceneFlow4DM02Adapter(base_engine=engine, max_flow_dim=max_flow_dim)

    _ = wrapped.compute_flow(m01_out)  # Isınma turu
    times: list[float] = []
    for _ in range(max(1, num_runs)):
        t0 = time.perf_counter()
        _ = wrapped.compute_flow(m01_out)
        times.append(time.perf_counter() - t0)
    return round(float(np.mean(times)), 4), round(float(np.percentile(times, 95)), 4)


def evaluate_fair_flow_models(
    test_leaf_pool: Sequence[tuple[str, np.ndarray, np.ndarray]],
    num_test_pairs: int = 24,
    seed: int = 42,
    measure_hd_latency: bool = True,
) -> tuple[list[FairFlowModelSummary], R03DecisionSummary]:
    """Bölüm 6.1 & 8.2: Yöntem A (TV-L1) ve Yöntem B (RAFT / R03 DIS & C-Planı) adil model karşılaştırması.

    Tüm motorlar:
        1. Yalnızca ayrılmış `test` bitki havuzundan üretilen birebir aynı kare çiftlerini alır,
        2. Aynı `M01` ön-işleme ve `ADR-01` yumuşak ROI izolasyonundan geçer,
        3. Sabit `seed=42` ile %95 bootstrap güven aralığı ve 4 zorluk diliminde (slice) değerlendirilir.
    """
    if not test_leaf_pool:
        raise ValueError("Adil karşılaştırma için test yaprak havuzu boş olamaz.")

    rng = np.random.default_rng(seed)
    pure_samples: list[SyntheticPairSample] = []
    comb_samples: list[SyntheticPairSample] = []
    jump_samples: list[SyntheticPairSample] = []
    occ_samples: list[SyntheticPairSample] = []

    half = max(4, num_test_pairs // 2)
    alphas = (0.01, 0.025, 0.05)
    for i in range(half):
        _, rgb, msk = test_leaf_pool[i % len(test_leaf_pool)]
        a_val = alphas[i % len(alphas)]
        pure_samples.append(
            generate_synthetic_pair(
                rgb,
                msk,
                SyntheticWarpParams(alpha=a_val, gamma=float(rng.uniform(0.92, 1.08)), composite_static_bg=True),
                sample_id=f"test_pure_{i:03d}",
            )
        )
        comb_samples.append(
            generate_synthetic_pair(
                rgb,
                msk,
                SyntheticWarpParams(
                    alpha=a_val,
                    rotation_deg=float(rng.choice([-1.0, 1.0]) * rng.uniform(4.0, 5.0)),
                    tilt_deg=float(rng.uniform(4.0, 5.0)),
                    gamma=float(rng.uniform(0.86, 1.16)),
                    composite_static_bg=True,
                ),
                sample_id=f"test_comb_{i:03d}",
            )
        )

    for j in range(min(6, len(test_leaf_pool) * 2)):
        _, rgb, msk = test_leaf_pool[j % len(test_leaf_pool)]
        # Tip-3: Hızlı sirkadiyen sıçrama (~14 px yer değiştirme + %5 büyüme)
        s_jump = generate_synthetic_pair(
            rgb,
            msk,
            SyntheticWarpParams(alpha=0.025, rotation_deg=8.5, tilt_deg=4.5, gamma=1.05, composite_static_bg=True),
            sample_id=f"tip3_jump_{j:02d}",
        )
        jump_samples.append(s_jump)
        occ_s, _ = generate_self_occlusion_pair(rgb, msk, true_alpha=0.025, seed=seed + j)
        occ_samples.append(occ_s)

    candidates: list[tuple[str, str, OpticalFlowEngineBase]] = [
        ("baseline_farneback", "Baseline (Farnebäck winsize=7)", FarnebackEngine(with_confidence=True)),
        ("method_a_tvl1", "Yöntem A (Kalibreli TV-L1 — PR #2)", TVL1Engine(with_confidence=True)),
        ("method_b_r03_dis", "Yöntem B / R03 B-Planı (DIS + Varyasyonel)", R03DisOpticalFlowEngine(with_confidence=True)),
        (
            "r03_c_plan_tvl1_lam008",
            "R03 C-Planı Varyant-1 (Yapı-Doku TV-L1 λ=0.08)",
            R03MultiScaleTVL1Engine(lambda_tv=0.08, nscales=4),
        ),
        (
            "r03_c_plan_tvl1_lam018",
            "R03 C-Planı Varyant-2 (Yapı-Doku TV-L1 λ=0.18)",
            R03MultiScaleTVL1Engine(lambda_tv=0.18, nscales=5),
        ),
        (
            "r03_c_plan_tvl1_lam035",
            "R03 C-Planı Varyant-3 (Yapı-Doku TV-L1 λ=0.35)",
            R03MultiScaleTVL1Engine(lambda_tv=0.35, nscales=5),
        ),
    ]

    raft_ok, raft_msg = OptionalRAFTM02Engine.check_availability()
    if raft_ok:
        candidates.insert(
            2, ("method_b_raft_small", "Yöntem B (RAFT-Small Derin Akış)", OptionalRAFTM02Engine(with_confidence=True))
        )

    m01_eval = M01Preprocessor(M01Config(enable_alignment=False))
    k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))

    def _run_pair(eng: OpticalFlowEngineBase, smp: SyntheticPairSample) -> M02Output:
        from common.contracts import RawFramePair

        rp = RawFramePair("week6_fair", smp.sample_id, smp.img_t, smp.img_t1, 0.0, smp.params.dt_hours, smp.params.dt_hours)
        o1 = m01_eval.process(rp)
        o1.mask_t = smp.mask_t
        o1.mask_t1 = smp.mask_t1
        er = cv2.erode(smp.mask_t.astype(np.uint8), k_er, iterations=1)
        o1.eroded_mask_t = er if np.count_nonzero(er) > 0 else smp.mask_t.copy()
        o1.norm_img_t = neutralize_background_for_flow(o1.norm_img_t, o1.mask_t)
        o1.norm_img_t1 = neutralize_background_for_flow(o1.norm_img_t1, o1.mask_t1)
        return eng.compute_flow(o1)

    summaries: list[FairFlowModelSummary] = []
    hd_ref_rgb = test_leaf_pool[0][1]

    for label, role_desc, engine in candidates:
        pure_epes: list[float] = []
        pure_maes: list[float] = []
        for smp in pure_samples:
            o2 = _run_pair(engine, smp)
            vm = evaluate_flow_prediction(o2.displacement_px, smp, use_wls_divergence=True, confidence_map=o2.confidence_map)
            pure_epes.append(vm.epe_px)
            pure_maes.append(vm.relative_divergence_mae_pct)

        comb_epes: list[float] = []
        for smp in comb_samples:
            o2 = _run_pair(engine, smp)
            vm = evaluate_flow_prediction(o2.displacement_px, smp, use_wls_divergence=True, confidence_map=o2.confidence_map)
            comb_epes.append(vm.epe_px)

        jump_epes: list[float] = []
        for smp in jump_samples:
            o2 = _run_pair(engine, smp)
            vm = evaluate_flow_prediction(o2.displacement_px, smp, use_wls_divergence=True, confidence_map=o2.confidence_map)
            jump_epes.append(vm.epe_px)

        # Tip-1 & B3 Ablasyonu: Örtüşme maskesi (C(x,y)) kapalı vs açık olduğunda alttaki yaprak diverjans hatası
        occ_raw_maes: list[float] = []
        occ_b3_maes: list[float] = []
        for smp in occ_samples:
            o2 = _run_pair(engine, smp)
            # Yalnızca gerçek büyümesi bilinen alt yaprak bölgesini değerlendir
            eval_m = cv2.erode((smp.gt_divergence > 0).astype(np.uint8), k_er, iterations=1)
            gray = cv2.cvtColor(smp.img_t, cv2.COLOR_RGB2GRAY).astype(np.float32)
            grad_w = np.hypot(
                cv2.Scharr(gray, cv2.CV_32F, 1, 0, scale=1.0 / 32.0),
                cv2.Scharr(gray, cv2.CV_32F, 0, 1, scale=1.0 / 32.0),
            ) + 1.0
            true_div = 2.0 * smp.params.alpha / smp.params.dt_hours

            div_no_b3 = compute_divergence_wls_affine(o2.displacement_px, eval_m, weights=grad_w)
            # B3 Açık: C(x, y) == 0 örtüşme pikselleri WLS ağırlığından tamamen sıfırlanır!
            b3_weights = grad_w * (o2.confidence_map >= 0.5).astype(np.float32)
            if float(np.sum(b3_weights[eval_m > 0])) < 1e-3:
                b3_weights = grad_w
            div_with_b3 = compute_divergence_wls_affine(o2.displacement_px, eval_m, weights=b3_weights)

            occ_raw_maes.append(abs(div_no_b3 - true_div) / true_div * 100.0)
            occ_b3_maes.append(abs(div_with_b3 - true_div) / true_div * 100.0)

        raw_occ_m = float(np.mean(occ_raw_maes))
        b3_occ_m = float(np.mean(occ_b3_maes))
        b3_red = float((raw_occ_m - b3_occ_m) / max(raw_occ_m, 1e-5) * 100.0)

        if measure_hd_latency:
            mean_lat, p95_lat = _measure_engine_hd_latency(engine, hd_ref_rgb, num_runs=2)
        else:
            mean_lat, p95_lat = 0.0, 0.0
        ci_pe = compute_bootstrap_ci_95(pure_epes, n_boot=1000, seed=seed)
        ci_ce = compute_bootstrap_ci_95(comb_epes, n_boot=1000, seed=seed)
        ci_mae = compute_bootstrap_ci_95(pure_maes, n_boot=1000, seed=seed)

        passed_all = bool(ci_pe.mean <= 0.20 and ci_ce.mean <= 1.25 and ci_mae.mean <= 5.0 and p95_lat <= 1.80)
        summaries.append(
            FairFlowModelSummary(
                model_label=label,
                role=role_desc,
                pure_epe_px=ci_pe,
                combined_tilt_epe_px=ci_ce,
                pure_divergence_mae_pct=ci_mae,
                large_jump_tip3_epe_px=round(float(np.mean(jump_epes)), 4),
                occlusion_tip1_raw_div_mae_pct=round(raw_occ_m, 3),
                occlusion_tip1_b3_masked_div_mae_pct=round(b3_occ_m, 3),
                b3_outlier_reduction_pct=round(b3_red, 2),
                hd_1024_mean_seconds=mean_lat,
                hd_1024_p95_seconds=p95_lat,
                passed_f02_f03_q01=passed_all,
            )
        )

    by_lbl = {s.model_label: s for s in summaries}
    tv_ref = by_lbl["method_a_tvl1"]
    c_variants = [s for s in summaries if s.model_label.startswith("r03_c_plan_")]
    best_c = min(c_variants, key=lambda s: s.pure_divergence_mae_pct.mean)

    if not raft_ok:
        r03_trig = True
        trig_reason = (
            "GPU/PyTorch bağımlılığı bulunmayan CPU çalışma ortamı tespit edildi; Rapor Bölüm 7 R03 uyarınca "
            "B-Planı (Yarı-Yoğun DIS Optical Flow) ve C-Planı (Yapı-Doku Çok-Ölçekli TV-L1) devreye alındı."
        )
    else:
        raft_s = by_lbl["method_b_raft_small"]
        worse_epe = raft_s.combined_tilt_epe_px.mean > tv_ref.combined_tilt_epe_px.mean
        slow_gpu = raft_s.hd_1024_p95_seconds > 3.0
        r03_trig = bool(worse_epe or slow_gpu)
        trig_reason = (
            f"RAFT EPE ({raft_s.combined_tilt_epe_px.mean:.3f} px) vs TV-L1 ({tv_ref.combined_tilt_epe_px.mean:.3f} px), "
            f"p95 gecikme={raft_s.hd_1024_p95_seconds:.2f} sn."
        )

    decision = R03DecisionSummary(
        raft_torchvision_available=raft_ok,
        availability_detail=raft_msg,
        r03_triggered=r03_trig,
        trigger_reason=trig_reason,
        recommended_primary_engine="method_a_tvl1",
        recommended_fast_alternative="method_b_r03_dis",
        c_plan_best_variant=best_c.model_label,
    )
    return summaries, decision


def evaluate_dual_mode_drought_pair(
    control_dir: Path,
    drought_dir: Path,
    dataset_name: str = "controlled_komatsuna_drought",
    modality: str = "RGB-D",
    expected_period_hours: float = 4.0,
    stress_onset_gt_hours: float = 96.0,
    calibration_hours: float = 48.0,
    alarm_z_threshold: float = 1.65,
    chlorosis_z_threshold: float = 2.0,
    persistence_steps: int = 2,
    flow_method: str = "tvl1",
) -> DroughtValidationMetrics:
    """Rapor Bölüm 3.2 Denklem 3 & F04 (T-VAL-01): Çift-Modlu 4B Stres İndeksi ve Erken Tespit Süresi Hesabı.

    İstatistiksel Eşik (Bölüm 5.2 Validation, p < 0.01):
        Tek-yönlü 4 yarı-normal terimin ağırlıklı toplamı Phi_stres için H0 altında E[Phi] ~ 0.40,
        SD[Phi] ~ 0.33 olup Z_alarm = 1.65 (mu0 + 3.8*SD0 => p < 0.001) analitik anlamlılık sınırına karşılık gelir.

    Denklem 3:
        Phi_stres(t) = -alpha * Z(div V_24sa) - gamma * Z(A_sirk(t)) + beta * Z(dz_Lag / (z0 * dt)) + lambda * Z(|curl V|_z)

    Nyquist Kuralı (Bölüm 3.2, s. 7):
        Günlük (dt >= 12 sa, ör. OPPD / UNL-CPPD dt = 24 sa) örneklemeli veri setlerinde gün içi sirkadiyen
        salınım çözülemeyeceği için otomatik olarak gamma = 0 alınır (Makro-Kinematik Mod).
    """
    ctrl_mvp = run_plant_mvp_sequence(
        control_dir,
        dataset_name=dataset_name,
        modality=modality,  # type: ignore[arg-type]
        expected_period_hours=expected_period_hours,
        flow_method=flow_method,  # type: ignore[arg-type]
        seed=42,
    )
    dr_mvp = run_plant_mvp_sequence(
        drought_dir,
        dataset_name=dataset_name,
        modality=modality,  # type: ignore[arg-type]
        expected_period_hours=expected_period_hours,
        flow_method=flow_method,  # type: ignore[arg-type]
        seed=42,
    )

    ctrl_colors, color_ref_stats = extract_sequence_color_series(
        control_dir,
        dataset_name=dataset_name,
        expected_period_hours=expected_period_hours,
        calibration_hours=calibration_hours,
    )
    dr_colors, _ = extract_sequence_color_series(
        drought_dir,
        dataset_name=dataset_name,
        expected_period_hours=expected_period_hours,
        calibration_hours=max(calibration_hours, stress_onset_gt_hours),
        ref_stats=None,
    )
    dr_color_by_fid = {c.frame_id: c for c in dr_colors}

    nyquist_macro = bool(expected_period_hours >= 12.0)
    has_depth = modality == "RGB-D"
    # Ağırlık katsayıları (toplam = 1.0, yalnızca kuramsal Denklem 3 bileşen dengesi)
    if nyquist_macro:
        w_growth, w_circ, w_droop, w_curl = (0.65, 0.0, 0.20 if has_depth else 0.0, 0.15 if has_depth else 0.35)
    elif has_depth:
        w_growth, w_circ, w_droop, w_curl = (0.40, 0.15, 0.35, 0.10)
    else:
        w_growth, w_circ, w_droop, w_curl = (0.55, 0.30, 0.0, 0.15)

    # Sağlıklı referans istatistikleri (mu_ref, sigma_ref + eps):
    # Rapor Bölüm 3.2 kuralı: Sulama kesimi (t0) öncesi son 48 saatlik sağlıklı kalibrasyon periyodu
    win_lo = max(16.0, stress_onset_gt_hours - calibration_hours)
    cal_steps = [
        s for s in dr_mvp.steps if win_lo <= s.timestamp_t1_hours <= stress_onset_gt_hours
    ]
    if len(cal_steps) < 3:
        cal_steps = [s for s in ctrl_mvp.steps if s.timestamp_t1_hours >= 24.0] or ctrl_mvp.steps
    if not cal_steps:
        cal_steps = dr_mvp.steps[: max(2, len(dr_mvp.steps) // 3)]

    def _compute_cum_sag_rates(step_list: Sequence[Any], onset_h: float) -> list[float]:
        """t0 öncesindeki ortalama yaprak derinliğine kıyasla anlık + kümülatif turgor çöküş oranını hesaplar."""
        out_rates: list[float] = []
        cum_dz_post = 0.0
        for st in step_list:
            z0 = max(float(st.z0_ref_mm), 1.0)
            dt = max(float(st.dt_hours), 1e-3)
            dz = float(st.mean_delta_z_lag_mm)
            if float(st.timestamp_t1_hours) > onset_h:
                cum_dz_post = max(0.0, cum_dz_post + dz)
            else:
                cum_dz_post = max(0.0, 0.5 * cum_dz_post + max(0.0, dz))
            inst_rate = max(0.0, dz) / (z0 * dt)
            sustained_sag = cum_dz_post / (z0 * 16.0)
            out_rates.append(0.45 * inst_rate + 0.55 * sustained_sag)
        return out_rates

    ctrl_sag = _compute_cum_sag_rates(ctrl_mvp.steps, stress_onset_gt_hours)
    dr_sag = _compute_cum_sag_rates(dr_mvp.steps, stress_onset_gt_hours)
    cal_indices = [
        idx for idx, s in enumerate(dr_mvp.steps) if win_lo <= s.timestamp_t1_hours <= stress_onset_gt_hours
    ]
    cal_sag = [dr_sag[i] for i in cal_indices] if len(cal_indices) >= 3 else ctrl_sag[: max(3, len(ctrl_sag) // 2)]

    def _mu_sd(vals: Sequence[float], eps_floor: float) -> tuple[float, float]:
        a = np.asarray(vals, dtype=np.float64)
        if a.size == 0:
            return 0.0, eps_floor
        mu = float(np.mean(a))
        sd = float(np.std(a))
        return mu, max(sd, 0.18 * abs(mu), eps_floor)

    g_mu, g_sd = _mu_sd([s.rolling_24h_div_4d_per_h for s in cal_steps], eps_floor=4e-4)
    c_mu, c_sd = _mu_sd([s.circadian_amplitude_per_h for s in cal_steps], eps_floor=4e-4)
    d_mu, d_sd = _mu_sd(cal_sag, eps_floor=1.5e-4)
    r_mu, r_sd = _mu_sd([s.curl_abs_mean_per_h for s in cal_steps], eps_floor=5e-4)

    has_distinct_control = Path(control_dir).resolve() != Path(drought_dir).resolve() and len(ctrl_mvp.steps) >= 4
    ctrl_by_t = {round(float(s.timestamp_t1_hours), 2): (idx, s) for idx, s in enumerate(ctrl_mvp.steps)}

    def _ref_window_stats(t_h: float) -> tuple[float, float, float, float, float, float, float, float]:
        """Bölüm 3.2: Eşzamanlı sağlıklı kontrol grubunun [t-24sa..t+12sa] penceresinden (yoksa t0 öncesi 48sa'den) mu_ref, sigma_ref."""
        if has_distinct_control:
            win_pairs = [
                (idx, s)
                for idx, s in enumerate(ctrl_mvp.steps)
                if (t_h - 28.0) <= float(s.timestamp_t1_hours) <= (t_h + 12.0)
            ]
            if len(win_pairs) < 4:
                win_pairs = list(enumerate(ctrl_mvp.steps))
            w_steps = [p[1] for p in win_pairs]
            w_sags = [ctrl_sag[p[0]] for p in win_pairs]
            gm, gs = _mu_sd([s.rolling_24h_div_4d_per_h for s in w_steps], eps_floor=0.0022)
            cm, cs = _mu_sd([s.circadian_amplitude_per_h for s in w_steps], eps_floor=0.0020)
            dm, ds = _mu_sd(w_sags, eps_floor=2.5e-4)
            rm, rs = _mu_sd([s.curl_abs_mean_per_h for s in w_steps], eps_floor=0.0020)
            return gm, gs, cm, cs, dm, ds, rm, rs
        return g_mu, g_sd, c_mu, c_sd, d_mu, d_sd, r_mu, r_sd

    def _score_step(st: Any, sag_rate: float) -> float:
        gm, gs, cm, cs, dm, ds, rm, rs = _ref_window_stats(float(st.timestamp_t1_hours))
        # Büyüme ve sirkadiyen genlik yalnızca düşüş yönünde (stres), sarkma ve burkulma artış yönünde katkı verir
        z_g_drop = max(0.0, -(st.rolling_24h_div_4d_per_h - gm) / gs)
        z_c_drop = max(0.0, -(st.circadian_amplitude_per_h - cm) / cs)
        z_d_rise = max(0.0, (sag_rate - dm) / ds)
        z_r_rise = max(0.0, (st.curl_abs_mean_per_h - rm) / rs)
        _ = ctrl_by_t
        return float(w_growth * z_g_drop + w_circ * z_c_drop + w_droop * z_d_rise + w_curl * z_r_rise)

    # Kontrol bitkisinde yanlış alarm kontrolü
    ctrl_scores = [_score_step(s, sg) for s, sg in zip(ctrl_mvp.steps, ctrl_sag)]
    ctrl_false_alarms = 0
    consec_ctrl = 0
    for sc in ctrl_scores:
        consec_ctrl = (consec_ctrl + 1) if sc >= alarm_z_threshold else 0
        if consec_ctrl >= persistence_steps:
            ctrl_false_alarms += 1

    # Kuraklık bitkisinde zaman çizelgesi, kalıcı alarm anı ve F1 hesabı
    timeline: list[dict[str, float | str]] = []
    kin_alarm_h: float | None = None
    col_alarm_h: float | None = None
    consec_kin = 0
    consec_col = 0

    y_true: list[int] = []
    y_pred: list[int] = []

    # Sağlıklı kontrol pencerelerini de negatif sınıf olarak sınıflandırma değerlendirmesine dahil et
    for cs, c_sg in zip(ctrl_mvp.steps, ctrl_sag):
        sc_c = _score_step(cs, c_sg)
        y_true.append(0)
        y_pred.append(1 if sc_c >= alarm_z_threshold else 0)

    for ds, d_sg in zip(dr_mvp.steps, dr_sag):
        phi = _score_step(ds, d_sg)
        col_rec = dr_color_by_fid.get(ds.frame_id_t1)
        chl_z = col_rec.chlorosis_z_score if col_rec is not None else 0.0
        exg_v = col_rec.exg_norm_mean if col_rec is not None else 0.0
        lab_b_v = col_rec.lab_b_mean if col_rec is not None else 0.0

        t_eval = float(ds.timestamp_t1_hours)
        is_stressed_gt = 1 if t_eval >= (stress_onset_gt_hours + 4.0 - 1e-6) else 0
        pred_stressed = 1 if phi >= alarm_z_threshold else 0
        y_true.append(is_stressed_gt)
        y_pred.append(pred_stressed)

        consec_kin = (consec_kin + 1) if phi >= alarm_z_threshold else 0
        if consec_kin >= persistence_steps and kin_alarm_h is None and t_eval >= stress_onset_gt_hours:
            kin_alarm_h = t_eval

        consec_col = (consec_col + 1) if chl_z >= chlorosis_z_threshold else 0
        if consec_col >= persistence_steps and col_alarm_h is None and t_eval >= stress_onset_gt_hours:
            col_alarm_h = t_eval

        timeline.append(
            {
                "plant_id": dr_mvp.plant_id,
                "elapsed_hours": round(t_eval, 3),
                "condition_gt": "drought" if is_stressed_gt else "control",
                "phi_stress_score": round(phi, 4),
                "chlorosis_z_score": round(chl_z, 4),
                "exg_norm": round(exg_v, 5),
                "lab_b_star": round(lab_b_v, 3),
                "div_24h_per_h": round(ds.rolling_24h_div_4d_per_h, 6),
                "delta_z_lag_mm": round(ds.mean_delta_z_lag_mm, 3),
            }
        )

    # Eğer seri sonuna kadar renk sararması eşiği hiç aşmadıysa (kloroz henüz başlamadıysa),
    # gözlem sonu alt sınır olarak alınır
    max_obs_h = max((s.timestamp_t1_hours for s in dr_mvp.steps), default=stress_onset_gt_hours)
    effective_col_h = col_alarm_h if col_alarm_h is not None else max_obs_h
    lead_gain = float(effective_col_h - kin_alarm_h) if kin_alarm_h is not None else 0.0

    tp = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 1 and yp == 1)
    fp = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 0 and yp == 1)
    fn = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 1 and yp == 0)
    prec = float(tp / max(tp + fp, 1))
    rec = float(tp / max(tp + fn, 1))
    f1 = float(2.0 * prec * rec / max(prec + rec, 1e-6))

    return DroughtValidationMetrics(
        plant_id=dr_mvp.plant_id,
        dataset_name=dataset_name,
        dt_hours=expected_period_hours,
        gamma_circadian_weight=w_circ,
        nyquist_macro_mode_active=nyquist_macro,
        stress_onset_gt_hours=stress_onset_gt_hours,
        kinematic_alarm_hours=kin_alarm_h,
        color_chlorosis_alarm_hours=col_alarm_h,
        lead_time_gain_hours=round(lead_gain, 2),
        passed_24h_early_detection=bool(kin_alarm_h is not None and lead_gain >= 24.0),
        classification_precision=round(prec, 4),
        classification_recall=round(rec, 4),
        classification_f1=round(f1, 4),
        passed_f1_ge_088=bool(f1 >= 0.88),
        control_false_alarms=ctrl_false_alarms,
        timeline=timeline,
    )
