"""Harici (Dışarıdan) Veri İçe Aktarma, Otomatik Δt Algılama ve Günlük Kuraklık Stres Alarmı Testleri.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from m01.schema import safe_imwrite, write_standard_plant_sequence
from verification.external_validation import import_external_folder_or_video_to_schema
from verification.mvp_pipeline import compute_file_sha256
from verification.synthetic_simulator import create_synthetic_rosette_base
from verification.week8_pc_gui_session import DesktopAnalysisSession


def _make_rosette_frames(
    num_frames: int,
    scales: list[float],
    seed: int = 701,
    size: int = 180,
) -> list[np.ndarray]:
    base_rgb, _ = create_synthetic_rosette_base(size, size, seed=seed)
    frames: list[np.ndarray] = []
    cx, cy = size * 0.5, size * 0.5
    for k in range(num_frames):
        sc = float(scales[k])
        m_aff = cv2.getRotationMatrix2D((cx, cy), 0.0, sc).astype(np.float32)
        wr = cv2.warpAffine(base_rgb, m_aff, (size, size), borderMode=cv2.BORDER_REPLICATE)
        frames.append(cv2.cvtColor(wr, cv2.COLOR_RGB2BGR))
    return frames


def test_import_external_raw_images_and_video_auto_dt_detection(tmp_path: Path) -> None:
    """Ham .jpg klasörü ve .avi videosu standart şemaya aktarılıp expected_period_hours=None ile otomatik Δt algılanmalı."""
    raw_dir = tmp_path / "my_phone_photos"
    raw_dir.mkdir(parents=True, exist_ok=True)
    bgrs = _make_rosette_frames(5, [1.00, 1.03, 1.06, 1.09, 1.12], seed=711)
    for i, bgr in enumerate(bgrs):
        safe_imwrite(raw_dir / f"IMG_{i:03d}.jpg", bgr)

    std_img_dir = tmp_path / "external_imported_photos"
    info_img = import_external_folder_or_video_to_schema(
        raw_dir,
        std_img_dir,
        dt_hours=6.0,
        max_frames=10,
        max_dim=320,
        condition="control",
    )
    assert info_img["source_kind"] == "image_folder"
    assert info_img["num_frames"] == 5
    assert abs(info_img["dt_hours"] - 6.0) < 1e-3

    # expected_period_hours=None iken eski sabit 0.25sa yüzünden kare atlanmamalı; 6.0sa otomatik algılanmalı
    sess_img = DesktopAnalysisSession(error_log_dir=tmp_path / "logs_img")
    out_img = sess_img.load_and_run_sequence(std_img_dir, flow_method="farneback", seed=42, render_cache=False)
    assert out_img["ok"] is True
    assert out_img["metadata"]["valid_steps"] >= 3
    assert out_img["metadata"]["skipped_steps"] == 0

    # Video (.avi) içe aktarma testi
    vid_path = tmp_path / "external_timelapse.avi"
    writer = cv2.VideoWriter(str(vid_path), cv2.VideoWriter_fourcc(*"MJPG"), 5.0, (180, 180))
    assert writer.isOpened()
    for bgr in bgrs:
        writer.write(bgr)
    writer.release()

    std_vid_dir = tmp_path / "external_imported_video"
    info_vid = import_external_folder_or_video_to_schema(
        vid_path,
        std_vid_dir,
        dt_hours=6.0,
        max_frames=5,
        max_dim=320,
        condition="control",
    )
    assert info_vid["source_kind"] == "video"
    assert info_vid["num_frames"] == 5
    sess_vid = DesktopAnalysisSession(error_log_dir=tmp_path / "logs_vid")
    out_vid = sess_vid.load_and_run_sequence(std_vid_dir, flow_method="farneback", seed=42, render_cache=False)
    assert out_vid["ok"] is True
    assert out_vid["metadata"]["valid_steps"] >= 3


def test_external_daily_drought_wilting_triggers_sustained_stress_alarm_and_sha256_parity(tmp_path: Path) -> None:
    """Günlük (Δt=24sa) büzülen/solan harici bitki vs büyüyen kontrol: kalıcı stres alarmı, 0 yanlış alarm ve %100 SHA-256."""
    n = 8
    hrs = [float(i * 24.0) for i in range(n)]
    # Sağlıklı kontrol: her gün kararlı büyüme (+%4/gün)
    ctrl_scales = [1.00 * (1.04**i) for i in range(n)]
    # Kuraklık bitkisi: ilk 2 gün büyüme, sonra belirgin solma/büzülme (-%4.5/gün)
    drought_scales = [1.00, 1.04, 1.07, 1.03, 0.98, 0.93, 0.88, 0.84]

    c_dir = write_standard_plant_sequence(
        tmp_path / "external_daily_control",
        _make_rosette_frames(n, ctrl_scales, seed=721),
        hrs,
        condition="control",
    )
    d_dir = write_standard_plant_sequence(
        tmp_path / "external_daily_drought",
        _make_rosette_frames(n, drought_scales, seed=721),
        hrs,
        condition="drought",
    )

    sess_cli = DesktopAnalysisSession(error_log_dir=tmp_path / "logs_cli")
    out_cli = sess_cli.load_and_run_sequence(
        d_dir, flow_method="farneback", seed=42, control_plant_dir=c_dir, render_cache=False
    )
    assert out_cli["ok"] is True
    md = out_cli["metadata"]
    assert md["valid_steps"] == n - 1
    assert md["peak_phi_stress"] >= 1.65
    assert md["first_sustained_alarm_hour"] is not None
    # 2-fazlı davranış: ilk sağlıklı büyüme adımlarında (Faz 1) alarm çalmamalı, kuruma fazında (Faz 2) çalmalı
    al_flags = sess_cli.stress_summary["is_alarm"]
    assert al_flags[0] is False and al_flags[1] is False
    assert float(md["first_sustained_alarm_hour"]) >= 72.0

    # CLI == GUI %100 SHA-256 eşliği
    j_cli = sess_cli.export_current_session(tmp_path / "exp_cli")
    sess_gui = DesktopAnalysisSession(error_log_dir=tmp_path / "logs_gui")
    out_gui = sess_gui.load_and_run_sequence(
        d_dir, flow_method="farneback", seed=42, control_plant_dir=c_dir, max_cached_steps=6
    )
    assert out_gui["ok"] is True
    j_gui = sess_gui.export_current_session(tmp_path / "exp_gui")
    assert compute_file_sha256(j_cli) == compute_file_sha256(j_gui)

    # Sağlıklı kontrol tekil koşuda yanlış kalıcı alarm üretmemeli
    sess_ctrl = DesktopAnalysisSession(error_log_dir=tmp_path / "logs_ctrl")
    out_ctrl = sess_ctrl.load_and_run_sequence(c_dir, flow_method="farneback", seed=42, render_cache=False)
    assert out_ctrl["ok"] is True
    assert out_ctrl["metadata"]["first_sustained_alarm_hour"] is None


def test_gui_background_worker_thread_keeps_tk_event_loop_responsive(tmp_path: Path) -> None:
    """PC GUI v2 arka plan iş parçacığı çalışırken Tk olay döngüsü donmadan aktif kalmalı ve görseli ana iş parçacığında çizmeli."""
    import queue
    import threading
    import time
    import tkinter as tk
    from tkinter import ttk

    from verification.week9_pc_gui_and_acceptance import rgb_array_to_tk_photoimage

    seq_dir = write_standard_plant_sequence(
        tmp_path / "external_tk_bg_seq",
        _make_rosette_frames(5, [1.00, 1.03, 1.06, 1.09, 1.12], seed=731),
        [0.0, 4.0, 8.0, 12.0, 16.0],
        condition="control",
    )
    q: queue.Queue[tuple[DesktopAnalysisSession, dict]] = queue.Queue()

    def _worker() -> None:
        w_sess = DesktopAnalysisSession(error_log_dir=tmp_path / "bg_logs")
        res = w_sess.load_and_run_sequence(seq_dir, flow_method="farneback", seed=42, max_cached_steps=4)
        q.put((w_sess, res))

    root = tk.Tk()
    try:
        root.withdraw()
        pbar = ttk.Progressbar(root, mode="indeterminate")
        pbar.pack()
        lbl = ttk.Label(root)
        lbl.pack()
        pbar.start(12)

        t = threading.Thread(target=_worker, daemon=True)
        t.start()

        ui_ticks = 0
        got = None
        deadline = time.perf_counter() + 30.0
        while time.perf_counter() < deadline:
            root.update_idletasks()
            root.update()
            ui_ticks += 1
            try:
                got = q.get_nowait()
                break
            except queue.Empty:
                time.sleep(0.01)

        pbar.stop()
        assert got is not None
        assert ui_ticks >= 1
        w_sess, res = got
        assert res["ok"] is True
        assert len(w_sess.cached_frames_rgb) == 4
        frame_rgb, _, _ = w_sess.get_frame_view(0)
        photo, _ = rgb_array_to_tk_photoimage(frame_rgb, tk, master=root)
        lbl.configure(image=photo)
        root.update_idletasks()
        assert photo is not None
    finally:
        root.destroy()


if __name__ == "__main__":
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
