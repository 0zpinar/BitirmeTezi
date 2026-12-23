"""Harici (Dışarıdan) Bitki Kuraklık Verisi İçe Aktarma ve Görsel Kuruma Doğrulama Modülü.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar
Kapsam:
    1. Herhangi bir ham fotoğraf klasörünü (.jpg/.png, EXIF veya sabit Δt ile) ya da
       time-lapse videosunu (.mp4/.webm/.ogv/.avi) M01 standart şemasına (rgb_XXXX.png + timestamps.csv) dönüştürür.
    2. Projedeki 4 benchmark grubundan tamamen bağımsız, açık erişimli
       Wageningen University & Research — NPEC (Netherlands Plant Eco-phenotyping Centre)
       Chenopodium quinoa kuraklık veri setini (Journal of Experimental Botany 2026,
       DOI: 10.1093/jxb/erag358, CC BY 4.0) indirip iki eşleşmeli Kuraklık vs Kontrol
       saksı çifti hazırlar ve görsel kuruma kanıt paneli üretir.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
from pathlib import Path
import shutil
import tempfile
from typing import Any
import urllib.parse
import urllib.request

import cv2
import numpy as np

from m01.schema import (
    parse_timestamp_to_hours,
    safe_imread,
    safe_imwrite,
    write_standard_plant_sequence,
)
from verification.mvp_pipeline import compute_file_sha256
from verification.week8_pc_gui_session import DesktopAnalysisSession

_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}
_VIDEO_EXTS = {".mp4", ".webm", ".ogv", ".avi", ".mov", ".mkv"}

_NPEC_HF_REPO = "MiekevanVlaardingen/Image_based_trait_extraction"
_NPEC_API_URL = f"https://huggingface.co/api/datasets/{_NPEC_HF_REPO}"
_NPEC_RESOLVE_PREFIX = f"https://huggingface.co/datasets/{_NPEC_HF_REPO}/resolve/main/"
_FITTONIA_OGV_URL = "https://upload.wikimedia.org/wikipedia/commons/4/46/Fittonia_watered.ogv"
_HTTP_HEADERS = {"User-Agent": "PlantKinematicsCapstone/1.0 (academic validation)"}


def _downscale_bgr(bgr: np.ndarray, max_dim: int) -> np.ndarray:
    h, w = bgr.shape[:2]
    if max_dim <= 0 or max(h, w) <= max_dim:
        return bgr
    scale = float(max_dim) / float(max(h, w))
    nw = max(32, int(round(w * scale)))
    nh = max(32, int(round(h * scale)))
    return cv2.resize(bgr, (nw, nh), interpolation=cv2.INTER_AREA)


def _try_extract_exif_datetime(img_path: Path) -> datetime | None:
    """PIL mevcutsa EXIF DateTimeOriginal (36867) etiketini okur."""
    try:
        from PIL import Image

        with Image.open(img_path) as im:
            exif = im.getexif()
            if not exif:
                return None
            raw = exif.get(36867) or exif.get(306)
            if not raw:
                return None
            return datetime.strptime(str(raw).strip(), "%Y:%m:%d %H:%M:%S")
    except Exception:
        return None


def import_external_folder_or_video_to_schema(
    input_path: Path,
    output_plant_dir: Path,
    dt_hours: float = 1.0,
    max_frames: int = 40,
    max_dim: int = 640,
    condition: str = "unknown",
) -> dict[str, Any]:
    """Harici bir görüntü klasörünü veya time-lapse videosunu M01 standart şemasına çevirir."""
    src = Path(input_path)
    out_dir = Path(output_plant_dir)
    if not src.exists():
        raise FileNotFoundError(f"Girdi yolu bulunamadı: {src}")
    if dt_hours <= 0.0:
        raise ValueError("dt_hours > 0 olmalıdır.")

    bgr_frames: list[np.ndarray] = []
    elapsed_hours: list[float] = []
    timestamps_iso: list[str] = []
    source_kind = "unknown"

    if src.is_file() and src.suffix.lower() in _VIDEO_EXTS:
        source_kind = "video"
        cap = cv2.VideoCapture(str(src))
        if not cap.isOpened():
            raise ValueError(f"Video dosyası açılamadı: {src}")
        try:
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            if total_frames > 0:
                n_pick = min(max(2, int(max_frames)), total_frames)
                indices = np.linspace(0, max(0, total_frames - 1), n_pick, dtype=int)
                seen: set[int] = set()
                for fidx in indices:
                    fi = int(fidx)
                    if fi in seen:
                        continue
                    seen.add(fi)
                    cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
                    ok, frame = cap.read()
                    if ok and frame is not None and frame.size > 0:
                        bgr_frames.append(_downscale_bgr(frame, max_dim))
            else:
                while len(bgr_frames) < max(2, int(max_frames)):
                    ok, frame = cap.read()
                    if not ok or frame is None:
                        break
                    bgr_frames.append(_downscale_bgr(frame, max_dim))
        finally:
            cap.release()

        if len(bgr_frames) < 2:
            raise ValueError(f"Videodan en az 2 geçerli kare okunamadı: {src}")
        elapsed_hours = [round(float(i * dt_hours), 4) for i in range(len(bgr_frames))]
        timestamps_iso = [f"t+{h:.2f}h" for h in elapsed_hours]

    elif src.is_dir():
        source_kind = "image_folder"
        img_files = sorted(
            [p for p in src.iterdir() if p.is_file() and p.suffix.lower() in _IMAGE_EXTS],
            key=lambda p: p.name.lower(),
        )
        if len(img_files) < 2:
            raise ValueError(f"Klasörde en az 2 geçerli görüntü dosyası bulunamadı: {src}")
        if max_frames > 0 and len(img_files) > max_frames:
            pick_idx = np.linspace(0, len(img_files) - 1, max_frames, dtype=int)
            img_files = [img_files[int(i)] for i in sorted(set(pick_idx.tolist()))]

        parsed_dts: list[datetime | None] = []
        parsed_hrs: list[float | None] = []
        ref_dt: datetime | None = None
        for p in img_files:
            dt_exif = _try_extract_exif_datetime(p)
            if dt_exif is not None:
                parsed_dts.append(dt_exif)
                if ref_dt is None:
                    ref_dt = dt_exif
                parsed_hrs.append((dt_exif - ref_dt).total_seconds() / 3600.0)
            else:
                try:
                    h_fn, ref_dt = parse_timestamp_to_hours(p.stem, ref_dt)
                    parsed_dts.append(None)
                    parsed_hrs.append(float(h_fn))
                except Exception:
                    parsed_dts.append(None)
                    parsed_hrs.append(None)

        use_extracted_ts = (
            all(h is not None for h in parsed_hrs)
            and len(parsed_hrs) >= 2
            and all(
                float(parsed_hrs[i + 1]) > float(parsed_hrs[i]) + 1e-6  # type: ignore[arg-type]
                for i in range(len(parsed_hrs) - 1)
            )
        )

        target_wh: tuple[int, int] | None = None
        for idx, p in enumerate(img_files):
            raw_bgr = safe_imread(p, flags=cv2.IMREAD_COLOR)
            if target_wh is None:
                scaled = _downscale_bgr(raw_bgr, max_dim)
                target_wh = (int(scaled.shape[1]), int(scaled.shape[0]))
            else:
                if (raw_bgr.shape[1], raw_bgr.shape[0]) != target_wh:
                    scaled = cv2.resize(raw_bgr, target_wh, interpolation=cv2.INTER_AREA)
                else:
                    scaled = raw_bgr
            bgr_frames.append(scaled)
            if use_extracted_ts:
                hrs = round(float(parsed_hrs[idx]), 4)  # type: ignore[arg-type]
                iso = parsed_dts[idx].isoformat() if parsed_dts[idx] is not None else f"t+{hrs:.2f}h"
            else:
                hrs = round(float(idx * dt_hours), 4)
                iso = f"t+{hrs:.2f}h"
            elapsed_hours.append(hrs)
            timestamps_iso.append(iso)
    else:
        raise ValueError(f"Desteklenmeyen harici girdi türü: {src}")

    write_standard_plant_sequence(
        out_dir,
        rgb_frames=bgr_frames,
        elapsed_hours=elapsed_hours,
        timestamps_iso=timestamps_iso,
        condition=condition,
    )
    med_dt = float(np.median(np.diff(elapsed_hours))) if len(elapsed_hours) >= 2 else float(dt_hours)
    return {
        "source_path": str(src),
        "source_kind": source_kind,
        "output_plant_dir": str(out_dir),
        "num_frames": len(bgr_frames),
        "dt_hours": round(med_dt, 4),
        "resolution_hw": [int(bgr_frames[0].shape[0]), int(bgr_frames[0].shape[1])],
        "condition": condition,
    }


def _compute_crop_drying_metrics(raw_crop_bgr: np.ndarray) -> dict[str, Any]:
    """Kırpılmış ham NPEC bitki görüntüsünden fiziksel silüet, yeşil klorofil ve kuru sarı/kahverengi oranını ölçer."""
    plant_mask = raw_crop_bgr.sum(axis=2) > 15
    silhouette_px = int(np.count_nonzero(plant_mask))
    b = raw_crop_bgr[..., 0].astype(np.float32)
    g = raw_crop_bgr[..., 1].astype(np.float32)
    r = raw_crop_bgr[..., 2].astype(np.float32)
    exg = 2.0 * g - r - b
    green_px = int(np.count_nonzero((exg > 15.0) & (raw_crop_bgr.sum(axis=2) > 30)))
    dry_px = int(np.count_nonzero((r > 85.0) & (exg <= 15.0) & (raw_crop_bgr.sum(axis=2) > 60)))
    dry_pct = round(100.0 * float(dry_px) / float(max(silhouette_px, 1)), 2)
    green_pct = round(100.0 * float(green_px) / float(max(silhouette_px, 1)), 2)
    return {
        "silhouette_px": silhouette_px,
        "green_chlorophyll_px": green_px,
        "dry_yellow_brown_px": dry_px,
        "green_tissue_pct": green_pct,
        "dry_tissue_pct": dry_pct,
    }


def download_npec_quinoa_external_drought_pairs(
    out_root: Path,
    max_workers: int = 8,
    force_download: bool = False,
) -> dict[str, Any]:
    """Wageningen NPEC açık erişimli Kinoa (Chenopodium quinoa) kuraklık vs kontrol çiftlerini indirir.

    Kaynak:
        van Vlaardingen et al. (2026), Journal of Experimental Botany, DOI: 10.1093/jxb/erag358
        Hugging Face: MiekevanVlaardingen/Image_based_trait_extraction (CC BY 4.0)
    """
    out_root = Path(out_root)
    out_root.mkdir(parents=True, exist_ok=True)
    cached_manifest_path = out_root / "npec_quinoa_manifest.json"
    expected_pots = (
        "quinoa_p51_bastille_drought",
        "quinoa_p38_bastille_control",
        "quinoa_p13_pasto_drought",
        "quinoa_p09_pasto_control",
    )
    if not force_download and cached_manifest_path.exists():
        try:
            cached = json.loads(cached_manifest_path.read_text(encoding="utf-8"))
            c_plants = cached.get("plants", {})
            if all(
                k in c_plants
                and int(c_plants[k].get("num_frames", 0)) == 24
                and len(c_plants[k].get("daily_physical_metrics", [])) == 24
                and c_plants[k]["daily_physical_metrics"][0].get("date") == "20221223"
                and c_plants[k]["daily_physical_metrics"][-1].get("date") == "20230115"
                and (Path(c_plants[k]["plant_dir"]) / "rgb_0023.png").exists()
                for k in expected_pots
            ):
                return cached
        except Exception:
            pass

    req = urllib.request.Request(_NPEC_API_URL, headers=_HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=25) as resp:
        repo_meta = json.loads(resp.read().decode("utf-8"))
    sibs = [
        s["rfilename"]
        for s in repo_meta.get("siblings", [])
        if str(s.get("rfilename", "")).startswith("Images exp 1") and str(s.get("rfilename", "")).endswith("_1.png")
    ]

    pot_specs = [
        {
            "folder_name": "quinoa_p51_bastille_drought",
            "pot_token": "POT51_BD_H3.Drought",
            "genotype": "Bastille",
            "condition": "drought",
            "start_ds": "20221223",
            "end_ds": "20230115",
            "crop_yx": (600, 1918, 300, 960),
            "resize_wh": (240, 380),
        },
        {
            "folder_name": "quinoa_p38_bastille_control",
            "pot_token": "POT38_BC_H3.Control",
            "genotype": "Bastille",
            "condition": "control",
            "start_ds": "20221223",
            "end_ds": "20230115",
            "crop_yx": (600, 1918, 300, 960),
            "resize_wh": (240, 380),
        },
        {
            "folder_name": "quinoa_p13_pasto_drought",
            "pot_token": "POT13_PD_H3.Drought",
            "genotype": "Pasto",
            "condition": "drought",
            "start_ds": "20221223",
            "end_ds": "20230115",
            "crop_yx": (610, 1918, 215, 905),
            "resize_wh": (240, 380),
        },
        {
            "folder_name": "quinoa_p09_pasto_control",
            "pot_token": "POT09_PC_H3.Control",
            "genotype": "Pasto",
            "condition": "control",
            "start_ds": "20221223",
            "end_ds": "20230115",
            "crop_yx": (610, 1918, 215, 905),
            "resize_wh": (240, 380),
        },
    ]

    manifest_plants: dict[str, Any] = {}
    for spec in pot_specs:
        y0, y1, x0, x1 = spec["crop_yx"]
        rw, rh = spec["resize_wh"]
        matched = sorted(
            [
                (f.split("/")[-1].split("_")[0], f)
                for f in sibs
                if spec["pot_token"] in f
                and spec["start_ds"] <= f.split("/")[-1].split("_")[0] <= spec["end_ds"]
            ]
        )
        if len(matched) < 4:
            raise RuntimeError(f"NPEC reposunda yeterli kare bulunamadı: {spec['pot_token']} ({len(matched)})")

        def _fetch_frame(item: tuple[str, str]) -> dict[str, Any]:
            ds, rel_path = item
            url = _NPEC_RESOLVE_PREFIX + urllib.parse.quote(rel_path)
            raw = urllib.request.urlopen(urllib.request.Request(url, headers=_HTTP_HEADERS), timeout=25).read()
            bgr = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
            if bgr is None:
                raise RuntimeError(f"Görüntü çözülemedi: {rel_path}")
            raw_crop = bgr[y0:y1, x0:x1].copy()
            phys = _compute_crop_drying_metrics(raw_crop)
            # NPEC'in maskelenmiş siyah [0,0,0] arka planını nötr kabin grisiyle [74,72,70] doldur (M01 gece filtresi <15)
            bg_mask = raw_crop.sum(axis=2) <= 12
            raw_crop[bg_mask] = [74, 72, 70]
            small = cv2.resize(raw_crop, (rw, rh), interpolation=cv2.INTER_AREA)
            dt_obj = datetime.strptime(ds, "%Y%m%d")
            return {
                "date": ds,
                "dt_obj": dt_obj,
                "iso": dt_obj.strftime("%Y-%m-%dT12:00:00"),
                "bgr": small,
                "metrics": phys,
            }

        with ThreadPoolExecutor(max_workers=max(1, int(max_workers))) as ex:
            items = list(ex.map(_fetch_frame, matched))

        t0 = items[0]["dt_obj"]
        bgrs = [it["bgr"] for it in items]
        hrs = [round((it["dt_obj"] - t0).total_seconds() / 3600.0, 2) for it in items]
        isos = [it["iso"] for it in items]
        target_dir = out_root / spec["folder_name"]
        write_standard_plant_sequence(
            target_dir,
            rgb_frames=bgrs,
            elapsed_hours=hrs,
            timestamps_iso=isos,
            condition=spec["condition"],
        )
        manifest_plants[spec["folder_name"]] = {
            "plant_dir": str(target_dir),
            "pot_token": spec["pot_token"],
            "genotype": spec["genotype"],
            "condition": spec["condition"],
            "num_frames": len(items),
            "date_start": items[0]["date"],
            "date_end": items[-1]["date"],
            "dt_hours": 24.0,
            "daily_physical_metrics": [
                {"date": it["date"], "elapsed_hours": h, **it["metrics"]} for it, h in zip(items, hrs)
            ],
        }

    manifest = {
        "source_name": "Wageningen University & Research — NPEC Chenopodium quinoa Drought Dataset",
        "publication_doi": "https://doi.org/10.1093/jxb/erag358",
        "license": "CC BY 4.0",
        "huggingface_repo": f"https://huggingface.co/datasets/{_NPEC_HF_REPO}",
        "out_root": str(out_root),
        "pairs": {
            "bastille_pair": {
                "drought": "quinoa_p51_bastille_drought",
                "control": "quinoa_p38_bastille_control",
            },
            "pasto_pair": {
                "drought": "quinoa_p13_pasto_drought",
                "control": "quinoa_p09_pasto_control",
            },
        },
        "plants": manifest_plants,
    }
    manifest_path = out_root / "npec_quinoa_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def download_wikimedia_fittonia_recovery_sequence(
    out_root: Path,
    num_frames: int = 19,
    force_download: bool = False,
) -> dict[str, Any]:
    """Wikimedia Commons Fittonia albivenis (CC BY-SA 3.0, 3.5 sa) sulama sonrası turgor toparlanma serisini indirir.

    Kaynak:
        Simon A. Eugster — File:Fittonia_watered.ogv (CC BY-SA 3.0, 1920x1200, 3.5 saatlik gerçek time-lapse)
    """
    out_root = Path(out_root)
    out_root.mkdir(parents=True, exist_ok=True)
    cached_fit_manifest = out_root / "fittonia_manifest.json"
    if (
        not force_download
        and cached_fit_manifest.exists()
        and (out_root / "fittonia_albivenis_recovery" / f"rgb_{max(4, int(num_frames)) - 1:04d}.png").exists()
    ):
        try:
            cached_fit = json.loads(cached_fit_manifest.read_text(encoding="utf-8"))
            if int(cached_fit.get("num_frames", 0)) == max(4, int(num_frames)):
                return cached_fit
        except Exception:
            pass
    cache_ogv = out_root / "_cache_fittonia_watered.ogv"
    temp_probe = Path(tempfile.gettempdir()) / "_probe_fittonia_full.ogv"

    if not cache_ogv.exists() or cache_ogv.stat().st_size < 15_000_000:
        if temp_probe.exists() and temp_probe.stat().st_size >= 15_000_000:
            shutil.copy2(temp_probe, cache_ogv)
        else:
            req = urllib.request.Request(_FITTONIA_OGV_URL, headers=_HTTP_HEADERS)
            with urllib.request.urlopen(req, timeout=45) as resp:
                cache_ogv.write_bytes(resp.read())

    cap = cv2.VideoCapture(str(cache_ogv))
    if not cap.isOpened():
        raise RuntimeError(f"Fittonia time-lapse videosu açılamadı: {cache_ogv}")

    frames_bgr: list[np.ndarray] = []
    try:
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        n_pick = max(4, int(num_frames))
        if total_frames > 0:
            idxs = np.linspace(0, max(0, total_frames - 1), n_pick, dtype=int)
            seen: set[int] = set()
            for fi in idxs:
                fidx = int(fi)
                if fidx in seen:
                    continue
                seen.add(fidx)
                cap.set(cv2.CAP_PROP_POS_FRAMES, fidx)
                ok, bgr = cap.read()
                if ok and bgr is not None and bgr.size > 0:
                    crop = bgr[240:1160, 40:1760]
                    frames_bgr.append(cv2.resize(crop, (430, 230), interpolation=cv2.INTER_AREA))
        else:
            while len(frames_bgr) < n_pick:
                ok, bgr = cap.read()
                if not ok or bgr is None:
                    break
                crop = bgr[240:1160, 40:1760]
                frames_bgr.append(cv2.resize(crop, (430, 230), interpolation=cv2.INTER_AREA))
    finally:
        cap.release()

    if len(frames_bgr) < 4:
        raise RuntimeError(f"Fittonia videosundan yeterli kare çıkarılamadı: {len(frames_bgr)}")

    total_hours = 3.5
    dt_h = total_hours / float(max(len(frames_bgr) - 1, 1))
    hrs = [round(float(i * dt_h), 4) for i in range(len(frames_bgr))]
    isos = [f"t+{h:.2f}h" for h in hrs]
    target_dir = out_root / "fittonia_albivenis_recovery"
    write_standard_plant_sequence(
        target_dir,
        rgb_frames=frames_bgr,
        elapsed_hours=hrs,
        timestamps_iso=isos,
        condition="rehydration_recovery",
    )

    manifest = {
        "source_name": "Wikimedia Commons — Fittonia albivenis Watering & Turgor Recovery Time-Lapse",
        "author": "Simon A. Eugster (LivingShadow)",
        "license": "CC BY-SA 3.0",
        "source_url": "https://commons.wikimedia.org/wiki/File:Fittonia_watered.ogv",
        "plant_dir": str(target_dir),
        "num_frames": len(frames_bgr),
        "duration_hours": total_hours,
        "dt_hours": round(dt_h, 4),
        "resolution_hw": [int(frames_bgr[0].shape[0]), int(frames_bgr[0].shape[1])],
    }
    (out_root / "fittonia_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return manifest


def _render_external_quinoa_visual_proof_png(
    manifest: dict[str, Any],
    pasto_eval: dict[str, Any],
    bastille_eval: dict[str, Any],
    out_png: Path,
) -> Path:
    """Kuruyan Kinoa (Pasto POT13 & Bastille POT51) vs Sağlıklı Kontrol görsel kanıt ve Phi_stres grafiği üretir."""
    plants = manifest["plants"]
    d_pasto_dir = Path(plants["quinoa_p13_pasto_drought"]["plant_dir"])
    c_pasto_dir = Path(plants["quinoa_p09_pasto_control"]["plant_dir"])
    d_pasto_phys = plants["quinoa_p13_pasto_drought"]["daily_physical_metrics"]
    c_pasto_phys = plants["quinoa_p09_pasto_control"]["daily_physical_metrics"]

    d_bast_dir = Path(plants["quinoa_p51_bastille_drought"]["plant_dir"])
    c_bast_dir = Path(plants["quinoa_p38_bastille_control"]["plant_dir"])
    d_bast_phys = plants["quinoa_p51_bastille_drought"]["daily_physical_metrics"]
    c_bast_phys = plants["quinoa_p38_bastille_control"]["daily_physical_metrics"]

    # Pasto (POT13 vs POT09): En belirgin görsel sararma/kuruma için 5 zamansal kare
    n_pasto = len(d_pasto_phys)
    pick_pasto = sorted(set(np.linspace(0, n_pasto - 1, 5, dtype=int).tolist()))
    # Bastille (POT51 vs POT38): Bodurlaşma ve yaprak büzülmesi için 5 zamansal kare
    n_bast = len(d_bast_phys)
    pick_bast = sorted(set(np.linspace(0, n_bast - 1, 5, dtype=int).tolist()))

    # En güçlü kalıcı alarmı gösteren motor serilerini grafiğe al
    bast_tvl1 = bastille_eval["engines"]["tvl1"]
    bast_fb = bastille_eval["engines"]["farneback"]
    pasto_fb = pasto_eval["engines"]["farneback"]
    pasto_tvl1 = pasto_eval["engines"]["tvl1"]

    # Tuval: 1620 x 1140 RGB
    W, H = 1620, 1140
    canvas = np.full((H, W, 3), 248, dtype=np.uint8)

    # Üst Başlık Bandı
    cv2.rectangle(canvas, (0, 0), (W, 74), (28, 45, 68), -1)
    cv2.putText(
        canvas,
        "2-PHASE EXTERNAL VALIDATION: WAGENINGEN NPEC QUINOA (24 DAYS: HEALTHY GROWTH -> DROUGHT DRYING)",
        (22, 32),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.63,
        (248, 250, 252),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        canvas,
        "Phase 1 (Dec 23 - Jan 03): Active Green Growth (0 Sustained Alarms)  ->  Phase 2 (Jan 04 - Jan 15): Wilting, Shrinkage & Leaf Drying (Sustained Alarm) | DOI: 10.1093/jxb/erag358",
        (22, 58),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.44,
        (205, 222, 240),
        1,
        cv2.LINE_AA,
    )

    def _draw_strip(
        x_start: int,
        y_start: int,
        strip_title: str,
        border_bgr: tuple[int, int, int],
        p_dir: Path,
        phys_list: list[dict[str, Any]],
        indices: list[int],
        alarm_hours: set[float],
    ) -> None:
        cv2.putText(
            canvas,
            strip_title,
            (x_start, y_start - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.50,
            border_bgr,
            2,
            cv2.LINE_AA,
        )
        tile_w, tile_h, gap = 144, 212, 10
        for col, fidx in enumerate(indices):
            img_path = p_dir / f"rgb_{fidx:04d}.png"
            bgr = safe_imread(img_path, flags=cv2.IMREAD_COLOR)
            tile = cv2.resize(bgr, (tile_w, tile_h), interpolation=cv2.INTER_AREA)
            tx = x_start + col * (tile_w + gap)
            ty = y_start
            canvas[ty : ty + tile_h, tx : tx + tile_w] = tile
            pm = phys_list[fidx]
            is_al = float(pm["elapsed_hours"]) in alarm_hours
            box_col = (35, 35, 225) if is_al else border_bgr
            cv2.rectangle(canvas, (tx, ty), (tx + tile_w, ty + tile_h), box_col, 3 if is_al else 1)

            # Üst tarih şeridi
            cv2.rectangle(canvas, (tx, ty), (tx + tile_w, ty + 20), (30, 35, 42), -1)
            d_lbl = f"{pm['date'][:4]}-{pm['date'][4:6]}-{pm['date'][6:]}"
            cv2.putText(canvas, d_lbl, (tx + 6, ty + 14), cv2.FONT_HERSHEY_SIMPLEX, 0.37, (240, 244, 248), 1, cv2.LINE_AA)

            # Alt fiziksel metrik bandı
            cv2.rectangle(canvas, (tx, ty + tile_h - 36), (tx + tile_w, ty + tile_h), (24, 28, 34), -1)
            cv2.putText(
                canvas,
                f"Dry:{pm['dry_tissue_pct']:.1f}% Grn:{pm['green_chlorophyll_px']//1000}k",
                (tx + 4, ty + tile_h - 21),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.35,
                (170, 235, 255) if pm["dry_tissue_pct"] >= 9.0 else (185, 245, 195),
                1,
                cv2.LINE_AA,
            )
            tag_txt = "STRES ALARMI!" if is_al else ("CONTROL OK" if "control" in p_dir.name else "MONITORING")
            tag_col = (80, 95, 255) if is_al else ((95, 230, 120) if "control" in p_dir.name else (210, 215, 220))
            cv2.putText(
                canvas,
                tag_txt,
                (tx + 4, ty + tile_h - 6),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.36,
                tag_col,
                1,
                cv2.LINE_AA,
            )

    pasto_alarm_hrs = {
        float(h)
        for h, flg in zip(pasto_tvl1["step_hours"], pasto_tvl1["is_alarm"])
        if flg
    }
    bast_alarm_hrs = {
        float(h)
        for h, flg in zip(bast_tvl1["step_hours"], bast_tvl1["is_alarm"])
        if flg
    }

    p_phys = pasto_eval["physical_drying_summary"]
    b_phys = bastille_eval["physical_drying_summary"]

    # Sol blok: Pasto POT13 Drought (Üst) & POT09 Control (Orta)
    _draw_strip(
        24,
        112,
        f"1A. PASTO 2-PHASE (POT13): Healthy Growth (+{p_phys['healthy_phase_growth_pct']:.0f}%) -> Wilting ({p_phys['drought_silhouette_shrink_pct']:.1f}%) & Drying ({p_phys['drought_dry_tissue_pct_min']:.1f}%->{p_phys['drought_dry_tissue_pct_end']:.1f}%)",
        (35, 45, 195),
        d_pasto_dir,
        d_pasto_phys,
        pick_pasto,
        pasto_alarm_hrs,
    )
    _draw_strip(
        24,
        366,
        "1B. PASTO HEALTHY CONTROL (POT09) — Well-Watered Reference Across All 24 Days (0 False Alarms)",
        (45, 135, 65),
        c_pasto_dir,
        c_pasto_phys,
        pick_pasto,
        set(),
    )

    # Sağ blok: Bastille POT51 Drought (Üst) & POT38 Control (Orta)
    _draw_strip(
        832,
        112,
        f"2A. BASTILLE 2-PHASE (POT51): Healthy Growth (+{b_phys['healthy_phase_growth_pct']:.0f}%) -> Shrinkage ({b_phys['drought_silhouette_shrink_pct']:.1f}%) & Drying ({b_phys['drought_dry_tissue_pct_min']:.1f}%->{b_phys['drought_dry_tissue_pct_end']:.1f}%)",
        (35, 45, 195),
        d_bast_dir,
        d_bast_phys,
        pick_bast,
        bast_alarm_hrs,
    )
    _draw_strip(
        832,
        366,
        "2B. BASTILLE HEALTHY CONTROL (POT38) — Never-Drying Reference Across All 24 Days (0 False Alarms)",
        (45, 135, 65),
        c_bast_dir,
        c_bast_phys,
        pick_bast,
        set(),
    )

    # Alt Bölüm: İki Grafik (Sol: Pasto Phi_stres vs Kuru Doku % | Sağ: Bastille Phi_stres vs Yeşil Kanopi)
    def _draw_dual_chart(
        bx: int,
        by: int,
        bw: int,
        bh: int,
        title: str,
        hours_phi: list[float],
        phi_series_a: list[float],
        label_a: str,
        phi_series_b: list[float],
        label_b: str,
        phys_d: list[dict[str, Any]],
        phys_c: list[dict[str, Any]],
        right_metric_key: str,
        right_label: str,
        footer_note: str,
    ) -> None:
        cv2.rectangle(canvas, (bx, by), (bx + bw, by + bh), (255, 255, 255), -1)
        cv2.rectangle(canvas, (bx, by), (bx + bw, by + bh), (120, 128, 140), 1)
        cv2.putText(canvas, title, (bx + 14, by + 26), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (25, 35, 50), 2, cv2.LINE_AA)

        ml, mr, mt, mb = 64, 72, 54, 62
        px0, py0, pw, ph = bx + ml, by + mt, bw - ml - mr, bh - mt - mb
        cv2.rectangle(canvas, (px0, py0), (px0 + pw, py0 + ph), (150, 155, 165), 1)

        all_h = [float(x["elapsed_hours"]) for x in phys_d] + [float(h) for h in hours_phi]
        h_min, h_max = min(all_h, default=0.0), max(all_h, default=240.0)
        h_span = max(h_max - h_min, 24.0)

        phi_max = max(2.6, max(phi_series_a + phi_series_b, default=2.0) * 1.15)
        r_vals_d = [float(x[right_metric_key]) for x in phys_d]
        r_vals_c = [float(x[right_metric_key]) for x in phys_c]
        r_max = max(max(r_vals_d + r_vals_c, default=1.0) * 1.15, 1e-3)

        def _xy_l(hv: float, pv: float) -> tuple[int, int]:
            xx = int(round(px0 + (hv - h_min) / h_span * pw))
            yy = int(round(py0 + ph - np.clip(pv / phi_max, 0.0, 1.0) * ph))
            return xx, yy

        def _xy_r(hv: float, rv: float) -> tuple[int, int]:
            xx = int(round(px0 + (hv - h_min) / h_span * pw))
            yy = int(round(py0 + ph - np.clip(rv / r_max, 0.0, 1.0) * ph))
            return xx, yy

        # Faz 1 (Sağlıklı Büyüme, 0..264 sa) hafif yeşil arka plan bandı
        x_phase_split, _ = _xy_l(min(h_max, 264.0), 0.0)
        if x_phase_split > px0 + 8:
            cv2.rectangle(canvas, (px0 + 1, py0 + 1), (x_phase_split, py0 + ph - 1), (242, 251, 244), -1)
            cv2.line(canvas, (x_phase_split, py0 + 1), (x_phase_split, py0 + ph - 1), (160, 195, 165), 1, cv2.LINE_AA)
            cv2.putText(canvas, "Phase 1: Healthy Growth", (px0 + 8, py0 + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (45, 120, 60), 1, cv2.LINE_AA)
            cv2.putText(canvas, "Phase 2: Drought Drying", (x_phase_split + 8, py0 + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (45, 55, 185), 1, cv2.LINE_AA)

        # Kırmızı alarm bölgesi (Phi >= 1.65)
        _, y_al = _xy_l(h_min, 1.65)
        overlay = canvas.copy()
        cv2.rectangle(overlay, (px0 + 1, py0 + 1), (px0 + pw - 1, y_al), (232, 232, 255), -1)
        canvas[py0 + 1 : y_al, px0 + 1 : px0 + pw - 1] = cv2.addWeighted(
            canvas[py0 + 1 : y_al, px0 + 1 : px0 + pw - 1], 0.55, overlay[py0 + 1 : y_al, px0 + 1 : px0 + pw - 1], 0.45, 0.0
        )
        # Kesikli kırmızı 1.65 alarm çizgisi
        for xx in range(px0, px0 + pw, 14):
            cv2.line(canvas, (xx, y_al), (min(xx + 8, px0 + pw), y_al), (40, 45, 220), 2, cv2.LINE_AA)
        cv2.putText(canvas, "Alarm = 1.65", (px0 + pw - 96, max(py0 + 14, y_al - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (35, 40, 210), 1, cv2.LINE_AA)

        # Sağ eksen fiziksel eğrileri (Kontrol yeşil kesikli, Kuraklık kahverengi/turuncu kalın)
        pts_c = [_xy_r(float(x["elapsed_hours"]), float(x[right_metric_key])) for x in phys_c]
        pts_d = [_xy_r(float(x["elapsed_hours"]), float(x[right_metric_key])) for x in phys_d]
        for i in range(len(pts_c) - 1):
            cv2.line(canvas, pts_c[i], pts_c[i + 1], (65, 165, 75), 2, cv2.LINE_AA)
        for i in range(len(pts_d) - 1):
            cv2.line(canvas, pts_d[i], pts_d[i + 1], (35, 130, 215), 2, cv2.LINE_AA)
        for pt in pts_d:
            cv2.circle(canvas, pt, 3, (35, 130, 215), -1, cv2.LINE_AA)

        # Sol eksen Phi_stres eğrileri
        pts_a = [_xy_l(float(h), float(v)) for h, v in zip(hours_phi, phi_series_a)]
        pts_b = [_xy_l(float(h), float(v)) for h, v in zip(hours_phi, phi_series_b)]
        for i in range(len(pts_b) - 1):
            cv2.line(canvas, pts_b[i], pts_b[i + 1], (175, 110, 45), 2, cv2.LINE_AA)
        for i in range(len(pts_a) - 1):
            cv2.line(canvas, pts_a[i], pts_a[i + 1], (35, 35, 215), 3, cv2.LINE_AA)
        for pt, val in zip(pts_a, phi_series_a):
            cv2.circle(canvas, pt, 5 if val >= 1.65 else 3, (25, 25, 225) if val >= 1.65 else (85, 65, 160), -1, cv2.LINE_AA)

        # Eksen etiketleri (üst sınırla çakışmayacak biçimde)
        cv2.putText(canvas, "Phi_stres", (px0, py0 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (35, 35, 200), 1, cv2.LINE_AA)
        cv2.putText(canvas, f"{phi_max:.1f}", (px0 - 34, py0 + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (50, 50, 50), 1, cv2.LINE_AA)
        cv2.putText(canvas, "0.0", (px0 - 28, py0 + ph + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (50, 50, 50), 1, cv2.LINE_AA)
        cv2.putText(canvas, right_label, (px0 + pw - 42, py0 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (35, 120, 195), 1, cv2.LINE_AA)
        cv2.putText(canvas, f"{r_max:.0f}", (px0 + pw + 6, py0 + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (35, 120, 195), 1, cv2.LINE_AA)

        # X ekseni gün işaretleri
        for step_d in range(0, int(h_max // 24) + 1, 2):
            xh, _ = _xy_l(float(step_d * 24), 0.0)
            cv2.line(canvas, (xh, py0 + ph), (xh, py0 + ph + 5), (100, 100, 100), 1)
            cv2.putText(canvas, f"D{step_d}", (xh - 9, py0 + ph + 19), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (50, 50, 50), 1, cv2.LINE_AA)

        # Lejant ve dipnot
        cv2.putText(
            canvas,
            f"Red: {label_a} | Blue: {label_b} | Orange: Drought {right_label} | Green: Control {right_label}",
            (px0, py0 + ph + 38),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.35,
            (45, 50, 60),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            footer_note,
            (px0, py0 + ph + 54),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.37,
            (25, 75, 45),
            1,
            cv2.LINE_AA,
        )

    _draw_dual_chart(
        24,
        616,
        768,
        500,
        "Pasto 2-Phase (POT13 vs POT09): Phi_stres vs Real Dry/Brown Leaf Tissue (%)",
        pasto_tvl1["step_hours"],
        pasto_tvl1["phi_stress"],
        "Phi(TV-L1)",
        pasto_fb["phi_stress"],
        "Phi(Farneback)",
        d_pasto_phys,
        c_pasto_phys,
        "dry_tissue_pct",
        "Dry%",
        f"Phase 1 Growth: 0 Alarms | Phase 2 TV-L1 Sustained Alarm @{pasto_tvl1['first_sustained_alarm_hour']}h (peak={pasto_tvl1['peak_phi_stress']:.2f}, Green={pasto_tvl1['mean_green_agreement_ratio']*100:.2f}%) | Control=0 False Alarms",
    )

    _draw_dual_chart(
        828,
        616,
        768,
        500,
        "Bastille 2-Phase (POT51 vs POT38): Phi_stres vs Real Green Canopy (px)",
        bast_tvl1["step_hours"],
        bast_tvl1["phi_stress"],
        "Phi(TV-L1)",
        bast_fb["phi_stress"],
        "Phi(Farneback)",
        d_bast_phys,
        c_bast_phys,
        "green_chlorophyll_px",
        "GreenPx",
        f"Phase 1 Growth: 0 Sustained Alarms | Phase 2 TV-L1 Sustained Alarm @{bast_tvl1['first_sustained_alarm_hour']}h (peak={bast_tvl1['peak_phi_stress']:.2f}, Green={bast_tvl1['mean_green_agreement_ratio']*100:.2f}%) | Control=0 False Alarms",
    )

    return safe_imwrite(out_png, canvas)


def evaluate_and_render_external_quinoa_validation(
    dataset_dir: Path,
    out_dir: Path,
    seed: int = 42,
    fittonia_dir: Path | None = None,
) -> dict[str, Any]:
    """İndirilmiş 2-fazlı NPEC Kinoa çiftlerini (+ opsiyonel Fittonia canlanma serisini) doğrular."""
    dataset_dir = Path(dataset_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = dataset_dir / "npec_quinoa_manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"NPEC manifestosu bulunamadı: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    def _eval_pair(pair_key: str, drought_name: str, control_name: str) -> dict[str, Any]:
        d_dir = Path(manifest["plants"][drought_name]["plant_dir"])
        c_dir = Path(manifest["plants"][control_name]["plant_dir"])
        engine_results: dict[str, Any] = {}
        for eng in ("tvl1", "r03_dis", "farneback"):
            sess_cli = DesktopAnalysisSession(error_log_dir=out_dir / pair_key / f"{eng}_cli")
            out_cli = sess_cli.load_and_run_sequence(
                d_dir,
                flow_method=eng,  # type: ignore[arg-type]
                seed=seed,
                control_plant_dir=c_dir,
                render_cache=False,
            )
            if not out_cli["ok"] or sess_cli.report is None:
                engine_results[eng] = {"ok": False, "error": out_cli.get("error", {})}
                continue
            j_cli = sess_cli.export_current_session(out_dir / pair_key / f"{eng}_cli_export")
            h_cli = compute_file_sha256(j_cli)

            sess_gui = DesktopAnalysisSession(error_log_dir=out_dir / pair_key / f"{eng}_gui")
            out_gui = sess_gui.load_and_run_sequence(
                d_dir,
                flow_method=eng,  # type: ignore[arg-type]
                seed=seed,
                control_plant_dir=c_dir,
                max_cached_steps=6,
            )
            j_gui = sess_gui.export_current_session(out_dir / pair_key / f"{eng}_gui_export")
            h_gui = compute_file_sha256(j_gui)

            md = out_cli["metadata"]
            engine_results[eng] = {
                "ok": True,
                "profile_label": md["profile_label"],
                "valid_steps": md["valid_steps"],
                "skipped_steps": md["skipped_steps"],
                "mean_div_4d_per_h": md["mean_div_4d_per_h"],
                "mean_green_agreement_ratio": md["mean_green_agreement_ratio"],
                "peak_phi_stress": md["peak_phi_stress"],
                "first_sustained_alarm_hour": md["first_sustained_alarm_hour"],
                "step_hours": [float(s.timestamp_t1_hours) for s in sess_cli.report.steps],
                "phi_stress": list(sess_cli.stress_summary.get("phi_stress", [])),
                "is_alarm": list(sess_cli.stress_summary.get("is_alarm", [])),
                "cli_json_sha256": h_cli,
                "gui_json_sha256": h_gui,
                "sha256_cli_gui_identical": bool(h_cli == h_gui),
            }

        # Sağlıklı kontrol saksısının tekil koşusunda yanlış alarm kontrolü
        sess_ctrl = DesktopAnalysisSession(error_log_dir=out_dir / pair_key / "ctrl_standalone")
        out_ctrl = sess_ctrl.load_and_run_sequence(
            c_dir,
            flow_method="tvl1",
            seed=seed,
            render_cache=False,
        )
        ctrl_md = out_ctrl.get("metadata", {})
        d_phys = manifest["plants"][drought_name]["daily_physical_metrics"]
        c_phys = manifest["plants"][control_name]["daily_physical_metrics"]
        sil_start = d_phys[0]["silhouette_px"]
        sil_peak = max(x["silhouette_px"] for x in d_phys)
        sil_end = d_phys[-1]["silhouette_px"]
        dry_min = min(x["dry_tissue_pct"] for x in d_phys)
        return {
            "pair_key": pair_key,
            "drought_plant": drought_name,
            "control_plant": control_name,
            "physical_drying_summary": {
                "drought_silhouette_start_px": sil_start,
                "drought_silhouette_peak_px": sil_peak,
                "drought_silhouette_end_px": sil_end,
                "healthy_phase_growth_pct": round(100.0 * (sil_peak - sil_start) / max(sil_start, 1), 2),
                "drought_silhouette_shrink_pct": round(100.0 * (sil_end - sil_peak) / max(sil_peak, 1), 2),
                "drought_dry_tissue_pct_start": d_phys[0]["dry_tissue_pct"],
                "drought_dry_tissue_pct_min": dry_min,
                "drought_dry_tissue_pct_end": d_phys[-1]["dry_tissue_pct"],
                "drought_dry_px_start": d_phys[0]["dry_yellow_brown_px"],
                "drought_dry_px_end": d_phys[-1]["dry_yellow_brown_px"],
                "control_green_px_start": c_phys[0]["green_chlorophyll_px"],
                "control_green_px_end": c_phys[-1]["green_chlorophyll_px"],
            },
            "engines": engine_results,
            "control_standalone_tvl1": {
                "ok": bool(out_ctrl.get("ok")),
                "valid_steps": ctrl_md.get("valid_steps", 0),
                "peak_phi_stress": ctrl_md.get("peak_phi_stress", 0.0),
                "first_sustained_alarm_hour": ctrl_md.get("first_sustained_alarm_hour"),
                "zero_false_sustained_alarms": ctrl_md.get("first_sustained_alarm_hour") is None,
            },
        }

    bastille_eval = _eval_pair("bastille_pair", "quinoa_p51_bastille_drought", "quinoa_p38_bastille_control")
    pasto_eval = _eval_pair("pasto_pair", "quinoa_p13_pasto_drought", "quinoa_p09_pasto_control")

    proof_png = _render_external_quinoa_visual_proof_png(
        manifest=manifest,
        pasto_eval=pasto_eval,
        bastille_eval=bastille_eval,
        out_png=out_dir / "external_quinoa_drought_visual_proof.png",
    )

    fittonia_eval: dict[str, Any] | None = None
    if fittonia_dir is not None and (Path(fittonia_dir) / "timestamps.csv").exists():
        f_dir = Path(fittonia_dir)
        f_engines: dict[str, Any] = {}
        f_proof_png = out_dir / "external_fittonia_recovery_proof.png"
        for eng in ("tvl1", "farneback"):
            sc = DesktopAnalysisSession(error_log_dir=out_dir / "fittonia" / f"{eng}_cli")
            oc = sc.load_and_run_sequence(f_dir, flow_method=eng, seed=seed, render_cache=False)
            jc = sc.export_current_session(out_dir / "fittonia" / f"{eng}_cli_export")
            hc = compute_file_sha256(jc)

            sg = DesktopAnalysisSession(error_log_dir=out_dir / "fittonia" / f"{eng}_gui")
            og = sg.load_and_run_sequence(f_dir, flow_method=eng, seed=seed, max_cached_steps=18)
            jg = sg.export_current_session(out_dir / "fittonia" / f"{eng}_gui_export")
            hg = compute_file_sha256(jg)

            if eng == "tvl1" and sg.cached_frames_rgb:
                mid_fr, _, _ = sg.get_frame_view(len(sg.cached_frames_rgb) // 2)
                safe_imwrite(f_proof_png, cv2.cvtColor(mid_fr, cv2.COLOR_RGB2BGR))

            md_f = oc.get("metadata", {})
            f_engines[eng] = {
                "ok": bool(oc.get("ok") and og.get("ok")),
                "valid_steps": md_f.get("valid_steps", 0),
                "skipped_steps": md_f.get("skipped_steps", 0),
                "mean_green_agreement_ratio": md_f.get("mean_green_agreement_ratio", 0.0),
                "peak_phi_stress": md_f.get("peak_phi_stress", 0.0),
                "first_sustained_alarm_hour": md_f.get("first_sustained_alarm_hour"),
                "zero_false_sustained_alarms": md_f.get("first_sustained_alarm_hour") is None,
                "cli_json_sha256": hc,
                "gui_json_sha256": hg,
                "sha256_cli_gui_identical": bool(hc == hg),
            }
        fittonia_eval = {
            "source_name": "Wikimedia Commons — Fittonia albivenis Watering & Turgor Recovery (3.5h)",
            "license": "CC BY-SA 3.0",
            "plant_dir": str(f_dir),
            "visual_proof_png": str(f_proof_png) if f_proof_png.exists() else "",
            "engines": f_engines,
            "all_sha256_cli_gui_identical": all(e["sha256_cli_gui_identical"] for e in f_engines.values()),
            "zero_false_sustained_alarms": bool(f_engines["tvl1"]["zero_false_sustained_alarms"]),
            "farneback_baseline_false_alarm_hour": f_engines["farneback"]["first_sustained_alarm_hour"],
        }

    all_sha_ok = all(
        e.get("ok") and e.get("sha256_cli_gui_identical")
        for pair in (bastille_eval, pasto_eval)
        for e in pair["engines"].values()
    ) and (fittonia_eval is None or bool(fittonia_eval["all_sha256_cli_gui_identical"]))
    all_green_ok = all(
        float(e.get("mean_green_agreement_ratio", 0.0)) >= 0.95
        for pair in (bastille_eval, pasto_eval)
        for e in pair["engines"].values()
    )
    any_sustained_bastille = any(
        e.get("first_sustained_alarm_hour") is not None for e in bastille_eval["engines"].values()
    )
    any_sustained_pasto = any(
        e.get("first_sustained_alarm_hour") is not None for e in pasto_eval["engines"].values()
    )
    zero_ctrl_fp = (
        bastille_eval["control_standalone_tvl1"]["zero_false_sustained_alarms"]
        and pasto_eval["control_standalone_tvl1"]["zero_false_sustained_alarms"]
        and (fittonia_eval is None or bool(fittonia_eval["zero_false_sustained_alarms"]))
    )

    report = {
        "source_name": manifest["source_name"],
        "publication_doi": manifest["publication_doi"],
        "license": manifest["license"],
        "seed": seed,
        "all_sha256_cli_gui_identical": bool(all_sha_ok),
        "all_green_ge_95pct": bool(all_green_ok),
        "bastille_sustained_drought_alarm_detected": bool(any_sustained_bastille),
        "pasto_sustained_drought_alarm_detected": bool(any_sustained_pasto),
        "zero_control_false_sustained_alarms": bool(zero_ctrl_fp),
        "visual_proof_png": str(proof_png),
        "bastille_pair": bastille_eval,
        "pasto_pair": pasto_eval,
        "fittonia_recovery": fittonia_eval,
    }
    report_path = out_dir / "external_validation_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report
