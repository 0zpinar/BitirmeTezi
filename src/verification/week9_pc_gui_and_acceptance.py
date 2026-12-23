"""Hafta 9 (8–9. Hafta Kilometre Taşı 2. & Tamamlayıcı İterasyonu):
Giydirilmiş Masaüstü PC GUI v2, Uçtan Uca Tkinter Çizim Süresi (`F05 <= 200 ms`),
8-Senaryolu Beklenmedik Girdi Stres Bataryası (`Q02`), Ekip Modül Entegrasyon Duman Testi
ve Ayrılmış `test` Bölmelerinde Eşzamanlı `F01–F05 & Q01–Q02` Kabul Kapısı.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar (`M01` & Çapraz Doğrulama / Final Entegrasyon)
Kısıt Uyumu:
    - Ekip arkadaşlarının dosyalarına (`src/m02/*`, `src/m03/*`, `src/m04/base.py`, `src/common/*`)
      dokunmadan tüm modülleri resmi veri sözleşmeleri üzerinden entegre eder ve doğrular.
    - Hafta 8 dürüstlük notunu kapatır: önbellek getirme süresine (`cache_lookup_ms`) ek olarak
      gerçek `Tkinter` pencere tuvaline çizim (`PhotoImage` + `configure` + `update`) süresini
      uçtan uca ölçer (`p95 <= 200 ms`).
    - `PIL` bulunmasa dahi saf standart kütüphane ikili `PPM (P6)` `tk.PhotoImage` yedeğiyle çalışır.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
import json
from pathlib import Path
import queue
import threading
import time
from typing import Any, Literal, Sequence

import cv2
import numpy as np

from common.contracts import RawFramePair
from common.errors import (
    ERR_CORRUPT_INPUT,
    ERR_INVALID_FRAME,
    ERR_RESOLUTION_MISMATCH,
    CorruptInputError,
    InvalidFrameError,
)
from m01.depth_anchoring import run_m01_timeseries
from m01.drought_pipeline import segment_ngb_maize_roi
from m01.preprocessing import (
    M01Config,
    M01Preprocessor,
    compute_miou,
    segment_plant_roi,
)
from m01.schema import PlantSequenceLoader, safe_imwrite, write_standard_plant_sequence
from m01.splitter import load_split_manifest
from m02.engines import FarnebackEngine, TVL1Engine
from m02.flow import measure_motion, reliability_map, select_frame_step
from m03.analyzer import KinematicAnalyzer
from m03.kinematics import compute_curl, compute_divergence
from m03.stres import gunluk_buyume_hizi, renk_alarmi, stres_alarmi
from m04.base import ExperimentReporterBase
from verification.m02_harness import evaluate_m02_engine_on_samples
from verification.mvp_pipeline import (
    MVP4DKinematicsAnalyzer,
    SceneFlow4DM02Adapter,
    benchmark_q01_hd_latency,
    compute_file_sha256,
    get_hardware_summary,
    run_plant_mvp_sequence,
)
from verification.synthetic_simulator import (
    SyntheticWarpParams,
    create_synthetic_rosette_base,
    generate_synthetic_pair,
)
from verification.week6_method_b_r03 import (
    R03DisOpticalFlowEngine,
    _measure_engine_hd_latency,
    evaluate_dual_mode_drought_pair,
)
from verification.week7_r06_and_maize_validation import evaluate_real_maize_drought_validation
from verification.week8_ablation_and_error_analysis import run_cross_dataset_generalization_benchmark
from verification.week8_pc_gui_session import (
    DesktopAnalysisSession,
    verify_cli_gui_sha256_parity,
)


@dataclass(slots=True)
class TkRenderLatencyReport:
    """F05: Önbellek getirme vs gerçek Tkinter widget ekrana çizim gecikme karşılaştırması."""

    num_cached_frames: int
    total_switch_samples: int
    render_backend: str
    cache_lookup_mean_ms: float
    cache_lookup_p95_ms: float
    cache_lookup_max_ms: float
    tk_end_to_end_render_mean_ms: float
    tk_end_to_end_render_p95_ms: float
    tk_end_to_end_render_max_ms: float
    passed_f05_le_200ms: bool


@dataclass(slots=True)
class AcceptanceGateRow:
    """Rapor Bölüm 3.1 & 5.3 (05. Kabul Testi): Tekil F01–F05 / Q01–Q02 kabul satırı."""

    code: str
    requirement: str
    target_threshold: str
    measured_value: str
    dataset_or_scope: str
    passed: bool
    transparency_note: str


def rgb_array_to_tk_photoimage(
    frame_rgb: np.ndarray,
    tk_module: Any,
    master: Any = None,
    use_ppm_fallback: bool = False,
) -> tuple[Any, str]:
    """RGB uint8 dizisini Tkinter PhotoImage nesnesine çevirir (PIL + saf Python P6 PPM yedeği)."""
    arr = np.ascontiguousarray(frame_rgb, dtype=np.uint8)
    if arr.ndim == 2:
        arr = cv2.cvtColor(arr, cv2.COLOR_GRAY2RGB)
    if not use_ppm_fallback:
        try:
            from PIL import Image, ImageTk

            pil_im = Image.fromarray(arr)
            return ImageTk.PhotoImage(pil_im, master=master), "PIL.ImageTk"
        except Exception:
            pass

    h, w = arr.shape[:2]
    ppm_header = f"P6\n{w} {h}\n255\n".encode("ascii")
    ppm_bytes = ppm_header + arr.tobytes()
    return tk_module.PhotoImage(master=master, data=ppm_bytes, format="PPM"), "stdlib_PPM_P6"


def benchmark_tkinter_end_to_end_render_latency(
    session: DesktopAnalysisSession,
    num_cycles: int = 2,
    use_ppm_fallback: bool = False,
) -> dict[str, Any]:
    """F05 (Hafta 9 Dürüstlük Kapatması): Gerçek Tkinter pencere widget'ında uçtan uca kare çizim süresini ölçer.

    Hafta 8'de yalnızca `get_frame_view` önbellek getirme süresi (`~0.03 ms`) ölçülmüştü.
    Bu fonksiyon gizli (`root.withdraw()`) gerçek bir `tk.Tk` arayüz ağacında
    `get_frame_view + PhotoImage dönüşümü + label.configure(image=...) + StringVar güncelleme +
    root.update_idletasks() + root.update()` adımlarının tamamını ölçer ve `<= 200 ms` eşiğine göre sınar.
    """
    import tkinter as tk
    from tkinter import ttk

    n_frames = len(session.cached_frames_rgb)
    if n_frames == 0:
        raise ValueError("Tkinter gecikme ölçümü için önbellekte en az 1 kare olmalıdır.")

    indices: list[int] = []
    for _ in range(max(1, int(num_cycles))):
        indices.extend(range(n_frames))
        indices.extend(reversed(range(n_frames)))

    root = tk.Tk()
    try:
        root.withdraw()
        status_var = tk.StringVar(value="")
        kpi_var = tk.StringVar(value="")
        lbl_kpi = ttk.Label(root, textvariable=kpi_var)
        lbl_kpi.pack()
        lbl_img = ttk.Label(root)
        lbl_img.pack()
        lbl_st = ttk.Label(root, textvariable=status_var)
        lbl_st.pack()
        root.update_idletasks()

        cache_ms: list[float] = []
        render_ms: list[float] = []
        backend_used = "unknown"
        img_ref: dict[str, Any] = {"photo": None}

        # İlk soğuk Tcl/Tk pencere başlatma yükünü ayırmak için 1 ısınma karesi
        warm_rgb, _, _ = session.get_frame_view(0)
        warm_ph, backend_used = rgb_array_to_tk_photoimage(warm_rgb, tk, master=root, use_ppm_fallback=use_ppm_fallback)
        img_ref["photo"] = warm_ph
        lbl_img.configure(image=warm_ph)
        root.update_idletasks()
        root.update()

        for idx in indices:
            t_start = time.perf_counter()
            frame_rgb, met, c_ms = session.get_frame_view(idx)
            photo, backend_used = rgb_array_to_tk_photoimage(
                frame_rgb, tk, master=root, use_ppm_fallback=use_ppm_fallback
            )
            img_ref["photo"] = photo
            lbl_img.configure(image=photo)
            kpi_var.set(
                f"Adım {idx + 1}/{n_frames} | Büyüme={met['mean_growth_rate_per_h']:+.5f}/sa | "
                f"Phi={met.get('phi_stress', 0.0):+.2f}"
            )
            status_var.set(
                f"t={met['timestamp_t1_hours']} sa | Güven=%{met['reliable_pixel_ratio'] * 100:.1f} | "
                f"Green=%{met['green_agreement_ratio'] * 100:.1f}"
            )
            root.update_idletasks()
            root.update()
            e2e_ms = (time.perf_counter() - t_start) * 1000.0
            cache_ms.append(float(c_ms))
            render_ms.append(float(e2e_ms))
    finally:
        try:
            root.destroy()
        except Exception:
            pass

    tk_p95 = float(np.percentile(render_ms, 95))
    tk_max = float(np.max(render_ms))
    rep = TkRenderLatencyReport(
        num_cached_frames=n_frames,
        total_switch_samples=len(render_ms),
        render_backend=backend_used,
        cache_lookup_mean_ms=round(float(np.mean(cache_ms)), 4),
        cache_lookup_p95_ms=round(float(np.percentile(cache_ms, 95)), 4),
        cache_lookup_max_ms=round(float(np.max(cache_ms)), 4),
        tk_end_to_end_render_mean_ms=round(float(np.mean(render_ms)), 4),
        tk_end_to_end_render_p95_ms=round(tk_p95, 4),
        tk_end_to_end_render_max_ms=round(tk_max, 4),
        passed_f05_le_200ms=bool(tk_p95 <= 200.0 and tk_max <= 200.0),
    )
    return asdict(rep)


def compare_multi_engine_on_sequence(
    plant_dir: Path,
    work_dir: Path,
    control_plant_dir: Path | None = None,
    engines: Sequence[Literal["farneback", "tvl1", "r03_dis"]] = ("farneback", "tvl1", "r03_dis"),
    seed: int = 42,
    verify_parity: bool = True,
) -> list[dict[str, Any]]:
    """Aynı bitki serisinde Baseline (Farnebäck), Yöntem A (TV-L1) ve Yöntem B (R03 DIS) karşılaştırmasını yapar."""
    role_map = {
        "farneback": "Baseline (Farnebäck)",
        "tvl1": "Yöntem A (TV-L1)",
        "r03_dis": "Yöntem B / R03 (DIS)",
    }
    work_dir = Path(work_dir)
    rows: list[dict[str, Any]] = []

    for eng in engines:
        t0 = time.perf_counter()
        eng_dir = work_dir / f"engine_{eng}"
        sess1 = DesktopAnalysisSession(error_log_dir=eng_dir)
        res1 = sess1.load_and_run_sequence(
            plant_dir,
            flow_method=eng,
            seed=seed,
            control_plant_dir=control_plant_dir,
            render_cache=False,
        )
        runtime_s = time.perf_counter() - t0
        if not res1["ok"] or sess1.report is None:
            rows.append(
                {
                    "flow_method": eng,
                    "role_label": role_map.get(eng, eng),
                    "ok": False,
                    "error": res1.get("error", {}),
                }
            )
            continue

        cli_json = sess1.export_current_session(eng_dir / "cli_export")
        cli_csv = eng_dir / "cli_export" / "mvp_timeseries_metrics.csv"
        h1_json = compute_file_sha256(cli_json)
        h1_csv = compute_file_sha256(cli_csv) if cli_csv.exists() else ""

        parity_ok = True
        h2_json = h1_json
        h2_csv = h1_csv
        if verify_parity:
            sess2 = DesktopAnalysisSession(error_log_dir=eng_dir)
            res2 = sess2.load_and_run_sequence(
                plant_dir,
                flow_method=eng,
                seed=seed,
                control_plant_dir=control_plant_dir,
                max_cached_steps=6,
            )
            if res2["ok"]:
                gui_json = sess2.export_current_session(eng_dir / "gui_export")
                gui_csv = eng_dir / "gui_export" / "mvp_timeseries_metrics.csv"
                h2_json = compute_file_sha256(gui_json)
                h2_csv = compute_file_sha256(gui_csv) if gui_csv.exists() else ""
                parity_ok = bool(h1_json == h2_json and h1_csv == h2_csv)
            else:
                parity_ok = False

        rep = sess1.report
        rel_ratios = [s.reliable_pixel_ratio for s in rep.steps]
        rows.append(
            {
                "flow_method": eng,
                "engine_name": rep.engine_name,
                "role_label": role_map.get(eng, eng),
                "ok": True,
                "valid_steps": len(rep.steps),
                "skipped_steps": len(rep.skipped_steps),
                "mean_div_2d_per_h": rep.mean_div_2d_per_h,
                "mean_div_4d_per_h": rep.mean_div_4d_per_h,
                "mean_isophase_24h_div_per_h": rep.mean_isophase_24h_div_per_h,
                "mean_green_agreement_ratio": rep.mean_green_agreement_ratio,
                "mean_reliable_ratio": round(float(np.mean(rel_ratios)), 4) if rel_ratios else 0.0,
                "peak_phi_stress": sess1.stress_summary.get("peak_phi_stress", 0.0),
                "first_sustained_alarm_hour": sess1.stress_summary.get("first_sustained_alarm_hour"),
                "runtime_seconds": round(float(runtime_s), 3),
                "cli_json_sha256": h1_json,
                "gui_json_sha256": h2_json,
                "cli_csv_sha256": h1_csv,
                "gui_csv_sha256": h2_csv,
                "sha256_cli_gui_identical": parity_ok,
            }
        )
    return rows


def launch_dressed_tkinter_pc_gui_v2(
    default_plant_dir: Path | None = None,
    default_control_dir: Path | None = None,
) -> int:
    """Minimalist 4B Bitki Büyüme & Erken Stres Masaüstü Arayüzü (Gerçek Görüntü + 3 Motor + F05)."""
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    bg_app = "#F8FAFC"
    bg_card = "#FFFFFF"
    bg_subtle = "#F1F5F9"
    fg_dark = "#0F172A"
    fg_muted = "#64748B"
    accent = "#1B6B4A"
    accent_hover = "#145339"
    border_col = "#E2E8F0"

    root = tk.Tk()
    root.title("4B Bitki Büyüme ve Erken Stres Analizi")
    root.geometry("980x760")
    root.minsize(840, 660)
    root.configure(bg=bg_app)

    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")

    style.configure("App.TFrame", background=bg_app)
    style.configure("Card.TFrame", background=bg_card)
    style.configure("App.TLabel", background=bg_app, foreground=fg_dark, font=("Segoe UI", 9))
    style.configure("Card.TLabel", background=bg_card, foreground=fg_dark, font=("Segoe UI", 9))
    style.configure("Muted.TLabel", background=bg_card, foreground=fg_muted, font=("Segoe UI", 8))
    style.configure("Footer.TLabel", background=bg_app, foreground=fg_muted, font=("Segoe UI", 8))
    style.configure("KPITitle.TLabel", background=bg_card, foreground=fg_muted, font=("Segoe UI", 8))
    style.configure("KPIVal.TLabel", background=bg_card, foreground=fg_dark, font=("Segoe UI", 11, "bold"))
    style.configure("KPIOk.TLabel", background=bg_card, foreground="#15803D", font=("Segoe UI", 11, "bold"))
    style.configure("KPIAlarm.TLabel", background=bg_card, foreground="#DC2626", font=("Segoe UI", 11, "bold"))

    style.configure(
        "Primary.TButton",
        background=accent,
        foreground="#FFFFFF",
        font=("Segoe UI", 9, "bold"),
        borderwidth=0,
        padding=(14, 6),
    )
    style.map("Primary.TButton", background=[("active", accent_hover), ("disabled", "#94A3B8")])

    style.configure(
        "Quiet.TButton",
        background=bg_subtle,
        foreground="#334155",
        font=("Segoe UI", 9),
        borderwidth=0,
        padding=(10, 6),
    )
    style.map("Quiet.TButton", background=[("active", "#E2E8F0"), ("disabled", "#F8FAFC")])

    style.configure("Clean.TNotebook", background=bg_app, borderwidth=0)
    style.configure("Clean.TNotebook.Tab", background=bg_subtle, foreground=fg_muted, font=("Segoe UI", 9), padding=(14, 6), borderwidth=0)
    style.map("Clean.TNotebook.Tab", background=[("selected", bg_card)], foreground=[("selected", fg_dark)])
    style.configure("Clean.Horizontal.TScale", background=bg_card, troughcolor="#E2E8F0")
    style.configure("Clean.Horizontal.TProgressbar", troughcolor=bg_app, background=accent, thickness=4, borderwidth=0)
    style.configure("Treeview", background=bg_card, fieldbackground=bg_card, foreground=fg_dark, rowheight=26, font=("Segoe UI", 9), borderwidth=0)
    style.configure("Treeview.Heading", background=bg_subtle, foreground=fg_dark, font=("Segoe UI", 9, "bold"), relief="flat")

    project_root = Path(__file__).resolve().parents[2]
    session = DesktopAnalysisSession(error_log_dir=project_root / "outputs" / "week9_gui_acceptance")

    presets: dict[str, tuple[Path, Path | None]] = {
        "KOMATSUNA · Kuraklık vs Kontrol (4B)": (
            project_root / "data" / "processed" / "controlled_drought_week6" / "komatsuna_p01_drought",
            project_root / "data" / "processed" / "controlled_drought_week6" / "komatsuna_p01_control",
        ),
        "KOMATSUNA · 4B Büyüme (RGB-D)": (
            project_root / "data" / "processed" / "komatsuna" / "komatsuna_p01",
            None,
        ),
        "Aberystwyth · Rozet Yaprak (RGB)": (
            project_root / "data" / "processed" / "aberystwyth" / "psi_tray01_pot_11",
            None,
        ),
        "NC State Mısır · Kuraklık (NGB)": (
            project_root / "data" / "processed" / "maize_sideview_real" / "maize_t01_p02_drought",
            project_root / "data" / "processed" / "maize_sideview_real" / "maize_t01_p03_control",
        ),
        "OPPD · Sera Kuraklık (RGB)": (
            project_root / "data" / "processed" / "oppd_unl" / "oppd_g2_1COMF__c65f17ed-eade",
            None,
        ),
        "ChronoRoot 2.0 · Agar Fide (NIR)": (
            project_root / "data" / "processed" / "chronoroot_cvppp" / "rpi15_2026-08-06_10-45-00_cam2",
            None,
        ),
        "Harici · NPEC Kinoa 2-Fazlı (Pasto: Büyüme → Kuruma)": (
            project_root / "data" / "processed" / "external_npec_quinoa" / "quinoa_p13_pasto_drought",
            project_root / "data" / "processed" / "external_npec_quinoa" / "quinoa_p09_pasto_control",
        ),
        "Harici · NPEC Kinoa 2-Fazlı (Bastille: Büyüme → Kuruma)": (
            project_root / "data" / "processed" / "external_npec_quinoa" / "quinoa_p51_bastille_drought",
            project_root / "data" / "processed" / "external_npec_quinoa" / "quinoa_p38_bastille_control",
        ),
        "Harici · NPEC Kinoa Sağlıklı Kontrol (Hiç Kurumayan)": (
            project_root / "data" / "processed" / "external_npec_quinoa" / "quinoa_p38_bastille_control",
            None,
        ),
        "Harici · Fittonia Sulama Sonrası Canlanma (3.5 sa)": (
            project_root / "data" / "processed" / "external_wikimedia_fittonia" / "fittonia_albivenis_recovery",
            None,
        ),
    }

    engine_labels = {"TV-L1": "tvl1", "R03 DIS": "r03_dis", "Farnebäck": "farneback"}

    matched_preset = None
    if default_plant_dir is not None:
        resolved_def = Path(default_plant_dir).resolve()
        for k_name, (p_p, c_p) in presets.items():
            if p_p.resolve() == resolved_def:
                matched_preset = k_name
                if default_control_dir is None:
                    default_control_dir = c_p
                break
    if matched_preset is None:
        matched_preset = next((k for k, (p_p, _) in presets.items() if (p_p / "timestamps.csv").exists()), next(iter(presets)))

    if default_plant_dir is not None:
        init_dir = str(default_plant_dir)
        init_ctrl = str(default_control_dir) if default_control_dir is not None else ""
    else:
        p0, c0 = presets[matched_preset]
        init_dir = str(p0)
        init_ctrl = str(c0) if c0 is not None else ""

    dir_var = tk.StringVar(value=init_dir)
    ctrl_var = tk.StringVar(value=init_ctrl)
    engine_label_var = tk.StringVar(value="TV-L1")
    status_var = tk.StringVar(value="Hazırlanıyor...")
    step_badge_var = tk.StringVar(value="Adım - / -")
    step_var = tk.IntVar(value=0)
    play_state: dict[str, Any] = {"playing": False, "after_id": None}
    tk_img_ref: dict[str, Any] = {"photo": None}
    work_queue: queue.Queue[tuple[str, Any]] = queue.Queue()
    worker_state: dict[str, Any] = {
        "busy": False,
        "t0": 0.0,
        "label": "",
        "poll_id": None,
        "closing": False,
    }
    slider_guard: dict[str, bool] = {"updating": False}

    kpi_vars = {
        "div4d": tk.StringVar(value="-"),
        "stress": tk.StringVar(value="-"),
        "green": tk.StringVar(value="-"),
        "step_lat": tk.StringVar(value="-"),
    }

    # --- 1. Minimalist Tek Satır Üst Araç Çubuğu ---
    top_wrap = tk.Frame(root, bg=bg_card, highlightbackground=border_col, highlightthickness=1)
    top_wrap.pack(fill=tk.X, padx=14, pady=(12, 8))
    top_bar = ttk.Frame(top_wrap, style="Card.TFrame", padding=(12, 9))
    top_bar.pack(fill=tk.X)

    ttk.Label(top_bar, text="Seri", style="Muted.TLabel").pack(side=tk.LEFT, padx=(0, 6))
    preset_cb = ttk.Combobox(top_bar, values=list(presets.keys()), state="readonly", width=34, font=("Segoe UI", 9))
    preset_cb.set(matched_preset if default_plant_dir is None or matched_preset else Path(init_dir).name)
    preset_cb.pack(side=tk.LEFT, padx=(0, 6))

    def _pick_custom_folder() -> None:
        chosen = filedialog.askdirectory(initialdir=dir_var.get() or str(project_root / "data"))
        if not chosen:
            return
        dir_var.set(chosen)
        ctrl_var.set("")
        preset_cb.set(f"Özel · {Path(chosen).name}")
        _run_analysis()

    btn_browse = ttk.Button(top_bar, text="Klasör...", style="Quiet.TButton", command=_pick_custom_folder)
    btn_browse.pack(side=tk.LEFT, padx=(0, 12))

    ttk.Label(top_bar, text="Yöntem", style="Muted.TLabel").pack(side=tk.LEFT, padx=(0, 6))
    eng_cb = ttk.Combobox(top_bar, textvariable=engine_label_var, values=list(engine_labels.keys()), state="readonly", width=10, font=("Segoe UI", 9))
    eng_cb.pack(side=tk.LEFT, padx=(0, 10))

    # Sağ taraf aksiyonları (sağdan sola yerleşim)
    btn_json = ttk.Button(top_bar, text="Rapor", style="Quiet.TButton", width=7)
    btn_json.pack(side=tk.RIGHT, padx=(4, 0))
    btn_png = ttk.Button(top_bar, text="PNG", style="Quiet.TButton", width=6)
    btn_png.pack(side=tk.RIGHT, padx=(4, 0))
    btn_run = ttk.Button(top_bar, text="Analiz Et", style="Primary.TButton")
    btn_run.pack(side=tk.RIGHT, padx=(8, 4))

    # --- 2. Sade 4'lü Özet Şeridi ---
    kpi_bar = ttk.Frame(root, style="App.TFrame")
    kpi_bar.pack(fill=tk.X, padx=14, pady=(0, 8))
    kpi_specs = [
        ("div4d", "Ortalama Büyüme"),
        ("stress", "Stres Durumu"),
        ("green", "Green Tutarlılığı"),
        ("step_lat", "Kare ve Tepki"),
    ]
    kpi_val_labels: dict[str, ttk.Label] = {}
    for col_i, (k_key, k_title) in enumerate(kpi_specs):
        kpi_bar.columnconfigure(col_i, weight=1)
        card_wrap = tk.Frame(kpi_bar, bg=bg_card, highlightbackground=border_col, highlightthickness=1)
        card_wrap.grid(row=0, column=col_i, sticky=tk.EW, padx=(0 if col_i == 0 else 6, 0))
        inner = ttk.Frame(card_wrap, style="Card.TFrame", padding=(12, 7))
        inner.pack(fill=tk.X)
        ttk.Label(inner, text=k_title, style="KPITitle.TLabel").pack(anchor=tk.W)
        lbl_v = ttk.Label(inner, textvariable=kpi_vars[k_key], style="KPIVal.TLabel")
        lbl_v.pack(anchor=tk.W, pady=(1, 0))
        kpi_val_labels[k_key] = lbl_v

    # --- 3. 2 Sade Sekme ---
    notebook = ttk.Notebook(root, style="Clean.TNotebook")
    notebook.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 6))

    tab_view = ttk.Frame(notebook, style="Card.TFrame", padding=8)
    tab_cmp = ttk.Frame(notebook, style="Card.TFrame", padding=10)
    notebook.add(tab_view, text="  Görünüm  ")
    notebook.add(tab_cmp, text="  Karşılaştırma & Kayıtlar  ")

    img_label = ttk.Label(tab_view, text="Yükleniyor...", style="Muted.TLabel", anchor=tk.CENTER)
    img_label.pack(fill=tk.BOTH, expand=True, padx=2, pady=(2, 6))

    nav_frame = ttk.Frame(tab_view, style="Card.TFrame", padding=(4, 4))
    nav_frame.pack(fill=tk.X)
    slider = ttk.Scale(nav_frame, from_=0, to=0, orient=tk.HORIZONTAL, style="Clean.Horizontal.TScale")

    # Sekme 2: 3 Motor Karşılaştırma + Atlanan Kareler
    cmp_hdr = ttk.Frame(tab_cmp, style="Card.TFrame")
    cmp_hdr.pack(fill=tk.X, pady=(0, 6))
    ttk.Label(cmp_hdr, text="3 Akış Motoru Karşılaştırması (seed=42)", style="Card.TLabel", font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT)
    btn_cmp = ttk.Button(cmp_hdr, text="3 Motoru Karşılaştır", style="Primary.TButton")
    btn_cmp.pack(side=tk.RIGHT)

    cmp_cols = ("role", "steps", "div4d", "green", "rel", "stress", "time", "sha")
    cmp_tree = ttk.Treeview(tab_cmp, columns=cmp_cols, show="headings", height=5)
    for cid, htxt, wid in (
        ("role", "Motor", 155),
        ("steps", "Geçerli / Atlanan", 105),
        ("div4d", "Ort. Büyüme", 105),
        ("green", "Green", 80),
        ("rel", "Güven", 80),
        ("stress", "Zirve Φ / Alarm", 125),
        ("time", "Süre [sn]", 75),
        ("sha", "CLI = GUI SHA-256", 145),
    ):
        cmp_tree.heading(cid, text=htxt)
        cmp_tree.column(cid, width=wid, anchor=tk.CENTER)
    cmp_tree.pack(fill=tk.X, pady=(0, 12))

    ttk.Label(tab_cmp, text="Atlanan Kare Kayıtları (M01 / Q02 Şeffaflık)", style="Card.TLabel", font=("Segoe UI", 10, "bold")).pack(
        anchor=tk.W, pady=(0, 6)
    )
    skip_cols = ("pair", "dt", "code", "reason")
    skip_tree = ttk.Treeview(tab_cmp, columns=skip_cols, show="headings", height=7)
    for cid, htxt, wid in (
        ("pair", "Kare Çifti", 135),
        ("dt", "Δt [sa]", 75),
        ("code", "Hata Kodu", 165),
        ("reason", "Açıklama", 520),
    ):
        skip_tree.heading(cid, text=htxt)
        skip_tree.column(cid, width=wid, anchor=tk.W if cid == "reason" else tk.CENTER)
    skip_tree.pack(fill=tk.BOTH, expand=True)

    def _stop_playback() -> None:
        play_state["playing"] = False
        if play_state["after_id"] is not None:
            try:
                root.after_cancel(play_state["after_id"])
            except Exception:
                pass
            play_state["after_id"] = None
        play_btn.configure(text="▶ Oynat")

    def _refresh_skipped_table() -> None:
        for row_id in skip_tree.get_children():
            skip_tree.delete(row_id)
        if not session.skipped_steps_summary:
            skip_tree.insert("", tk.END, values=("-", "-", "0 Hata", "Tüm kare çiftleri başarıyla işlendi."))
            return
        for sk in session.skipped_steps_summary:
            skip_tree.insert(
                "",
                tk.END,
                values=(f"{sk['frame_id_t']} → {sk['frame_id_t1']}", f"{sk['dt_hours']:.2f}", sk["error_code"], sk["reason"]),
            )

    def _show_step(idx: int) -> None:
        if not session.cached_frames_rgb:
            return
        idx = int(np.clip(idx, 0, len(session.cached_frames_rgb) - 1))
        t0 = time.perf_counter()
        frame_rgb, met, _ = session.get_frame_view(idx)
        photo, _ = rgb_array_to_tk_photoimage(frame_rgb, tk, master=root)
        tk_img_ref["photo"] = photo
        img_label.configure(image=photo, text="")
        step_var.set(idx)
        root.update_idletasks()
        e2e_ms = (time.perf_counter() - t0) * 1000.0
        n_total = len(session.cached_frames_rgb)
        kpi_vars["step_lat"].set(f"{n_total} kare · {e2e_ms:.0f} ms")
        step_badge_var.set(f"Adım {idx + 1} / {n_total}  ·  {met['timestamp_t1_hours']} sa")
        is_al = bool(met.get("is_stress_alarm"))
        al_str = "STRES ALARMI" if is_al else "Normal"
        status_var.set(
            f"t = {met['timestamp_t1_hours']} sa  ·  Büyüme: {met['mean_growth_rate_per_h']:+.5f}/sa  ·  "
            f"Φ = {met.get('phi_stress', 0.0):.2f} ({al_str})  ·  Green: %{met['green_agreement_ratio'] * 100:.1f}"
        )

    def _on_slider_move(val: str) -> None:
        if slider_guard["updating"] or not session.cached_frames_rgb:
            return
        _show_step(int(round(float(val))))

    def _toggle_play() -> None:
        if worker_state["busy"] or not session.cached_frames_rgb:
            return
        if play_state["playing"]:
            _stop_playback()
            return
        play_state["playing"] = True
        play_btn.configure(text="❚❚ Duraklat")

        def _tick() -> None:
            if not play_state["playing"] or not session.cached_frames_rgb or worker_state["closing"]:
                return
            nxt = (step_var.get() + 1) % len(session.cached_frames_rgb)
            slider_guard["updating"] = True
            slider.set(nxt)
            slider_guard["updating"] = False
            _show_step(nxt)
            play_state["after_id"] = root.after(350, _tick)

        _tick()

    def _set_busy(is_busy: bool, label: str = "") -> None:
        worker_state["busy"] = is_busy
        if is_busy:
            worker_state["t0"] = time.perf_counter()
            worker_state["label"] = label
            btn_run.configure(state="disabled")
            btn_cmp.configure(state="disabled")
            btn_browse.configure(state="disabled")
            progress_bar.start(12)
            status_var.set(f"{label}...")
        else:
            progress_bar.stop()
            btn_run.configure(state="normal")
            btn_cmp.configure(state="normal")
            btn_browse.configure(state="normal")

    def _poll_worker() -> None:
        nonlocal session
        worker_state["poll_id"] = None
        if worker_state["closing"]:
            return
        try:
            msg_kind, payload = work_queue.get_nowait()
        except queue.Empty:
            if worker_state["busy"]:
                elapsed = time.perf_counter() - worker_state["t0"]
                status_var.set(f"{worker_state['label']} ({elapsed:.1f} sn)...")
                worker_state["poll_id"] = root.after(80, _poll_worker)
            return

        if msg_kind == "analysis_done":
            w_sess, res = payload
            _set_busy(False)
            if not res.get("ok"):
                err = res.get("error", {})
                messagebox.showwarning(
                    "M04 Giriş / Veri Uyarısı",
                    f"{err.get('user_message', 'Geçersiz veri')}\n\n"
                    f"Hata Kodu: {err.get('error_code', 'ERR_UNKNOWN')}\n"
                    f"Hata Dökümü: {err.get('dump_file_path', '-')}",
                )
                status_var.set(f"Uyarı ({err.get('error_code', 'ERR')}): {err.get('user_message', '')}")
                return
            session = w_sess
            md = res["metadata"]
            kpi_vars["div4d"].set(f"{md['mean_div_4d_per_h']:+.5f} /sa")
            kpi_vars["green"].set(f"%{md['mean_green_agreement_ratio'] * 100:.1f}")
            al_h = md.get("first_sustained_alarm_hour")
            if al_h is not None:
                kpi_vars["stress"].set(f"ALARM ({al_h:g} sa · Φ {md['peak_phi_stress']:.2f})")
                kpi_val_labels["stress"].configure(style="KPIAlarm.TLabel")
            else:
                kpi_vars["stress"].set(f"Normal (Φ {md['peak_phi_stress']:.2f})")
                kpi_val_labels["stress"].configure(style="KPIOk.TLabel")
            _refresh_skipped_table()
            n = len(session.cached_frames_rgb)
            slider_guard["updating"] = True
            slider.configure(from_=0, to=max(0, n - 1))
            slider.set(0)
            slider_guard["updating"] = False
            if n > 0:
                _show_step(0)
            else:
                img_label.configure(image="", text="Tüm kare çiftleri M01 kapısında atlandı (Karşılaştırma & Kayıtlar sekmesine bakın).")
                status_var.set("Geçerli kare çifti kalmadı; detaylar Kayıtlar sekmesinde.")
            return

        if msg_kind == "compare_done":
            rows = payload
            _set_busy(False)
            for row_id in cmp_tree.get_children():
                cmp_tree.delete(row_id)
            for r in rows:
                if not r.get("ok"):
                    cmp_tree.insert("", tk.END, values=(r["role_label"], "HATA", "-", "-", "-", "-", "-", "-"))
                    continue
                al_str = f"@{r['first_sustained_alarm_hour']}h" if r["first_sustained_alarm_hour"] is not None else "Normal"
                sha_str = f"{'OK ' if r['sha256_cli_gui_identical'] else 'FARK '}{r['cli_json_sha256'][:10]}"
                cmp_tree.insert(
                    "",
                    tk.END,
                    values=(
                        r["role_label"],
                        f"{r['valid_steps']} / {r['skipped_steps']}",
                        f"{r['mean_div_4d_per_h']:+.5f}",
                        f"%{r['mean_green_agreement_ratio'] * 100:.1f}",
                        f"%{r['mean_reliable_ratio'] * 100:.0f}",
                        f"{r['peak_phi_stress']:.2f} ({al_str})",
                        f"{r['runtime_seconds']:.2f}",
                        sha_str,
                    ),
                )
            notebook.select(tab_cmp)
            status_var.set("3 motor karşılaştırması tamamlandı.")
            return

        if msg_kind == "unexpected_error":
            _set_busy(False)
            status_var.set(f"Hata koruması: {payload}")
            messagebox.showwarning("M04 Hata Koruması", str(payload))

    def _run_analysis() -> None:
        if worker_state["busy"]:
            return
        _stop_playback()
        target_dir = Path(dir_var.get().strip())
        flow_m = engine_labels.get(engine_label_var.get(), "tvl1")
        ctrl_p = Path(ctrl_var.get().strip()) if ctrl_var.get().strip() else None
        _set_busy(True, f"Analiz ediliyor ({target_dir.name} · {engine_label_var.get()})")

        def _analysis_worker() -> None:
            try:
                w_sess = DesktopAnalysisSession(error_log_dir=project_root / "outputs" / "week9_gui_acceptance")
                res = w_sess.load_and_run_sequence(
                    target_dir,
                    flow_method=flow_m,  # type: ignore[arg-type]
                    seed=42,
                    max_cached_steps=52,
                    control_plant_dir=ctrl_p,
                )
                work_queue.put(("analysis_done", (w_sess, res)))
            except Exception as exc:
                work_queue.put(("unexpected_error", f"{type(exc).__name__}: {exc}"))

        threading.Thread(target=_analysis_worker, daemon=True).start()
        worker_state["poll_id"] = root.after(80, _poll_worker)

    def _on_preset(_evt: Any) -> None:
        sel = preset_cb.get()
        if sel in presets:
            p_path, c_path = presets[sel]
            dir_var.set(str(p_path))
            ctrl_var.set(str(c_path) if c_path is not None else "")
            if not worker_state["busy"]:
                _run_analysis()

    preset_cb.bind("<<ComboboxSelected>>", _on_preset)

    def _run_compare_3_engines() -> None:
        if worker_state["busy"]:
            return
        _stop_playback()
        pdir = Path(dir_var.get().strip())
        if not (pdir / "timestamps.csv").exists():
            messagebox.showwarning("M04 Giriş Uyarısı", f"Geçersiz bitki klasörü: {pdir}")
            return
        ctrl_p = Path(ctrl_var.get().strip()) if ctrl_var.get().strip() else None
        _set_busy(True, f"3 motor karşılaştırılıyor ({pdir.name})")

        def _compare_worker() -> None:
            try:
                rows = compare_multi_engine_on_sequence(
                    pdir,
                    project_root / "outputs" / "week9_gui_acceptance" / "gui_live_compare",
                    control_plant_dir=ctrl_p,
                    seed=42,
                    verify_parity=True,
                )
                work_queue.put(("compare_done", rows))
            except Exception as exc:
                work_queue.put(("unexpected_error", f"{type(exc).__name__}: {exc}"))

        threading.Thread(target=_compare_worker, daemon=True).start()
        worker_state["poll_id"] = root.after(80, _poll_worker)

    def _on_close() -> None:
        worker_state["closing"] = True
        _stop_playback()
        if worker_state["poll_id"] is not None:
            try:
                root.after_cancel(worker_state["poll_id"])
            except Exception:
                pass
            worker_state["poll_id"] = None
        root.destroy()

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
            messagebox.showinfo("Rapor Kaydedildi (F05)", f"Kaydedildi:\n{rep_path}\n\nSHA-256: {sha[:20]}...")
        except Exception as exc:
            messagebox.showwarning("Dışa Aktarım Hatası", str(exc))

    def _save_active_png() -> None:
        if not session.cached_frames_rgb:
            messagebox.showwarning("Uyarı", "Önce bir bitki serisi analiz edilmelidir.")
            return
        out_file = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG Görüntüsü", "*.png")],
            initialdir=str(project_root / "outputs"),
            initialfile="pc_gui_panel.png",
        )
        if not out_file:
            return
        frame_rgb, _, _ = session.get_frame_view(step_var.get())
        safe_imwrite(Path(out_file), cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR))
        messagebox.showinfo("Kaydedildi", f"Görüntü kaydedildi:\n{out_file}")

    btn_run.configure(command=_run_analysis)
    btn_cmp.configure(command=_run_compare_3_engines)
    btn_json.configure(command=_export_session)
    btn_png.configure(command=_save_active_png)

    ttk.Button(nav_frame, text="◀", style="Quiet.TButton", width=3, command=lambda: _show_step(max(0, step_var.get() - 1))).pack(
        side=tk.LEFT, padx=(0, 4)
    )
    play_btn = ttk.Button(nav_frame, text="▶ Oynat", style="Quiet.TButton", command=_toggle_play, width=10)
    play_btn.pack(side=tk.LEFT, padx=(0, 4))
    ttk.Button(
        nav_frame,
        text="▶",
        style="Quiet.TButton",
        width=3,
        command=lambda: _show_step(min(max(0, len(session.cached_frames_rgb) - 1), step_var.get() + 1)),
    ).pack(side=tk.LEFT, padx=(0, 10))
    slider.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
    slider.configure(command=_on_slider_move)
    ttk.Label(nav_frame, textvariable=step_badge_var, style="Muted.TLabel").pack(side=tk.RIGHT)

    root.bind("<Left>", lambda _e: _show_step(max(0, step_var.get() - 1)))
    root.bind("<Right>", lambda _e: _show_step(min(max(0, len(session.cached_frames_rgb) - 1), step_var.get() + 1)))
    root.bind("<space>", lambda _e: _toggle_play())
    root.protocol("WM_DELETE_WINDOW", _on_close)

    bottom_bar = ttk.Frame(root, style="App.TFrame", padding=(14, 2, 14, 8))
    bottom_bar.pack(fill=tk.X, side=tk.BOTTOM)
    ttk.Label(bottom_bar, textvariable=status_var, style="Footer.TLabel", anchor=tk.W).pack(side=tk.LEFT, fill=tk.X, expand=True)
    progress_bar = ttk.Progressbar(bottom_bar, mode="indeterminate", length=140, style="Clean.Horizontal.TProgressbar")
    progress_bar.pack(side=tk.RIGHT, padx=(8, 0))

    if (Path(init_dir) / "timestamps.csv").exists():
        root.after(120, _run_analysis)

    root.mainloop()
    return 0


def run_team_contract_integration_smoke_suite(seed: int = 42) -> dict[str, Any]:
    """M01 (Ahmed Taha) <-> M02 (Ahmet Eren) <-> M03/M04 (Sinan) tam ekip sözleşme entegrasyon duman testi."""
    rgb, mask = create_synthetic_rosette_base(192, 192, seed=seed)
    smp = generate_synthetic_pair(
        rgb, mask, SyntheticWarpParams(alpha=0.025, rotation_deg=2.0, gamma=1.18, composite_static_bg=True), sample_id="smoke_team"
    )
    pair = RawFramePair(
        dataset_name="team_smoke",
        plant_id="smoke_p01",
        img_t=smp.img_t,
        img_t1=smp.img_t1,
        timestamp_t_hours=0.0,
        timestamp_t1_hours=1.0,
        expected_period_hours=1.0,
        modality="RGB",
    )

    # 1) M01 (Ahmed Taha)
    m01_out = M01Preprocessor(M01Config(enable_alignment=False, pre_flow_roi_isolation=True)).process(pair)

    # 2) M02 (Ahmet Eren: FarnebackEngine, TVL1Engine soft, measure_motion, select_frame_step, reliability_map)
    o2_fb = FarnebackEngine(with_confidence=True).compute_flow(m01_out)
    o2_tv = TVL1Engine(with_confidence=True, confidence_mode="soft").compute_flow(m01_out)
    bgr1 = cv2.cvtColor(smp.img_t, cv2.COLOR_RGB2BGR)
    bgr2 = cv2.cvtColor(smp.img_t1, cv2.COLOR_RGB2BGR)
    mm = measure_motion(bgr1, bgr2, m01_out.mask_t > 0, m01_out.mask_t1 > 0, method="farneback", prealign=False)
    step_k, _ = select_frame_step([bgr1, bgr2, bgr2], [m01_out.mask_t > 0] * 3, max_step=2)
    rel_soft = reliability_map(o2_tv.displacement_px, -o2_tv.displacement_px, mode="soft")

    # 3) M03 (Sinan: KinematicAnalyzer, compute_divergence, compute_curl, stres.py)
    kin = KinematicAnalyzer(sigma=2.0)
    o3_sinan = kin.analyze(m01_out, o2_tv)
    div_map = compute_divergence(o2_tv.displacement_px, dt_hours=1.0)
    curl_map = compute_curl(o2_tv.displacement_px, dt_hours=1.0)
    h_ctrl = gunluk_buyume_hizi([100.0, 120.0, 144.0, 172.0, 206.0, 247.0])
    h_dr = gunluk_buyume_hizi([100.0, 118.0, 122.0, 124.0, 125.0, 126.0])
    al_growth = stres_alarmi(h_dr, h_ctrl)
    al_color = renk_alarmi(np.array([0.80, 0.80, 0.79, 0.78, 0.65, 0.55]), np.array([0.80, 0.80, 0.80, 0.80, 0.80, 0.80]))

    # 4) M04 (Sinan ExperimentReporterBase -> Ahmed Taha DesktopAnalysisSession)
    is_m04_subclass = issubclass(DesktopAnalysisSession, ExperimentReporterBase)

    checks = {
        "m01_valid_and_finite": bool(m01_out.is_valid and np.isfinite(m01_out.norm_img_t).all()),
        "m02_farneback_and_tvl1_soft_contract": bool(
            o2_fb.displacement_px.shape == (*m01_out.mask_t.shape, 2)
            and o2_tv.confidence_map.shape == m01_out.mask_t.shape
            and 0.0 <= float(rel_soft.min()) <= float(rel_soft.max()) <= 1.0
        ),
        "m02_measure_motion_and_adr02_step": bool("flow" in mm and step_k >= 1),
        "m03_sinan_kinematic_analyzer_contract": bool(
            np.isfinite(o3_sinan.mean_growth_rate)
            and div_map.shape == m01_out.mask_t.shape
            and curl_map.shape == m01_out.mask_t.shape
        ),
        "m03_sinan_stres_early_alarm_before_color": bool(al_growth is not None and al_color is not None and al_growth < al_color),
        "m04_experiment_reporter_base_contract": bool(is_m04_subclass),
    }
    return {
        "all_team_contracts_passed": all(checks.values()),
        "checks": checks,
        "sinan_m03_mean_growth_rate": round(float(o3_sinan.mean_growth_rate), 6),
        "sinan_m03_growth_alarm_day": al_growth,
        "sinan_m03_color_alarm_day": al_color,
        "adr02_selected_step_k": int(step_k),
    }


def run_unexpected_input_stress_battery(work_dir: Path, seed: int = 42) -> dict[str, Any]:
    """Bölüm 5.3 (03. Sistem, 04. Dayanıklılık) & Q02: 8 beklenmedik/bozuk girdi senaryosunda 0 çökme testi."""
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    base_rgb, base_mask = create_synthetic_rosette_base(160, 160, seed=seed + 90)
    valid_bgrs: list[np.ndarray] = []
    valid_msks: list[np.ndarray] = []
    for k in range(6):
        m_aff = cv2.getRotationMatrix2D((80.0, 80.0), 0.0, 1.0 + 0.025 * k).astype(np.float32)
        wr = cv2.warpAffine(base_rgb, m_aff, (160, 160), borderMode=cv2.BORDER_REPLICATE)
        wm = cv2.warpAffine(base_mask, m_aff, (160, 160), flags=cv2.INTER_NEAREST, borderValue=0)
        valid_bgrs.append(cv2.cvtColor(wr, cv2.COLOR_RGB2BGR))
        valid_msks.append(wm * 255)

    scenarios: list[dict[str, Any]] = []
    unhandled_total = 0

    def _run_scenario(name: str, fn: Any) -> None:
        nonlocal unhandled_total
        try:
            res = fn()
            scenarios.append({"scenario": name, "unhandled_exception": False, **res})
        except Exception as exc:
            unhandled_total += 1
            scenarios.append({"scenario": name, "passed": False, "unhandled_exception": True, "error": f"{type(exc).__name__}: {exc}"})

    # S1: timestamps.csv eksik klasör -> ERR_INVALID_DIRECTORY + error_dump.json
    def _s1() -> dict[str, Any]:
        d = work_dir / "s1_no_csv"
        d.mkdir(parents=True, exist_ok=True)
        safe_imwrite(d / "rgb_0000.png", valid_bgrs[0])
        sess = DesktopAnalysisSession(error_log_dir=d / "logs")
        out = sess.load_and_run_sequence(d, flow_method="farneback", seed=seed)
        ok = (not out["ok"]) and out["error"]["error_code"] == "ERR_INVALID_DIRECTORY" and Path(out["error"]["dump_file_path"]).exists()
        return {"passed": ok, "error_code": out.get("error", {}).get("error_code", ""), "valid_steps": 0, "skipped_steps": 0}

    # S2: Dizi ortasında 0-bayt ve bozuk baytlı PNG -> ERR_CORRUPT_INPUT yalıtımı + kalan geçerli kareler tamamlanır
    def _s2() -> dict[str, Any]:
        d = work_dir / "s2_corrupt_mid"
        write_standard_plant_sequence(d, valid_bgrs[:6], [0.0, 1.0, 2.0, 3.0, 4.0, 5.0])
        (d / "rgb_0002.png").write_bytes(b"")
        (d / "rgb_0004.png").write_bytes(b"NOT_A_VALID_PNG_BINARY_STREAM")
        sess = DesktopAnalysisSession(error_log_dir=d / "logs")
        out = sess.load_and_run_sequence(d, modality="RGB", expected_period_hours=1.0, flow_method="farneback", seed=seed)
        codes = [s["error_code"] for s in sess.skipped_steps_summary]
        ok = bool(out["ok"] and sess.report is not None and len(sess.report.steps) >= 1 and ERR_CORRUPT_INPUT in codes)
        return {"passed": ok, "error_codes": sorted(set(codes)), "valid_steps": len(sess.report.steps) if sess.report else 0, "skipped_steps": len(codes)}

    # S3: Karanlık gece karesi (<15) + LED aşırı pozlama beyaz flaş karesi (>=248) -> ERR_INVALID_FRAME
    def _s3() -> dict[str, Any]:
        d = work_dir / "s3_night_and_overexposed"
        frames = list(valid_bgrs[:5])
        frames[1] = np.full_like(frames[1], 3)     # Gece karesi
        frames[3] = np.full_like(frames[3], 254)   # Patlamış LED aşırı pozlama karesi
        write_standard_plant_sequence(d, frames, [0.0, 1.0, 2.0, 3.0, 4.0])
        sess = DesktopAnalysisSession(error_log_dir=d / "logs")
        out = sess.load_and_run_sequence(d, modality="RGB", expected_period_hours=1.0, flow_method="farneback", seed=seed)
        codes = [s["error_code"] for s in sess.skipped_steps_summary]
        reasons = " | ".join(s["reason"] for s in sess.skipped_steps_summary)
        ok = bool(out["ok"] and ERR_INVALID_FRAME in codes and ("Gece" in reasons) and ("pozlanm" in reasons))
        return {"passed": ok, "error_codes": sorted(set(codes)), "valid_steps": len(sess.report.steps) if sess.report else 0, "skipped_steps": len(codes)}

    # S4: Sırası karışık timestamps.csv + 6.25 saatlik veri boşluğu + 24sa eş-faz
    def _s4() -> dict[str, Any]:
        d = work_dir / "s4_shuffled_gap_24h"
        write_standard_plant_sequence(d, valid_bgrs[:6], [24.0, 0.0, 6.50, 0.25, 24.25, 6.75])
        rep = run_plant_mvp_sequence(d, dataset_name="s4", modality="RGB", expected_period_hours=0.25, flow_method="farneback", seed=seed)
        has_gap = any(s.had_preceding_night_gap for s in rep.steps)
        codes = [sk.error_code for sk in rep.skipped_steps]
        ok = bool(len(rep.steps) >= 2 and len(rep.isophase_24h_steps) >= 1 and has_gap and ERR_INVALID_FRAME in codes)
        return {"passed": ok, "error_codes": sorted(set(codes)), "valid_steps": len(rep.steps), "isophase_24h_pairs": len(rep.isophase_24h_steps), "skipped_steps": len(codes)}

    # S5: Dizi ortasında çözünürlük uyuşmazlığı (212x190 vs 160x160) -> ERR_RESOLUTION_MISMATCH yalıtımı
    def _s5() -> dict[str, Any]:
        d = work_dir / "s5_res_mismatch"
        write_standard_plant_sequence(d, valid_bgrs[:5], [0.0, 1.0, 2.0, 3.0, 4.0])
        safe_imwrite(d / "rgb_0002.png", cv2.resize(valid_bgrs[2], (190, 212), interpolation=cv2.INTER_LINEAR))
        sess = DesktopAnalysisSession(error_log_dir=d / "logs")
        out = sess.load_and_run_sequence(d, modality="RGB", expected_period_hours=1.0, flow_method="farneback", seed=seed)
        codes = [s["error_code"] for s in sess.skipped_steps_summary]
        ok = bool(out["ok"] and sess.report is not None and len(sess.report.steps) >= 2 and ERR_RESOLUTION_MISMATCH in codes)
        return {"passed": ok, "error_codes": sorted(set(codes)), "valid_steps": len(sess.report.steps) if sess.report else 0, "skipped_steps": len(codes)}

    # S6: Kare olmayan RGB (200x240) + yarı çözünürlüklü 16-bit derinlik (100x120) ve Z<=0 sensör delikleri
    def _s6() -> dict[str, Any]:
        d = work_dir / "s6_nonsquare_rgbd_holes"
        rect_bgrs = [cv2.resize(im, (240, 200), interpolation=cv2.INTER_LINEAR) for im in valid_bgrs[:4]]
        deps = []
        for idx_d in range(4):
            dep = np.full((100, 120), 520 + idx_d * 2, dtype=np.uint16)
            dep[40:55, 50:65] = 0  # Sensör deliği
            deps.append(dep)
        write_standard_plant_sequence(d, rect_bgrs, [0.0, 4.0, 8.0, 12.0], depth_frames=deps)
        sess = DesktopAnalysisSession(error_log_dir=d / "logs")
        out = sess.load_and_run_sequence(d, modality="RGB-D", expected_period_hours=4.0, flow_method="farneback", seed=seed)
        ok = bool(out["ok"] and sess.report is not None and len(sess.report.steps) == 3)
        return {"passed": ok, "valid_steps": len(sess.report.steps) if sess.report else 0, "skipped_steps": len(sess.skipped_steps_summary)}

    # S7: Kamera odak kayması (ağır blur sigma=6.5) + toprak köşelerinde yeşil yosun lekeleri
    def _s7() -> dict[str, Any]:
        moss_t = base_rgb.copy()
        moss_t1 = cv2.cvtColor(valid_bgrs[1], cv2.COLOR_BGR2RGB)
        cv2.circle(moss_t, (12, 12), 5, (35, 165, 42), -1)
        cv2.circle(moss_t1, (12, 12), 5, (35, 165, 42), -1)
        blurred_t = cv2.GaussianBlur(moss_t, (0, 0), sigmaX=6.5)
        blurred_t1 = cv2.GaussianBlur(moss_t1, (0, 0), sigmaX=6.5)
        p_blur = RawFramePair("s7", "blur_moss", blurred_t, blurred_t1, 0.0, 1.0, 1.0, modality="RGB")
        o1 = M01Preprocessor(M01Config(enable_alignment=False, pre_flow_roi_isolation=True)).process(p_blur)
        moss_rejected = bool(o1.mask_t[12, 12] == 0)
        blur_detected = bool(o1.diagnostics.get("blur_warning", 0.0) == 1.0)
        ok = bool(o1.is_valid and moss_rejected and blur_detected and np.isfinite(o1.norm_img_t).all())
        return {
            "passed": ok,
            "moss_rejected": moss_rejected,
            "blur_warning_flag": blur_detected,
            "focus_laplacian_var_t": round(float(o1.diagnostics.get("focus_laplacian_var_t", 0.0)), 3),
        }

    # S8: NaN / +Inf güvenlik duvarı (M01 + M04 error_dump.json)
    def _s8() -> dict[str, Any]:
        nan_img = base_rgb.astype(np.float32)
        nan_img[5, 5, 0] = np.nan
        m01_caught = False
        try:
            M01Preprocessor().process(RawFramePair("s8", "nan_p", nan_img, nan_img, 0.0, 1.0, 1.0))
        except CorruptInputError:
            m01_caught = True
        sess = DesktopAnalysisSession(error_log_dir=work_dir / "s8_logs")
        m04_caught = False
        try:
            sess.export_report({"mean_div": float("inf")}, work_dir / "s8_out")
        except CorruptInputError:
            m04_caught = True
        dump_ok = sess.last_error_dump is not None and Path(sess.last_error_dump.dump_file_path).exists()
        return {"passed": bool(m01_caught and m04_caught and dump_ok), "error_code": ERR_CORRUPT_INPUT}

    _run_scenario("S1_missing_timestamps_csv", _s1)
    _run_scenario("S2_corrupt_zero_byte_and_garbage_mid_sequence", _s2)
    _run_scenario("S3_night_and_led_overexposure_flash", _s3)
    _run_scenario("S4_6h_missing_gap_and_shuffled_timestamps", _s4)
    _run_scenario("S5_mid_sequence_resolution_mismatch", _s5)
    _run_scenario("S6_non_square_rgbd_size_mismatch_and_holes", _s6)
    _run_scenario("S7_camera_defocus_blur_and_soil_moss", _s7)
    _run_scenario("S8_nan_inf_payload_firewall", _s8)

    passed_count = sum(1 for s in scenarios if s.get("passed"))
    return {
        "total_scenarios": len(scenarios),
        "passed_scenarios": passed_count,
        "total_unhandled_exceptions": unhandled_total,
        "all_passed_zero_crashes": bool(passed_count == len(scenarios) and unhandled_total == 0),
        "scenarios": scenarios,
    }


def _evaluate_f01_on_heldout_test_splits(data_root: Path, splits_root: Path) -> dict[str, Any]:
    """F01 (mIoU >= 0.92, gama 1.38 parlaklık sapması <= %5) metriğini ayrılmış test bölmelerinde canlı ölçer."""
    proc = data_root / "processed"
    cfg = M01Config()
    proc_no_align = M01Preprocessor(replace(cfg, enable_alignment=False))

    def _eval_split_dataset(ds_name: str, manifest_name: str, expected_dt: float) -> dict[str, Any]:
        ds_dir = proc / ds_name
        sp_path = splits_root / manifest_name
        if not (ds_dir.exists() and sp_path.exists()):
            return {"available": False, "plants": []}
        test_ids = load_split_manifest(sp_path).test
        plant_rows: list[dict[str, Any]] = []
        for pid in test_ids:
            pdir = ds_dir / pid
            if not (pdir / "timestamps.csv").exists():
                continue
            ldr = PlantSequenceLoader(pdir, dataset_name=ds_name, expected_period_hours=expected_dt, modality="RGB-D" if ds_name == "komatsuna" else "RGB")
            mious: list[float] = []
            gdevs: list[float] = []
            for idx, rec in enumerate(ldr.records):
                rgb, _, gt = ldr._read_single(rec)
                if gt is not None and np.count_nonzero(gt) >= int(0.01 * gt.size):
                    pred = segment_plant_roi(rgb, modality="RGB", config=cfg)
                    mious.append(compute_miou(pred, gt))
                    if idx % 3 == 0:
                        g_img = np.clip(np.power(rgb.astype(np.float32) / 255.0, 1.38) * 255.0, 0, 255).astype(np.uint8)
                        try:
                            out_g = proc_no_align.process(
                                RawFramePair(ds_name, pid, rgb, g_img, 0.0, expected_dt, expected_dt, modality="RGB")
                            )
                            gdevs.append(float(out_g.diagnostics["brightness_dev_pct"]))
                        except InvalidFrameError:
                            pass
            if mious:
                plant_rows.append(
                    {
                        "dataset": ds_name,
                        "plant_id": pid,
                        "mean_miou": round(float(np.mean(mious)), 4),
                        "gamma_138_dev_pct": round(float(np.mean(gdevs)), 3) if gdevs else 0.0,
                    }
                )
        return {
            "available": bool(plant_rows),
            "mean_miou": round(float(np.mean([r["mean_miou"] for r in plant_rows])), 4) if plant_rows else 0.0,
            "mean_gamma_dev_pct": round(float(np.mean([r["gamma_138_dev_pct"] for r in plant_rows])), 3) if plant_rows else 0.0,
            "plants": plant_rows,
        }

    ab = _eval_split_dataset("aberystwyth", "aberystwyth_20pots_split.json", 0.25)
    kom = _eval_split_dataset("komatsuna", "komatsuna_5plants_split.json", 4.0)
    all_plants = ab.get("plants", []) + kom.get("plants", [])
    macro_miou = round(float(np.mean([p["mean_miou"] for p in all_plants])), 4) if all_plants else 0.0
    macro_gdev = round(float(np.mean([p["gamma_138_dev_pct"] for p in all_plants])), 3) if all_plants else 0.0
    return {
        "aberystwyth_test": ab,
        "komatsuna_test": kom,
        "combined_heldout_test_macro_miou": macro_miou,
        "combined_heldout_test_gamma_dev_pct": macro_gdev,
        "passed_f01": bool(macro_miou >= 0.92 and macro_gdev <= 5.0),
    }


def evaluate_simultaneous_f01_q02_acceptance_gate(
    data_root: Path,
    out_dir: Path,
    seed: int = 42,
) -> dict[str, Any]:
    """Bölüm 5.3 (05. Kabul Testi): Ayrılmış test kümesinde F01–F05 ve Q01–Q02 eşiklerini eşzamanlı doğrular."""
    data_root = Path(data_root)
    splits_root = data_root / "splits"
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    proc = data_root / "processed"

    # 1) F01: Held-out test GT maskeleri (Aberystwyth test + KOMATSUNA test)
    print("  -> [1/6] F01 Ayrılmış test GT maskeleri (Aberystwyth + KOMATSUNA) ölçülüyor...", flush=True)
    f01_res = _evaluate_f01_on_heldout_test_splits(data_root, splits_root)

    # 2) F02 & F03: Ayrılmış Aberystwyth test yapraklarında T-VER-01 + 4-grup Poligonal Green (>= %95)
    print("  -> [2/6] F02 & F03 T-VER-01 (TV-L1 + R03 DIS) ve 4-grup çapraz genelleme ölçülüyor...", flush=True)
    ab_dir = proc / "aberystwyth"
    ab_split = splits_root / "aberystwyth_20pots_split.json"
    test_leaves: list[tuple[str, np.ndarray, np.ndarray]] = []
    if ab_dir.exists() and ab_split.exists():
        for pid in load_split_manifest(ab_split).test:
            pdir = ab_dir / pid
            if not (pdir / "timestamps.csv").exists():
                continue
            ldr = PlantSequenceLoader(pdir, dataset_name="aberystwyth", expected_period_hours=0.25)
            for rec in ldr.records:
                rgb, _, gt = ldr._read_single(rec)
                if gt is not None and np.count_nonzero(gt) >= int(0.015 * gt.size):
                    test_leaves.append((f"{pid}_{rec.frame_id}", rgb, gt))
    if not test_leaves:
        rgb_s, msk_s = create_synthetic_rosette_base(256, 256, seed=seed)
        test_leaves = [("synth_fallback", rgb_s, msk_s)]

    # 1b) Q01: 1024x1024 HD gecikme (3 motorun tamamı aynı M01 -> M02 -> M03 uçtan uca benchmark ile ölçülür)
    print("  -> [1b/6] Q01 1024x1024 HD gecikme (Farnebäck, TV-L1, R03 DIS uçtan uca) ölçülüyor...", flush=True)
    hd_ref = test_leaves[0][1]
    q01_fb = benchmark_q01_hd_latency(hd_ref, hd_ref, num_runs=3, flow_method="farneback")
    q01_tv = benchmark_q01_hd_latency(hd_ref, hd_ref, num_runs=3, flow_method="tvl1")
    q01_dis = benchmark_q01_hd_latency(hd_ref, hd_ref, num_runs=3, flow_method="r03_dis")

    rng = np.random.default_rng(seed)
    t_ver_samples = []
    for idx in range(12):
        _, rgb_l, msk_l = test_leaves[idx % len(test_leaves)]
        if idx < 6:
            prm = SyntheticWarpParams(alpha=(0.01, 0.025, 0.04)[idx % 3], rotation_deg=0.0, tilt_deg=0.0, gamma=1.0, composite_static_bg=True)
        else:
            prm = SyntheticWarpParams(
                alpha=(0.015, 0.025, 0.04)[idx % 3],
                rotation_deg=float(rng.choice([-1.0, 1.0]) * rng.uniform(3.8, 4.8)),
                tilt_deg=float(rng.uniform(3.8, 4.6)),
                gamma=float(rng.choice([0.82, 1.24])),
                composite_static_bg=True,
            )
        t_ver_samples.append(generate_synthetic_pair(rgb_l, msk_l, prm, sample_id=f"w9_acc_{idx:02d}"))

    m01_iso = M01Preprocessor(M01Config(enable_alignment=False, pre_flow_roi_isolation=True))
    tvl1_acc = evaluate_m02_engine_on_samples(TVL1Engine(with_confidence=True, confidence_mode="soft"), t_ver_samples, preprocessor=m01_iso)
    dis_acc = evaluate_m02_engine_on_samples(R03DisOpticalFlowEngine(with_confidence=True), t_ver_samples, preprocessor=m01_iso)
    cross_4g = run_cross_dataset_generalization_benchmark(data_root, splits_root)

    g1_green = float(cross_4g["group1_aberystwyth_rgb_test"]["mean_green_agreement_ratio"])
    g2_green = float(cross_4g["group2_komatsuna_4d_rgbd_test"].get("mean_green_agreement_ratio", 0.0))
    g3_green = float(cross_4g["group3_oppd_and_real_maize_drought_test"]["oppd_mean_green_agreement"])
    g4_active_greens = [
        float(s["mean_green_agreement_ratio"])
        for s in cross_4g["group4_chronoroot_nir_test"].get("sequences", [])
        if s.get("valid_nir_steps", 0) > 0
    ]
    g4_green = float(np.mean(g4_active_greens)) if g4_active_greens else 0.0
    min_4g_green = min([v for v in (g1_green, g2_green, g3_green, g4_green) if v > 0.0], default=0.0)

    # 3) F04: KOMATSUNA 4B test kuraklık + Gerçek Zenodo 10991581 mısır test çifti
    print("  -> [3/6] F04 KOMATSUNA 4B test kuraklık & gerçek Zenodo 10991581 mısır doğrulanıyor...", flush=True)
    dr_ctrl = proc / "controlled_drought_week6" / "komatsuna_p01_control"
    dr_st = proc / "controlled_drought_week6" / "komatsuna_p01_drought"
    kom_drought = evaluate_dual_mode_drought_pair(
        dr_ctrl,
        dr_st,
        dataset_name="komatsuna_test_f04",
        modality="RGB-D",
        expected_period_hours=4.0,
        stress_onset_gt_hours=112.0,
        flow_method="tvl1",
    )
    maize_res = evaluate_real_maize_drought_validation(proc / "maize_sideview_real")
    maize_test = maize_res.get("pairs", {}).get("test_central_reliable_pair", {})

    # 4) F05: 3-Motor CLI-GUI SHA-256 eşliği + 4-Grup Hazır Seri Duman + Uçtan Uca Tkinter Çizim Süresi
    print("  -> [4/6] F05 3-motor SHA-256 eşliği, 4-grup hazır seriler ve uçtan uca Tkinter çizim ölçülüyor...", flush=True)
    kom_test_dir = proc / "komatsuna" / "komatsuna_p01"
    multi_eng = compare_multi_engine_on_sequence(
        kom_test_dir,
        out_dir / "multi_engine_parity",
        seed=seed,
        verify_parity=True,
    )

    preset_checks: list[dict[str, Any]] = []
    preset_targets = [
        ("Grup1_Aberystwyth_RGB", proc / "aberystwyth" / "psi_tray01_pot_11", None),
        ("Grup2_KOMATSUNA_4D_Drought", dr_st, dr_ctrl),
        ("Grup3_Maize_NGB_Real", proc / "maize_sideview_real" / "maize_t01_p02_drought", proc / "maize_sideview_real" / "maize_t01_p03_control"),
        ("Grup3_OPPD_Drought", proc / "oppd_unl" / "oppd_g2_1COMF__c65f17ed-eade", None),
        ("Grup4_ChronoRoot_NIR", proc / "chronoroot_cvppp" / "rpi15_2026-08-06_10-45-00_cam2", None),
    ]
    drought_preview_session: DesktopAnalysisSession | None = None
    for tag, pdir, cdir in preset_targets:
        if not (pdir / "timestamps.csv").exists():
            continue
        p_work = out_dir / "preset_parity" / tag
        # 1) Salt CLI oturumu (render_cache=False; kanonik JSON/CSV kontrol klasöründen bağımsızdır)
        sess_cli_p = DesktopAnalysisSession(error_log_dir=p_work)
        out_cli_p = sess_cli_p.load_and_run_sequence(
            pdir, flow_method="tvl1", seed=seed, render_cache=False
        )
        # 2) Etkileşimli PC GUI oturumu (render_cache=True + varsa kontrol referanslı stres eğrisi)
        sess_gui_p = DesktopAnalysisSession(error_log_dir=p_work)
        out_gui_p = sess_gui_p.load_and_run_sequence(
            pdir,
            flow_method="tvl1",
            seed=seed,
            control_plant_dir=cdir,
            max_cached_steps=40 if tag == "Grup2_KOMATSUNA_4D_Drought" else 8,
            render_cache=True,
        )
        sha_same = False
        cli_sha = ""
        if out_cli_p["ok"] and out_gui_p["ok"]:
            cj = sess_cli_p.export_current_session(p_work / "cli_export")
            gj = sess_gui_p.export_current_session(p_work / "gui_export")
            cc = p_work / "cli_export" / "mvp_timeseries_metrics.csv"
            gc = p_work / "gui_export" / "mvp_timeseries_metrics.csv"
            cli_sha = compute_file_sha256(cj)
            gui_sha = compute_file_sha256(gj)
            sha_same = bool(cli_sha == gui_sha and (not cc.exists() or compute_file_sha256(cc) == compute_file_sha256(gc)))
        if tag == "Grup2_KOMATSUNA_4D_Drought" and out_gui_p["ok"]:
            drought_preview_session = sess_gui_p
        preset_checks.append(
            {
                "preset": tag,
                "ok": bool(out_gui_p["ok"]),
                "profile": out_gui_p.get("metadata", {}).get("profile_label", ""),
                "valid_steps": out_gui_p.get("metadata", {}).get("valid_steps", 0),
                "skipped_steps": out_gui_p.get("metadata", {}).get("skipped_steps", 0),
                "cached_frames": out_gui_p.get("metadata", {}).get("cached_frames", 0),
                "green_agreement": out_gui_p.get("metadata", {}).get("mean_green_agreement_ratio", 0.0),
                "peak_phi_stress": out_gui_p.get("metadata", {}).get("peak_phi_stress", 0.0),
                "sha256_100pct_identical": sha_same,
                "cli_json_sha256": cli_sha,
            }
        )

    # Giydirilmiş 4-panel GUI önizlemesi ve gerçek Tkinter uçtan uca çizim gecikmesi ölçümü
    if drought_preview_session is None or not drought_preview_session.cached_frames_rgb:
        drought_preview_session = DesktopAnalysisSession(error_log_dir=out_dir)
        drought_preview_session.load_and_run_sequence(kom_test_dir, flow_method="tvl1", seed=seed)

    dressed_png = out_dir / "week9_pc_gui_v2_dressed_dashboard.png"
    n_prev = len(drought_preview_session.cached_frames_rgb)
    # Kuraklık serisinde alarmın net göründüğü geç adımı (veya orta kareyi) seç
    pick_idx = min(n_prev - 1, max(0, int(round(0.75 * (n_prev - 1))))) if n_prev > 0 else 0
    if n_prev > 0:
        fr_rgb, _, _ = drought_preview_session.get_frame_view(pick_idx)
        safe_imwrite(dressed_png, cv2.cvtColor(fr_rgb, cv2.COLOR_RGB2BGR))

    tk_latency = benchmark_tkinter_end_to_end_render_latency(drought_preview_session, num_cycles=1, use_ppm_fallback=False)
    tk_latency_ppm = benchmark_tkinter_end_to_end_render_latency(drought_preview_session, num_cycles=1, use_ppm_fallback=True)

    # 5) Q02 & Ekip Sözleşme Duman Testi (Q01 termal kısıtsız olarak [1b/6] aşamasında ölçüldü)
    print("  -> [5/6] Q02 8-senaryolu stres bataryası ve ekip M01-M04 sözleşme duman testi çalışıyor...", flush=True)
    stress_battery = run_unexpected_input_stress_battery(out_dir / "stress_battery_work", seed=seed)
    team_smoke = run_team_contract_integration_smoke_suite(seed=seed)

    all_3_eng_parity = all(r.get("ok") and r.get("sha256_cli_gui_identical") for r in multi_eng)
    all_presets_ok = all(p["ok"] and p["sha256_100pct_identical"] and p["cached_frames"] > 0 for p in preset_checks)

    matrix = [
        AcceptanceGateRow(
            code="F01",
            requirement="Arka Plan İzolasyonu ve Aydınlatma Normalizasyonu",
            target_threshold="mIoU >= 0.92; gama parlaklık sapması <= %5.0",
            measured_value=f"Birleşik test mIoU={f01_res['combined_heldout_test_macro_miou']:.4f} (Ab={f01_res['aberystwyth_test']['mean_miou']:.4f}, Kom={f01_res['komatsuna_test']['mean_miou']:.4f}); gama sapması=%{f01_res['combined_heldout_test_gamma_dev_pct']:.3f}",
            dataset_or_scope="Aberystwyth test + KOMATSUNA test GT Maskeleri",
            passed=bool(f01_res["passed_f01"]),
            transparency_note="komatsuna_p01 sol kenarındaki yeşil hidroponik boru (mIoU=0.9122) test sızıntısı yapmamak için değiştirilmeden şeffaf raporlandı.",
        ),
        AcceptanceGateRow(
            code="F02",
            requirement="Yoğun Elastik Optik Akış ve 4B Sahne Akışı",
            target_threshold="Saf EPE <= 0.20 px (>= %75 düşüş); Birleşik EPE <= 1.25 px",
            measured_value=(
                f"TV-L1: Saf={tvl1_acc.pure_growth_mean_epe_px:.4f}px (-%{tvl1_acc.pure_growth_epe_reduction_pct:.1f}), "
                f"Birleşik={tvl1_acc.combined_tilt_mean_epe_px:.4f}px | "
                f"DIS: Saf={dis_acc.pure_growth_mean_epe_px:.4f}px, Birleşik={dis_acc.combined_tilt_mean_epe_px:.4f}px"
            ),
            dataset_or_scope="Ayrılmış Aberystwyth test (T-VER-01, seed=42)",
            passed=bool(
                tvl1_acc.passed_f02_pure_epe
                and tvl1_acc.passed_f02_combined_epe
                and dis_acc.passed_f02_pure_epe
                and dis_acc.passed_f02_combined_epe
            ),
            transparency_note="GPU/PyTorch bulunmayan CPU ortamında R03 B-Planı (DIS) ve Yöntem A (TV-L1) eşzamanlı doğrulandı.",
        ),
        AcceptanceGateRow(
            code="F03",
            requirement="Kinematik Büyüme (Diverjans) ve Poligonal Green Uyumu",
            target_threshold="Bağıl Div MAE <= %5.0; Poligonal Green uyumu >= %95.0",
            measured_value=(
                f"TV-L1 MAE=%{tvl1_acc.pure_growth_mean_div_mae_pct:.2f}, "
                f"DIS MAE=%{dis_acc.pure_growth_mean_div_mae_pct:.2f}; "
                f"4-Grup Green: %{g1_green*100:.2f} / %{g2_green*100:.2f} / %{g3_green*100:.2f} / %{g4_green*100:.2f}"
            ),
            dataset_or_scope="Sentetik T-VER-01 + 4 Uluslararası Benchmark test",
            passed=bool(tvl1_acc.passed_f03_divergence_mae and dis_acc.passed_f03_divergence_mae and min_4g_green >= 0.95),
            transparency_note="ChronoRoot rpi7_cam3 düşük alanlı (<%0.1) 2 adım M01 fail-safe ile şeffaf atlandı; aktif 2 test plakası ort. %99.10.",
        ),
        AcceptanceGateRow(
            code="F04",
            requirement="Sirkadiyen Anomali ve Erken Kuraklık Stres Tespiti",
            target_threshold="ExG/LAB sararmasından >= 24 sa erken tespit; F1 >= 0.88",
            measured_value=f"KOMATSUNA test: +{kom_drought.lead_time_gain_hours:.1f} sa (F1={kom_drought.classification_f1:.4f}) | Gerçek Mısır test: +{maize_test.get('early_detection_lead_hours', 0.0):.1f} sa (+{maize_test.get('early_detection_lead_days', 0)} gün)",
            dataset_or_scope="KOMATSUNA 4B test + Zenodo 10991581 Mısır test",
            passed=bool(
                kom_drought.passed_24h_early_detection
                and kom_drought.passed_f1_ge_088
                and maize_test.get("passed_f04_ge_24h_early_detection")
            ),
            transparency_note="komatsuna_p03 geç evre saksı doygunluğu Hafta 7 R06 ile kurtarılmış (F1=0.8158, 5 kontrol uyarısı şeffaf raporlu).",
        ),
        AcceptanceGateRow(
            code="F05",
            requirement="Masaüstü Analiz Arayüzü (PC GUI) & CLI Tekrarlanabilirliği",
            target_threshold="CLI-GUI %100 SHA-256 eşliği; kare geçişi p95 <= 200 ms",
            measured_value=f"3-Motor & 4-Grup SHA-256=%100; Önbellek p95={tk_latency['cache_lookup_p95_ms']:.3f} ms; Uçtan Uca Tk Çizim p95={tk_latency['tk_end_to_end_render_p95_ms']:.2f} ms (max={tk_latency['tk_end_to_end_render_max_ms']:.2f} ms)",
            dataset_or_scope="4 Benchmark Grubu (5 Hazır Seri) + 3 Motor (seed=42)",
            passed=bool(all_3_eng_parity and all_presets_ok and tk_latency["passed_f05_le_200ms"] and tk_latency_ppm["passed_f05_le_200ms"]),
            transparency_note=f"Hem PIL.ImageTk (p95={tk_latency['tk_end_to_end_render_p95_ms']:.2f} ms) hem sıfır-bağımlılıklı PPM P6 (p95={tk_latency_ppm['tk_end_to_end_render_p95_ms']:.2f} ms) uçtan uca ölçüldü.",
        ),
        AcceptanceGateRow(
            code="Q01",
            requirement="İşlem Süresi (1024x1024 HD Gecikme Kısıtı)",
            target_threshold="1024x1024 kare çifti p95 <= 1.80 sn/çift",
            measured_value=f"Farnebäck p95={q01_fb['p95_seconds_per_pair']:.3f} sn; TV-L1 p95={q01_tv['p95_seconds_per_pair']:.3f} sn; R03 DIS p95={q01_dis['p95_seconds_per_pair']:.3f} sn",
            dataset_or_scope=f"1024x1024 HD ({q01_tv['hardware']['cpu_model']})",
            passed=bool(q01_fb["passed_q01_le_1_8s"] and q01_tv["passed_q01_le_1_8s"] and q01_dis["passed_q01_le_1_8s"]),
            transparency_note="Ölçüm donanımı rapora otomatik kaydedilir; düşük güçlü CPU'larda hızlı Farnebäck / R03 DIS motoru seçilebilir.",
        ),
        AcceptanceGateRow(
            code="Q02",
            requirement="Hata Dayanıklılığı ve Beklenmedik Girdi Güvenliği",
            target_threshold="0 çökme (unhandled exception = 0); yapılandırılmış hata kodu",
            measured_value=f"{stress_battery['passed_scenarios']}/{stress_battery['total_scenarios']} stres senaryosu geçti (0 çökme); Ekip M01-M04 duman={team_smoke['all_team_contracts_passed']}",
            dataset_or_scope="8 Beklenmedik/Bozuk Girdi Senaryosu (S1..S8) + Ekip M01-M04",
            passed=bool(stress_battery["all_passed_zero_crashes"] and team_smoke["all_team_contracts_passed"]),
            transparency_note="Dizi ortasındaki 0-bayt/bozuk PNG, LED aşırı pozlama ve çözünürlük uyuşmazlığı seriyi durdurmadan skipped_steps listesine alınır.",
        ),
    ]

    all_passed = all(row.passed for row in matrix)
    return {
        "week": 9,
        "milestone": "8-9. Hafta 2. & Tamamlayici Iterasyon: Giydirilmis PC GUI v2, Uctan Uca Tk Cizim Olcumu, 8-Senaryolu Stres Bataryasi ve Eszamanli F01-Q02 Kabul Kapisi",
        "seed": seed,
        "all_gates_passed": all_passed,
        "acceptance_matrix_f01_q02": [asdict(r) for r in matrix],
        "f01_heldout_test_details": f01_res,
        "f05_multi_engine_comparison_komatsuna_test": multi_eng,
        "f05_all_4_groups_preset_parity": preset_checks,
        "f05_tkinter_end_to_end_render_latency_pil": tk_latency,
        "f05_tkinter_end_to_end_render_latency_ppm": tk_latency_ppm,
        "q01_hd_1024_latency": {
            "farneback": q01_fb,
            "tvl1": q01_tv,
            "r03_dis": q01_dis,
        },
        "unexpected_input_stress_battery": stress_battery,
        "team_contract_integration_smoke": team_smoke,
        "dressed_dashboard_preview_png": str(dressed_png),
    }
