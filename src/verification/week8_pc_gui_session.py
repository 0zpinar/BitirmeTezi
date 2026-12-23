"""Hafta 8: F05 Etkileşimli Masaüstü Analiz Arayüzü (Tkinter PC GUI), Önbellekli <=200ms Oturum ve M04 Fail-Safe Köprüsü.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar (M01 & Çapraz Doğrulama / CLI-GUI Tekrarlanabilirlik Köprüsü)
Sözleşme Uyumu:
    - `src/m04/base.py` içindeki `ExperimentReporterBase` arayüzünü bozmadan somutlaştırır.
    - Harici GUI bağımlılığı (`streamlit`/`PyQt6`) gerektirmeden Python yerleşik `tkinter` + `Pillow` ile çalışır.
    - Rapor Bölüm 3.1 F05: Sabit tohum (`seed=42`) ile CLI ve PC GUI çıktıları `%100` aynı `SHA-256` özetini verir;
      önbellekli 4 panelli kare geçiş tepki süresi `p95 <= 200 ms` altındadır.
    - Rapor Bölüm 4.1 M04 Fail-Safe: `NaN`/`Inf` metrik veya geçersiz klasör seçiminde çökmeden (`0` unhandled
      exception) `error_dump.json` kaydı yazar ve kullanıcıya açık uyarı diyaloğu gösterir.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from typing import Any, Literal

import cv2
import numpy as np

from common.contracts import M01Output, M02Output, M03Output
from common.errors import CorruptInputError, InvalidFrameError, PlantKinematicsError
from m01.depth_anchoring import run_m01_timeseries
from m01.preprocessing import M01Config, M01Preprocessor
from m01.schema import PlantSequenceLoader, safe_imwrite
from m02.engines import FarnebackEngine, TVL1Engine
from m04.base import ExperimentReporterBase
from verification.mvp_pipeline import (
    DeterministicMVPReporter,
    MVP4DKinematicsAnalyzer,
    MVPSequenceReport,
    SceneFlow4DM02Adapter,
    _assert_no_nan_inf,
    compute_file_sha256,
    compute_polygonal_green_boundary_flux,
    run_plant_mvp_sequence,
)
from verification.week6_method_b_r03 import R03DisOpticalFlowEngine


@dataclass(slots=True)
class GUIErrorDumpRecord:
    """Rapor Bölüm 4.1 M04 Fail-Safe: Geçersiz klasör veya NaN/Inf durumunda kaydedilen yapılandırılmış hata dökümü."""

    timestamp_utc: str
    error_code: str
    user_message: str
    target_path: str
    details: dict[str, Any]
    dump_file_path: str


def _resolve_sequence_profile(
    pdir: Path,
    dataset_name: str = "auto",
    modality: Literal["RGB", "RGB-D", "NIR", "auto"] = "auto",
    expected_period_hours: float | None = None,
) -> tuple[str, Literal["RGB", "RGB-D", "NIR"], float, M01Config | None, int | None, str]:
    """4 uluslararası benchmark grubu (RGB, 4B RGB-D, NGB Mısır, NIR ChronoRoot) için otomatik M01 profilini çözer."""
    p_low = str(pdir).lower()
    name_low = pdir.name.lower()
    has_depth = any(pdir.glob("depth_*.png"))
    is_ngb = ("maize_t" in name_low) or ("maize_sideview" in p_low) or ("ngb" in name_low)
    is_nir_plate = (modality == "NIR") or ("rpi" in name_low) or ("chronoroot" in p_low)

    resolved_ds = dataset_name if dataset_name != "auto" else pdir.parent.name
    m01_cfg: M01Config | None = None
    max_input_dim: int | None = None
    profile_label = "RGB (Standart)"

    if modality == "auto":
        if has_depth:
            resolved_mod: Literal["RGB", "RGB-D", "NIR"] = "RGB-D"
            profile_label = "4B RGB-D (Kinect)"
        elif is_nir_plate:
            resolved_mod = "NIR"
            profile_label = "ChronoRoot NIR (ExG Bypass)"
        else:
            resolved_mod = "RGB"
            if is_ngb:
                profile_label = "NGB Yan-Görünüm (R=NIR)"
    else:
        resolved_mod = modality
        if resolved_mod == "RGB-D":
            profile_label = "4B RGB-D"
        elif resolved_mod == "NIR":
            profile_label = "NIR (ExG Bypass)"
        elif is_ngb:
            profile_label = "NGB Yan-Görünüm (R=NIR)"

    if expected_period_hours is None:
        if resolved_mod == "RGB-D":
            resolved_dt = 4.0
        elif is_ngb:
            resolved_dt = 24.0
        elif "oppd" in p_low or "unl" in p_low:
            resolved_dt = 26.0
        elif resolved_mod == "NIR":
            resolved_dt = 24.0
        else:
            resolved_dt = 0.25
    else:
        resolved_dt = float(expected_period_hours)

    if is_ngb and resolved_mod != "NIR":
        m01_cfg = M01Config(
            camera_mode="NGB",
            enable_alignment=True,
            max_period_multiplier=2.2,
            pre_flow_roi_isolation=True,
        )
    elif resolved_mod == "NIR":
        m01_cfg = M01Config(
            enable_alignment=False,
            min_plant_area_ratio=0.001,
            max_period_multiplier=2.5,
            pre_flow_roi_isolation=True,
        )
        # 2464x3280 arkadan aydınlatmalı ChronoRoot plakaları için deterministik 0.20 ölçeği (~656 px)
        max_input_dim = 656

    return resolved_ds, resolved_mod, resolved_dt, m01_cfg, max_input_dim, profile_label


def compute_dual_mode_stress_series(
    report: MVPSequenceReport,
    control_report: MVPSequenceReport | None = None,
    alarm_threshold: float = 1.65,
) -> dict[str, Any]:
    """Rapor Bölüm 3.2 Denklem 3: Tek-yönlü yarı-normal 4B Turgor Çöküş & Sirkadiyen Stres İndeksi Phi_stres(t).

    `week6_method_b_r03.evaluate_dual_mode_drought_pair` ile birebir uyumlu olarak:
      - Günlük örneklemede (median dt >= 12 sa) Nyquist kuralı gereği otomatik gamma = 0 alınır.
      - Büyüme ve sirkadiyen genlik düşüş yönünde, kümülatif+anlık turgor sarkması ve burkulma artış yönünde katkı verir.
      - Eşzamanlı kontrol serisi verildiyse `[t - 28sa .. t + 12sa]` kayan kontrol penceresiyle boyutsuzlaştırılır.
    """
    steps = report.steps
    if not steps:
        return {
            "phi_stress": [],
            "stress_score_01": [],
            "is_alarm": [],
            "alarm_threshold": float(alarm_threshold),
            "nyquist_gamma": 0.0,
            "calibration_source": "none",
            "peak_phi_stress": 0.0,
            "first_sustained_alarm_hour": None,
        }

    med_dt = float(np.median([s.dt_hours for s in steps]))
    is_daily_nyquist = med_dt >= 12.0
    has_4d = report.modality == "RGB-D"
    if is_daily_nyquist:
        w_growth, w_circ, w_droop, w_curl = (0.65, 0.0, 0.20 if has_4d else 0.0, 0.15 if has_4d else 0.35)
    elif has_4d:
        w_growth, w_circ, w_droop, w_curl = (0.40, 0.15, 0.35, 0.10)
    else:
        w_growth, w_circ, w_droop, w_curl = (0.55, 0.30, 0.0, 0.15)

    def _compute_sag_rates(st_list: list[Any]) -> list[float]:
        out_rates: list[float] = []
        cum_dz = 0.0
        for st in st_list:
            z0 = max(float(st.z0_ref_mm), 1.0)
            dt = max(float(st.dt_hours), 1e-3)
            dz = float(st.mean_delta_z_lag_mm)
            cum_dz = max(0.0, 0.85 * cum_dz + dz)
            inst_rate = max(0.0, dz) / (z0 * dt)
            sustained_sag = cum_dz / (z0 * 16.0)
            out_rates.append(0.45 * inst_rate + 0.55 * sustained_sag)
        return out_rates

    def _mu_sd(vals: list[float], eps_floor: float) -> tuple[float, float]:
        arr = np.asarray(vals, dtype=np.float64)
        if arr.size == 0:
            return 0.0, eps_floor
        mu = float(np.mean(arr))
        sd = float(np.std(arr))
        return mu, float(max(sd, 0.18 * abs(mu), eps_floor))

    sag_series = _compute_sag_rates(steps)
    has_control = control_report is not None and len(control_report.steps) >= 4
    ctrl_steps = control_report.steps if (has_control and control_report is not None) else []
    ctrl_sag = _compute_sag_rates(ctrl_steps) if has_control else []
    cal_src = f"control:{control_report.plant_id}" if (has_control and control_report is not None) else "self_calibration"

    if not has_control:
        # Sağlıklı tekil seride doğal büyüme eğiliminin sahte alarm üretmemesi için sağlam öz-kalibrasyon
        t0 = steps[0].timestamp_t_hours
        cal_idx = [i for i, s in enumerate(steps) if (s.timestamp_t1_hours - t0) <= 72.0 + 1e-6]
        if len(cal_idx) < max(3, len(steps) // 2):
            cal_idx = list(range(len(steps)))
        g_mu, g_sd = _mu_sd([steps[i].rolling_24h_div_4d_per_h for i in cal_idx], eps_floor=0.0055)
        c_mu, c_sd = _mu_sd([steps[i].circadian_amplitude_per_h for i in cal_idx], eps_floor=0.0045)
        d_mu, d_sd = _mu_sd([sag_series[i] for i in cal_idx], eps_floor=0.0020)
        r_mu, r_sd = _mu_sd([steps[i].curl_abs_mean_per_h for i in cal_idx], eps_floor=0.0045)

    phi_list: list[float] = []
    for st, sag_val in zip(steps, sag_series):
        if has_control:
            t_h = float(st.timestamp_t1_hours)
            win_pairs = [
                (idx_c, cs)
                for idx_c, cs in enumerate(ctrl_steps)
                if (t_h - 28.0) <= float(cs.timestamp_t1_hours) <= (t_h + 12.0)
            ]
            if len(win_pairs) < 4:
                win_pairs = list(enumerate(ctrl_steps))
            w_st = [p[1] for p in win_pairs]
            w_sg = [ctrl_sag[p[0]] for p in win_pairs]
            gm, gs = _mu_sd([x.rolling_24h_div_4d_per_h for x in w_st], eps_floor=0.0022)
            cm, cs_v = _mu_sd([x.circadian_amplitude_per_h for x in w_st], eps_floor=0.0020)
            dm, ds = _mu_sd(w_sg, eps_floor=2.5e-4)
            rm, rs = _mu_sd([x.curl_abs_mean_per_h for x in w_st], eps_floor=0.0020)
        else:
            gm, gs, cm, cs_v, dm, ds, rm, rs = g_mu, g_sd, c_mu, c_sd, d_mu, d_sd, r_mu, r_sd

        z_g_drop = max(0.0, -(float(st.rolling_24h_div_4d_per_h) - gm) / gs)
        z_c_drop = max(0.0, -(float(st.circadian_amplitude_per_h) - cm) / cs_v)
        z_d_rise = max(0.0, (float(sag_val) - dm) / ds)
        z_r_rise = max(0.0, (float(st.curl_abs_mean_per_h) - rm) / rs)
        phi_val = float(w_growth * z_g_drop + w_circ * z_c_drop + w_droop * z_d_rise + w_curl * z_r_rise)
        phi_list.append(round(phi_val, 4))

    score_01 = [round(float(np.clip(v / (2.0 * alarm_threshold), 0.0, 1.0)), 4) for v in phi_list]
    is_al = [bool(v >= alarm_threshold) for v in phi_list]

    first_alarm_h: float | None = None
    req_consec = 2 if len(steps) >= 4 else 1
    run_cnt = 0
    for st, flag in zip(steps, is_al):
        run_cnt = (run_cnt + 1) if flag else 0
        if run_cnt >= req_consec and first_alarm_h is None:
            first_alarm_h = round(float(st.timestamp_t1_hours), 3)

    return {
        "phi_stress": phi_list,
        "stress_score_01": score_01,
        "is_alarm": is_al,
        "alarm_threshold": float(alarm_threshold),
        "nyquist_gamma": float(w_circ),
        "calibration_source": cal_src,
        "peak_phi_stress": round(float(max(phi_list)), 4),
        "first_sustained_alarm_hour": first_alarm_h,
    }


def _draw_dashed_segment_rgb(
    img: np.ndarray,
    p0: tuple[int, int],
    p1: tuple[int, int],
    color: tuple[int, int, int],
    thickness: int = 1,
    dash_px: int = 5,
) -> None:
    dist = float(np.hypot(p1[0] - p0[0], p1[1] - p0[1]))
    if dist < 1.0:
        return
    n_seg = max(1, int(dist // (2 * dash_px)))
    for i in range(n_seg + 1):
        ts = min(1.0, (2 * i * dash_px) / dist)
        te = min(1.0, ((2 * i + 1) * dash_px) / dist)
        if te <= ts:
            continue
        xa = int(round(p0[0] + ts * (p1[0] - p0[0])))
        ya = int(round(p0[1] + ts * (p1[1] - p0[1])))
        xb = int(round(p0[0] + te * (p1[0] - p0[0])))
        yb = int(round(p0[1] + te * (p1[1] - p0[1])))
        cv2.line(img, (xa, ya), (xb, yb), color, thickness, cv2.LINE_AA)


def _render_dashboard_panel_rgb(
    m01: M01Output,
    m02: M02Output,
    m03: M03Output,
    step_idx: int,
    total_steps: int,
    div_series: list[float],
    hours_series: list[float],
    engine_label: str,
    green_ratio: float,
    panel_hw: tuple[int, int] = (240, 340),
    green_contours: list[np.ndarray] | None = None,
    phi_stress_series: list[float] | None = None,
    gap_flags: list[bool] | None = None,
    alarm_threshold: float = 1.65,
    profile_label: str = "",
) -> np.ndarray:
    """Tek bir zaman adımı için giydirilmiş 2x2 etkileşimli PC GUI gösterge ekranı (RGB uint8) üretir."""
    ph, pw = panel_hw
    raw_u8 = np.clip(m01.norm_img_t * 255.0, 0, 255).astype(np.uint8)
    if raw_u8.ndim == 2:
        raw_rgb = cv2.cvtColor(raw_u8, cv2.COLOR_GRAY2RGB)
    else:
        raw_rgb = raw_u8.copy()

    # Panel 1 (Sol Üst): Normalize Kare + M01 ROI (yeşil) + ADR-04 B-Spline Green Konturu (camgöbeği)
    h0, w0 = m01.mask_t.shape[:2]
    p1 = raw_rgb.copy()
    cnts, _ = cv2.findContours((m01.mask_t > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(p1, cnts, -1, (40, 235, 90), 2)
    p1 = cv2.resize(p1, (pw, ph), interpolation=cv2.INTER_AREA)
    if green_contours:
        sx, sy = pw / float(max(w0, 1)), ph / float(max(h0, 1))
        for poly in green_contours:
            pts = np.column_stack([poly[:, 0] * sx, poly[:, 1] * sy]).astype(np.int32)
            cv2.polylines(p1, [pts.reshape(-1, 1, 2)], True, (0, 225, 255), 1, cv2.LINE_AA)
    if profile_label:
        cv2.rectangle(p1, (6, ph - 24), (min(pw - 6, 12 + len(profile_label) * 7), ph - 4), (24, 34, 48), -1)
        cv2.putText(p1, profile_label, (10, ph - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (235, 245, 255), 1, cv2.LINE_AA)

    # Panel 2 (Sağ Üst): Optik Akış Okları + B3 Güvenilirlik Katmanı + WARN_LOW_CONFIDENCE Rozeti
    p2 = raw_rgb.copy()
    low_conf = (m01.mask_t > 0) & (m02.confidence_map < 0.5)
    p2[low_conf] = (0.45 * p2[low_conf] + 0.55 * np.array([235, 65, 65])).astype(np.uint8)
    stride = max(12, min(h0, w0) // 14)
    flow = m02.displacement_px
    for yy in range(stride // 2, h0, stride):
        for xx in range(stride // 2, w0, stride):
            if m01.mask_t[yy, xx] == 0:
                continue
            dx, dy = float(flow[yy, xx, 0]), float(flow[yy, xx, 1])
            end_pt = (int(round(xx + 4.5 * dx)), int(round(yy + 4.5 * dy)))
            cv2.arrowedLine(p2, (xx, yy), end_pt, (255, 225, 45), 1, tipLength=0.32)
    p2 = cv2.resize(p2, (pw, ph), interpolation=cv2.INTER_AREA)
    if m03.reliable_pixel_ratio < 0.50:
        cv2.rectangle(p2, (6, ph - 26), (176, ph - 4), (195, 35, 35), -1)
        cv2.putText(p2, "WARN_LOW_CONFIDENCE", (12, ph - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (255, 255, 255), 1, cv2.LINE_AA)

    # Panel 3 (Sol Alt): 4B Diverjans Isı Haritası + Sağ Kenarda Sayısal Colorbar
    div_vals = m03.divergence_true[m01.mask_t > 0]
    vmax = float(max(np.percentile(np.abs(div_vals), 95), 0.02)) if div_vals.size else 0.05
    norm_d = np.clip((m03.divergence_true + vmax) / (2.0 * vmax) * 255.0, 0, 255).astype(np.uint8)
    heat_bgr = cv2.applyColorMap(norm_d, cv2.COLORMAP_TURBO)
    heat_rgb = cv2.cvtColor(heat_bgr, cv2.COLOR_BGR2RGB)
    p3_img = np.where((m01.mask_t > 0)[..., None], heat_rgb, (raw_rgb * 0.35).astype(np.uint8))
    cb_w = 52
    p3_main = cv2.resize(p3_img, (pw - cb_w, ph), interpolation=cv2.INTER_AREA)
    cb_panel = np.full((ph, cb_w, 3), 24, dtype=np.uint8)
    bar_top, bar_bot = 16, ph - 16
    bar_h = max(16, bar_bot - bar_top)
    grad_u8 = np.linspace(255, 0, bar_h).astype(np.uint8)[:, None]
    grad_rgb = cv2.cvtColor(cv2.applyColorMap(grad_u8, cv2.COLORMAP_TURBO), cv2.COLOR_BGR2RGB)
    cb_panel[bar_top:bar_bot, 6:18] = grad_rgb
    cv2.rectangle(cb_panel, (6, bar_top), (18, bar_bot), (180, 180, 180), 1)
    cv2.putText(cb_panel, f"+{vmax:.2f}", (20, bar_top + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.31, (235, 235, 235), 1, cv2.LINE_AA)
    cv2.putText(cb_panel, "0.00", (20, (bar_top + bar_bot) // 2 + 3), cv2.FONT_HERSHEY_SIMPLEX, 0.31, (205, 205, 205), 1, cv2.LINE_AA)
    cv2.putText(cb_panel, f"-{vmax:.2f}", (20, bar_bot), cv2.FONT_HERSHEY_SIMPLEX, 0.31, (235, 235, 235), 1, cv2.LINE_AA)
    p3 = np.hstack([p3_main, cb_panel])

    # Panel 4 (Sağ Alt): Çift-Eksenli Büyüme & Sirkadiyen/4B Stres Grafiği (Gece Boşluğu Kesikli Çizgi + Alarm Eşiği)
    p4 = np.full((ph, pw, 3), 248, dtype=np.uint8)
    x_l, x_r, y_t, y_b = 38, pw - 36, 28, ph - 30
    cv2.rectangle(p4, (x_l, y_t), (x_r, y_b), (150, 150, 150), 1)
    has_phi = bool(phi_stress_series) and len(phi_stress_series) == len(div_series)
    cur_phi = float(phi_stress_series[min(step_idx, len(phi_stress_series) - 1)]) if has_phi and phi_stress_series else 0.0

    if div_series:
        vmin_s = min(min(div_series), -0.005)
        vmax_s = max(max(div_series), 0.015)
        span_y = max(vmax_s - vmin_s, 1e-4)
        n_pts = len(div_series)

        def _pt_div(i: int, val: float) -> tuple[int, int]:
            px = x_l + 6 + int(round(i / max(n_pts - 1, 1) * max(x_r - x_l - 12, 1)))
            py = (y_b - 6) - int(round((val - vmin_s) / span_y * max(y_b - y_t - 12, 1)))
            return px, int(np.clip(py, y_t + 2, y_b - 2))

        # Gece / veri boşluğu şeritleri (Bölüm 4.1 M03)
        if gap_flags:
            for idx_g, is_gap in enumerate(gap_flags):
                if is_gap and idx_g > 0:
                    xa, _ = _pt_div(idx_g - 1, 0.0)
                    xb, _ = _pt_div(idx_g, 0.0)
                    cv2.rectangle(p4, (min(xa, xb), y_t + 1), (max(xa, xb), y_b - 1), (228, 232, 238), -1)

        _, y0_line = _pt_div(0, 0.0)
        cv2.line(p4, (x_l + 1, y0_line), (x_r - 1, y0_line), (205, 205, 205), 1)

        pts_xy = [_pt_div(i, v) for i, v in enumerate(div_series)]
        for i in range(1, len(pts_xy)):
            is_gap = bool(gap_flags and i < len(gap_flags) and gap_flags[i])
            if is_gap:
                _draw_dashed_segment_rgb(p4, pts_xy[i - 1], pts_xy[i], (120, 130, 145), thickness=2, dash_px=5)
            else:
                cv2.line(p4, pts_xy[i - 1], pts_xy[i], (35, 110, 185), 2, cv2.LINE_AA)

        # Sağ eksen: Phi_stres(t) turuncu eğrisi + kırmızı kesikli alarm eşiği (1.65)
        if has_phi and phi_stress_series:
            phi_min = min(min(phi_stress_series), -1.0)
            phi_max = max(max(phi_stress_series), alarm_threshold + 0.8)
            phi_span = max(phi_max - phi_min, 1e-4)

            def _pt_phi(i: int, val: float) -> tuple[int, int]:
                px = x_l + 6 + int(round(i / max(n_pts - 1, 1) * max(x_r - x_l - 12, 1)))
                py = (y_b - 6) - int(round((val - phi_min) / phi_span * max(y_b - y_t - 12, 1)))
                return px, int(np.clip(py, y_t + 2, y_b - 2))

            _, y_al = _pt_phi(0, alarm_threshold)
            _draw_dashed_segment_rgb(p4, (x_l + 1, y_al), (x_r - 1, y_al), (210, 40, 40), thickness=1, dash_px=4)
            cv2.putText(p4, f"{alarm_threshold:.2f}", (x_r + 2, y_al + 3), cv2.FONT_HERSHEY_SIMPLEX, 0.30, (200, 35, 35), 1, cv2.LINE_AA)
            phi_pts = [_pt_phi(i, v) for i, v in enumerate(phi_stress_series)]
            for a, b in zip(phi_pts, phi_pts[1:]):
                cv2.line(p4, a, b, (230, 118, 28), 2, cv2.LINE_AA)
            cur_phi_pt = phi_pts[min(step_idx, len(phi_pts) - 1)]
            cv2.circle(p4, cur_phi_pt, 4, (230, 118, 28), -1, cv2.LINE_AA)

        cur_pt = pts_xy[min(step_idx, len(pts_xy) - 1)]
        cv2.line(p4, (cur_pt[0], y_t + 1), (cur_pt[0], y_b - 1), (220, 45, 45), 1, cv2.LINE_AA)
        cv2.circle(p4, cur_pt, 5, (35, 110, 185), -1, cv2.LINE_AA)

        cv2.putText(p4, f"{vmax_s:+.2f}", (2, y_t + 9), cv2.FONT_HERSHEY_SIMPLEX, 0.30, (35, 110, 185), 1, cv2.LINE_AA)
        cv2.putText(p4, f"{vmin_s:+.2f}", (2, y_b), cv2.FONT_HERSHEY_SIMPLEX, 0.30, (35, 110, 185), 1, cv2.LINE_AA)

    cv2.putText(p4, "Blue: Growth (/h) | Orange: Phi_stress | Red Dash: Alarm", (8, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.32, (55, 55, 55), 1, cv2.LINE_AA)
    cv2.putText(p4, "Time Progression (Dashed = Night/Data Gap)", (x_l + 18, ph - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.32, (70, 70, 70), 1, cv2.LINE_AA)

    def _hdr(img: np.ndarray, text: str) -> np.ndarray:
        bar = np.full((24, img.shape[1], 3), 30, dtype=np.uint8)
        cv2.putText(bar, text, (8, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (245, 245, 245), 1, cv2.LINE_AA)
        return np.vstack([bar, img])

    cur_h = hours_series[min(step_idx, len(hours_series) - 1)] if hours_series else 0.0
    tl = _hdr(p1, f"1. M01 ROI & Green | Step {step_idx + 1}/{total_steps} (t={cur_h:.1f}h)")
    tr = _hdr(p2, f"2. M02 Flow ({engine_label}) | Rel={m03.reliable_pixel_ratio * 100:.1f}%")
    bl = _hdr(p3, f"3. M03 4D Divergence | Green={green_ratio * 100:.1f}%")
    br = _hdr(p4, f"4. Growth & Stress | div={m03.mean_growth_rate:+.4f}/h | Phi={cur_phi:+.2f}")

    top_row = np.hstack([tl, tr])
    bot_row = np.hstack([bl, br])
    return np.vstack([top_row, bot_row])


class DesktopAnalysisSession(ExperimentReporterBase):
    """M04 / F05 Etkileşimli PC GUI Oturum Denetleyicisi: Önbellekli <=200ms gezinme, CLI SHA-256 eşliği ve Fail-Safe."""

    def __init__(self, error_log_dir: Path | None = None) -> None:
        self.error_log_dir = Path(error_log_dir) if error_log_dir is not None else Path("outputs/week8_ablation_gui")
        self.report: MVPSequenceReport | None = None
        self.cached_frames_rgb: list[np.ndarray] = []
        self.step_metrics_list: list[dict[str, Any]] = []
        self.skipped_steps_summary: list[dict[str, Any]] = []
        self.stress_summary: dict[str, Any] = {}
        self.last_error_dump: GUIErrorDumpRecord | None = None
        self.current_metadata: dict[str, Any] = {}

    def _record_error_dump(
        self,
        error_code: str,
        user_message: str,
        target_path: Path | str,
        details: dict[str, Any] | None = None,
    ) -> GUIErrorDumpRecord:
        self.error_log_dir.mkdir(parents=True, exist_ok=True)
        dump_path = self.error_log_dir / "error_dump.json"
        rec = GUIErrorDumpRecord(
            timestamp_utc=datetime.now(timezone.utc).isoformat(),
            error_code=error_code,
            user_message=user_message,
            target_path=str(target_path),
            details=details or {},
            dump_file_path=str(dump_path),
        )
        dump_path.write_text(json.dumps(asdict(rec), indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        self.last_error_dump = rec
        return rec

    def load_and_run_sequence(
        self,
        plant_dir: Path,
        dataset_name: str = "auto",
        modality: Literal["RGB", "RGB-D", "NIR", "auto"] = "auto",
        expected_period_hours: float | None = None,
        flow_method: Literal["tvl1", "farneback", "r03_dis"] = "tvl1",
        seed: int = 42,
        max_cached_steps: int = 24,
        control_plant_dir: Path | None = None,
        render_cache: bool = True,
    ) -> dict[str, Any]:
        """Seçilen bitki klasörünü M01->M02->M03 ile analiz eder, 4 panelli kareleri önbellekler; hata durumunda çökmez."""
        pdir = Path(plant_dir)
        self.cached_frames_rgb = []
        self.step_metrics_list = []
        self.skipped_steps_summary = []
        self.stress_summary = {}
        self.report = None
        self.last_error_dump = None

        if not pdir.exists() or not pdir.is_dir() or not (pdir / "timestamps.csv").exists():
            rec = self._record_error_dump(
                error_code="ERR_INVALID_DIRECTORY",
                user_message=f"Geçersiz bitki klasörü seçildi (timestamps.csv bulunamadı): {pdir}",
                target_path=pdir,
                details={"exists": pdir.exists(), "is_dir": pdir.is_dir()},
            )
            return {"ok": False, "error": asdict(rec)}

        try:
            resolved_ds, resolved_mod, resolved_dt, m01_cfg_profile, max_dim, profile_label = _resolve_sequence_profile(
                pdir, dataset_name=dataset_name, modality=modality, expected_period_hours=expected_period_hours
            )

            # CLI ile birebir aynı rapor nesnesini üret (F05 SHA-256 eşliği: tüm 3 motor & 4 veri grubu)
            mvp_rep = run_plant_mvp_sequence(
                pdir,
                dataset_name=resolved_ds,
                modality=resolved_mod,
                expected_period_hours=resolved_dt,
                flow_method=flow_method,
                seed=seed,
                m01_config=m01_cfg_profile,
                max_input_dim=max_dim,
            )
            self.report = mvp_rep

            ctrl_rep: MVPSequenceReport | None = None
            if control_plant_dir is not None and (Path(control_plant_dir) / "timestamps.csv").exists():
                c_ds, c_mod, c_dt, c_cfg, c_maxd, _ = _resolve_sequence_profile(
                    Path(control_plant_dir), dataset_name=dataset_name, modality=modality, expected_period_hours=expected_period_hours
                )
                ctrl_rep = run_plant_mvp_sequence(
                    Path(control_plant_dir),
                    dataset_name=c_ds,
                    modality=c_mod,
                    expected_period_hours=c_dt,
                    flow_method=flow_method,
                    seed=seed,
                    m01_config=c_cfg,
                    max_input_dim=c_maxd,
                )

            self.stress_summary = compute_dual_mode_stress_series(mvp_rep, control_report=ctrl_rep)
            self.skipped_steps_summary = [
                {
                    "frame_id_t": sk.frame_id_t,
                    "frame_id_t1": sk.frame_id_t1,
                    "timestamp_t_hours": round(float(sk.timestamp_t_hours), 3),
                    "timestamp_t1_hours": round(float(sk.timestamp_t1_hours), 3),
                    "dt_hours": round(float(sk.timestamp_t1_hours - sk.timestamp_t_hours), 3),
                    "error_code": sk.error_code,
                    "reason": sk.reason,
                }
                for sk in mvp_rep.skipped_steps
            ]

            # Etkileşimli <=200ms kare gezinmesi için adımları önbellekle (CLI yolunda render_cache=False atlanabilir)
            if render_cache:
                loader = PlantSequenceLoader(pdir, dataset_name=resolved_ds, expected_period_hours=resolved_dt, modality=resolved_mod)
                m01_cfg_cache = m01_cfg_profile or M01Config(
                    enable_alignment=True,
                    depth_border_erosion_px=3,
                    anchor_relative_depth=False,
                    pre_flow_roi_isolation=True,
                )
                m01_run = run_m01_timeseries(loader, M01Preprocessor(m01_cfg_cache), max_input_dim=max_dim)
                if flow_method == "farneback":
                    base_eng: Any = FarnebackEngine(with_confidence=True)
                elif flow_method == "r03_dis":
                    base_eng = R03DisOpticalFlowEngine(with_confidence=True)
                else:
                    base_eng = TVL1Engine(with_confidence=True)
                adapter = SceneFlow4DM02Adapter(base_engine=base_eng, max_flow_dim=384)
                analyzer = MVP4DKinematicsAnalyzer(smooth_sigma=2.0)

                valid_items = m01_run.valid_outputs[: max(1, int(max_cached_steps))]
                cached_triples: list[tuple[Any, M01Output, M02Output, M03Output, float, list[np.ndarray]]] = []
                div_series: list[float] = []
                hrs_series: list[float] = []

                for pair, o1 in valid_items:
                    o2 = adapter.compute_flow(o1)
                    o3 = analyzer.analyze(o1, o2)
                    gr = compute_polygonal_green_boundary_flux(
                        o2.displacement_px, o1.mask_t, confidence_map=o2.confidence_map, dt_hours=o1.dt_hours
                    )
                    cached_triples.append((pair, o1, o2, o3, gr.agreement_ratio, gr.contour_xy_list))
                    div_series.append(float(o3.mean_growth_rate))
                    hrs_series.append(float(pair.timestamp_t1_hours))

                total = len(cached_triples)
                phi_slice = self.stress_summary["phi_stress"][:total]
                s01_slice = self.stress_summary["stress_score_01"][:total]
                al_slice = self.stress_summary["is_alarm"][:total]
                gap_slice = [s.had_preceding_night_gap for s in mvp_rep.steps[:total]]

                for idx, (pair, o1, o2, o3, gr_ratio, gr_polys) in enumerate(cached_triples):
                    dash_rgb = _render_dashboard_panel_rgb(
                        o1,
                        o2,
                        o3,
                        idx,
                        total,
                        div_series,
                        hrs_series,
                        flow_method,
                        gr_ratio,
                        green_contours=gr_polys,
                        phi_stress_series=phi_slice if len(phi_slice) == total else None,
                        gap_flags=gap_slice if len(gap_slice) == total else None,
                        profile_label=profile_label,
                    )
                    self.cached_frames_rgb.append(dash_rgb)
                    self.step_metrics_list.append(
                        {
                            "step_index": idx,
                            "frame_id_t": pair.frame_id_t,
                            "frame_id_t1": pair.frame_id_t1,
                            "timestamp_t1_hours": round(float(pair.timestamp_t1_hours), 3),
                            "dt_hours": round(float(o1.dt_hours), 3),
                            "mean_growth_rate_per_h": round(float(o3.mean_growth_rate), 6),
                            "reliable_pixel_ratio": round(float(o3.reliable_pixel_ratio), 4),
                            "green_agreement_ratio": round(float(gr_ratio), 5),
                            "phi_stress": float(phi_slice[idx]) if idx < len(phi_slice) else 0.0,
                            "stress_score_01": float(s01_slice[idx]) if idx < len(s01_slice) else 0.0,
                            "is_stress_alarm": bool(al_slice[idx]) if idx < len(al_slice) else False,
                            "warnings": list(o3.warnings),
                        }
                    )

            payload = self.build_canonical_metrics_payload()
            _assert_no_nan_inf(payload)
            self.current_metadata = {
                "plant_dir": str(pdir),
                "dataset_name": resolved_ds,
                "modality": resolved_mod,
                "profile_label": profile_label,
                "flow_method": flow_method,
                "engine_name": mvp_rep.engine_name,
                "seed": seed,
                "valid_steps": len(mvp_rep.steps),
                "skipped_steps": len(mvp_rep.skipped_steps),
                "cached_frames": len(self.cached_frames_rgb),
                "mean_green_agreement_ratio": mvp_rep.mean_green_agreement_ratio,
                "mean_div_4d_per_h": mvp_rep.mean_div_4d_per_h,
                "mean_isophase_24h_div_per_h": mvp_rep.mean_isophase_24h_div_per_h,
                "peak_phi_stress": self.stress_summary.get("peak_phi_stress", 0.0),
                "first_sustained_alarm_hour": self.stress_summary.get("first_sustained_alarm_hour"),
                "stress_calibration_source": self.stress_summary.get("calibration_source", "none"),
            }
            return {"ok": True, "metadata": self.current_metadata}
        except (PlantKinematicsError, CorruptInputError, InvalidFrameError, ValueError, OSError) as exc:
            err_code = getattr(exc, "code", "ERR_GUI_ANALYSIS_FAILED")
            rec = self._record_error_dump(
                error_code=str(err_code),
                user_message=f"Analiz sırasında geçersiz veya bozuk veri tespit edildi: {exc}",
                target_path=pdir,
                details={"exception_type": type(exc).__name__, "message": str(exc)},
            )
            return {"ok": False, "error": asdict(rec)}

    def get_frame_view(self, step_idx: int) -> tuple[np.ndarray, dict[str, Any], float]:
        """F05: Önbellekteki 4 panelli kare görüntüsünü ve geçiş tepki süresini (ms <= 200 ms) döndürür."""
        t0 = time.perf_counter()
        if not self.cached_frames_rgb:
            raise InvalidFrameError("Henüz yüklü kare önbelleği yok; önce load_and_run_sequence çağrılmalı.")
        idx = int(np.clip(step_idx, 0, len(self.cached_frames_rgb) - 1))
        frame_rgb = self.cached_frames_rgb[idx]
        metrics = self.step_metrics_list[idx]
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return frame_rgb, metrics, round(float(elapsed_ms), 4)

    def build_canonical_metrics_payload(self) -> dict[str, Any]:
        """CLI ve PC GUI'nin bit-bit aynı SHA-256 çıktısı üretmesi için kanonik deney raporu sözlüğü."""
        if self.report is None:
            raise InvalidFrameError("Raporlanacak aktif oturum yok.")
        rep = self.report
        ts_rows = [
            {
                "plant_id": s.plant_id,
                "frame_id_t": s.frame_id_t,
                "frame_id_t1": s.frame_id_t1,
                "timestamp_t_hours": s.timestamp_t_hours,
                "timestamp_t1_hours": s.timestamp_t1_hours,
                "dt_hours": s.dt_hours,
                "div_2d_mean_per_h": s.div_2d_mean_per_h,
                "div_4d_true_mean_per_h": s.div_4d_true_mean_per_h,
                "curl_abs_mean_per_h": s.curl_abs_mean_per_h,
                "green_agreement_ratio": s.green_agreement_ratio,
                "reliable_pixel_ratio": s.reliable_pixel_ratio,
            }
            for s in rep.steps
        ]
        return {
            "dataset_name": rep.dataset_name,
            "plant_id": rep.plant_id,
            "modality": rep.modality,
            "engine_name": rep.engine_name,
            "seed": rep.seed,
            "reference_z0_mm": rep.reference_z0_mm,
            "num_valid_steps": len(rep.steps),
            "num_skipped_steps": len(rep.skipped_steps),
            "mean_div_2d_per_h": rep.mean_div_2d_per_h,
            "mean_div_4d_per_h": rep.mean_div_4d_per_h,
            "mean_isophase_24h_div_per_h": rep.mean_isophase_24h_div_per_h,
            "mean_green_agreement_ratio": rep.mean_green_agreement_ratio,
            "passed_green_95pct_gate": rep.passed_green_95pct_gate,
            "timeseries_rows": ts_rows,
        }

    def export_report(self, metrics: dict[str, Any], output_dir: Path) -> Path:
        """ExperimentReporterBase somut uygulaması: NaN/Inf kontrolüyle deterministik JSON/CSV yazar."""
        try:
            _assert_no_nan_inf(metrics)
        except CorruptInputError as exc:
            self._record_error_dump(
                error_code="ERR_CORRUPT_INPUT",
                user_message=f"Rapor dışa aktarımında NaN/Inf metrik engellendi: {exc}",
                target_path=output_dir,
                details={"message": str(exc)},
            )
            raise
        reporter = DeterministicMVPReporter(report_filename="session_summary_report.json")
        return reporter.export_report(metrics, Path(output_dir))

    def export_current_session(self, output_dir: Path) -> Path:
        return self.export_report(self.build_canonical_metrics_payload(), output_dir)


def verify_cli_gui_sha256_parity(
    plant_dir: Path,
    work_dir: Path,
    modality: Literal["RGB", "RGB-D", "NIR", "auto"] = "auto",
    expected_period_hours: float | None = None,
    flow_method: Literal["tvl1", "farneback", "r03_dis"] = "tvl1",
    seed: int = 42,
    control_plant_dir: Path | None = None,
) -> dict[str, Any]:
    """F05 Danışman Kontrolü: CLI ve PC GUI oturum çıktılarının bit-bit (%100 SHA-256) eşliğini ve <=200ms geçişi kanıtlar."""
    work_dir = Path(work_dir)
    cli_dir = work_dir / "cli_export"
    gui_dir = work_dir / "gui_export"

    # 1) CLI yolu (salt CLI: görsel GUI önbelleği çizmeden doğrudan run_plant_mvp_sequence + DeterministicMVPReporter)
    sess_cli = DesktopAnalysisSession(error_log_dir=work_dir)
    res_cli = sess_cli.load_and_run_sequence(
        plant_dir,
        modality=modality,
        expected_period_hours=expected_period_hours,
        flow_method=flow_method,
        seed=seed,
        control_plant_dir=control_plant_dir,
        render_cache=False,
    )
    if not res_cli["ok"]:
        raise RuntimeError(f"CLI parity koşusu başarısız: {res_cli['error']}")
    cli_json = sess_cli.export_current_session(cli_dir)
    cli_csv = cli_dir / "mvp_timeseries_metrics.csv"

    # 2) PC GUI oturumu yolu (aynı seed ve girdiyle bağımsız ikinci çalışma + tüm kare geçiş süresi ölçümü)
    sess_gui = DesktopAnalysisSession(error_log_dir=work_dir)
    res_gui = sess_gui.load_and_run_sequence(
        plant_dir,
        modality=modality,
        expected_period_hours=expected_period_hours,
        flow_method=flow_method,
        seed=seed,
        control_plant_dir=control_plant_dir,
    )
    if not res_gui["ok"]:
        raise RuntimeError(f"GUI parity koşusu başarısız: {res_gui['error']}")
    gui_json = sess_gui.export_current_session(gui_dir)
    gui_csv = gui_dir / "mvp_timeseries_metrics.csv"

    # Kare geçiş tepki süreleri (<= 200 ms F05)
    n_frames = len(sess_gui.cached_frames_rgb)
    switch_ms: list[float] = []
    for idx in list(range(n_frames)) + list(reversed(range(n_frames))):
        _, _, ms = sess_gui.get_frame_view(idx)
        switch_ms.append(ms)

    preview_path = work_dir / "week8_pc_gui_dashboard_preview.png"
    if n_frames > 0:
        mid_frame, _, _ = sess_gui.get_frame_view(n_frames // 2)
        safe_imwrite(preview_path, cv2.cvtColor(mid_frame, cv2.COLOR_RGB2BGR))

    h_cli_json = compute_file_sha256(cli_json)
    h_gui_json = compute_file_sha256(gui_json)
    h_cli_csv = compute_file_sha256(cli_csv) if cli_csv.exists() else ""
    h_gui_csv = compute_file_sha256(gui_csv) if gui_csv.exists() else ""

    p95_ms = float(np.percentile(switch_ms, 95)) if switch_ms else 0.0
    max_ms = float(np.max(switch_ms)) if switch_ms else 0.0
    return {
        "plant_dir": str(plant_dir),
        "flow_method": flow_method,
        "seed": seed,
        "cached_frames_count": n_frames,
        "cli_json_sha256": h_cli_json,
        "gui_json_sha256": h_gui_json,
        "cli_csv_sha256": h_cli_csv,
        "gui_csv_sha256": h_gui_csv,
        "sha256_100pct_identical": bool(h_cli_json == h_gui_json and h_cli_csv == h_gui_csv),
        "frame_switch_mean_ms": round(float(np.mean(switch_ms)), 4) if switch_ms else 0.0,
        "frame_switch_p95_ms": round(p95_ms, 4),
        "frame_switch_max_ms": round(max_ms, 4),
        "passed_f05_le_200ms": bool(p95_ms <= 200.0 and max_ms <= 200.0),
        "preview_png": str(preview_path),
    }


def launch_tkinter_desktop_gui(
    default_plant_dir: Path | None = None,
    default_control_dir: Path | None = None,
) -> int:
    """Yerleşik Tkinter Masaüstü Bitki Kinematik Analiz Uygulamasını (Hafta 9 Giydirilmiş v2) başlatır."""
    from verification.week9_pc_gui_and_acceptance import launch_dressed_tkinter_pc_gui_v2

    return launch_dressed_tkinter_pc_gui_v2(
        default_plant_dir=default_plant_dir,
        default_control_dir=default_control_dir,
    )
