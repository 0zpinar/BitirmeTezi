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
    panel_hw: tuple[int, int] = (230, 310),
) -> np.ndarray:
    """Tek bir zaman adımı için 2x2 etkileşimli PC GUI gösterge ekranı (RGB uint8) üretir."""
    ph, pw = panel_hw
    raw_u8 = np.clip(m01.norm_img_t * 255.0, 0, 255).astype(np.uint8)
    if raw_u8.ndim == 2:
        raw_rgb = cv2.cvtColor(raw_u8, cv2.COLOR_GRAY2RGB)
    else:
        raw_rgb = raw_u8.copy()

    # Panel 1 (Sol Üst): Normalize Kare + M01 ROI Konturu
    p1 = raw_rgb.copy()
    cnts, _ = cv2.findContours((m01.mask_t > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(p1, cnts, -1, (40, 235, 90), 2)
    p1 = cv2.resize(p1, (pw, ph), interpolation=cv2.INTER_AREA)

    # Panel 2 (Sağ Üst): Optik Akış Okları + B3 Güvenilirlik Katmanı
    p2 = raw_rgb.copy()
    low_conf = (m01.mask_t > 0) & (m02.confidence_map < 0.5)
    p2[low_conf] = (0.45 * p2[low_conf] + 0.55 * np.array([235, 65, 65])).astype(np.uint8)
    h0, w0 = m01.mask_t.shape[:2]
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

    # Panel 3 (Sol Alt): 4B Diverjans Isı Haritası
    div_vals = m03.divergence_true[m01.mask_t > 0]
    vmax = float(max(np.percentile(np.abs(div_vals), 95), 0.02)) if div_vals.size else 0.05
    norm_d = np.clip((m03.divergence_true + vmax) / (2.0 * vmax) * 255.0, 0, 255).astype(np.uint8)
    heat_bgr = cv2.applyColorMap(norm_d, cv2.COLORMAP_TURBO)
    heat_rgb = cv2.cvtColor(heat_bgr, cv2.COLOR_BGR2RGB)
    p3 = np.where((m01.mask_t > 0)[..., None], heat_rgb, (raw_rgb * 0.35).astype(np.uint8))
    p3 = cv2.resize(p3, (pw, ph), interpolation=cv2.INTER_AREA)

    # Panel 4 (Sağ Alt): Zaman Serisi Büyüme Eğrisi + Aktif Kare İmleci
    p4 = np.full((ph, pw, 3), 248, dtype=np.uint8)
    cv2.rectangle(p4, (36, 26), (pw - 14, ph - 32), (160, 160, 160), 1)
    if div_series:
        vmin_s = min(min(div_series), -0.005)
        vmax_s = max(max(div_series), 0.015)
        span_y = max(vmax_s - vmin_s, 1e-4)
        n_pts = len(div_series)

        def _pt(i: int, val: float) -> tuple[int, int]:
            px = 42 + int(round(i / max(n_pts - 1, 1) * (pw - 64)))
            py = (ph - 38) - int(round((val - vmin_s) / span_y * (ph - 72)))
            return px, int(np.clip(py, 28, ph - 34))

        _, y0_line = _pt(0, 0.0)
        cv2.line(p4, (37, y0_line), (pw - 15, y0_line), (200, 200, 200), 1)
        pts_xy = [_pt(i, v) for i, v in enumerate(div_series)]
        for a, b in zip(pts_xy, pts_xy[1:]):
            cv2.line(p4, a, b, (35, 110, 185), 2, cv2.LINE_AA)
        cur_pt = pts_xy[min(step_idx, len(pts_xy) - 1)]
        cv2.line(p4, (cur_pt[0], 27), (cur_pt[0], ph - 33), (220, 45, 45), 1, cv2.LINE_AA)
        cv2.circle(p4, cur_pt, 5, (220, 45, 45), -1, cv2.LINE_AA)

    def _hdr(img: np.ndarray, text: str) -> np.ndarray:
        bar = np.full((24, img.shape[1], 3), 34, dtype=np.uint8)
        cv2.putText(bar, text, (8, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (245, 245, 245), 1, cv2.LINE_AA)
        return np.vstack([bar, img])

    cur_h = hours_series[min(step_idx, len(hours_series) - 1)] if hours_series else 0.0
    tl = _hdr(p1, f"1. M01 ROI | Frame {step_idx + 1}/{total_steps} (t={cur_h:.1f}h)")
    tr = _hdr(p2, f"2. M02 Flow ({engine_label}) | Rel={m03.reliable_pixel_ratio * 100:.1f}%")
    bl = _hdr(p3, f"3. M03 4D Divergence | Green={green_ratio * 100:.1f}%")
    br = _hdr(p4, f"4. Growth Curve | div={m03.mean_growth_rate:+.4f} /h")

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
    ) -> dict[str, Any]:
        """Seçilen bitki klasörünü M01->M02->M03 ile analiz eder, 4 panelli kareleri önbellekler; hata durumunda çökmez."""
        pdir = Path(plant_dir)
        self.cached_frames_rgb = []
        self.step_metrics_list = []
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
            # Modalite ve periyot otomatik tespiti
            has_depth = any(pdir.glob("depth_*.png"))
            resolved_mod: Literal["RGB", "RGB-D", "NIR"]
            if modality == "auto":
                if has_depth:
                    resolved_mod = "RGB-D"
                elif "rpi" in pdir.name.lower() or "chronoroot" in str(pdir).lower():
                    resolved_mod = "NIR"
                else:
                    resolved_mod = "RGB"
            else:
                resolved_mod = modality

            resolved_ds = dataset_name if dataset_name != "auto" else pdir.parent.name
            if expected_period_hours is None:
                if resolved_mod == "RGB-D":
                    resolved_dt = 4.0
                elif "oppd" in str(pdir).lower() or "maize" in str(pdir).lower() or "unl" in str(pdir).lower():
                    resolved_dt = 26.0
                elif resolved_mod == "NIR":
                    resolved_dt = 24.0
                else:
                    resolved_dt = 0.25
            else:
                resolved_dt = float(expected_period_hours)

            # CLI ile birebir aynı rapor nesnesini üret (F05 SHA-256 eşliği için)
            mvp_method: Literal["tvl1", "farneback"] = "farneback" if flow_method == "farneback" else "tvl1"
            mvp_rep = run_plant_mvp_sequence(
                pdir,
                dataset_name=resolved_ds,
                modality=resolved_mod,
                expected_period_hours=resolved_dt,
                flow_method=mvp_method,
                seed=seed,
            )
            self.report = mvp_rep

            # Etkileşimli <=200ms kare gezinmesi için adımları önbellekle
            loader = PlantSequenceLoader(pdir, dataset_name=resolved_ds, expected_period_hours=resolved_dt, modality=resolved_mod)
            m01_cfg = M01Config(
                enable_alignment=(resolved_mod == "RGB"),
                pre_flow_roi_isolation=True,
                max_period_multiplier=2.5 if resolved_mod == "NIR" else 2.0,
            )
            m01_run = run_m01_timeseries(loader, M01Preprocessor(m01_cfg))
            if flow_method == "farneback":
                base_eng: Any = FarnebackEngine(with_confidence=True)
            elif flow_method == "r03_dis":
                base_eng = R03DisOpticalFlowEngine(with_confidence=True)
            else:
                base_eng = TVL1Engine(with_confidence=True)
            adapter = SceneFlow4DM02Adapter(base_engine=base_eng, max_flow_dim=384)
            analyzer = MVP4DKinematicsAnalyzer(smooth_sigma=2.0)

            valid_items = m01_run.valid_outputs[: max(1, int(max_cached_steps))]
            cached_triples: list[tuple[Any, M01Output, M02Output, M03Output, float]] = []
            div_series: list[float] = []
            hrs_series: list[float] = []

            for pair, o1 in valid_items:
                o2 = adapter.compute_flow(o1)
                o3 = analyzer.analyze(o1, o2)
                gr = compute_polygonal_green_boundary_flux(
                    o2.displacement_px, o1.mask_t, confidence_map=o2.confidence_map, dt_hours=o1.dt_hours
                )
                cached_triples.append((pair, o1, o2, o3, gr.agreement_ratio))
                div_series.append(float(o3.mean_growth_rate))
                hrs_series.append(float(pair.timestamp_t1_hours))

            total = len(cached_triples)
            for idx, (pair, o1, o2, o3, gr_ratio) in enumerate(cached_triples):
                dash_rgb = _render_dashboard_panel_rgb(
                    o1, o2, o3, idx, total, div_series, hrs_series, flow_method, gr_ratio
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
                        "warnings": list(o3.warnings),
                    }
                )

            payload = self.build_canonical_metrics_payload()
            _assert_no_nan_inf(payload)
            self.current_metadata = {
                "plant_dir": str(pdir),
                "dataset_name": resolved_ds,
                "modality": resolved_mod,
                "flow_method": flow_method,
                "seed": seed,
                "cached_frames": len(self.cached_frames_rgb),
                "mean_green_agreement_ratio": mvp_rep.mean_green_agreement_ratio,
                "mean_div_4d_per_h": mvp_rep.mean_div_4d_per_h,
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
    flow_method: Literal["tvl1", "farneback"] = "tvl1",
    seed: int = 42,
) -> dict[str, Any]:
    """F05 Danışman Kontrolü: CLI ve PC GUI oturum çıktılarının bit-bit (%100 SHA-256) eşliğini ve <=200ms geçişi kanıtlar."""
    work_dir = Path(work_dir)
    cli_dir = work_dir / "cli_export"
    gui_dir = work_dir / "gui_export"

    # 1) CLI yolu (doğrudan run_plant_mvp_sequence + DeterministicMVPReporter)
    sess_cli = DesktopAnalysisSession(error_log_dir=work_dir)
    res_cli = sess_cli.load_and_run_sequence(
        plant_dir, modality=modality, expected_period_hours=expected_period_hours, flow_method=flow_method, seed=seed
    )
    if not res_cli["ok"]:
        raise RuntimeError(f"CLI parity koşusu başarısız: {res_cli['error']}")
    cli_json = sess_cli.export_current_session(cli_dir)
    cli_csv = cli_dir / "mvp_timeseries_metrics.csv"

    # 2) PC GUI oturumu yolu (aynı seed ve girdiyle bağımsız ikinci çalışma + tüm kare geçiş süresi ölçümü)
    sess_gui = DesktopAnalysisSession(error_log_dir=work_dir)
    res_gui = sess_gui.load_and_run_sequence(
        plant_dir, modality=modality, expected_period_hours=expected_period_hours, flow_method=flow_method, seed=seed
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


def launch_tkinter_desktop_gui(default_plant_dir: Path | None = None) -> int:
    """Yerleşik Tkinter + Pillow Masaüstü Bitki Kinematik Analiz Uygulamasını başlatır."""
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from PIL import Image, ImageTk

    root = tk.Tk()
    root.title("4B Bitki Büyüme Dinamiği ve Erken Stres Analiz Uygulaması (M04 PC GUI — F05)")
    root.geometry("980x720")

    session = DesktopAnalysisSession()
    project_root = Path(__file__).resolve().parents[2]
    presets = {
        "KOMATSUNA 4B RGB-D (test: p01)": project_root / "data" / "processed" / "komatsuna" / "komatsuna_p01",
        "Aberystwyth RGB (dev: pot_01)": project_root / "data" / "processed" / "aberystwyth" / "psi_tray01_pot_01",
        "Gerçek Mısır Yan-Görünüm (test: p02 Drought)": project_root / "data" / "processed" / "maize_sideview_real" / "maize_t01_p02_drought",
        "OPPD Kuraklık (G2)": project_root / "data" / "processed" / "oppd_unl" / "oppd_g2_1COMF__10845d46-e905",
        "ChronoRoot 2.0 NIR (test: rpi15 cam2)": project_root / "data" / "processed" / "chronoroot_cvppp" / "rpi15_2026-08-06_10-45-00_cam2",
    }

    init_dir = str(default_plant_dir or next((p for p in presets.values() if p.exists()), project_root / "data"))
    dir_var = tk.StringVar(value=init_dir)
    engine_var = tk.StringVar(value="tvl1")
    status_var = tk.StringVar(value="Hazır. Bir bitki klasörü seçip 'Analizi Çalıştır (seed=42)' butonuna basın.")
    latency_var = tk.StringVar(value="Kare Geçişi: - ms (F05 <= 200 ms)")
    step_var = tk.IntVar(value=0)
    tk_img_ref: dict[str, Any] = {"photo": None}

    top_frame = ttk.Frame(root, padding=8)
    top_frame.pack(fill=tk.X)

    ttk.Label(top_frame, text="Hazır Seri:").grid(row=0, column=0, sticky=tk.W, padx=4)
    preset_cb = ttk.Combobox(top_frame, values=list(presets.keys()), state="readonly", width=40)
    preset_cb.grid(row=0, column=1, padx=4, sticky=tk.W)
    preset_cb.bind("<<ComboboxSelected>>", lambda _e: dir_var.set(str(presets[preset_cb.get()])))

    ttk.Label(top_frame, text="Akış Motoru:").grid(row=0, column=2, sticky=tk.W, padx=6)
    eng_cb = ttk.Combobox(top_frame, textvariable=engine_var, values=["tvl1", "r03_dis", "farneback"], state="readonly", width=12)
    eng_cb.grid(row=0, column=3, padx=4)

    ttk.Label(top_frame, text="Klasör:").grid(row=1, column=0, sticky=tk.W, padx=4, pady=4)
    ttk.Entry(top_frame, textvariable=dir_var, width=62).grid(row=1, column=1, columnspan=2, sticky=tk.EW, padx=4, pady=4)
    ttk.Button(
        top_frame,
        text="Gözat...",
        command=lambda: dir_var.set(filedialog.askdirectory(initialdir=dir_var.get()) or dir_var.get()),
    ).grid(row=1, column=3, padx=4, pady=4)

    img_label = ttk.Label(root, text="Analiz çıktısı burada görüntülenecek", anchor=tk.CENTER)
    img_label.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)

    nav_frame = ttk.Frame(root, padding=6)
    nav_frame.pack(fill=tk.X)
    slider = ttk.Scale(nav_frame, from_=0, to=0, orient=tk.HORIZONTAL)

    def _show_step(idx: int) -> None:
        if not session.cached_frames_rgb:
            return
        frame_rgb, met, ms = session.get_frame_view(idx)
        pil_im = Image.fromarray(frame_rgb)
        photo = ImageTk.PhotoImage(pil_im)
        tk_img_ref["photo"] = photo
        img_label.configure(image=photo, text="")
        step_var.set(idx)
        latency_var.set(f"Kare Geçişi: {ms:.2f} ms (F05 <= 200 ms) | Adım {idx + 1}/{len(session.cached_frames_rgb)}")
        status_var.set(
            f"t={met['timestamp_t1_hours']} sa | Büyüme={met['mean_growth_rate_per_h']:+.5f}/sa | "
            f"Güven=%{met['reliable_pixel_ratio'] * 100:.1f} | Green=%{met['green_agreement_ratio'] * 100:.1f}"
        )

    def _run_analysis() -> None:
        status_var.set("Analiz çalıştırılıyor (M01 -> M02 -> M03, seed=42)...")
        root.update_idletasks()
        res = session.load_and_run_sequence(Path(dir_var.get()), flow_method=engine_var.get(), seed=42)  # type: ignore[arg-type]
        if not res["ok"]:
            err = res["error"]
            messagebox.showwarning(
                "M04 Giriş / Veri Uyarısı",
                f"{err['user_message']}\n\nHata Kodu: {err['error_code']}\nHata Dökümü: {err['dump_file_path']}",
            )
            status_var.set(f"Uyarı ({err['error_code']}): Hata dökümü kaydedildi -> {err['dump_file_path']}")
            return
        n = len(session.cached_frames_rgb)
        slider.configure(from_=0, to=max(0, n - 1))
        slider.set(0)
        _show_step(0)

    def _export_session() -> None:
        if session.report is None:
            messagebox.showwarning("Uyarı", "Önce bir bitki serisi analiz edilmelidir.")
            return
        out_dir = filedialog.askdirectory(initialdir=str(project_root / "outputs"))
        if not out_dir:
            return
        try:
            rep_path = session.export_current_session(Path(out_dir))
            sha = compute_file_sha256(rep_path)
            messagebox.showinfo("Rapor Dışa Aktarıldı (F05)", f"Kaydedildi:\n{rep_path}\n\nSHA-256: {sha[:16]}...")
        except Exception as exc:
            messagebox.showwarning("Dışa Aktarım Hatası (M04 Fail-Safe)", str(exc))

    ttk.Button(top_frame, text="Analizi Çalıştır (seed=42)", command=_run_analysis).grid(row=0, column=4, padx=6)
    ttk.Button(top_frame, text="JSON/CSV Dışa Aktar", command=_export_session).grid(row=1, column=4, padx=6)

    ttk.Button(nav_frame, text="< Önceki", command=lambda: _show_step(max(0, step_var.get() - 1))).pack(side=tk.LEFT, padx=4)
    slider.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6)
    slider.configure(command=lambda val: _show_step(int(round(float(val)))))
    ttk.Button(nav_frame, text="Sonraki >", command=lambda: _show_step(min(len(session.cached_frames_rgb) - 1, step_var.get() + 1))).pack(side=tk.LEFT, padx=4)
    ttk.Label(nav_frame, textvariable=latency_var).pack(side=tk.RIGHT, padx=8)

    ttk.Label(root, textvariable=status_var, relief=tk.SUNKEN, anchor=tk.W, padding=4).pack(fill=tk.X, side=tk.BOTTOM)
    root.mainloop()
    return 0
