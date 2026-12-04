"""Hafta 2 Çapraz Doğrulama Koşucusu: Ahmet Eren Aktaş'ın M02 Motorları İçin T-VER-01 & R01 Paketi.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar (M02 Çapraz Doğrulama & PR İnceleme Görevi)
Kapsanan Kabul Kriterleri (Rapor Bölüm 3.1, 5.1 Adım 2, 6.1 & 7):
    - F02 (Saf Alt-Piksel Büyüme): Ortalama EPE <= 0.20 px ve sıfır-akışa göre >= %75 hata düşüşü.
    - F02 (Birleşik Eğilme+Büyüme+Gama): Ortalama EPE <= 1.25 px.
    - F03 (Kinematik Diverjans): Saf radyal büyümede Bağıl Diverjans MAE <= %5.0.
    - ADR-01 (Toprak Maskeleme): Toprak piksellerinde sahte hız sızıntısı == 0.0 px.
    - R01 (Dokusuz Yaprak İçi / Basamaklama): Merkez/kenar diverjans hata oranı > 3.0 ise B-Planı uyarısı.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Sequence

import cv2
import numpy as np

from common.contracts import RawFramePair
from m01.preprocessing import M01Config, M01Preprocessor, neutralize_background_for_flow
from m02.base import OpticalFlowEngineBase
from verification.synthetic_simulator import (
    R01Diagnostics,
    SyntheticPairSample,
    VerificationMetrics,
    analyze_r01_aperture_staircasing,
    evaluate_flow_prediction,
)


@dataclass(slots=True)
class M02AcceptanceReport:
    """M02 optik akış motorunun T-VER-01 ve R01 kabul testi sonuç özeti."""

    engine_name: str
    num_pairs: int
    pure_growth_mean_epe_px: float
    pure_growth_epe_reduction_pct: float
    pure_growth_mean_div_mae_pct: float
    combined_tilt_mean_epe_px: float
    mean_center_to_edge_ratio: float
    r01_trigger_rate_pct: float
    max_soil_leakage_px: float
    passed_f02_pure_epe: bool
    passed_f02_combined_epe: bool
    passed_f03_divergence_mae: bool
    passed_zero_soil_leakage: bool
    r01_b_plan_required: bool

    @property
    def passed_all_week2_gates(self) -> bool:
        return (
            self.passed_f02_pure_epe
            and self.passed_f02_combined_epe
            and self.passed_f03_divergence_mae
            and self.passed_zero_soil_leakage
        )

    def to_dict(self) -> dict:
        payload = asdict(self)
        payload["passed_all_week2_gates"] = self.passed_all_week2_gates
        return payload


def evaluate_m02_engine_on_samples(
    engine: OpticalFlowEngineBase,
    samples: Sequence[SyntheticPairSample],
    preprocessor: M01Preprocessor | None = None,
    use_wls_divergence: bool = True,
    pre_flow_roi_isolation: bool = True,
) -> M02AcceptanceReport:
    """Herhangi bir OpticalFlowEngineBase motorunu M01 -> M02 -> T-VER-01 hattında uçtan uca sınar."""
    if not samples:
        raise ValueError("Değerlendirilecek sentetik örnek listesi boş olamaz.")

    m01 = preprocessor or M01Preprocessor(M01Config(enable_alignment=False))
    k_erode = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))

    pure_metrics: list[VerificationMetrics] = []
    combined_metrics: list[VerificationMetrics] = []
    r01_list: list[R01Diagnostics] = []

    for sample in samples:
        raw_pair = RawFramePair(
            dataset_name="t_ver_01",
            plant_id=sample.sample_id,
            img_t=sample.img_t,
            img_t1=sample.img_t1,
            timestamp_t_hours=0.0,
            timestamp_t1_hours=sample.params.dt_hours,
            expected_period_hours=sample.params.dt_hours,
            gt_mask_t=sample.mask_t,
            gt_mask_t1=sample.mask_t1,
        )
        m01_out = m01.process(raw_pair)
        # Sentetik doğrulamada hem t hem t+1 GT maskelerini tutarlı koruyarak akış motorunu izole et
        m01_out.mask_t = sample.mask_t
        m01_out.mask_t1 = sample.mask_t1
        eroded = cv2.erode(sample.mask_t.astype(np.uint8), k_erode, iterations=1)
        m01_out.eroded_mask_t = eroded if np.count_nonzero(eroded) > 0 else sample.mask_t.copy()
        if pre_flow_roi_isolation:
            m01_out.norm_img_t = neutralize_background_for_flow(m01_out.norm_img_t, m01_out.mask_t)
            m01_out.norm_img_t1 = neutralize_background_for_flow(m01_out.norm_img_t1, m01_out.mask_t1)

        m02_out = engine.compute_flow(m01_out)

        ver = evaluate_flow_prediction(
            m02_out.displacement_px,
            sample,
            use_wls_divergence=use_wls_divergence,
            confidence_map=m02_out.confidence_map,
        )
        r01 = analyze_r01_aperture_staircasing(m02_out.displacement_px, sample)
        r01_list.append(r01)

        if sample.params.rotation_deg == 0.0 and sample.params.tilt_deg == 0.0:
            pure_metrics.append(ver)
        else:
            combined_metrics.append(ver)

    pure_epe = float(np.mean([m.epe_px for m in pure_metrics])) if pure_metrics else 0.0
    pure_red = float(np.mean([m.epe_reduction_pct for m in pure_metrics])) if pure_metrics else 100.0
    pure_mae = float(np.mean([m.relative_divergence_mae_pct for m in pure_metrics])) if pure_metrics else 0.0
    comb_epe = float(np.mean([m.epe_px for m in combined_metrics])) if combined_metrics else 0.0

    mean_ratio = float(np.mean([r.center_to_edge_error_ratio for r in r01_list]))
    trigger_rate = float(np.mean([1.0 if r.r01_triggered else 0.0 for r in r01_list]) * 100.0)
    max_soil = float(np.max([r.soil_leakage_mean_flow_px for r in r01_list]))

    return M02AcceptanceReport(
        engine_name=getattr(engine, "method_name", engine.__class__.__name__),
        num_pairs=len(samples),
        pure_growth_mean_epe_px=round(pure_epe, 4),
        pure_growth_epe_reduction_pct=round(pure_red, 2),
        pure_growth_mean_div_mae_pct=round(pure_mae, 3),
        combined_tilt_mean_epe_px=round(comb_epe, 4),
        mean_center_to_edge_ratio=round(mean_ratio, 3),
        r01_trigger_rate_pct=round(trigger_rate, 2),
        max_soil_leakage_px=round(max_soil, 6),
        passed_f02_pure_epe=bool(pure_epe <= 0.20 and pure_red >= 75.0),
        passed_f02_combined_epe=bool(comb_epe <= 1.25),
        passed_f03_divergence_mae=bool(pure_mae <= 5.0),
        passed_zero_soil_leakage=bool(max_soil <= 1e-5),
        r01_b_plan_required=bool(mean_ratio > 3.0 or trigger_rate > 25.0),
    )
