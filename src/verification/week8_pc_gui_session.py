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
import csv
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
from m01.schema import PlantSequenceLoader, parse_timestamp_to_hours, safe_imwrite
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


def _infer_median_period_from_timestamps_csv(pdir: Path, fallback: float = 0.25) -> float:
    """Harici RGB klasörlerinde timestamps.csv üzerinden medyan çekim periyodunu (saat) otomatik çıkarır."""
    csv_path = pdir / "timestamps.csv"
    if not csv_path.exists():
        return float(fallback)
    try:
        hours: list[float] = []
        ref_dt: datetime | None = None
        with csv_path.open("r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames:
                return float(fallback)
            for row in reader:
                raw_h = str(row.get("elapsed_hours", "") or "").strip()
                raw_iso = str(row.get("timestamp_iso", "") or "").strip()
                if raw_h:
                    val, _ = parse_timestamp_to_hours(raw_h)
                elif raw_iso:
                    val, ref_dt = parse_timestamp_to_hours(raw_iso, ref_dt)
                else:
                    continue
                if np.isfinite(val):
                    hours.append(float(val))
        if len(hours) < 2:
            return float(fallback)
        hours.sort()
        diffs = np.diff(np.asarray(hours, dtype=np.float64))
        diffs = diffs[diffs > 1e-6]
        if diffs.size == 0:
            return float(fallback)
        if diffs.size >= 2:
            p25 = float(np.percentile(diffs, 25.0))
            normal = diffs[diffs <= max(3.0 * p25, p25 + 1e-6)]
            if normal.size > 0:
                diffs = normal
        return round(float(np.median(diffs)), 4)
    except Exception:
        return float(fallback)


def _resolve_sequence_profile(
    pdir: Path,
    dataset_name: str = "auto",
    modality: Literal["RGB", "RGB-D", "NIR", "auto"] = "auto",
    expected_period_hours: float | None = None,
) -> tuple[str, Literal["RGB", "RGB-D", "NIR"], float, M01Config | None, int | None, str]:
    """4 uluslararası benchmark grubu ve harici RGB dizileri için otomatik M01 profilini çözer."""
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
        elif "aberystwyth" in p_low:
            resolved_dt = 0.25
        else:
            resolved_dt = _infer_median_period_from_timestamps_csv(pdir, fallback=0.25)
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
    elif ("external" in p_low or "quinoa" in p_low) and resolved_mod == "RGB":
        profile_label = f"Harici RGB (Otomatik Δt={resolved_dt:g}sa)"
        m01_cfg = M01Config(
            enable_alignment=True,
            min_plant_area_ratio=0.0004,
            max_period_multiplier=2.5,
            pre_flow_roi_isolation=True,
        )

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

    daily_ctrl_mode = bool(has_control and is_daily_nyquist)
    dt_scale = min(1.0, 4.0 / max(med_dt, 0.25)) if daily_ctrl_mode else 1.0
    test_g_smooth = [
        0.5 * (float(steps[max(0, i - 1)].rolling_24h_div_4d_per_h) + float(steps[i].rolling_24h_div_4d_per_h))
        for i in range(len(steps))
    ]
    ctrl_g_smooth = [
        0.5 * (float(ctrl_steps[max(0, j - 1)].rolling_24h_div_4d_per_h) + float(ctrl_steps[j].rolling_24h_div_4d_per_h))
        for j in range(len(ctrl_steps))
    ]

    phi_list: list[float] = []
    for idx_s, (st, sag_val) in enumerate(zip(steps, sag_series)):
        if has_control:
            t_h = float(st.timestamp_t1_hours)
            if daily_ctrl_mode:
                win_pairs = [
                    (idx_c, cs)
                    for idx_c, cs in enumerate(ctrl_steps)
                    if (t_h - 3.0 * med_dt) <= float(cs.timestamp_t1_hours) <= (t_h + 1.5 * med_dt)
                ]
                if len(win_pairs) < 3:
                    win_pairs = list(enumerate(ctrl_steps))
                w_st = [p[1] for p in win_pairs]
                w_sg = [ctrl_sag[p[0]] for p in win_pairs]
                gm, gs = _mu_sd([ctrl_g_smooth[p[0]] for p in win_pairs], eps_floor=0.0022 * dt_scale)
                cm, cs_v = _mu_sd([x.circadian_amplitude_per_h for x in w_st], eps_floor=0.0020 * dt_scale)
                dm, ds = _mu_sd(w_sg, eps_floor=2.5e-4 * dt_scale)
                rm, rs = _mu_sd([x.curl_abs_mean_per_h for x in w_st], eps_floor=0.0020 * dt_scale)
                g_cur = test_g_smooth[idx_s]
            else:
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
                g_cur = float(st.rolling_24h_div_4d_per_h)
        else:
            gm, gs, cm, cs_v, dm, ds, rm, rs = g_mu, g_sd, c_mu, c_sd, d_mu, d_sd, r_mu, r_sd
            g_cur = float(st.rolling_24h_div_4d_per_h)

        z_g_drop = max(0.0, -(g_cur - gm) / gs)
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


def compute_ngb_sideview_growth_stress(
    plant_dir: Path,
    control_dir: Path,
    steps: list[Any],
    alarm_threshold: float = 1.65,
    slow_ratio: float = 0.15,
) -> dict[str, Any]:
    """NGB yan-görünüm mısır: günlük piksel alan büyümesi (Sinan Kabak `m03.stres` kuralı) tabanlı stres bileşeni.

    Yan görünümde ince yaprak şeritleri 24 saatte ~10–37 px kaydığı için optik akış güveni fiziksel olarak düşüktür
    (WARN_LOW_CONFIDENCE). Bu yüzden mısırda erken stres, susuz bitkinin günlük piksel büyümesinin eşzamanlı
    sulanan kontrolün (1 - slow_ratio) katının altına düşmesiyle ölçülür. Oran = 1 - slow_ratio iken
    Phi = alarm_threshold olacak şekilde ölçeklenir; böylece "2 adım üst üste" kalıcı alarm kuralı
    `stres_alarmi(esik=0.15, ust_uste=2)` ile birebir aynı günü verir.
    """
    from m01.drought_pipeline import segment_ngb_maize_roi

    def _area_series(pdir: Path) -> dict[str, tuple[float, float]]:
        ldr = PlantSequenceLoader(pdir, dataset_name="maize_sideview_real", expected_period_hours=24.0, modality="RGB")
        out: dict[str, tuple[float, float]] = {}
        for rec in ldr.records:
            rgb, _, gt = ldr._read_single(rec)
            if gt is not None and np.any(gt > 0):
                m = gt > 0
            else:
                m = segment_ngb_maize_roi(rgb, color_order="RGB")[0] > 0
            out[rec.frame_id] = (float(rec.elapsed_hours), float(np.count_nonzero(m)))
        return out

    dr = _area_series(Path(plant_dir))
    ct = _area_series(Path(control_dir))
    ct_sorted = sorted(ct.values())
    ct_h = np.array([v[0] for v in ct_sorted], dtype=np.float64)
    ct_a = np.array([v[1] for v in ct_sorted], dtype=np.float64)

    phi: list[float] = []
    ratios: list[float | None] = []
    cap = 4.0 * float(alarm_threshold)
    for st in steps:
        r0, r1 = dr.get(st.frame_id_t), dr.get(st.frame_id_t1)
        if r0 is None or r1 is None or ct_h.size < 2:
            phi.append(0.0)
            ratios.append(None)
            continue
        dt_days = max((r1[0] - r0[0]) / 24.0, 1e-3)
        g_dr = (r1[1] - r0[1]) / dt_days
        g_ct = (float(np.interp(r1[0], ct_h, ct_a)) - float(np.interp(r0[0], ct_h, ct_a))) / dt_days
        if g_ct <= 0.0:
            # Kontrol o aralıkta büyümemişse karşılaştırılamaz (stres_alarmi ile aynı kural)
            phi.append(0.0)
            ratios.append(None)
            continue
        ratio = g_dr / g_ct
        val = max(0.0, 1.0 - ratio) / max(slow_ratio, 1e-6) * float(alarm_threshold)
        phi.append(round(float(min(val, cap)), 4))
        ratios.append(round(float(ratio), 4))
    return {"phi_sideview": phi, "growth_ratio_vs_control": ratios, "slow_ratio": slow_ratio}


def _merge_sideview_stress(stress: dict[str, Any], side: dict[str, Any], steps: list[Any]) -> dict[str, Any]:
    """Kinematik Phi_stres ile NGB alan-büyüme bileşenini adım bazında max() ile birleştirir."""
    thr = float(stress.get("alarm_threshold", 1.65))
    kin = list(stress.get("phi_stress", []))
    sv = list(side.get("phi_sideview", []))
    if not kin or len(kin) != len(sv):
        return stress
    phi = [round(float(max(a, b)), 4) for a, b in zip(kin, sv)]
    is_al = [bool(v >= thr) for v in phi]
    req = 2 if len(steps) >= 4 else 1
    run, first = 0, None
    for st, flag in zip(steps, is_al):
        run = run + 1 if flag else 0
        if run >= req and first is None:
            first = round(float(st.timestamp_t1_hours), 3)
    out = dict(stress)
    out.update(
        {
            "phi_stress": phi,
            "phi_stress_kinematic": kin,
            "phi_stress_ngb_sideview": sv,
            "ngb_growth_ratio_vs_control": side.get("growth_ratio_vs_control", []),
            "stress_score_01": [round(float(np.clip(v / (2.0 * thr), 0.0, 1.0)), 4) for v in phi],
            "is_alarm": is_al,
            "peak_phi_stress": round(float(max(phi)), 4),
            "first_sustained_alarm_hour": first,
            "calibration_source": f"{stress.get('calibration_source', 'none')}+ngb_sideview_area",
        }
    )
    return out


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


_UI_FONT_CACHE: dict[tuple[int, bool], Any] = {}


def _get_ui_font(size: int, bold: bool = False) -> Any:
    """Windows Segoe UI yazı tipini önbellekler; PIL/font yoksa None döndürür."""
    key = (int(size), bool(bold))
    if key in _UI_FONT_CACHE:
        return _UI_FONT_CACHE[key]
    font_obj: Any = None
    try:
        from PIL import ImageFont

        candidates = (
            [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
            if bold
            else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
        )
        for fp in candidates:
            if Path(fp).exists():
                font_obj = ImageFont.truetype(fp, size=size)
                break
    except Exception:
        font_obj = None
    _UI_FONT_CACHE[key] = font_obj
    return font_obj


def _to_ascii_fallback(text: str) -> str:
    trans = str.maketrans("çÇğĞıİöÖşŞüÜΦ·", "cCgGiIoOsSuUF-")
    return text.translate(trans)


def _draw_clean_text_rgb(
    canvas_rgb: np.ndarray,
    items: list[tuple[int, int, str, int, bool, tuple[int, int, int], str]],
) -> np.ndarray:
    """Türkçe karakter destekli anti-aliased Segoe UI metin çizer; PIL/font yoksa cv2 yedeğine düşer.

    items elemanları: (x, y, text, size_px, bold, rgb_color, anchor) — anchor: 'lt' | 'rt' | 'mt' | 'lm'
    """
    if not items:
        return canvas_rgb
    test_font = _get_ui_font(12, bold=False)
    if test_font is not None:
        from PIL import Image, ImageDraw

        pil_im = Image.fromarray(canvas_rgb)
        draw = ImageDraw.Draw(pil_im)
        for x, y, text, sz, is_bold, col, anchor in items:
            fnt = _get_ui_font(sz, bold=is_bold) or test_font
            try:
                draw.text((x, y), text, font=fnt, fill=col, anchor=anchor)
            except Exception:
                draw.text((x, y), text, font=fnt, fill=col)
        return np.asarray(pil_im, dtype=np.uint8)

    out = canvas_rgb.copy()
    for x, y, text, sz, is_bold, col, anchor in items:
        scale = max(0.30, float(sz) / 29.0)
        thick = 2 if is_bold and sz >= 13 else 1
        asc = _to_ascii_fallback(text)
        (tw, th), _ = cv2.getTextSize(asc, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)
        dx = x - tw if anchor.startswith("r") else (x - tw // 2 if anchor.startswith("m") else x)
        dy = y + th // 2 if anchor.endswith("m") else y + th
        cv2.putText(out, asc, (int(dx), int(dy)), cv2.FONT_HERSHEY_SIMPLEX, scale, col, thick, cv2.LINE_AA)
    return out


def _letterbox_rgb(
    img_rgb: np.ndarray,
    target_w: int,
    target_h: int,
    bg_color: tuple[int, int, int] = (241, 245, 249),
    pad_px: int = 4,
) -> tuple[np.ndarray, float, int, int]:
    """Görüntüyü en-boy oranını bozmadan (stretching olmadan) yumuşak açık zemin ortasına yerleştirir."""
    h0, w0 = img_rgb.shape[:2]
    avail_w = max(16, int(target_w) - 2 * pad_px)
    avail_h = max(16, int(target_h) - 2 * pad_px)
    scale = min(float(avail_w) / float(max(w0, 1)), float(avail_h) / float(max(h0, 1)))
    nw = max(1, int(round(w0 * scale)))
    nh = max(1, int(round(h0 * scale)))
    interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
    resized = cv2.resize(img_rgb, (nw, nh), interpolation=interp)

    canvas = np.empty((target_h, target_w, 3), dtype=np.uint8)
    canvas[:, :] = bg_color
    ox = (target_w - nw) // 2
    oy = (target_h - nh) // 2
    canvas[oy : oy + nh, ox : ox + nw] = resized
    cv2.rectangle(canvas, (max(0, ox - 1), max(0, oy - 1)), (min(target_w - 1, ox + nw), min(target_h - 1, oy + nh)), (226, 232, 240), 1)
    return canvas, scale, ox, oy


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
    panel_hw: tuple[int, int] = (236, 360),
    green_contours: list[np.ndarray] | None = None,
    phi_stress_series: list[float] | None = None,
    gap_flags: list[bool] | None = None,
    alarm_threshold: float = 1.65,
    profile_label: str = "",
    raw_img_t: np.ndarray | None = None,
) -> np.ndarray:
    """Tek bir zaman adımı için gerçek yaprak fotoğraflı minimalist 2x2 gösterge tuvali (RGB uint8) üretir."""
    ph, pw = panel_hw
    if raw_img_t is not None and raw_img_t.size > 0:
        src_u8 = np.clip(raw_img_t, 0, 255).astype(np.uint8)
    else:
        src_u8 = np.clip(m01.norm_img_t * 255.0, 0, 255).astype(np.uint8)
    real_rgb = cv2.cvtColor(src_u8, cv2.COLOR_GRAY2RGB) if src_u8.ndim == 2 else src_u8.copy()

    h0, w0 = m01.mask_t.shape[:2]
    if real_rgb.shape[:2] != (h0, w0):
        real_rgb = cv2.resize(real_rgb, (w0, h0), interpolation=cv2.INTER_AREA)

    leaf_mask = m01.mask_t > 0
    soft_bg = np.array([241, 245, 249], dtype=np.float32)

    # Panel 1 (Sol Üst): %100 doğal, boyasız gerçek kamera fotoğrafı (gerçek en-boy oranıyla)
    p1, _, _, _ = _letterbox_rgb(real_rgb, pw, ph)
    p1_texts: list[tuple[int, int, str, int, bool, tuple[int, int, int], str]] = []

    # Panel 2 (Sağ Üst): Gerçek fotoğraf üzerinde ince ROI/Green sınırı ve temiz hareket okları
    muted_real = np.where(
        leaf_mask[..., None],
        real_rgb,
        (0.75 * real_rgb.astype(np.float32) + 0.25 * soft_bg).astype(np.uint8),
    )
    p2, sc2, ox2, oy2 = _letterbox_rgb(muted_real, pw, ph)
    cnts, _ = cv2.findContours(leaf_mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in cnts:
        pts_c = c.reshape(-1, 2).astype(np.float64)
        pts_d = np.column_stack([ox2 + pts_c[:, 0] * sc2, oy2 + pts_c[:, 1] * sc2]).astype(np.int32)
        if len(pts_d) >= 3:
            cv2.polylines(p2, [pts_d.reshape(-1, 1, 2)], True, (22, 163, 74), 1, cv2.LINE_AA)
    if green_contours:
        for poly in green_contours:
            pts_g = np.column_stack([ox2 + poly[:, 0] * sc2, oy2 + poly[:, 1] * sc2]).astype(np.int32)
            if len(pts_g) >= 3:
                cv2.polylines(p2, [pts_g.reshape(-1, 1, 2)], True, (14, 165, 233), 1, cv2.LINE_AA)

    stride = max(10, min(h0, w0) // 13)
    flow = m02.displacement_px
    for yy in range(stride // 2, h0, stride):
        for xx in range(stride // 2, w0, stride):
            if not leaf_mask[yy, xx]:
                continue
            dx, dy = float(flow[yy, xx, 0]), float(flow[yy, xx, 1])
            mag = float(np.hypot(dx, dy))
            if mag < 1e-3:
                continue
            x0_d = int(round(ox2 + xx * sc2))
            y0_d = int(round(oy2 + yy * sc2))
            gain = min(5.5, max(2.2, 7.0 / max(mag, 0.4)))
            x1_d = int(round(x0_d + dx * sc2 * gain))
            y1_d = int(round(y0_d + dy * sc2 * gain))
            cv2.arrowedLine(p2, (x0_d, y0_d), (x1_d, y1_d), (15, 23, 42), 2, cv2.LINE_AA, tipLength=0.35)
            cv2.arrowedLine(p2, (x0_d, y0_d), (x1_d, y1_d), (250, 204, 21), 1, cv2.LINE_AA, tipLength=0.35)

    p2_texts: list[tuple[int, int, str, int, bool, tuple[int, int, int], str]] = []
    if m03.reliable_pixel_ratio < 0.50:
        cv2.rectangle(p2, (pw - 102, ph - 24), (pw - 8, ph - 6), (254, 226, 226), -1)
        cv2.rectangle(p2, (pw - 102, ph - 24), (pw - 8, ph - 6), (220, 38, 38), 1)
        p2_texts.append((pw - 55, ph - 15, "Düşük Güven", 10, True, (185, 28, 28), "mm"))
    if p2_texts:
        p2 = _draw_clean_text_rgb(p2, p2_texts)

    # Panel 3 (Sol Alt): Gerçek yaprak dokusuyla harmanlanmış 4B Diverjans Isı Haritası + Sade Colorbar
    div_vals = m03.divergence_true[leaf_mask]
    vmax = float(max(np.percentile(np.abs(div_vals), 95), 0.02)) if div_vals.size else 0.05
    norm_d = np.clip((m03.divergence_true + vmax) / (2.0 * vmax) * 255.0, 0, 255).astype(np.uint8)
    heat_rgb = cv2.cvtColor(cv2.applyColorMap(norm_d, cv2.COLORMAP_TURBO), cv2.COLOR_BGR2RGB)
    blended_leaf = (0.68 * heat_rgb.astype(np.float32) + 0.32 * real_rgb.astype(np.float32)).astype(np.uint8)
    dim_bg = (0.42 * real_rgb.astype(np.float32) + 0.58 * soft_bg).astype(np.uint8)
    p3_src = np.where(leaf_mask[..., None], blended_leaf, dim_bg)
    cb_w = 50
    p3_main, _, _, _ = _letterbox_rgb(p3_src, pw - cb_w, ph)
    cb_panel = np.full((ph, cb_w, 3), 248, dtype=np.uint8)
    cv2.line(cb_panel, (0, 0), (0, ph - 1), (226, 232, 240), 1)
    bar_top, bar_bot = 18, ph - 18
    bar_h = max(16, bar_bot - bar_top)
    grad_u8 = np.linspace(255, 0, bar_h).astype(np.uint8)[:, None]
    grad_rgb = cv2.cvtColor(cv2.applyColorMap(grad_u8, cv2.COLORMAP_TURBO), cv2.COLOR_BGR2RGB)
    cb_panel[bar_top:bar_bot, 7:16] = grad_rgb
    cv2.rectangle(cb_panel, (7, bar_top), (16, bar_bot), (148, 163, 184), 1)
    cb_panel = _draw_clean_text_rgb(
        cb_panel,
        [
            (20, bar_top + 2, f"+{vmax:.2f}", 9, False, (51, 65, 85), "lm"),
            (20, (bar_top + bar_bot) // 2, "0.00", 9, False, (100, 116, 139), "lm"),
            (20, bar_bot - 2, f"-{vmax:.2f}", 9, False, (51, 65, 85), "lm"),
        ],
    )
    p3 = np.hstack([p3_main, cb_panel])

    # Panel 4 (Sağ Alt): Minimalist Beyaz Büyüme & Stres Zaman Serisi Grafiği
    p4 = np.full((ph, pw, 3), 255, dtype=np.uint8)
    x_l, x_r, y_t, y_b = 42, pw - 36, 16, ph - 34
    cv2.rectangle(p4, (x_l, y_t), (x_r, y_b), (226, 232, 240), 1)
    has_phi = bool(phi_stress_series) and len(phi_stress_series) == len(div_series)
    cur_phi = float(phi_stress_series[min(step_idx, len(phi_stress_series) - 1)]) if has_phi and phi_stress_series else 0.0
    p4_texts: list[tuple[int, int, str, int, bool, tuple[int, int, int], str]] = []

    if div_series:
        vmin_s = min(min(div_series), -0.005)
        vmax_s = max(max(div_series), 0.015)
        span_y = max(vmax_s - vmin_s, 1e-4)
        n_pts = len(div_series)

        def _pt_div(i: int, val: float) -> tuple[int, int]:
            px = x_l + 6 + int(round(i / max(n_pts - 1, 1) * max(x_r - x_l - 12, 1)))
            py = (y_b - 6) - int(round((val - vmin_s) / span_y * max(y_b - y_t - 12, 1)))
            return px, int(np.clip(py, y_t + 2, y_b - 2))

        if gap_flags:
            for idx_g, is_gap in enumerate(gap_flags):
                if is_gap and idx_g > 0:
                    xa, _ = _pt_div(idx_g - 1, 0.0)
                    xb, _ = _pt_div(idx_g, 0.0)
                    cv2.rectangle(p4, (min(xa, xb), y_t + 1), (max(xa, xb), y_b - 1), (241, 245, 249), -1)

        _, y0_line = _pt_div(0, 0.0)
        cv2.line(p4, (x_l + 1, y0_line), (x_r - 1, y0_line), (226, 232, 240), 1)

        pts_xy = [_pt_div(i, v) for i, v in enumerate(div_series)]
        for i in range(1, len(pts_xy)):
            is_gap = bool(gap_flags and i < len(gap_flags) and gap_flags[i])
            if is_gap:
                _draw_dashed_segment_rgb(p4, pts_xy[i - 1], pts_xy[i], (148, 163, 184), thickness=2, dash_px=5)
            else:
                cv2.line(p4, pts_xy[i - 1], pts_xy[i], (37, 99, 235), 2, cv2.LINE_AA)

        if has_phi and phi_stress_series:
            phi_min = min(min(phi_stress_series), -0.5)
            phi_max = max(max(phi_stress_series), alarm_threshold + 0.8)
            phi_span = max(phi_max - phi_min, 1e-4)

            def _pt_phi(i: int, val: float) -> tuple[int, int]:
                px = x_l + 6 + int(round(i / max(n_pts - 1, 1) * max(x_r - x_l - 12, 1)))
                py = (y_b - 6) - int(round((val - phi_min) / phi_span * max(y_b - y_t - 12, 1)))
                return px, int(np.clip(py, y_t + 2, y_b - 2))

            _, y_al = _pt_phi(0, alarm_threshold)
            _draw_dashed_segment_rgb(p4, (x_l + 1, y_al), (x_r - 1, y_al), (220, 38, 38), thickness=1, dash_px=4)
            p4_texts.append((x_r + 4, y_al, f"{alarm_threshold:.2f}", 9, True, (220, 38, 38), "lm"))
            phi_pts = [_pt_phi(i, v) for i, v in enumerate(phi_stress_series)]
            for a, b in zip(phi_pts, phi_pts[1:]):
                cv2.line(p4, a, b, (234, 88, 12), 2, cv2.LINE_AA)
            cur_phi_pt = phi_pts[min(step_idx, len(phi_pts) - 1)]
            cv2.circle(p4, cur_phi_pt, 4, (234, 88, 12), -1, cv2.LINE_AA)

        cur_pt = pts_xy[min(step_idx, len(pts_xy) - 1)]
        cv2.line(p4, (cur_pt[0], y_t + 1), (cur_pt[0], y_b - 1), (203, 213, 225), 1, cv2.LINE_AA)
        cv2.circle(p4, cur_pt, 4, (37, 99, 235), -1, cv2.LINE_AA)

        p4_texts.append((x_l - 4, y_t + 5, f"{vmax_s:+.2f}", 9, False, (37, 99, 235), "rm"))
        p4_texts.append((x_l - 4, y_b - 4, f"{vmin_s:+.2f}", 9, False, (37, 99, 235), "rm"))

    p4_texts.append((pw // 2, ph - 16, "Mavi: Büyüme (/sa)  ·  Turuncu: Stres (Φ)  ·  Kesikli: Eşik", 10, False, (100, 116, 139), "mm"))
    p4 = _draw_clean_text_rgb(p4, p4_texts)

    def _card(img: np.ndarray, left_title: str, right_tag: str, right_col: tuple[int, int, int] = (100, 116, 139)) -> np.ndarray:
        hdr_h = 28
        hdr = np.full((hdr_h, img.shape[1], 3), 255, dtype=np.uint8)
        cv2.line(hdr, (0, hdr_h - 1), (img.shape[1] - 1, hdr_h - 1), (226, 232, 240), 1)
        hdr = _draw_clean_text_rgb(
            hdr,
            [
                (10, hdr_h // 2, left_title, 11, True, (15, 23, 42), "lm"),
                (img.shape[1] - 10, hdr_h // 2, right_tag, 10, False, right_col, "rm"),
            ],
        )
        card = np.vstack([hdr, img])
        cv2.rectangle(card, (0, 0), (card.shape[1] - 1, card.shape[0] - 1), (226, 232, 240), 1)
        return card

    eng_nice = {"tvl1": "TV-L1", "r03_dis": "R03 DIS", "farneback": "Farnebäck"}.get(engine_label, engine_label)
    cur_h = hours_series[min(step_idx, len(hours_series) - 1)] if hours_series else 0.0
    is_alarm_now = bool(has_phi and cur_phi >= alarm_threshold)
    stress_tag = f"STRES ALARMI · Φ {cur_phi:.2f}" if is_alarm_now else f"Φ = {cur_phi:.2f}"
    stress_col = (220, 38, 38) if is_alarm_now else (22, 163, 74)

    if p1_texts:
        p1 = _draw_clean_text_rgb(p1, p1_texts)
    tl = _card(p1, "1. Gerçek Görüntü", f"Adım {step_idx + 1}/{total_steps} · {cur_h:.1f} sa")
    tr = _card(p2, "2. Yaprak Sınırı ve Hareket", f"{eng_nice} · Güven %{m03.reliable_pixel_ratio * 100:.0f}")
    bl = _card(p3, "3. Büyüme Haritası", f"Green %{green_ratio * 100:.1f}")
    br = _card(p4, "4. Büyüme ve Stres Eğrisi", stress_tag, right_col=stress_col)

    gap = 8
    ch, cw = tl.shape[:2]
    out_h = 2 * ch + 3 * gap
    out_w = 2 * cw + 3 * gap
    canvas = np.full((out_h, out_w, 3), 248, dtype=np.uint8)
    canvas[gap : gap + ch, gap : gap + cw] = tl
    canvas[gap : gap + ch, 2 * gap + cw : 2 * gap + 2 * cw] = tr
    canvas[2 * gap + ch : 2 * gap + 2 * ch, gap : gap + cw] = bl
    canvas[2 * gap + ch : 2 * gap + 2 * ch, 2 * gap + cw : 2 * gap + 2 * cw] = br
    return canvas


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
            # NGB yan-görünüm mısır: optik akış güveni fiziksel olarak düşük olduğundan (ince yaprak, Δt=24 sa)
            # erken stres, kontrole göre günlük piksel alan büyümesiyle de ölçülür (m03.stres kuralı).
            if "NGB" in profile_label and ctrl_rep is not None and control_plant_dir is not None:
                side = compute_ngb_sideview_growth_stress(
                    pdir,
                    Path(control_plant_dir),
                    mvp_rep.steps,
                    alarm_threshold=float(self.stress_summary.get("alarm_threshold", 1.65)),
                )
                self.stress_summary = _merge_sideview_stress(self.stress_summary, side, mvp_rep.steps)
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
                        raw_img_t=pair.img_t,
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
